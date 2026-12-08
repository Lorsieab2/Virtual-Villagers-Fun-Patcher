"""The v1.35.103 release gate's forehead fix (2026-12-08): every light pixel between the hair's edge and the eyes is
skin, and goes into the head mark.

The owner, 2026-12-06: "its better to go up to the hairline and paint instead of trying to avoid it"; 2026-12-08, of
the Ebony and Porcelain renders of VV1 men's heads row 5 and VV4 women's heads00 row 12: "Theres still light pixels in
the hairline."  The art draws a light highlight band or light specks on the forehead just under the hair (cream or
yellow, often lighter than any other skin of the head), and the marks left them out, so on a dark tone they stay
pale.

Per head frame, against the frame's own mark:
  forehead   an unmarked pixel above the eyes that is skin-colored (near one of the frame's marked colors, or a pale
             highlight), light (FORE_L below the frame's middle skin at most), not a neutral gray (FORE_GRAY: white or
             gray hair), no more colorful than the skin (FORE_MORE_C over its middle chroma: blond hair is), not an eye
             (skin_anatomy.eye_whites, eyeish, an iris), not a pink or purple brow mark (BROW_HUES) and not the hair
             joined to the cap (skin_anatomy.hair_region); and in the forehead band: at most FORE_STEPS pixels above
             the face (the mark's largest piece, never a stray mark in the hair) in its column, or in the FORE_EYE rows
             over the eyes across the face.  A piece that runs on into light pixels outside the band (a light strand:
             blond hair), that touches the outline (the hair's edge), or that has skin over most of it and is darker
             than the middle skin (a brow) stays out.
One pass from the marks as they were: only mark pixels go in; nothing comes out.  Every tone layer follows mask.png
whole, and the manifest is pinned again.  The owner's hand-ruled cells (as skin_gate_eyes_2026_12_07.SKIP) are
skipped.

    python scripts/skin_gate_forehead_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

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

N4 = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
N8 = np.ones((3, 3), bool)
FORE_L = 0.10          # a forehead pixel is at most this much darker than the frame's middle skin (lighter: any)
FORE_C = 0.16          # and no more colorful than this (red or orange hair, a red headband, are)
FORE_STEPS = 2         # it is at most this many pixels above the mark in its column
FORE_NEAR = 0.05       # OKLab: this near one of the frame's marked skin colors is skin-colored
FORE_STRAND = 0.10     # a skin-colored pixel above the band this light (to the middle skin) is light hair
FORE_EYE = 5           # the rows just over the eyes that are forehead, across the face
FORE_EYE_C = 0.07      # a speck beside an eye at least this colorful (cream, yellow) may be forehead
FORE_BROW = 3          # a piece with marked skin this near above most of it is a brow (the forehead is over it)
FORE_WHITE_C = 0.06  # or lighter than FORE_L under the middle skin and at most this colorful (a highlight)
FORE_GRAY = 0.012      # and at least this colorful: a neutral gray is white or gray hair
FORE_MORE_C = 0.025    # and at most this much more colorful than the frame's middle skin (more: blond hair)
FORE_TOUCH_L = 0.18    # a lone speck touching the mark: at most this much darker than the middle skin
FORE_SPECK = 0.15      # a speck: every unmarked pixel round it at least this much darker
BROW_HUES = (-90, 15)  # OKLCh hues of the pink and purple brow marks (and the lips' pink): never forehead
BROW_C = 0.05


def forehead(lc, op, m, big):
    """The forehead pixels of one head frame (pixels not in m)."""
    L, C, H = SA.oklch(lc)
    if m.sum() < 15:
        return np.zeros_like(m)
    iris = op & (C >= SA.EYE_IRIS_C) & ((H <= -40) | (H >= 110)) & (L < SA.EYE_L)
    eyes = SA.eye_whites(lc, op, big) | SA.eyeish(lc, op, big) | iris
    rows = np.nonzero(m.any(1))[0]
    ey = np.nonzero(eyes.any(1))[0]
    eye_top = ey.min() if len(ey) else rows.min() + (rows.max() - rows.min()) // 3
    above = np.zeros_like(m)
    above[:eye_top + 1] = True
    mid = np.median(L[m])
    pink = (C >= BROW_C) & (H >= BROW_HUES[0]) & (H <= BROW_HUES[1])
    # the frame's own skin colors; a pixel this near one of them, or lighter than the middle skin and nearly
    # colorless (a highlight), is skin-colored
    skin = np.unique(np.round(lc[m] / 0.01).astype(int), axis=0) * 0.01
    flat = lc.reshape(-1, 3)
    near = np.full(flat.shape[0], 9.0)
    for k in range(0, len(skin), 256):
        d = np.sqrt(((flat[:, None, :] - skin[None, k:k + 256, :]) ** 2).sum(-1)).min(1)
        near = np.minimum(near, d)
    near = near.reshape(m.shape)
    # never a neutral gray (white or gray hair, an eye's white): skin is always a little warm
    # and never more colorful than the skin (FORE_MORE_C over its middle chroma): a highlight pales, blond hair does not
    like = ((near <= FORE_NEAR) | (C <= FORE_WHITE_C)) & (L >= mid - FORE_L) & (C >= FORE_GRAY) \
        & (C <= np.median(C[m]) + FORE_MORE_C)
    # beside an eye only a cream or yellow speck (an eye's white, lashes and iris are hueless, dark or blue)
    by_eye = ndimage.binary_dilation(eyes, N8) & ~((C >= FORE_EYE_C) & (H >= 40) & (H <= 110))
    like &= op & ~m & above & ~eyes & ~by_eye & ~pink & (C <= FORE_C)
    like &= ~SA.hair_region(lc, op, m, eyes)            # the hair joined to the cap (blond, gray, a headdress)
    # the band: the mark goes on at most FORE_STEPS pixels below it in its column (the forehead under the hair)
    # (grown from the face, the mark's largest piece, never from a stray mark in the hair)
    pieces, n = ndimage.label(m, N8)
    face = pieces == np.argmax(np.bincount(pieces.ravel())[1:]) + 1
    band = np.zeros_like(m)
    for k in range(1, FORE_STEPS + 1):
        band[:-k] |= face[k:]
    # and the FORE_EYE rows just over the eyes, across the face (the forehead between the bangs and the eyes)
    cols = np.nonzero(m.any(0))[0]
    band[max(eye_top - FORE_EYE, 0):eye_top + 1, cols.min():cols.max() + 1] = True
    skin_above = np.zeros_like(m)
    for k in range(1, FORE_BROW + 1):
        skin_above[k:] |= m[:-k]
    out = np.zeros_like(m)
    # light hair or a light headdress outside the band (blond hair, a light strand, gold)
    strand = op & ~m & ~band & ~ndimage.binary_dilation(eyes, N8) & (L >= mid - FORE_STRAND)
    lab_, n = ndimage.label(like & band, N8)
    for i in range(1, n + 1):
        piece = lab_ == i
        if (ndimage.binary_dilation(piece, N8) & strand).any():   # runs on up into light hair: hair, stays
            continue
        if (piece & skin_above).sum() * 2 > piece.sum() and L[piece].mean() < mid:
            continue                                              # forehead skin over it, darker: a brow, stays
        if (ndimage.binary_dilation(piece, N8) & ~op).any():     # at the head's outline: the hair's edge, stays
            continue
        out |= piece
    # then a lone light speck touching the mark or the band just put in (a highlight dot left in the hairline, every
    # unmarked pixel round it FORE_SPECK darker) may be a little darker still (FORE_TOUCH_L)
    have = m | out
    ring = np.where(have | ~op, -1.0, L)
    brightest = ndimage.maximum_filter(ring, footprint=np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]], bool),
                                       mode="constant", cval=-1.0)
    speck = ndimage.binary_dilation(have, N4) & ~have & band & (L >= mid - FORE_TOUCH_L) & (brightest <= L - FORE_SPECK) \
        & (C >= FORE_GRAY) & (C <= np.median(C[m]) + FORE_MORE_C)
    speck &= op & above & ~eyes & ~by_eye & ~pink & (C <= FORE_C) & ~SA.hair_region(lc, op, m, eyes)
    return out | speck

def fix_sheet(game, stem, marks):
    """The sheet's new mark and the pixels put in."""
    a = E.stock(game, stem)
    op = a[..., 3] > 0
    m = (np.array(Image.open(marks / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0) & op
    cw, ch = E.art.spec_named(game, f"{stem}.png")["cell"]
    lc = E.S.lab(a)
    add = np.zeros_like(m)
    for y in range(0, a.shape[0] - ch + 1, ch):
        for x in range(0, a.shape[1] - cw + 1, cw):
            if (game, stem, y // ch, x // cw) in E.SKIP:
                continue
            s = (slice(y, y + ch), slice(x, x + cw))
            add[s] |= forehead(lc[s], op[s], m[s], cw >= 80)
    add &= ~release_eye_whites(game, stem, a)
    return m | add, a[..., 3], add


def release_eye_whites(game, stem, a):
    """The eye whites the release tests hold the marks to (skin_head_sweep for VV1-VV3, skin_vv45_heads_full for VV4
    and VV5): a light speck those take for a tiny eye's white is never put in."""
    if game <= 3:
        import skin_head_sweep as H
        return H.eye_whites(E.S.lab(a), a[..., 3] > 0)
    import skin_vv45_heads_full as F
    return F.eye_whites(F.S.lab(a), a[..., 3] > 0, F.BIG_PUPIL_MAX if stem.startswith("BigHeads") else F.PUPIL_MAX)


def cells(add, game, stem):
    """{(row, frame): pixels put in} of a sheet."""
    cw, ch = E.art.spec_named(game, f"{stem}.png")["cell"]
    out = {}
    for y, x in zip(*np.nonzero(add)):
        k = (int(y // ch), int(x // cw))
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))


def head_sheets():
    for game in range(1, 6):
        for spec in E.art.sheets_of(game):
            if spec["kind"] == "heads" and not spec["name"].startswith("vvfp_grey"):
                yield game, Path(spec["name"]).stem


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    E.S.IMAGES, E.S.MARKS = args.images, args.marks
    for game, stem in head_sheets():
        try:
            new, A, add = fix_sheet(game, stem, args.marks)
        except FileNotFoundError:
            continue
        print(f"vv{game} {stem}: {int(add.sum())} forehead pixels in {len(cells(add, game, stem))} frames", flush=True)
        if args.write and add.any():
            out = args.marks / f"vv{game}" / stem
            Image.fromarray(E.S.white(np.where(new, 255, 0).astype(np.uint8))).save(out / "mask.png")
            for tone in range(1, E.TONES + 1):
                path = out / f"skin_{tone:02d}.png"
                old = np.array(Image.open(path).convert("RGBA"))[..., 3] if path.is_file() else np.zeros_like(A)
                # each tone keeps its own (soft) edges; a pixel put in is whole skin
                alpha = np.where(add, A, np.where(new, np.where(old > 0, old, A), 0)).astype(np.uint8)
                Image.fromarray(E.S.white(alpha)).save(path)
    if args.write:
        E.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
