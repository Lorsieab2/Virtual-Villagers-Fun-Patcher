"""scripts/skin_gate_lips_2026_12_10.py: the lips toned as skin are out of the marks (the owner, 2026-12-08: the lips
stay visible like the base art on every tone).  Every listed pixel is unmarked in mask.png and in every tone layer;
with the games' art, the audit finds no toned lip pixel at any of them.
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
    import skin_gate_lips_2026_12_10 as L
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class LipsOut(unittest.TestCase):
    def test_the_list_is_the_reviewed_one(self):
        self.assertEqual(len(L.sheets(L.LIPS)), 18)
        n = sum(int(L.pixels(L.LIPS, g, s, (3000, 640)).sum()) for g, s in L.sheets(L.LIPS))
        self.assertEqual(n, 113)

    def test_every_listed_pixel_is_unmarked_on_every_layer(self):
        for game, stem in L.sheets(L.LIPS):
            folder = MARKS / game / stem
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                alpha = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                lips = L.pixels(L.LIPS, game, stem, alpha.shape)
                with self.subTest(sheet=f"{game} {stem}/{leaf}"):
                    self.assertEqual(int((alpha[lips] > 0).sum()), 0)


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class NoListedLipIsToned(unittest.TestCase):
    def test_the_audit_finds_no_toned_lip_at_the_listed_pixels(self):
        import skin_marks_audit as M
        import vv_skin_tone_art as art
        saved = (M.S.IMAGES, M.S.MARKS)
        M.S.IMAGES, M.S.MARKS = IMAGES, MARKS
        M.S.TITLES.update(M.B.TITLES)
        try:
            for game, stem in L.sheets(L.LIPS):
                spec = next(s for s in art.sheets_of(int(game[2])) if Path(s["name"]).stem == stem)
                toned = M.sheet_maps(game, spec, MARKS / game / stem)["lips toned"]
                lips = L.pixels(L.LIPS, game, stem, toned.shape)
                with self.subTest(sheet=f"{game} {stem}"):
                    self.assertEqual(int((toned & lips).sum()), 0)
        finally:
            M.S.IMAGES, M.S.MARKS = saved


if __name__ == "__main__":
    unittest.main()
