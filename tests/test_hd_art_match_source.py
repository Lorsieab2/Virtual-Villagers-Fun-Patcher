"""HD art keeps the colors the game draws, shadows and outlines included (scripts/hd_art_match_source.py).

The art's generator strips the dark rim of a villager's outline, and did the same to every half-clear pixel of such a
picture: A New Home's logo had a light halo where the game draws a shadow.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import numpy as np
    import hd_art_match_source as match
except ImportError:  # numpy, scipy and Pillow are needed only to make the art
    match = None


@unittest.skipIf(match is None, "numpy, scipy or Pillow not installed")
class MatchSource(unittest.TestCase):
    K = 4

    def cell(self, shadow: bool):
        """A solid block; with `shadow`, a dark shadow fades out to its right; else a one-pixel black-matted rim."""
        a = np.zeros((16, 24, 4), np.uint8)
        a[4:12, 4:12] = (200, 100, 40, 255)
        if shadow:
            for i, alpha in enumerate((200, 160, 120, 80, 40, 20)):
                a[4:12, 12 + i] = (8, 8, 8, alpha)
        else:
            a[4:12, 12] = (100, 50, 20, 128)
        return a

    def hd(self, cell, light):
        """The generator's result with every half-clear pixel lightened, as it was."""
        big = cell.copy()
        big[(cell[..., 3] > 0) & (cell[..., 3] < 255), :3] = light
        return big.repeat(self.K, 0).repeat(self.K, 1)

    def drawn(self, hd):
        """What a cell adds to the screen, at the game's size: color times alpha."""
        hd = hd.astype(np.float32)
        return match.down(hd[..., :3] * hd[..., 3:4] / 255, self.K)

    def off(self, hd, src):
        own = src[..., :3].astype(np.float32) * src[..., 3:4] / 255
        return np.abs(self.drawn(hd) - own)

    def test_a_shadow_is_dark_again(self) -> None:
        src = self.cell(True)
        hd = self.hd(src, (150, 150, 150))
        out = match.match_cell(hd, src, self.K)
        self.assertGreater(float(self.off(hd, src)[6:10, 13:18].mean()), 30)
        self.assertLess(float(self.off(out, src)[6:10, 13:18].mean()), 4)

    def test_an_outline_is_as_dark_as_the_games(self) -> None:
        src = self.cell(False)
        hd = self.hd(src, (200, 100, 40))
        out = match.match_cell(hd, src, self.K)
        self.assertLess(float(self.off(out, src)[6:10, 12].mean()), 0.4 * float(self.off(hd, src)[6:10, 12].mean()))
        shape = np.abs(match.down(out[..., 3:4].astype(float), self.K) - match.down(hd[..., 3:4].astype(float), self.K))
        self.assertLess(float(shape.max()), 8, "its shape stays, but for a faint fade at the rim")

    def test_a_cell_with_no_half_clear_pixel_is_left_alone(self) -> None:
        src = self.cell(False)
        src[4:12, 12] = 0
        hd = self.hd(src, 0)
        self.assertIs(match.match_cell(hd, src, self.K), hd)

    def test_the_gutter_repeats_the_new_edge(self) -> None:
        src = self.cell(True)[:, :16]                     # the shadow runs to the cell's edge
        k, g = self.K, 2
        tex = np.pad(self.hd(src, (150, 150, 150)), ((g, g), (g, g), (0, 0)), mode="edge")
        out = match.match_picture(tex, src, dict(scale=k, gutter=g, cell_w=16, cell_h=16, rows=1, cols=1))
        self.assertEqual(out.shape, tex.shape)
        self.assertTrue((out[:, -g:] == out[:, -g - 1:-g]).all())
        self.assertFalse((out == tex).all())

    def test_only_that_files_hash_changes_in_the_listing(self) -> None:
        text = json.dumps({"pictures": [{"file": "a.png", "png_sha256": "1" * 64}, {"file": "b.png", "png_sha256": "1" * 64}]})
        new = json.loads(match.relist(text, "b.png", "1" * 64, "2" * 64))["pictures"]
        self.assertEqual([e["png_sha256"] for e in new], ["1" * 64, "2" * 64])


if __name__ == "__main__":
    unittest.main()