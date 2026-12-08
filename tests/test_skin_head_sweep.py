"""scripts/skin_head_sweep.py: the light pixels left in a face are toned; eyes, lips and hair are not.

The owner, 2026-12-04: "Heads still ahve lots of bright pixels", "No teeth are anywhere. The cheeks need coloring".
A small made-up head stands in for the game art: dark hair, a face marked only in part (a highlight, a blush and
a soft edge left out), two eyes with whites and pupils, and red lips.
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
    import skin_head_sweep as H  # (it needs numpy, scipy and Pillow)
    S = H.S
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

SKIN = (236, 180, 120, 255)


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class HeadSweep(unittest.TestCase):
    def setUp(self):
        self._saved = (S.stock, S.family_cells, S.cell_size)
        a = np.zeros((65, 40, 4), np.uint8)
        a[4:14, 8:32] = (30, 20, 15, 255)            # dark hair over the top
        a[14:34, 10:30] = SKIN                       # the face
        a[18:20, 12:15] = (255, 255, 255, 255)       # an eye: white, pupil, white
        a[18:20, 13] = (10, 10, 10, 255)
        a[18:20, 25:28] = (255, 255, 255, 255)
        a[18:20, 26] = (10, 10, 10, 255)
        a[28, 17:23] = (200, 30, 40, 255)            # the lips
        a[16, 20] = (255, 252, 248, 255)             # a near-white highlight on the forehead
        a[24:26, 12:14] = (240, 150, 140, 255)       # a soft blush on the cheek
        a[14:34, 30] = (236, 180, 120, 120)          # a soft edge against the background
        self.art = a
        rf = np.zeros((65, 40))
        rf[14:34, 10:31] = 1.0
        self.rf = rf
        S.stock = lambda game, stem: self.art
        S.family_cells = lambda game, stem: ({}, self.rf)
        S.cell_size = lambda game, stem: (40, 65)

    def tearDown(self):
        S.stock, S.family_cells, S.cell_size = self._saved

    def test_highlight_blush_and_soft_edge_are_toned_eyes_lips_hair_not(self):
        face = np.zeros((65, 40), bool)
        face[14:34, 10:30] = True
        eyes = np.zeros((65, 40), bool)
        eyes[18:20, 12:15] = eyes[18:20, 25:28] = True
        lips = np.zeros((65, 40), bool)
        lips[28, 17:23] = True
        new = face & ~eyes & ~lips
        new[16, 20] = False                          # the old mark left out the highlight,
        new[24:26, 12:14] = False                    # the blush,
        added = H.sweep_row("vv2", "female_heads", 0, new)
        self.assertTrue(new[16, 20], "the forehead highlight is still untoned")
        self.assertTrue(new[24:26, 12:14].all(), "the blush is still untoned")
        self.assertTrue(new[14:34, 30].all(), "the soft edge is still untoned")
        self.assertFalse(new[eyes].any(), "an eye was toned")
        self.assertFalse(new[lips].any(), "the lips were toned")
        self.assertFalse(new[4:14].any(), "the hair was toned")
        self.assertEqual(added, 1 + 4 + 20)

    def test_an_eye_white_an_older_mark_had_is_taken_out(self):
        self.art[20, 12:15] = (235, 232, 230, 255)    # the eye's lower white, a shade off pure white
        face = np.zeros((65, 40), bool)
        face[14:34, 10:30] = True
        new = face.copy()                             # an older mark that toned the eye whites
        new[18:20, 13] = new[18:20, 26] = False       # (not the pupils)
        new[28, 17:23] = False
        H.sweep_row("vv2", "female_heads", 0, new)
        self.assertFalse(new[18:21, 12:15].any(), "an eye white is still toned")
        self.assertFalse(new[18:20, 25:28].any(), "an eye white is still toned")
        self.assertTrue(new[16, 20], "the forehead highlight off the eye is skin")

    def test_dark_chin_outline_is_toned(self):
        self.art[34, 11:29] = (120, 70, 40, 255)      # a shaded chin line against the background
        face = np.zeros((65, 40), bool)
        face[14:34, 10:30] = True
        new = face.copy()
        new[18:20, 12:15] = new[18:20, 25:28] = False
        new[28, 17:23] = False
        H.sweep_row("vv2", "female_heads", 0, new)
        self.assertTrue(new[34, 11:29].all(), "the chin's outline is still untoned")
        self.assertFalse(new[4:14].any(), "the hair was toned")

    def test_every_tone_is_whole_skin_on_a_head(self):
        new = np.zeros((65, 40), bool)
        new[14:34, 10:31] = True
        marks = H.full_marks("vv2", "female_heads", new)
        A = self.art[..., 3]
        for leaf, alpha in marks.items():
            if leaf == "mask.png":
                continue
            self.assertTrue((alpha[new] == A[new]).all(), f"{leaf} has a part share inside the face")


IMAGES = ROOT / "research" / "game-images"
MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"


def owner_skin(game, stem, shape):
    """The regions the owner named as skin that the broad eye-white rule calls white (VV2 man 5's white forehead
    patch): the 'tone' boxes of the per-cell edits in scripts/skin_audit_fixes_2026_12_06.py."""
    import skin_audit_fixes_2026_12_06 as F
    out = np.zeros(shape, bool)
    edits = F.CELL_EDITS.get((game, stem), {})
    if edits:
        (cw, ch), _ = F.G.cell_of(game, stem)
        for (r, c), ops in edits.items():
            for op, y0, y1, x0, x1 in ops:
                if op == "tone":
                    out[r * ch + y0:r * ch + y1 + 1, c * cw + x0:c * cw + x1 + 1] = True
    # the headband man's pale specks and highlights (VV3), the owner's answer 2026-12-07
    import skin_gate_eye_whites_2026_12_08 as W
    return out | W.owner_specks(game, stem, shape)


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class NoEyeWhiteIsToned(unittest.TestCase):
    """The owner: eye whites are never toned.  No committed head mark of VV1-VV3 has an eye-white pixel."""

    def test_no_head_mark_has_an_eye_white(self):
        from PIL import Image
        saved = S.IMAGES
        S.IMAGES = IMAGES
        try:
            for game in ("vv1", "vv2", "vv3"):
                for stem in H.SHEETS:
                    folder = MARKS / game / stem
                    if not folder.is_dir():
                        continue
                    a = S.stock(game, stem)
                    eyes = H.eye_whites(S.lab(a), a[..., 3] > 0)
                    eyes &= ~owner_skin(game, stem, eyes.shape)
                    for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                        alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                        hit = eyes & (alpha > 0)
                        rows = sorted(set((np.nonzero(hit)[0] // 65).tolist()))
                        self.assertFalse(hit.any(), f"{game} {stem}/{leaf}: {int(hit.sum())} eye-white pixels "
                                                    f"toned, rows {rows}")
        finally:
            S.IMAGES = saved


if __name__ == "__main__":
    unittest.main()
