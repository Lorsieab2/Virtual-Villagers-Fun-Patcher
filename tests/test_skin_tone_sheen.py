"""The sheen (the owner, 2026-11-29): the lit half of a tone's skin is lifted, most on Ebony, and the patcher's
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

    def test_ebony_gets_the_owners_amount_and_lighter_tones_less(self):
        gains = [art.sheen_gain(row[2]) for row in tones.TONE_TABLE]
        self.assertAlmostEqual(gains[-1], 0.15, places=3)          # Ebony, the owner's choice
        self.assertEqual(gains, sorted(gains), "lighter tones never get more sheen than darker ones")
        self.assertLess(gains[0], 0.005)                            # Porcelain: next to none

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


@unittest.skipUnless(HAVE, "numpy is missing")
class WorkbenchMatchesPatcher(unittest.TestCase):
    def test_the_patcher_and_the_workbench_shade_alike(self):
        self.assertEqual(core.SHEEN_MAX, art.SHEEN_MAX)
        for k, row in enumerate(tones.TONE_TABLE):
            for offset in np.linspace(-0.25, 0.25, 51):
                a = np.asarray(core.shade(np.array([offset]), core.TONES[k], 0.2, 0.18))[0]
                b = np.asarray(art.shade(float(offset), row, 0.2, 0.18))
                self.assertLessEqual(float(np.abs(np.round(a) - np.round(b)).max()), 1, (row[0], offset))


if __name__ == "__main__":
    unittest.main()
