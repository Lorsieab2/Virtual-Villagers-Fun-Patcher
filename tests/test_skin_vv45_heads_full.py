"""scripts/skin_vv45_heads_full.py: on the VV4/VV5 heads every skin pixel is whole skin in every tone, and no eye
white is toned.  The owner, 2026-12-04: "Heads still ahve lots of bright pixels"; eye whites are never toned."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

try:
    import numpy as np
    import skin_vv45_heads_full as F  # (it needs numpy, scipy and Pillow)
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"
IMAGES = ROOT / "research" / "game-images"


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class WholeSkin(unittest.TestCase):
    def test_every_tone_follows_the_mask_whole(self):
        for game in F.TITLES:
            for stem in F.SHEETS:
                folder = MARKS / game / stem
                mask = F.alpha_of(folder / "mask.png") > 0
                for tone in range(1, F.TONES + 1):
                    layer = F.alpha_of(folder / f"skin_{tone:02d}.png")
                    self.assertFalse((layer[~mask] > 0).any(), f"{game} {stem} skin_{tone:02d} outside the mask")
                    first = F.alpha_of(folder / "skin_01.png")
                    self.assertTrue((layer == first).all(), f"{game} {stem}: skin_{tone:02d} differs from skin_01")

    def test_an_eye_white_is_found_and_a_highlight_is_not(self):
        a = np.zeros((65, 40, 4), np.uint8)
        a[10:40, 5:35] = (236, 180, 120, 255)          # the face
        a[18:21, 12:16] = (250, 250, 248, 255)         # an eye's white
        a[19, 13:15] = (10, 10, 10, 255)               # its pupil
        a[30, 20] = (252, 250, 246, 255)               # a highlight, away from any eye
        eyes = F.eye_whites(F.S.lab(a), a[..., 3] > 0)
        self.assertTrue(eyes[18, 12:16].all() and eyes[20, 12:16].all())
        self.assertFalse(eyes[30, 20], "a highlight was taken for an eye white")


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class NoEyeWhiteIsToned(unittest.TestCase):
    def test_no_vv4_vv5_head_mark_has_an_eye_white(self):
        for game in F.TITLES:
            for stem in F.SHEETS:
                a = F.stock(IMAGES, game, stem)
                big = stem.startswith("BigHeads")
                eyes = F.eye_whites(F.S.lab(a), a[..., 3] > 0, F.BIG_PUPIL_MAX if big else F.PUPIL_MAX)
                mask = F.alpha_of(MARKS / game / stem / "mask.png") > 0
                self.assertFalse((eyes & mask).any(), f"{game} {stem}: {int((eyes & mask).sum())} eye whites toned")


if __name__ == "__main__":
    unittest.main()
