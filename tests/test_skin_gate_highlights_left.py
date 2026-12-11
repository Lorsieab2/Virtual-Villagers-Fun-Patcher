"""scripts/skin_gate_highlights_left_2026_12_10.py: the pale skin patches left untoned on two VV4/VV5 male faces are
toned (the owner, 2026-12-10, of VV4 male_heads10 r10 f5 and r11 f5: "why do these two heads have giant white patches
on them").  Every listed pixel is marked whole in mask.png and at the sprite's own alpha on every tone layer; none is a
lip, a bald crown's share, an eye's own white or iris, and the eye whites beside each pupil stay untoned.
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
    import skin_gate_highlights_left_2026_12_10 as P
    import skin_gate_lips_2026_12_10 as L
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

SHAPE = (1950, 320)          # a VV4/VV5 small head sheet: 30 rows of 65, 8 frames of 40
CELL = (40, 65)


def _at(game, stem, row, frame, y, x):
    return row * CELL[1] + y, frame * CELL[0] + x


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class HighlightsLeftIn(unittest.TestCase):
    def test_the_list_is_the_reviewed_one(self):
        self.assertEqual(len(P.LEFT), 8)
        count = sum(int(P.pixels(g, s, SHAPE).sum()) for g, s in P.sheets())
        self.assertEqual(count, 76)

    def test_only_the_male_head_sheets_of_vv4_and_vv5(self):
        self.assertEqual(P.sheets(), [("vv4", "male_heads00"), ("vv4", "male_heads10"), ("vv5", "male_heads00"),
                                      ("vv5", "male_heads10")])
        self.assertEqual({(r, f) for _g, _s, r, f in P.LEFT}, {(10, 5), (11, 5)})

    def test_the_owners_two_heads_are_listed(self):
        self.assertIn(("vv4", "male_heads10", 10, 5), P.LEFT)
        self.assertIn(("vv4", "male_heads10", 11, 5), P.LEFT)

    def test_the_eye_whites_beside_the_pupils_stay_untoned(self):
        """Row 10: the left eye's whites (x 17 and 20) and the right eye's inner white (x 22), rows 20-22.  Row 11:
        both 4 x 4 eye boxes (x 16-19 and 21-24, rows 21-24)."""
        for game, stem in P.sheets():
            put = P.pixels(game, stem, SHAPE)
            with self.subTest(sheet=f"{game} {stem}"):
                for y in (20, 21, 22):
                    for x in (17, 20, 22):
                        self.assertFalse(put[_at(game, stem, 10, 5, y, x)], (10, y, x))
                for y in range(21, 25):
                    for x in list(range(16, 20)) + list(range(21, 25)):
                        self.assertFalse(put[_at(game, stem, 11, 5, y, x)], (11, y, x))

    def test_no_listed_pixel_is_a_lip_or_a_crown(self):
        import skin_gate_scalp_2026_12_08 as C
        for game, stem in P.sheets():
            put = P.pixels(game, stem, SHAPE)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((put & L.pixels(L.LIPS, game, stem, SHAPE)).any())
                self.assertFalse((put & C.crown_pixels(game, stem, SHAPE, CELL)).any())

    def test_every_listed_pixel_is_marked_on_every_layer(self):
        for game, stem in P.sheets():
            folder = MARKS / game / stem
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                put = P.pixels(game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[put] == 0).sum()), 0)


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class HighlightsLeftAtTheSpritesAlpha(unittest.TestCase):
    def test_tone_layers_hold_the_sprites_alpha(self):
        P.G.S.IMAGES = IMAGES
        for game, stem in P.sheets():
            folder = MARKS / game / stem
            sprite = P.G.stock(game, stem)[..., 3]
            put = P.pixels(game, stem, sprite.shape)
            self.assertTrue((sprite[put] > 0).all())
            for leaf in [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertTrue((alpha[put] == sprite[put]).all())


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class HighlightsLeftAreOwnerApproved(unittest.TestCase):
    """The owner, 2026-12-10: "why do these two heads have giant white patches on them"."""

    def test_the_audit_counts_them_only_as_owner_approved(self):
        import skin_marks_audit as M
        import vv_skin_tone_art as art
        saved = (M.S.IMAGES, M.S.MARKS)
        M.S.IMAGES, M.S.MARKS = IMAGES, MARKS
        M.S.TITLES.update(M.B.TITLES)
        try:
            for game, stem in P.sheets():
                spec = next(s for s in art.sheets_of(int(game[2])) if Path(s["name"]).stem == stem)
                maps = M.sheet_maps(game, spec, MARKS / game / stem)
                put = P.pixels(game, stem, maps[M.APPROVED].shape)
                with self.subTest(sheet=f"{game} {stem}"):
                    self.assertTrue(maps[M.APPROVED][put].all())
                    for k in M.COUNTS:
                        self.assertFalse((maps[k] & put).any(), k)
        finally:
            M.S.IMAGES, M.S.MARKS = saved


if __name__ == "__main__":
    unittest.main()
