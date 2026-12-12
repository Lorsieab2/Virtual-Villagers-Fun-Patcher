"""Packages the HD art pipeline's output for the HD renderer (native/vvfp_sharp_picture/hd_art.h).

    python scripts/package_hd_art.py <pipeline out>/vv1/4x <the game's folder (a copy)> <destination folder>

Copies every picture of the listing (listing.json, format vvfp-hd-art-listing) into the destination and writes the
renderer's index.txt beside them: one tab-separated "P" line a picture (its file name in lower case, its file, kind
0 whole / 1 grid / 2 glyphs, logical and texture sizes, cell size, columns, rows, gutter, and FNV-1a 32 of the game's
own picture file) and, for glyph sheets, one "G" line a glyph (logical box, texel origin).  The FNV lets the DLL keep
the original art for a picture a mod changed.  Patcher-added pictures (keys outside Images/) are hashed from the
repository's own copy.

The big environment pictures (whole pictures of 512x512 or more at 1x: backgrounds, maps, help pages; the pipeline's
own rule) are stored as BC3 (DXT5) .dds files, a quarter of the GPU memory, so the game's 32-bit process keeps room at
4x; faces, sprite sheets and fonts stay lossless PNGs.
"""
from __future__ import annotations

import json
import shutil
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
KINDS = {"whole": 0, "grid": 1, "glyphs": 2}
PATCHER_ART = {"vvfp/vvfp_grey_male_heads.png": ROOT / "assets" / "vv1_grey_hair" / "vvfp_grey_male_heads.png",
               "vvfp/vvfp_grey_female_heads.png": ROOT / "assets" / "vv1_grey_hair" / "vvfp_grey_female_heads.png"}
BC3_MIN_LOGICAL = 512


def fnv1a32(data: bytes) -> int:
    h = 2166136261
    for b in data:
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h


def source_file(key: str, game: Path) -> Path:
    if key in PATCHER_ART:
        return PATCHER_ART[key]
    return game / Path(*key.split("/"))


def uses_bc3(entry: dict) -> bool:
    return (entry["kind"] == "whole" and entry["logical_w"] >= BC3_MIN_LOGICAL and entry["logical_h"] >= BC3_MIN_LOGICAL
            and entry["texture_w"] % 4 == 0 and entry["texture_h"] % 4 == 0)


def _to565(c: np.ndarray) -> np.ndarray:
    c = np.clip(np.rint(c), 0, 255).astype(np.uint32)
    return ((c[..., 0] >> 3) << 11) | ((c[..., 1] >> 2) << 5) | (c[..., 2] >> 3)


def _from565(v: np.ndarray) -> np.ndarray:
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], axis=-1).astype(np.float32)


def bc3_blocks(rgba: np.ndarray) -> bytes:
    """BC3 (DXT5) of an RGBA image whose sides are multiples of 4: bounding-box endpoints inset by 1/16 of the range,
    each texel the nearest of the four colors and of the eight alphas."""
    h, w, _ = rgba.shape
    blocks = rgba.reshape(h // 4, 4, w // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4).astype(np.float32)
    out = np.empty((blocks.shape[0], 16), np.uint8)
    share = np.array([0, 7, 1, 2, 3, 4, 5, 6], np.float32)     # alpha code -> a1's share, in sevenths (a0 > a1)
    for start in range(0, blocks.shape[0], 65536):
        b = blocks[start:start + 65536]
        n = b.shape[0]
        a = b[..., 3]
        a0, a1 = a.max(1), a.min(1)
        levels = np.floor((a0[:, None] * (7 - share) + a1[:, None] * share) / 7 + 0.5)
        aidx = np.abs(a[:, :, None] - levels[:, None, :]).argmin(2).astype(np.uint64)
        aidx[a0 == a1] = 0
        abits = np.zeros(n, np.uint64)
        for i in range(16):
            abits |= aidx[:, i] << np.uint64(3 * i)
        rgb = b[..., :3]
        hi, lo = rgb.max(1), rgb.min(1)
        inset = (hi - lo) / 16
        c0, c1 = _to565(hi - inset), _to565(lo + inset)
        p0, p1 = _from565(c0), _from565(c1)
        palette = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], axis=1)
        cidx = ((rgb[:, :, None, :] - palette[:, None, :, :]) ** 2).sum(3).argmin(2).astype(np.uint32)
        cbits = np.zeros(n, np.uint32)
        for i in range(16):
            cbits |= cidx[:, i] << np.uint32(2 * i)
        block = out[start:start + n]
        block[:, 0] = a0.astype(np.uint8)
        block[:, 1] = a1.astype(np.uint8)
        for i in range(6):
            block[:, 2 + i] = ((abits >> np.uint64(8 * i)) & np.uint64(255)).astype(np.uint8)
        block[:, 8] = c0 & 255
        block[:, 9] = c0 >> 8
        block[:, 10] = c1 & 255
        block[:, 11] = c1 >> 8
        for i in range(4):
            block[:, 12 + i] = (cbits >> np.uint32(8 * i)) & 255
    return out.tobytes()


def bc3_decode(data: bytes, w: int, h: int) -> np.ndarray:
    """The RGBA a BC3 decoder makes of `data` (for the packager's own check)."""
    blk = np.frombuffer(data, np.uint8).reshape(-1, 16)
    a0, a1 = blk[:, 0].astype(np.float32), blk[:, 1].astype(np.float32)
    share = np.array([0, 7, 1, 2, 3, 4, 5, 6], np.float32)
    levels = np.floor((a0[:, None] * (7 - share) + a1[:, None] * share) / 7 + 0.5)
    abits = np.zeros(len(blk), np.uint64)
    for i in range(6):
        abits |= blk[:, 2 + i].astype(np.uint64) << np.uint64(8 * i)
    aidx = np.stack([(abits >> np.uint64(3 * i)) & np.uint64(7) for i in range(16)], 1).astype(np.intp)
    alpha = np.take_along_axis(levels, aidx, 1)
    c0 = blk[:, 8].astype(np.uint32) | (blk[:, 9].astype(np.uint32) << 8)
    c1 = blk[:, 10].astype(np.uint32) | (blk[:, 11].astype(np.uint32) << 8)
    p0, p1 = _from565(c0), _from565(c1)
    palette = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], axis=1)
    cbits = (blk[:, 12].astype(np.uint32) | (blk[:, 13].astype(np.uint32) << 8) |
             (blk[:, 14].astype(np.uint32) << 16) | (blk[:, 15].astype(np.uint32) << 24))
    cidx = np.stack([(cbits >> np.uint32(2 * i)) & 3 for i in range(16)], 1).astype(np.intp)
    rgb = np.take_along_axis(palette, cidx[:, :, None].repeat(3, 2), 1)
    px = np.concatenate([rgb, alpha[:, :, None]], 2)
    return px.reshape(h // 4, w // 4, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(h, w, 4)


def write_dds(png: Path, dds: Path) -> float:
    """The picture as a BC3 .dds; returns the mean absolute error per channel (0-255) against the PNG."""
    rgba = np.asarray(Image.open(png).convert("RGBA"))
    h, w, _ = rgba.shape
    data = bc3_blocks(rgba)
    header = struct.pack("<4s7I44x", b"DDS ", 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x80000, h, w, len(data), 0, 0)
    header += struct.pack("<2I4s5I", 32, 0x4, b"DXT5", 0, 0, 0, 0, 0)
    header += struct.pack("<5I", 0x1000, 0, 0, 0, 0)
    assert len(header) == 128
    dds.write_bytes(header + data)
    return float(np.abs(bc3_decode(data, w, h) - rgba.astype(np.float32)).mean())


def package(listing_dir: Path, game: Path, dest: Path) -> dict:
    listing = json.loads((listing_dir / "listing.json").read_text(encoding="utf-8"))
    if listing.get("format") != "vvfp-hd-art-listing":
        raise SystemExit("not an HD art listing")
    scale = int(listing["scale"])
    dest.mkdir(parents=True, exist_ok=True)
    lines, names, disk, gpu, bc3, worst = [], set(), 0, 0, 0, 0.0
    for e in listing["pictures"]:
        key = e["source"]
        name = key.rsplit("/", 1)[-1].lower()
        if name in names:
            raise SystemExit(f"two pictures named {name}")
        names.add(name)
        src = source_file(key, game)
        if not src.is_file():
            raise SystemExit(f"the game's {key} is missing ({src})")
        art = listing_dir / e["file"]
        if uses_bc3(e):
            file = Path(e["file"]).stem + ".dds"
            worst = max(worst, write_dds(art, dest / file))
            gpu += e["texture_w"] * e["texture_h"]
            bc3 += 1
        else:
            file = e["file"]
            shutil.copy2(art, dest / file)
            gpu += e["texture_w"] * e["texture_h"] * 4
        disk += (dest / file).stat().st_size
        lines.append("\t".join(str(v) for v in (
            "P", name, file, KINDS[e["kind"]], e["logical_w"], e["logical_h"], e["texture_w"], e["texture_h"],
            e.get("cell_w", e["logical_w"]), e.get("cell_h", e["logical_h"]), e.get("cols", 1), e.get("rows", 1),
            e.get("gutter", 0), f"{fnv1a32(src.read_bytes()):08X}")))
        for g in e.get("glyphs", []):
            x0, y0, x1, y1 = g["logical"]
            tx, ty = g["texels"][:2]
            lines.append("\t".join(str(v) for v in ("G", x0, y0, x1, y1, tx, ty)))
    (dest / "index.txt").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    return {"scale": scale, "pictures": len(listing["pictures"]), "bc3": bc3, "bc3_worst_mean_error": round(worst, 2),
            "disk_mb": round(disk / 2**20, 1), "gpu_mb_all_resident": round(gpu / 2**20, 1)}


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    print(json.dumps(package(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))))
