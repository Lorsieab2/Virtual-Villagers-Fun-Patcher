"""scripts/skin_pixel_classifier.py: no feature is a function of the current marks.

The labels come from the marks (marked = skin).  A feature that changes when a pixel is marked or unmarked lets the
model learn "unmarked = not skin" and propose nothing (the VF chat found it: "to_skin" and "in_hair_shape", VF1 97%
held-out accuracy and 0 adds of 197k candidates).  Here a synthetic head (a face, hair round it, two eyes, a light
cheek spot) is featurized with a mark, then with pixels inside the face marked and unmarked (the face's hull kept the
same): every feature of every pixel must stay the same.  No game pictures are needed.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

try:
    import numpy as np
    import scipy  # noqa: F401
    import skimage  # noqa: F401
    import skin_pixel_classifier as K
    HAVE = True
except ImportError:  # pragma: no cover
    HAVE = False


def head():
    """A 40 x 65 head: tan face disk, dark-brown hair round it, two eyes, a light orange cheek spot."""
    h, w = 65, 40
    gy, gx = np.mgrid[0:h, 0:w]
    rgba = np.zeros((h, w, 4), np.uint8)
    face = (gy - 30) ** 2 / 14 ** 2 + (gx - 20) ** 2 / 11 ** 2 <= 1
    hair = ((gy - 26) ** 2 / 19 ** 2 + (gx - 20) ** 2 / 16 ** 2 <= 1) & ~face & (gy < 40)
    rgba[face] = (232, 186, 150, 255)
    rgba[hair] = (70, 40, 20, 255)
    for x in (15, 25):                               # eyes: white with a dark pupil
        rgba[27, x - 1:x + 2] = (250, 250, 250, 255)
        rgba[27, x] = (20, 20, 30, 255)
    rgba[34:36, 12:14] = (250, 200, 120, 255)        # a light orange cheek spot
    skin = face.copy()
    skin[27, 13:28] = False
    skin[34:36, 12:14] = False
    return rgba, skin


@unittest.skipUnless(HAVE, "numpy, scipy, scikit-image or the classifier is missing")
class NoFeatureComesFromTheMarks(unittest.TestCase):
    def test_marking_pixels_inside_the_face_changes_no_feature(self):
        rgba, skin = head()
        base, _, _ = K.features(rgba, skin)
        hull = K.face_hull(skin)
        # unmark interior skin and mark the light spot: the face's outline (its hull) stays the same
        other = skin.copy()
        other[30:33, 18:23] = False
        other[34:36, 12:14] = True
        other[27, 15] = True
        self.assertTrue((K.face_hull(other) == hull).all())
        moved, _, _ = K.features(rgba, other)
        for i, name in enumerate(K.FEATURES):
            with self.subTest(feature=name):
                self.assertTrue(np.allclose(base[..., i], moved[..., i]), f"{name} follows the marks")

    def test_no_feature_is_named_for_the_marks_or_the_hair_shape(self):
        for name in ("to_skin", "in_hair_shape", "marked", "skin"):
            self.assertNotIn(name, K.FEATURES)

    def test_the_hair_shape_is_returned_for_the_gate(self):
        rgba, skin = head()
        _, mass, shape = K.features(rgba, skin)
        self.assertTrue(mass.any())
        self.assertTrue((shape >= mass).all())
        self.assertFalse(shape[34:36, 12:14].any(), "the cheek spot is not hair")


if __name__ == "__main__":
    unittest.main()
