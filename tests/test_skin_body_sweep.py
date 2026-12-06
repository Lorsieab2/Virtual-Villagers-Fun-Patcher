"""scripts/skin_body_sweep.py: the skin left out of a VV1 body's mark is put in, cloth stays out, and every
marked body pixel is whole skin in every tone.

The owner, 2026-12-04, on the VV1 outfits: "Arm uncolored 3rd to last walk framw", "Midriff when bending down
uncolored", "Some bright pixels on the arms and bottom of feet".  Small made-up rows stand in for the game art.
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
    import skin_body_sweep as B  # (it needs numpy, scipy and Pillow)
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

SKIN = (236, 190, 150, 255)
SKIN_LIT = (247, 214, 182, 255)
BLUE = (40, 50, 160, 255)
RED = (200, 30, 40, 255)
WHITE = (245, 245, 245, 255)


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class BodySweep(unittest.TestCase):
    def row(self):
        """One sheet row of two frames: a blue top, a red skirt, arms and legs of skin."""
        a = np.zeros((65, 80, 4), np.uint8)
        for f in (0, 1):
            x = 40 * f
            a[10:30, x + 14:x + 26] = BLUE                 # the top
            a[34:50, x + 12:x + 28] = RED                  # the skirt
            a[30:34, x + 14:x + 26] = SKIN                 # the midriff, between top and skirt
            a[10:32, x + 9:x + 14] = SKIN                  # the arms
            a[10:32, x + 26:x + 31] = SKIN
            a[50:62, x + 15:x + 19] = SKIN                 # the legs
            a[50:62, x + 21:x + 25] = SKIN
        return a

    def marks(self, a):
        """The old mark: the arms and legs, but not the midriff, and the lit edge of frame 1's left arm missing."""
        m = np.zeros(a.shape[:2], bool)
        for f in (0, 1):
            x = 40 * f
            m[10:32, x + 9:x + 14] = m[10:32, x + 26:x + 31] = True
            m[50:62, x + 15:x + 19] = m[50:62, x + 21:x + 25] = True
        return m

    def sweep(self, a, m, stem="female_bodies00", row=0):
        lc = B.S.lab(a)
        return B.sweep_row(a, lc, m, row, stem)

    def test_a_lit_arm_edge_is_put_in(self):
        a = self.row()
        a[10:32, 40 + 9] = SKIN_LIT                         # frame 1: the arm's lit edge
        m = self.marks(a)
        m[10:32, 40 + 9] = False
        self.sweep(a, m)
        self.assertTrue(m[10:32, 40 + 9].all(), "the lit edge of the arm is still unmarked")

    def test_a_midriff_cut_off_by_cloth_is_put_in_and_the_cloth_stays_out(self):
        a = self.row()
        m = self.marks(a)
        self.sweep(a, m)
        self.assertTrue(m[30:34, 14:26].all() and m[30:34, 54:66].all(), "the midriff is still unmarked")
        self.assertFalse((m & (a[..., 2] == BLUE[2])).any(), "the blue top was marked")
        self.assertFalse((m & (a[..., 0] == RED[0]) & (a[..., 1] == RED[1])).any(), "the red skirt was marked")

    def test_a_white_shirt_stays_cloth_for_an_outfit_of_white_cloth(self):
        a = self.row()
        for f in (0, 1):
            a[10:30, 40 * f + 14:40 * f + 26] = WHITE        # a white top, as man 0's shirt
        m = self.marks(a)
        self.assertIn(("male", 0), B.SKIN_LIKE_CLOTH)
        self.sweep(a, m, stem="male_bodies00", row=0)
        self.assertFalse((m & (a[..., 0] == WHITE[0]) & (a[..., 2] == WHITE[2])).any(), "the white shirt was marked")

    def test_dark_markings_are_never_added(self):
        a = self.row()
        a[20:22, 9:14] = (30, 20, 15, 255)                 # a dark band across frame 0's left arm
        m = self.marks(a)
        m[20:22, 9:14] = False
        self.sweep(a, m)
        self.assertFalse(m[20:22, 9:14].any(), "the dark band was marked")

    def test_vv2_vv5_light_specks_join_the_skin_white_and_dark_lines_stay_out(self):
        a = self.row()
        a[15, 11] = SKIN_LIT                                # a light speck on frame 0's left arm
        a[20, 28] = WHITE                                   # a white bead on the right arm
        a[25:28, 11] = (120, 80, 50, 255)                   # a thin dark line on the left arm
        m = self.marks(a)
        m[15, 11] = m[20, 28] = False
        m[25:28, 11] = False
        B.specks(a, B.S.lab(a), m, (40, 65))
        self.assertTrue(m[15, 11], "the light speck is still unmarked")
        self.assertFalse(m[20, 28], "the white bead was marked")
        self.assertFalse(m[25:28, 11].any(), "the dark line was marked")

    def test_every_marked_body_pixel_is_whole_skin_in_every_tone(self):
        alpha = np.array([[255, 128, 0], [40, 255, 255]], np.uint8)
        new = np.array([[True, True, True], [True, False, True]])
        marks = B.full_marks(new, alpha)
        self.assertEqual(sorted(marks), ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, B.TONES + 1)])
        on = new & (alpha > 0)
        self.assertTrue((marks["mask.png"][on] == 255).all())
        self.assertFalse(marks["mask.png"][~on].any())
        for t in range(1, B.TONES + 1):
            layer = marks[f"skin_{t:02d}.png"]
            self.assertTrue((layer[on] == alpha[on]).all(), "a tone layer is a part share of the sprite")
            self.assertFalse(layer[~on].any())


if __name__ == "__main__":
    unittest.main()
