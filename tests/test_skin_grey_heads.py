"""scripts/skin_grey_heads.py: Grey Hair at 55's old heads take the young heads' skin, less what the recolor made
gray (hair, brows, man 16's strip and mustache, man 19's beard) and the eye whites; every skin pixel whole skin.

The owner, 2026-12-04: "Theyre just recolors of the young heads except these male heads: 16: thin strip of hair
in middle of head and fu manchu mustache 19 has a long beard".
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

try:
    import numpy as np
    from PIL import Image
    import skin_grey_heads as G  # (it needs numpy, scipy and Pillow)
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

SKIN = (236, 180, 120, 255)
MARKS = ROOT / "assets" / "skin_tones" / "owner_edits" / "vv1"


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class GreyHeads(unittest.TestCase):
    def test_recolored_hair_and_eye_whites_are_out_the_rest_is_skin(self):
        young = np.zeros((65, 40, 4), np.uint8)
        young[14:34, 10:30] = SKIN                    # the face
        young[4:14, 8:32] = (120, 70, 30, 255)        # brown hair
        young[18:20, 12:15] = (255, 255, 255, 255)    # an eye: white, pupil, white
        young[18:20, 13] = (10, 10, 10, 255)
        grey = young.copy()
        grey[4:14, 8:32] = (150, 150, 150, 255)       # the hair, grey
        grey[30:34, 14:26] = (170, 170, 170, 255)     # a new grey beard over the chin
        mask = np.zeros((65, 40), bool)
        mask[12:34, 10:30] = True                     # a young mark reaching into the hairline, eye whites
        mask[18:20, 13] = False                       # included (not the pupil)
        skin, recolored, eyes = G.grey_skin(young, mask, grey)
        self.assertFalse(skin[12:14].any(), "gray hair is toned")
        self.assertFalse(skin[30:34, 14:26].any(), "the beard is toned")
        self.assertFalse(skin[18:20, 12:15].any(), "an eye is toned")
        self.assertTrue(skin[22:30, 16:24].all(), "the face is not toned")
        self.assertTrue(recolored[30:34, 14:26].all())
        self.assertTrue(eyes[18:20, 12].all() and eyes[18:20, 14].all())

    def test_the_shipped_marks_are_whole_skin_on_the_grey_sheets(self):
        for sex in G.SEXES:
            folder = MARKS / f"vvfp_grey_{sex}_heads"
            alpha = G.grey_sheet(sex)[..., 3]
            mask = np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3] > 0
            self.assertTrue(mask.any(), f"{folder.name} has no skin")
            self.assertFalse((mask & (alpha == 0)).any(), f"{folder.name} marks a clear pixel")
            for tone in range(1, 11):
                layer = np.array(Image.open(folder / f"skin_{tone:02d}.png").convert("RGBA"))[..., 3]
                self.assertTrue((layer[mask] == alpha[mask]).all(), f"{folder.name} skin_{tone:02d} part share")
                self.assertFalse((layer[~mask] > 0).any(), f"{folder.name} skin_{tone:02d} outside the mask")

    def test_no_grey_hair_or_eye_white_is_marked(self):
        lab = G.S.lab
        for sex in G.SEXES:
            grey = G.grey_sheet(sex)
            mask = np.array(Image.open(MARKS / f"vvfp_grey_{sex}_heads" / "mask.png").convert("RGBA"))[..., 3] > 0
            lc = lab(grey)
            self.assertFalse((mask & G.eye_whites(lc, grey[..., 3] > 0)).any(), f"{sex}: an eye white is marked")
            # 16 and 19: the strip, the mustache and the beard are gray (no color of their own)
            chroma = np.hypot(lc[..., 1], lc[..., 2])
            if sex == "male":
                for row in (16, 19):
                    ys = slice(row * 65, (row + 1) * 65)
                    grey_px = (grey[ys][..., 3] > 0) & (chroma[ys] < 0.02) & (lc[ys][..., 0] > 0.45) \
                        & (lc[ys][..., 0] < 0.90)
                    self.assertFalse((mask[ys] & grey_px).any(), f"man {row}: a grey hair pixel is marked")


if __name__ == "__main__":
    unittest.main()
