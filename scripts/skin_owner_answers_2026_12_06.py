"""The owner's answers of 2026-12-06 on the release gate's "Left to the owner" bodies, put into the masks.

Each person's rule is written for that person's own art and applies to every frame of every sheet the person is
in (bodies, the other walk sheet, actions and the big Change Appearance body), never to anyone else:

  VV5 man 18  "he is wearing a medallion around his neck with a sleeveless tank top. you accidentally colored in
              the gold beads on his neck": the gold beads (yellower than his skin and darker than its lit middle)
              come out of the neck and shoulder band; his bare shoulders, arms and neck are filled up to the beads
              and the tank top.  The tank top stays untoned; the shins are left as they are.
  VV1/VV2 man 3  "looks ok except his brown clothed- shoulders are colored on accident": the brown cloth over his
              shoulders comes out (VV1: the brown cape; VV2: the brown cloth between the orange bands).  The
              leopard bands stay as they were.
  VV4 man 28  "that is a fur band. but you forgot to color the skin around the cream-colored feathers around his
              neck": skin-colored pixels around the cream feathers go in; the feathers and the fur band below
              the knee stay untoned.
  VV2 woman 20  "that half-toned leg is skin needs to be fixed" and "you also accidentally colored the dress a
              tiny bit in frame 6": the shaded leg under the skirt is filled from the toned leg; the red and pink
              dress comes out wherever it was toned.
  VV2 man 23  "he's wearing an entire shirt and pants but there's a little bit of accidental coloring on the
              belt": the white shirt and the tan belt come out; his hands, neck and feet stay.

    python scripts/skin_owner_answers_2026_12_06.py --images <folder with "Virtual Villagers - <title>/Images">
           [--write]

See docs/skin-tones/owner-answers-2026-12-06.md.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import skin_release_gate as G  # noqa: E402

S = G.S
N8 = np.ones((3, 3), bool)
N4 = ndimage.generate_binary_structure(2, 1)
GROW_ROUNDS = 6


def _grow(m, cand, rounds=GROW_ROUNDS, structure=N8):
    """Add candidate pixels touching the mark, a ring at a time."""
    for _ in range(rounds):
        add = cand & ~m & ndimage.binary_dilation(m, structure)
        if not add.any():
            break
        m = m | add
    return m


def _top(op):
    """The body's top row: of its largest piece, so a stray speck from the row above never counts."""
    lab_, n = ndimage.label(op, N8)
    if not n:
        return 0
    big = 1 + int(np.argmax(ndimage.sum(op, lab_, range(1, n + 1))))
    return int(np.nonzero((lab_ == big).any(1))[0][0])


def man18(h, c, L, op, m, s):
    """VV5 man 18: gold beads out of the neck band; bare shoulders, arms and neck in."""
    band = np.zeros_like(op)
    band[:_top(op) + 14 * s] = True
    # the strands, and the saturated gold pendant (lit or not)
    beads = band & (h >= 83) & (((L < 86) & (c < 16)) | (c >= 12))
    m = m & ~beads
    skin = op & band & ~beads & (((h >= 58) & (h < 83) & (c >= 8) & (L >= 62)) |
                                 ((h >= 83) & (L >= 88) & (c >= 8) & (c < 12)))
    return _grow(m, skin)


def man3_vv1(h, c, L, op, m, s):
    """VV1 man 3: the brown cape over his shoulders out; never the skin's own outline beside lit skin."""
    band = np.zeros_like(op)
    band[:_top(op) + 16 * s] = True
    lit = (h >= 60) & (L >= 70) & (c >= 8)
    cape = band & (h < 57) & (L < 66) & ~ndimage.binary_dilation(lit, N4)
    return m & ~cape


def man3_vv2(h, c, L, op, m, s):
    """VV2 man 3: the brown cloth over his shoulders out; the orange leopard bands stay."""
    band = np.zeros_like(op)
    band[:_top(op) + 12 * s] = True
    cloth = band & (c < 9.5) & (L < 67)
    return m & ~cloth


def man28(h, c, L, op, m, s):
    """VV4 man 28: the skin around his cream neck feathers in; feathers and the fur band stay out."""
    skin = op & ~m & (h >= 64) & (h <= 88.5) & (c >= 9) & (L >= 62)
    # a patch of skin between the feathers, never a lone warm speck of feather shading
    lab_, n = ndimage.label(skin, N8)
    touch = ndimage.binary_dilation(m, N8)
    keep = [i for i in range(1, n + 1)
            if (z := int((lab_ == i).sum())) >= 6 or (z >= 3 and (touch & (lab_ == i)).any())]
    return m | np.isin(lab_, keep)


def woman20(h, c, L, op, m, s):
    """VV2 woman 20: the red and pink dress out; the shaded leg under the skirt in, from the toned leg."""
    dress = (h < 52) & (L >= 50) & (c >= 5)
    m = m & ~dress
    low = np.zeros_like(op)
    low[_top(op) + 12 * s:] = True
    leg = op & low & ~dress & (h >= 55) & (h <= 100) & (c >= 7) & (L >= 45)
    return _grow(m, leg)


def man23(h, c, L, op, m, s):
    """VV2 man 23: the white shirt and the tan belt out; hands, neck and feet stay."""
    m = m & ~(c < 3)
    tan = op & ~m & (h >= 60) & (h <= 80) & (c >= 4) & (c <= 11) & (L >= 40) & (L <= 82)
    lab_, n = ndimage.label(tan, N8)
    sizes = ndimage.sum(tan, lab_, range(1, n + 1)) if n else []
    belt = np.isin(lab_, [i + 1 for i, z in enumerate(sizes) if z >= 8])
    for _ in range(2):
        near = m & ndimage.binary_dilation(belt, N4) & (c <= 9) & (L < 80) & (h >= 55) & (h <= 85)
        if not near.any():
            break
        m = m & ~near
        belt = belt | near
    return m


# person: (rule, [(game, sheet, row[, frames])])  -- row is the sheet's own row (body = 10 * block + row); a big
# Change Appearance body row holds the man in frame 0 and the woman of the same number in frame 1
PEOPLE = {
    "VV5 man 18": (man18, [("vv5", "male_bodies01", 8), ("vv5", "male_bodies11", 8), ("vv5", "male_actions01", 8),
                           ("vv5", "BigBodies", 18, (0,))]),
    "VV1 man 3": (man3_vv1, [("vv1", "male_bodies00", 3), ("vv1", "male_bodies10", 3), ("vv1", "male_actions00", 3)]),
    "VV2 man 3": (man3_vv2, [("vv2", "male_bodies00", 3), ("vv2", "male_bodies10", 3), ("vv2", "male_actions00", 3)]),
    "VV4 man 28": (man28, [("vv4", "male_bodies02", 8), ("vv4", "male_bodies12", 8), ("vv4", "male_actions02", 8),
                           ("vv4", "BigBodies", 28, (0,))]),
    "VV2 woman 20": (woman20, [("vv2", "female_bodies02", 0), ("vv2", "female_bodies12", 0),
                               ("vv2", "female_actions02", 0)]),
    "VV2 man 23": (man23, [("vv2", "male_bodies02", 3), ("vv2", "male_bodies12", 3), ("vv2", "male_actions02", 3)]),
}


def fix_row(rule, lc, A, m, cw, ch, row, s, frames=None):
    """Apply one person's rule to every frame of a sheet row; returns (frames changed, pixels out, pixels in)."""
    ys = slice(row * ch, (row + 1) * ch)
    changed, out_n, in_n = 0, 0, 0
    for col in range(A.shape[1] // cw):
        if frames is not None and col not in frames:
            continue
        xs = slice(col * cw, (col + 1) * cw)
        op = A[ys, xs] > 0
        if not op.any():
            continue
        cell = lc[ys, xs]
        h = G._hue(cell)
        c = np.hypot(cell[..., 1], cell[..., 2]) * 100
        L = cell[..., 0] * 100
        old = m[ys, xs] & op
        new = rule(h, c, L, op, old, s) & op
        if (new != old).any():
            changed += 1
            out_n += int((old & ~new).sum())
            in_n += int((new & ~old).sum())
            m[ys, xs] = new | (m[ys, xs] & ~op)
    return changed, out_n, in_n


def run(marks, write=False):
    report = []
    sheets: dict = {}
    for person, (rule, where) in PEOPLE.items():
        for game, stem, row, *frames in where:
            sheets.setdefault((game, stem), []).append((person, rule, row, frames[0] if frames else None))
    for (game, stem), jobs in sheets.items():
        if not (marks / game / stem / "mask.png").exists():
            continue
        a = G.stock(game, stem)
        A = a[..., 3]
        (cw, ch), _ = G.cell_of(game, stem)
        if A.shape[0] < ch:
            continue
        lc = S.lab(a)
        m = np.array(Image.open(marks / game / stem / "mask.png").convert("RGBA"))[..., 3] > 0
        s = 2 if stem.startswith("Big") else 1
        for person, rule, row, frames in jobs:
            if (row + 1) * ch > A.shape[0]:
                continue
            report.append((person, game, stem, row) + fix_row(rule, lc, A, m, cw, ch, row, s, frames))
        if write:
            for leaf, alpha in G.full_marks(m, A).items():
                Image.fromarray(S.white(alpha)).save(marks / game / stem / leaf)
    if write:
        S.skin_tone_sheets.write_manifest(marks)
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    S.IMAGES, S.MARKS = args.images, args.marks
    for person, game, stem, row, frames, o, i in run(args.marks, args.write):
        print(f"{person}: {game} {stem} row {row}: {frames} frames, {o} out, {i} in", flush=True)


if __name__ == "__main__":
    main()
