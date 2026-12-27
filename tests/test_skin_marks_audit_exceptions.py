"""scripts/skin_marks_audit.py: the owner-approved exceptions are their own column, so the gate reads 0.

The release gate (the owner, 2026-12-05: "Check all the heads and bodies for the release") counts toned eye whites
and part shares.  Two kinds of those pixels are the owner's own decisions, and the audit counts them apart as
"owner-approved exceptions":

- near-white pixels the owner named as skin (VV2 man 5's white forehead patch, the per-cell edits of 2026-12-06;
  the VV3 headband man's pale specks and highlights, 2026-12-07 "Fix both");
- the VV4 bald crowns toned at partial strength on tones 6-10 (2026-12-08, "sure A");
- the light forehead pixels the owner made skin (2026-12-10, "the eye whites are already correct so the rest of the
  light pixels are skin"; scripts/skin_gate_highlights_2026_12_10.py, FOREHEADS), never an eye white or an odd hue;
- the light pixels beside a VV4/VV5 eye made skin so each white is a neat shape like the other eye mirrored
  (2026-12-10, "the right eye is not a neat circle like the left one. and the smeared eye too.";
  scripts/skin_gate_eyes_vv45_2026_12_10.py, SMEARS);
- the VV1-VV3 eye pixels made neat like the cleaner eye (2026-12-10, "fix this guy's eyes. the right one should be
  like the left. same for all heads"; scripts/skin_gate_eyes_vv123_2026_12_10.py, UNTONE and TONE).

Every other toned eye white or part share still counts.  Needs the games' art (it skips on CI).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
IMAGES = ROOT / "research" / "game-images"

try:
    import skin_marks_audit as M  # (it needs numpy, scipy and Pillow)
    import vv_skin_tone_art as art
    HAVE = True
except ImportError:          # pragma: no cover - the suite's optional picture tools
    HAVE = False

MARKS = ROOT / "assets" / "skin_tones" / "owner_edits"
# (game, sheet): owner-approved pixels, as the gate of 2026-12-10 found them (with the foreheads of that day, the
# VV1-VV3 neat eyes of scripts/skin_gate_eyes_vv123_2026_12_10.py and the VV4/VV5 eye smears of
# scripts/skin_gate_eyes_vv45_2026_12_10.py and the male faces' pale patches of
# scripts/skin_gate_highlights_left_2026_12_10.py, and the light face pixels of
# scripts/skin_gate_highlights_sweep_2026_12_10.py, and the light spots of
# scripts/skin_gate_light_spots_2026_12_11.py, and the re-tone of scripts/skin_gate_retone_2026_12_13.py)
APPROVED = {("vv1", "male_heads"): 59, ("vv1", "female_heads"): 73, ("vv3", "female_heads"): 98,
            ("vv2", "male_heads"): 111, ("vv2", "male_heads_old"): 84, ("vv2", "female_heads"): 92,
            ("vv2", "female_heads_old"): 74, ("vv3", "male_heads"): 173, ("vv3", "male_heads_old"): 159,
            ("vv3", "female_heads_old"): 90, ("vv4", "male_heads00"): 155, ("vv4", "male_heads10"): 251,
            ("vv4", "female_heads00"): 190, ("vv4", "female_heads10"): 230,
            ("vv4", "BigHeads00"): 181, ("vv4", "BigHeads10"): 524, ("vv5", "male_heads00"): 146,
            ("vv5", "male_heads10"): 218, ("vv5", "female_heads00"): 132, ("vv5", "female_heads10"): 172,
            ("vv5", "BigHeads00"): 259, ("vv5", "BigHeads10"): 320}


@unittest.skipUnless(HAVE, "numpy, scipy or Pillow is missing")
class CrownShares(unittest.TestCase):
    """crown_shares excepts only the painted crown pixels, and only while every tone layer is there."""

    SHAPE, CELL = (1950, 320), (40, 65)      # VV4 male_heads10

    def _write(self, folder, extra):
        import numpy as np
        import skin_gate_scalp_2026_12_08 as C
        from PIL import Image
        crown = C.crown_pixels("vv4", "male_heads10", self.SHAPE, self.CELL)
        alpha = np.full(self.SHAPE, 255, np.uint8)
        for tone in range(1, 11):
            leaf = f"skin_{tone:02d}.png"
            layer = np.full(self.SHAPE, 255, np.uint8)
            share = C.CROWN_SHARE.get(leaf)
            if share is not None:
                layer[crown | extra] = share     # the crown's profile, and on `extra` too
            Image.fromarray(np.dstack([layer] * 4)).save(folder / leaf)
        return crown, alpha

    def test_a_face_pixel_with_a_crown_profile_is_not_excepted(self):
        import tempfile
        import numpy as np
        with tempfile.TemporaryDirectory() as tmp:
            extra = np.zeros(self.SHAPE, bool)
            extra[13 * 65 + 40, 20] = True       # a cheek of the same frame, painted like the crown
            crown, alpha = self._write(Path(tmp), extra)
            got = M.crown_shares("vv4", "male_heads10", Path(tmp), self.SHAPE, self.CELL, alpha=alpha)
            self.assertTrue(crown.any())
            self.assertTrue((got == crown).all())
            self.assertFalse(got[extra].any())

    def test_a_missing_layer_excepts_nothing_and_does_not_raise(self):
        import tempfile
        import numpy as np
        with tempfile.TemporaryDirectory() as tmp:
            self._write(Path(tmp), np.zeros(self.SHAPE, bool))
            (Path(tmp) / "skin_08.png").unlink()
            got = M.crown_shares("vv4", "male_heads10", Path(tmp), self.SHAPE, self.CELL,
                                 alpha=np.full(self.SHAPE, 255, np.uint8))
            self.assertFalse(got.any())

    def test_the_crown_list_is_the_full_skin_tests_own(self):
        import skin_gate_scalp_2026_12_08 as C
        sys.path.insert(0, str(ROOT / "tests"))
        import test_skin_vv45_heads_full as F
        self.assertEqual(C.CROWN_PIXELS, F.CROWNS)


@unittest.skipUnless(HAVE and IMAGES.is_dir(), "needs the games' art in research/game-images (it skips on CI)")
class OwnerApprovedExceptions(unittest.TestCase):
    def setUp(self):
        self._saved = (M.S.IMAGES, M.S.MARKS)
        M.S.IMAGES, M.S.MARKS = IMAGES, MARKS
        M.S.TITLES.update(M.B.TITLES)

    def tearDown(self):
        M.S.IMAGES, M.S.MARKS = self._saved

    def _audit(self, game, stem):
        spec = next(s for s in art.sheets_of(int(game[2])) if Path(s["name"]).stem == stem)
        return M.audit_sheet(game, spec, MARKS / game / stem)

    def test_the_approved_pixels_are_counted_apart(self):
        for (game, stem), n in APPROVED.items():
            with self.subTest(sheet=f"{game} {stem}"):
                out = self._audit(game, stem)
                self.assertEqual(out["eye whites toned"], 0)
                self.assertEqual(out["part shares"], 0)
                self.assertEqual(out[M.APPROVED], n)

    def test_no_sheet_has_a_toned_eye_white_or_a_part_share(self):
        for g in range(1, 6):
            for spec in art.sheets_of(g):
                stem = Path(spec["name"]).stem
                game = f"vv{g}"
                if not (MARKS / game / stem / "mask.png").exists():
                    continue
                if not (IMAGES / f"Virtual Villagers - {M.S.TITLES[game]}" / "Images" / spec["name"]).exists():
                    continue
                with self.subTest(sheet=f"{game} {stem}"):
                    out = self._audit(game, stem)
                    self.assertEqual((out["eye whites toned"], out["part shares"]), (0, 0))
                    if (game, stem) not in APPROVED:
                        self.assertEqual(out[M.APPROVED], 0)


if __name__ == "__main__":
    unittest.main()
