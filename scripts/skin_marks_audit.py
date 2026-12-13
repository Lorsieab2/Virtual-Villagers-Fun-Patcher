"""Count what is still wrong in the skin marks of every VV1-VV5 head and body sheet.

The owner, 2026-12-05: "Check all the heads and bodies for the release."  Per game and sheet, one frame at a time:

- part shares: marked pixels where a tone layer has less alpha than the sprite (the game's own light skin shows
  through in a dark tone);
- light left out: an unmarked pixel, not dark and not an odd hue (blue, green, purple), at least as light as the
  row's middle skin, with 6 or more of its 8 neighbors marked (a light speck inside the skin);
- eye whites toned (heads): a marked near-white pixel (L >= 0.80, chroma < 0.05) touching a pupil (a small dark
  patch) or an iris (a colored pixel of a blue, green or purple hue);
- dark toned: a marked pixel darker than the row's middle skin less 0.30 and under L 0.45 (brows, lashes, outlines,
  black markings);
- lips toned (heads): a marked red pixel (hue under 35 degrees, chroma 0.08 or more) darker than the frame's middle
  skin less 0.10 and pinker than it (a* 0.04 more and b* 0.03 less, or a* 0.08 more), as
  scripts/skin_head_features_out.py takes lips out;
- odd hue toned: a marked pixel of a blue, green or purple hue (cloth, eye color, paint).

Dark and odd-hue pixels on the edge of the mark (touching an unmarked pixel) are counted apart: those are the
sprite's dark outline and the blended pixels where skin meets cloth, and the toner keeps their shading.  Near-white
pixels left out (L >= 0.80, chroma < 0.05: eye whites, teeth, silver jewelry, white cloth) are counted apart from
light skin left out.

The owner's own decisions are counted apart, as "owner-approved exceptions", and taken out of the eye whites and
part shares: the near-white pixels the owner named as skin (owner_skin: VV2 man 5's white forehead patch; the VV3
headband man's pale specks and highlights) and the VV4 bald crowns toned at partial strength on tones 6-10
(crown_shares; the owner, 2026-12-08: "sure A"), and the light forehead pixels the owner made skin
(owner_foreheads; the owner, 2026-12-10: "the eye whites are already correct so the rest of the light pixels are
skin"), the VV1-VV3 eye pixels made neat like the cleaner eye (owner_eyes; the owner, 2026-12-10: "fix this
guy's eyes. the right one should be like the left. same for all heads"), and the light pixels beside a VV4/VV5 eye
made skin so each eye's white is a neat shape like the other eye mirrored (owner_eye_smears; the owner, 2026-12-10:
"the right eye is not a neat circle like the left one. and the smeared eye too."), and the pale skin patches on two
VV4/VV5 male faces (owner_highlights_left; the owner, 2026-12-10: "why do these two heads have giant white patches on
them"), the sweep of every light face pixel that is not an eye white (owner_highlights_sweep), and the light spots
left on Ebony (owner_light_spots; the owner, 2026-12-11: "Make sure all light spots are covered on the face!!!"),
and the light face pixels by the eyes and on a forehead re-toned on 2026-12-13 (owner_retone; applied by the Virtual
Villagers chat under the same rules, not picked by the owner one by one), which are counted only there.

Hair and cloth of a skin-like color cannot be told from skin by numbers alone; those were checked by eye against
the owner's descriptions (docs/skin-tones/outfit-and-head-descriptions.md).

    python scripts/skin_marks_audit.py --images <folder with the games' "Virtual Villagers - <title>" folders>

Writes one line per sheet with every count, and a total per game.  See docs/skin-tones/body-sweep.md.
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
import skin_body_sweep as B

import vv_skin_tone_art as art

S = B.S
N8 = np.ones((3, 3), bool)
COUNTS = ("part shares", "light left out", "eye whites toned", "dark toned", "lips toned", "odd hue toned",
          "dark toned on the edge", "odd hue toned on the edge", "white left out")
APPROVED = "owner-approved exceptions"


def _hue(lc):
    return np.degrees(np.arctan2(lc[..., 2], lc[..., 1])), np.hypot(lc[..., 1], lc[..., 2])


def eye_whites(lc, op, big=False):
    """Near-white pixels touching a pupil or an iris, and near-white touching those (as the head sweeps)."""
    L = lc[..., 0]
    h, c = _hue(lc)
    white = op & (L >= 0.80) & (c < 0.05)
    lab_, n = ndimage.label(op & (L < 0.45), N8)
    small = np.zeros(op.shape, bool)
    if n:
        size = np.bincount(lab_.ravel(), minlength=n + 1)
        keep = size <= (64 if big else 16)
        keep[0] = False
        small = keep[lab_]
    iris = op & (c >= 0.05) & ((h <= -40) | (h >= 110))
    eye = white & ndimage.binary_dilation(small | iris, N8)
    return eye | (white & ndimage.binary_dilation(eye, N8))


def owner_skin(game, stem, shape):
    """The near-white pixels the owner named as skin, which the eye-white rule would call an eye white: the 'tone'
    boxes of the per-cell edits (VV2 man 5's white forehead patch, scripts/skin_audit_fixes_2026_12_06.py) and the
    VV3 headband man's pale specks and highlights (the owner, 2026-12-07: "Fix both";
    scripts/skin_gate_eye_whites_2026_12_08.py)."""
    import skin_audit_fixes_2026_12_06 as F
    import skin_gate_eye_whites_2026_12_08 as W
    out = np.zeros(shape, bool)
    edits = F.CELL_EDITS.get((game, stem), {})
    if edits:
        (cw, ch), _ = F.G.cell_of(game, stem)
        for (r, c), ops in edits.items():
            for op, y0, y1, x0, x1 in ops:
                if op == "tone":
                    out[r * ch + y0:r * ch + y1 + 1, c * cw + x0:c * cw + x1 + 1] = True
    return out | W.owner_specks(game, stem, shape)


def owner_foreheads(game, stem, shape):
    """The light forehead pixels the owner made skin (2026-12-10: "Sure. And fix the light pixels on the foreheads.
    the eye whites are already correct so the rest of the light pixels are skin"; the reviewed list FOREHEADS of
    scripts/skin_gate_highlights_2026_12_10.py).  Marked, they are counted only here, never as an eye white or an
    odd hue."""
    import skin_gate_highlights_2026_12_10 as H
    return H.L.pixels(H.FOREHEADS, game, stem, shape)


def owner_eyes(game, stem, shape):
    """The VV1-VV3 eye pixels the owner had made neat like the cleaner eye (2026-12-10: "fix this guy's eyes. the
    right one should be like the left. same for all heads", "i mean the right eye is not a neat circle like the left
    one. and the smeared eye too."; the reviewed lists UNTONE and TONE of
    scripts/skin_gate_eyes_vv123_2026_12_10.py).  They are counted only here, never as an eye white toned, a white
    or light pixel left out, or an odd hue."""
    import skin_gate_eyes_vv123_2026_12_10 as Y
    return Y.pixels(game, stem, shape)


def owner_eye_smears(game, stem, shape):
    """The light pixels beside a VV4/VV5 eye that the owner made skin so each eye's white is a neat shape like the
    other eye mirrored (2026-12-10, of VV4 male_heads10 r20 f5: "fix this guy's eyes. the right one should be like
    the left. same for all heads" and "i mean the right eye is not a neat circle like the left one. and the smeared
    eye too."; the reviewed list SMEARS of scripts/skin_gate_eyes_vv45_2026_12_10.py).  Marked, they are counted
    only here."""
    import skin_gate_eyes_vv45_2026_12_10 as V
    return V.L.pixels(V.SMEARS, game, stem, shape)


def owner_highlights_left(game, stem, shape):
    """The pale skin patches on VV4/VV5 male heads rows 10 and 11 that the owner had toned (2026-12-10, of VV4
    male_heads10 r10 f5 and r11 f5: "why do these two heads have giant white patches on them"; the reviewed list LEFT
    of scripts/skin_gate_highlights_left_2026_12_10.py).  Marked, they are counted only here."""
    import skin_gate_highlights_left_2026_12_10 as P
    return P.pixels(game, stem, shape)


def owner_highlights_sweep(game, stem, shape):
    """The light face pixels, not eye whites, that the owner had made skin on every head sheet (2026-12-10: "the eye
    whites are already correct so the rest of the light pixels are skin"; the reviewed list SWEEP of
    scripts/skin_gate_highlights_sweep_2026_12_10.py).  Marked, they are counted only here."""
    import skin_gate_highlights_sweep_2026_12_10 as W
    return W.pixels(game, stem, shape)


def owner_light_spots(game, stem, shape):
    """The light spots left on Ebony that the owner had covered on every head sheet (2026-12-11: "Make sure all light
    spots are covered on the face!!!"; the reviewed list LIGHT_SPOTS of scripts/skin_gate_light_spots_2026_12_11.py).
    Marked, they are counted only here."""
    import skin_gate_light_spots_2026_12_11 as S2
    return S2.pixels(game, stem, shape)


def owner_retone(game, stem, shape):
    """The light face pixels by the eyes and on a forehead re-toned on 2026-12-13 (the owner, 2026-12-10: "the eye
    whites are already correct so the rest of the light pixels are skin", and 2026-12-11: "Make sure all light spots
    are covered on the face!!!"; the reviewed list RETONE of scripts/skin_gate_retone_2026_12_13.py).  Marked, they
    are counted only here."""
    import skin_gate_retone_2026_12_13 as R
    return R.pixels(game, stem, shape)


def crown_shares(game, stem, folder, shape, cell, alpha=None):
    """The VV4 bald crowns toned at partial strength on tones 6-10 (the owner, 2026-12-08: "sure A";
    scripts/skin_gate_scalp_2026_12_08.py): the painted crown pixels (its CROWN_PIXELS, and nothing else of the
    frame) whose every weak tone layer holds exactly that tone's CROWN_SHARE of the sprite's alpha and every other
    layer is whole.  A missing layer holds nothing, so no pixel of that sheet is excepted.  `alpha`: the sprite's
    alpha (default: the game's own sheet)."""
    import skin_gate_scalp_2026_12_08 as C
    where = C.crown_pixels(game, stem, shape, cell)
    if not where.any():
        return where
    a = (S.stock(game, stem)[..., 3] if alpha is None else alpha).astype(int)
    for tone in range(1, B.TONES + 1):
        leaf = f"skin_{tone:02d}.png"
        path = folder / leaf
        layer = (np.array(Image.open(path).convert("RGBA"))[..., 3].astype(int) if path.exists()
                 else np.zeros(shape, int))
        share = C.CROWN_SHARE.get(leaf)
        want = a if share is None else np.round(a * share / 255).astype(int)
        where &= np.abs(layer - want) <= 1
    return where


def sheet_maps(game, spec, folder):
    """{count: a sheet-sized map of the pixels it counts}, plus "owner-approved exceptions": the eye whites and part
    shares the owner approved (owner_skin, crown_shares), which are taken out of those two counts."""
    stem = Path(spec["name"]).stem
    a = S.stock(game, stem)
    A = a[..., 3]
    mask = np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3] > 0
    out = {k: np.zeros(A.shape, bool) for k in COUNTS + (APPROVED,)}
    on = mask & (A > 0)
    for tone in range(1, B.TONES + 1):
        path = folder / f"skin_{tone:02d}.png"
        layer = np.array(Image.open(path).convert("RGBA"))[..., 3] if path.exists() else np.zeros(A.shape)
        out["part shares"] |= on & (layer.astype(int) < A)
    lc = S.lab(a)
    cw, ch = spec["cell"]
    heads = spec["kind"] == "heads"
    for y0 in range(0, A.shape[0] - ch + 1, ch):
        for x0 in range(0, A.shape[1] - cw + 1, cw):
            ys, xs = slice(y0, y0 + ch), slice(x0, x0 + cw)
            op, m, l = A[ys, xs] > 0, mask[ys, xs] & (A[ys, xs] > 0), lc[ys, xs]
            if m.sum() < 4:
                continue
            L = l[..., 0]
            mid = float(np.median(L[m]))
            h, c = _hue(l)
            odd = op & ~B._hue_ok(l)
            dark = op & (L < min(mid - B.DARK, B.DARK_MAX))
            around = ndimage.convolve(m.astype(int), np.ones((3, 3), int), mode="constant") - m
            left = op & ~m & ~odd & ~dark & (around >= B.SPECK_AROUND) & (L >= mid)
            white = (L >= 0.80) & (c < 0.05)
            edge = m & ~ndimage.binary_erosion(m, N8)
            cell = {"light left out": left & ~white, "white left out": left & white, "dark toned": m & ~edge & dark,
                    "odd hue toned": m & ~edge & odd, "dark toned on the edge": edge & dark,
                    "odd hue toned on the edge": edge & odd}
            if heads:
                cell["eye whites toned"] = m & eye_whites(l, op, big=cw >= 80)
                da = l[..., 1] - float(np.median(l[..., 1][m]))
                db = float(np.median(l[..., 2][m])) - l[..., 2]
                pinker = (da >= 0.04) & ((db >= 0.03) | (da >= 0.08))
                cell["lips toned"] = m & pinker & (h < 35) & (h > -60) & (c >= 0.08) & (L < mid - 0.10)
            for k, v in cell.items():
                out[k][ys, xs] |= v
    eyes = out["eye whites toned"] & owner_skin(game, stem, A.shape)
    crowns = out["part shares"] & crown_shares(game, stem, folder, A.shape, (cw, ch))
    out["eye whites toned"] &= ~eyes
    out["part shares"] &= ~crowns
    brows = (owner_foreheads(game, stem, A.shape) | owner_eye_smears(game, stem, A.shape)
             | owner_highlights_left(game, stem, A.shape)
             | owner_highlights_sweep(game, stem, A.shape)
             | owner_light_spots(game, stem, A.shape)
             | owner_retone(game, stem, A.shape)) & mask & (A > 0)
    neat = owner_eyes(game, stem, A.shape) & (A > 0)
    for k in COUNTS:
        out[k] &= ~(brows | neat)
    out[APPROVED] = eyes | crowns | brows | neat
    return out


def audit_sheet(game, spec, folder):
    return {k: int(v.sum()) for k, v in sheet_maps(game, spec, folder).items()}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    args = p.parse_args(argv)
    S.IMAGES, S.MARKS = args.images, args.marks
    S.TITLES.update(B.TITLES)
    print("game sheet: " + ", ".join(COUNTS + (APPROVED,)))
    for g in range(1, 6):
        game = f"vv{g}"
        total = dict.fromkeys(COUNTS + (APPROVED,), 0)
        for spec in art.sheets_of(g):
            stem = Path(spec["name"]).stem
            folder = args.marks / game / stem
            if not (folder / "mask.png").exists():
                continue
            if not (S.IMAGES / f"Virtual Villagers - {S.TITLES[game]}" / "Images" / spec["name"]).exists():
                print(f"{game} {stem}: no game art (made by the patcher)")
                continue
            out = audit_sheet(game, spec, folder)
            for k in total:
                total[k] += out[k]
            print(f"{game} {stem}: " + ", ".join(str(out[k]) for k in total), flush=True)
        print(f"{game} TOTAL: " + ", ".join(f"{k} {total[k]}" for k in total), flush=True)


if __name__ == "__main__":
    main()
