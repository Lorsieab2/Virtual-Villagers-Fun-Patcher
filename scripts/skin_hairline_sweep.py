"""Every VV1-VV5 head toned up to the hairline (the owner's rule of 2026-12-06).

The owner, 2026-12-06: "its better to go up to the hairline and paint instead of trying to avoid it."  On every
head the skin mask goes all the way to the hair: an untoned pale band or gap between the forehead, temples,
sideburns, ears or nape and the hair is filled to the hair's edge, and a pixel or two into the hairline edge is
better than a gap.  Eyes, brows, lips and the hair itself stay untoned.

Per frame, an unmarked pixel touching the marked skin joins it (HAIRLINE_ROUNDS rings at most, so never more than
that far into the hair) when it is

  - as near the row's marked skin colors as HAIRLINE_NEAR (the pale band the earlier rules weighed against the
    hair and left out), or
  - a lit pixel of the skin's hue (the forehead's or the scalp's highlight under the hairline), or
  - on the face's outer edge with skin on 3 or more sides (the outline where the forehead meets the hair);

and never

  - an eye white or its rim, or a brow (the band just above the eyes, as wide as them, of another hue or more
    colorful than the lower face: skin_release_gate's own brow test);
  - a pixel the face closes all around (an eye, a mouth or a lip the mark goes around);
  - darker than the skin's middle by DARK (a pupil, a lash, a brow's or the hair's dark strands).

    python scripts/skin_hairline_sweep.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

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
import skin_anatomy as SA  # noqa: E402
import skin_release_gate as G  # noqa: E402

S, V = G.S, G.V
N8 = G.N8
HAIRLINE_ROUNDS = 2      # rings grown at most: never more than two pixels into the hair
HAIRLINE_NEAR = 0.09     # OKLab: this near the row's marked skin is the untoned band between face and hair
HAIRLINE_COLORFUL = 1.4  # never more colorful than the skin's middle by this (gold bands, beads, flowers)
HAIRLINE_BELOW, HAIRLINE_BELOW_BIG = 3, 6   # rows below the eyes the hairline may reach (heads, BigHeads)
GRAY_CHROMA = 0.02       # OKLab chroma below this is gray or white (hair, a beard), never skin
DARK = G.DARK
GAMES = ("vv1", "vv2", "vv3", "vv4", "vv5")


def head_sheets(marks):
    for game in GAMES:
        for d in sorted((marks / game).iterdir()):
            if d.is_dir() and "heads" in d.name.lower():
                yield game, d.name


def sweep_cell(lc, op, m, pal, big, bald=False, face_c=None, lit=False):
    """Grow one head frame's mark (in place) up to its hairline.  Returns pixels added."""
    lum = lc[..., 0]
    skin_all, mall, med = pal["all"], pal["med_all"], pal["med"]
    fh = float(np.degrees(np.arctan2(mall[2], mall[1])))
    medC = float(np.hypot(mall[1], mall[2]))
    eyes = SA.eye_whites(lc, op, big)
    brow = np.zeros_like(m)
    if eyes.any():
        ey, ex = np.nonzero(eyes)
        band = np.zeros_like(m)
        band[max(0, ey.min() - (G.BROW_BAND_BIG if big else G.BROW_BAND)):ey.min() + 1,
             max(0, ex.min() - 4):ex.max() + 5] = True
        sel = op & band
        if sel.any():
            c = lc[sel]
            ds = S.dist_to(pal["core"], c)
            hue = np.abs((G._hue(c) - float(np.degrees(np.arctan2(med[2], med[1]))) + 180) % 360 - 180)
            cc = np.hypot(c[:, 1], c[:, 2])
            brow[sel] = (ds > G.BROW_FAR) & ((hue > 20) | (cc > 1.5 * float(np.hypot(med[1], med[2]))))
    # never the hair skin_audit_fixes' rule A takes out (skin_anatomy.hair_out, the audit of 2026-12-06), so a rerun
    # here never undoes its fixes: the hair joined to the cap, however light, and gray hair joined to the top of the
    # head (the gray cap, by the row's front-frame face, face_c), but for a young balding head's lit scalp (lit); a
    # head the owner calls bald has no hair, its scalp is skin; the eyes are the round-pupil ones or, in a frame
    # with none, any white beside a pupil (skin_anatomy.eyeish), never grown into
    seen = eyes | SA.eyeish(lc, op, big)
    rim = ndimage.binary_dilation(seen, N8) | brow
    _, hair, _ = SA.hair_out(lc, op, m.copy(), seen, None, face_c, bald, lit)
    rim |= hair
    if eyes.any():
        # a face seen from the front or side: its hairline (forehead, temples, sideburns, ears) lies no lower
        # than just below the eyes; lower beside the cheeks hang hair rings, beads and locks, never a hairline
        rim[np.nonzero(eyes)[0].max() + (HAIRLINE_BELOW_BIG if big else HAIRLINE_BELOW):] = True
    holes = ndimage.binary_fill_holes(m) & ~m
    k = np.ones((3, 3), int)
    added = 0
    for _ in range(HAIRLINE_ROUNDS):
        cand = (ndimage.binary_dilation(m, N8) & op & ~m & ~rim & ~holes & (lum >= mall[0] - DARK))
        if not cand.any():
            break
        c = lc[cand]
        ds = S.dist_to(skin_all, c)
        hue = np.abs((G._hue(c) - fh + 180) % 360 - 180)
        cc = np.hypot(c[:, 1], c[:, 2])
        sk = ndimage.convolve(m.astype(int), k, mode="constant")[cand]
        outside = ndimage.convolve((~op).astype(int), k, mode="constant", cval=1)[cand]
        ok = (ds <= HAIRLINE_NEAR) & (hue < 35)
        ok |= (hue < 25) & (cc > medC * 0.4) & (c[:, 0] >= mall[0])
        ok |= (sk >= 3) & (outside >= 1) & (hue < 35) & (cc > medC * 0.4)
        # never gold or another saturated ornament at the hairline (a headband, a hair ring, a bead)
        ok &= cc <= medC * HAIRLINE_COLORFUL
        # never gray or white hair, a mustache or a beard: they have no color of their own
        ok &= cc >= max(GRAY_CHROMA, medC * 0.35)
        grow = np.zeros_like(m)
        grow[cand] = ok
        if not grow.any():
            break
        m |= grow
        added += int(grow.sum())
        holes = ndimage.binary_fill_holes(m) & ~m
    return added


def sweep_sheet(game, stem, marks):
    a = G.stock(game, stem)
    A = a[..., 3]
    m = np.array(Image.open(marks / game / stem / "mask.png").convert("RGBA"))[..., 3] > 0
    lc = S.lab(a)
    (cw, ch), _ = G.cell_of(game, stem)
    big = stem.startswith("Big")
    report = []
    for row in range(A.shape[0] // ch):
        ys = slice(row * ch, (row + 1) * ch)
        if not (m[ys] & (A[ys] > 0)).any():
            continue
        pal = G.palettes(lc[ys], A[ys] == 255, m[ys], True, cw)
        face_c = SA.row_face_chroma(lc, A, m, cw, ch, row * ch, big)
        for col in range(A.shape[1] // cw):
            xs = slice(col * cw, (col + 1) * cw)
            op = A[ys, xs] > 0
            cell = m[ys, xs] & op
            if not cell.any():
                continue
            n = sweep_cell(lc[ys, xs], op, cell, pal, big, SA.fully_bald(game, stem, row, col), face_c,
                           SA.lit_scalp(game, stem, row, col))
            if n:
                m[ys, xs] = cell | (m[ys, xs] & ~op)
                report.append((row, col, n))
    return m, A, report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--only", nargs="*", default=None, help="game:sheet to do (default: every head sheet)")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    S.IMAGES, S.MARKS = args.images, args.marks
    for game, stem in head_sheets(args.marks):
        if args.only is not None and f"{game}:{stem}" not in args.only:
            continue
        m, A, report = sweep_sheet(game, stem, args.marks)
        print(f"{game} {stem}: {len(report)} frames, {sum(n for *_, n in report)} pixels in", flush=True)
        if args.write and report:
            for leaf, alpha in G.full_marks(m, A).items():
                Image.fromarray(S.white(alpha)).save(args.marks / game / stem / leaf)
    if args.write:
        S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
