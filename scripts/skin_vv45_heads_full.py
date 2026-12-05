"""VV4/VV5 heads: every skin pixel whole skin in every tone, and no eye white toned.

The owner, 2026-12-04: "Heads still ahve lots of bright pixels. Both male and esp Female".  On the VV1-VV3 heads
the main cause was a part share: a head pixel marked as skin with a tone layer's alpha below the sprite's own (as
low as 16 of 255), so the game's own light color showed through as an orange or white speck in a dark tone
(docs/skin-tones/head-sweep.md).  The VV4/VV5 head marks have them too.  Here every pixel mask.png marks on a head
sheet (female_heads00/10, male_heads00/10, BigHeads00/10) becomes whole skin in every skin_NN layer.

Eye whites are never toned (the owner, 2026-12-04): an eye's white is a near-white pixel (L at least EYE_L,
chroma under EYE_C, OKLab) touching a pupil (a dark patch, L under EYE_DARK, of at most a pupil's size: PUPIL_MAX
pixels on the 40x65 heads, BIG_PUPIL_MAX on the 80x100 BigHeads) or an iris (chroma at least EYE_IRIS_C, blue,
green or purple), and the near-white touching those.  Such a pixel is taken out of the mask.

Nothing is added to a mask: only the shares change, and eye whites come out.

    python scripts/skin_vv45_heads_full.py --images <folder with the games' "Virtual Villagers - <title>" folders> [--write]

See docs/skin-tones/vv45-heads-full-skin.md.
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

TITLES = {"vv4": "The Tree of Life", "vv5": "New Believers"}
SHEETS = ("female_heads00", "female_heads10", "male_heads00", "male_heads10", "BigHeads00", "BigHeads10")
TONES = 10
N8 = np.ones((3, 3), bool)
EYE_L, EYE_C, EYE_DARK, EYE_IRIS_C = 0.80, 0.05, 0.45, 0.05
PUPIL_MAX, BIG_PUPIL_MAX = 16, 64


def stock(images, game, stem):
    path = images / f"Virtual Villagers - {TITLES[game]}" / "Images" / f"{stem}.png"
    return np.array(Image.open(path).convert("RGBA"))


def eye_whites(lc, op, pupil_max=PUPIL_MAX):
    lum = lc[..., 0]
    chroma = np.hypot(lc[..., 1], lc[..., 2])
    hue = np.degrees(np.arctan2(lc[..., 2], lc[..., 1]))
    dark = op & (lum < EYE_DARK)
    lab_, n = ndimage.label(dark, N8)
    small = np.bincount(lab_.ravel(), minlength=n + 1) <= pupil_max
    small[0] = False
    iris = op & (chroma >= EYE_IRIS_C) & ((hue <= -40) | (hue >= 110))
    core = small[lab_] | iris
    near_white = op & (lum >= EYE_L) & (chroma < EYE_C)
    w = near_white & ndimage.binary_dilation(core, N8)
    return w | (near_white & ndimage.binary_dilation(w, N8))


def alpha_of(path):
    return np.array(Image.open(path).convert("RGBA"))[..., 3]


def full_marks(skin, alpha):
    on = skin & (alpha > 0)
    marks = {"mask.png": np.where(on, 255, 0).astype(np.uint8)}
    for tone in range(1, TONES + 1):
        marks[f"skin_{tone:02d}.png"] = np.where(on, alpha, 0).astype(np.uint8)
    return marks


def fix_sheet(images, marks_root, game, stem):
    """(marks, report) of one head sheet."""
    a = stock(images, game, stem)
    A = a[..., 3]
    folder = marks_root / game / stem
    mask = alpha_of(folder / "mask.png") > 0
    big = stem.startswith("BigHeads")
    eyes = eye_whites(S.lab(a), A > 0, BIG_PUPIL_MAX if big else PUPIL_MAX)
    skin = mask & (A > 0) & ~eyes
    part = 0
    for tone in range(1, TONES + 1):
        layer = alpha_of(folder / f"skin_{tone:02d}.png").astype(np.int32)
        part += int((skin & (layer < A)).sum())
    report = {"skin": int(skin.sum()), "eye whites out": int((mask & eyes).sum()), "part shares made whole": part}
    return full_marks(skin, A), report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    for game in TITLES:
        for stem in SHEETS:
            if not (args.marks / game / stem).is_dir():
                continue
            marks, report = fix_sheet(args.images, args.marks, game, stem)
            print(game, stem, report, flush=True)
            if args.write:
                for leaf, alpha in marks.items():
                    Image.fromarray(S.white(alpha)).save(args.marks / game / stem / leaf)
    if args.write:
        S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
