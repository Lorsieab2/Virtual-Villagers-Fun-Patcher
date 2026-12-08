"""scripts/skin_gate_cheeks_highlights_2026_12_07.py: a blush dot at the cheek's edge and white highlights on the face
are skin; a mouth, an eye white, a headband and hair are not.

The owner, 2026-12-04: only eyes, brows, lips and hair stay untoned; cheeks and highlights are skin.  2026-12-07, of VV5
women's heads00 row 9's blush dots and VV3 men's heads row 6's white highlights in Ebony: "Fix both".  Small made-up
heads stand in for the game art; the shipped marks are pinned on the pixels the fix put in and on the lips, eye whites
and headband it left out.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"

try:
    import numpy as np
    from PIL import Image
    import skin_gate_cheeks_highlights_2026_12_07 as CH  # (it needs numpy, scipy and Pillow)
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

SKIN = (250, 225, 180)
OUTLINE = (60, 30, 10)
BLUSH = (255, 140, 103)     # the girl's pink dot
LIP = (233, 77, 66)         # a mouth's red
WHITE = (255, 255, 255)
IRIS = (40, 40, 200)
BAND = (240, 10, 10)


def mark(game, stem):
    return np.array(Image.open(MARKS / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class Blush(unittest.TestCase):
    def head(self):
        """A side view: skin from x 6 to 29, an outline at x 30, clear beyond."""
        a = np.zeros((65, 40, 4), np.uint8)
        a[10:30, 6:30] = SKIN + (255,)
        a[10:30, 30] = OUTLINE + (255,)
        a[24:26, 28:30] = BLUSH + (255,)          # low, at the front edge: the blush
        a[26, 16:18] = LIP + (255,)               # skin all round it: a mouth
        a[13, 27:29] = BLUSH + (255,)             # high, by the eye: not the girl's dot
        op = a[..., 3] > 0
        m = op & (a[..., :3] == SKIN).all(-1)
        return CH.blush(CH.E.S.lab(a), op, m), op

    def test_the_dot_at_the_cheek_edge_is_skin(self):
        t, _ = self.head()
        self.assertTrue(t[24:26, 28:30].all())

    def test_a_mouth_and_a_dot_by_the_eye_stay(self):
        t, _ = self.head()
        self.assertFalse(t[26, 16:18].any(), "a mouth is never toned")
        self.assertFalse(t[13, 27:29].any())
        self.assertEqual(int(t.sum()), 4)


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class Highlights(unittest.TestCase):
    def head(self):
        a = np.zeros((65, 40, 4), np.uint8)
        a[8:32, 8:32] = SKIN + (255,)
        a[8:11, 8:32] = BAND + (255,)             # the headband
        a[11, 14:20] = WHITE + (255,)             # the highlight just under it
        for x in (13, 23):                        # two eyes: a white beside a blue iris
            a[18:20, x:x + 2] = WHITE + (255,)
            a[18:20, x + 2:x + 4] = IRIS + (255,)
        a[28, 19] = WHITE + (255,)                # a speck on the chin
        op = a[..., 3] > 0
        m = op & (a[..., :3] == SKIN).all(-1)
        return CH.highlights(CH.E.S.lab(a), op, m, False)

    def test_the_highlight_and_the_speck_are_skin(self):
        t = self.head()
        self.assertTrue(t[11, 14:20].all())
        self.assertTrue(t[28, 19])

    def test_eye_whites_and_the_headband_stay(self):
        t = self.head()
        self.assertFalse(t[18:20, 13:15].any())
        self.assertFalse(t[18:20, 23:25].any())
        self.assertFalse(t[8:11].any())
        self.assertEqual(int(t.sum()), 7)


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class ShippedMarks(unittest.TestCase):
    """The owner's two heads in the shipped marks (row 9 of a 65-pixel-tall sheet starts at y 585, row 6 at 390)."""
    BLUSH = [(610, 28), (611, 66), (611, 67), (611, 92), (611, 93), (611, 133), (612, 66), (612, 93)]
    HIGH = [(401, 297), (401, 298), (402, 297), (406, 25), (406, 63), (406, 64), (406, 180), (406, 181), (406, 182),
            (406, 183), (406, 184), (406, 220), (406, 221), (406, 222), (406, 223), (406, 256), (406, 257), (406, 258),
            (406, 259), (407, 24), (407, 60), (407, 61), (407, 62), (407, 180), (407, 185), (408, 23), (408, 60),
            (408, 185), (415, 135), (416, 225), (416, 261), (417, 100), (417, 225), (417, 261), (417, 262)]
    HIGH_OLD = [(401, 297), (401, 298), (402, 297), (406, 25), (406, 220), (406, 221), (406, 222), (406, 223),
                (406, 256), (406, 257), (406, 258), (406, 259), (407, 24), (408, 23), (415, 135), (416, 225),
                (416, 261), (417, 100), (417, 225), (417, 261), (417, 262)]

    def test_the_girls_blush_is_marked(self):
        for stem in ("female_heads00", "female_heads10"):
            m = mark(5, stem)
            self.assertTrue(all(m[p] for p in self.BLUSH), stem)

    def test_the_girls_lips_are_not(self):
        m = mark(5, "female_heads00")
        for p in [(612, 223), (612, 224), (612, 225), (612, 185), (612, 186), (604, 301), (604, 302), (605, 301)]:
            self.assertFalse(m[p], p)

    def test_the_headband_mans_highlights_are_marked(self):
        self.assertTrue(all(mark(3, "male_heads")[p] for p in self.HIGH))
        self.assertTrue(all(mark(3, "male_heads_old")[p] for p in self.HIGH_OLD))

    # the pale warm specks below his eyes (lower lids, cheeks, chin), 2026-12-07 after the owner's second look in Ebony
    LOW = [(413, 182), (413, 220), (413, 221), (413, 226), (413, 261), (413, 263), (415, 186), (416, 135), (416, 187),
           (417, 226), (418, 62), (418, 63)]
    # the old man's highlight under the headband, frame 1 (eye_whites took it for an eye; it touches no iris)
    FOREHEAD_OLD = [(406, 63), (406, 64), (407, 60), (407, 61), (407, 62), (408, 60)]

    def test_the_specks_below_his_eyes_are_marked(self):
        self.assertTrue(all(mark(3, "male_heads")[p] for p in self.LOW))
        old = mark(3, "male_heads_old")
        self.assertTrue(all(old[p] for p in self.FOREHEAD_OLD + [(416, 135), (416, 187), (418, 63)]))

    def test_his_eye_white_and_headband_are_not(self):
        m = mark(3, "male_heads")
        self.assertFalse(m[410:413, 180:183].any(), "frame 4's eye white")
        self.assertFalse(m[405, 218:226].any(), "frame 5's headband")
        for p in [(411, 219), (412, 219), (411, 224), (411, 260), (416, 186)]:   # eye whites; the lips' pink
            self.assertFalse(m[p], p)


if __name__ == "__main__":
    unittest.main()
