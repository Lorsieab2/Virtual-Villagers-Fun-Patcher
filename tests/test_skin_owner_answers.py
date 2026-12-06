"""scripts/skin_owner_answers_2026_12_06.py and scripts/skin_hairline_sweep.py: the owner's answers of 2026-12-06
change only the named people (every frame of their sheets, the big body's man only), and the hairline rule fills
the gap between a face and its hair but never an eye, a brow or a gold ornament.

The owner, 2026-12-06: "you accidentally colored in the gold beads on his neck"; "its better to go up to the
hairline and paint instead of trying to avoid it."  Small made-up cells stand in for the game art.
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
    import skin_hairline_sweep as H
    import skin_owner_answers_2026_12_06 as O  # (they need numpy, scipy and Pillow)
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

SKIN = (236, 190, 150)
WARM = (245, 200, 140)       # VV4 man 28's warmer skin
GOLD = (215, 190, 90)        # a bead: yellower than the skin, darker than its lit middle
SHIRT = (120, 80, 45)


def hcl(cell):
    lc = O.S.lab(np.concatenate([cell, np.full(cell.shape[:2] + (1,), 255, np.uint8)], -1))
    return (O.G._hue(lc), np.hypot(lc[..., 1], lc[..., 2]) * 100, lc[..., 0] * 100)


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class OwnerAnswers(unittest.TestCase):
    def test_people_and_sheets(self):
        where = {p: w for p, (_, w) in O.PEOPLE.items()}
        self.assertEqual(set(where), {"VV5 man 18", "VV1 man 3", "VV2 man 3", "VV4 man 28", "VV2 woman 20",
                                      "VV2 man 23"})
        # a big Change Appearance body row holds the woman of the same number in frame 1: only frame 0 changes
        for p, w in where.items():
            for item in w:
                if item[1] == "BigBodies":
                    self.assertEqual(item[3], (0,), p)

    def test_man18_beads_out_skin_in(self):
        cell = np.zeros((65, 40, 3), np.uint8)
        cell[15:40, 12:28] = SHIRT
        cell[15:40, 6:12] = SKIN                    # an arm
        cell[16:19, 14:26] = GOLD                   # the bead strand at the neck
        cell[19:22, 17:23] = SKIN                   # the neck under it, left untoned
        op = cell.any(-1)
        m = np.zeros(op.shape, bool)
        m[15:40, 6:12] = True
        m[16:19, 14:26] = True                      # the beads toned by mistake
        h, c, L = hcl(cell)
        new = O.man18(h, c, L, op, m.copy(), 1)
        self.assertFalse(new[16:19, 14:26].any())   # beads out
        self.assertTrue(new[15:40, 6:12].all())     # the arm stays
        self.assertFalse(new[25:40, 13:27].any())   # the tank top stays untoned

    def test_man28_never_a_lone_speck(self):
        cell = np.full((65, 40, 3), 240, np.uint8)   # cream feathers
        cell[30:40, 10:20] = WARM                    # a patch of skin between them
        cell[5, 30] = WARM                           # a lone warm speck
        op = cell.any(-1)
        m = np.zeros(op.shape, bool)
        h, c, L = hcl(cell)
        new = O.man28(h, c, L, op, m, 1)
        self.assertTrue(new[30:40, 10:20].all())
        self.assertFalse(new[5, 30])
        self.assertFalse(new[:28].any())


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class Hairline(unittest.TestCase):
    def test_band_filled_eyes_and_gold_kept(self):
        hair = (70, 45, 30)
        pale = (240, 210, 180)                       # the untoned band under the hair
        a = np.zeros((65, 40, 4), np.uint8)
        a[5:40, 8:32, :3] = hair
        a[14:40, 12:28, :3] = SKIN
        a[12:14, 12:28, :3] = pale
        a[24:27, 15:18, :3] = (255, 255, 255)        # eye whites with pupils
        a[25, 16, :3] = (20, 20, 60)
        a[24:27, 22:25, :3] = (255, 255, 255)
        a[25, 23, :3] = (20, 20, 60)
        a[34:37, 8:12, :3] = (230, 180, 40)          # a gold hair ring beside the cheek
        a[..., 3] = np.where(a[..., :3].any(-1), 255, 0)
        m = np.zeros((65, 40), bool)
        m[14:40, 12:28] = True
        m[24:27, 15:18] = m[24:27, 22:25] = False
        lc = H.S.lab(a)
        op = a[..., 3] > 0
        pal = H.G.palettes(lc, a[..., 3] == 255, m, True, 40)
        cell = m.copy()
        H.sweep_cell(lc, op, cell, pal, False)
        self.assertTrue(cell[12:14, 13:27].all())    # the pale band up to the hair
        self.assertFalse(cell[24:27, 15:18].any())   # the eyes stay
        self.assertFalse(cell[34:37, 8:12].any())    # the gold ring stays
        self.assertFalse(cell[5:10].any())           # never more than two rings into the hair


if __name__ == "__main__":
    unittest.main()
