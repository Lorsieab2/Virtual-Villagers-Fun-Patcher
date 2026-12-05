"""Skin marks for Grey Hair at 55's old heads (A New Home): assets/vv1_grey_hair/vvfp_grey_<sex>_heads.png.

The owner, 2026-12-04: "Oh do my vv1 old heads mod too", and of those heads, verbatim:
"Theyre just recolors of the young heads except these male heads:
16: thin strip of hair in middle of head and fu manchu mustache
19 has a long beard"

So every old head has the skin of the young VV1 head of the same row and frame (the gray sheets line up pixel for
pixel with the game's male_heads.png and female_heads.png), less every pixel the gray recolor changed: the hair
(now grey), the brows, man 16's strip of hair and Fu Manchu mustache, and man 19's beard.  Skin is untouched by
the recolor, so a pixel whose color the old sheet keeps (within SAME in OKLab) is still skin.  An eye's white is
never skin.  Every skin pixel is whole skin in every tone, as on the other VV1-VV3 heads
(docs/skin-tones/head-sweep.md).  Written to owner_edits/vv1/vvfp_grey_<sex>_heads/ (mask.png and skin_01..10),
where "VVFP Skin Tones" picks them up for the gray sheets; without them it falls back to its color mask.

    python scripts/skin_grey_heads.py --images <folder with "Virtual Villagers - A New Home/Images"> [--write]

`--young` is the marks folder the young heads' marks are read from (default: the repository's own).
See docs/skin-tones/grey-heads.md.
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
import skin_masks_from_descriptions as S  # noqa: E402

GREY = ROOT / "assets" / "vv1_grey_hair"
SEXES = ("female", "male")
SAME = 0.04          # OKLab distance under which the old sheet kept the young pixel's color
# a young skin pixel the recolor changed but left skin-colored (chroma at least SKIN_C, a skin hue between
# SKIN_H degrees) is still skin; gray hair, brows and beard have hardly any color
SKIN_C, SKIN_H = 0.05, (20.0, 110.0)
# gray hair: chroma under HAIR_C and L between HAIR_L (never skin)
HAIR_C, HAIR_L = 0.02, (0.45, 0.90)
N8 = np.ones((3, 3), bool)
# an eye's white: near-white (L at least EYE_L, chroma under EYE_C) touching a pupil (a dark patch, L under
# EYE_DARK, of at most PUPIL_MAX pixels) or an iris (chroma at least EYE_IRIS_C, blue, green or purple), and the
# near-white touching those (the same test as scripts/skin_head_sweep.py)
EYE_L, EYE_C, EYE_DARK, EYE_IRIS_C, PUPIL_MAX = 0.80, 0.05, 0.45, 0.05, 16


def grey_sheet(sex):
    return np.array(Image.open(GREY / f"vvfp_grey_{sex}_heads.png").convert("RGBA"))


def eye_whites(lc, op):
    lum = lc[..., 0]
    chroma = np.hypot(lc[..., 1], lc[..., 2])
    hue = np.degrees(np.arctan2(lc[..., 2], lc[..., 1]))
    dark = op & (lum < EYE_DARK)
    lab_, n = ndimage.label(dark, N8)
    small = np.bincount(lab_.ravel(), minlength=n + 1) <= PUPIL_MAX
    small[0] = False
    iris = op & (chroma >= EYE_IRIS_C) & ((hue <= -40) | (hue >= 110))
    core = small[lab_] | iris
    near_white = op & (lum >= EYE_L) & (chroma < EYE_C)
    w = near_white & ndimage.binary_dilation(core, N8)
    return w | (near_white & ndimage.binary_dilation(w, N8))


def grey_skin(young_art, young_mask, grey_art):
    """(skin, recolored, eyes) of an old-head sheet: the young skin the recolor kept, the young skin it changed,
    and the eye whites taken out."""
    gl, yl = S.lab(grey_art), S.lab(young_art)
    op = (grey_art[..., 3] > 0) & (young_art[..., 3] > 0)
    kept = np.sqrt(((gl - yl) ** 2).sum(2)) <= SAME
    # a pixel the recolor shaded but left skin-colored (the soft edge beside the new strip, mustache or beard)
    chroma = np.hypot(gl[..., 1], gl[..., 2])
    hue = np.degrees(np.arctan2(gl[..., 2], gl[..., 1]))
    kept |= (chroma >= SKIN_C) & (hue > SKIN_H[0]) & (hue < SKIN_H[1])
    eyes = eye_whites(gl, grey_art[..., 3] > 0)
    # gray hair: no color of its own and neither dark nor white (a stray gray pixel a young mark took, such as a
    # speck where man 16's strip begins)
    hair = (chroma < HAIR_C) & (gl[..., 0] > HAIR_L[0]) & (gl[..., 0] < HAIR_L[1])
    skin = young_mask & op & kept & ~eyes & ~hair
    return skin, young_mask & op & ~kept, young_mask & op & kept & eyes


def full_marks(skin, alpha):
    """{file: alpha}: mask.png white on the skin; every tone whole skin there (the sheet's own alpha)."""
    on = skin & (alpha > 0)
    marks = {"mask.png": np.where(on, 255, 0).astype(np.uint8)}
    for tone in range(1, S.vv_skin_tones.TONE_COUNT + 1):
        marks[f"skin_{tone:02d}.png"] = np.where(on, alpha, 0).astype(np.uint8)
    return marks


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--young", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    S.IMAGES = args.images
    for sex in SEXES:
        young = S.stock("vv1", f"{sex}_heads")
        grey = grey_sheet(sex)
        if grey.shape != young.shape:
            raise SystemExit(f"vvfp_grey_{sex}_heads.png is {grey.shape}, not the young sheet's {young.shape}")
        ym = np.array(Image.open(args.young / "vv1" / f"{sex}_heads" / "mask.png").convert("RGBA"))[..., 3] > 0
        skin, recolored, eyes = grey_skin(young, ym, grey)
        for row in range(grey.shape[0] // 65):
            ys = slice(row * 65, (row + 1) * 65)
            print(f"{sex} row {row}: {int(skin[ys].sum())} skin, {int(recolored[ys].sum())} recolored out, "
                  f"{int(eyes[ys].sum())} eye white out", flush=True)
        if args.write:
            folder = args.marks / "vv1" / f"vvfp_grey_{sex}_heads"
            folder.mkdir(parents=True, exist_ok=True)
            for leaf, alpha in full_marks(skin, grey[..., 3]).items():
                Image.fromarray(S.white(alpha)).save(folder / leaf)
    if args.write:
        S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
