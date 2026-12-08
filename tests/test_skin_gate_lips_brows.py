"""scripts/skin_gate_lips_brows_2026_12_07.py: toned lips and brows come out of a head's skin mark; a cheek's blush
and the rest of the face stay skin.

The owner, 2026-12-05: "Check all the heads and bodies for the release".  Eyes, brows, lips and hair stay
untoned; cheeks and highlights are skin (owner, 2026-12-04).  A small made-up head stands in for the game art.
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
    import skin_gate_lips_brows_2026_12_07 as LB  # (it needs numpy, scipy and Pillow)
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

SKIN = (236, 190, 150)
PUPIL = (20, 15, 10)
WHITE = (250, 250, 250)
BROW = (90, 60, 30)
LIP = (190, 90, 110)        # a pink mouth, darker than the skin
BLUSH = (245, 170, 160)     # a cheek's blush: pinker, but not darker
PAINT = (60, 170, 60)       # green face paint keeps its color


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class LipsAndBrows(unittest.TestCase):
    def head(self):
        a = np.zeros((65, 40, 3), np.uint8)
        a[10:45, 6:34] = SKIN
        for x in (13, 24):                       # two eyes: a white, a pupil
            a[22:25, x:x + 3] = WHITE
            a[23, x + 1] = PUPIL
        a[18:20, 12:17] = BROW
        a[18:20, 23:28] = BROW
        a[33:35, 16:24] = LIP
        a[28:31, 7:10] = BLUSH                   # the cheek, outside the eyes
        a[28:30, 27:32] = PAINT                  # a stripe of paint on the other cheek
        op = np.zeros((65, 40), bool)
        op[10:45, 6:34] = True
        return a, op

    def take(self):
        a, op = self.head()
        return LB.lips_and_brows(LB.E.S.lab(a), op, False, op.copy(), op.copy()), op

    def test_the_lips_come_out(self):
        t, _ = self.take()
        self.assertTrue(t[33:35, 16:24].all())

    def test_the_brows_come_out(self):
        t, _ = self.take()
        self.assertTrue(t[18:20, 12:17].all())
        self.assertTrue(t[18:20, 23:28].all())

    def test_face_paint_comes_out(self):
        t, _ = self.take()
        self.assertTrue(t[28:30, 27:32].all())

    def test_the_blush_and_the_face_stay_skin(self):
        t, op = self.take()
        self.assertFalse(t[28:31, 7:10].any(), "the blush is skin")
        face = op.copy()
        face[33:35, 16:24] = False
        face[18:20, 12:17] = False
        face[18:20, 23:28] = False
        face[28:30, 27:32] = False
        self.assertFalse((t & face).any())


if __name__ == "__main__":
    unittest.main()
