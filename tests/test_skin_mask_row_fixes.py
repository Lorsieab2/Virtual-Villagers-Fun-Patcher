"""scripts/skin_mask_row_fixes.py: tan cloth and hair come out of the marks, skin stays, features stay untoned.

The owner, 2026-12-04: "Why in the heck are the tan clothes still colored?"  Small made-up frames stand in for the
game art: a tan dress marked as skin beside real arms, an orange fringe marked as skin above a face with lips, and
an almost bald head whose short hair has its scalp's colors.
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
    import skin_mask_row_fixes as R  # (it needs numpy, scipy and Pillow)
    S = R.S
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

SKIN = (236, 190, 150, 255)


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class RowFixes(unittest.TestCase):
    def setUp(self):
        self._saved = (S.stock, S.family_cells, S.cell_size)
        self.art = np.zeros((65, 40, 4), np.uint8)
        self.rf = np.zeros((65, 40))
        S.stock = lambda game, stem: self.art
        S.family_cells = lambda game, stem: ({}, self.rf)
        S.cell_size = lambda game, stem: (40, 65)

    def tearDown(self):
        S.stock, S.family_cells, S.cell_size = self._saved

    def test_a_tan_dress_comes_out_and_the_arms_stay(self):
        self.art[20:50, 15:25] = (200, 170, 110, 255)     # a tan dress
        self.art[20:45, 9:15] = SKIN                      # the arms
        self.art[20:45, 25:31] = SKIN
        arms = np.zeros((65, 40), bool)
        arms[20:45, 9:15] = arms[20:45, 25:31] = True
        self.rf[arms] = 1.0                               # every outfit shows its arms there
        self.rf[52:60, 15:25] = 0.0
        self.art[50:60, 15:25] = (90, 60, 40, 255)        # dark legs of cloth under it, unmarked
        new = arms.copy()
        new[20:50, 15:25] = True                          # the old mark toned the dress
        out, _ = R.fix_row("vv2", "female_bodies00", 0, R.C, new)
        self.assertFalse(new[20:50, 15:25].any(), "the tan dress is still marked")
        self.assertTrue(new[arms].all(), "an arm lost its mark")
        self.assertEqual(out, 300)

    def test_an_orange_fringe_comes_out_and_the_lips_stay_untoned(self):
        self.art[8:22, 10:31] = (230, 120, 40, 255)       # orange hair, a fringe to row 21
        self.art[22:44, 12:29] = SKIN                     # the face
        self.art[38:40, 18:23] = (170, 70, 70, 255)       # the lips
        face = np.zeros((65, 40), bool)
        face[22:44, 12:29] = True
        lips = np.zeros((65, 40), bool)
        lips[38:40, 18:23] = True
        self.rf[face] = 1.0
        new = face & ~lips
        new[16:22, 12:29] = True                          # the old mark toned the fringe
        R.fix_row("vv2", "male_heads", 0, R.H, new)
        self.assertFalse(new[8:22].any(), "the orange fringe is still marked")
        self.assertTrue(new[face & ~lips].all(), "the face lost some of its mark")
        self.assertFalse(new[lips].any(), "the lips were filled")

    def test_an_almost_bald_head_loses_its_short_hair_only(self):
        self.art[10:14, 14:27] = (200, 160, 100, 255)     # the short hair across the top
        self.art[14:40, 12:29] = SKIN                     # the scalp and face
        new = np.zeros((65, 40), bool)
        new[11:40, 12:29] = (self.art[11:40, 12:29, 3] > 0)
        out, _ = R.fix_row("vv2", "male_heads", 0, R.CAP, new)
        self.assertFalse(new[10:14].any(), "the short hair is still marked")
        self.assertTrue(new[14:40, 12:29].all(), "the scalp or face lost its mark")
        self.assertEqual(out, 3 * 13)


if __name__ == "__main__":
    unittest.main()
