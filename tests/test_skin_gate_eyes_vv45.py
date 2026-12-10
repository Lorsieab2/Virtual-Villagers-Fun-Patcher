"""scripts/skin_gate_eyes_vv45_2026_12_10.py: the light pixels beside a VV4/VV5 eye that kept its white from being a
neat shape like the other eye mirrored are toned (the owner, 2026-12-10, of VV4 male_heads10 r20 f5: "fix this guy's
eyes. the right one should be like the left. same for all heads"; "i mean the right eye is not a neat circle like the
left one. and the smeared eye too.").  Every listed pixel is marked whole in mask.png and at the sprite's own alpha on
every tone layer; none is a lip, a bald crown's share, an iris or a stock eye white the audit counts.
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
    import skin_gate_eyes_vv45_2026_12_10 as V
    import skin_gate_lips_2026_12_10 as L
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class EyeSmearsIn(unittest.TestCase):
    def test_the_list_is_the_reviewed_one(self):
        count = sum(int(L.pixels(V.SMEARS, g, s, (3000, 640)).sum()) for g, s in L.sheets(V.SMEARS))
        self.assertEqual(count, V.REVIEWED_PIXELS)
        self.assertEqual(len(V.SMEARS), V.REVIEWED_FRAMES)

    def test_only_vv4_and_vv5_head_sheets(self):
        for game, stem in L.sheets(V.SMEARS):
            self.assertIn(game, ("vv4", "vv5"))
            self.assertTrue("heads" in stem.lower(), stem)

    def test_the_owners_example_is_fixed(self):
        """VV4 male_heads10 r20 f5: the white strip between the eyes is cut back to one pixel beside each iris, and
        the cream pixel under his left (screen) eye is skin."""
        self.assertEqual(V.SMEARS[("vv4", "male_heads10", 20, 5)], "22:21-22 23:21-22 24:19")

    def test_no_listed_pixel_is_a_lip_or_a_crown(self):
        import skin_gate_scalp_2026_12_08 as C
        for game, stem in L.sheets(V.SMEARS):
            shape = (3000, 640)
            put = L.pixels(V.SMEARS, game, stem, shape)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((put & L.pixels(L.LIPS, game, stem, shape)).any())
                cell = (80, 100) if stem.startswith("BigHeads") else (40, 65)
                self.assertFalse((put & C.crown_pixels(game, stem, shape, cell)).any())

    def test_every_listed_pixel_is_marked_on_every_layer(self):
        for game, stem in L.sheets(V.SMEARS):
            folder = MARKS / game / stem
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                put = L.pixels(V.SMEARS, game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[put] == 0).sum()), 0)


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class EyeSmearsAtTheSpritesAlpha(unittest.TestCase):
    def test_tone_layers_hold_the_sprites_alpha(self):
        V.G.S.IMAGES = IMAGES
        for game, stem in L.sheets(V.SMEARS):
            folder = MARKS / game / stem
            sprite = V.G.stock(game, stem)[..., 3]
            put = L.pixels(V.SMEARS, game, stem, sprite.shape)
            for leaf in [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertTrue((alpha[put] == sprite[put]).all())


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class EyeSmearsAreOwnerApproved(unittest.TestCase):
    """The owner, 2026-12-10: "the right eye is not a neat circle like the left one. and the smeared eye too."."""

    def test_the_audit_counts_them_only_as_owner_approved(self):
        import skin_marks_audit as M
        import vv_skin_tone_art as art
        saved = (M.S.IMAGES, M.S.MARKS)
        M.S.IMAGES, M.S.MARKS = IMAGES, MARKS
        M.S.TITLES.update(M.B.TITLES)
        try:
            for game, stem in L.sheets(V.SMEARS):
                spec = next(s for s in art.sheets_of(int(game[2])) if Path(s["name"]).stem == stem)
                maps = M.sheet_maps(game, spec, MARKS / game / stem)
                put = L.pixels(V.SMEARS, game, stem, maps[M.APPROVED].shape)
                with self.subTest(sheet=f"{game} {stem}"):
                    self.assertTrue(maps[M.APPROVED][put].all())
                    for k in M.COUNTS:
                        self.assertFalse((maps[k] & put).any(), k)
        finally:
            M.S.IMAGES, M.S.MARKS = saved


if __name__ == "__main__":
    unittest.main()
