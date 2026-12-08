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


# ---------------------------------------------------------------------------------------------------
# The backfill: Changes between saves (src/vv_skill_changes.py)
# ---------------------------------------------------------------------------------------------------

import vv_log_additions as additions  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_save_layout as save_layout  # noqa: E402
import vv_skill_changes as sc  # noqa: E402
from datetime import datetime  # noqa: E402

LOGS = "Virtual Villagers Fun Patcher Logs"
NOW = datetime(2026, 12, 6, 12, 0, 0)
VILLAGE = "Village: Kalahuna Tribe 5 (Save 1)"
# Each game's own words, as its exe's skill table names them (native/parentage_export SKILL_NAMES_VV<n>).
SKILL_WORDS = {1: ("Breeding", "Healing", "Farming", "Building", "Research"),
               2: ("Parenting", "Building", "Farming", "Healing", "Research"),
               3: ("Farming", "Parenting", "Healing", "Research", "Building"),
               4: ("Farming", "Parenting", "Healing", "Research", "Building"),
               5: ("Farming", "Parenting", "Healing", "Research", "Building", "Devotion")}


class FakeProcesses:
    def find(self, exe_name):
        return []


def person(game, n, name, age, head, body, skills, sex="Female", faction=None):
    lines = [f"Villager {n}", f"  Name: {name}", f"  Age: {age}", f"  Sex: {sex}"]
    lines += [f"  Faction: {faction}"] if faction else []
    lines += [f"  Head: {head}", f"  Body: {body}", "  Likes: (none)", "  Dislikes: (none)", "  Skills:"]
    lines += [f"    {word:<10} {value}" for word, value in zip(SKILL_WORDS[game], skills)]
    return "\n".join(lines) + "\n\n"


def snapshot(game, date, people):
    return f"=== Virtual Villagers {game} -- {date} ===\n{VILLAGE}\n\n" + "".join(people) + "\n"


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", "\r\n").encode("latin-1"))
    return path


def own_births(folder: Path, game: int) -> Path:
    return (save_layout.slot_log_folder(folder, "Births and Conceptions", 1)
            / f"Virtual Villagers {game} Births and Conceptions Log 1.txt")


class ChangesBetweenSaves(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def village(self, game: int, snaps: list[str], births: str | None = None) -> Path:
        folder = self.root / str(game)
        write(folder / LOGS / "Tribe History" / "Village History 1.txt", "".join(snaps))
        if births is not None:
            write(own_births(folder, game), births)
        return folder

    def kind(self, folder: Path, game: int) -> additions.Kind:
        return next(k for k in additions.plan(folder, game, 1) if k.id == sc.KIND_ID)

    def test_one_record_per_villager_per_pair_of_saves_in_every_game(self):
        for game in range(1, 6):
            with self.subTest(game=game):
                n = len(SKILL_WORDS[game])
                base = [10, 20, 30, 40, 50, 60][:n]
                ana = lambda k, age, skills: person(game, k, "Ana", age, 3, 4, skills)
                bo = lambda k, age, skills: person(game, k, "Bo", age, 5, 6, skills, "Male",
                                                   "Heathen" if game == 5 else None)
                grown = list(base)
                grown[0], grown[3] = 12, 37
                if game == 5:
                    grown[5] = 90                   # Devotion: faith, never here
                folder = self.village(game, [
                    snapshot(game, "2026-12-01 10:00:00", [ana(1, 500, base), bo(2, 700, base)]),
                    snapshot(game, "2026-12-01 10:10:00", [ana(1, 501, grown), bo(2, 701, base)]),
                    snapshot(game, "2026-12-01 10:20:00", [ana(1, 502, grown), bo(2, 702, [100] * n)]),
                ], births=f"{VILLAGE}\n\nConception 1\n  Mother: Ana\n  Father: Bo\n\n")
                kind = self.kind(folder, game)
                self.assertEqual(kind.decided, 1, [i.line for i in kind.inserts])
                text = kind.inserts[0].line
                w = SKILL_WORDS[game]
                self.assertIn(f"Changes between saves\n  Name: Ana\n  From: 2026-12-01 10:00:00\n"
                              f"  To: 2026-12-01 10:10:00\n  Head: 3\n  Body: 4\n", text)
                self.assertIn(f"  {w[0]}: 10 -> 12\n  {w[3]}: 40 -> 37\n", text)
                self.assertIn("  Note: Recorded afterwards (recovered from the Village History: the snapshots of "
                              "2026-12-01 10:00:00 and 2026-12-01 10:10:00)", text)
                self.assertNotIn("Devotion", text)
                self.assertNotIn("Health", text, "no health is recovered: the snapshots keep none")
                # Bo's every skill to 100 between the last two saves: an Origins mastery, its own records' to tell.
                self.assertNotIn("Name: Bo", "".join(i.line for i in kind.inserts))
                births = own_births(folder, game)
                result = tools.approve_repair(folder, game, 1, FakeProcesses(), NOW, chosen={sc.KIND_ID}, answers={},
                                              kinds=additions.plan(folder, game, 1), rearm=False)
                self.assertEqual(result.added[sc.KIND_ID][0].count, 1)
                written = births.read_bytes().decode("latin-1")
                self.assertTrue(written.startswith(f"{VILLAGE}\r\n\r\nConception 1\r\n"), "nothing dropped")
                self.assertIn("\r\nChanges between saves\r\n  Name: Ana\r\n", written)
                self.assertEqual(len(tools.copies.kept_copies(folder, births, tools.WORD_BACKUP_SUFFIX)), 1,
                                 "the log is copied first")
                self.assertEqual(self.kind(folder, game).decided, 0, "running it again adds nothing")

    def test_the_days_the_companion_records_are_left_to_it(self):
        game = 3
        base, grown, more = [10, 20, 30, 40, 50], [11, 20, 30, 40, 50], [12, 20, 30, 40, 50]
        folder = self.village(game, [
            snapshot(game, "2026-12-01 10:00:00", [person(game, 1, "Ana", 500, 3, 4, base)]),
            snapshot(game, "2026-12-01 10:10:00", [person(game, 1, "Ana", 501, 3, 4, grown)]),
            snapshot(game, "2026-12-02 10:10:00", [person(game, 1, "Ana", 520, 3, 4, more)]),
        ], births=f"{VILLAGE}\n\nDaily changes\n  Name: Ana\n  From: 2026-12-01 10:10:00\n  To: 2026-12-02 10:10:00\n"
                  "  Head: 3\n  Body: 4\n  Farming: 11 -> 12\n  Changed by: Everyday life\n\n")
        kind = self.kind(folder, game)
        self.assertEqual(kind.decided, 1)
        self.assertIn("  To: 2026-12-01 10:10:00\n", kind.inserts[0].line)

    def test_a_quiet_village_and_a_single_snapshot_add_nothing(self):
        game = 1
        same = [10, 20, 30, 40, 50]
        folder = self.village(game, [snapshot(game, "2026-12-01 10:00:00", [person(game, 1, "Ana", 500, 3, 4, same)]),
                                     snapshot(game, "2026-12-01 10:10:00", [person(game, 1, "Ana", 501, 3, 4, same)])])
        self.assertEqual(self.kind(folder, game).decided, 0)
        folder = self.village(2, [snapshot(2, "2026-12-01 10:00:00", [person(2, 1, "Ana", 500, 3, 4, same)])])
        self.assertEqual(self.kind(folder, 2).decided, 0)

if __name__ == "__main__":
    unittest.main()
