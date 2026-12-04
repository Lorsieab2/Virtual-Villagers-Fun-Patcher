"""The sheen (the owner, 2026-11-29): the lit half of a tone's skin is lifted, Ebony's amount on every tone, and the patcher's
shading (src/vv_skin_tone_art.py) and the workbench's (scripts/skin_tone_preview.py) give the same colours."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import vv_skin_tone_art as art  # noqa: E402
import vv_skin_tones as tones  # noqa: E402

try:
    import numpy as np
    import skin_tone_preview as core
    HAVE = True
except ImportError:          # the CI machines have no numpy: the workbench half is checked where it is
    HAVE = False


class PatcherSheen(unittest.TestCase):
    """The patcher's own shading: no numpy needed."""

    def test_every_tone_gets_ebonys_sheen(self):
        # the owner, 2026-11-29: "use the ebony sheen technique on the other skin tones" (row 2: 0.15 on all ten)
        gains = [art.sheen_gain(row[2]) for row in tones.TONE_TABLE]
        self.assertEqual(gains, [0.15] * len(gains))
        self.assertEqual(art.L_CEIL, 0.985, "highlights may reach white")

    def test_only_the_lit_half_is_lifted(self):
        ebony = tones.TONE_TABLE[-1]
        old = art.SHEEN_MAX
        try:
            art.SHEEN_MAX = 0.0
            flat = [art.shade(o, ebony, 0.2, 0.18) for o in (-0.1, 0.0, 0.1)]
        finally:
            art.SHEEN_MAX = old
        lit = [art.shade(o, ebony, 0.2, 0.18) for o in (-0.1, 0.0, 0.1)]
        self.assertEqual(lit[:2], flat[:2], "shadows and the middle stay as they were")
        self.assertGreater(sum(lit[2]), sum(flat[2]), "the lit side is lighter")

    def test_ebony_is_a_teensy_bit_less_light(self):
        # the owner, 2026-12-01: "make it a teensy bit less light" -- Ebony keeps 85% of its lift; nothing else changes
        self.assertEqual(art.LIT_KEEP, {"Ebony": 0.85})
        old = dict(art.LIT_KEEP)
        try:
            art.LIT_KEEP.clear()
            before = {row[0]: [art.shade(o, row, 0.2, 0.18) for o in (-0.1, 0.0, 0.1)] for row in tones.TONE_TABLE}
        finally:
            art.LIT_KEEP.update(old)
        for row in tones.TONE_TABLE:
            now = [art.shade(o, row, 0.2, 0.18) for o in (-0.1, 0.0, 0.1)]
            self.assertEqual(now[:2], before[row[0]][:2], (row[0], "shadows and the middle stay as they were"))
            if row[0] == "Ebony":
                self.assertLess(sum(now[2]), sum(before[row[0]][2]), "Ebony's lit side is darker than it was")
                self.assertGreater(sum(now[2]), sum(now[1]), "but still lighter than its middle")
            else:
                self.assertEqual(now[2], before[row[0]][2], (row[0], "every other tone is unchanged"))


    def test_ebony_lit_skin_is_softly_capped(self):
        # the owner, 2026-12-04: Ebony "lightens the skin too much" on some sprites -> chose "B: medium cap"
        self.assertEqual(art.LIT_CAP, {"Ebony": 0.12})
        ebony = next(row for row in tones.TONE_TABLE if row[0] == "Ebony")
        old = dict(art.LIT_CAP)
        try:
            art.LIT_CAP.clear()
            before = [art.shade(o, ebony, 0.2, 0.3) for o in (-0.1, 0.0, 0.05, 0.3)]
        finally:
            art.LIT_CAP.update(old)
        now = [art.shade(o, ebony, 0.2, 0.3) for o in (-0.1, 0.0, 0.05, 0.3)]
        self.assertEqual(now[:2], before[:2], "shadows and the middle stay as they were")
        self.assertLess(sum(now[3]), sum(before[3]), "the lightest skin is darker than it was")
        self.assertGreater(sum(now[3]), sum(now[2]), "and still lighter than a less lit pixel (order kept)")
        self.assertLessEqual(art.lightness(*now[3]) - ebony[2], 0.12 + 0.01, "never more than the cap above Ebony")
        for row in tones.TONE_TABLE:
            if row[0] != "Ebony":
                self.assertNotIn(row[0], art.LIT_CAP, "every other tone is uncapped")


@unittest.skipUnless(HAVE, "numpy is missing")
class WorkbenchMatchesPatcher(unittest.TestCase):
    def test_the_patcher_and_the_workbench_shade_alike(self):
        self.assertEqual(core.SHEEN_MAX, art.SHEEN_MAX)
        self.assertEqual(core.LIT_KEEP, art.LIT_KEEP)
        self.assertEqual(core.LIT_CAP, art.LIT_CAP)
        for k, row in enumerate(tones.TONE_TABLE):
            for offset in np.linspace(-0.25, 0.25, 51):
                a = np.asarray(core.shade(np.array([offset]), core.TONES[k], 0.2, 0.18))[0]
                b = np.asarray(art.shade(float(offset), row, 0.2, 0.18))
                self.assertLessEqual(float(np.abs(np.round(a) - np.round(b)).max()), 1, (row[0], offset))


if __name__ == "__main__":
    unittest.main()
