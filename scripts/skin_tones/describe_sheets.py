"""Pictures for describing every outfit and head of a game, numbered, and sprite matching between games.

This is the tool used on 2026-12-03 to get the owner's plain-word descriptions of every outfit and head
(docs/skin-tones/outfit-and-head-descriptions.md; workflow in docs/skin-tones/WORKFLOW.md).

Commands (game art is never in the repository: pass the game's own Images folder):

  overview  --game VV1 --images <Images> --out <folder>
      VV: every outfit (one row number across <sex>_bodies0X / <sex>_actions0X, X = block of 10 rows) and every
      head row of <sex>_heads / _heads_old / _heads00 / _heads10, numbered, one picture each:
      "<GAME> 1 - all outfits.png", "<GAME> 2 - all men's heads.png", "<GAME> 3 - all women's heads.png".

  vf-overview --game VF1 --images <Images> --out <folder>
      VF (50 rows a sheet; bodies00 32 columns, heads00 12): "<GAME> 1a - men's outfits.png",
      "<GAME> 1b - women's outfits.png", "<GAME> 2 - men's heads.png", "<GAME> 3 - women's heads.png".

  match --game VV3 --images <Images> --earlier VV1=<Images> VV2=<Images> [--out <folder>]
      Finds each outfit and young head of the game that is the same sprite as one in an earlier game
      (shift up to 3 px either way, colour difference up to 40 per channel, score = share of visible pixels
      that agree, minimum over the compared frames; >= 0.97 = the same sprite). Prints "SAME ..." lines and the
      NEW lists; with --out, writes pictures of only the new ones ("... (new ones only).png").

  vf-match --images <VF2 Images> --earlier <VF1 Images>
      The same for VF2 against VF1 (bodies00 columns 0, 8, 16, 24; heads00 columns 0, 4, 8).
      (On 2026-12-03 it found NO matches: VF2's people are all its own art.)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

CW, CH = 40, 65          # VV cell size
GREY = (150, 150, 150)
THRESHOLD = 0.97


def font(size):
    for name in ("arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def load(images: Path, stem: str):
    p = images / f"{stem}.png"
    return np.array(Image.open(p).convert("RGBA")) if p.is_file() else None


def grid(title, sections, per_row, z=3):
    """sections: [(heading, [(label, [cells])])] -> one picture, game art on grey, big red numbers."""
    big, lab = font(30), font(26)
    tiles = [(c, sum(x.shape[1] * z for x in c) + 6 * (len(c) - 1), max(x.shape[0] for x in c) * z)
             for _, items in sections for _, c in items]
    tw = max(t[1] for t in tiles) + 24
    th = max(t[2] for t in tiles) + 40
    rows = sum(-(-len(items) // per_row) for _, items in sections)
    w = per_row * tw + 20
    h = 60 + len(sections) * 50 + rows * th + 20
    im = Image.new("RGB", (w, h), GREY)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 50), fill=(255, 255, 255))
    d.text((10, 10), title, fill=(0, 0, 0), font=big)
    y = 60
    for heading, items in sections:
        d.rectangle((0, y, w, y + 42), fill=(235, 235, 235))
        d.text((10, y + 6), heading, fill=(0, 0, 0), font=big)
        y += 50
        for i, (label, cells) in enumerate(items):
            x, yy = 10 + (i % per_row) * tw, y + (i // per_row) * th
            d.rectangle((x, yy, x + 70, yy + 32), fill=(255, 255, 255))
            d.text((x + 6, yy + 2), label, fill=(200, 0, 0), font=lab)
            cx = x
            for c in cells:
                cell = Image.fromarray(c)
                cell = cell.resize((cell.width * z, cell.height * z), Image.NEAREST)
                im.paste(cell, (cx, yy + 36), cell)
                cx += c.shape[1] * z + 6
        y += -(-len(items) // per_row) * th
    return im


def crop_rows(cells):
    al = np.concatenate([c[..., 3] for c in cells], 1)
    ys = np.nonzero((al > 60).sum(1) > 2)[0]
    if not len(ys):
        return None
    t, b = max(0, ys.min() - 2), ys.max() + 3
    return [c[t:b] for c in cells]


# ------------------------------------------------------------------ VV
def vv_outfit_cells(images, sex, n):
    block, row = divmod(n, 10)
    cells = []
    for stem, cols in ((f"{sex}_bodies0{block}", (8, 0, 4)), (f"{sex}_actions0{block}", (0,))):
        a = load(images, stem)
        if a is None:
            continue
        cells += [a[row * CH:(row + 1) * CH, c * CW:(c + 1) * CW] for c in cols]
    return [c for c in cells if c[..., 3].any()]


def vv_outfits(images):
    out = {}
    for sex in ("male", "female"):
        for block in range(5):
            b = load(images, f"{sex}_bodies0{block}")
            if b is None:
                break
            for row in range(b.shape[0] // CH):
                out[(sex, block * 10 + row)] = b[row * CH:(row + 1) * CH]
    return out


def vv_heads(images):
    out = {}
    for sex in ("male", "female"):
        for y in ("heads", "heads00"):           # the young sheet: heads (VV1-3) or heads00 (VV4-5)
            a = load(images, f"{sex}_{y}")
            if a is None:
                continue
            for r in range(a.shape[0] // CH):
                band = a[r * CH:(r + 1) * CH]
                if band[..., 3].any():
                    out[(sex, r)] = band
            break
    return out


def head_items(a, rows=None):
    items = []
    for r in range(a.shape[0] // CH) if rows is None else rows:
        band = a[r * CH:(r + 1) * CH]
        cells = [band[:, c * CW:(c + 1) * CW] for c in range(a.shape[1] // CW)]
        cells = [c for c in cells if c[..., 3].any()]
        cc = crop_rows(cells) if cells else None
        if cc:
            items.append((str(r), cc))
    return items


def cmd_overview(a):
    g, images, out = a.game.upper(), Path(a.images), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sections = []
    for sex, who in (("male", "MEN'S OUTFITS"), ("female", "WOMEN'S OUTFITS")):
        items = [(str(n), vv_outfit_cells(images, sex, n)) for (s, n) in sorted(vv_outfits(images)) if s == sex]
        sections.append((who, [i for i in items if i[1]]))
    grid(f"{g}: every outfit, numbered (men's, then women's)", sections, 5).save(out / f"{g} 1 - all outfits.png")
    for sex, who, n in (("male", "MEN'S", "2"), ("female", "WOMEN'S", "3")):
        secs = []
        for stem, name in ((f"{sex}_heads", "HEADS"), (f"{sex}_heads_old", "OLD HEADS"),
                           (f"{sex}_heads00", "HEADS (sheet 00)"), (f"{sex}_heads10", "HEADS (sheet 10)")):
            arr = load(images, stem)
            if arr is not None:
                secs.append((f"{who} {name}", head_items(arr)))
        grid(f"{g}: every {who.lower()} head, numbered", secs, 2).save(
            out / f"{g} {n} - all {'men' if sex == 'male' else 'women'}'s heads.png")
    print(out)


def same(x, y, tol=40):
    if x.shape != y.shape:
        return 0.0
    x = x.astype(int)
    best = 0.0
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            b = np.roll(np.roll(y, dy, 0), dx, 1).astype(int)
            vis = (x[..., 3] > 0) | (b[..., 3] > 0)
            if vis.any():
                best = max(best, float(((np.abs(x - b).max(-1) <= tol) & vis).sum() / vis.sum()))
    return best


def best_match(mine, theirs, cols, cw):
    res = {}
    for k, v in mine.items():
        sc = [(min(same(v[:, c * cw:(c + 1) * cw], v1[:, c * cw:(c + 1) * cw]) for c in cols), g, k1[1])
              for (g, k1), v1 in theirs.items() if k1[0] == k[0]]
        res[k] = max(sc) if sc else (0.0, None, None)
    return res


def cmd_match(a):
    g, images = a.game.upper(), Path(a.images)
    earlier = dict(e.split("=", 1) for e in a.earlier)
    eo = {(n.upper(), k): v for n, p in earlier.items() for k, v in vv_outfits(Path(p)).items()}
    eh = {(n.upper(), k): v for n, p in earlier.items() for k, v in vv_heads(Path(p)).items()}
    new = {"outfit": {"male": [], "female": []}, "head": {"male": [], "female": []}}
    for kind, m in (("outfit", best_match(vv_outfits(images), eo, (8, 0, 4), CW)),
                    ("head", best_match(vv_heads(images), eh, (0, 3), CW))):
        for k, (s, eg, n) in sorted(m.items()):
            if s >= THRESHOLD:
                print(f"SAME {k[0]} {kind} {k[1]} = {eg} {n} ({s:.3f})")
            else:
                new[kind][k[0]].append(k[1])
    print("NEW", new)
    if not a.out:
        return
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    secs = [(f"{who} (new in {g})", [(str(n), vv_outfit_cells(images, sex, n)) for n in new["outfit"][sex]])
            for sex, who in (("male", "MEN'S OUTFITS"), ("female", "WOMEN'S OUTFITS")) if new["outfit"][sex]]
    if secs:
        grid(f"{g}: only the outfits not already in earlier games", secs, 5).save(
            out / f"{g} 1 - outfits to describe (new ones only).png")
    for sex, who, n in (("male", "MEN'S", "2"), ("female", "WOMEN'S", "3")):
        stem = next((f"{sex}_{y}" for y in ("heads", "heads00") if load(images, f"{sex}_{y}") is not None), None)
        if stem and new["head"][sex]:
            grid(f"{g}: {who.lower()} young heads not already in earlier games ({stem})",
                 [(f"{who} HEADS", head_items(load(images, stem), new["head"][sex]))], 2).save(
                out / f"{g} {n} - {'men' if sex == 'male' else 'women'}'s young heads to describe (new only).png")


# ------------------------------------------------------------------ VF
def vf_rows(images, name, cols, pick, rows=50):
    p = images / name
    if not p.is_file():
        return None
    arr = np.array(Image.open(p).convert("RGBA"))
    cw, ch = arr.shape[1] // cols, arr.shape[0] // rows
    out = {}
    for r in range(rows):
        cells = [arr[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] for c in pick]
        if any(c[..., 3].any() for c in cells):
            out[r] = cells
    return out


def cmd_vf_overview(a):
    g, images, out = a.game.upper(), Path(a.images), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for sex, who in (("male", "MEN'S"), ("female", "WOMEN'S")):
        rows = vf_rows(images, f"{sex}_bodies00.png", 32, (0, 8, 16, 24))
        items = [(str(r), cc) for r, cs in rows.items() for cc in [crop_rows([c for c in cs if c[..., 3].any()])] if cc]
        grid(f"{g}: {who.lower()} outfits", [(f"{who} OUTFITS", items)], 5, z=2).save(
            out / f"{g} 1{'a' if sex == 'male' else 'b'} - {'men' if sex == 'male' else 'women'}'s outfits.png")
        rows = vf_rows(images, f"{sex}_heads00.png", 12, range(0, 12, 2))
        items = [(str(r), cc) for r, cs in rows.items() for cc in [crop_rows([c for c in cs if c[..., 3].any()])] if cc]
        grid(f"{g}: {who.lower()} heads (sheet 00)", [(f"{who} HEADS", items)], 3, z=2).save(
            out / f"{g} {'2' if sex == 'male' else '3'} - {'men' if sex == 'male' else 'women'}'s heads.png")
    print(out)


def cmd_vf_match(a):
    mine, theirs = Path(a.images), Path(a.earlier[0])
    for kind, name, cols, pick in (("outfit", "{}_bodies00.png", 32, (0, 8, 16, 24)),
                                   ("head", "{}_heads00.png", 12, (0, 4, 8))):
        for sex in ("male", "female"):
            x, y = vf_rows(mine, name.format(sex), cols, pick), vf_rows(theirs, name.format(sex), cols, pick)
            if x is None or y is None:
                print("missing", kind, sex)
                continue
            new = []
            for r, cs in x.items():
                s, r1 = max((min(same(p, q) for p, q in zip(cs, cs1)), r1) for r1, cs1 in y.items())
                if s >= THRESHOLD:
                    print(f"SAME {sex} {kind} {r} = earlier {r1} ({s:.3f})")
                else:
                    new.append(r)
            print(f"NEW {sex} {kind}: {new}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("overview", "vf-overview"):
        s = sub.add_parser(name)
        s.add_argument("--game", required=True)
        s.add_argument("--images", required=True)
        s.add_argument("--out", required=True)
    s = sub.add_parser("match")
    s.add_argument("--game", required=True)
    s.add_argument("--images", required=True)
    s.add_argument("--earlier", nargs="+", required=True, help="GAME=<Images folder> ...")
    s.add_argument("--out")
    s = sub.add_parser("vf-match")
    s.add_argument("--images", required=True)
    s.add_argument("--earlier", nargs=1, required=True)
    a = p.parse_args()
    {"overview": cmd_overview, "vf-overview": cmd_vf_overview, "match": cmd_match, "vf-match": cmd_vf_match}[a.cmd](a)


if __name__ == "__main__":
    main()
