"""Repair Saves & Logs: a Death or Disappeared record for every villager the Village History shows gone with none
written (src/vv_missing_deaths.py), all five games, believers and Heathens.

The owner (2026-12-06): "every villager heathen of believer needs to be logged so Revive works!!!!!! all 5 games".
The real case: New Believers' Heathen Chief Poi Kaikala is in the Village History snapshot of 2026-12-06 00:31:29
(age 1380) and gone from the one of 00:33:33, and the Deaths log has no record of him.  These fixtures have the same
shape, made up (the owner's own logs are never in the repository).
"""
from __future__ import annotations

import struct
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_log_additions as additions  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_missing_deaths as md  # noqa: E402
import vv_revive_backfill as rb  # noqa: E402
from vv_lost_titles import PREFERENCES  # noqa: E402

LOGS = "Virtual Villagers Fun Patcher Logs"
NOW = datetime(2026, 12, 6, 1, 0, 0)
VILLAGE = "Village: Kalahuna Tribe 5 (Save 1)"
SKILLS = {1: ("Farming", "Breeding", "Healing", "Research", "Building"),
          2: ("Farming", "Parenting", "Healing", "Research", "Building"),
          3: ("Farming", "Parenting", "Healing", "Research", "Building"),
          4: ("Farming", "Parenting", "Healing", "Research", "Building"),
          5: ("Farming", "Parenting", "Healing", "Research", "Building", "Devotion")}
WORDS = {g: tuple(PREFERENCES[g][:3]) for g in range(1, 6)}       # a like and two dislikes of each game


class FakeProcesses:
    def find(self, exe_name):
        return []


def villager(game, n, name, age, head, body, sex="Male", faction=None, special=None, mask=None, likes=None,
             dislikes=None, skills=100):
    likes = WORDS[game][0] if likes is None else likes
    dislikes = f"{WORDS[game][1]}, {WORDS[game][2]}" if dislikes is None else dislikes
    lines = [f"Villager {n}", f"  Name: {name}"]
    lines += [f"  Special villager: {special}"] if special else []
    lines += [f"  Mask: {mask}"] if mask else []
    lines += [f"  Age: {age}", f"  Sex: {sex}"]
    lines += [f"  Faction: {faction}"] if faction else []
    lines += [f"  Head: {head}", f"  Body: {body}"]
    lines += [f"  Likes: {likes}"] if likes else []
    lines += [f"  Dislikes: {dislikes}"] if dislikes else []
    lines += ["  Skills:"] + [f"    {s:<10} {skills}" for s in SKILLS[game]]
    return "\n".join(lines) + "\n\n"


def snapshot(game, date, people):
    return f"=== Virtual Villagers {game} -- {date} ===\n{VILLAGE}\n\n" + "".join(people) + "\n"


def write(folder: Path, relative: str, text: str) -> Path:
    path = folder / LOGS / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", "\r\n").encode("latin-1"))
    return path


def own_deaths(folder: Path, game: int) -> Path:
    """The slot's own Deaths log the repair appends to (src/vv_save_layout.py slot_log_folder) -- never a copy of
    one in the backup Repair makes first, which a search of the folder may find first."""
    import vv_save_layout
    return (vv_save_layout.slot_log_folder(folder, "Deaths and Disappearances", 1)
            / f"Virtual Villagers {game} Deaths Log 1.txt")


class Fixture:
    """A village of one game: three snapshots, the Chief gone after the first (Poi's shape)."""

    def __init__(self, folder: Path, game: int, heathen: bool = True):
        self.folder, self.game = folder, game
        faction = ("Isolan" if heathen else "Believer") if game == 5 else None
        special = "Chief of the Native Isola Tribe" if game == 5 and heathen else None
        mask = "Tribal Chief Mask" if game == 5 and heathen else None
        omawa = lambda n, age: villager(game, n, "Omawa Siutiti", age, 17, 19, "Female",
                                        "Believer" if game == 5 else None)
        poi = villager(game, 2, "Poi Kaikala", 1380, 11, 25, "Male", faction, special, mask)
        self.history = write(folder, "Tribe History/Village History 1.txt",
                             snapshot(game, "2026-12-06 00:31:29", [omawa(1, 1071), poi])
                             + snapshot(game, "2026-12-06 00:33:33", [omawa(1, 1072)])
                             + snapshot(game, "2026-12-06 00:40:00", [omawa(1, 1075)]))
        self.deaths = write(folder, f"Deaths and Disappearances/Virtual Villagers {game} Deaths Log 1.txt",
                            f"{VILLAGE}\n")

    def kind(self) -> additions.Kind:
        return next(k for k in additions.plan(self.folder, self.game, 1) if k.id == md.KIND_ID)


class Departures(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_poi_gets_a_disappeared_record_in_every_game_and_only_once(self):
        for game in range(1, 6):
            with self.subTest(game=game):
                folder = self.folder / str(game)
                f = Fixture(folder, game)
                kind = f.kind()
                self.assertEqual((kind.decided, kind.asked), (1, 0))
                text = kind.inserts[0].line
                self.assertIn("Disappeared\n  Name: Poi Kaikala\n", text)
                self.assertIn("  Age: 1380\n  Sex: Male\n", text)
                self.assertIn(f"  What happened: {md.GONE}\n", text)
                self.assertIn("  Head: 11\n  Body: 25\n", text)
                self.assertIn("2026-12-06 00:31:29, aged 1380; not in the one of 2026-12-06 00:33:33", text)
                self.assertIn("age inferred (the age last seen; no older than 1381 when they left)", text)
                if game == 5:
                    self.assertIn("  Special villager: Chief of the Native Isola Tribe\n  Mask: Tribal Chief Mask\n"
                                  "  Faction: Isolan\n  Age: 1380", text)
                else:
                    self.assertNotIn("Faction", text)
                result = tools.approve_repair(folder, game, 1, FakeProcesses(), NOW, chosen={md.KIND_ID},
                                              answers={}, kinds=additions.plan(folder, game, 1), rearm=False)
                self.assertEqual(result.added[md.KIND_ID][0].count, 1)
                own = own_deaths(folder, game)
                written = own.read_bytes().decode("latin-1")
                self.assertIn("Disappeared\r\n  Name: Poi Kaikala\r\n", written)
                self.assertTrue(written.startswith(VILLAGE), "the village's header leads the slot's new log")
                self.assertEqual(f.kind().decided, 0, "running it again adds nothing")
                person = rb.departed(folder, game, 1)
                self.assertEqual([(p.name, p.age, p.head, p.body) for p in person], [("Poi Kaikala", 1380, 11, 25)],
                                 "the revival backfill now sees him")

    def test_a_record_already_there_covers_the_departure(self):
        for record in ("Death 4\n  Name: Poi Kaikala\n  Age at death: 1381\n  Sex: Male\n  Head: 11\n  Body: 25\n\n",
                       "Death 4\n  Name: Poi Kaikala\n  Age at death: 1381\n  Head: (unknown)\n\n",
                       "Disappeared\n  Name: Poi Kaikala\n  Age: 1380\n  Sex: Male\n  Head: 11\n  Body: 25\n\n"):
            with self.subTest(record=record.split("\n")[0]):
                f = Fixture(self.folder, 5)
                write(self.folder, "Deaths and Disappearances/Virtual Villagers 5 Deaths Log 1.txt",
                      f"{VILLAGE}\n" + record)
                self.assertEqual(f.kind().decided, 0)

    def test_a_record_of_another_age_or_a_left_the_tribe_record_is_not_his(self):
        for record in ("Death 4\n  Name: Poi Kaikala\n  Age at death: 600\n  Sex: Male\n  Head: 11\n  Body: 25\n\n",
                       "Death 4\n  Name: Poi Kaikala\n  Age at death: 1400\n  Sex: Male\n  Head: 11\n  Body: 25\n\n",
                       "Disappeared\n  Name: Poi Kaikala\n  Age: (unknown)\n  Sex: Male\n"
                       "  What happened: Left the tribe: became an Isolan\n  Head: 11\n  Body: 25\n\n"):
            with self.subTest(record=record.split("\n")[2]):
                f = Fixture(self.folder, 5)
                write(self.folder, "Deaths and Disappearances/Virtual Villagers 5 Deaths Log 1.txt",
                      f"{VILLAGE}\n" + record)
                self.assertEqual(f.kind().decided, 1)

    def test_renamed_new_looks_and_a_skipped_snapshot_are_not_departures(self):
        g = 3
        a = villager(g, 1, "Ana Rua", 400, 5, 6, "Female")
        cases = {
            "renamed": villager(g, 1, "Ana Moana", 402, 5, 6, "Female"),
            "new looks": villager(g, 1, "Ana Rua", 402, 7, 8, "Female"),
        }
        for label, after in cases.items():
            with self.subTest(label):
                folder = self.folder / label
                write(folder, "Tribe History/Village History 1.txt",
                      snapshot(g, "2026-01-01 10:00:00", [a]) + snapshot(g, "2026-01-01 11:00:00", [after]))
                self.assertEqual(md.departures(folder, g, 1), [])
        folder = self.folder / "skipped"
        other = villager(g, 2, "Kai Rua", 300, 1, 2)
        write(folder, "Tribe History/Village History 1.txt",
              snapshot(g, "2026-01-01 10:00:00", [a, other]) + snapshot(g, "2026-01-01 11:00:00", [other])
              + snapshot(g, "2026-01-01 12:00:00", [villager(g, 1, "Ana Rua", 410, 5, 6, "Female"), other]))
        self.assertEqual(md.departures(folder, g, 1), [], "back in a later snapshot of the same life")

    def test_a_body_still_in_the_save_waits_for_its_burial(self):
        # The owner's save of 00:33:33 still holds Poi's body (record 21, health 0): the companion records him at the
        # burial, or when the body is gone, so the backfill adds nothing now (never a second record of him).
        Fixture(self.folder, 5)
        for present, held in (([("Poi Kaikala", "Male", 11, 25, 1381)], 1), ([("Poi Kaikala", "Male", 11, 25, 1500)], 0),
                              ([("Poi Kaikala", "Female", 11, 25, 1381)], 0)):
            with self.subTest(present=present), mock.patch("vv_missing_deaths.in_save", return_value=present):
                found = md.find(self.folder, 5, 1)
                self.assertEqual((found.in_save, len(found.missing)), (held, 1 - held))

    def test_a_villager_made_younger_is_not_a_departure(self):
        # Codex, PR #944: story outcomes set an age to 250 or 80, or take five years off (story_tables.h).
        g = 5
        other = lambda age: villager(g, 2, "Kai Rua", age, 1, 2)  # noqa: E731
        for younger in (250, 80, 800):
            with self.subTest(younger=younger):
                folder = self.folder / str(younger)
                write(folder, "Tribe History/Village History 1.txt",
                      snapshot(g, "2026-01-01 10:00:00", [villager(g, 1, "Ana Rua", 900, 5, 6, "Female"), other(300)])
                      + snapshot(g, "2026-01-01 11:00:00", [villager(g, 1, "Ana Rua", younger, 5, 6, "Female"),
                                                             other(301)]))
                self.assertEqual(md.departures(folder, g, 1), [])

    def test_a_body_made_younger_before_it_died_still_waits_for_its_burial(self):
        Fixture(self.folder, 5)
        with mock.patch("vv_missing_deaths.in_save", return_value=[("Poi Kaikala", "Male", 11, 25, 250)]):
            found = md.find(self.folder, 5, 1)
        self.assertEqual((found.in_save, len(found.missing)), (1, 0))

    def test_no_shrine_grave_the_mausoleum_would_refuse(self):
        # Codex, PR #944: an entry of age 0 makes the DLL set the whole file aside, every grave in it with it.
        g = 5
        shrine = md._shrine_path(self.folder, 1)
        shrine.parent.mkdir(parents=True, exist_ok=True)
        good = bytearray(md.SHRINE_ENTRY)
        good[:4] = b"Kahu"
        struct.pack_into("<i", good, 0x1C, 500)
        original = struct.pack("<5I", md.SHRINE_MAGIC, 1, 5, 1, 1) + bytes(good)
        shrine.write_bytes(original)
        other = lambda age: villager(g, 2, "Kai Rua", age, 1, 2, faction="Isolan")  # noqa: E731
        write(self.folder, "Tribe History/Village History 1.txt",
              snapshot(g, "2026-01-01 10:00:00", [villager(g, 1, "Baby Rua", 0, 5, 6, "Female", "Isolan"), other(300)])
              + snapshot(g, "2026-01-01 11:00:00", [other(301)]))
        kind = next(k for k in additions.plan(self.folder, g, 1) if k.id == md.KIND_ID)
        self.assertEqual((kind.decided, kind.asked), (1, 0), "the record, and no grave asked about")
        seen = md.snapshots(self.folder, g, 1)[0][0]
        self.assertIsNone(md.shrine_entry(seen))
        self.assertIsNone(md.shrine_entry(md.Seen(seen.block, 0, "", "A" * 25, "Male", 1, 1, (), (), 300)),
                          "a name too long for the grave")
        # And the file is never written with an entry the DLL would refuse, whatever the plan held.
        bad = additions.Kind(md.KIND_ID, "x", context={"shrine": {"path": shrine, "slot": 1,
                                                                   "entries": {"k": bytes(md.SHRINE_ENTRY)}}})
        with self.assertRaises(tools.LogToolError):
            md.write_shrine(self.folder, bad, {"k": md.WITH_SHRINE})
        self.assertEqual(shrine.read_bytes(), original)

    def test_a_new_village_under_the_same_name_is_nobodys_departure(self):
        g = 2
        write(self.folder, "Tribe History/Village History 1.txt",
              snapshot(g, "2026-01-01 10:00:00", [villager(g, 1, "Ana Rua", 400, 5, 6, "Female"),
                                                   villager(g, 2, "Kai Rua", 300, 1, 2)])
              + snapshot(g, "2026-01-01 11:00:00", [villager(g, 1, "New One", 300, 3, 3)]))
        self.assertEqual(md.departures(self.folder, g, 1), [])

    def test_a_revived_villager_who_dies_again_is_two_departures(self):
        g = 4
        a = lambda age: villager(g, 1, "Ana Rua", age, 5, 6, "Female")
        other = lambda age: villager(g, 2, "Kai Rua", age, 1, 2)
        write(self.folder, "Tribe History/Village History 1.txt",
              snapshot(g, "2026-01-01 10:00:00", [a(900), other(300)])
              + snapshot(g, "2026-01-01 11:00:00", [other(301)])
              + snapshot(g, "2026-01-01 12:00:00", [a(100), other(302)])
              + snapshot(g, "2026-01-01 13:00:00", [other(303)]))
        found = md.departures(self.folder, g, 1)
        self.assertEqual([(d.seen.name, d.seen.age, d.most) for d in found], [("Ana Rua", 900, 901), ("Ana Rua", 100, 101)])

    def test_a_grave_in_the_save_makes_a_numbered_death_record_with_the_graves_details(self):
        f = Fixture(self.folder, 4, heathen=False)
        write(self.folder, "Deaths and Disappearances/Virtual Villagers 4 Deaths Log 1.txt",
              f"{VILLAGE}\nDeath 7\n  Name: Someone\n  Age at death: 50\n\n")
        grave = md.Grave("Poi Kaikala", 1381, "Master Farmer", "Old age", "Child of the Earth", 11, 25, False)
        with mock.patch("vv_missing_deaths.graves", return_value=[grave]):
            kind = f.kind()
        text = kind.inserts[0].line
        self.assertIn("Death 8\n  Name: Poi Kaikala\n  Age at death: 1381\n  Cause of death: Old age\n"
                      "  Grave: Master Farmer\n  Epitaph: Child of the Earth\n  Sex: Male\n", text)
        self.assertIn("age at death, cause, grave and epitaph exact (the grave)", text)

    def test_a_heathen_may_be_given_a_grave_at_the_shrine_when_the_player_says_so(self):
        f = Fixture(self.folder, 5)
        shrine = md._shrine_path(self.folder, 1)
        shrine.parent.mkdir(parents=True, exist_ok=True)
        shrine.write_bytes(struct.pack("<5I", md.SHRINE_MAGIC, 1, 5, 0, 1))
        kind = f.kind()
        self.assertEqual((kind.decided, kind.asked), (0, 1))
        key = next(iter(kind.questions))
        self.assertEqual(kind.questions[key].default, md.RECORD_ONLY)
        tools.approve_repair(self.folder, 5, 1, FakeProcesses(), NOW, chosen={md.KIND_ID},
                             answers={key: md.WITH_SHRINE}, kinds=additions.plan(self.folder, 5, 1), rearm=False)
        data = shrine.read_bytes()
        self.assertEqual(struct.unpack_from("<I", data, 12)[0], 1)
        entry = data[md.SHRINE_HEADER:]
        self.assertEqual(entry[:12], b"Poi Kaikala\0")
        self.assertEqual(struct.unpack_from("<5i", entry, 0x1C), (1380, 11, 25, 0, 100))
        self.assertEqual(struct.unpack_from("<i", entry, 0x34)[0], -1, "the cause is not known")
        self.assertTrue(md._entry_valid(entry))
        own = own_deaths(self.folder, 5)
        written = own.read_bytes().decode("latin-1")
        self.assertIn("Death 1\r\n  Name: Poi Kaikala\r\n", written)
        self.assertIn("  Grave: the Shrine to the Ancestors (Master Farmer)\r\n", written)
        again = f.kind()
        self.assertEqual((again.decided, again.asked), (0, 0), "done once")

    def test_the_dry_run_shows_the_record_and_the_snapshot_and_writes_nothing(self):
        from test_revive_backfill import record_for
        Fixture(self.folder, 5)
        words = {w: k for k, w in enumerate(PREFERENCES[5])}
        entry = record_for(5, "Poi Kaikala", 0, 11, 25, [words[WORDS[5][0]]],
                           sorted([words[WORDS[5][1]], words[WORDS[5][2]]]), 1380)
        source = rb.Source(rb.FROM_BACKUP, 0, "the game's own copy Virtual Villagers - New Believers21.ldw", [entry])
        before = sorted(p for p in self.folder.rglob("*"))
        with mock.patch("vv_revive_backfill.sources", return_value=[source]):
            run = md.dry_run(self.folder, 5, 1)
        self.assertEqual(sorted(p for p in self.folder.rglob("*")), before, "nothing written")
        self.assertEqual(len(run.records), 1)
        self.assertIn("Name: Poi Kaikala", run.records[0])
        self.assertEqual(run.snapshots, ["Poi Kaikala: the game's own copy Virtual Villagers - New Believers21.ldw"])


if __name__ == "__main__":
    unittest.main()
