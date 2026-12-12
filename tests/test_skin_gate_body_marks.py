"""scripts/skin_gate_body_marks_2026_12_11.py: the markings, tattoos, body art, straps, shawls and anklets the owner's
outfit descriptions name are untoned (they keep their own color; the owner, 2026-12-11: VV5 man 4's maroon markings
are body art and the skin between the stripes stays toned).  Every listed pixel is out of mask.png and every tone
layer, and the skin around a marking stays toned.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"

try:
    import numpy as np
    from PIL import Image
    import skin_gate_body_marks_2026_12_11 as B
    import skin_gate_jewelry_2026_12_11 as J
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False


def _alpha(game, stem, leaf="mask.png"):
    return np.array(Image.open(MARKS / game / stem / leaf).convert("RGBA"))[..., 3]


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class BodyMarksOut(unittest.TestCase):
    def test_the_list_is_the_reviewed_one(self):
        self.assertEqual(len(B.MARKS), B.REVIEWED_FRAMES)
        self.assertEqual(len({k[:3] for k in B.MARKS}), B.REVIEWED_ROWS)
        self.assertEqual(sum(int(B.pixels(g, s, _alpha(g, s).shape).sum()) for g, s in B.sheets()), B.REVIEWED_PIXELS)

    def test_body_and_action_sheets_only(self):
        for game, stem in B.sheets():
            self.assertIn(game, ("vv1", "vv2", "vv3", "vv4", "vv5"))
            self.assertNotIn("heads", stem.lower(), stem)

    def test_man_4s_body_art_is_listed_in_every_frame_once_held(self):
        """VV5 man 4 (male_bodies10 row 4): the frames the jewelry sweep held are listed here, none are held now."""
        for f in (0, 1, 2, 3, 4, 5, 7, 14, 15):
            with self.subTest(frame=f):
                self.assertIn(("vv5", "male_bodies10", 4, f), B.MARKS)
        self.assertEqual(J.DOUBTFUL, {})

    def test_nothing_repeats_the_jewelry_list(self):
        for game, stem in B.sheets():
            shape = _alpha(game, stem).shape
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((B.pixels(game, stem, shape) & J.pixels(game, stem, shape)).any())

    def test_every_listed_pixel_is_out_of_every_layer(self):
        for game, stem in B.sheets():
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = _alpha(game, stem, leaf)
                out = B.pixels(game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[out] > 0).sum()), 0)

    def test_the_skin_around_a_marking_stays_toned(self):
        from scipy import ndimage as ndi
        for game, stem in B.sheets():
            mask = _alpha(game, stem) > 0
            out = B.pixels(game, stem, mask.shape)
            ring = ndi.binary_dilation(out, np.ones((3, 3), bool)) & ~out
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertGreater(int((ring & mask).sum()), 0)


if __name__ == "__main__":
    unittest.main()
