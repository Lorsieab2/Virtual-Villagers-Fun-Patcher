"""scripts/skin_gate_retone_2026_12_13.py: the light face pixels by the eyes and on a forehead that were left untoned
are skin (the owner, 2026-12-10: "the eye whites are already correct so the rest of the light pixels are skin", and
2026-12-11: "Make sure all light spots are covered on the face!!!").  Every listed pixel is marked whole in mask.png
and at the sprite's own alpha on every tone layer; none is a lip, an eye white kept by an earlier gate, a bald crown's
share or a pixel an earlier gate holds for the owner; the audit counts them only as owner-approved exceptions
(covered by the owner's rules; the owner did not pick these pixels one by one).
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
    import skin_gate_retone_2026_12_13 as T
    import skin_gate_lips_2026_12_10 as L
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

# The eye whites inside an eye that the owner's heads gate of 2026-12-08 took out stay untoned, among them New
# Believers' man 22 (the owner: "Fix the guys right eye too").
EYE_WHITES = [("vv5", "male_heads00", 22, 1, 23, 25), ("vv5", "male_heads00", 28, 1, 18, 25),
              ("vv5", "male_heads10", 28, 1, 18, 25), ("vv4", "female_heads00", 29, 0, 20, 26),
              ("vv4", "female_heads10", 29, 0, 20, 26), ("vv4", "BigHeads00", 19, 3, 44, 56),
              ("vv4", "BigHeads10", 19, 3, 44, 56), ("vv5", "BigHeads00", 19, 3, 44, 53)]


def _shape(game, stem):
    return np.array(Image.open(MARKS / game / stem / "mask.png").convert("RGBA"))[..., 3].shape


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class RetoneIn(unittest.TestCase):
    def test_the_list_is_the_reviewed_one(self):
        self.assertEqual(len(T.RETONE), T.REVIEWED_FRAMES)
        self.assertEqual(sum(int(T.pixels(g, s, _shape(g, s)).sum()) for g, s in T.sheets()), T.REVIEWED_PIXELS)

    def test_vv4_vv5_head_sheets_only(self):
        for game, stem in T.sheets():
            self.assertIn(game, ("vv4", "vv5"))
            self.assertIn("heads", stem.lower(), stem)

    def test_no_listed_pixel_is_a_lip_a_held_pixel_a_kept_eye_white_or_a_crown(self):
        import skin_gate_eyes_vv45_2026_12_10 as V
        import skin_gate_highlights_sweep_2026_12_10 as W
        import skin_gate_light_spots_2026_12_11 as S2
        import skin_gate_scalp_2026_12_08 as C
        import skin_release_gate as G
        for game, stem in T.sheets():
            shape = _shape(game, stem)
            put = T.pixels(game, stem, shape)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((put & L.pixels(L.LIPS, game, stem, shape)).any())
                self.assertFalse((put & L.pixels(W.DOUBTFUL, game, stem, shape)).any())
                self.assertFalse((put & L.pixels(S2.DOUBTFUL, game, stem, shape)).any())
                self.assertFalse((put & L.pixels(V.SMEARS, game, stem, shape)).any())
                (cw, ch), _ = G.cell_of(game, stem)
                self.assertFalse((put & C.crown_pixels(game, stem, shape, (cw, ch))).any())
        for game, stem, row, frame, y, x in EYE_WHITES:
            with self.subTest(eye=(game, stem, row, frame)):
                self.assertNotIn(f"{y}:{x}", T.RETONE.get((game, stem, row, frame), ""))

    def test_every_listed_pixel_is_marked_on_every_layer(self):
        for game, stem in T.sheets():
            folder = MARKS / game / stem
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                put = T.pixels(game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[put] == 0).sum()), 0)

    def test_the_kept_eye_whites_stay_untoned(self):
        for game, stem, row, frame, y, x in EYE_WHITES:
            alpha = np.array(Image.open(MARKS / game / stem / "mask.png").convert("RGBA"))[..., 3]
            import skin_release_gate as G
            (cw, ch), _ = G.cell_of(game, stem)
            with self.subTest(eye=(game, stem, row, frame)):
                self.assertEqual(int(alpha[row * ch + y, frame * cw + x]), 0)


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class RetoneAtTheSpritesAlpha(unittest.TestCase):
    def test_tone_layers_hold_the_sprites_alpha(self):
        T.G.S.IMAGES = IMAGES
        for game, stem in T.sheets():
            folder = MARKS / game / stem
            sprite = T.G.stock(game, stem)[..., 3]
            put = T.pixels(game, stem, sprite.shape)
            for leaf in [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertTrue((alpha[put] == sprite[put]).all())

    def test_every_listed_pixel_is_light_face_skin(self):
        """Each was light (at least the frame's middle skin) and closed in by the mark: a light speck the owner wants
        covered."""
        T.G.S.IMAGES = IMAGES
        for game, stem in T.sheets():
            sprite = T.G.stock(game, stem)
            put = T.pixels(game, stem, sprite.shape[:2])
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertTrue((sprite[..., 3][put] > 0).all())
                self.assertTrue((sprite[..., :3][put].min(-1) >= 100).all())


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class RetoneIsOwnerApproved(unittest.TestCase):
    def test_the_audit_counts_them_only_as_owner_approved(self):
        import skin_marks_audit as M
        import vv_skin_tone_art as art
        saved = (M.S.IMAGES, M.S.MARKS)
        M.S.IMAGES, M.S.MARKS = IMAGES, MARKS
        M.S.TITLES.update(M.B.TITLES)
        try:
            for game, stem in T.sheets():
                spec = next(s for s in art.sheets_of(int(game[2])) if Path(s["name"]).stem == stem)
                maps = M.sheet_maps(game, spec, MARKS / game / stem)
                put = T.pixels(game, stem, maps[M.APPROVED].shape)
                with self.subTest(sheet=f"{game} {stem}"):
                    self.assertTrue(maps[M.APPROVED][put].all())
                    for k in M.COUNTS:
                        self.assertFalse((maps[k] & put).any(), k)
        finally:
            M.S.IMAGES, M.S.MARKS = saved


if __name__ == "__main__":
    unittest.main()
