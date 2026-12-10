"""Compact review: per changed frame, eye crop stock(outlined) | Ebony before | Ebony after.
    python -B review.py <repo> <npz dir> <out dir> [game_stem ...]"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

repo, dry, outd = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
only = sys.argv[4:]
for p in ("src", "scripts"):
    sys.path.insert(0, str(repo / p))
import skin_release_gate as G  # noqa: E402
import vv_skin_tone_art as art  # noqa: E402
import vv_skin_tones as T  # noqa: E402

G.S.IMAGES = repo / "research" / "game-images"
MARKS = repo / "assets/skin_tones/owner_edits"
outd.mkdir(parents=True, exist_ok=True)
for npz in sorted(dry.glob("*.npz")):
    key = npz.stem
    if only and key not in only:
        continue
    g, stem = key.split("_", 1)
    z = np.load(npz)
    add, rem, ctr = z["add"], z["remove"], z["ctr"]
    ch_ = add | rem
    if not ch_.any():
        continue
    a = G.stock(g, stem).astype(np.uint8)
    H, W = a.shape[:2]
    (cw, ch), heads = G.cell_of(g, stem)
    big = cw >= 80
    zw, zh, SC = (32, 16, 6) if big else (16, 8, 11)
    flat = [tuple(int(v) for v in p) for p in a.reshape(-1, 4)]
    sk, so = art.painted_skin(art.read_rgba(MARKS / g / stem / "skin_10.png")[2], flat)
    tiles = []
    for row in sorted(set((np.nonzero(ch_)[0] // ch).tolist())):
        fst, lst = row * ch * W, (row + 1) * ch * W
        sheet = (W, ch, flat[fst:lst])
        ad = add[row * ch:(row + 1) * ch]
        rm = rem[row * ch:(row + 1) * ch]
        plus = {int(i) for i in np.flatnonzero(ad)}
        minus = {int(i) for i in np.flatnonzero(rm)}
        here = {i - fst for i in sk if fst <= i < lst}
        wts = {i - fst: s for i, s in so.items() if fst <= i < lst}
        b = np.array(art.recolour(sheet, here, T.TONE_TABLE[9], ch, wts, lips=heads), np.uint8).reshape(ch, W, 4)
        wa = {k: v for k, v in wts.items() if k not in minus and k not in plus}
        af = np.array(art.recolour(sheet, (here - minus) | plus, T.TONE_TABLE[9], ch, wa, lips=heads),
                      np.uint8).reshape(ch, W, 4)
        for f in range(W // cw):
            sl = (slice(row * ch, (row + 1) * ch), slice(f * cw, (f + 1) * cw))
            if not ch_[sl].any():
                continue
            cy_, cx_ = np.nonzero(ctr[sl])
            cy, cx = int(round(cy_.mean())), int(round(cx_.mean()))
            y0 = min(max(cy - zh // 2, 0), ch - zh)
            x0 = min(max(cx - zw // 2, 0), cw - zw)
            t = Image.new("RGB", (3 * (zw * SC + 6), zh * SC + 14), (255, 255, 255))
            for k, im in enumerate((a[sl], b[:, f * cw:(f + 1) * cw], af[:, f * cw:(f + 1) * cw])):
                bg = Image.new("RGBA", (cw, ch), (128, 160, 128, 255))
                p_ = Image.alpha_composite(bg, Image.fromarray(im)).crop((x0, y0, x0 + zw, y0 + zh))
                t.paste(p_.convert("RGB").resize((zw * SC, zh * SC), Image.NEAREST), (k * (zw * SC + 6), 14))
            d = ImageDraw.Draw(t)
            for mp, col in ((ad, (255, 0, 255)), (rm, (0, 255, 255))):
                s2 = mp[y0:y0 + zh, f * cw + x0:f * cw + x0 + zw]
                for y, x in zip(*np.nonzero(s2)):
                    d.rectangle((x * SC, 14 + y * SC, x * SC + SC - 1, 14 + y * SC + SC - 1), outline=col, width=2)
            d.text((2, 1), f"{g} {stem} r{row} f{f} +{int(ad[:, f*cw:(f+1)*cw].sum())}", fill=(0, 0, 0))
            tiles.append(t)
    per = max(1, 1560 // (tiles[0].width + 8))
    page = per * 8
    for pi in range(0, len(tiles), page):
        chunk = tiles[pi:pi + page]
        tw, th = tiles[0].width, tiles[0].height
        out = Image.new("RGB", (per * (tw + 8), ((len(chunk) + per - 1) // per) * (th + 8)), (200, 200, 200))
        for k, t in enumerate(chunk):
            out.paste(t, ((k % per) * (tw + 8), (k // per) * (th + 8)))
        out.save(outd / f"{key}_p{pi // page}.png")
    print(key, len(tiles), flush=True)
