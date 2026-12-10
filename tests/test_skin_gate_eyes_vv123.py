"""scripts/skin_gate_eyes_vv123_2026_12_10.py: VV1-VV3 eye whites made neat like the cleaner eye (the owner,
2026-12-10: "fix this guy's eyes. the right one should be like the left. same for all heads", "i mean the right eye is
not a neat circle like the left one. and the smeared eye too.").  The chipped stock whites are out of mask.png and every
tone layer; the smear pixels are in at the sprite's own alpha; the audit counts both only as owner-approved.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
IMAGES = ROOT / "research" / "game-images"
MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"
LEAVES = ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]

try:
    import numpy as np
    from PIL import Image
    import skin_gate_eyes_vv123_2026_12_10 as Y
    import skin_gate_lips_2026_12_10 as L
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class NeatEyes(unittest.TestCase):
    def test_the_lists_are_the_reviewed_ones(self):
        count = lambda t: sum(int(L.pixels(t, g, s, (2000, 400)).sum()) for g, s in L.sheets(t))
        self.assertEqual(count(Y.UNTONE), 23)
        self.assertEqual(count(Y.TONE), 10)
        self.assertEqual(len(Y.UNTONE), 22)
        self.assertEqual(len(Y.TONE), 8)

    def test_only_vv1_to_vv3_head_sheets(self):
        for game, stem in Y.sheets():
            self.assertIn(game, ("vv1", "vv2", "vv3"))
            self.assertIn("heads", stem)

    def test_a_pixel_is_toned_or_untoned_never_both(self):
        for game, stem in Y.sheets():
            shape = (2000, 400)
            self.assertFalse((L.pixels(Y.UNTONE, game, stem, shape) & L.pixels(Y.TONE, game, stem, shape)).any())

    def test_no_listed_pixel_is_a_lip(self):
        for game, stem in Y.sheets():
            shape = (2000, 400)
            self.assertFalse((Y.pixels(game, stem, shape) & L.pixels(L.LIPS, game, stem, shape)).any())

    def test_untoned_pixels_are_out_of_every_layer(self):
        for game, stem in L.sheets(Y.UNTONE):
            for leaf in LEAVES:
                alpha = np.array(Image.open(MARKS / game / stem / leaf).convert("RGBA"))[..., 3]
                out = L.pixels(Y.UNTONE, game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[out] != 0).sum()), 0)

    def test_toned_pixels_are_on_every_layer(self):
        for game, stem in L.sheets(Y.TONE):
            for leaf in LEAVES:
                alpha = np.array(Image.open(MARKS / game / stem / leaf).convert("RGBA"))[..., 3]
                put = L.pixels(Y.TONE, game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[put] == 0).sum()), 0)


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class AgainstTheArt(unittest.TestCase):
    def setUp(self):
        Y.G.S.IMAGES = IMAGES

    def test_untoned_pixels_are_stock_near_white(self):
        for game, stem in L.sheets(Y.UNTONE):
            a = Y.G.stock(game, stem)
            lc = Y.G.S.lab(a)
            out = L.pixels(Y.UNTONE, game, stem, a.shape[:2])
            c = np.hypot(lc[..., 1], lc[..., 2])
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertTrue((lc[..., 0][out] >= 0.80).all())
                self.assertTrue((c[out] < 0.05).all())

    def test_no_toned_pixel_is_a_stock_white(self):
        """The owner: "the eye whites are already correct" -- a near-white of the art is never toned."""
        for game, stem in L.sheets(Y.TONE):
            a = Y.G.stock(game, stem)
            lc = Y.G.S.lab(a)
            put = L.pixels(Y.TONE, game, stem, a.shape[:2])
            white = (lc[..., 0] >= 0.80) & (np.hypot(lc[..., 1], lc[..., 2]) < 0.05)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((white & put).any())

    def test_toned_pixels_hold_the_sprites_alpha(self):
        for game, stem in L.sheets(Y.TONE):
            sprite = Y.G.stock(game, stem)[..., 3]
            put = L.pixels(Y.TONE, game, stem, sprite.shape)
            for leaf in LEAVES[1:]:
                alpha = np.array(Image.open(MARKS / game / stem / leaf).convert("RGBA"))[..., 3]
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertTrue((alpha[put] == sprite[put]).all())

    def test_the_audit_counts_them_only_as_owner_approved(self):
        import skin_marks_audit as M
        import vv_skin_tone_art as art
        saved = (M.S.IMAGES, M.S.MARKS)
        M.S.IMAGES, M.S.MARKS = IMAGES, MARKS
        M.S.TITLES.update(M.B.TITLES)
        try:
            for game, stem in Y.sheets():
                if stem.startswith("vvfp_grey"):
                    continue        # the patcher's own art: the audit skips it
                spec = next(s for s in art.sheets_of(int(game[2])) if Path(s["name"]).stem == stem)
                maps = M.sheet_maps(game, spec, MARKS / game / stem)
                mine = Y.pixels(game, stem, maps[M.APPROVED].shape)
                with self.subTest(sheet=f"{game} {stem}"):
                    self.assertTrue(maps[M.APPROVED][mine].all())
                    for k in M.COUNTS:
                        self.assertFalse((maps[k] & mine).any(), k)
        finally:
            M.S.IMAGES, M.S.MARKS = saved


if __name__ == "__main__":
    unittest.main()
