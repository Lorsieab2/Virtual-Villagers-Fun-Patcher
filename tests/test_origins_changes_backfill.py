"""Repair Saves & Logs: the Origins changes recovered from the Village History between two saves
(src/vv_origins_changes_backfill.py), all five games.

The owner (2026-12-06): "everything is important and must be logged for everything in all vv and vf games", and
"retroactively fill old logs when you can too".  Ages that went down or jumped to 18 years, every skill raised to
100, and likes or dislikes that changed, each a partial record that says it was recovered between two saves; what is
ambiguous is skipped, and nothing is ever guessed.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_log_additions as additions  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_origins_changes_backfill as oc  # noqa: E402
import vv_save_layout as save_layout  # noqa: E402
import vv_skill_changes as sc  # noqa: E402

LOGS = "Virtual Villagers Fun Patcher Logs"
NOW = datetime(2026, 12, 6, 12, 0, 0)
VILLAGE = "Village: Kalahuna Tribe 5 (Save 1)"
SKILL_WORDS = {1: ("Breeding", "Healing", "Farming", "Building", "Research"),
               2: ("Parenting", "Building", "Farming", "Healing", "Research"),
               3: ("Farming", "Parenting", "Healing", "Research", "Building"),
               4: ("Farming", "Parenting", "Healing", "Research", "Building"),
               5: ("Farming", "Parenting", "Healing", "Research", "Building", "Devotion")}
T1, T2, T3 = "2026-12-01 10:00:00", "2026-12-01 10:10:00", "2026-12-01 10:20:00"


class FakeProcesses:
    def find(self, exe_name):
        return []


def person(game, n, name, age, head, body, skills=None, sex="Female", likes="(none)", dislikes="(none)"):
    skills = skills or [10, 20, 30, 40, 50, 60][:len(SKILL_WORDS[game])]
    lines = [f"Villager {n}", f"  Name: {name}", f"  Age: {age}", f"  Sex: {sex}",
             f"  Head: {head}", f"  Body: {body}", f"  Likes: {likes}", f"  Dislikes: {dislikes}", "  Skills:"]
    lines += [f"    {word:<10} {value}" for word, value in zip(SKILL_WORDS[game], skills)]
    return "\n".join(lines) + "\n\n"


def snapshot(game, date, people):
    # In the order the Village History lists them: a "Villager 1" starts a snapshot.
    people = sorted(people, key=lambda p: int(p.split("\n", 1)[0].split()[1]))
    return f"=== Virtual Villagers {game} -- {date} ===\n{VILLAGE}\n\n" + "".join(people) + "\n"


def bystanders(game, age_step: int, at: int, start: int = 10):
    """Three villagers who only grew older (the village's step)."""
    return [person(game, start + k, f"Kai{k}", 400 + 30 * k + age_step * at, 7 + k, 8 + k) for k in range(3)]


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", "\r\n").encode("latin-1"))
    return path


def own_births(folder: Path, game: int) -> Path:
    return (save_layout.slot_log_folder(folder, "Births and Conceptions", 1)
            / f"Virtual Villagers {game} Births and Conceptions Log 1.txt")


class OriginsChangesBetweenSaves(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def village(self, game: int, snaps: list[str], births: str | None = None) -> Path:
        self.n += 1
        folder = self.root / f"{game}_{self.n}"
        write(folder / LOGS / "Tribe History" / "Village History 1.txt", "".join(snaps))
        if births is not None:
            write(own_births(folder, game), births)
        return folder

    def kind(self, folder: Path, game: int, kind_id: str = oc.KIND_ID) -> additions.Kind:
        return next(k for k in additions.plan(folder, game, 1) if k.id == kind_id)

    def text(self, folder: Path, game: int) -> str:
        return "".join(i.line for i in self.kind(folder, game).inserts)

    def test_each_kind_in_every_game_written_through_repair(self):
        for game in range(1, 6):
            with self.subTest(game=game):
                n = len(SKILL_WORDS[game])
                mastered = [100] * n
                if game == 5:
                    mastered[5] = 40                    # Devotion: faith, never here
                folder = self.village(game, [
                    snapshot(game, T1, bystanders(game, 1, 0) + [
                        person(game, 1, "Ana", 500, 3, 4),                          # Grant Youth
                        person(game, 2, "Bo", 200, 5, 6, sex="Male"),               # Set Age to 18
                        person(game, 3, "Cy", 300, 1, 2),                           # Grant Full Mastery
                        person(game, 4, "Di", 310, 2, 2, dislikes="Running")]),     # Grant Running
                    snapshot(game, T2, bystanders(game, 1, 1) + [
                        person(game, 1, "Ana", 362, 3, 4),
                        person(game, 2, "Bo", 360, 5, 6, sex="Male"),
                        person(game, 3, "Cy", 301, 1, 2, mastered),
                        person(game, 4, "Di", 311, 2, 2, likes="Running")]),
                ], births=f"{VILLAGE}\n\nConception 1\n  Mother: Ana\n  Father: Bo\n\n")
                kind = self.kind(folder, game)
                self.assertEqual(kind.decided, 4, [i.line for i in kind.inserts])
                text = "".join(i.line for i in kind.inserts)
                note = (f"  Note: Recorded afterwards (recovered from the Village History between the saves of {T1} "
                        f"and {T2}: the values are the two saves' own; what changed it, what it cost and exactly "
                        "when are not known)")
                self.assertIn(f"Age changed\n  Name: Ana\n  Sex: Female\n  From: {T1}\n  To: {T2}\n"
                              f"  Age: 500 -> 362\n  Head: 3\n  Body: 4\n  Likes: (none)\n  Dislikes: (none)\n"
                              f"{note}\n", text)
                self.assertIn("Age changed\n  Name: Bo\n  Sex: Male\n", text)
                self.assertIn("  Age: 200 -> 360\n", text)
                w = SKILL_WORDS[game]
                skills = "".join(f"  {w[k]}: {[10, 20, 30, 40, 50][k]} -> 100\n" for k in range(5))
                self.assertIn(f"Skills changed\n  Name: Cy\n  Sex: Female\n  From: {T1}\n  To: {T2}\n{skills}"
                              "  Head: 1\n", text)
                self.assertNotIn("Devotion", text)
                self.assertIn(f"Likes and dislikes changed\n  Name: Di\n  Sex: Female\n  From: {T1}\n  To: {T2}\n"
                              "  Likes: (none) -> Running\n  Dislikes: Running -> (none)\n  Head: 2\n", text)
                for name in ("Kai0", "Kai1", "Kai2"):
                    self.assertNotIn(f"Name: {name}", text, "growing older is no change")
                for word in ("Health", "Job", "Changed by", "Time warp", "Tech points"):
                    self.assertNotIn(word, text, "what cannot be known is left out")
                # The Changes between saves backfill leaves the mastery to this one: told once.
                self.assertNotIn("Name: Cy", "".join(i.line for i in self.kind(folder, game, sc.KIND_ID).inserts))
                births = own_births(folder, game)
                result = tools.approve_repair(folder, game, 1, FakeProcesses(), NOW, chosen={oc.KIND_ID}, answers={},
                                              kinds=additions.plan(folder, game, 1), rearm=False)
                self.assertEqual(result.added[oc.KIND_ID][0].count, 4)
                written = births.read_bytes().decode("latin-1")
                self.assertTrue(written.startswith(f"{VILLAGE}\r\n\r\nConception 1\r\n"), "nothing dropped")
                self.assertIn("\r\nAge changed\r\n  Name: Ana\r\n", written)
                self.assertEqual(written.count(VILLAGE), 1, "under the village's one header")
                self.assertEqual(len(tools.copies.kept_copies(folder, births, tools.WORD_BACKUP_SUFFIX)), 1,
                                 "the log is copied first")
                self.assertEqual(self.kind(folder, game).decided, 0, "running it again adds nothing")

    def test_a_jump_to_eighteen_by_the_village_step_is_growing_up(self):
        game = 4
        folder = self.village(game, [
            snapshot(game, T1, bystanders(game, 20, 0) + [person(game, 1, "Ana", 340, 3, 4)]),
            snapshot(game, T2, bystanders(game, 20, 1) + [person(game, 1, "Ana", 360, 3, 4)])])
        self.assertEqual(self.kind(folder, game).decided, 0)

    def test_ambiguous_means_skip(self):
        game = 3
        with self.subTest("no one step is the village's"):
            # Two villagers each grew by a different step and nobody else is in both: the step is not known.
            folder = self.village(game, [
                snapshot(game, T1, [person(game, 1, "Kai", 400, 7, 8), person(game, 2, "Ana", 500, 3, 4)]),
                snapshot(game, T2, [person(game, 1, "Kai", 401, 7, 8), person(game, 2, "Ana", 360, 3, 4)])])
            self.assertNotIn("Age changed", self.text(folder, game))
        with self.subTest("two of one identity"):
            folder = self.village(game, [
                snapshot(game, T1, bystanders(game, 1, 0) + [person(game, 1, "Ana", 500, 3, 4),
                                                             person(game, 2, "Ana", 520, 3, 4)]),
                snapshot(game, T2, bystanders(game, 1, 1) + [person(game, 1, "Ana", 360, 3, 4),
                                                             person(game, 2, "Ana", 521, 3, 4)])])
            self.assertEqual(self.kind(folder, game).decided, 0)
        with self.subTest("a lookalike when the likes changed"):
            folder = self.village(game, [
                snapshot(game, T1, bystanders(game, 1, 0) + [person(game, 1, "Ana", 500, 3, 4, dislikes="Running"),
                                                             person(game, 2, "Ana", 300, 3, 4, likes="Farming")]),
                snapshot(game, T2, bystanders(game, 1, 1) + [person(game, 1, "Ana", 501, 3, 4, likes="Running"),
                                                             person(game, 2, "Ana", 301, 3, 4)])])
            self.assertEqual(self.kind(folder, game).decided, 0)
        with self.subTest("likes changed and aged more than the village"):
            folder = self.village(game, [
                snapshot(game, T1, bystanders(game, 1, 0) + [person(game, 1, "Ana", 500, 3, 4)]),
                snapshot(game, T2, bystanders(game, 1, 1) + [person(game, 1, "Ana", 560, 3, 4, likes="Running")])])
            self.assertEqual(self.kind(folder, game).decided, 0)
        with self.subTest("skills raised, but not all to 100"):
            folder = self.village(game, [
                snapshot(game, T1, bystanders(game, 1, 0) + [person(game, 1, "Ana", 500, 3, 4)]),
                snapshot(game, T2, bystanders(game, 1, 1) + [person(game, 1, "Ana", 501, 3, 4,
                                                                    [100, 100, 100, 100, 99])])])
            self.assertNotIn("Skills changed", self.text(folder, game))

    def test_what_an_upgrade_or_an_earlier_repair_already_tells_is_not_added(self):
        game = 2
        snaps = [snapshot(game, T1, bystanders(game, 1, 0) + [person(game, 1, "Ana", 500, 3, 4),
                                                              person(game, 2, "Bea", 300, 5, 6, dislikes="Running")]),
                 snapshot(game, T2, bystanders(game, 1, 1) + [person(game, 1, "Ana", 361, 3, 4),
                                                              person(game, 2, "Bea", 301, 5, 6, likes="Running")])]
        live = (f"{VILLAGE}\n\nAge changed\n  Name: Ana\n  Age: 500 -> 360\n  Changed by: Grant Youth\n  Head: 3\n"
                "  Body: 4\n\nLikes and dislikes changed\n  Name: Bea\n  Likes: (none) -> Running\n"
                "  Dislikes: Running -> (none)\n  Changed by: Grant Running\n  Head: 5\n  Body: 6\n\n")
        folder = self.village(game, snaps, births=live)
        self.assertEqual(self.kind(folder, game).decided, 0)
        # The upgrades' own records of another villager, or of another value, tell nothing here.
        folder = self.village(game, snaps, births=live.replace("Name: Ana", "Name: Kai0")
                              .replace("Likes: (none) -> Running", "Likes: (none) -> Farming")
                              .replace("Dislikes: Running -> (none)", "Dislikes: Running -> Farming"))
        self.assertEqual(self.kind(folder, game).decided, 2)

    def test_the_days_the_companions_record_are_left_to_them(self):
        game = 5
        folder = self.village(game, [
            snapshot(game, T1, bystanders(game, 1, 0) + [person(game, 1, "Ana", 500, 3, 4)]),
            snapshot(game, T2, bystanders(game, 1, 1) + [person(game, 1, "Ana", 360, 3, 4)]),
            snapshot(game, T3, bystanders(game, 1, 2) + [person(game, 1, "Ana", 300, 3, 4)]),
        ], births=f"{VILLAGE}\n\nDaily changes\n  Name: Kai0\n  From: {T2}\n  To: {T3}\n  Head: 7\n  Body: 8\n"
                  "  Farming: 10 -> 11\n  Changed by: Everyday life\n\n")
        kind = self.kind(folder, game)
        self.assertEqual(kind.decided, 1)
        self.assertIn(f"  To: {T2}\n", kind.inserts[0].line)

    def daily_file(self, folder: Path, game: int, starts: list[datetime]) -> Path:
        """"VVFP Cause of Death.dll"'s Daily Changes file as its first save writes it, before any record."""
        import struct
        path = save_layout.route(folder, sc.DAILY_FILE.format(game=game, slot=1))
        path.parent.mkdir(parents=True, exist_ok=True)
        data = bytearray(struct.pack("<6IQ", sc.DAILY_MAGIC, 1, game, len(starts), 0, 0, 0))
        for when in starts:
            entry = bytearray(sc.DAILY_ENTRY)
            ft = int((when - datetime(1601, 1, 1)).total_seconds()) * 10_000_000
            struct.pack_into("<Q", entry, sc.DAILY_FROM, ft)
            data += entry
        path.write_bytes(bytes(data))
        return path

    def test_from_the_companions_first_save_both_backfills_leave_the_days_to_it(self):
        """The Daily Changes file is there from the companion's first save; its first record waits for the game
        day to end, and will tell everything since the save its day began at.  A Repair run in between must not
        tell it too.  A snapshot a moment before the day's start is that save."""
        game = 4
        grown = [11, 20, 30, 40, 50]
        snaps = [snapshot(game, T1, bystanders(game, 1, 0) + [person(game, 1, "Ana", 500, 3, 4)]),
                 snapshot(game, T2, bystanders(game, 1, 1) + [person(game, 1, "Ana", 360, 3, 4)]),
                 snapshot(game, T3, bystanders(game, 1, 2)[:2] + [person(game, 12, "Kai2", 462, 9, 10, grown),
                                                                  person(game, 1, "Ana", 300, 3, 4)])]
        folder = self.village(game, snaps, births=f"{VILLAGE}\n\nConception 1\n  Mother: Ana\n  Father: Kai0\n\n")
        self.assertEqual(self.kind(folder, game).decided, 2, "both Ana's drops, with no companion yet")
        self.assertEqual(self.kind(folder, game, sc.KIND_ID).decided, 1)
        # The companion's day began at the T2 save (its From is a second after the snapshot's time).
        self.daily_file(folder, game, [datetime(2026, 12, 1, 10, 10, 1), datetime(2026, 12, 1, 10, 15, 0)])
        kind = self.kind(folder, game)
        self.assertEqual(kind.decided, 1, [i.line for i in kind.inserts])
        self.assertIn(f"  To: {T2}\n", kind.inserts[0].line)
        self.assertEqual(self.kind(folder, game, sc.KIND_ID).decided, 0, "Kai2's T2 -> T3 is the companion's")
        # A file that cannot be read: no pair is known to be untold, so none is added.
        self.daily_file(folder, game, []).write_bytes(b"not a daily file")
        self.assertEqual(self.kind(folder, game).decided, 0)

    def test_both_backfills_into_a_new_log_share_one_header(self):
        game = 1
        grown = [12, 20, 30, 40, 50]
        folder = self.village(game, [
            snapshot(game, T1, bystanders(game, 1, 0) + [person(game, 1, "Ana", 500, 3, 4)]),
            snapshot(game, T2, bystanders(game, 1, 1)[:2] + [person(game, 12, "Kai2", 461, 9, 10, grown),
                                                             person(game, 1, "Ana", 360, 3, 4)])])
        births = own_births(folder, game)
        self.assertFalse(births.exists())
        tools.approve_repair(folder, game, 1, FakeProcesses(), NOW, chosen={oc.KIND_ID, sc.KIND_ID}, answers={},
                             kinds=additions.plan(folder, game, 1), rearm=False)
        written = births.read_bytes().decode("latin-1")
        self.assertIn("Changes between saves\r\n", written)
        self.assertIn("Age changed\r\n", written)
        self.assertEqual(written.count(VILLAGE), 1, written)

    def test_registered_as_a_row_of_repair(self):
        self.assertEqual(additions.CHECKED[oc.KIND_ID], oc.CHECKED)
        self.assertEqual(additions.ADDED[oc.KIND_ID], oc.ADDED)


if __name__ == "__main__":
    unittest.main()
