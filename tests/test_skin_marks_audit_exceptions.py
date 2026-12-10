"""scripts/skin_marks_audit.py: the owner-approved exceptions are their own column, so the gate reads 0.

The release gate (the owner, 2026-12-05: "Check all the heads and bodies for the release") counts toned eye whites
and part shares.  Two kinds of those pixels are the owner's own decisions, and the audit counts them apart as
"owner-approved exceptions":

- near-white pixels the owner named as skin (VV2 man 5's white forehead patch, the per-cell edits of 2026-12-06;
  the VV3 headband man's pale specks and highlights, 2026-12-07 "Fix both");
- the VV4 bald crowns toned at partial strength on tones 6-10 (2026-12-08, "sure A").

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
# (game, sheet): owner-approved pixels, as the gate of 2026-12-10 found them
APPROVED = {("vv2", "male_heads"): 23, ("vv3", "male_heads"): 29, ("vv3", "male_heads_old"): 20,
            ("vv4", "male_heads10"): 52, ("vv4", "BigHeads10"): 280}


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
