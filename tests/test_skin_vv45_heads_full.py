"""scripts/skin_vv45_heads_full.py: on the VV4/VV5 heads every skin pixel is whole skin in every tone, and no eye
white is toned.  The owner, 2026-12-04: "Heads still ahve lots of bright pixels"; eye whites are never toned."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

try:
    import numpy as np
    import skin_vv45_heads_full as F  # (it needs numpy, scipy and Pillow)
    import skin_gate_highlights_2026_12_10 as H
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"
IMAGES = ROOT / "research" / "game-images"

# The only exception to whole skin.  The owner, 2026-12-08: "sure A" -- bald crowns on tones 6-10 may tone at
# partial strength so they read as dark-brown skin with a highlight (scripts/skin_gate_scalp_2026_12_08.py,
# CROWN_SHARE).  (game, sheet, row, frame): "y:x0-x1,x2 ..." in the frame's own cell; tones 6-10 only.
CROWNS = {
    ("vv4", "BigHeads10", 11, 0): "21:45-47 22:40-50 23:39-50 24:39-50 25:45",
    ("vv4", "BigHeads10", 11, 1): "21:42-50 22:40-52 23:40-53 24:42-48",
    ("vv4", "BigHeads10", 11, 2): "20:38-47 21:36-50 22:35-49 23:40-46",
    ("vv4", "BigHeads10", 13, 0): "16:40-51 17:37-51 18:34-47 19:34-42 20:34-36",
    ("vv4", "BigHeads10", 13, 1): "18:37-48 19:35-50 20:34-50 21:37-40",
    ("vv4", "BigHeads10", 13, 2): "16:39-46 17:38-50 18:38-53 19:41,43-52 20:47",
    ("vv4", "male_heads10", 13, 0): "8:17-21 9:16-19 10:15",
    ("vv4", "male_heads10", 13, 1): "8:18-19 9:16-20",
    ("vv4", "male_heads10", 13, 2): "8:23-25 9:24-28",
    ("vv4", "male_heads10", 13, 3): "8:23-24 9:23-26 10:25-27",
    ("vv4", "male_heads10", 13, 4): "7:19-24 8:17-20 9:17-18",
    ("vv4", "male_heads10", 13, 6): "8:19-21 9:18-20",
}
CROWN_TONES = range(6, 11)


def crown_pixels(game, stem, shape):
    """The sheet's excepted crown pixels, as a mask of `shape`."""
    out = np.zeros(shape, bool)
    cw, ch = (80, 100) if stem.startswith("BigHeads") else (40, 65)
    for (g, s, row, frame), spans in CROWNS.items():
        if (g, s) != (game, stem):
            continue
        for part in spans.split():
            y, xs = part.split(":")
            for run in xs.split(","):
                a, _, b = run.partition("-")
                out[row * ch + int(y), frame * cw + int(a):frame * cw + int(b or a) + 1] = True
    return out


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class WholeSkin(unittest.TestCase):
    def test_every_tone_follows_the_mask_whole(self):
        for game in F.TITLES:
            for stem in F.SHEETS:
                folder = MARKS / game / stem
                mask = F.alpha_of(folder / "mask.png") > 0
                first = F.alpha_of(folder / "skin_01.png")
                crown = crown_pixels(game, stem, mask.shape)
                for tone in range(1, F.TONES + 1):
                    layer = F.alpha_of(folder / f"skin_{tone:02d}.png")
                    self.assertFalse((layer[~mask] > 0).any(), f"{game} {stem} skin_{tone:02d} outside the mask")
                    free = crown if tone in CROWN_TONES else np.zeros_like(crown)
                    self.assertTrue((layer[~free] == first[~free]).all(),
                                    f"{game} {stem}: skin_{tone:02d} differs from skin_01")
                    if free.any():          # the crowns: still skin, at partial strength
                        self.assertTrue(((layer[free] > 0) & (layer[free] < 255)).all(),
                                        f"{game} {stem}: skin_{tone:02d} crown not partial")

    def test_the_crowns_are_whole_on_the_light_tones(self):
        for (game, stem, _row, _frame) in CROWNS:
            crown = crown_pixels(game, stem, F.alpha_of(MARKS / game / stem / "mask.png").shape)
            for tone in range(1, CROWN_TONES.start):
                layer = F.alpha_of(MARKS / game / stem / f"skin_{tone:02d}.png")
                self.assertTrue((layer[crown] == 255).all(), f"{game} {stem}: skin_{tone:02d} crown not whole")

    def test_an_eye_white_is_found_and_a_highlight_is_not(self):
        a = np.zeros((65, 40, 4), np.uint8)
        a[10:40, 5:35] = (236, 180, 120, 255)          # the face
        a[18:21, 12:16] = (250, 250, 248, 255)         # an eye's white
        a[19, 13:15] = (10, 10, 10, 255)               # its pupil
        a[30, 20] = (252, 250, 246, 255)               # a highlight, away from any eye
        eyes = F.eye_whites(F.S.lab(a), a[..., 3] > 0)
        self.assertTrue(eyes[18, 12:16].all() and eyes[20, 12:16].all())
        self.assertFalse(eyes[30, 20], "a highlight was taken for an eye white")


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class NoEyeWhiteIsToned(unittest.TestCase):
    def test_no_vv4_vv5_head_mark_has_an_eye_white(self):
        # The owner's forehead pixels (2026-12-10: "the eye whites are already correct so the rest of the light pixels
        # are skin"; scripts/skin_gate_highlights_2026_12_10.py FOREHEADS) are skin, whatever this rule reads them as;
        # so are the light pixels beside an eye made skin so each eye's white is neat (the owner, 2026-12-10: "the
        # right eye is not a neat circle like the left one. and the smeared eye too."; scripts/
        # skin_gate_eyes_vv45_2026_12_10.py SMEARS) and the pale patches on two male faces (the owner, 2026-12-10:
        # "why do these two heads have giant white patches on them"; scripts/skin_gate_highlights_left_2026_12_10.py),
        # and the light pixels by the eyes and on a forehead re-toned on 2026-12-13 (the same rules; scripts/
        # skin_gate_retone_2026_12_13.py: the top of VV5 BigHeads00 row 23 frame 3's forehead spot touches dark hair).
        import skin_gate_eyes_vv45_2026_12_10 as V
        import skin_gate_highlights_left_2026_12_10 as P
        import skin_gate_highlights_sweep_2026_12_10 as W   # the light face pixels swept the same day
        import skin_gate_retone_2026_12_13 as R
        for game in F.TITLES:
            for stem in F.SHEETS:
                a = F.stock(IMAGES, game, stem)
                big = stem.startswith("BigHeads")
                eyes = F.eye_whites(F.S.lab(a), a[..., 3] > 0, F.BIG_PUPIL_MAX if big else F.PUPIL_MAX)
                mask = F.alpha_of(MARKS / game / stem / "mask.png") > 0
                mask &= ~H.L.pixels(H.FOREHEADS, game, stem, mask.shape)
                mask &= ~V.L.pixels(V.SMEARS, game, stem, mask.shape)
                mask &= ~P.pixels(game, stem, mask.shape)
                mask &= ~W.pixels(game, stem, mask.shape)
                mask &= ~R.pixels(game, stem, mask.shape)
                with self.subTest(sheet=f"{game} {stem}"):
                    self.assertFalse((eyes & mask).any(), f"{game} {stem}: {int((eyes & mask).sum())} eye whites toned")


if __name__ == "__main__":
    unittest.main()
