"""The Skin Tones window's people and rules (src/vv_skin_tones_everyone.py): everyone who ever lived in the village, each
found where "VVFP Skin Tones.dll" finds them, the whole-generation Set and Random, and Apply.

The owner, 2026-12-08: "Are there settings to give everyone who ever existed in the village skin tones?" -- yes, like
Virtual Families' Skin Tones window.  tests/test_skin_tone_draws.py runs the real DLL on the files Apply writes.
"""
from __future__ import annotations

import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_genealogy as gen  # noqa: E402
import vv_last_names as ln  # noqa: E402
import vv_skin_tones as st  # noqa: E402
import vv_skin_tones_everyone as everyone  # noqa: E402
from test_last_names_rename import LOGS, TABLE, entry  # noqa: E402

SAVE = "Virtual Villagers - The Secret City1.ldw"


class NoGame:
    def __init__(self, running=()):
        self.running = list(running)

    def find(self, exe):
        return self.running


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.people = [entry("Ago", 0, 1, 7, 8), entry("Aipi", 1, 50, 2, 2),
                       entry("Kid", 0, 50, 9, 9, father=("Ago", 7, 8), mother=("Aipi", 2, 2))]
        self.data = b"ldwg" + bytes(TABLE - 4) + b"".join(self.people) + bytes(64)
        (self.folder / SAVE).write_bytes(self.data)
        self.log("Deaths", "Virtual Villagers 3 Deaths Log 1.txt",
                 "Death 1\n  Name: Old\n  Head: 1\n  Body: 1\n  Age at death: 1250\n  Skin tone: Deep brown\n\n"
                 "Disappeared\n  Name: Gone\n  Head: 3\n  Body: 4\n\n"
                 "Death 2\n  Name: Ago\n  Head: 7\n  Body: 8\n  Age at death: 2000\n\n")

    def tearDown(self):
        self.tmp.cleanup()

    def log(self, sub: str, name: str, text: str) -> Path:
        path = self.folder / LOGS / sub / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(("Village: Tribe (Save 1)\n" + text).replace("\n", "\r\n").encode())
        return path

    def identity(self, k: int) -> int:
        return ln._store_identity(3, self.data, ln._entries(3, self.data)[k], ln.FIELDS[3])

    def tones(self, kept: dict, roster=None) -> Path:
        """The DLL's file: `kept` {identity: tone} at places 0, 1, ...; the roster the living (Ago, Aipi, Kid)."""
        count = 150
        ids, values, births = [0] * count, [0] * count, [0] * count
        for k, (ident, tone) in enumerate(kept.items()):
            ids[k], values[k], births[k] = ident, tone, tone & 0x0F if 1 <= tone & 0x0F <= 10 else 0
        if roster is None:
            roster = [self.identity(k) for k in range(3)] + [0] * (count - 3)
        path = everyone.main_path(self.folder, 1)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(st.pack(3, roster, ids, values, births))
        return path

    def entry_of(self, people, name):
        return next(e for e in people.entries if e.name == name)


class WhoIsListed(Base):
    def test_everyone_found_where_the_dll_finds_them(self):
        self.tones({self.identity(0): 5 | (3 << 4)})            # Ago, carrying a baby of tone 3
        people = everyone.load(self.folder, 3, 1)
        names = {e.name for e in people.entries}
        self.assertTrue({"Ago", "Aipi", "Kid", "Old", "Gone"} <= names, names)
        ago, aipi = self.entry_of(people, "Ago"), self.entry_of(people, "Aipi")
        self.assertEqual((ago.tone, ago.index, ago.created, ago.living), (5, 0, False, True))
        self.assertEqual((aipi.tone, aipi.created, aipi.reason), (0, True, ""), "no entry yet: one is made for her")
        self.assertEqual(aipi.identity, self.identity(1))
        old = self.entry_of(people, "Old")
        self.assertEqual((old.living, old.key, old.tone, old.status), (False, (b"Old", 1250, 1, 1), 8, "Died"))
        gone = self.entry_of(people, "Gone")
        self.assertEqual((gone.key, gone.status), ((b"Gone", -1, 3, 4), "Disappeared"))
        self.assertTrue(self.entry_of(people, "Kid").generation > ago.generation)

    def test_the_grayed_and_why(self):
        """Two of the dead the records keep apart (namesakes by their own births) with one name and the same
        looks: neither is guessed at."""
        import dataclasses
        from unittest import mock
        self.tones({self.identity(0): 5})
        real = gen.load_village

        def with_namesake(*args, **kwargs):
            v = real(*args, **kwargs)
            old = next(p for p in v.people.values() if p.name == "Old")
            pid = max(v.people) + 1
            v.people[pid] = dataclasses.replace(old, id=pid)
            return v
        with mock.patch.object(gen, "load_village", with_namesake):
            people = everyone.load(self.folder, 3, 1)
        olds = [e for e in people.entries if e.name == "Old"]
        self.assertEqual([e.reason for e in olds], [everyone.SAME_LOOKS] * 2)
        self.assertEqual(self.entry_of(people, "Gone").reason, "")

    def test_no_file_yet_grays_the_living_only(self):
        people = everyone.load(self.folder, 3, 1)
        self.assertEqual(self.entry_of(people, "Ago").reason, everyone.NOT_KEPT_YET)
        self.assertEqual(self.entry_of(people, "Old").reason, "")

    def test_another_villages_file(self):
        self.tones({self.identity(0): 5}, roster=[111, 222, 333] + [0] * 147)
        self.assertEqual(self.entry_of(everyone.load(self.folder, 3, 1), "Ago").reason, everyone.OTHER_VILLAGE)

    def test_two_entries_for_one_villager(self):
        self.tones({self.identity(0): 5})
        path = everyone.main_path(self.folder, 1)
        game, roster, ids, values, births = st.unpack(path.read_bytes())
        ids, values = list(ids), list(values)
        ids[5], values[5] = self.identity(0), 7
        path.write_bytes(st.pack(game, roster, ids, values, births))
        self.assertEqual(self.entry_of(everyone.load(self.folder, 3, 1), "Ago").reason, everyone.TWO_ENTRIES)

    def test_two_living_of_one_identity(self):
        self.people.append(entry("Ago", 0, 1, 7, 8))
        self.data = b"ldwg" + bytes(TABLE - 4) + b"".join(self.people) + bytes(64)
        (self.folder / SAVE).write_bytes(self.data)
        self.tones({self.identity(0): 5})
        people = everyone.load(self.folder, 3, 1)
        agos = [e for e in people.entries if e.name == "Ago"]
        self.assertEqual(len(agos), 2)
        self.assertTrue(all(e.reason == everyone.SHARED_IDENTITY for e in agos))


class WholeGeneration(Base):
    def test_set_and_random_reach_everyone_but_the_hand_set_and_grayed(self):
        self.tones({self.identity(0): 5})
        people = everyone.load(self.folder, 3, 1)
        g = self.entry_of(people, "Old").generation
        members = people.of_generation(g)
        settable = {e.pid for e in members if e.settable}
        grayed = {e.pid for e in members if not e.settable}
        hand = {next(iter(settable))}
        got = everyone.plan_generation(people, g, 9, hand)
        self.assertEqual(set(got), settable - hand)
        self.assertEqual(set(got.values()), {9})
        self.assertFalse(set(got) & grayed)
        rolled = everyone.plan_generation(people, g, everyone.RANDOM, set(), random.Random(4))
        self.assertEqual(set(rolled), settable)
        self.assertTrue(all(t in st.scale(3) for t in rolled.values()))
        with self.assertRaises(ValueError):
            everyone.plan_generation(people, g, 11, set())

    def test_random_rolls_every_tone(self):
        rng = random.Random(1)
        self.assertEqual({everyone.random_tone(3, rng) for _ in range(500)}, set(st.scale(3)))


class Files(Base):
    def test_the_living_in_place_and_made_and_the_departed(self):
        self.tones({self.identity(0): 5 | (3 << 4)})
        people = everyone.load(self.folder, 3, 1)
        ago, aipi, old = (self.entry_of(people, n) for n in ("Ago", "Aipi", "Old"))
        main, departed = everyone.new_files(people, {ago.pid: 9, aipi.pid: st.TONE_GAMES_OWN, old.pid: 2})
        game, roster, ids, values, births = st.unpack(main)
        before = st.unpack(people.main)
        self.assertEqual(values[0], 9 | (3 << 4), "the baby's tone kept")
        self.assertEqual(births[0], 5, "the birth tone kept")
        k = aipi.index
        self.assertEqual((ids[k], values[k], births[k]), (self.identity(1), st.TONE_GAMES_OWN, 0))
        self.assertEqual(roster, before[1], "the roster is the DLL's")
        for i in range(150):
            if i not in (0, k):
                self.assertEqual((ids[i], values[i], births[i]), (before[2][i], before[3][i], before[4][i]))
        # the DLL's lookups find each: by identity (st.tones_by_identity) and by name, looks and age
        self.assertEqual(st.tones_by_identity(main)[self.identity(1)], 0, "Default/Base Game draws the game's art")
        _g, gone = st.unpack_departed(departed)
        self.assertEqual(st.departed_tone(gone, b"Old", 1250, 1, 1), 2)
        self.assertEqual(st.departed_tone(gone, b"Old", -1, 1, 1), 2)
        self.assertEqual(st.departed_tone(gone, b"Old", 1250, 1, 2), 0)

    def test_a_grayed_person_is_refused(self):
        people = everyone.load(self.folder, 3, 1)
        with self.assertRaises(everyone.SkinTonesError):
            everyone.new_files(people, {self.entry_of(people, "Ago").pid: 3})

    def test_departed_round_trip(self):
        e = [st.Departed(b"A", 5, 1, 2, 3, 3, 1), st.Departed(b"B" * 31, -1, 0, 0, 15, 0, 0)]
        self.assertEqual(st.unpack_departed(st.pack_departed(4, e)), (4, e))
        with self.assertRaises(ValueError):
            st.pack_departed(4, [st.Departed(b"B" * 32, -1, 0, 0, 15)])
        with self.assertRaises(ValueError):
            st.unpack_departed(st.pack_departed(4, e)[:-1])


class Apply(Base):
    def test_apply_backs_up_writes_and_logs(self):
        self.tones({self.identity(0): 5})
        self.log("Births and Conceptions", "Virtual Villagers 3 Births and Conceptions Log 1.txt",
                 "Arrived 1\n  Name: Ago\n  Head: 7\n  Body: 8\n  How: Founder\n\n")
        people = everyone.load(self.folder, 3, 1)
        ago, aipi, old = (self.entry_of(people, n) for n in ("Ago", "Aipi", "Old"))
        done = everyone.apply(people, {ago.pid: 9, aipi.pid: 2, old.pid: 4, self.entry_of(people, "Kid").pid: 3},
                              NoGame())
        self.assertEqual(len(done.changed), 4)
        self.assertTrue(done.backup and done.backup.is_dir() and (done.backup / SAVE).is_file())
        text = done.log.read_bytes().decode("cp1252").replace("\r\n", "\n")
        self.assertIn("Appearance changed\n  Name: Ago\n  Old head: 7\n  Old body: 8\n  New head: 7\n  New body: 8\n"
                      "  Old skin tone: Copper\n  New skin tone: Dark\n  Changed by: Skin Tones window\n", text)
        self.assertIn("  Name: Aipi\n", text)
        self.assertIn("  Old skin tone: (none)\n  New skin tone: Fair\n", text, "a first tone")
        self.assertIn("  Name: Old\n  Old head: 1\n  Old body: 1\n  New head: 1\n  New body: 1\n"
                      "  Old skin tone: Deep brown\n  New skin tone: Light olive\n", text)
        # read again: everyone as set, the Family Tree too
        again = everyone.load(self.folder, 3, 1)
        self.assertEqual([self.entry_of(again, n).tone for n in ("Ago", "Aipi", "Old")], [9, 2, 4])
        v = gen.load_village(self.folder, 3, 1)
        self.assertEqual(next(p for p in v.known() if p.name == "Old").skin_tone, 4, "the tree draws the window's")
        self.assertEqual(next(p for p in v.known() if p.name == "Aipi").skin_tone, 2)

    def test_refused_while_the_game_runs(self):
        self.tones({self.identity(0): 5})
        people = everyone.load(self.folder, 3, 1)
        before = everyone.main_path(self.folder, 1).read_bytes()
        with self.assertRaises(everyone.SkinTonesError) as caught:
            everyone.apply(people, {self.entry_of(people, "Ago").pid: 9}, NoGame([123]))
        self.assertIn("running", str(caught.exception))
        self.assertEqual(everyone.main_path(self.folder, 1).read_bytes(), before)
        self.assertFalse((self.folder / "Backups").exists())

    def test_refused_when_the_file_changed_underneath(self):
        self.tones({self.identity(0): 5})
        people = everyone.load(self.folder, 3, 1)
        self.tones({self.identity(0): 6})                   # the game wrote it meanwhile
        with self.assertRaises(everyone.FilesChanged):
            everyone.apply(people, {self.entry_of(people, "Ago").pid: 9}, NoGame())
        self.assertEqual(st.tones_by_identity(everyone.main_path(self.folder, 1).read_bytes())[self.identity(0)], 6)

    def test_nothing_to_do_writes_nothing(self):
        self.tones({self.identity(0): 5})
        people = everyone.load(self.folder, 3, 1)
        done = everyone.apply(people, {self.entry_of(people, "Ago").pid: 5}, NoGame())
        self.assertEqual(done.changed, [])
        self.assertFalse((self.folder / "Backups").exists())


if __name__ == "__main__":
    unittest.main()
