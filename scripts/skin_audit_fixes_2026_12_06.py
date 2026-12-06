"""The 2026-12-06 skin audit's fixes (classes A-G), by anatomy first, on every VV1-VV5 head and body sheet.

The audit of 2026-12-06 (every toned head and body sheet, numeric and by eye) found seven classes of defect.  Each
is fixed here by a rule over every frame, never by a list of pixels:

  A  hair toned as skin.  A head's hair is the region joined to the hair cap at the top of the head
     (skin_anatomy.hair_region), however blond, gray-blond or golden it is; lit skin (a bald or balding scalp, a
     lit forehead) never joins it.  Every marked pixel in it comes out, except the one ring that touches the face
     (the owner, 2026-12-06: a pixel into the hairline edge is better than a gap).  Gray or gray-blond hair joined
     to the top of the head (gray_cap, by the row's front-frame face) comes out whole.
  B  forehead and eyelids.  Above the eyes' lowest row, a small patch the face, its eyes and its hair close all
     around (mostly the face) is skin unless it is an eye (the round-pupil rule, skin_anatomy.eye_whites, and
     skin_anatomy.eyeish under it; an eye's white lies in its pupil's box, skin_anatomy.eye_boxes: anything white
     outside it is the forehead), a hueless white, or darker than the face's middle by BROW_DARK (a real brow or
     lash); an unmarked pixel with SKIN_AROUND or more marked neighbors and the face's own hue is skin too.
  C  body outlines.  On VV2-VV5 bodies, an outline pixel (it touches the transparent background) beside the marked
     skin, of the skin's hue and no darker than its middle by OUTLINE_DARK, with no cloth inside it, is skin.  The
     dark drawn outline stays as it is; the 1-px light band between the skin and that outline is skin when no cloth
     touches it.
  D  blush and freckles.  Below the eyes, a small dot of a color the face closes all around away from the face's
     middle (the lips are in the middle) is skin; and between the eyes and the mouth line (the lips are one blob on
     the mouth line), an unmarked pixel of a color with BLUSH_AROUND marked neighbors is skin.  By position.
  E  clothing.  On VV2-VV5 bodies, a small marked island whose border is mostly unmarked cloth of its own lightness
     (no dark outline round it, as a hand or an arm in front of the cloth has) is cloth: it comes out.
  F  bare skin left out.  VV4 male_bodies02 row 8 frames 8-15 and VV5 female_bodies12 row 4 frames 0, 1 and 6 get
     skin_release_gate's free fill (ITEMS now lists them).
  G  old heads.  In a frame where most of an old head's art (OLD_SAME) is the same as its young head's, pixel for
     pixel, the old mark is the young one (after A-D) on those same pixels (never on an eye's white).  VV1's gray
     heads are left out.

  T  VV1 man 3's fur trim (the owner, 2026-12-06: the light strip on top of the shoulder under the cape is fur
     trim).  In every frame of his row (male_bodies00, male_bodies10, male_actions00 row 3), a marked piece that
     ends above his belt and is short (TRIM_TALL) is the cape's trim: it comes out.  The arms run down to the belt or
     past it and stay.  By position, never by color (the trim is near the arm's color).

    python scripts/skin_audit_fixes_2026_12_06.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

See docs/skin-tones/audit-fixes-2026-12-06.md.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import skin_anatomy as SA  # noqa: E402
import skin_head_sweep as H  # noqa: E402
import skin_release_gate as G  # noqa: E402
import skin_vv45_heads_full as V  # noqa: E402

S = G.S
N8, N4 = SA.N8, SA.N4
GAMES = ("vv1", "vv2", "vv3", "vv4", "vv5")
BROW_DARK = 0.10      # above the eyes, a closed-in pixel this much darker than the face's middle is a brow or lash
SKIN_AROUND = 5       # an unmarked forehead pixel with this many marked neighbors (of 8) is skin
SKIN_HUE = 35         # degrees: the face's own hue, this near
LID_HUE = 25          # degrees: a pixel B or D tones is at most this far from the face's hue (never an iris or hair)
LIP_RED = 10          # the lips: below the eyes, the biggest unmarked blob redder than the face by this (degrees)
SKIN_COLORFUL = 1.6   # never more colorful than the face's middle by this (gold, beads, flowers)
GRAY = 0.02           # never hueless (gray or white hair): OKLab chroma below this
PATCH_MAX, PATCH_MAX_BIG = 24, 100   # a closed-in patch of the face has at most this many pixels
FACE_BORDER = 0.5     # and at least this share of its border is the face or an eye (not hair)
MOUTH_SHARE = 0.4      # the mouth line: the lowest this share of the face between the eyes and the chin
BLUSH_AROUND = 4       # a cheek pixel with this many marked neighbors (of 8) is skin
DOT_MAX = 4          # a blush dot or a freckle has at most this many pixels
DOT_SIDE = 0.2        # and lies this share of the face's width or more from its middle
OUTLINE_HUE = 40      # an outline pixel of the skin's hue, this near
HALO_GRAY = 0.03      # a halo pixel this colorless has no hue of its own
OUTLINE_DARK = 0.25   # and no darker than the skin's middle by this (the dark drawn outline stays as it is)
ISLAND_MAX = 60       # a marked island in cloth has at most this many pixels
ISLAND_CLOTH = 0.85   # and this share of its border is unmarked opaque art
PEEL_AROUND = 6       # a marked body pixel with this many of 8 neighbors unmarked cloth of its own texture is cloth:
PEEL_L, PEEL_HUE = 0.08, 20   # as light as it (OKLab L) and of its hue (degrees)
PEEL_ROUNDS = 3
ISLAND_FAR = 0.06     # and its color is this far (OKLab) from the frame's other skin: a hand is the skin's color
ISLAND_FLAT = 0.6    # of which this share is as light as the island (cloth, not a dark outline)
GRAY_CAP_SHARE = 0.7   # gray hair: chroma under this share of the face's chroma (its 80th percentile)
CAP_SPECK = 12         # marked specks this small left inside gray hair are hair
GRAY_CAP_L = 0.92      # and darker than this (a skin highlight can be nearly white)
BELT_DARK, BELT_PX = 0.2, 4   # VV1 man 3's belt: the first row in the figure's middle with this many dark px
TRIM_TALL = 0.5   # a trim piece is at most this share of the shoulder-to-belt height
MAN3 = {"male_bodies00", "male_bodies10", "male_actions00"}   # VV1 sheets where man 3 (row 3) shows
OLD_SAME = 0.5       # an old head is its young head's face where this share of the frame's art is the same
FREE_ITEMS ={("vv4", "male_bodies02"): {8: {tuple(range(8, 16)): G.FR}},
              ("vv5", "female_bodies12"): {4: {(0, 1, 6): G.FR}}}
OLD_PAIRS = {"vv2": [("male_heads", "male_heads_old"), ("female_heads", "female_heads_old")],
             "vv3": [("male_heads", "male_heads_old"), ("female_heads", "female_heads_old")],
             "vv4": [("male_heads00", "male_heads10"), ("female_heads00", "female_heads10"),
                     ("BigHeads00", "BigHeads10")],
             "vv5": [("male_heads00", "male_heads10"), ("female_heads00", "female_heads10"),
                     ("BigHeads00", "BigHeads10")]}


def _hue_off(h, ref):
    return np.abs((h - ref + 180) % 360 - 180)


def row_face_chroma(lc, A, m, cw, ch, y, big):
    """The face's middle chroma for one head row (one person), from its front frame: the frame with the most eye
    white found, and that frame's top eye row.  A side or back view has no two eyes; it is the same head, so it uses
    its front frame's face and eye line."""
    best, chroma, top = 0, None, None
    for x in range(0, A.shape[1] - cw + 1, cw):
        ys, xs = slice(y, y + ch), slice(x, x + cw)
        op = A[ys, xs] > 0
        eyes = SA.eye_whites(lc[ys, xs], op, big)
        n = int(eyes.sum())
        if n > best:
            face = SA.face_colors(lc[ys, xs], op, m[ys, xs] & op, eyes)
            if len(face) >= 8:
                best, chroma = n, float(np.percentile(np.hypot(face[:, 1], face[:, 2]), 80))
                top = int(np.nonzero(eyes.any(1))[0].min())
    return (chroma, top) if chroma else None


def gray_cap(lc, op, m, face_c, eye_top):
    """Gray or gray-blond hair: the pixels joined to the top of the head through colorless pixels (chroma under
    GRAY_CAP_SHARE of the face's), lighter than the drawn outline and darker than a skin highlight.  Only above the
    eye line (eye_top, from the row's front frame): below it, shaded skin is as colorless as gray hair."""
    lum, chroma, _ = SA.oklch(lc)
    low = op & (chroma < GRAY_CAP_SHARE * face_c) & (lum >= 0.3) & (lum < GRAY_CAP_L)
    low[eye_top:] = False
    top = np.zeros_like(op)
    for x in np.nonzero(op.any(0))[0]:
        t = np.nonzero(op[:, x])[0][0]
        top[t:t + 3, x] = True
    lab_, n = ndimage.label(low, N4)
    keep = np.unique(lab_[top & low])
    keep = keep[keep > 0]
    return np.isin(lab_, keep) if len(keep) else np.zeros_like(op)


def head_cell(lc, op, m, big, face_c=None):
    """A, B and D on one head frame (m changed in place).  Returns {class: pixels changed}."""
    out = {"A": 0, "B": 0, "D": 0}
    if not (m & op).any():
        return out
    before = m.copy()
    try:
        _head_cell(lc, op, m, big, face_c, out)
    finally:
        # never a new mark on an eye's white by the broad rules the tests hold every head to (the round-pupil boxes
        # can miss a big white): B and D only ever tone skin
        eyes = H.eye_whites(lc, op) | V.eye_whites(lc, op, V.BIG_PUPIL_MAX if big else V.PUPIL_MAX)
        back = m & ~before & eyes
        if back.any():
            m &= ~back
            n = int(back.sum())
            for k in ("D", "B"):
                take = min(n, out[k])
                out[k] -= take
                n -= take
    return out


def _head_cell(lc, op, m, big, face_c, out):
    lum, chroma, hue = SA.oklch(lc)
    eyes = SA.eye_whites(lc, op, big)
    # where the eyes are (the round-pupil eyes, or any white beside a pupil when those are missed): the hair cap
    # lies above them
    seen = eyes | SA.eyeish(lc, op, big)
    face = SA.face_colors(lc, op, m, seen)
    hair = SA.hair_region(lc, op, m, seen, face)
    # A: the hair comes out, but for the ring touching the face
    inhair = m & hair
    if inhair.any():
        ring = hair & ndimage.binary_dilation(m & ~hair, N8)
        gone = inhair & ~ring
        m &= ~gone
        out["A"] = int(gone.sum())
    # A: gray or gray-blond hair joined to the top of the head comes out whole (no ring: gray hair at the cap's
    # edge shows as dark patches when toned); the face's chroma is the row's front frame's (the same person)
    if face_c:
        cap = gray_cap(lc, op, m, *face_c)
        gone = m & cap
        if gone.any():
            m &= ~gone
            hair = hair | cap
            out["A"] += int(gone.sum())
            # and a few marked pixels left inside that hair, touching no other skin, are the hair's own
            il, n = ndimage.label(m & op, N8)
            for i in range(1, n + 1):
                comp = il == i
                if comp.sum() > CAP_SPECK:
                    continue
                border = ndimage.binary_dilation(comp, N8) & ~comp
                if (border & cap).sum() >= 0.6 * border.sum():
                    m &= ~comp
                    out["A"] += int(comp.sum())
    if not eyes.any() or len(face) < 8 or not (m & op).any():
        return out
    medL, medC = float(np.median(face[:, 0])), float(np.median(np.hypot(face[:, 1], face[:, 2])))
    medH = float(np.degrees(np.arctan2(np.median(face[:, 2]), np.median(face[:, 1]))))
    low = int(np.nonzero(eyes.any(1))[0].max())
    # an eye is only where a round pupil's box allows (a white patch above the pupils, wider than an eye, is the
    # forehead); a frame with no round pupil falls back on every white beside a pupil
    boxes = SA.eye_boxes(lc, op, big)
    rim = ndimage.binary_dilation(eyes, N8) | SA.eyeish(lc, op, big)
    if boxes.any():
        rim &= ndimage.binary_dilation(boxes, N8)
    # closed in by the face, its eyes and its hair (a lit patch or a dot between them is not open to the outside)
    # never a hueless white (an eye's white the eye rules missed, white hair at the hairline): only skin of a
    # color joins
    white = (lum >= SA.EYE_L) & (chroma < SA.EYE_C)
    eyewhite = white & (boxes if boxes.any() else np.ones_like(boxes))
    shut = ndimage.binary_fill_holes(m | hair | rim) & op & ~m & ~rim & ~hair & ~eyewhite
    # the lips: one connected blob below the eyes, redder and more colorful than the face; never toned by D
    redder = ((medH - hue + 180) % 360 - 180) >= LIP_RED
    below = np.zeros_like(op)
    below[low + 1:] = True
    lipc = op & ~m & below & redder & (chroma > medC) & ~((lum >= SA.EYE_L) & (chroma < SA.EYE_C))
    ll, nl = ndimage.label(lipc, N8)
    lips = np.zeros_like(op)
    if nl:
        sizes = ndimage.sum(lipc, ll, range(1, nl + 1))
        lips = ndimage.binary_dilation(ll == int(np.argmax(sizes)) + 1, N8)
    hl, n = ndimage.label(shut & ~lips, N8)
    cols = np.nonzero((m & op).any(0))[0]
    mid, width = (cols[0] + cols[-1]) / 2, max(1, cols[-1] - cols[0] + 1)
    face_or_eye = m | rim
    for i, sl in enumerate(ndimage.find_objects(hl), 1):
        comp = hl == i
        yy, xx = np.nonzero(comp)
        border = ndimage.binary_dilation(comp, N8) & ~comp
        if comp.sum() > (PATCH_MAX_BIG if big else PATCH_MAX) \
                or (border & face_or_eye).sum() < FACE_BORDER * border.sum():
            continue
        if yy.mean() <= low:
            # B: forehead and eyelids: skin unless as dark as a brow or a lash; never a colored band or ornament
            # (only an eyelid, touching its eye, may have a shade of its own)
            lid = (ndimage.binary_dilation(comp, N8) & rim).any()
            plain = float(_hue_off(hue[comp], medH).mean()) <= SKIN_HUE
            if (float(lum[comp].mean()) >= medL - BROW_DARK and (plain or lid)
                    and 0.3 * medC <= float(chroma[comp].mean()) <= SKIN_COLORFUL * medC):   # never gray hair
                # and pixel by pixel: never an iris or a pupil (a lid's own shade is near the skin's hue)
                comp &= (lum >= medL - BROW_DARK) & (_hue_off(hue, medH) <= LID_HUE)
                m |= comp
                out["B"] += int(comp.sum())
        elif comp.sum() <= DOT_MAX and abs(xx.mean() - mid) >= DOT_SIDE * width \
                and float(_hue_off(hue[comp], medH).mean()) <= 60:
            # D: a blush dot or a freckle on a cheek
            comp &= (lum >= medL - BROW_DARK) & (_hue_off(hue, medH) <= LID_HUE)
            m |= comp
            out["D"] += int(comp.sum())
    above = np.zeros_like(op)
    above[:low + 1] = True
    k = np.ones((3, 3), int)
    for _ in range(2):
        around = ndimage.convolve(m.astype(int), k, mode="constant") - m
        cand = (op & ~m & ~rim & ~hair & ~white & above & (around >= SKIN_AROUND) & (lum >= medL - BROW_DARK)
                & (chroma >= GRAY) & (chroma <= SKIN_COLORFUL * medC) & (_hue_off(hue, medH) <= SKIN_HUE))
        if not cand.any():
            break
        m |= cand
        out["B"] += int(cand.sum())
    # D by position: between the eyes' lowest row and the mouth line (the lowest MOUTH_SHARE of the face's rows,
    # where the lips are), an unmarked pixel of a color with BLUSH_AROUND or more marked neighbors is a cheek's
    # blush or freckle (or a nostril): skin
    rows = np.nonzero((m & op).any(1))[0]
    mouth = int(rows[-1] - MOUTH_SHARE * (rows[-1] - low)) if len(rows) else low
    band = np.zeros_like(op)
    band[low + 1:mouth] = True
    for _ in range(2):
        around = ndimage.convolve(m.astype(int), k, mode="constant") - m
        cand = op & ~m & ~rim & ~hair & ~white & ~lips & band & (around >= BLUSH_AROUND) & (chroma >= GRAY)
        if not cand.any():
            break
        m |= cand
        out["D"] += int(cand.sum())
    return out


def body_cell(lc, op, m):
    """C and E on one body frame (m changed in place).  Returns {class: pixels changed}."""
    out = {"C": 0, "E": 0}
    sk = m & op
    if sk.sum() < 6:
        return out
    lum, chroma, hue = SA.oklch(lc)
    medL = float(np.median(lum[sk]))
    medH = float(np.degrees(np.arctan2(np.median(lc[..., 2][sk]), np.median(lc[..., 1][sk]))))
    skin_mid = np.median(lc[sk], 0)
    # E: a marked island in the cloth
    il, n = ndimage.label(sk, N8)
    for i in range(1, n + 1):
        comp = il == i
        size = int(comp.sum())
        if size > ISLAND_MAX:
            continue
        border = ndimage.binary_dilation(comp, N8) & ~comp
        cloth = border & op & ~m
        if border.sum() == 0 or cloth.sum() < ISLAND_CLOTH * border.sum() or (border & ~op).any():
            continue
        flat = cloth & (lum >= float(np.median(lum[comp])) - 0.15)
        # and not of the frame's own skin color (a hand in front of the cloth is the skin's color; straw is not)
        rest = sk & ~comp
        if rest.sum() >= 6 and np.linalg.norm(np.median(lc[comp], 0) - np.median(lc[rest], 0)) <= ISLAND_FAR:
            continue
        if flat.sum() >= ISLAND_FLAT * cloth.sum():
            m &= ~comp
            out["E"] += size
    # E: a mark reaching into the cloth: a marked pixel with PEEL_AROUND or more of its 8 neighbors unmarked cloth
    # of its own lightness (no outline between) is cloth; peeled from the outside in, PEEL_ROUNDS times
    for _ in range(PEEL_ROUNDS):
        cloth = op & ~m
        same = np.zeros(m.shape, int)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                c2 = np.roll(np.roll(cloth, dy, 0), dx, 1)
                l2 = np.roll(np.roll(lum, dy, 0), dx, 1)
                h2 = np.roll(np.roll(hue, dy, 0), dx, 1)
                same += c2 & (np.abs(l2 - lum) <= PEEL_L) & (_hue_off(h2, hue) <= PEEL_HUE)
        peel = m & op & (same >= PEEL_AROUND) & (np.sqrt(((lc - skin_mid) ** 2).sum(-1)) > ISLAND_FAR)
        if not peel.any():
            break
        m &= ~peel
        out["E"] += int(peel.sum())
    # C: outline pixels of the skin
    edge = op & ndimage.binary_dilation(~op, N4, border_value=1)
    k = np.ones((3, 3), int)
    toned = ndimage.convolve((m & op).astype(int), k, mode="constant")
    inner_cloth = ndimage.convolve((op & ~m & ~edge).astype(int), k, mode="constant")
    medC = float(np.median(chroma[sk]))
    # of the skin's hue (a near-gray halo pixel has no hue to speak of: only its place decides)
    skin_hue = (_hue_off(hue, medH) <= OUTLINE_HUE) | (chroma < HALO_GRAY)
    # (a light halo pixel can be paler and grayer than the skin: only its place decides, and it is no ornament)
    cand = (edge & ~m & (toned >= 2) & (inner_cloth == 0) & (lum >= medL - OUTLINE_DARK)
            & (chroma <= SKIN_COLORFUL * medC) & skin_hue)
    if cand.any():
        m |= cand
        out["C"] = int(cand.sum())
    # C: the 1-px light band between the skin and its dark drawn outline (the outline touches the background): skin
    # when the skin is just inside it and no cloth is next to it
    sk = m & op
    outline = op & (lum < medL - OUTLINE_DARK) & ndimage.binary_dilation(~op, N8, border_value=1)
    band = (op & ~m & ~outline & ndimage.binary_dilation(outline, N8) & ndimage.binary_dilation(sk, N4)
            & (lum >= medL - OUTLINE_DARK) & (chroma <= SKIN_COLORFUL * medC) & skin_hue)
    other = op & ~m & ~outline & ~band
    band &= ndimage.convolve(other.astype(int), k, mode="constant") == 0
    if band.any():
        m |= band
        out["C"] += int(band.sum())
    return out


def fur_trim(lc, op, m):
    """VV1 man 3's cape trim (the owner, 2026-12-06: "Fur trim"): above his belt (the first dark band in the middle
    of the figure), marked skin that stays above the belt is the light trim on the cape's edge over the shoulder;
    marked skin that reaches below the belt, or runs more than TRIM_TALL of the way from the shoulder down to the
    belt, is an arm and stays.  Returns pixels out."""
    lum = lc[..., 0]
    ys = np.nonzero(op.any(1))[0]
    if len(ys) < 10:
        return 0
    belt = None
    for y in range(ys[0] + int(0.3 * (ys[-1] - ys[0])), ys[0] + int(0.75 * (ys[-1] - ys[0]))):
        if int((op[y] & (lum[y] < BELT_DARK)).sum()) >= BELT_PX:
            belt = y
            break
    if belt is None:
        return 0
    lab_, n = ndimage.label(m & op, N8)
    gone = np.zeros_like(op)
    for i in range(1, n + 1):
        comp = lab_ == i
        rows = np.nonzero(comp.any(1))[0]
        if rows.max() < belt and rows.max() - rows.min() + 1 <= TRIM_TALL * (belt - ys[0]):
            gone |= comp
    m &= ~gone
    return int(gone.sum())


def load_mask(marks, game, stem):
    return np.array(Image.open(marks / game / stem / "mask.png").convert("RGBA"))[..., 3] > 0


def do_sheet(job):
    images, marks, game, stem, m = job
    S.IMAGES, S.MARKS = images, marks
    a = G.stock(game, stem)
    A = a[..., 3]
    lc = S.lab(a)
    (cw, ch), heads = G.cell_of(game, stem)
    big = stem.startswith("Big")
    totals = {}
    if heads:
        for y in range(0, A.shape[0] - ch + 1, ch):
            face_c = row_face_chroma(lc, A, m, cw, ch, y, big)
            for x in range(0, A.shape[1] - cw + 1, cw):
                ys, xs = slice(y, y + ch), slice(x, x + cw)
                cell = m[ys, xs] & (A[ys, xs] > 0)
                r = head_cell(lc[ys, xs], A[ys, xs] > 0, cell, big, face_c)
                m[ys, xs] = cell
                for k, v in r.items():
                    totals[k] = totals.get(k, 0) + v
    elif game != "vv1":
        for y in range(0, A.shape[0] - ch + 1, ch):
            for x in range(0, A.shape[1] - cw + 1, cw):
                ys, xs = slice(y, y + ch), slice(x, x + cw)
                cell = m[ys, xs] & (A[ys, xs] > 0)
                r = body_cell(lc[ys, xs], A[ys, xs] > 0, cell)
                m[ys, xs] = cell
                for k, v in r.items():
                    totals[k] = totals.get(k, 0) + v
    elif stem in MAN3:   # VV1 man 3 is row 3 of these sheets (outfits 0-9); the *01/*11 sheets hold men 10-19
        y = 3 * ch
        for x in range(0, A.shape[1] - cw + 1, cw):
            ys, xs = slice(y, y + ch), slice(x, x + cw)
            cell = m[ys, xs] & (A[ys, xs] > 0)
            totals["fur trim"] = totals.get("fur trim", 0) + fur_trim(lc[ys, xs], A[ys, xs] > 0, cell)
            m[ys, xs] = cell
    return game, stem, m, totals


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    S.IMAGES, S.MARKS = args.images, args.marks
    masks = {}
    for game in GAMES:
        for d in sorted((args.marks / game).iterdir()):
            if d.is_dir() and (d / "mask.png").exists():
                masks[(game, d.name)] = load_mask(args.marks, game, d.name)
    # F: the free fill on the bare skin the gate left out
    for (game, stem), rows in FREE_ITEMS.items():
        new, _, report = G.fix_sheet(game, stem, rows, args.marks)
        masks[(game, stem)] = new
        print(f"{game} {stem} F: {sum(i for *_, i in report)} in, {sum(o for *_, o, _ in report)} out", flush=True)
    jobs = [(args.images, args.marks, g, s, m) for (g, s), m in masks.items()]
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for game, stem, m, totals in ex.map(do_sheet, jobs):
            masks[(game, stem)] = m
            if any(totals.values()):
                print(f"{game} {stem}: " + ", ".join(f"{k} {v}" for k, v in totals.items() if v), flush=True)
    # G: the old heads agree with the young where the art is the same
    for game, pairs in OLD_PAIRS.items():
        for young, old in pairs:
            if (game, young) not in masks or (game, old) not in masks:
                continue
            ay, ao = G.stock(game, young), G.stock(game, old)
            if ay.shape != ao.shape:
                continue
            same = (ay == ao).all(-1) & (ay[..., 3] > 0)
            # only where it is the same face: most of the frame's art is the same, pixel for pixel (an eye's white
            # is the same white in every frame, so a lone match says nothing); never an eye's white
            (cw, ch), _ = G.cell_of(game, old)
            for y in range(0, same.shape[0] - ch + 1, ch):
                for x in range(0, same.shape[1] - cw + 1, cw):
                    cell = (slice(y, y + ch), slice(x, x + cw))
                    opaque = max(1, int(((ay[cell][..., 3] > 0) | (ao[cell][..., 3] > 0)).sum()))
                    if same[cell].sum() < OLD_SAME * opaque:
                        same[cell] = False
            lc = S.lab(ao)
            same &= ~((lc[..., 0] >= SA.EYE_L) & (np.hypot(lc[..., 1], lc[..., 2]) < SA.EYE_C))
            diff = same & (masks[(game, young)] != masks[(game, old)])
            masks[(game, old)] = np.where(same, masks[(game, young)], masks[(game, old)])
            print(f"{game} {old} G: {int(diff.sum())} pixels now as {young}", flush=True)
    changed = 0
    for (game, stem), m in masks.items():
        a = G.stock(game, stem)[..., 3]
        old = load_mask(args.marks, game, stem)
        if not ((m & (a > 0)) != (old & (a > 0))).any():
            continue
        changed += 1
        if args.write:
            for leaf, alpha in G.full_marks(m, a).items():
                Image.fromarray(S.white(alpha)).save(args.marks / game / stem / leaf)
    print(f"{changed} sheets changed", flush=True)
    if args.write:
        S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
