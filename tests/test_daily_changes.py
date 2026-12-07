"""Daily changes (all five games): each villager's everyday skill, health and sickness changes, one record a game day
(native/vvfp_cause_of_death/cod_daily.inc), and the skill changes recovered from older Village History snapshots by
Repair Saves & Logs (src/vv_skill_changes.py).

The owner (2026-12-06): "everything is important and must be logged for everything in all vv and vf games", and,
asked whether everyday skill and health changes should be logged too: "yes"; "retroactively fill old logs when you can
too".

The native part runs native/vvfp_cause_of_death/daily_changes_harness.c, the companion's whole source built as the
TEST build with Documents redirected to a throwaway folder (nothing is written under the real Documents\\LDW), one
game a run.  It needs the MSVC toolchain the DLL build scripts name and is skipped where it is not installed.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from test_frame_cost import _compile  # noqa: E402

NATIVE = ROOT / "native"


class DailyChangesInEveryGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix="vvdc_"))
        cls.exe = cls.work / "daily_changes_harness.exe"
        _compile(NATIVE / "vvfp_cause_of_death" / "daily_changes_harness.c", cls.exe, cls.work,
                 includes=(NATIVE / "shared",))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(getattr(cls, "work", ""), ignore_errors=True)

    def test_the_daily_record_in_every_game(self):
        for game in range(1, 6):
            with self.subTest(game=game):
                docs = self.work / f"docs{game}"
                docs.mkdir(exist_ok=True)
                run = subprocess.run([str(self.exe), str(docs), str(game)], capture_output=True, text=True,
                                     cwd=self.work, timeout=300)
                self.assertEqual(run.returncode, 0, run.stdout[-6000:] + run.stderr[-2000:])
                self.assertIn("== 0 failure(s) ==", run.stdout)
                # Every scenario ran: none is skipped by an early return.
                self.assertGreaterEqual(run.stdout.count("  ok   "), 29 if game == 5 else 28, run.stdout)


if __name__ == "__main__":
    unittest.main()
