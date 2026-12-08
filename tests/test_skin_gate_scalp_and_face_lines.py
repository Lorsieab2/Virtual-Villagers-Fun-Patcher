"""scripts/skin_gate_scalp_2026_12_08.py and skin_gate_face_lines_2026_12_08.py: the 12-08 Ebony review is fixed in
the shipped marks.

VV4's balding man (BigHeads10 row 11 frame 1): the pale crown is skin, whole on tones 1-5 and at the owner's partial
strength on tones 6-10 (2026-12-08, "sure A"), and the hair shadow under it and between the bangs is out.  VV5's
gray-haired man (BigHeads10 row 3 frame 2): the yellow-green crow's-feet lines beside his eyes are in.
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
    import skin_gate_scalp_2026_12_08 as S
    import skin_gate_face_lines_2026_12_08 as F  # noqa: F401
    HAVE = True
except ImportError:          # numpy, scipy or Pillow missing
    HAVE = False

MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"
LEAVES = ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, 11)]
CROWN = [(21, 44), (22, 45), (23, 45)]
SHADOW = [(25, 41), (25, 44), (28, 41), (28, 42), (29, 41), (30, 41)]
LINES = [(45, 31), (46, 31), (46, 47), (47, 48), (46, 28)]


def alpha(game, stem, leaf):
    return np.array(Image.open(MARKS / f"vv{game}" / stem / leaf).convert("RGBA"))[..., 3]


@unittest.skipUnless(HAVE, "numpy/scipy/Pillow missing")
class Marks(unittest.TestCase):
    def test_the_crown_is_skin_and_the_hair_shadow_is_hair(self):
        y0, x0 = 11 * 100, 1 * 80
        for leaf in LEAVES:
            a = alpha(4, "BigHeads10", leaf)
            with self.subTest(leaf=leaf):
                want = S.CROWN_SHARE.get(leaf, 255)
                self.assertTrue(all(a[y0 + y, x0 + x] == want for y, x in CROWN))
                self.assertTrue(all(a[y0 + y, x0 + x] == 0 for y, x in SHADOW))

    def test_the_crown_shares_are_pinned(self):
        self.assertEqual(S.CROWN_SHARE, {"skin_06.png": 235, "skin_07.png": 220, "skin_08.png": 205,
                                         "skin_09.png": 190, "skin_10.png": 180})

    def test_the_crowns_are_only_the_owners_list(self):
        self.assertEqual(S.CROWN, [(4, "BigHeads10", 11, (0, 1, 2)), (4, "BigHeads10", 13, (0, 1, 2)),
                                   (4, "male_heads10", 13, None)])

    def test_the_heads_are_listed_once(self):
        self.assertEqual(len(S.SHADE), len(set(c[:3] for c in S.SHADE)))
        self.assertTrue(all(c in S.SHADE for c in S.CROWN))

    def test_the_crows_feet_are_skin(self):
        y0, x0 = 3 * 100, 2 * 80
        for leaf in LEAVES:
            a = alpha(5, "BigHeads10", leaf)
            with self.subTest(leaf=leaf):
                self.assertTrue(all(a[y0 + y, x0 + x] > 0 for y, x in LINES))


if __name__ == "__main__":
    unittest.main()
