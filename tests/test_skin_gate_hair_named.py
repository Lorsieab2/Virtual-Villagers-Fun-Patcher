"""scripts/skin_gate_hair_named_2026_12_08.py: the hair the owner found toned as skin is out of the marks.

The owner, 2026-12-07/08: VV2 women's old heads rows 23-27 (a dark block in the hair of a back view, the top of a
head), VV3 women's old heads row 26 frame 1, VV4 BigHeads10 row 28 frame 5 and VV5 BigHeads10 row 24 frame 3 had pale
hair toned like skin; review 2026-12-08: VV1 men's heads row 0 had its temple hair marked.  The shipped marks (one pass of the script) leave that hair out, in every tone layer, and keep
the face.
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
    import skin_gate_hair_named_2026_12_08  # noqa: F401  (the script imports cleanly)
    HAVE = True
except ImportError:          # numpy, scipy or Pillow missing
    HAVE = False

MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"
# (game, sheet, row, frame, cell width, cell height): hair pixels (y, x in the cell) and face pixels
HAIR = [
    (2, "female_heads_old", 27, 3, 40, 65, [(16, 22), (20, 26), (23, 26)], [(24, 16)]),   # the block, a back view
    (2, "female_heads_old", 27, 0, 40, 65, [(17, 16), (19, 17), (21, 19)], [(24, 24)]),
    (2, "female_heads_old", 23, 5, 40, 65, [(13, 16), (15, 24)], [(20, 27)]),               # the top of the head
    (3, "female_heads_old", 26, 1, 40, 65, [(10, 22), (14, 22), (18, 17)], [(23, 23)]),
    (4, "BigHeads10", 28, 5, 80, 100, [(17, 49), (20, 49), (21, 48)], [(51, 34)]),
    (5, "BigHeads10", 24, 3, 80, 100, [(37, 31), (51, 31)], [(48, 47)]),
    # VV1 men's heads row 0: hair over the forehead and the temples (scripts/skin_gate_temple_hair_2026_12_08.py)
    (1, "male_heads", 0, 5, 40, 65, [(7, 15), (8, 17), (6, 25)], [(18, 20), (17, 19)]),
]


@unittest.skipUnless(HAVE, "numpy/scipy/Pillow missing")
class Marks(unittest.TestCase):
    def test_the_hair_is_out_and_the_face_is_in(self):
        for game, stem, row, frame, cw, ch, hair, face in HAIR:
            m = np.array(Image.open(MARKS / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0
            with self.subTest(game=game, sheet=stem, row=row, frame=frame):
                self.assertFalse(any(m[row * ch + y, frame * cw + x] for y, x in hair))
                self.assertTrue(all(m[row * ch + y, frame * cw + x] for y, x in face))

    def test_every_tone_layer_follows_the_mask(self):
        for game, stem, row, frame, cw, ch, hair, _face in HAIR:
            for tone in range(1, 11):
                path = MARKS / f"vv{game}" / stem / f"skin_{tone:02d}.png"
                if not path.is_file():
                    continue
                layer = np.array(Image.open(path).convert("RGBA"))[..., 3]
                with self.subTest(game=game, sheet=stem, tone=tone):
                    self.assertFalse(any(layer[row * ch + y, frame * cw + x] for y, x in hair))


if __name__ == "__main__":
    unittest.main()
