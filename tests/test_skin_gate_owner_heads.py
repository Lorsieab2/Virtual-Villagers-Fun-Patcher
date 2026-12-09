"""scripts/skin_gate_owner_heads_2026_12_08.py: the owner's four heads of 2026-12-08 are fixed in the shipped marks.

VV2 man 21 (Bruk): the hair over his forehead and down his sideburns is out of the mark, young and old.  VV2 man 7
(Liko): the pale forehead under his white hair is in.  VV2 woman 19 (Tipa): the soft eye of frame 6 is out.  VV5 man
22 (Piko): the eye whites beside both eyes are out, young and old.  The held baby (carrying.png cell 3, every game):
its mouth and an eye's white keep the art, so on Ebony its face is not a flat disc.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

try:
    import numpy as np
    from PIL import Image
    import skin_gate_owner_heads_2026_12_08 as O
    HAVE = True
except ImportError:          # numpy, scipy or Pillow missing
    HAVE = False

MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"
LEAVES = ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]

# (game, sheet, row, frame, [(y, x) in the 40x65 cell])
OUT = [
    (2, "male_heads", 21, 1, [(17, 21), (17, 22), (17, 23), (19, 19), (21, 19), (23, 17), (24, 17)]),
    (2, "male_heads", 21, 2, [(17, 21), (17, 22), (17, 23), (19, 26), (22, 26)]),
    (2, "male_heads_old", 21, 1, [(17, 18), (21, 18), (22, 19)]),
    (2, "female_heads", 19, 6, [(20, 17), (20, 18), (21, 16), (21, 17), (21, 18), (22, 19)]),
    (5, "male_heads00", 22, 4, [(22, 21), (24, 16), (26, 17)]),
    (5, "male_heads00", 22, 1, [(23, 20), (23, 25), (24, 20)]),
    (5, "male_heads10", 22, 4, [(22, 21), (24, 16), (26, 17)]),
]
IN = [
    (2, "male_heads", 7, 4, [(14, 22), (14, 23), (14, 24), (15, 21)]),
    (2, "male_heads", 7, 5, [(14, 21), (14, 22), (14, 23), (15, 19), (15, 20)]),
]


def alpha(game, stem, leaf):
    return np.array(Image.open(MARKS / f"vv{game}" / stem / leaf).convert("RGBA"))[..., 3]


@unittest.skipUnless(HAVE, "numpy/scipy/Pillow missing")
class Marks(unittest.TestCase):
    def check(self, cases, inside):
        for game, stem, row, frame, pixels in cases:
            for leaf in LEAVES:
                a = alpha(game, stem, leaf)
                for y, x in pixels:
                    with self.subTest(game=game, stem=stem, row=row, frame=frame, leaf=leaf, y=y, x=x):
                        v = int(a[row * 65 + y, frame * 40 + x])
                        self.assertTrue(v > 0 if inside else v == 0, v)

    def test_hair_and_eyes_are_out_on_every_tone(self):
        self.check(OUT, False)

    def test_the_white_haired_forehead_is_in_on_every_tone(self):
        self.check(IN, True)

    def test_the_held_babys_mouth_and_eye_white_keep_the_art_in_every_game(self):
        for game in range(1, 6):
            for leaf in LEAVES:
                a = alpha(game, "carrying", leaf)
                for y, x in [(10, 25), (11, 27)]:
                    with self.subTest(game=game, leaf=leaf, y=y, x=x):
                        self.assertEqual(int(a[y, 3 * 40 + x]), 0)
                with self.subTest(game=game, leaf=leaf, what="the face is still skin"):
                    self.assertGreater(int(a[9, 3 * 40 + 26]), 0)


@unittest.skipUnless(HAVE, "numpy/scipy/Pillow missing")
class Rules(unittest.TestCase):
    def test_the_thresholds_are_pinned(self):
        self.assertEqual((O.FACE_MIN, O.HAIR_C, O.HUE_APART), (20, 0.04, 15.0))
        self.assertEqual((O.HAIR_HUE, O.HAIR_DC, O.HAIR_DARK, O.EYE_GAP, O.EYE_GAP_BIG, O.LIT_PCT),
                         (6.0, 0.04, 0.08, 1, 3, 75))
        self.assertEqual((O.GROW, O.GRAY_SHARE, O.GRAY_C, O.GRAY_L, O.GRAY_HAIR_L), (1, 3, 0.03, 0.45, 0.5))
        self.assertEqual((O.EYE_DARK, O.IRIS_DARK, O.EYE_TOP, O.RING_SHARE), (0.28, 0.18, 0.6, 0.6))
        self.assertEqual((O.NEAR_L, O.NEAR_C, O.SEED_DARK), (0.92, 0.06, 0.40))
        self.assertEqual((O.BABY_CELL, O.BABY_C, O.BABY_HUE, O.BABY_DL, O.BABY_SHADE_H), (3, 0.01, 30.0, 0.10, 60.0))

    def test_only_the_owners_head_gets_the_whole_hair_pass(self):
        self.assertEqual(O.OWN_HAIR, {(2, "male_heads", 21), (2, "male_heads_old", 21)})


if __name__ == "__main__":
    unittest.main()
