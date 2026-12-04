"""Every tone layer of a shipped sheet covers exactly the pixels of its mask.png.

The owner, 2026-12-04: "Use the newest masks for everything even picture studio".  Picture Studio's Toner and the
patch's tone sheets read edits/<sheet>/skin_NN.png before mask.png, so a layer wider or narrower than the mask would
draw old skin.  For every sheet of VV1, VV2 and VV3 (fixed from the owner's descriptions,
docs/skin-tones/fixing-masks-from-descriptions.md), the toned pixels (alpha above 0) of each skin_NN.png are the
mask's.  VV4 and VV5 come in their own change.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
EDITS = ROOT / "assets" / "skin_tones" / "owner_edits"
GAMES = ("vv1", "vv2", "vv3")


def toned(path: Path) -> Image.Image:
    """1 where the picture has any alpha, 0 elsewhere."""
    return Image.open(path).convert("RGBA").getchannel("A").point(lambda v: 255 if v else 0)


class LayersFollowMask(unittest.TestCase):
    def test_every_layer_matches_its_mask(self) -> None:
        checked = 0
        for game in GAMES:
            folder = EDITS / game
            if not folder.is_dir():
                continue
            for sheet in sorted(p for p in folder.iterdir() if p.is_dir()):
                mask = sheet / "mask.png"
                if not mask.is_file():
                    continue
                want = toned(mask)
                for layer in sorted(sheet.glob("skin_*.png")):
                    with self.subTest(game=game, sheet=sheet.name, layer=layer.name):
                        got = toned(layer)
                        self.assertEqual(got.size, want.size)
                        diff = ImageChops.difference(got, want)
                        wider = ImageChops.multiply(diff, got).getbbox()
                        narrower = ImageChops.multiply(diff, want).getbbox()
                        self.assertIsNone(wider, f"{game}/{sheet.name}/{layer.name} has skin outside mask.png")
                        self.assertIsNone(narrower, f"{game}/{sheet.name}/{layer.name} lacks skin mask.png has")
                    checked += 1
        if any((EDITS / g).is_dir() for g in GAMES):
            self.assertGreater(checked, 0)


if __name__ == "__main__":
    unittest.main()
