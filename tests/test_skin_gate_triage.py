"""scripts/skin_gate_triage_2026_12_08.py: the release gate's real items are fixed in the shipped marks.

VV2 men's old heads row 12 had a gray-brown hair patch on the side of the head toned as skin; VV2 women's old heads
row 26 frames 2 and 3 had lost the lower face to the 12-08 hair pass; VV5 BigHeads had brow ends and hair strands
in the mark.  Every tone layer follows the mask.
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
    import skin_gate_triage_2026_12_08 as T
    HAVE = True
except ImportError:          # numpy, scipy or Pillow missing
    HAVE = False

MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"
# (game, sheet, row, frame, cell width, cell height): pixels out of the mark, pixels in it
CELLS = [
    (2, "male_heads_old", 12, 0, 40, 65, [(20, 18), (22, 16), (24, 19)], [(25, 25), (24, 27)]),   # the hair patch
    (2, "female_heads_old", 26, 3, 40, 65, [], [(23, 20), (25, 19)]),                                # the face back
    (2, "female_heads_old", 26, 2, 40, 65, [], [(22, 26)]),
    (5, "BigHeads10", 24, 5, 80, 100, [(34, 43), (43, 23), (51, 48)], [(55, 40)]),                     # hair strands
    (5, "BigHeads00", 28, 3, 80, 100, [(37, 44), (38, 51)], [(55, 40)]),
]


@unittest.skipUnless(HAVE, "numpy/scipy/Pillow missing")
class Marks(unittest.TestCase):
    def test_the_real_items_are_fixed(self):
        for game, stem, row, frame, cw, ch, out, inn in CELLS:
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]:
                path = MARKS / f"vv{game}" / stem / leaf
                if not path.is_file():
                    continue
                m = np.array(Image.open(path).convert("RGBA"))[..., 3] > 0
                with self.subTest(game=game, sheet=stem, row=row, frame=frame, leaf=leaf):
                    self.assertFalse(any(m[row * ch + y, frame * cw + x] for y, x in out))
                    self.assertTrue(all(m[row * ch + y, frame * cw + x] for y, x in inn))

    def test_the_lists_are_in_cells(self):
        for (game, stem, row, col), px in list(T.OUT.items()) + list(T.BACK.items()):
            cw, ch = (80, 100) if stem.startswith("Big") else (40, 65)
            with self.subTest(game=game, sheet=stem, row=row, frame=col):
                self.assertTrue(all(0 <= y < ch and 0 <= x < cw for y, x in px))


if __name__ == "__main__":
    unittest.main()
