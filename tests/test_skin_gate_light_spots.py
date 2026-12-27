"""scripts/skin_gate_light_spots_2026_12_11.py: the light spots left on Ebony are skin (the owner, 2026-12-11: "Make sure
all light spots are covered on the face!!!"), unless they are an eye, a brow, a lip or hair.  Every listed pixel is
marked whole in mask.png and at the sprite's own alpha on every tone layer; none is a lip the owner had taken out, an
eye white the owner had untoned, a bald crown's share, or a held (doubtful) pixel; the frames turned down by eye are
held; the audit counts them only as owner-approved exceptions.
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
    import skin_gate_light_spots_2026_12_11 as S2
    import skin_gate_lips_2026_12_10 as L
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

# Turned down on the review pages (hair and skin of nearly one color at the hairline are hair: the owner's hair-first
# rule), and the earlier rejects of the same kind.
REJECTED = [("vv3", "male_heads", 18, 7), ("vv3", "male_heads", 18, 3), ("vv4", "female_heads10", 27, 2),
            ("vv4", "BigHeads10", 27, 0), ("vv1", "female_heads", 0, 3)]


def _shape(game, stem):
    return np.array(Image.open(MARKS / game / stem / "mask.png").convert("RGBA"))[..., 3].shape


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class LightSpotsIn(unittest.TestCase):
    def test_the_lists_are_the_reviewed_ones(self):
        self.assertEqual(len(S2.LIGHT_SPOTS), S2.REVIEWED_FRAMES)
        self.assertEqual(sum(int(S2.pixels(g, s, _shape(g, s)).sum()) for g, s in S2.sheets()), S2.REVIEWED_PIXELS)
        self.assertEqual(len(S2.DOUBTFUL), S2.DOUBTFUL_FRAMES)
        held = sum(int(L.pixels(S2.DOUBTFUL, g, s, _shape(g, s)).sum()) for g, s in L.sheets(S2.DOUBTFUL))
        self.assertEqual(held, S2.DOUBTFUL_PIXELS)

    def test_head_sheets_only(self):
        for game, stem in S2.sheets():
            self.assertIn(game, ("vv1", "vv2", "vv3", "vv4", "vv5"))
            self.assertIn("heads", stem.lower(), stem)

    def test_the_rejected_frames_are_held(self):
        for key in REJECTED:
            with self.subTest(frame=key):
                self.assertNotIn(key, S2.LIGHT_SPOTS)
        self.assertFalse([k for k in S2.LIGHT_SPOTS if k[:3] == ("vv3", "male_heads_old", 10)])

    def test_nothing_is_both_toned_and_held(self):
        for game, stem in S2.sheets():
            shape = _shape(game, stem)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((S2.pixels(game, stem, shape) & L.pixels(S2.DOUBTFUL, game, stem, shape)).any())

    def test_no_listed_pixel_is_a_lip_an_untoned_eye_white_or_a_crown(self):
        import skin_gate_eyes_vv123_2026_12_10 as Y
        import skin_gate_scalp_2026_12_08 as C
        import skin_release_gate as G
        for game, stem in S2.sheets():
            shape = _shape(game, stem)
            put = S2.pixels(game, stem, shape)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((put & L.pixels(L.LIPS, game, stem, shape)).any())
                self.assertFalse((put & L.pixels(Y.UNTONE, game, stem, shape)).any())
                (cw, ch), _ = G.cell_of(game, stem)
                self.assertFalse((put & C.crown_pixels(game, stem, shape, (cw, ch))).any())

    def test_every_listed_pixel_is_marked_on_every_layer(self):
        for game, stem in S2.sheets():
            folder = MARKS / game / stem
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                put = S2.pixels(game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[put] == 0).sum()), 0)

    def test_no_held_pixel_is_marked(self):
        for game, stem in L.sheets(S2.DOUBTFUL):
            alpha = np.array(Image.open(MARKS / game / stem / "mask.png").convert("RGBA"))[..., 3]
            held = L.pixels(S2.DOUBTFUL, game, stem, alpha.shape) & ~S2.pixels(game, stem, alpha.shape)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertEqual(int((alpha[held] > 0).sum()), 0)


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class LightSpotsAtTheSpritesAlpha(unittest.TestCase):
    def test_tone_layers_hold_the_sprites_alpha(self):
        S2.G.S.IMAGES = IMAGES
        for game, stem in S2.sheets():
            folder = MARKS / game / stem
            sprite = S2.G.stock(game, stem)[..., 3]
            put = S2.pixels(game, stem, sprite.shape)
            for leaf in [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertTrue((alpha[put] == sprite[put]).all())


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class LightSpotsAreOwnerApproved(unittest.TestCase):
    def test_the_audit_counts_them_only_as_owner_approved(self):
        import skin_marks_audit as M
        import vv_skin_tone_art as art
        saved = (M.S.IMAGES, M.S.MARKS)
        M.S.IMAGES, M.S.MARKS = IMAGES, MARKS
        M.S.TITLES.update(M.B.TITLES)
        try:
            for game, stem in S2.sheets():
                spec = next((s for s in art.sheets_of(int(game[2])) if Path(s["name"]).stem == stem), None)
                if spec is None or not (IMAGES / f"Virtual Villagers - {M.S.TITLES[game]}" / "Images"
                                        / spec["name"]).exists():
                    continue          # VV1's grey heads are the patcher's own art: the audit does not read them
                maps = M.sheet_maps(game, spec, MARKS / game / stem)
                put = S2.pixels(game, stem, maps[M.APPROVED].shape)
                with self.subTest(sheet=f"{game} {stem}"):
                    self.assertTrue(maps[M.APPROVED][put].all())
                    for k in M.COUNTS:
                        self.assertFalse((maps[k] & put).any(), k)
        finally:
            M.S.IMAGES, M.S.MARKS = saved


if __name__ == "__main__":
    unittest.main()
