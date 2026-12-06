"""Repair Saves & Logs: Fix the Heathen puzzles (src/vv5_heathen_puzzles.py), New Believers.

The owner (2026-12-05): "puzzle heathens are immune to everything and behave as vanilla until their puzzles have been
solved"; "a repair logs toggle fixes the heathen puzzles" -- ON in Owner's Defaults, OFF elsewhere, backing up first.
The game's companion keeps them (native/vvfp_heathen_aging/puzzle_guard.inc); this row lists what a save lacks or
holds changed and asks the companion, by a request file, to make a missing one again.

Each test builds a save folder by hand (a temporary folder) -- never the owner's saves.
"""
from __future__ import annotations

import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_last_names as ln  # noqa: E402
import vv5_heathen_puzzles as hp  # noqa: E402
from test_vv5_heathen_ages import (  # noqa: E402
    AGE, FACTION, FIRST, HEALTH, PREGNANCY, PROCESSED, ROLE, STRIDE, NoGame, Running, save_bytes)

GUARD = ROOT / "native" / "vvfp_heathen_aging" / "puzzle_guard.inc"
SICK, ORANGE = 0xAC, -0x1E


def _person(name: str, role: int, age: int) -> tuple:
    return (name, 20 + role, 20 + role, 1, role, 0, [None, None, None, None, None, age])


def _save(people, solved=(), progress: dict[int, int] | None = None) -> bytearray:
    data = bytearray(save_bytes(people, solved=solved))
    for k in range(len(people)):
        struct.pack_into("<i", data, FIRST + k * STRIDE + 0x40 + HEALTH, 90)
    for puzzle, value in (progress or {}).items():
        struct.pack_into("<i", data, 0x16D30 + 8 * puzzle, value)
    return data


def _at(k: int) -> int:
    return FIRST + k * STRIDE + 0x40


class TheSurvey(unittest.TestCase):
    PEOPLE = [_person("Doc", 12, 400), _person("Sci", 14, 600), _person("Camp", 0, 500)]

    def test_missing_and_changed_roles_of_unsolved_puzzles(self):
        found = {f.role: f for f in hp.survey_save(bytes(_save(self.PEOPLE)), mommy=False)}
        self.assertEqual(sorted(found), [13, 14, 15, 16], "the Doctor is as the game made him; no Mommy puzzle")
        self.assertTrue(all(found[r].missing for r in (13, 15, 16)))
        self.assertFalse(found[14].missing)
        self.assertIn("age 600 units, the game's is 540", found[14].describe())
        self.assertEqual(found[14].name, "Sci")

    def test_the_mommy_only_with_the_restored_puzzle(self):
        found = hp.survey_save(bytes(_save(self.PEOPLE)), mommy=True)
        self.assertIn(17, [f.role for f in found if f.missing])

    def test_a_solved_puzzles_role_is_never_listed(self):
        data = _save(self.PEOPLE, solved=(16, 13), progress={5: 29})
        self.assertEqual(sorted(f.role for f in hp.survey_save(bytes(data), mommy=False)), [15, 16],
                         "The Hydroponic Farm needs 30: 29 is not solved")
        data = _save(self.PEOPLE, solved=(16, 13, 9), progress={5: 30})
        self.assertEqual(hp.survey_save(bytes(data), mommy=False), [])

    def test_a_dead_holder_is_missing_and_every_change_is_named(self):
        data = _save(self.PEOPLE)
        struct.pack_into("<i", data, _at(0) + HEALTH, 0)
        self.assertTrue(next(f for f in hp.survey_save(bytes(data), False) if f.role == 12).missing)
        data = _save(self.PEOPLE)
        struct.pack_into("<i", data, _at(0) + HEALTH, 40)
        data[_at(0) + SICK] = 1
        data[_at(0) + ORANGE] = 1
        struct.pack_into("<i", data, _at(0) + PREGNANCY, 300)
        doc = next(f for f in hp.survey_save(bytes(data), False) if f.role == 12)
        self.assertEqual(doc.changes, ["health 40, the game's is 90", "sick", "an orange or red mask", "expecting"])

    def test_the_mommys_own_infant_is_not_a_change(self):
        people = self.PEOPLE + [_person("Mom", 17, 400)]
        data = _save(people)
        struct.pack_into("<i", data, _at(3) + PREGNANCY, 390)
        self.assertNotIn(17, [f.role for f in hp.survey_save(bytes(data), mommy=True)])

    def test_the_survey_reads_only_and_needs_the_game(self):
        with tempfile.TemporaryDirectory() as d:
            save = ln.save_path(Path(d), 5, 1)
            save.write_bytes(bytes(_save(self.PEOPLE)))
            self.assertIsNone(hp.survey(Path(d), 1, []), "no game found: not offered")
            self.assertEqual(save.read_bytes(), bytes(_save(self.PEOPLE)))


class TheCompanionAgrees(unittest.TestCase):
    """The module and puzzle_guard.inc must say the same thing."""

    def test_the_request_file_and_the_stock_set_up(self):
        text = GUARD.read_text(encoding="utf-8")
        self.assertIn(f"#define PG_MAGIC 0x{hp.MAGIC:08X}u", text)
        self.assertIn('#define PG_FILE "Heathen Puzzles - Save %d.dat"', text)
        self.assertIn(f"#define PG_MOMMY_SITE 0x{hp.MOMMY_SITE:X}u", text)
        ages = [int(a) for a in re.findall(r"\{ (\d+), -?\d, \w+ \},", text)]
        self.assertEqual(ages, [hp.ROLES[r][2] for r in range(12, 18)])
        self.assertEqual(hp.request_path(Path("D"), 3).name, "Heathen Puzzles - Save 3.dat")
        self.assertEqual(hp.payload(3, [12, 16]), struct.pack("<6I", 0x31504856, 1, 5, 1, 3, (1 << 12) | (1 << 16)))

    def test_what_each_puzzle_needs_is_the_games(self):
        import vv_game_mechanics_vv5 as vv5
        for puzzle, needed in hp.NEEDED.items():
            self.assertEqual(vv5.PUZZLE_THRESHOLDS[puzzle], needed)

    def test_the_offsets_are_the_saved_entrys(self):
        self.assertEqual((hp.AGE, hp.PROCESSED, hp.HEALTH, hp.PREGNANCY, hp.FACTION, hp.ROLE),
                         (AGE, PROCESSED, HEALTH, PREGNANCY, FACTION, ROLE))

    def test_the_stock_executable_has_no_restored_mommy(self):
        from test_companion_installs_all_or_none import stock_path
        exe = stock_path(5)
        if not exe.is_file():
            self.skipTest("stock executable not present (inputs/)")
        self.assertFalse(hp.mommy_restored(exe))
        with tempfile.TemporaryDirectory() as d:
            changed = bytearray(exe.read_bytes())
            data = bytes(changed)
            pe = struct.unpack_from("<I", data, 0x3C)[0]
            table = pe + 24 + struct.unpack_from("<H", data, pe + 20)[0]
            for k in range(struct.unpack_from("<H", data, pe + 6)[0]):
                _vs, address, raw_size, raw = struct.unpack_from("<IIII", data, table + 40 * k + 8)
                rva = hp.MOMMY_SITE - hp.IMAGE_BASE
                if address <= rva < address + raw_size:
                    changed[raw + rva - address] = 0xE9
            copy = Path(d) / "game.exe"
            copy.write_bytes(bytes(changed))
            self.assertTrue(hp.mommy_restored(copy))


class TheRequest(unittest.TestCase):
    def _folder(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        ln.save_path(folder, 5, 1).write_bytes(bytes(_save(TheSurvey.PEOPLE)))
        return folder

    def _found(self, installed: bool = True) -> hp.Survey:
        return hp.Survey(installed=installed, found=hp.survey_save(bytes(_save(TheSurvey.PEOPLE)), mommy=False))

    def test_backed_up_first_then_the_missing_roles_asked_for(self):
        folder = self._folder()
        before = ln.save_path(folder, 5, 1).read_bytes()
        path, backup = hp.request(folder, 1, self._found(), processes=NoGame())
        self.assertEqual(path, hp.request_path(folder, 1))
        self.assertEqual(path.read_bytes(), hp.payload(1, [13, 15, 16]), "the missing ones only")
        self.assertTrue((folder / "Backups").is_dir() and any((folder / "Backups").iterdir()))
        self.assertTrue(Path(backup.backup_folder).is_dir(), "the backup is made before the request")
        self.assertEqual(ln.save_path(folder, 5, 1).read_bytes(), before, "nothing in the save")

    def test_refused_while_the_game_runs_or_without_the_companion(self):
        folder = self._folder()
        with self.assertRaises(hp.PuzzleFixError):
            hp.request(folder, 1, self._found(), processes=Running())
        with self.assertRaises(hp.PuzzleFixError):
            hp.request(folder, 1, self._found(installed=False), processes=NoGame())
        self.assertFalse(hp.request_path(folder, 1).exists())
        self.assertFalse((folder / "Backups").exists(), "no backup either")


class TheToggle(unittest.TestCase):
    """"a repair logs toggle fixes the heathen puzzles": ON in Owner's Defaults, OFF elsewhere."""

    def test_off_unless_saved_on(self):
        import vv_fun_patcher_gui as gui
        self.assertFalse(gui.saved_heathen_fix_puzzles({}))
        self.assertFalse(gui.saved_heathen_fix_puzzles({"heathen_fix_puzzles": 1}))
        self.assertTrue(gui.saved_heathen_fix_puzzles({"heathen_fix_puzzles": True}))
        self.assertIn(gui.HEATHEN_FIX_PUZZLES_LABEL, gui.HEATHEN_SETTINGS_TEXTS)

    def test_owners_defaults_ticks_it_and_default_patches_unticks_it(self):
        import vv_fun_patcher_gui as gui

        class Var:
            def __init__(self):
                self.value = None

            def set(self, value):
                self.value = value

            def get(self):
                return self.value

        class Stub:
            def __getattr__(self, name):
                var = Var()
                setattr(self, name, var)
                return var

        for owners in (True, False):
            stub = Stub()
            stub.heathen_fix_puzzles_var = Var()
            gui.App._set_heathen_evolution_defaults(stub, owners)
            self.assertIs(stub.heathen_fix_puzzles_var.get(), owners)


if __name__ == "__main__":
    unittest.main()
