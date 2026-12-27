"""scripts/skin_gate_forehead_2026_12_08.py: no light pixel is left between the hair's edge and the eyes.

The owner, 2026-12-08, of the Ebony and Porcelain renders of VV1 men's heads row 5 and VV4 women's heads00 row 12:
"Theres still light pixels in the hairline."  The shipped marks must leave nothing the forehead rule would still put
in, on those rows and on a head row of every game (BigHeads too), and the owner's pixels are marked.  The synthetic
tests always run; the shipped ones need the games' pictures in research/game-images (never committed).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

try:
    import numpy as np
    from PIL import Image
    import skin_gate_forehead_2026_12_08 as F
    HAVE = True
except ImportError:          # numpy, scipy or Pillow missing
    HAVE = False

IMAGES = ROOT / "research" / "game-images"
MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"
# (game, sheet, row): the owner's two rows and a head row of every game
ROWS = [(1, "male_heads", 5), (4, "female_heads00", 12), (2, "male_heads", 9), (3, "female_heads", 9),
        (4, "BigHeads00", 9), (5, "female_heads00", 9), (5, "BigHeads00", 22), (4, "female_heads10", 26)]
# Hair, checked by eye: pixels the forehead rule would put in only because a light spot (2026-12-11) added a skin
# color near the hair's own; they sit in the hair's shape (skin_pixel_classifier.hair_of), and the owner's rule is
# hair first ("Look at the hair color first and note its shape").  (game, sheet, row, frame): {(y, x) in the cell}
HAIR = {(4, "female_heads10", 26, 2): {(18, 20)}}


def mark(game, stem):
    return np.array(Image.open(MARKS / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "numpy/scipy/Pillow or research/game-images missing")
class Shipped(unittest.TestCase):
    def setUp(self):
        F.E.S.IMAGES = IMAGES

    def test_nothing_light_is_left_at_the_hairline(self):
        for game, stem, row in ROWS:
            with self.subTest(game=game, sheet=stem, row=row):
                a = F.E.stock(game, stem)
                op = a[..., 3] > 0
                m = mark(game, stem) & op
                cw, ch = F.E.art.spec_named(game, f"{stem}.png")["cell"]
                lc = F.E.S.lab(a)
                # an eye's white (what the release tests take for one) is never put in: the script's own guard
                whites = F.release_eye_whites(game, stem, a)
                left = 0
                for x in range(0, a.shape[1] - cw + 1, cw):
                    if (game, stem, row, x // cw) in F.E.SKIP:
                        continue
                    s = (slice(row * ch, row * ch + ch), slice(x, x + cw))
                    found = F.forehead(lc[s], op[s], m[s], cw >= 80) & ~whites[s]
                    for y, xx in HAIR.get((game, stem, row, x // cw), ()):
                        found[y, xx] = False
                    left += int(found.sum())
                self.assertEqual(left, 0)

    def test_the_owners_band_is_marked(self):
        # VV1 men's heads row 5 frame 1: the light band under the bangs, over the eye (y 335-337)
        m = mark(1, "male_heads")
        self.assertTrue(all(m[y, x] for y, x in [(336, 63), (336, 64), (337, 60)]))
        # VV4 women's heads00 row 12: the cream specks over the eye, frames 4 and 5 (frame 4 y 17 x 23, frame 5
        # y 15 x 24), lighter than the frame's middle skin
        m = mark(4, "female_heads00")
        self.assertTrue(all(m[y, x] for y, x in [(12 * 65 + 17, 4 * 40 + 23), (12 * 65 + 15, 5 * 40 + 24)]))
        # and the yellow-green speck of frame 4 (y 16 x 25), a little darker than the forehead rule takes but lighter
        # than every unmarked pixel round it (the owner's coordinator, 2026-12-08: "take it")
        self.assertTrue(m[12 * 65 + 16, 4 * 40 + 25])
    def test_white_and_blond_hair_stay_out(self):
        # VV4 old men's heads10 row 25 (white hair) and VV3 women's heads row 28 (blond bangs): the hair over the
        # forehead is not marked
        m = mark(4, "male_heads10")
        self.assertFalse(any(m[25 * 65 + y, f * 40 + x] for f, y, x in [(0, 13, 17), (0, 13, 18), (2, 18, 24),
                                                                         (4, 16, 21), (5, 20, 19)]))
        m = mark(3, "female_heads")
        self.assertFalse(any(m[28 * 65 + y, f * 40 + x] for f, y, x in [(0, 15, 25), (0, 17, 25), (2, 15, 20),
                                                                         (1, 18, 21)]))


if __name__ == "__main__":
    unittest.main()
