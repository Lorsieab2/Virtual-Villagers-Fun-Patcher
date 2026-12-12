"""scripts/skin_gate_jewelry_2026_12_11.py: bands, anklets, bracelets and fur wraps toned with the skin are untoned
fully (the owner, 2026-12-11: "you toned her orange anklet and bracelet by mistake"; VV5 BigBodies row 14's wrist
bands are "JEWELRY"; VV4 man 28's cream shin and foot pieces are "FUR WRAPS").  Every listed pixel is out of mask.png
and every tone layer; held frames are not written; the skin around a band stays toned.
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
    import skin_gate_jewelry_2026_12_11 as J
    import skin_gate_lips_2026_12_10 as L
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False


def _alpha(game, stem, leaf="mask.png"):
    return np.array(Image.open(MARKS / game / stem / leaf).convert("RGBA"))[..., 3]


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class JewelryOut(unittest.TestCase):
    def test_the_lists_are_the_reviewed_ones(self):
        self.assertEqual(len(J.BANDS), J.REVIEWED_FRAMES)
        self.assertEqual(sum(int(J.pixels(g, s, _alpha(g, s).shape).sum()) for g, s in J.sheets()), J.REVIEWED_PIXELS)
        self.assertEqual(len(J.DOUBTFUL), J.DOUBTFUL_FRAMES)
        held = sum(int(L.pixels(J.DOUBTFUL, g, s, _alpha(g, s).shape).sum()) for g, s in L.sheets(J.DOUBTFUL))
        self.assertEqual(held, J.DOUBTFUL_PIXELS)

    def test_body_and_action_sheets_only(self):
        for game, stem in J.sheets():
            self.assertIn(game, ("vv1", "vv2", "vv3", "vv4", "vv5"))
            self.assertNotIn("heads", stem.lower(), stem)

    def test_the_owners_three_cases_are_listed(self):
        """VV5 BigBodies r14 f1 (wrist bands), VV4 man 28 (male_bodies12 r8 frames 8-11, male_actions02 r8 frames 8
        and 16: fur wraps), VV5 female_bodies12 r4 frames 0 and 1 (the orange anklet)."""
        keys = ([("vv5", "BigBodies", 14, 1), ("vv5", "female_bodies12", 4, 0), ("vv5", "female_bodies12", 4, 1)]
                + [("vv4", "male_bodies12", 8, f) for f in range(8, 12)]
                + [("vv4", "male_actions02", 8, 8), ("vv4", "male_actions02", 8, 16)])
        for key in keys:
            with self.subTest(frame=key):
                self.assertIn(key, J.BANDS)

    def test_nothing_is_both_listed_and_held(self):
        for game, stem in J.sheets():
            shape = _alpha(game, stem).shape
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((J.pixels(game, stem, shape) & L.pixels(J.DOUBTFUL, game, stem, shape)).any())

    def test_every_listed_pixel_is_out_of_every_layer(self):
        for game, stem in J.sheets():
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = _alpha(game, stem, leaf)
                out = J.pixels(game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[out] > 0).sum()), 0)

    def test_the_skin_around_a_band_stays_toned(self):
        """Most of the opaque pixels touching a listed band are still marked: only the band came out."""
        from scipy import ndimage as ndi
        for game, stem in J.sheets():
            mask = _alpha(game, stem) > 0
            out = J.pixels(game, stem, mask.shape)
            ring = ndi.binary_dilation(out, np.ones((3, 3), bool)) & ~out
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertGreater(int((ring & mask).sum()), 0)


if __name__ == "__main__":
    unittest.main()
