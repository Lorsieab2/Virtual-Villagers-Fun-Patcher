"""The v1.35.103 release gate's bald-crown fix (2026-12-08): scalp is skin, hair shadow is hair.

Review, 2026-12-08 (Ebony, 8x): VV4's balding man (BigHeads10 row 11, the brown-haired man with the bald crown) showed
a solid black bar where the pale scalp inside the hair ring should be, and dark slivers between the bangs on the
forehead.  Two things were wrong in the mark:

  the scalp     most of the pale crown was unmarked, so it kept its light art color, while a strip of it was marked
                and the hair shadow under it crushed to black;
  hair shadow   marked pixels over the eyes far darker than the face, touching the hair, are the hair's own shadow
                (or the gaps between strands), never skin.  Toned, they go to the floor and read as black.

So, for each frame of the bald and receding heads (CROWN, SHADE):

  the eyes      the eye whites (skin_anatomy.eye_whites; the unmarked near-white pixels inside the head if it finds
                none), whose top row is the top of the face;
  the face      the middle lightness of the mark from the eyes' top row to 8 rows under their bottom row;
  shadow out    a marked pixel above the eyes' top row, SHADOW or more darker than the face, joined to the hair
                (the unmarked opaque pixels) directly or through other such pixels, comes out; down to the eyes'
                bottom row (the temples) SHADOW_EYES darker, joined to hair away from the eyes;
  scalp in      (CROWN only) an unmarked opaque piece of SCALP_MIN or more pixels, SCALP_ROOM or more rows above the
                eyes, as light as SCALP_L, of SCALP_C chroma and a SCALP_HUE hue (the pale tan crown inside the hair
                ring) goes in, with what was already marked of it.  The art draws the crown about 0.1 darker than
                the lit face and every tone keeps the art's whole dark shading, so whole it went near black on
                Ebony.  Tones 1-5 take it whole; tones 6-10 paint the crown (the topmost piece; any other piece, a pale
                sliver of forehead between the bangs, is whole skin) at CROWN_SHARE (the soft-edged weight the
                owner's "Paths" cuts use), so a little of its own light shows through and it reads as dark-brown
                skin with a highlight.  The owner, 2026-12-08: "sure A" -- the only exception to the 12-04
                whole-skin rule (tests/test_skin_vv45_heads_full.py lists these pixels).  Never a pixel the VV4/VV5
                eye-white rule (skin_vv45_heads_full.eye_whites) sees: a near-white sliver of forehead between the
                bangs stays as it was.

Every bald or receding head of the five games was looked at, 2026-12-08: the scalp crowns are VV4's BigHeads10 rows
11 and 13 (frames 0-2) and male_heads10 row 13 (the same man, small; the pale streak on
male_heads10 row 11 is a red-haired man's hair shine, not a crown); hair shadow in the mark showed on those
and on VV5's BigHeads10 row 11 and BigHeads00 row 28.  VV5's bald man (BigHeads10 row 13) and the other games' bald
heads were already right.  The manifest is pinned again.  One-shot: run it on the marks it was written for.

    python scripts/skin_gate_scalp_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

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
import skin_vv45_heads_full as V  # noqa: E402

N8 = np.ones((3, 3), bool)
SHADOW = 0.20                   # this much darker than the face, above the eyes and joined to the hair: hair shadow
SHADOW_EYES = 0.30              # down to the eyes' bottom row (the temples), joined to hair away from the eyes
SCALP_MIN = 6                  # pixels in a scalp piece
SCALP_ROOM = 4                  # rows between a scalp pixel and the eyes' top row
SCALP_L = 0.70                  # the crown is pale
SCALP_C = (0.04, 0.16)
SCALP_HUE = (50.0, 100.0)
CROWN_SHARE = {"skin_06.png": 235, "skin_07.png": 220, "skin_08.png": 205, "skin_09.png": 190, "skin_10.png": 180}
# (game, sheet, row, frames); frames None means every frame of the row
CROWN = [(4, "BigHeads10", 11, (0, 1, 2)), (4, "BigHeads10", 13, (0, 1, 2)),
         (4, "male_heads10", 13, None)]
SHADE = CROWN + [(5, "BigHeads10", 11, None), (5, "BigHeads00", 28, None)]
# The crowns this script painted at CROWN_SHARE, pixel by pixel: (game, sheet, row, frame): "y:x0-x1,x2 ..." in the
# frame's own cell (tests/test_skin_vv45_heads_full.py's CROWNS, the only exception to whole skin).
CROWN_PIXELS = {
    ("vv4", "BigHeads10", 11, 0): "21:45-47 22:40-50 23:39-50 24:39-50 25:45",
    ("vv4", "BigHeads10", 11, 1): "21:42-50 22:40-52 23:40-53 24:42-48",
    ("vv4", "BigHeads10", 11, 2): "20:38-47 21:36-50 22:35-49 23:40-46",
    ("vv4", "BigHeads10", 13, 0): "16:40-51 17:37-51 18:34-47 19:34-42 20:34-36",
    ("vv4", "BigHeads10", 13, 1): "18:37-48 19:35-50 20:34-50 21:37-40",
    ("vv4", "BigHeads10", 13, 2): "16:39-46 17:38-50 18:38-53 19:41,43-52 20:47",
    ("vv4", "male_heads10", 13, 0): "8:17-21 9:16-19 10:15",
    ("vv4", "male_heads10", 13, 1): "8:18-19 9:16-20",
    ("vv4", "male_heads10", 13, 2): "8:23-25 9:24-28",
    ("vv4", "male_heads10", 13, 3): "8:23-24 9:23-26 10:25-27",
    ("vv4", "male_heads10", 13, 4): "7:19-24 8:17-20 9:17-18",
    ("vv4", "male_heads10", 13, 6): "8:19-21 9:18-20",
}


def crown_pixels(game, stem, shape, cell):
    """The sheet's painted crown pixels (CROWN_PIXELS) as a mask of `shape`; `cell` is the sheet's (width, height)."""
    out = np.zeros(shape, bool)
    cw, ch = cell
    for (g, s, row, frame), spans in CROWN_PIXELS.items():
        if (g, s) != (game, stem):
            continue
        for part in spans.split():
            y, xs = part.split(":")
            for run in xs.split(","):
                a, _, b = run.partition("-")
                out[row * ch + int(y), frame * cw + int(a):frame * cw + int(b or a) + 1] = True
    return out


def eyes_of(lc, op, m, big):
    eyes = SA.eye_whites(lc, op, big)
    if not eyes.any():
        inner = ndimage.binary_erosion(op, N8)
        eyes = inner & ~m & (lc[..., 0] >= 0.8) & (np.hypot(lc[..., 1], lc[..., 2]) < 0.05)
    return eyes


def face(L, m, eyes):
    """(middle lightness of the face, the eyes' top row)."""
    rows = np.nonzero(eyes.any(1))[0]
    band = np.zeros_like(m)
    band[rows.min():rows.max() + 8] = True
    v = L[m & band & ~eyes]
    return (float(np.median(v)) if v.size else float(np.median(L[m]))), int(rows.min())


def changes(lc, op, m, big, crown):
    """(take, put, crown) for one head frame: crown is the part of put toned at CROWN_SHARE on tones 6-10."""
    none = np.zeros_like(m)
    eyes = eyes_of(lc, op, m, big)
    if not eyes.any() or m.sum() < 15:
        return none, none, none
    L, C, H = SA.oklch(lc)
    mid, top = face(L, m, eyes)
    yy = np.mgrid[:m.shape[0], :m.shape[1]][0]
    bottom = int(np.nonzero(eyes.any(1))[0].max())
    dark = m & (((L <= mid - SHADOW) & (yy < top)) | ((L <= mid - SHADOW_EYES) & (yy <= bottom)))
    hair = op & ~m & ~ndimage.binary_dilation(eyes, N8, iterations=3)
    take = none.copy()
    while True:
        new = dark & ~take & ndimage.binary_dilation(hair | take, N8)
        if not new.any():
            break
        take |= new
    put = none.copy()
    if crown:
        cand = op & ~take & (yy < top - SCALP_ROOM) & (L >= SCALP_L) & (C >= SCALP_C[0]) & (C <= SCALP_C[1]) \
            & (H >= SCALP_HUE[0]) & (H <= SCALP_HUE[1])
        lab, n = ndimage.label(cand, N8)
        size = np.bincount(lab.ravel(), weights=(~m).ravel().astype(float), minlength=n + 1)
        put = (size[lab] >= SCALP_MIN) & (lab > 0)        # the crown: its unmarked part and what was marked of it
        if put.any():
            # the crown itself is the topmost piece; a pale sliver of forehead between the bangs is whole skin
            tops = {k: int(np.nonzero((lab == k).any(1))[0].min()) for k in np.unique(lab[put])}
            soft = np.isin(lab, [k for k, t in tops.items() if t == min(tops.values())])
            return take, put, soft
    return take, put, none


def sheet_changes(game, stem, marks):
    a = E.stock(game, stem)
    folder = marks / f"vv{game}" / stem
    m = (np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3] > 0) & (a[..., 3] > 0)
    op = a[..., 3] >= 200
    cw, ch = E.art.spec_named(game, f"{stem}.png")["cell"]
    lc = E.S.lab(a)
    take, put, soft = np.zeros_like(m), np.zeros_like(m), np.zeros_like(m)
    for g, s_, row, frames in SHADE:
        if (g, s_) != (game, stem):
            continue
        crown = any((g, s_, row) == c[:3] for c in CROWN)
        for c in (frames if frames is not None else range(a.shape[1] // cw)):
            s = (slice(row * ch, row * ch + ch), slice(c * cw, c * cw + cw))
            t, p, k = changes(lc[s], op[s], m[s], cw >= 80, crown)
            take[s] |= t
            put[s] |= p
            soft[s] |= k
    # never an eye white as skin_vv45_heads_full sees one (a near-white sliver of forehead between the bangs)
    white = V.eye_whites(lc, a[..., 3] > 0, V.BIG_PUPIL_MAX if cw >= 80 else V.PUPIL_MAX)
    put &= ~white & (a[..., 3] == 255)
    return take & m, put, soft & put


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    E.S.IMAGES, E.S.MARKS = args.images, args.marks
    for game, stem in dict.fromkeys((g, s) for g, s, _r, _f in SHADE):
        take, put, soft = sheet_changes(game, stem, args.marks)
        old = np.array(Image.open(args.marks / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0
        print(f"vv{game} {stem}: {int(take.sum())} hair-shadow pixels out, {int((put & ~old).sum())} scalp pixels in"
              f" ({int(soft.sum())} in the crowns)", flush=True)
        if args.write and (take.any() or put.any()):
            folder = args.marks / f"vv{game}" / stem
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, E.TONES + 1)]:
                path = folder / leaf
                if path.is_file():
                    al = np.array(Image.open(path).convert("RGBA"))[..., 3]
                    al = np.where(take, 0, np.where(soft, CROWN_SHARE.get(leaf, 255), np.where(put, 255, al)))
                    al = al.astype(np.uint8)
                    Image.fromarray(E.S.white(al)).save(path)
    if args.write:
        E.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
