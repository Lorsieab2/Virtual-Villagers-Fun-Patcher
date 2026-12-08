"""The v1.35.103 release gate's triage (2026-12-08): what the 12-05 gate script would still change, sorted by eye.

Run again (dry), scripts/skin_release_gate.py lists 284 items; 190 would still change something, because each of its
fills and cuts grows from the mark it is given (it was written to run once).  Each was looked at beside the game art
(art | mark | what it would take out | what it would put in):

  real     brows and hair strands over the BigHeads' foreheads and cheeks (VV5 BigHeads00 rows 8, 17, 18, 24, 28;
           BigHeads10 rows 5, 8, 10, 18, 23, 24), two eye-white pixels (VV2 men's heads row 7): the gate's own pixels
           come out (OUT, listed here, not re-run).
           VV2 men's old heads row 12: the gate saw a few pixels of a bigger fault, a gray-brown hair patch on the side
           of the head toned as skin.  The patch comes out whole (GRAY: every marked piece of GRAY_MIN or more pixels
           under GRAY_C chroma; the face there is 0.07-0.11).
           VV2 women's old heads row 26 frames 2 and 3: the 12-08 hair pass took the lower face (the cheek, the jaw)
           with the hair; the gate's fill saw part of it.  The face goes back (BACK).
  false    every other fill, free and chin item: the pixels it would add are brows, lips, the lash line, the hairline
           and hair of the skin's color, the neck under blond curls, straw skirts and fur (the 12-07 feature rules and
           the 12-08 brows and hair passes took them out on purpose); the body cloth items: the pixels it would take
           are the skin's own shaded edge beside a strap, a necklace or a sleeve.

Nothing else changes.  Every tone layer follows the mask at these pixels, and the manifest is pinned again.  The
lists are fixed, so a second run changes nothing.

    python scripts/skin_gate_triage_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

See docs/skin-tones/release-gate-2026-12-05.md.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import skin_anatomy as SA  # noqa: E402
import skin_gate_eyes_2026_12_07 as E  # noqa: E402

N8 = np.ones((3, 3), bool)
GRAY_C, GRAY_MIN = 0.06, 5
GRAY = [(2, "male_heads_old", 12)]       # (game, sheet, row): every frame
# (game, sheet, row, frame): pixels (y, x in the cell) out of the mark
OUT = {
    (2, "male_heads", 7, 4): [(16, 29)],
    (2, "male_heads", 7, 5): [(25, 26)],
    (5, "BigHeads00", 8, 3): [(35, 42), (35, 47)],
    (5, "BigHeads00", 8, 4): [(32, 47), (34, 49), (37, 36)],
    (5, "BigHeads00", 8, 5): [(35, 34), (35, 39), (42, 27)],
    (5, "BigHeads00", 17, 0): [(28, 46), (34, 36), (35, 36), (37, 41)],
    (5, "BigHeads00", 17, 2): [(12, 29), (12, 31), (28, 35), (34, 43)],
    (5, "BigHeads00", 18, 2): [(38, 33)],
    (5, "BigHeads00", 18, 5): [(41, 37), (41, 38), (42, 38)],
    (5, "BigHeads00", 24, 0): [(38, 52)],
    (5, "BigHeads00", 24, 5): [(48, 25)],
    (5, "BigHeads00", 28, 3): [(33, 45), (33, 46), (34, 44), (34, 47), (34, 51), (35, 56), (36, 53), (36, 54), (37, 41),
                               (37, 43), (37, 44), (37, 48), (37, 49), (37, 54), (38, 41), (38, 42), (38, 43), (38, 50),
                               (38, 51), (38, 52), (38, 53), (39, 39), (39, 40), (39, 41), (51, 36), (55, 53), (56, 52),
                               (57, 52), (59, 39), (59, 40)],
    (5, "BigHeads00", 28, 4): [(34, 30), (35, 32), (35, 42), (35, 47), (36, 32), (36, 38), (36, 39), (36, 43), (36, 46),
                               (36, 47), (36, 48), (37, 32), (41, 32), (41, 56), (47, 32), (48, 32), (49, 32), (52, 28),
                               (52, 56), (53, 29)],
    (5, "BigHeads00", 28, 5): [(35, 38), (35, 39), (36, 33), (36, 34), (36, 37), (36, 40), (37, 35), (37, 46), (40, 27),
                               (53, 48), (57, 31), (58, 32), (59, 32), (61, 44), (61, 45)],
    (5, "BigHeads10", 5, 0): [(41, 38)],
    (5, "BigHeads10", 5, 1): [(30, 47)],
    (5, "BigHeads10", 5, 2): [(20, 37), (38, 31), (38, 32)],
    (5, "BigHeads10", 8, 3): [(35, 42), (35, 47)],
    (5, "BigHeads10", 8, 5): [(35, 34), (35, 39), (36, 45), (42, 27)],
    (5, "BigHeads10", 10, 3): [(36, 38), (36, 39)],
    (5, "BigHeads10", 18, 0): [(36, 40), (36, 41), (36, 42), (37, 42)],
    (5, "BigHeads10", 23, 2): [(40, 52)],
    (5, "BigHeads10", 24, 2): [(26, 47), (27, 48)],
    (5, "BigHeads10", 24, 3): [(33, 43), (33, 44), (33, 45), (33, 46), (33, 49), (33, 52), (34, 48), (34, 49), (34, 51),
                               (35, 38), (35, 50), (35, 51), (36, 39), (36, 50), (36, 51), (36, 52), (37, 43), (38, 43),
                               (38, 46), (39, 34), (39, 40), (39, 41), (39, 42), (40, 33), (45, 50), (52, 49), (54, 48),
                               (55, 47), (56, 46)],
    (5, "BigHeads10", 24, 5): [(33, 26), (33, 29), (33, 32), (33, 33), (33, 34), (34, 27), (34, 29), (34, 30), (34, 32),
                               (34, 42), (34, 43), (34, 44), (35, 27), (35, 28), (35, 43), (35, 44), (35, 47), (36, 26),
                               (36, 27), (36, 28), (36, 47), (37, 35), (37, 47), (38, 32), (38, 35), (38, 47), (39, 36),
                               (39, 37), (39, 44), (39, 47), (42, 25), (43, 23), (43, 25), (44, 25), (45, 28), (47, 48),
                               (48, 48), (50, 48), (51, 48), (51, 51), (52, 25), (52, 26), (52, 48)],
}
# (game, sheet, row, frame): pixels (y, x in the cell) back into the mark
BACK = {
    (2, "female_heads_old", 26, 2): [(19, 22), (21, 25), (21, 26), (21, 27), (22, 25), (22, 26), (22, 27), (23, 25),
                                     (23, 26), (23, 27), (24, 25), (24, 26), (25, 25), (25, 26), (26, 25)],
    (2, "female_heads_old", 26, 3): [(21, 19), (22, 18), (22, 19), (22, 20), (22, 21), (22, 22), (22, 23), (22, 24),
                                     (23, 18), (23, 19), (23, 20), (23, 21), (23, 22), (23, 23), (24, 18), (24, 19),
                                     (24, 20), (24, 21), (24, 22), (24, 23), (25, 18), (25, 19), (25, 20), (25, 21),
                                     (25, 22), (26, 19), (26, 20), (26, 21), (27, 20), (27, 21)],
}


def gray_patches(lc, m):
    """The marked pieces of one frame under GRAY_C chroma, GRAY_MIN pixels or more."""
    _L, C, _H = SA.oklch(lc)
    lab, n = ndimage.label(m & (C < GRAY_C), N8)
    sizes = np.bincount(lab.ravel())
    return np.isin(lab, [k for k in range(1, n + 1) if sizes[k] >= GRAY_MIN])


def changes(game, stem, marks):
    """(take, put) for one sheet."""
    a = E.stock(game, stem)
    op = a[..., 3] > 0
    m = (np.array(Image.open(marks / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0) & op
    cw, ch = E.art.spec_named(game, f"{stem}.png")["cell"]
    take, put = np.zeros_like(m), np.zeros_like(m)
    for (g, s, row, col), px in OUT.items():
        if (g, s) == (game, stem):
            for y, x in px:
                take[row * ch + y, col * cw + x] = True
    for (g, s, row, col), px in BACK.items():
        if (g, s) == (game, stem):
            for y, x in px:
                put[row * ch + y, col * cw + x] = True
    for g, s, row in GRAY:
        if (g, s) == (game, stem):
            lc = E.S.lab(a)
            for c in range(a.shape[1] // cw):
                sl = (slice(row * ch, row * ch + ch), slice(c * cw, c * cw + cw))
                take[sl] |= gray_patches(lc[sl], m[sl])
    return take & m, put & ~m & (a[..., 3] == 255)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    E.S.IMAGES, E.S.MARKS = args.images, args.marks
    sheets = sorted({(g, s) for g, s, _r, _c in OUT} | {(g, s) for g, s, _r, _c in BACK} | {(g, s) for g, s, _r in GRAY})
    for game, stem in sheets:
        take, put = changes(game, stem, args.marks)
        print(f"vv{game} {stem}: {int(take.sum())} out, {int(put.sum())} back", flush=True)
        if args.write and (take.any() or put.any()):
            folder = args.marks / f"vv{game}" / stem
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, E.TONES + 1)]:
                path = folder / leaf
                if path.is_file():
                    al = np.array(Image.open(path).convert("RGBA"))[..., 3]
                    al = np.where(take, 0, np.where(put, 255, al)).astype(np.uint8)
                    Image.fromarray(E.S.white(al)).save(path)
    if args.write:
        E.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
