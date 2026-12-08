"""scripts/skin_gate_brows_2026_12_08.py: a brow is never skin.

The owner's rule (the face mask keeps only eyes, brows, lips and hair untoned).  The marks had gray, brown and olive
brows in them over the eyes of VV4/VV5 heads and BigHeads; the shipped marks (one pass of the script) leave the brows
out in every tone layer and keep the face.  The lash line (touching the eye white's top) stays: the 12-07 contrast rule.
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
    import skin_gate_brows_2026_12_08 as B
    HAVE = True
except ImportError:          # numpy, scipy or Pillow missing
    HAVE = False

MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"
# (game, sheet, row, frame, cell width, cell height): brow pixels (y, x in the cell) and face pixels
BROWS = [
    (5, "BigHeads10", 3, 2, 80, 100, [(31, 31), (33, 31), (34, 39), (35, 35)], [(55, 40), (50, 45)]),
    (4, "BigHeads10", 11, 1, 80, 100, [(34, 35), (36, 51), (37, 42), (38, 37)], [(55, 40), (50, 45)]),
    (5, "BigHeads00", 0, 0, 80, 100, [(31, 48), (33, 44), (34, 51), (35, 38)], [(55, 40), (50, 45)]),
]


@unittest.skipUnless(HAVE, "numpy/scipy/Pillow missing")
class Marks(unittest.TestCase):
    def test_the_brows_are_out_and_the_face_is_in(self):
        for game, stem, row, frame, cw, ch, brow, face in BROWS:
            m = np.array(Image.open(MARKS / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0
            with self.subTest(game=game, sheet=stem, row=row, frame=frame):
                self.assertFalse(any(m[row * ch + y, frame * cw + x] for y, x in brow))
                self.assertTrue(all(m[row * ch + y, frame * cw + x] for y, x in face))

    def test_every_tone_layer_follows_the_mask(self):
        for game, stem, row, frame, cw, ch, brow, _face in BROWS:
            for tone in range(1, 11):
                layer = np.array(Image.open(MARKS / f"vv{game}" / stem / f"skin_{tone:02d}.png").convert("RGBA"))[..., 3]
                with self.subTest(game=game, sheet=stem, tone=tone):
                    self.assertFalse(any(layer[row * ch + y, frame * cw + x] for y, x in brow))

    def test_the_lash_line_stays(self):
        # a dark piece touching an eye white's top is the lash line, kept; one with a skin row between is a brow
        a = np.zeros((65, 40, 4), np.uint8)
        a[5:45, 5:35] = (236, 180, 120, 255)            # the face
        a[18:22, 10:16] = (250, 250, 248, 255)          # an eye's white
        a[19:21, 12:14] = (10, 10, 30, 255)             # its pupil
        a[17, 10:16] = (90, 60, 40, 255)                # the lash line, on the white's top
        a[13, 9:17] = (90, 60, 40, 255)                 # a brow, three skin rows over it
        m = a[..., 3] > 0
        m[18:22, 10:16] = False
        lc = B.E.S.lab(a)
        out = B.brows(lc, a[..., 3] > 0, m, False)
        if not B.SA.eye_whites(lc, a[..., 3] > 0, False).any():
            self.skipTest("the synthetic eye is not an eye to skin_anatomy")
        self.assertTrue(out[13, 9:17].all())
        self.assertFalse(out[17].any())


if __name__ == "__main__":
    unittest.main()
