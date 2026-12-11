"""HD bitmap font sample: one line of text set with the game's own glyph boxes and advances (box width + the font's
spacing, src/vv_font_glyphs.py), drawn at the same logical size from the 1x font, the 2x glyph atlas and the 4x
glyph atlas (DISPLAY screen pixels per game pixel), on gray and on a checkerboard.

Usage: python scripts/hd_font_sample.py --images <copy of Images> --models <onnx folder> --out <folder>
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
from hd_art_pipeline import hd_art_build as hb, vv1_config   # noqa: E402

DISPLAY = 4
TEXT = ("Welcome to Isola! The quick brown fox, 0123456789?", "Jumps over the lazy dog: Food, Tech-Points 'x'")


def set_line(table, text, spacing):
    """[(glyph entry, logical x)] as the game advances: each box's width plus spacing; unknown -> first glyph."""
    by = {g["code"]: g for g in table}
    first = table[0]
    x, out = 0, []
    for ch in text:
        g = by.get(ord(ch), first)
        out.append((g, x))
        x += g["logical"][2] - g["logical"][0] + spacing
    return out, x


def render(line, width, height, atlas, k, which, bgkind):
    """Premultiplied composite of the line at DISPLAY px per logical px."""
    W, H = width * DISPLAY, height * DISPLAY
    pm = np.zeros((H, W, 4), np.float32)
    for g, x in line:
        x0, y0, x1, y1 = g["logical"]
        if which == "1x":
            src = atlas[y0:y1, x0:x1]
            resample = Image.NEAREST
        else:
            tx0, ty0, tx1, ty1 = g["texels"]
            src = atlas[ty0:ty1, tx0:tx1]
            resample = Image.BILINEAR
        f = src.astype(np.float32) / 255
        p = np.dstack([f[..., :3] * f[..., 3:4], f[..., 3:4]])
        size = ((x1 - x0) * DISPLAY, (y1 - y0) * DISPLAY)
        p = np.dstack([np.asarray(Image.fromarray(p[..., i], "F").resize(size, resample)) for i in range(4)])
        X, Y = x * DISPLAY, 0          # every glyph's box is drawn from the pen's top (boxes are one row tall)
        h, w = p.shape[:2]
        reg = pm[Y:Y + h, X:X + w]
        reg[...] = p[:reg.shape[0], :reg.shape[1]] + reg * (1 - p[:reg.shape[0], :reg.shape[1], 3:4])
    if bgkind == "gray":
        b = np.full((H, W, 3), 0.35, np.float32)
    else:
        yy, xx = np.mgrid[0:H, 0:W]
        b = (0.25 + 0.35 * ((yy // 16 + xx // 16) % 2))[..., None].repeat(3, 2).astype(np.float32)
    rgb = np.clip(pm[..., :3] + b * (1 - pm[..., 3:4]), 0, 1)
    return Image.fromarray((rgb * 255 + 0.5).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", type=Path, required=True)
    ap.add_argument("--models", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    up = hb.Upscaler(a.models)
    pics = {p.key: p for p in vv1_config.pictures(a.images.parent if (a.images.parent / "Images").is_dir()
                                                  else a.images)}
    report = {}
    for name in ("ldwarialbold.png", "ldwBurweed27.png"):
        pic = pics[f"Images/{name}"]
        one = np.asarray(Image.open(pic.path).convert("RGBA"))
        atlases, metas = {}, {}
        for k in (2, 4):
            t = time.perf_counter()
            tex, meta = hb.build_picture(pic, k, up)
            report[f"{name} {k}x"] = {"seconds": round(time.perf_counter() - t, 1),
                                      "atlas": [meta["texture_w"], meta["texture_h"]], "glyphs": len(meta["glyphs"])}
            atlases[k], metas[k] = tex, meta
            Image.fromarray(tex).save(a.out / f"vv1_font_{Path(name).stem}_{k}x_atlas.png")
        # 1x table in the same form (logical boxes)
        table = metas[4]["glyphs"]
        height = max(g["logical"][3] - g["logical"][1] for g in table)
        for bgkind in ("gray", "checker"):
            panels = []
            for txt in TEXT:
                line, width = set_line(table, txt, pic.spacing)
                tabk = {k: {g["code"]: g for g in metas[k]["glyphs"]} for k in (2, 4)}
                for which, atlas, k in (("1x", one, 1), ("2x", atlases[2], 2), ("4x", atlases[4], 4)):
                    ln = [(tabk[k][g["code"]] if k > 1 else g, x) for g, x in line]
                    panels.append((f"{txt[:12]}... {which}", render(ln, width, height, atlas, k, which, bgkind)))
            W = max(p.width for _, p in panels) + 60
            H = sum(p.height + 8 for _, p in panels)
            canvas = Image.new("RGB", (W, H), (255, 255, 255))
            d = ImageDraw.Draw(canvas)
            y = 0
            for label, p in panels:
                d.text((4, y + 4), label.split()[-1], fill=(0, 0, 0))
                canvas.paste(p, (60, y))
                y += p.height + 8
            canvas.save(a.out / f"vv1_font_{Path(name).stem}_line_{bgkind}.png")
        # logical metrics unchanged: every glyph's texel box is exactly k times its logical box
        for k in (2, 4):
            for g in metas[k]["glyphs"]:
                x0, y0, x1, y1 = g["logical"]
                tx0, ty0, tx1, ty1 = g["texels"]
                assert (tx1 - tx0, ty1 - ty0) == ((x1 - x0) * k, (y1 - y0) * k), g
                assert g["advance"] == (x1 - x0) + pic.spacing
    print(json.dumps(report, indent=1))
    (a.out / "vv1_font_numbers.json").write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
