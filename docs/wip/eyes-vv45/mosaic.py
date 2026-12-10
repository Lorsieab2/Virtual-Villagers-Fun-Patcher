"""Pages: stock | Ebony before | after | Porcelain before | after | Ebony after zoomed on the eyes (centered on the
iris centers).  Changed pixels outlined on stock (magenta toned now, cyan untoned now).
    python -B mosaic.py <repo> <npz dir> <out dir> [--first game:stem:row:frame] [--marks dir] [--per N]
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

args = sys.argv[1:]
first_key = None
if "--first" in args:
    i = args.index("--first")
    k = args[i + 1].split(":")
    first_key = (k[0], k[1], int(k[2]), int(k[3]))
    del args[i:i + 2]
MARKS = None
if "--marks" in args:
    i = args.index("--marks")
    MARKS = Path(args[i + 1])
    del args[i:i + 2]
PER = 6
if "--per" in args:
    i = args.index("--per")
    PER = int(args[i + 1])
    del args[i:i + 2]
repo, dry, outd = Path(args[0]).resolve(), Path(args[1]), Path(args[2])
for p in ("src", "scripts"):
    sys.path.insert(0, str(repo / p))
import skin_release_gate as G  # noqa: E402
import vv_skin_tone_art as art  # noqa: E402
import vv_skin_tones as T  # noqa: E402

G.S.IMAGES = repo / "research" / "game-images"
MARKS = MARKS or repo / "assets/skin_tones/owner_edits"
outd.mkdir(parents=True, exist_ok=True)
order = ["vv4_male_heads10", "vv4_male_heads00", "vv4_female_heads00", "vv4_female_heads10", "vv4_BigHeads00",
         "vv4_BigHeads10", "vv5_male_heads00", "vv5_male_heads10", "vv5_female_heads00", "vv5_female_heads10",
         "vv5_BigHeads00", "vv5_BigHeads10"]
pageno = 0
for key in order:
    npz = dry / f"{key}.npz"
    if not npz.exists():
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
    win = 30 if big else 16
    SC = 5 if big else 8
    zw = 20 if big else 10
    flat = [tuple(int(v) for v in p) for p in a.reshape(-1, 4)]
    sk10, so10 = art.painted_skin(art.read_rgba(MARKS / g / stem / "skin_10.png")[2], flat)
    sk1, so1 = art.painted_skin(art.read_rgba(MARKS / g / stem / "skin_01.png")[2], flat)
    tiles = []
    for row in sorted(set((np.nonzero(ch_)[0] // ch).tolist())):
        fst, lst = row * ch * W, (row + 1) * ch * W
        sheet = (W, ch, flat[fst:lst])
        ad = add[row * ch:(row + 1) * ch]
        rm = rem[row * ch:(row + 1) * ch]
        plus = {int(i) for i in np.flatnonzero(ad)}
        minus = {int(i) for i in np.flatnonzero(rm)}
        renders = []
        for tone, skin, soft in ((10, sk10, so10), (1, sk1, so1)):
            here = {i - fst for i in skin if fst <= i < lst}
            wts = {i - fst: s for i, s in soft.items() if fst <= i < lst}
            b = np.array(art.recolour(sheet, here, T.TONE_TABLE[tone - 1], ch, wts, lips=heads), np.uint8)
            wa = {k: v for k, v in wts.items() if k not in minus and k not in plus}
            af = np.array(art.recolour(sheet, (here - minus) | plus, T.TONE_TABLE[tone - 1], ch, wa, lips=heads),
                          np.uint8)
            renders += [b.reshape(ch, W, 4), af.reshape(ch, W, 4)]
        for f in range(W // cw):
            sl = (slice(row * ch, (row + 1) * ch), slice(f * cw, (f + 1) * cw))
            if not ch_[sl].any():
                continue
            cy_, cx_ = np.nonzero(ctr[sl])
            if cy_.size:
                cy, cx = int(round(cy_.mean())), int(round(cx_.mean()))
            else:
                yy, xx = np.nonzero(ch_[sl])
                cy, cx = int(round(yy.mean())), int(round(xx.mean()))
            y0 = min(max(cy - win // 2, 0), ch - win)
            x0 = min(max(cx - win // 2, 0), cw - win)
            imgs = [a[sl]] + [r[:, f * cw:(f + 1) * cw] for r in renders]
            n = len(imgs)
            t = Image.new("RGB", ((win + 1) * (n + 1) * SC, win * SC + 14), (255, 255, 255))
            for k, im in enumerate(imgs):
                bg = Image.new("RGBA", (cw, ch), (128, 160, 128, 255))
                p_ = Image.alpha_composite(bg, Image.fromarray(im)).crop((x0, y0, x0 + win, y0 + win))
                t.paste(p_.convert("RGB").resize((win * SC, win * SC), Image.NEAREST), (k * (win + 1) * SC, 14))
            zy0 = min(max(cy - zw // 2, 0), ch - zw)
            zx0 = min(max(cx - zw // 2, 0), cw - zw)
            bg = Image.new("RGBA", (cw, ch), (128, 160, 128, 255))
            ez = Image.alpha_composite(bg, Image.fromarray(imgs[2])).crop((zx0, zy0, zx0 + zw, zy0 + zw))
            t.paste(ez.convert("RGB").resize((win * SC, win * SC), Image.NEAREST), (n * (win + 1) * SC, 14))
            d = ImageDraw.Draw(t)
            for mp, col in ((ad, (255, 0, 255)), (rm, (0, 255, 255))):
                s2 = mp[y0:y0 + win, f * cw + x0:f * cw + x0 + win]
                for y, x in zip(*np.nonzero(s2)):
                    X, Y = x * SC, 14 + y * SC
                    d.rectangle((X, Y, X + SC - 1, Y + SC - 1), outline=col, width=1)
            d.text((2, 1), f"{g} {stem} r{row} f{f} (+{int(ad[:, f*cw:(f+1)*cw].sum())} "
                           f"-{int(rm[:, f*cw:(f+1)*cw].sum())}) stock|Eb bef|aft|Po bef|aft|Eb aft eyes",
                   fill=(0, 0, 0))
            tiles.append(((g, stem, row, f), t))
    if first_key:
        tiles.sort(key=lambda kt: kt[0] != first_key)
    per = max(1, 1600 // (tiles[0][1].width + 8))
    page = per * PER
    for pi in range(0, len(tiles), page):
        chunk = [t for _, t in tiles[pi:pi + page]]
        tw, th = max(t.width for t in chunk), max(t.height for t in chunk)
        out = Image.new("RGB", (per * (tw + 8), ((len(chunk) + per - 1) // per) * (th + 8)), (255, 255, 255))
        for k, t in enumerate(chunk):
            out.paste(t, ((k % per) * (tw + 8), (k // per) * (th + 8)))
        out.save(outd / f"{pageno:02d}_{g}_{stem}_p{pi // page}.png")
        pageno += 1
    print(g, stem, len(tiles), "frames", flush=True)
