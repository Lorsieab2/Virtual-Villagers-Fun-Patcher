"""scripts/skin_release_gate.py: the v1.35.103 release gate's fixes put untoned skin in and take cloth, hair,
brows and eye whites out, cell by cell, and never take a body's dark outline or put a cloth beside the skin in.

The owner, 2026-12-05: "Check all the heads and bodies for the release".  Small made-up rows stand in for the
game art.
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
    import skin_release_gate as G  # (it needs numpy, scipy and Pillow)
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

SKIN = (236, 190, 150, 255)
SHADE = (200, 150, 110, 255)
OUTLINE = (90, 55, 35, 255)
STRAW = (230, 205, 120, 255)      # within FILL_NEAR of the skin, past REST_GAP
GREEN = (60, 150, 60, 255)
YELLOW = (250, 235, 60, 255)


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class ReleaseGate(unittest.TestCase):
    def body_row(self):
        """Two frames: a green top, arms and legs of skin with a dark outline."""
        a = np.zeros((65, 80, 4), np.uint8)
        for f in (0, 1):
            x = 40 * f
            a[10:30, x + 13:x + 27] = GREEN                 # the top
            a[10:32, x + 8:x + 13] = SKIN                   # the arms
            a[10:32, x + 27:x + 32] = SKIN
            a[10:32, x + 7] = OUTLINE                       # the left arm's outline
            a[30:60, x + 14:x + 26] = SKIN                  # the legs
        return a

    def run_cell(self, a, m, ops, col=0, fixed=(0,)):
        lc = G.S.lab(a)
        op = a[..., 3] > 0
        pal = G.palettes(lc, a[..., 3] == 255, m, False, 40, fixed)
        xs = slice(col * 40, (col + 1) * 40)
        return G.fix_cell(lc[:, xs], op[:, xs], m[:, xs], ops, pal, False)

    def marks(self, a):
        m = (a[..., 3] > 0) & ~((a[..., 1] == GREEN[1]) & (a[..., 0] == GREEN[0]))
        return m

    def test_a_necklace_toned_as_skin_comes_out_and_the_outline_stays(self):
        a = self.body_row()
        a[12:14, 14:26] = YELLOW                            # frame 0: a yellow necklace over the top
        a[12:14, 54:66] = YELLOW                            # frame 1 shows it untoned
        m = self.marks(a)
        m[12:14, 54:66] = False
        self.run_cell(a, m, G.C)
        self.assertFalse(m[12:14, 14:26].any(), "the necklace is still toned")
        self.assertTrue(m[10:32, 7].all(), "the arm's dark outline was taken out")
        self.assertTrue(m[30:60, 14:26].all(), "the legs were taken out")

    def test_a_notch_in_a_leg_is_put_in_and_a_straw_skirt_beside_it_stays_out(self):
        a = self.body_row()
        a[40:44, 20] = SHADE                                # frame 0: a shaded notch in the legs
        for x in (0, 40):                                   # a straw skirt beside the legs, near the skin's colors,
            a[30:36, x + 26:x + 30] = GREEN                 # hanging from the green top
            a[36:50, x + 26:x + 30] = STRAW
        m = self.marks(a)
        m[36:50, 26:30] = m[36:50, 66:70] = False
        m[40:44, 20] = False
        self.run_cell(a, m, G.FR)
        self.assertTrue(m[40:44, 20].all(), "the notch is still untoned")
        self.assertFalse(m[36:50, 26:30].any(), "the straw skirt was toned")

    def test_a_chin_below_the_marked_face_is_put_in_and_the_hair_beside_it_stays_out(self):
        a = np.zeros((65, 80, 4), np.uint8)
        for f in (0, 1):
            x = 40 * f
            a[8:20, x + 8:x + 32] = (90, 60, 30, 255)       # the hair
            a[20:34, x + 12:x + 28] = SKIN                  # the face
            a[20:40, x + 8:x + 12] = (90, 60, 30, 255)      # hair beside it
            a[34:40, x + 14:x + 26] = SHADE                 # the chin in shade, the face's lowest part
        m = (a[..., 0] == SKIN[0]) | (a[..., 0] == SHADE[0])
        m[34:40, 14:26] = False                             # frame 0 left its chin out
        lc = G.S.lab(a)
        pal = G.palettes(lc, a[..., 3] == 255, m, True, 40, (0,))
        G.fix_cell(lc[:, :40], a[:, :40, 3] > 0, m[:, :40], G.FC, pal, False)
        # (its two lowest corners, with skin on only 2 sides, may stay as the art's soft edge)
        self.assertGreaterEqual(int(m[34:40, 14:26].sum()), 72 - 2, "the chin is still untoned")
        self.assertFalse(m[:, 8:12].any(), "the hair beside the face was toned")

    def test_every_listed_frame_is_a_frame_of_its_sheet(self):
        for (game, stem), rows in G.ITEMS.items():
            spec = G.art.spec_named(int(game[2]), f"{stem}.png") if not stem.startswith("vvfp_grey") else None
            for row, frames in rows.items():
                self.assertGreaterEqual(row, 0)
                for cols, ops in frames.items():
                    self.assertTrue(set(ops) <= {"fill", "free", "cloth", "brows", "eyes", "bald", "chin"},
                                    f"{game} {stem} row {row}: unknown op in {ops}")
                    self.assertTrue(all(0 <= c < 20 for c in cols), f"{game} {stem} row {row}: frame out of range")
            if spec is not None:
                self.assertIn("cell", spec)


if __name__ == "__main__":
    unittest.main()
