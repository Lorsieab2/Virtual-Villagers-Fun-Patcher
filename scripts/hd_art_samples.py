"""Before/after samples of the HD art pipeline (src/hd_art_pipeline): every sample drawn at the SAME logical size,
DISPLAY screen pixels per game pixel, in four columns (original sharp | original smooth | 2x art | 4x art), on gray
and on a checkerboard; plus a sheet of the old method's 4x next to the fixed 4x, and the numbers.

Usage: python scripts/hd_art_samples.py --images <copy of Images> --models <onnx folder> --out <folder>
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from hd_art_pipeline import hd_art_build as hb   # noqa: E402

DISPLAY = 4


def cell(img, cols, rows, c, r):
    h, w = img.shape[0] // rows, img.shape[1] // cols
    return img[r * h:(r + 1) * h, c * w:(c + 1) * w]


def busiest(img, cols, rows, n, step=1):
    """The n cells with the most visible pixels (spread over the sheet)."""
    scores = []
    for r in range(rows):
        for c in range(cols):
            scores.append(((cell(img, cols, rows, c, r)[..., 3] > 128).sum(), c, r))
    scores.sort(reverse=True)
    picked = []
    for _, c, r in scores:
        if all(abs(r - pr) >= step or c != pc for pc, pr in picked):
            picked.append((c, r))
        if len(picked) == n:
            break
    return picked


def bg(kind, h, w):
    if kind == "gray":
        return np.full((h, w, 3), 128 / 255, np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    chk = ((yy // 16 + xx // 16) % 2).astype(np.float32)
    return (0.55 + 0.3 * chk)[..., None].repeat(3, 2)


def show(rgba, size, resample):
    """Straight RGBA float -> premultiplied, resized to `size` (w, h)."""
    pm = np.dstack([rgba[..., :3] * rgba[..., 3:4], rgba[..., 3:4]]).astype(np.float32)
    if (pm.shape[1], pm.shape[0]) != size:
        pm = np.dstack([np.asarray(Image.fromarray(pm[..., i], "F").resize(size, resample)) for i in range(4)])
    return np.clip(pm, 0, 1)


def over(pm, kind):
    b = bg(kind, pm.shape[0], pm.shape[1])
    return (np.clip(pm[..., :3] + b * (1 - pm[..., 3:4]), 0, 1) * 255 + 0.5).astype(np.uint8)


def sheet(rows, kind, headers, path):
    gap, top, lab = 10, 26, 170
    widths = [max(t[j].shape[1] for _, t in rows) for j in range(len(headers))]
    W = lab + sum(w + gap for w in widths)
    H = top + sum(max(t.shape[0] for t in ts) + gap for _, ts in rows)
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(canvas)
    x = lab
    for name, w in zip(headers, widths):
        d.text((x + 2, 7), name, fill=(0, 0, 0))
        x += w + gap
    y = top
    for label, tiles in rows:
        d.multiline_text((4, y + 4), label, fill=(0, 0, 0))
        x = lab
        for t, w in zip(tiles, widths):
            canvas.paste(Image.fromarray(over(t, kind)), (x, y))
            x += w + gap
        y += max(t.shape[0] for t in tiles) + gap
    canvas.save(path)


def stats(src_u8, hd, k):
    a1 = src_u8[..., 3].astype(np.float64) / 255
    ak = hd[..., 3].astype(np.float64)
    keep = ak.sum() / (k * k * a1.sum()) if a1.sum() else 1.0
    # edge darkness: luminance over white in the edge band, HD vs the smooth 1x (negative = darker = a rim)
    def lum_over_white(rgba):
        rgb = rgba[..., :3] * rgba[..., 3:4] + (1 - rgba[..., 3:4])
        return rgb @ np.array([0.299, 0.587, 0.114])
    smooth = np.dstack([np.asarray(Image.fromarray((src_u8[..., i] / 255).astype(np.float32), "F").resize(
        (hd.shape[1], hd.shape[0]), Image.BILINEAR)) for i in range(4)]).astype(np.float64)
    band = (smooth[..., 3] > 0.02) & (smooth[..., 3] < 0.98)
    rim = float((lum_over_white(hd) - lum_over_white(smooth))[band].mean() * 255) if band.any() else 0.0
    # faint alpha: the 1x pixels with alpha 1..127, the mean alpha of their HD blocks over theirs
    h, w = a1.shape
    blocks = ak.reshape(h, k, w, k).mean(axis=(1, 3))
    # (hard cut-out outlines are excluded: there the faint 1x fringe is redrawn as a crisp curve on purpose)
    soft = (a1 > 0) & (a1 < 0.5) & ~hb._hard_outline(a1.astype(np.float32))
    soft_keep = blocks[soft].sum() / a1[soft].sum() if soft.any() else 1.0
    return {"alpha_kept": round(float(keep), 3), "faint_alpha_kept": round(float(soft_keep), 3),
            "edge_luma_vs_smooth": round(rim, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", type=Path, required=True)
    ap.add_argument("--models", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    up = hb.Upscaler(a.models)
    L = lambda n: np.asarray(Image.open(a.images / n).convert("RGBA"))   # noqa: E731

    samples = []          # (label, 1x RGBA uint8 cell, crop box or None, the whole sheet it comes from)
    mh, fh = L("male_heads.png"), L("female_heads.png")
    for name, img in (("male head", mh), ("female head", fh)):
        for c, r in busiest(img, 7, 20, 3, step=5):
            samples.append((f"{name}\nrow {r} col {c}", cell(img, 7, 20, c, r), None, img))
    mb = L("male_bodies00.png")
    for c, r in busiest(mb, 16, 10, 2, step=3):
        samples.append((f"male body\nrow {r} col {c}", cell(mb, 16, 10, c, r), None, mb))
    fb = L("female_bodies00.png")
    for c, r in busiest(fb, 16, 10, 1):
        samples.append((f"female body\nrow {r} col {c}", cell(fb, 16, 10, c, r), None, fb))
    hut = L("smallHut.png")
    samples.append(("building\nsmallHut.png", hut, None, hut))
    btn = L("MS_Button_01.png")
    samples.append(("UI: button\nMS_Button_01 cell 0", cell(btn[:, :363], 3, 1, 0, 0), None, btn))
    dlg = L("GreenDlgTileGrid.png")
    samples.append(("UI: dialog tile\nGreenDlgTileGrid 8", cell(dlg, 9, 1, 8, 0), None, dlg))
    sh = L("peep_shadow1.png")
    samples.append(("shadow\npeep_shadow1.png", sh, None, sh))
    sp = L("sparklestrip.png")
    samples.append(("sparkle\nsparklestrip cell 4", cell(sp, 10, 1, 4, 0), None, sp))
    gl = L("arrowglow.png")
    samples.append(("glow\narrowglow.png", gl, None, gl))
    mp = L("MapX1Y1.jpg")
    samples.append(("background crop\nMapX1Y1.jpg", mp, (176, 176, 336, 296), mp))

    numbers, rows_new, rows_ab = {}, [], []
    for label, src, crop, whole in samples:
        matted = hb.is_black_matted(whole)
        res = {}
        for k in (2, 4):
            for method in ("straight", "fixed"):
                t = time.perf_counter()
                hd = hb.enhance_many([src], k, up, method, matted and method != "straight")[0]
                res[(k, method)] = (hd, time.perf_counter() - t)
        one = src.astype(np.float32) / 255
        if crop:
            x0, y0, x1, y1 = crop
        else:
            vis = np.where(src[..., 3] > 0)
            y0, y1 = max(vis[0].min() - 2, 0), min(vis[0].max() + 3, src.shape[0])
            x0, x1 = max(vis[1].min() - 2, 0), min(vis[1].max() + 3, src.shape[1])
        size = ((x1 - x0) * DISPLAY, (y1 - y0) * DISPLAY)

        def tile(hd, k):
            return show(hd[y0 * k:y1 * k, x0 * k:x1 * k], size, Image.BILINEAR)
        base = [show(one[y0:y1, x0:x1], size, Image.NEAREST), show(one[y0:y1, x0:x1], size, Image.BILINEAR)]
        rows_new.append((label, base + [tile(res[(2, "fixed")][0], 2), tile(res[(4, "fixed")][0], 4)]))
        rows_ab.append((label, base[:1] + [tile(res[(4, "straight")][0], 4), tile(res[(4, "fixed")][0], 4)]))
        key = label.replace("\n", " ")
        numbers[key] = {f"{k}x {m}": dict(stats(src, res[(k, m)][0], k), seconds=round(res[(k, m)][1], 2))
                        for k, m in res}
        numbers[key]["black_matted_edges_unmatted"] = bool(matted)
        print(key, json.dumps(numbers[key]))
    hdr = ["Original 1x (sharp)", "Original 1x (smooth)", "2x art", "4x art"]
    for kind in ("gray", "checker"):
        sheet(rows_new, kind, hdr, a.out / f"vv1_hd_samples_{kind}.png")
        sheet(rows_ab, kind, ["Original 1x (sharp)", "4x BEFORE (old method)", "4x AFTER (fixed)"],
              a.out / f"vv1_hd_before_after_4x_{kind}.png")
    (a.out / "vv1_hd_samples_numbers.json").write_text(json.dumps(numbers, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
