"""The v1.35.103 release gate's hair fix for the cells the owner named (2026-12-08): hair marked as skin comes out.

The owner, 2026-12-07/08: pale blond, cream and gray hair was toned as skin in VV2 women's old heads rows 23-27 (a dark
block in the hair of a back view, the top of a head), VV3 women's old heads row 26 frame 1, VV4 BigHeads10 row 28
frame 5 and VV5 BigHeads10 row 24 frame 3.  The hair there is the color of the skin, so it comes out by anatomy, from
the eyes (skin_anatomy.eye_whites and eyeish), not by color:

  above the eyes   the forehead reaches at most FORE x (chin - eye top) up and SIDE x the eyes' span past them;
  beside the face  the face reaches at most REACH x (chin - eye top) past the eyes on either side, and at the eyes'
                   rows and above no farther out than the face below the eyes (+ SIDE x the eyes' span);
  the hair         the hair joined to the cap (skin_anatomy.hair_region, weighed against the face below the eyes);
  apart            a piece of the mark not touching the eyes (2 pixels round them) is hair (a patch in the bangs);
  no eye           a back view: only the cheek on the head's edge (EDGE pixels in from the outline) is skin.

Only mark pixels in the named cells come out; nothing is added, and no other cell is touched.  Every tone layer loses
the same pixels, and the manifest is pinned again.

    python scripts/skin_gate_hair_named_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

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
FORE = 0.5      # the forehead's height over the eyes, at most, as a share of eye top to chin
SIDE = 0.25     # how far the forehead (and the face at the eyes' rows) reaches past the eyes, as a share of their span
REACH = 0.7     # how far the face reaches past the eyes on either side, as a share of eye top to chin
EDGE = 4        # a back view: the cheek is this many pixels in from the head's outline
# (game, sheet, row, frame or None for the whole row): the owner's named cells
NAMED = [(2, "female_heads_old", r, None) for r in range(23, 28)] + [
    (3, "female_heads_old", 26, 1), (4, "BigHeads10", 28, 5), (5, "BigHeads10", 24, 3)]


def hair(lc, op, m, big):
    """The marked pixels of one head frame that are hair."""
    eyes = SA.eye_whites(lc, op, big) | SA.eyeish(lc, op, big)
    if m.sum() < 15:
        return np.zeros_like(m)
    if not eyes.any():
        edge = ndimage.binary_dilation(~op, np.ones((1, 2 * EDGE + 1), bool))
        return m & ~edge
    ys, xs = np.nonzero(eyes)
    ey0, ey1, ex0, ex1 = ys.min(), ys.max(), xs.min(), xs.max()
    pieces, _n = ndimage.label(m, N8)
    face = pieces == np.argmax(np.bincount(pieces.ravel())[1:]) + 1
    chin = np.nonzero(face.any(1))[0].max()
    up = int(round(FORE * (chin - ey0)))
    side = int(round(SIDE * (ex1 - ex0 + 1)))
    reach = int(round(REACH * (chin - ey0)))
    yy, xx = np.mgrid[:m.shape[0], :m.shape[1]]
    beyond = (yy < ey0) & ((yy < ey0 - up) | (xx < ex0 - side) | (xx > ex1 + side))
    low = face & (yy > ey1)
    if low.any():
        lx = np.nonzero(low.any(0))[0]
        beyond |= (yy <= ey1) & ((xx < lx.min() - side) | (xx > lx.max() + side))
    beyond |= (xx < ex0 - reach) | (xx > ex1 + reach)
    cut = m & beyond
    cut |= m & SA.hair_region(lc, op, m & ~beyond & (yy > ey1), eyes)
    rest = m & ~cut
    lab, k = ndimage.label(rest, N8)
    if k:
        near = np.unique(lab[ndimage.binary_dilation(eyes, N8, iterations=2)])
        near = near[near > 0]
        if not len(near):
            near = [np.argmax(np.bincount(lab.ravel())[1:]) + 1]
        cut |= rest & ~np.isin(lab, near)
    return cut


def fix_sheet(game, stem, marks):
    """The sheet's new mark, its alpha and the pixels taken out."""
    a = E.stock(game, stem)
    op = a[..., 3] > 0
    m = (np.array(Image.open(marks / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0) & op
    cw, ch = E.art.spec_named(game, f"{stem}.png")["cell"]
    lc = E.S.lab(a)
    take = np.zeros_like(m)
    for g, s_, row, frame in NAMED:
        if (g, s_) != (game, stem):
            continue
        for c in range(a.shape[1] // cw):
            if frame is not None and c != frame:
                continue
            s = (slice(row * ch, row * ch + ch), slice(c * cw, c * cw + cw))
            take[s] = hair(lc[s], op[s], m[s], cw >= 80)
    return m & ~take, a[..., 3], take


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    E.S.IMAGES, E.S.MARKS = args.images, args.marks
    for game, stem in sorted({(g, s) for g, s, _r, _f in NAMED}):
        new, _alpha, take = fix_sheet(game, stem, args.marks)
        print(f"vv{game} {stem}: {int(take.sum())} hair pixels out", flush=True)
        if args.write and take.any():
            out = args.marks / f"vv{game}" / stem
            Image.fromarray(E.S.white(np.where(new, 255, 0).astype(np.uint8))).save(out / "mask.png")
            for tone in range(1, E.TONES + 1):
                path = out / f"skin_{tone:02d}.png"
                if path.is_file():
                    old = np.array(Image.open(path).convert("RGBA"))[..., 3]
                    Image.fromarray(E.S.white(np.where(take, 0, old).astype(np.uint8))).save(path)
    if args.write:
        E.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
