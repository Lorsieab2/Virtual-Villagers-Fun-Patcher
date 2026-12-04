"""scripts/skin_masks_from_descriptions.py: the face fill reaches the face's edge.

Codex on #911: when the face has no holes to fill (or none of its colour), the fill used to stop before it ever
grew out to the face's edge, so skin along the boundary the old marks missed stayed untoned.  Here a plain face,
all one skin colour under dark hair, is marked without its right-hand strip; the fill must give the strip back.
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
    import skin_masks_from_descriptions as S  # (it needs numpy, scipy and Pillow)
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class FaceFillReachesTheEdge(unittest.TestCase):
    def setUp(self):
        self._saved = (S.stock, S.family_cells, S.DESC)
        art = np.zeros((65, 40, 4), np.uint8)
        art[8:20, 10:31] = (90, 50, 30, 255)          # dark brown hair
        art[20:41, 12:29] = (240, 200, 160, 255)      # the face, one skin colour
        self.face = np.zeros((65, 40), bool)
        self.face[20:41, 12:29] = True
        rf = np.zeros((65, 40))
        rf[self.face] = 1.0                           # every head has skin there
        S.stock = lambda game, stem: art
        S.family_cells = lambda game, stem: ({}, rf)
        S.DESC = {}

    def tearDown(self):
        S.stock, S.family_cells, S.DESC = self._saved

    def test_a_missing_boundary_strip_is_filled(self):
        new = self.face.copy()
        new[20:41, 26:29] = False                     # the old mark missed the face's right-hand edge
        _, filled = S.face_features("vv2", "male_heads", new)
        self.assertTrue(new[20:41, 26:29].all(), "the face's edge strip was not filled")
        self.assertEqual(sum(filled.values()), 21 * 3)
        self.assertFalse((new & ~self.face).any(), "the fill grew past the face into the hair")


if __name__ == "__main__":
    unittest.main()
