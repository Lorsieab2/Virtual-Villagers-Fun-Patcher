"""HD Art's 4x pictures (the LDW Ultimate HD Remaster, approach 2), made at patch time from the player's own game.

No game art ships (the same rule as Skin Tones): every picture in the patched game's Images folder is redrawn 4x by
the picture kit's shared upscaler (picture_kit.upscaled_art.build: waifu2x 2x twice, transparency kept, the same in
every patcher) into "Upscaled Art" in the patched game's patcher folder, where "VVFP Sharp Picture.dll" looks for it.
The kit's listing keys each picture by its source's SHA-256, so a second patch reuses what is already made.

Each picture is then checked by the kit's own rule (native/common/upscaled_art.h ua_block_fits_at): every 4x4 block,
premultiplied, must average within UA_TOL of its pixel's 3x3 neighborhood.  A block that does not is moved, here and
once, to the nearest value that does (so the game never fixes art while it runs); a picture with more than UA_MAX_BAD
percent of its blocks off before that is not used at all (removed: the game draws it with the filter).  The skin
tone copies (vv_skin_tone_art, "vvfp_skin_*") are never upscaled: HD tones its skin from masks and tone tables.

Needs numpy and Pillow (HD Art is the owner's choice, off by default) and waifu2x (picture_kit.waifu2x.find_exe).
"""
from __future__ import annotations

import io
import time
from pathlib import Path

FOLDER = "Upscaled Art"
K = 4
UA_TOL = 24
UA_MAX_BAD = 20
CHECKED = "vv_checked"           # listing entry: the source SHA-256 this file was checked (and fixed) for
SKIP_PREFIXES = ("vvfp_skin_",)


def _decode(name: str, data: bytes):
    """The patcher's RGBA image of a picture file (any kind Pillow reads)."""
    from PIL import Image as PilImage
    import vv_picture_image
    image = PilImage.open(io.BytesIO(data)).convert("RGBA")
    return vv_picture_image.Image(image.width, image.height, bytearray(image.tobytes()))


def _premul(a):
    import numpy as np
    a = a.astype(np.int32)
    out = a.copy()
    out[..., :3] = (a[..., :3] * a[..., 3:4] + 127) // 255
    return out


def check_and_fix(src, art):
    """(fixed art, off-block share before fixing, off-block share after) of a 4x picture against its source; both
    HxWx4 / 4Hx4Wx4 uint8 straight RGBA arrays."""
    import numpy as np
    h, w = src.shape[:2]
    if art.shape[0] != h * K or art.shape[1] != w * K:
        return None, 1.0, 1.0
    ps = _premul(src)
    pad = np.pad(ps, ((1, 1), (1, 1), (0, 0)), mode="edge")
    windows = [pad[j:j + h, i:i + w] for j in range(3) for i in range(3)]
    lo = np.min(windows, axis=0) - UA_TOL
    hi = np.max(windows, axis=0) + UA_TOL

    def averages(big):
        pa = _premul(big).reshape(h, K, w, K, 4)
        return pa, (pa.sum(axis=(1, 3)) + K * K // 2) // (K * K)

    pa, avg = averages(art)
    off = ((avg < lo) | (avg > hi)).any(axis=2)
    before = float(off.mean()) if off.size else 0.0
    if not off.any():
        return art, before, 0.0
    # move each off block by the smallest shift that brings its average inside (premultiplied), then back to straight
    shift = (np.clip(avg, lo, hi) - avg) * off[..., None]
    pa = np.clip(pa + shift[:, None, :, None, :], 0, 255)
    alpha = pa[..., 3:4]
    rgb = np.clip(pa[..., :3], 0, alpha)
    straight = np.where(alpha > 0, (rgb * 255 + alpha // 2) // np.maximum(alpha, 1), 0)
    fixed = np.concatenate([straight, alpha], axis=-1).reshape(h * K, w * K, 4).astype(np.uint8)
    _pa, avg2 = averages(fixed)
    after = float(((avg2 < lo) | (avg2 > hi)).any(axis=2).mean())
    return fixed, before, after


def pictures_of(game_folder: Path) -> dict:
    """{kit key ("images/<name>"): file bytes} of every picture in the game's Images folder (skin copies left out)."""
    from picture_kit import upscaled_art
    images = next((p for p in Path(game_folder).iterdir() if p.is_dir() and p.name.lower() == "images"), None)
    found = {}
    if images is None:
        return found
    for path in sorted(images.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in upscaled_art.EXTENSIONS:
            continue
        if path.name.lower().startswith(SKIP_PREFIXES):
            continue
        found[upscaled_art.key("images/" + path.relative_to(images).as_posix())] = path.read_bytes()
    return found


def make(game_folder: Path, out: Path, progress=None) -> dict:
    """Makes (or brings up to date) the 4x art of the patched game in `out`; returns a report: pictures, made, kept,
    fixed (blocks moved), skipped (names), seconds."""
    import numpy as np
    from PIL import Image as PilImage
    from picture_kit import upscaled_art
    started = time.monotonic()
    out = Path(out)
    found = pictures_of(game_folder)
    before = upscaled_art.read_listing(out)
    reused = {k for k, v in before.items() if k in found and v.get(CHECKED) == v.get("sha256")}
    listing = upscaled_art.build(found, out, _decode, progress)
    skipped, fixed_blocks, checked = [], 0, 0
    for name, entry in sorted(listing.items()):
        if name in reused and entry.get(CHECKED) == entry.get("sha256"):
            continue
        path = out / entry["file"]
        src = np.asarray(PilImage.open(io.BytesIO(found[name])).convert("RGBA"))
        art = np.asarray(PilImage.open(path).convert("RGBA"))
        fixed, off, after = check_and_fix(src, art)
        checked += 1
        if fixed is None or off * 100 > UA_MAX_BAD or after * 100 > UA_MAX_BAD:
            path.unlink(missing_ok=True)
            skipped.append(name)
            continue
        if fixed is not art:
            fixed_blocks += int(round(off * src.shape[0] * src.shape[1]))
            PilImage.fromarray(fixed, "RGBA").save(path, "PNG")
        entry[CHECKED] = entry["sha256"]
    for name in skipped:
        listing.pop(name, None)
    upscaled_art._write(out, listing)
    return {"pictures": len(found), "art": len(listing), "checked": checked, "reused": len(reused),
            "fixed_blocks": fixed_blocks, "skipped": skipped, "seconds": round(time.monotonic() - started, 1)}
