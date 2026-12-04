"""The skin tone in the Family Tree Maker and the villager info tab (src/vv_genealogy.py, vv_family_tree.py,
vv_villager_info.py).

The owner (2026-12-03): "record skin tone in all logs / family trees / picture maker/studio / repair logs / change
appearance/original appearance / anything else related to villagers".  A living villager's tone is read from
"VVFP Skin Tones.dll"'s file for the save; a dead or gone villager's from their logs' "Skin tone:" lines.  A tone
is never guessed, and a portrait is drawn from the tone's sheet only when the Skin Tones row installed it.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_family_tree as ft  # noqa: E402
import vv_genealogy as gen  # noqa: E402
import vv_last_names as ln  # noqa: E402
import vv_skin_tones  # noqa: E402
import vv_villager_info as info  # noqa: E402
from test_last_names_rename import LOGS, TABLE, entry  # noqa: E402

SAVE = "Virtual Villagers - The Secret City1.ldw"


class ToneNames(unittest.TestCase):
    def test_every_name_reads_back(self):
        for tone in (*range(1, vv_skin_tones.TONE_COUNT + 1), vv_skin_tones.TONE_GAMES_OWN):
            name = vv_skin_tones.logged_name(tone)
            self.assertTrue(name)
            self.assertEqual(vv_skin_tones.tone_from_name(name), tone)
        self.assertEqual(vv_skin_tones.tone_from_name("Copper"), 5)
        self.assertEqual(vv_skin_tones.tone_from_name(" Default/Base Game "), vv_skin_tones.TONE_GAMES_OWN)
        for words in (None, "", "copper", "Teal", "5"):
            self.assertEqual(vv_skin_tones.tone_from_name(words), 0, words)
        self.assertEqual(vv_skin_tones.logged_name(0), "")


class TonesInTheTree(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.people = [entry("Ago", 0, 1, 7, 8), entry("Aipi", 1, 50, 2, 2),
                       entry("Kid", 0, 50, 9, 9, father=("Ago", 7, 8), mother=("Aipi", 2, 2))]
        self.data = b"ldwg" + bytes(TABLE - 4) + b"".join(self.people) + bytes(64)
        (self.folder / SAVE).write_bytes(self.data)

    def tearDown(self):
        self.tmp.cleanup()

    def identity(self, k: int) -> int:
        return ln._store_identity(3, self.data, ln._entries(3, self.data)[k], ln.FIELDS[3])

    def tones(self, game: int, kept: dict) -> None:
        count = 150
        ids, values, births = [0] * count, [0] * count, [0] * count
        for k, (ident, tone) in enumerate(kept.items()):
            ids[k], values[k] = ident, tone
        path = ln._data_file(self.folder, vv_skin_tones.FOLDER, f"{vv_skin_tones.FOLDER} - Save 1.dat")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(vv_skin_tones.pack(game, ids, ids, values, births))

    def deaths(self, text: str) -> None:
        path = self.folder / LOGS / "Deaths" / "Virtual Villagers 3 Deaths Log 1.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(("Village: Tribe (Save 1)\n" + text).replace("\n", "\r\n").encode())

    def person(self, village, name):
        return next(p for p in village.known() if p.name == name)

    def test_the_living_have_the_tone_the_dll_keeps(self):
        self.tones(3, {self.identity(0): 5, self.identity(1): vv_skin_tones.TONE_GAMES_OWN})
        v = gen.load_village(self.folder, 3, 1)
        self.assertEqual(self.person(v, "Ago").skin_tone, 5)
        self.assertEqual(self.person(v, "Aipi").skin_tone, vv_skin_tones.TONE_GAMES_OWN)
        self.assertEqual(self.person(v, "Kid").skin_tone, 0, "no tone kept: none shown")
        self.assertIn("skin tone: Copper", gen.describe_person(v, self.person(v, "Ago")))
        self.assertIn("skin tone: Default/Base Game", gen.describe_person(v, self.person(v, "Aipi")))
        self.assertNotIn("skin tone", gen.describe_person(v, self.person(v, "Kid")))

    def test_no_file_another_games_file_or_a_shared_identity_gives_none(self):
        v = gen.load_village(self.folder, 3, 1)
        self.assertEqual({p.skin_tone for p in v.known()}, {0})
        self.tones(4, {self.identity(0): 5})
        v = gen.load_village(self.folder, 3, 1)
        self.assertEqual(self.person(v, "Ago").skin_tone, 0, "another game's file is never read")
        twin = entry("Ago", 0, 1, 7, 8)
        self.data = b"ldwg" + bytes(TABLE - 4) + b"".join(self.people) + twin + bytes(64)
        (self.folder / SAVE).write_bytes(self.data)
        self.tones(3, {self.identity(0): 5})
        v = gen.load_village(self.folder, 3, 1)
        self.assertEqual({p.skin_tone for p in v.known() if p.name == "Ago"}, {0},
                         "two villagers with one identity: neither is guessed")

    def test_another_villages_file_gives_none(self):
        # Self-review of #916: a file of this game and slot whose roster is another village's (a village started
        # again, a save put back from a backup) is one the DLL keeps and never reads (hl_same_village); a namesake
        # with the same parents there is somebody else, so the tree names no tone from it.
        path = ln._data_file(self.folder, vv_skin_tones.FOLDER, f"{vv_skin_tones.FOLDER} - Save 1.dat")
        path.parent.mkdir(parents=True, exist_ok=True)
        others = [0x1111, 0x2222, 0x3333, 0x4444] + [0] * 146
        ids, values = [0] * 150, [0] * 150
        ids[4], values[4] = self.identity(0), 5          # "Ago" kept in a village whose roster is nobody here
        roster = list(others)
        roster[4] = self.identity(0)
        path.write_bytes(vv_skin_tones.pack(3, roster, ids, values, [0] * 150))
        v = gen.load_village(self.folder, 3, 1)
        self.assertEqual(self.person(v, "Ago").skin_tone, 0, "another village's file is never read")
        # The same file with this village's roster (a strict majority shared) is read.
        roster[:3] = [self.identity(0), self.identity(1), self.identity(2)]
        path.write_bytes(vv_skin_tones.pack(3, roster, ids, values, [0] * 150))
        v = gen.load_village(self.folder, 3, 1)
        self.assertEqual(self.person(v, "Ago").skin_tone, 5)

    def test_the_dead_have_the_tone_their_death_record_names(self):
        self.deaths("Death 1\n  Name: Old\n  Head: 1\n  Body: 1\n  Skin tone: Deep brown\n  Likes: a\n\n"
                    "Death 2\n  Name: Plain\n  Head: 2\n  Body: 3\n\n")
        v = gen.load_village(self.folder, 3, 1)
        self.assertEqual(self.person(v, "Old").skin_tone, vv_skin_tones.tone_from_name("Deep brown"))
        self.assertEqual(self.person(v, "Plain").skin_tone, 0, "no line: no tone")

    def test_a_log_line_never_overrides_a_living_villagers_kept_tone(self):
        self.tones(3, {self.identity(0): 5})
        self.deaths("Disappeared\n  Name: Ago\n  Head: 7\n  Body: 8\n  Skin tone: Ebony\n\n")
        v = gen.load_village(self.folder, 3, 1)
        self.assertEqual(self.person(v, "Ago").skin_tone, 5)

    def test_the_info_tab_names_the_tone(self):
        self.tones(3, {self.identity(0): 5})
        v = gen.load_village(self.folder, 3, 1)
        edits = ft.Edits()
        words = lambda pid: [" ".join(t for t, _s, _l in line) for line in info.info_lines(v, edits, pid)]
        self.assertIn("Skin tone: Copper", words(self.person(v, "Ago").id))
        self.assertFalse([w for w in words(self.person(v, "Kid").id) if "Skin tone" in w])


class TonedPortraits(unittest.TestCase):
    def test_the_toned_sheet_only_when_the_row_installed_it(self):
        import vv_skin_tone_art as art
        for game in range(1, 6):
            with self.subTest(game=game):
                man = gen.Person(1, "Ann", 3, 4, sex="Male", age=600, alive=True)
                own = ft.sheet_name(game, man)
                with tempfile.TemporaryDirectory() as tmp:
                    (Path(tmp) / own).write_bytes(b"")
                    present = ft.sheets_present(game, Path(tmp))
                    man.skin_tone = 5
                    self.assertEqual(ft.sheet_name(game, man, present), own, "row off: the game's own heads")
                    (Path(tmp) / art.installed_name(5, own)).write_bytes(b"")
                    present = ft.sheets_present(game, Path(tmp))
                    self.assertIn(art.installed_name(5, own), present)
                    self.assertEqual(ft.sheet_name(game, man, present), art.installed_name(5, own))
                    self.assertEqual(ft.sheet_name(game, man), own, "nothing present given: the game's own")
                    for tone in (0, vv_skin_tones.TONE_GAMES_OWN):
                        man.skin_tone = tone
                        self.assertEqual(ft.sheet_name(game, man, present), own, tone)


if __name__ == "__main__":
    unittest.main()
