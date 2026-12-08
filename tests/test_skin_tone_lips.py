"""src/vv_skin_tone_art.py: on every tone the lips stand off the cheek at least as far as on the game's own art.

The owner, 2026-12-08: "Make sure the lips in porcelain are visible like the base skin tone!!! Across all skin
tones!!!"  On the owner's five rows (one per game), every frame whose lips art.lip_pixels finds: on each of the ten
tones the lips' mean OKLab distance from the cheek around them (the marked skin within two pixels) is at least the
art's, and on the light tones (Porcelain, Fair) the lips are darker than that cheek, as on the art.

Needs the games' pictures in research/game-images (never committed).
"""
from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_skin_tone_art as art  # noqa: E402
import vv_skin_tones as tones  # noqa: E402

IMAGES = ROOT / "research" / "game-images"
TITLES = {1: "A New Home", 2: "The Lost Children", 3: "The Secret City", 4: "The Tree of Life", 5: "New Believers"}
# (game, sheet, row): the owner's five rows
ROWS = [(5, "female_heads00", 9), (4, "female_heads00", 12), (1, "male_heads", 0), (3, "male_heads", 6),
        (2, "female_heads", 2)]
KEEP = 0.97             # of the art's distance (8-bit rounding)
KEEP_DARK = 0.93        # Dark and Ebony (lightness under 0.35): sRGB has little room for a red there
# rows whose mouth is drawn in the skin's own shading (marked, a feature: test_skin_tone_feature_contrast.py), no lips
DRAWN_IN_SKIN = {(3, "male_heads", 6)}


def _band(game, stem, row):
    sheet = art.read_rgba(IMAGES / f"Virtual Villagers - {TITLES[game]}" / "Images" / f"{stem}.png")
    layer = art.read_rgba(art.OWNER_EDITS / f"vv{game}" / stem / "mask.png")
    w, _h, px = sheet
    ch = art.spec_named(game, f"{stem}.png")["cell"][1]
    band = slice(row * ch * w, (row + 1) * ch * w)
    own = px[band]
    return own, art.painted_mask(layer[2][band], own), ch, w


def _distance(px, lips, cheek):
    middle = [art._median([art._oklab(px[i][:3])[k] for i in cheek]) for k in range(3)]   # as recolour measures it
    return sum(math.dist(art._oklab(px[i][:3]), middle) for i in lips) / len(lips), middle[0]


@unittest.skipUnless(IMAGES.is_dir(), "the games' pictures are not in research/game-images")
class PinnedLips(unittest.TestCase):
    def test_the_lips_stand_off_the_cheek_on_every_tone(self):
        seen = 0
        for game, stem, row in ROWS:
            own, mask, ch, w = _band(game, stem, row)
            heads = [h for h in art._heads(sorted(mask), w) if len(h) >= art.HEAD_MIN]
            found = []
            for head in heads:
                for piece in art._pieces(set(art.lip_pixels(own, w, head, mask)), w):
                    lips = sorted(piece)
                    cheek = {j for i in lips for dy in range(-2, 3) for dx in range(-2, 3)
                             for j in [i + dy * w + dx] if j in mask and j not in piece}
                    if len(lips) >= 2 and len(cheek) >= 3:
                        found.append((lips, cheek))
            if (game, stem, row) in DRAWN_IN_SKIN:
                self.assertEqual(found, [], (game, stem, row))
                continue
            self.assertTrue(found, (game, stem, row))
            for name, _hex, L, *_ in tones.TONE_TABLE:
                made = art.recolour((w, ch, own), mask, next(t for t in tones.TONE_TABLE if t[0] == name), ch,
                                    lips=True)
                for lips, cheek in found:
                    with self.subTest(game=game, sheet=stem, row=row, frame=lips[0] % w // 40, tone=name):
                        before, _ = _distance(own, lips, cheek)
                        after, cheek_L = _distance(made, lips, cheek)
                        self.assertGreaterEqual(after, (KEEP if L >= 0.35 else KEEP_DARK) * before)
                        lip_L = sum(art.lightness(*made[i][:3]) for i in lips) / len(lips)
                        if L >= 0.8:
                            self.assertLess(lip_L, cheek_L)          # Porcelain, Fair: darker, as on the art
                        if L < 0.45:
                            self.assertGreater(lip_L, cheek_L)       # Deep brown to Ebony: a lighter red
                        seen += 1
        self.assertGreater(seen, 0)


if __name__ == "__main__":
    unittest.main()
