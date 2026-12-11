"""scripts/skin_gate_highlights_sweep_2026_12_10.py: every light face pixel that is not an eye white is skin (the owner,
2026-12-10: "the eye whites are already correct so the rest of the light pixels are skin").  Every listed pixel is
marked whole in mask.png and at the sprite's own alpha on every tone layer; none is a lip the owner had taken out, an
eye white the owner had untoned, a bald crown's share, or a held (doubtful) pixel; the audit counts them only as
owner-approved exceptions.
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

try:
    import numpy as np
    from PIL import Image
    import skin_gate_highlights_sweep_2026_12_10 as W
    import skin_gate_lips_2026_12_10 as L
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False


def _shape(game, stem):
    return np.array(Image.open(MARKS / game / stem / "mask.png").convert("RGBA"))[..., 3].shape


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class SweepIn(unittest.TestCase):
    def test_the_lists_are_the_reviewed_ones(self):
        self.assertEqual(len(W.SWEEP), W.REVIEWED_FRAMES)
        self.assertEqual(sum(int(W.pixels(g, s, _shape(g, s)).sum()) for g, s in W.sheets()), W.REVIEWED_PIXELS)
        self.assertEqual(len(W.DOUBTFUL), W.DOUBTFUL_FRAMES)
        held = sum(int(L.pixels(W.DOUBTFUL, g, s, _shape(g, s)).sum()) for g, s in L.sheets(W.DOUBTFUL))
        self.assertEqual(held, W.DOUBTFUL_PIXELS)

    def test_head_sheets_only(self):
        for game, stem in W.sheets():
            self.assertIn(game, ("vv1", "vv2", "vv3", "vv4", "vv5"))
            self.assertIn("heads", stem.lower(), stem)

    def test_the_coordinators_rejects_are_held(self):
        """vv1 female_heads r0 f3 (an eye white's lower row) and every frame of vv3 male_heads_old row 10 (the old
        man's light hair and hairline) stay untoned."""
        self.assertNotIn(("vv1", "female_heads", 0, 3), W.SWEEP)
        self.assertFalse([k for k in W.SWEEP if k[:3] == ("vv3", "male_heads_old", 10)])

    def test_nothing_is_both_toned_and_held(self):
        for game, stem in W.sheets():
            shape = _shape(game, stem)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((W.pixels(game, stem, shape) & L.pixels(W.DOUBTFUL, game, stem, shape)).any())

    def test_no_listed_pixel_is_a_lip_an_untoned_eye_white_or_a_crown(self):
        import skin_gate_eyes_vv123_2026_12_10 as Y
        import skin_gate_scalp_2026_12_08 as C
        import skin_release_gate as G
        for game, stem in W.sheets():
            shape = _shape(game, stem)
            put = W.pixels(game, stem, shape)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((put & L.pixels(L.LIPS, game, stem, shape)).any())
                self.assertFalse((put & L.pixels(Y.UNTONE, game, stem, shape)).any())
                (cw, ch), _ = G.cell_of(game, stem)
                self.assertFalse((put & C.crown_pixels(game, stem, shape, (cw, ch))).any())

    def test_every_listed_pixel_is_marked_on_every_layer(self):
        for game, stem in W.sheets():
            folder = MARKS / game / stem
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                put = W.pixels(game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[put] == 0).sum()), 0)

    def test_no_held_pixel_is_marked(self):
        for game, stem in L.sheets(W.DOUBTFUL):
            alpha = np.array(Image.open(MARKS / game / stem / "mask.png").convert("RGBA"))[..., 3]
            held = L.pixels(W.DOUBTFUL, game, stem, alpha.shape) & ~W.pixels(game, stem, alpha.shape)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertEqual(int((alpha[held] > 0).sum()), 0)


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class SweepAtTheSpritesAlpha(unittest.TestCase):
    def test_tone_layers_hold_the_sprites_alpha(self):
        W.G.S.IMAGES = IMAGES
        for game, stem in W.sheets():
            folder = MARKS / game / stem
            sprite = W.G.stock(game, stem)[..., 3]
            put = W.pixels(game, stem, sprite.shape)
            for leaf in [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertTrue((alpha[put] == sprite[put]).all())


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class SweepIsOwnerApproved(unittest.TestCase):
    def test_the_audit_counts_them_only_as_owner_approved(self):
        import skin_marks_audit as M
        import vv_skin_tone_art as art
        saved = (M.S.IMAGES, M.S.MARKS)
        M.S.IMAGES, M.S.MARKS = IMAGES, MARKS
        M.S.TITLES.update(M.B.TITLES)
        try:
            for game, stem in W.sheets():
                spec = next((s for s in art.sheets_of(int(game[2])) if Path(s["name"]).stem == stem), None)
                if spec is None or not (IMAGES / f"Virtual Villagers - {M.S.TITLES[game]}" / "Images"
                                        / spec["name"]).exists():
                    continue          # VV1's grey heads are the patcher's own art: the audit does not read them
                maps = M.sheet_maps(game, spec, MARKS / game / stem)
                put = W.pixels(game, stem, maps[M.APPROVED].shape)
                with self.subTest(sheet=f"{game} {stem}"):
                    self.assertTrue(maps[M.APPROVED][put].all())
                    for k in M.COUNTS:
                        self.assertFalse((maps[k] & put).any(), k)
        finally:
            M.S.IMAGES, M.S.MARKS = saved


if __name__ == "__main__":
    unittest.main()
