"""A quick by-eye sample sheet from a finished HD art run: a few pictures of one game, each at the same logical
size, 4 screen px per game px (original sharp | 2x art | 4x art), on gray.  Pictures are picked from the
listing: cells of heads and bodies sheets, the biggest-content cell of a few other sheets, a few cut-outs and a
crop of the biggest opaque picture.

Usage: python scripts/hd_art_game_samples.py --run <out>/<game> --out <folder> [--pick key[:col,row] ...]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

DISPLAY = 4


def cell_rect(e, c, r, k):
    """(1x rect, HD rect) of cell (c, r) of a listing entry."""
    if e["kind"] == "whole":
        return (0, 0, e["logical_w"], e["logical_h"]), (0, 0, e["logical_w"] * k, e["logical_h"] * k)
    cw, ch, g = e["cell_w"], e["cell_h"], e["gutter"]
    x, y = c * (cw * k + 2 * g) + g, r * (ch * k + 2 * g) + g
    return (c * cw, r * ch, cw, ch), (x, y, cw * k, ch * k)


def composite(rgba, size, resample):
    f = rgba.astype(np.float32) / 255
    pm = np.dstack([f[..., :3] * f[..., 3:4], f[..., 3:4]])
    pm = np.dstack([np.asarray(Image.fromarray(pm[..., i], "F").resize(size, resample)) for i in range(4)])
    out = np.clip(pm[..., :3] + 0.5 * (1 - pm[..., 3:4]), 0, 1)
    return Image.fromarray((out * 255 + 0.5).astype(np.uint8))


def busiest(src, e):
    best = (-1, 0, 0)
    for r in range(e.get("rows", 1)):
        for c in range(e.get("cols", 1)):
            (x, y, w, h), _ = cell_rect(e, c, r, 1)
            n = int((src[y:y + h, x:x + w, 3] > 128).sum())
            best = max(best, (n, c, r))
    return best[1], best[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--source", type=Path, required=True, help="the copy of the game's folder")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pick", nargs="*", default=[])
    a = ap.parse_args()
    lists = {k: {e["source"]: e for e in json.loads((a.run / f"{k}x" / "listing.json").read_text("utf-8"))["pictures"]}
             for k in (2, 4)}
    entries = lists[4]
    picks = []
    for p in a.pick:
        key, _, cr = p.partition(":")
        picks.append((key, tuple(int(v) for v in cr.split(",")) if cr else None))
    if not picks:
        names = sorted(entries, key=str.casefold)
        for word, n in (("heads", 3), ("bodies", 2), ("actions", 1)):
            for key in [s for s in names if word in s.casefold() and "#" not in s][:n]:
                picks.append((key, None))
        others = [s for s in names if entries[s]["kind"] == "grid" and not any(w in s.casefold() for w in
                  ("heads", "bodies", "actions"))]
        picks += [(s, None) for s in others[::max(1, len(others) // 4)][:4]]
        cut = [s for s in names if entries[s]["kind"] == "whole" and 2000 < entries[s]["logical_w"] *
               entries[s]["logical_h"] < 60000]
        picks += [(s, None) for s in cut[::max(1, len(cut) // 3)][:3]]
        big = max((s for s in names if entries[s]["kind"] == "whole"),
                  key=lambda s: entries[s]["logical_w"] * entries[s]["logical_h"])
        picks.append((big, "crop"))
    rows = []
    for key, cr in picks:
        e = entries[key]
        base = key.split("#")[0]
        if not (a.source / base).is_file():   # patcher art (vvfp/...) is not in the game copy
            continue
        src =np.asarray(Image.open(a.source / base).convert("RGBA"))
        if cr == "crop":
            w, h = e["logical_w"], e["logical_h"]
            rect1 = (w // 2 - 80, h // 2 - 60, 160, 120)
        else:
            c, r = cr if cr else busiest(src, e)
            rect1, _ = cell_rect(e, c, r, 1)
        x, y, w, h = rect1
        size = (w * DISPLAY, h * DISPLAY)
        tiles = [composite(src[y:y + h, x:x + w], size, Image.NEAREST)]
        for k in (2, 4):
            ek = lists[k][key]
            tex = np.asarray(Image.open(a.run / f"{k}x" / ek["file"]).convert("RGBA"))
            if cr == "crop":
                hx, hy, hw, hh = x * k, y * k, w * k, h * k
            else:
                _, (hx, hy, hw, hh) = cell_rect(ek, *(cr if cr else busiest(src, e)), k)
            tiles.append(composite(tex[hy:hy + hh, hx:hx + hw], size, Image.BILINEAR))
        rows.append((key, tiles))
    gap, lab = 8, 230
    W = lab + 3 * (max(t[0].width for _, t in rows) + gap)
    H = 24 + sum(t[0].height + gap for _, t in rows)
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(canvas)
    tw = max(t[0].width for _, t in rows)
    for j, name in enumerate(("Original 1x (sharp)", "2x art", "4x art")):
        d.text((lab + j * (tw + gap), 6), name, fill=(0, 0, 0))
    yy = 24
    for key, tiles in rows:
        d.text((4, yy + 4), key, fill=(0, 0, 0))
        for j, t in enumerate(tiles):
            canvas.paste(t, (lab + j * (tw + gap), yy))
        yy += tiles[0].height + gap
    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / f"{a.run.name}_hd_samples_gray.png"
    canvas.save(path)
    print(path)


if __name__ == "__main__":
    main()
