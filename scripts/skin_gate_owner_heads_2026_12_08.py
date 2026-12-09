"""The owner's head flaws of 2026-12-08, fixed on every head sheet of VV1-VV5.

The owner, 2026-12-08, from the game's Details screen on dark tones:
  - "For this head specifically remove the dark patches in the hair thx" (VV2 man 21, Bruk): hair over the
    forehead was marked, so it toned to dark skin inside the light hair;
  - "This guy's forehead and hairline are still light" (VV2 man 7, Liko): the pale forehead under his gray hair was
    left out of the mark;
  - "Fix this head too and any other heads where the eyes become black beads" (VV2 woman 19, Tipa) and "Fix the guys
    right eye too" (VV5 man 22, Piko): a soft gray-brown eye the round-pupil rule (skin_gate_eyes_2026_12_07) did not
    see was marked, so on a dark tone it vanished into the skin;
  - "Make sure all games have the bugs i mentioned fixed".

Per head frame (at least FACE_MIN marked pixels), with L, C, h the OKLCh of the art, the face the marked pixels of
L 0.3 or more (its middle fL, fC, and the hue fH of its lit half), the hair the unmarked pixels of L 0.3 or more and
C at least HAIR_C that are not an eye (its middle hue hH and chroma hC):

  A. hair marked as skin (dark patches in the hair): only when the hair's hue is HUE_APART from the lit face's (its
     top LIT_PCT share).  A marked pixel inside the head, within HAIR_HUE of the hair's hue and HAIR_DC of its
     chroma, darker than the face by HAIR_DARK, HUE_APART from the face's hue, above the eyes' top row, EYE_GAP
     (BigHeads EYE_GAP_BIG) steps from an eye and joined to the hair, comes out.  The owner's own head (OWN_HAIR,
     "For this head specifically"), where both eyes show: every marked pixel of the hair's hue, at any lightness or
     chroma, down to the eyes' bottom row.  Never on the option A bald crowns (skin_gate_scalp_2026_12_08.CROWN).
  B. a light forehead left out under gray or white hair (unmarked L GRAY_L or more, C under GRAY_C, more than
     GRAY_SHARE times the colored hair, its middle L at least GRAY_HAIR_L): an unmarked pixel GROW step from the
     mark, not by an eye, above the eyes, lighter than the hair by GRAY_DL, more colorful by GRAY_DC, at most
     BROW_DL darker than the face, and HUE_APART from any colored hair, goes in.
  C. a soft eye marked as skin (black beads): a compact round blob darker than the face by EYE_DARK, mostly marked
     (RING_SHARE of its ring), in the face's upper EYE_TOP share, with another eye on its rows, where the round-pupil
     rule saw fewer than two eyes; it comes out with its iris (darker than the face by IRIS_DARK) and its white.
  D. an eye's white marked as skin: marked pixels of L NEAR_L or more and C NEAR_C or less on the eyes' rows, joined
     to an eye's own white or to a pupil-dark pixel (SEED_DARK under the face), no bigger than a white, come out.
  Baby. the held baby (carrying.png cell BABY_CELL): marked face pixels of C BABY_C or more, BABY_HUE from both the
     lit face's hue and the warm shading's (BABY_SHADE_H), no darker than the face by BABY_DL -- the mouth and an
     eye's white -- come out, so on a dark tone the face is not a flat disc with only the eyes left; the face's pale
     edge by the bundle (unmarked, touching the face, L BABY_EDGE_L or more, C BABY_EDGE_C or less, within
     BABY_EDGE_HUE of the warm hue BABY_EDGE_H) goes in, so no pale square shows at its edge.
  B, the owner's own head (OWN_FOREHEAD, Liko): every unmarked pixel of the face's color (C OWN_FORE_C or more, L
     OWN_FORE_L or more, within OWN_FORE_HUE of the lit face's hue), not by an eye, above the eyes' bottom row, goes in.
  NO LIGHT SPECKS: a piece of at most SPECK_MAX pixels pass A took out goes back in when it is inside the head,
     touches the new mark, and touches no hair or is SPECK_DL lighter than all the hair round it; and so does a group
     inside a bigger piece SPECK_LIGHT lighter than the hair's middle.

The owner's hand-ruled cells are skipped (skin_gate_eyes_2026_12_07.SKIP), the owner's 'tone' boxes and pinned pale
specks (and FACE_KEEP) are never taken out, nothing the forehead gate (skin_gate_forehead_2026_12_08) would put
back is taken out, no eye white the release tests count is put in, and the option A crowns keep their partial shares (skin_masks_from_descriptions.tone_marks
keeps each tone's share where a pixel stays skin).  Every tone layer follows the new mark, and the manifest is pinned
again.  The passes run once, on the marks before this script: run it on the marks of the commit before it.

    python scripts/skin_gate_owner_heads_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images">
        [--write] [--games 1,2,3,4,5]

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
import skin_gate_eye_whites_2026_12_08 as W  # noqa: E402
import skin_gate_eyes_2026_12_07 as E  # noqa: E402
import skin_gate_forehead_2026_12_08 as FORE  # noqa: E402
import skin_gate_scalp_2026_12_08 as SCALP  # noqa: E402
import skin_grey_heads as GREY  # noqa: E402
import skin_masks_from_descriptions as S  # noqa: E402
import vv_skin_tone_art as art  # noqa: E402

N8 = np.ones((3, 3), bool)
TAGS = {}   # the last frame's pixels by pass (A, B, C, D), for the report
FACE_MIN = 20
HAIR_C = 0.04
HUE_APART = 15.0
HAIR_HUE, HAIR_DC, HAIR_DARK, EYE_GAP, EYE_GAP_BIG, LIT_PCT = 6.0, 0.04, 0.08, 1, 3, 75
GROW, SKIN_DC, GRAY_SHARE = 1, 0.04, 3
GRAY_C, GRAY_L, GRAY_DL, GRAY_DC, BROW_DL, GRAY_HAIR_L = 0.03, 0.45, 0.10, 0.015, 0.25, 0.5
EYE_DARK, IRIS_DARK, EYE_TOP, RING_SHARE = 0.28, 0.18, 0.6, 0.6
WHITE_DC, WHITE_DL = 0.03, 0.10
NEAR_L, NEAR_C, SEED_DARK = 0.92, 0.06, 0.40
BABY_CELL, BABY_C, BABY_HUE, BABY_DL, BABY_SHADE_H = 3, 0.01, 30.0, 0.10, 60.0   # the held baby's face features
BABY_EDGE_L, BABY_EDGE_C, BABY_EDGE_H, BABY_EDGE_HUE = 0.85, 0.015, 90.0, 30.0   # and its pale edge by the bundle
# face pixels an earlier owner ruling keeps as skin (skin_gate_hair_named_2026_12_08: VV3 woman 26's old head frame 1)
FACE_KEEP = [(3, "female_heads_old", 26, 1, [(23, 23)])]
OWN_HAIR = {(2, "male_heads", 21), (2, "male_heads_old", 21)}   # "For this head specifically" (Bruk)
OWN_FOREHEAD = {(2, "male_heads", 7), (2, "male_heads_old", 7)}   # "This guy's forehead ... still light" (Liko)
OWN_FORE_C, OWN_FORE_L, OWN_FORE_HUE = 0.04, 0.70, 45.0
SPECK_MAX, SPECK_DL, SPECK_LIGHT = 4, 0.10, 0.20  # NO LIGHT SPECKS: a taken piece this small, inside the head, may go back in


def _hue_gap(h, ref):
    return np.abs((h - ref + 180.0) % 360.0 - 180.0)


def _circ_median(h):
    """The hue in the middle of a set of hues (degrees), by their mean direction then the median gap round it."""
    if not len(h):
        return 0.0
    r = np.radians(h)
    mean = np.degrees(np.arctan2(np.sin(r).mean(), np.cos(r).mean()))
    return float(mean + np.median((h - mean + 180.0) % 360.0 - 180.0))


def frame_fix(lc, op, m, big, eyes_out, own_hair=False, own_forehead=False):
    """(take, put) of one head frame.  `eyes_out`: the earlier eye pass's own eyes in this frame (other eyes)."""
    take = np.zeros_like(m)
    put = np.zeros_like(m)
    for k in ("A", "B", "C", "D", "hair"):
        TAGS[k] = np.zeros_like(m)
    L, C, H = SA.oklch(lc)
    face = m & op & (L >= 0.3)
    if face.sum() < FACE_MIN:
        return take, put
    fL, fC = float(np.median(L[face])), float(np.median(C[face]))
    lit = face & (L >= np.percentile(L[face], LIT_PCT))
    fH = _circ_median(H[lit])
    eyes = E.eye_zone(lc, op, big, np.ones_like(m)) | eyes_out
    hair = op & ~m & (L >= 0.3) & (C >= HAIR_C) & ~eyes
    has_hair = hair.sum() >= FACE_MIN
    if has_hair:
        hH, hC = _circ_median(H[hair]), float(np.median(C[hair]))
        TAGS["hair"] = hair & (_hue_gap(H, hH) <= HAIR_HUE)   # the hair itself, for NO LIGHT SPECKS
    gray = op & ~m & (L >= GRAY_L) & (C < GRAY_C) & ~eyes
    apart = has_hair and _hue_gap(np.array(hH), fH) >= HUE_APART
    rows = np.nonzero(face.any(1))[0]
    top, height = rows.min(), rows.max() - rows.min() + 1
    eye_rows = np.nonzero(eyes.any(1))[0]
    eye_top = eye_rows.min() if len(eye_rows) else top + height // 3
    eye_bottom = eye_rows.max() + 1 if len(eye_rows) else top + height // 2
    inside = ndimage.binary_erosion(op, N8, iterations=2)

    # A. hair marked as skin: inside the head, no lower than the eyes
    # (the owner's head gets the whole pass only where both eyes show: a profile's jaw shading shares the hair's hue)
    own_hair = own_hair and ndimage.label(eyes, N8)[1] >= 2
    if apart:
        cand = m & inside & (_hue_gap(H, hH) <= HAIR_HUE) & (np.abs(C - hC) <= HAIR_DC) & (L <= fL - HAIR_DARK) \
            & (_hue_gap(H, fH) >= HUE_APART)
        if own_hair:
            # the owner's own head (Bruk): every marked pixel of the hair's hue, at any lightness or chroma and down
            # the sideburns to the eyes' bottom row, comes out (the jaw's shading below stays skin)
            cand = m & inside & (_hue_gap(H, hH) <= HAIR_HUE) & (_hue_gap(H, fH) >= HUE_APART)
        cand &= ~ndimage.binary_dilation(eyes, N8, iterations=EYE_GAP_BIG if big else EYE_GAP)
        cand[eye_bottom if own_hair else eye_top:] = False
        lab_, _ = ndimage.label(cand | hair, N8)
        joined = np.isin(lab_, np.unique(lab_[hair]))
        TAGS["A"] = cand & joined
        take |= TAGS["A"]

    # C. a soft eye marked as skin (before B, so B never puts an eye back)
    side = SA.BIG_PUPIL_SIDE if big else SA.PUPIL_SIDE
    dark = op & (L < fL - EYE_DARK)
    blobs = SA._round_blobs(dark, side)
    lab_, n = ndimage.label(blobs, N8)
    seen = ndimage.label(E.eye_zone(lc, op, big, np.ones_like(m)), N8)[1]
    found = []
    for i, sl in enumerate(ndimage.find_objects(lab_), 1):
        b = lab_ == i
        if seen >= 2 or not 2 <= b.sum() <= (SA.BIG_PUPIL_MAX if big else SA.PUPIL_MAX):
            continue
        cy = (sl[0].start + sl[0].stop - 1) / 2
        if cy > top + EYE_TOP * height:
            continue
        ring = ndimage.binary_dilation(b, N8, iterations=2) & ~ndimage.binary_dilation(b, N8)
        if ring.sum() == 0 or (m & ring).sum() < RING_SHARE * ring.sum():
            continue
        found.append((b, sl, (m & b).sum() * 2 >= b.sum()))
    for j, (b, sl, marked) in enumerate(found):
        if not marked:
            continue
        r0, r1 = sl[0].start, sl[0].stop
        others = np.zeros_like(m)
        for k, (b2, _, _) in enumerate(found):
            if k != j:
                others |= b2
        others |= eyes_out | (eyes & ~m)
        band = others[max(0, r0 - 1):r1 + 1]
        cols = np.nonzero(band.any(0))[0]
        x0, x1 = sl[1].start, sl[1].stop - 1
        if not len(cols) or not np.any((cols < x0 - 1) | (cols > x1 + 1)):
            continue
        ring1 = ndimage.binary_dilation(b, N8) & op
        iris = ring1 & (L < fL - IRIS_DARK)
        white = ring1 & (C < fC - WHITE_DC) & (L >= fL - WHITE_DL)
        TAGS["C"] |= (b | iris | white) & m
        take |= (b | iris | white) & m

    # D. an eye's white marked as skin: near-white marked pixels on the eyes' rows joined to an eye's own white or to
    # a pupil-dark pixel (the far eye of a turned head is a white strip at the face's edge)
    open_white = op & ~m & (L >= NEAR_L) & (C <= NEAR_C) & ndimage.binary_dilation(face, N8)
    white_rows = np.nonzero(open_white.any(1))[0]
    white_rows = white_rows[white_rows <= top + EYE_TOP * height]
    if not len(eye_rows) and len(white_rows):
        eye_top, eye_bottom = white_rows.min(), white_rows.max() + 1
    if len(eye_rows) or len(white_rows):
        wl, nw = ndimage.label(m & (L >= NEAR_L) & (C <= NEAR_C), N8)
        seeds = ndimage.binary_dilation((eyes & ~m) | (op & (L < fL - SEED_DARK)), N8)
        cap = SA.BIG_WHITE_MAX if big else SA.WHITE_MAX
        for i, sl in enumerate(ndimage.find_objects(wl), 1):
            piece = wl == i
            ys = np.nonzero(piece.any(1))[0]
            if piece.sum() > cap or ys.min() < eye_top - 1 or ys.max() > eye_bottom or not (piece & seeds).any():
                continue
            TAGS["D"] |= piece
            take |= piece

    # B. the forehead left out under gray or white hair: above the eyes and their brows, between the skin and the
    # hair, paler than the hair and more colorful than it
    gL = float(np.median(L[gray])) if gray.any() else 0.0
    if gray.sum() >= FACE_MIN and gray.sum() > GRAY_SHARE * hair.sum() and gL >= GRAY_HAIR_L:
        gC = float(np.median(C[gray]))
        near = ndimage.binary_dilation(m & ~take, N8, iterations=GROW) & op & ~m \
            & ~ndimage.binary_dilation(eyes, N8, iterations=2)
        pale = near & (L >= gL + GRAY_DL) & (L >= fL - BROW_DL) & (C >= max(gC + GRAY_DC, GRAY_C)) \
            & (C <= fC + SKIN_DC) & ndimage.binary_dilation(gray, N8)
        pale[max(eye_top - 2, 0):] = False
        if has_hair:
            pale &= _hue_gap(H, hH) >= HUE_APART
        TAGS["B"] = pale
        put |= pale

    # B, the owner's own head (Liko, "This guy's forehead and hairline are still light"): every unmarked pixel of the
    # face's color under his white hair goes in, down to the eyes' bottom row -- colorful (the white hair is not),
    # light, of the lit face's hue, and not an eye
    if own_forehead:
        skin = op & ~m & (C >= OWN_FORE_C) & (L >= OWN_FORE_L) & (_hue_gap(H, fH) <= OWN_FORE_HUE) \
            & ~ndimage.binary_dilation(eyes, N8)
        skin[eye_bottom:] = False
        TAGS["B"] |= skin
        put |= skin
    return take, put


def no_specks(t, newm, op, hair=None, L=None):
    """NO LIGHT SPECKS: a small piece taken out, inside the head (not on its outline), touching the new mark, goes
    back in when it touches no hair (the new mark round it, or a dark line of the face: a brow, a lid) or is lighter
    than every hair pixel round it by SPECK_DL: on a dark tone it would be a light speck in the skin."""
    hair = np.zeros_like(t) if hair is None else hair
    lab_, n = ndimage.label(t, N8)
    back = np.zeros_like(t)
    for i in range(1, n + 1):
        piece = lab_ == i
        ring = ndimage.binary_dilation(piece, N8) & ~piece
        if piece.sum() > SPECK_MAX or not ring.any() or (ring & op).sum() != ring.sum() or not (ring & newm).any():
            continue
        by_hair = ring & ~newm & hair
        if not by_hair.any() or (L is not None and L[piece].min() >= L[by_hair].max() + SPECK_DL):
            back |= piece
    # and inside a bigger piece: its pixels much lighter than the hair's middle (a lit skin pixel the hair's hue, not
    # a strand), in small groups touching the new mark
    if L is not None and hair.any():
        light = t & ~back & (L >= float(np.median(L[hair])) + SPECK_LIGHT)
        lab_, n = ndimage.label(light, N8)
        for i in range(1, n + 1):
            piece = lab_ == i
            ring = ndimage.binary_dilation(piece, N8) & ~piece
            if piece.sum() <= SPECK_MAX and (ring & op).sum() == ring.sum() and (ring & newm).any():
                back |= piece
    return back


def fix_sheet(game, stem, marks):
    a = E.stock(game, stem)
    op = a[..., 3] > 0
    m = (np.array(Image.open(marks / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0) & op
    cw, ch = art.spec_named(game, f"{stem}.png")["cell"]
    lc = S.lab(a)
    take = np.zeros_like(m)
    put = np.zeros_like(m)
    cells = {}
    # the owner's own rulings stay: the option A bald crowns, the 'tone' boxes and the pinned pale specks
    crowns = {(g, s, r) for g, s, r, _ in SCALP.CROWN}
    owner = W.owner_skin(f"vv{game}", stem, m.shape) | W.owner_specks(f"vv{game}", stem, m.shape)
    keep = np.zeros_like(m)
    for g, st, r, f, pixels in FACE_KEEP:
        if (g, st) == (game, stem):
            for yy, xx in pixels:
                keep[r * ch + yy, f * cw + xx] = True
    # an eye's white is never put in: the release tests' (skin_head_sweep, skin_vv45_heads_full) and, on VV1's
    # gray-hair sheets, skin_grey_heads'
    whites = FORE.release_eye_whites(game, stem, a)
    if stem.startswith("vvfp_grey"):
        whites |= GREY.eye_whites(lc, op)
    for y in range(0, a.shape[0] - ch + 1, ch):
        for x in range(0, a.shape[1] - cw + 1, cw):
            if (game, stem, y // ch, x // cw) in E.SKIP:
                continue
            s = (slice(y, y + ch), slice(x, x + cw))
            eyes_out = E.eye_zone(lc[s], op[s], cw >= 80, m[s]) & ~m[s]
            t, p = frame_fix(lc[s], op[s], m[s], cw >= 80, eyes_out, (game, stem, y // ch) in OWN_HAIR,
                             (game, stem, y // ch) in OWN_FOREHEAD)
            p &= ~whites[s]
            if (game, stem, y // ch) in crowns:
                t &= ~TAGS["A"]
            t &= ~owner[s] & ~keep[s]
            # what the forehead gate (skin_gate_forehead_2026_12_08) would put straight back stays in
            t &= ~FORE.forehead(lc[s], op[s], (m[s] & ~t) | p, cw >= 80)
            # (the hair pass's pieces: an eye's white or iris closed in by skin is the eye, and stays out)
            t &= ~no_specks(t & TAGS["A"], (m[s] & ~t) | p, op[s], TAGS["hair"], SA.oklch(lc[s])[0])
            take[s] |= t
            put[s] |= p
            if t.any() or p.any():
                cells[(y // ch, x // cw)] = (int(t.sum()), int(p.sum()))
    put &= ~whites
    return (m & ~take) | put, take, put, cells


def fix_baby(game, stem, marks, cell):
    """The held baby (cell 3 of carrying.png): its face's features -- the mouth and the eye's white, tinted off the
    face's hue -- come out of the mark, so on a dark tone the face is not a flat disc with only the eyes left."""
    a = E.stock(game, stem)
    op = a[..., 3] > 0
    m = (np.array(Image.open(marks / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0) & op
    cw, ch = cell
    s = (slice(0, ch), slice(BABY_CELL * cw, (BABY_CELL + 1) * cw))
    L, C, H = SA.oklch(S.lab(a[s]))
    face = m[s] & (L >= 0.3)
    take = np.zeros_like(m)
    put = np.zeros_like(m)
    if face.sum() >= FACE_MIN:
        fL = float(np.median(L[face]))
        fH = _circ_median(H[face & (L >= np.percentile(L[face], LIT_PCT))])
        # off both the lit face's hue and the warm shading's (the orange cheek and the back of the head stay skin)
        take[s] = face & (C >= BABY_C) & (_hue_gap(H, fH) >= BABY_HUE) & (_hue_gap(H, BABY_SHADE_H) >= BABY_HUE) \
            & (L >= fL - BABY_DL)
        # the face's pale edge by the bundle: an unmarked near-white pixel touching the face, of the face's warm
        # hue (not the bundle's blue, the eye's purple or the mouth's green), goes in -- on a dark tone it was a pale
        # square at the face's edge
        put[s] = ndimage.binary_dilation(m[s], N8) & ~m[s] & op[s] & (L >= BABY_EDGE_L) & (C <= BABY_EDGE_C) \
            & (_hue_gap(H, BABY_EDGE_H) <= BABY_EDGE_HUE) & ~take[s]
    return (m & ~take) | put, take, put


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--games", default="1,2,3,4,5")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    S.IMAGES, S.MARKS = args.images, args.marks
    S.TITLES.update({f"vv{g}": title for g, title in E.TITLES.items()})
    for game in [int(g) for g in args.games.split(",")]:
        for spec in art.sheets_of(game):
            stem = Path(spec["name"]).stem
            if spec["kind"] not in ("heads", "baby") or not (args.marks / f"vv{game}" / stem / "mask.png").is_file():
                continue
            if spec["kind"] == "baby":
                new, take, put = fix_baby(game, stem, args.marks, spec["cell"])
                cells = {}
                for what, px in (("out", take), ("in", put)):
                    ys, xs = np.nonzero(px)
                    print(f"    baby cell {BABY_CELL} {what}: {[(int(y), int(x) % spec['cell'][0]) for y, x in zip(ys, xs)]}")
            else:
                new, take, put, cells = fix_sheet(game, stem, args.marks)
            print(f"vv{game} {stem}: {int(take.sum())} out, {int(put.sum())} in", flush=True)
            for (r, f), (t, q) in sorted(cells.items()):
                print(f"    r{r} f{f}: {t} out, {q} in")
            if args.write and (take.any() or put.any()):
                out = args.marks / f"vv{game}" / stem
                S._STOCK[(f"vv{game}", stem)] = E.stock(game, stem)   # VV1's gray-hair sheets live in the repo
                for leaf, alpha in S.tone_marks(f"vv{game}", stem, new).items():
                    Image.fromarray(S.white(alpha)).save(out / leaf)
    if args.write:
        S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
