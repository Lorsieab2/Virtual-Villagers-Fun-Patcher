"""The v1.35.103 gate, 2026-12-10: every VV1, VV2 and VV3 head's eye whites are neat, like the cleaner eye.

The owner, 2026-12-10, about a head on the Ebony tone: "fix this guy's eyes. the right one should be like the left.
same for all heads", then "i mean the right eye is not a neat circle like the left one. and the smeared eye too."
One eye's untoned white was neat round the iris; the other's was ragged, with a light cream smear round it.  The
owner had already said (2026-12-10): "the eye whites are already correct so the rest of the light pixels are skin".

So, per head frame, against the cleaner eye mirrored round the other iris (3/4 views and profiles allowed for):

UNTONE  a stock eye-white pixel that was toned (a chip in the white): near-white in the game's art (OKLab L 0.80
        or more, chroma under 0.05), inside the white round the iris, on the iris's rows (one row above or below at
        most), with two or more of its four neighbors the eye's own untoned white.  It leaves mask.png and every tone
        layer, as the lips did.
TONE    a light pixel left untoned next to an eye (the smear) that lies outside the mirrored cleaner eye, when the
        stock whites of the two eyes are the same size (a 3/4 view's narrow far eye is never the pattern): only on
        the iris's rows (two above or below at most), never a near-white pixel (OKLab L 0.80 or more with chroma
        under 0.05: that is the stock white, and stays), never on the face's edge, never a hueless pixel over the iris
        that touches a brow, with three or more marked neighbors.  It goes in at the sprite's own alpha on mask.png
        and every tone layer.

The eye whites never grow past what the stock art draws.  The iris, pupil, brows, lashes, the drawn lid line, hair,
headbands, masks, face paint and lips are never toned.  Every listed pixel was looked at on Ebony and Porcelain,
before and after, with the eyes zoomed; anything doubtful (a brow end, a grey or white brow, a hair strand, the lid
row, a pixel the hairline check reads as light hair-edge skin, the white forehead patches, eyes whose two sides
already match) was left out.  VV1's grey heads
(vvfp_grey_*, the patcher's own art from assets/vv1_grey_hair) take the same pixels as the normal heads wherever the
art is the same.  The audit (scripts/skin_marks_audit.py, owner_eyes) counts these as owner-approved exceptions,
never as eye whites toned.

The manifest is pinned again.

    python scripts/skin_gate_eyes_vv123_2026_12_10.py [--write]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import skin_gate_lips_2026_12_10 as L  # noqa: E402
import skin_release_gate as G  # noqa: E402

QUOTE = ("fix this guy's eyes. the right one should be like the left. same for all heads", "i mean the right eye is "
         "not a neat circle like the left one. and the smeared eye too.")
DATE = "2026-12-10"

UNTONE = {
    ("vv1", "female_heads", 1, 2): "12:15",
    ("vv1", "female_heads", 2, 2): "15:21",
    ("vv1", "vvfp_grey_female_heads", 2, 2): "15:21",
    ("vv1", "vvfp_grey_female_heads", 4, 4): "13:18",
    ("vv2", "female_heads", 1, 2): "19:16",
    ("vv2", "female_heads", 12, 1): "21:21",
    ("vv2", "female_heads", 17, 4): "20:19",
    ("vv2", "female_heads", 26, 2): "22:22",
    ("vv2", "female_heads_old", 1, 2): "19:16",
    ("vv2", "female_heads_old", 12, 1): "21:21",
    ("vv2", "female_heads_old", 17, 4): "20:19",
    ("vv2", "male_heads", 24, 2): "25:22",
    ("vv3", "female_heads", 12, 0): "20:22 21:23",
    ("vv3", "male_heads", 19, 5): "20:22",
    ("vv3", "male_heads", 24, 0): "23:24",
    ("vv3", "male_heads", 24, 1): "22:19",
    ("vv3", "male_heads", 29, 0): "20:24",
    ("vv3", "male_heads", 29, 1): "20:20",
    ("vv3", "male_heads_old", 24, 0): "23:24",
    ("vv3", "male_heads_old", 24, 1): "22:19",
    ("vv3", "male_heads_old", 29, 0): "20:24",
    ("vv3", "male_heads_old", 29, 1): "19:20",
}

TONE = {
    ("vv1", "male_heads", 16, 5): "15:16",
    ("vv1", "vvfp_grey_male_heads", 16, 5): "15:16",
    ("vv2", "male_heads", 29, 5): "23:16",
    ("vv2", "male_heads_old", 28, 6): "24:23",
    ("vv3", "male_heads", 12, 4): "22:22 23:21",
    ("vv3", "male_heads", 17, 5): "23:20",
    ("vv3", "male_heads_old", 12, 4): "22:22 23:21",
    ("vv3", "male_heads_old", 17, 5): "23:20",
}


def sheets():
    return sorted(set(L.sheets(UNTONE)) | set(L.sheets(TONE)))


def pixels(game, stem, shape):
    """Every listed pixel of one sheet, toned or untoned, as a mask of `shape`."""
    return L.pixels(UNTONE, game, stem, shape) | L.pixels(TONE, game, stem, shape)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, default=ROOT / "research" / "game-images")
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    G.S.IMAGES = args.images
    for game, stem in sheets():
        folder = args.marks / game / stem
        alpha = G.stock(game, stem)[..., 3]
        mask = np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3]
        out = L.pixels(UNTONE, game, stem, mask.shape)
        put = L.pixels(TONE, game, stem, mask.shape) & (alpha > 0)
        print(f"{game} {stem}: {int((out & (mask > 0)).sum())} eye-white pixels out, "
              f"{int((put & (mask == 0)).sum())} smear pixels in", flush=True)
        if args.write:
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, G.TONES + 1)]:
                al = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                full = 255 if leaf == "mask.png" else alpha
                al = np.where(put, full, al)
                al = np.where(out, 0, al)
                Image.fromarray(G.S.white(al.astype(np.uint8))).save(folder / leaf)
    if args.write:
        G.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
