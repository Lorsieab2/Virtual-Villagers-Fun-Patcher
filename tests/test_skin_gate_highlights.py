"""scripts/skin_gate_highlights_2026_12_10.py: the reviewed light highlights and head specks are toned (the owner,
2026-12-04: cheeks and highlights are skin).  Every listed pixel is marked whole in mask.png and at the sprite's own
alpha on every tone layer; none of them is a lip, an eye white or a bald crown's share.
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
    import skin_gate_highlights_2026_12_10 as H
    import skin_gate_lips_2026_12_10 as L
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class HighlightsIn(unittest.TestCase):
    def test_the_lists_are_the_reviewed_ones(self):
        count = lambda t: sum(int(L.pixels(t, g, s, (3000, 640)).sum()) for g, s in L.sheets(t))
        self.assertEqual(count(H.HIGHLIGHTS), 58)
        self.assertEqual(count(H.SPECKS), 22)
        self.assertEqual(count(H.FOREHEADS), 130)

    def test_no_listed_pixel_is_a_lip_or_a_crown(self):
        import skin_gate_scalp_2026_12_08 as C
        for game, stem in H.sheets():
            shape = (3000, 640)
            put = H.pixels(game, stem, shape)
            with self.subTest(sheet=f"{game} {stem}"):
                self.assertFalse((put & L.pixels(L.LIPS, game, stem, shape)).any())
                cell = (80, 100) if stem.startswith("BigHeads") else (40, 65)
                self.assertFalse((put & C.crown_pixels(game, stem, shape, cell)).any())

    def test_every_listed_pixel_is_marked_on_every_layer(self):
        for game, stem in H.sheets():
            folder = MARKS / game / stem
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                put = H.pixels(game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[put] == 0).sum()), 0)


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class AtTheSpritesAlpha(unittest.TestCase):
    def test_tone_layers_hold_the_sprites_alpha(self):
        H.G.S.IMAGES = IMAGES
        for game, stem in H.sheets():
            folder = MARKS / game / stem
            sprite = H.G.stock(game, stem)[..., 3]
            put = H.pixels(game, stem, sprite.shape)
            for leaf in [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertTrue((alpha[put] == sprite[put]).all())


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class ForeheadsAreOwnerApproved(unittest.TestCase):
    """The owner, 2026-12-10: "the eye whites are already correct so the rest of the light pixels are skin"."""

    def test_the_audit_counts_them_only_as_owner_approved(self):
        import skin_marks_audit as M
        import vv_skin_tone_art as art
        saved = (M.S.IMAGES, M.S.MARKS)
        M.S.IMAGES, M.S.MARKS = IMAGES, MARKS
        M.S.TITLES.update(M.B.TITLES)
        try:
            for game, stem in L.sheets(H.FOREHEADS):
                spec = next(s for s in art.sheets_of(int(game[2])) if Path(s["name"]).stem == stem)
                maps = M.sheet_maps(game, spec, MARKS / game / stem)
                fore = L.pixels(H.FOREHEADS, game, stem, maps[M.APPROVED].shape)
                with self.subTest(sheet=f"{game} {stem}"):
                    self.assertTrue(maps[M.APPROVED][fore].all())
                    for k in M.COUNTS:
                        self.assertFalse((maps[k] & fore).any(), k)
        finally:
            M.S.IMAGES, M.S.MARKS = saved


if __name__ == "__main__":
    unittest.main()
