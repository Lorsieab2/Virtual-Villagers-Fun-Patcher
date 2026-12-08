"""scripts/skin_gate_eyes_2026_12_07.py: the whole eye (pupil, brown iris, white) comes out of a head's skin mark,
and nothing else does: not the face, not a dark spot with no white beside it.

The owner, 2026-12-05: "Check all the heads and bodies for the release".  Eyes, brows, lips and hair stay
untoned (owner, 2026-12-04).  A small made-up head stands in for the game art.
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
    import skin_gate_eyes_2026_12_07 as E  # (it needs numpy, scipy and Pillow)
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

SKIN = (236, 190, 150)
PUPIL = (20, 15, 10)
IRIS = (110, 60, 30)        # a brown iris between the pupil and the white
WHITE = (250, 250, 250)


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class EyeFix(unittest.TestCase):
    def head(self, white=True):
        a = np.zeros((65, 40, 3), np.uint8)
        a[10:40, 8:32] = SKIN
        a[20:23, 13:16] = IRIS
        a[21, 14] = PUPIL
        if white:
            a[20:23, 16:18] = WHITE
        op = np.zeros((65, 40), bool)
        op[10:40, 8:32] = True
        return a, op

    def zone(self, a, op):
        return E.eye_zone(E.S.lab(a), op, False, op.copy())

    def test_the_pupil_its_brown_iris_and_its_white_come_out(self):
        a, op = self.head()
        z = self.zone(a, op)
        self.assertTrue(z[21, 14], "the pupil")
        self.assertTrue(z[20:23, 13:16].all(), "the brown iris round it")
        self.assertTrue(z[20:23, 16:18].all(), "the white beside the iris")

    def test_the_face_stays_skin(self):
        a, op = self.head()
        z = self.zone(a, op)
        face = op.copy()
        face[19:24, 11:20] = False
        self.assertFalse((z & face).any())

    def test_a_dark_spot_with_no_white_is_no_eye(self):
        a, op = self.head(white=False)
        self.assertFalse(self.zone(a, op).any())


if __name__ == "__main__":
    unittest.main()
