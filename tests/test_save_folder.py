"""The save root a patched copy uses (src/vv_save_folder.py; docs/wip/custom-save-folder-plan.md).

Every folder here is under a temporary folder: nothing reads or writes the real Documents.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import patcher_files  # noqa: E402
import vv_save_folder as sf  # noqa: E402


class StemTests(unittest.TestCase):
    def test_the_stem_ends_at_the_first_dot_as_the_engine_cuts_it(self) -> None:
        self.assertEqual(sf.exe_stem("Virtual Villagers.exe"), "Virtual Villagers")
        self.assertEqual(sf.exe_stem(r"C:\Games\VV\Virtual Villagers - Modded 1.5.exe"),
                         "Virtual Villagers - Modded 1")
        self.assertEqual(sf.exe_stem("a.b.c.exe"), "a")
        self.assertEqual(sf.exe_stem("NoDot"), "NoDot")


class ChoiceFileTests(unittest.TestCase):
    def test_the_default_is_documents(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "Virtual Villagers.exe"
            docs = Path(temp) / "Docs"
            self.assertEqual(sf.read_choice(exe), sf.Choice(None))
            self.assertEqual(sf.save_folder_for(exe, docs), docs / "LDW" / "Virtual Villagers")

    def test_a_chosen_root_holds_ldw_and_the_stem(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "Game" / "Virtual Villagers - The Lost Children.1.exe"
            target = sf.write_choice(exe.parent / patcher_files.PATCHER_FILES_FOLDER, r"D:\My Saves\\")
            self.assertEqual(target, patcher_files.long_path(sf.choice_path(exe)))
            self.assertEqual(sf.read_choice(exe), sf.Choice(Path(r"D:\My Saves")))
            self.assertEqual(sf.save_folder_for(exe, Path(temp) / "Docs"),
                             Path(r"D:\My Saves") / "LDW" / "Virtual Villagers - The Lost Children")
            self.assertFalse(target.with_name(target.name + ".tmp").exists())

    def test_an_empty_folder_line_is_the_default(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "x.exe"
            sf.write_choice(exe.parent / patcher_files.PATCHER_FILES_FOLDER, None)
            self.assertEqual(sf.read_choice(exe), sf.Choice(None))

    def test_parsing_matches_the_native_reader(self) -> None:
        cases = {
            b"\xef\xbb\xbfversion=1\r\nfolder=E:\\Saves\r\n": sf.Choice(Path(r"E:\Saves")),
            b"; note\n\n  version=1\nFOLDER=E:\n": sf.Choice(Path("E:\\")),
            b"version=1\nfolder=\\\\nas\\share\\vv\n": sf.Choice(Path(r"\\nas\share\vv")),
            "version=1\nfolder=E:\\Spiele\\Dörfer\n".encode(): sf.Choice(Path("E:\\Spiele\\Dörfer")),
            b"version=1\nfolder=   \n": sf.Choice(None),
            b"version=1\nother=2\nfolder=F:\\a\n": sf.Choice(Path(r"F:\a")),
        }
        unusable = [
            b"",                                   # no version
            b"folder=E:\\Saves\n",                 # no version
            b"version=2\nfolder=E:\\Saves\n",      # a later version
            b"version=1\n",                        # no folder line
            b"version=x\nfolder=E:\\Saves\n",
            b"version=1\nfolder=Saves\n",          # relative
            b"version=1\nfolder=\\\\?\\E:\\x\n",   # a device path
            b"version=1\nfolder=E:\\a|b\n",
            b"version=1\nfolder=E:\\\xff\n",       # not UTF-8
            b"version=1\nfolder=E:\\" + b"a" * 200 + b"\n",
        ]
        for data, expected in cases.items():
            with self.subTest(data=data):
                self.assertEqual(sf.parse_choice(data), expected)
        for data in unusable:
            with self.subTest(data=data):
                self.assertFalse(sf.parse_choice(data).usable)

    def test_the_root_limit_matches_the_native_header(self) -> None:
        header = (ROOT / "native" / "vvfp_save_folder" / "save_root.h").read_text(encoding="utf-8")
        self.assertIn(f"#define SAVE_ROOT_LIMIT {sf.ROOT_LIMIT}\n", header)
        self.assertIn(f"#define SAVE_ROOT_VERSION {sf.CHOICE_VERSION}\n", header)
        loader = (ROOT / "native" / "vvfp_startup" / "vvfp_startup.c").read_text(encoding="utf-8")
        self.assertIn(f'SAVE_FOLDER_CHOICE[] = "{sf.CHOICE_FILE}";', loader)

    def test_the_choice_file_is_a_patcher_setting(self) -> None:
        self.assertIn(sf.CHOICE_FILE, patcher_files.PATCHER_SETTINGS)


class FindersTests(unittest.TestCase):
    def tearDown(self) -> None:
        sf.remember_roots([])

    def test_remembered_roots_are_searched_after_documents(self) -> None:
        docs = Path(r"X:\Docs")
        self.assertEqual(sf.ldw_folders(docs), [docs / "LDW"])
        sf.remember_roots([r"D:\My Saves", "D:/My Saves/", "relative", r"E:\x"])
        self.assertEqual(sf.ldw_folders(docs),
                         [docs / "LDW", Path(r"D:\My Saves\LDW"), Path(r"E:\x\LDW")])

    def test_find_save_folders_lists_a_custom_roots_folders_too(self) -> None:
        import vv_save_backup
        with tempfile.TemporaryDirectory() as temp:
            docs = Path(temp) / "Docs"
            custom = Path(temp) / "Custom"
            (docs / "LDW" / "Virtual Villagers - Modded").mkdir(parents=True)
            (custom / "LDW" / "Virtual Villagers - Modded 256").mkdir(parents=True)
            (custom / "LDW" / "Virtual Villagers").mkdir(parents=True)
            self.assertEqual(vv_save_backup.find_save_folders("Virtual Villagers", docs),
                             [docs / "LDW" / "Virtual Villagers - Modded"])
            sf.remember_roots([custom])
            found = vv_save_backup.find_save_folders("Virtual Villagers", docs)
            self.assertEqual(sorted(found), sorted([docs / "LDW" / "Virtual Villagers - Modded",
                                                    custom / "LDW" / "Virtual Villagers - Modded 256"]))


class CompanionLogTests(unittest.TestCase):
    def test_the_last_problem_is_the_logs_last_line(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "Game" / "Virtual Villagers.exe"
            files = exe.parent / patcher_files.PATCHER_FILES_FOLDER
            files.mkdir(parents=True)
            self.assertIsNone(sf.last_problem(exe))
            (files / sf.LOG_FILE).write_text("2026-12-11 10:00:00  first\r\n2026-12-11 11:00:00  second\r\n\r\n",
                                             encoding="utf-8")
            self.assertEqual(sf.last_problem(exe), "2026-12-11 11:00:00  second")

    def test_the_log_is_named_after_the_companion(self) -> None:
        self.assertEqual(sf.LOG_FILE, Path(sf.CHOICE_FILE).stem + " Log.txt")

    def test_a_save_folder_finds_its_exe_by_the_engines_cut(self) -> None:
        import vv_game_mechanics
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp) / "Virtual Villagers - Modded 1"
            game.mkdir()
            (game / "Virtual Villagers - Modded 1.5.exe").write_bytes(b"")
            (game / "Other.exe").write_bytes(b"")
            found = vv_game_mechanics._game_exes(Path(temp) / "LDW" / "Virtual Villagers - Modded 1", [game])
            self.assertEqual([p.name for p in found], ["Virtual Villagers - Modded 1.5.exe"])


class CheckRootTests(unittest.TestCase):
    def test_a_missing_folder_is_made_and_an_ldw_folder_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root, _ = sf.check_root(Path(temp) / "New" / "Saves")
            self.assertTrue(root.is_dir())
            self.assertEqual(list(root.iterdir()), [])
            with self.assertRaises(sf.SaveRootError):
                sf.check_root(Path(temp) / "LDW")
            with self.assertRaises(sf.SaveRootError):
                sf.check_root(Path(temp) / "Game" / "Saves", game_folders=[Path(temp) / "Game"])
        import os
        if os.environ.get("ProgramFiles"):
            with self.assertRaises(sf.SaveRootError):
                sf.check_root(Path(os.environ["ProgramFiles"]) / "Virtual Villagers Saves")

    def test_a_folder_the_game_cannot_spell_is_refused(self) -> None:
        # No exact ANSI spelling and no 8.3 short name: the game's ANSI calls could not reach it.
        with tempfile.TemporaryDirectory() as temp, \
                mock.patch.object(sf, "_ansi_spellable", return_value=False):
            with self.assertRaises(sf.SaveRootError) as caught:
                sf.check_root(Path(temp) / "Saves")
            self.assertIn("short (8.3) names", str(caught.exception))
            self.assertIn("code page", str(caught.exception))

    @unittest.skipUnless(sys.platform == "win32", "Windows only")
    def test_the_ansi_test_takes_an_exact_spelling_or_a_short_name(self) -> None:
        import ctypes
        with tempfile.TemporaryDirectory() as temp:
            self.assertTrue(sf._ansi_spellable(Path(temp)))
            name = Path(temp) / "\u6751\u4eba\u305f\u3061"
            try:
                name.name.encode("mbcs", "strict")
                self.skipTest("this Windows' code page spells the name exactly")
            except UnicodeEncodeError:
                pass
            # A folder that does not exist has no short name either.
            self.assertFalse(sf._ansi_spellable(name))
            name.mkdir()
            short = ctypes.create_unicode_buffer(1024)
            n = ctypes.windll.kernel32.GetShortPathNameW(str(name), short, 1024)
            self.assertEqual(sf._ansi_spellable(name), 0 < n < 1024 and short.value.isascii())

    def test_a_folder_that_cannot_be_written_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temp, \
                mock.patch.object(Path, "write_bytes", side_effect=PermissionError(13, "Access is denied")):
            with self.assertRaises(sf.SaveRootError) as caught:
                sf.check_root(Path(temp) / "Saves")
            self.assertIn("could not save in that folder", str(caught.exception))

    def test_a_onedrive_folder_is_allowed_with_a_note(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            _, warnings = sf.check_root(Path(temp) / "OneDrive" / "Saves")
            self.assertTrue(any("Cloud syncing" in w for w in warnings))
            _, warnings = sf.check_root(Path(temp) / "Plain")
            self.assertFalse(any("Cloud syncing" in w for w in warnings))


RECORD = ROOT / "data" / "save_folder_companion.json"


@unittest.skipUnless(RECORD.is_file(), "VVFP Save Folder.dll and its record are built and pinned on the main PC")
class PatcherTests(unittest.TestCase):
    """The patcher ships the companion with every build that ships a companion, and writes the choice only when
    the patch was given one."""

    def setUp(self) -> None:
        import vv_fun_patcher as vfp
        self.vfp = vfp
        self.addCleanup(vfp.set_save_folder_choice, None)

    def rows(self, *destinations: str):
        return [self.vfp.Record({"id": f"vv1_row{i}", "companion_files": [{"destination": d}]})
                for i, d in enumerate(destinations)]

    def shipped(self, rows) -> list[str]:
        return [item["destination"] for row in rows for item in row.raw.get("companion_files", [])]

    def test_it_rides_with_the_first_row_that_ships_a_companion_once(self) -> None:
        vfp = self.vfp
        self.assertEqual(self.shipped(vfp._attach_save_folder("vv1", self.rows("Images/x.png"))), ["Images/x.png"])
        rows = vfp._attach_save_folder("vv1", self.rows("Images/x.png", "VVFP A.dll", "VVFP B.dll"))
        self.assertEqual(self.shipped(rows).count(vfp.SAVE_FOLDER_DLL), 1)
        self.assertTrue(rows[1].raw.get("_save_folder_carrier"))
        self.assertEqual(vfp._attach_save_folder("vv1", rows), rows)
        everything = vfp._attach_automatic_companions("vv1", self.rows("VVFP A.dll"))
        self.assertIn(vfp.SAVE_FOLDER_DLL, self.shipped(everything))
        self.assertIn(vfp.STARTUP_LOADER_DLL, self.shipped(everything))

    def test_the_record_pins_the_committed_dll(self) -> None:
        import hashlib
        record = self.vfp._save_folder_companion()
        self.assertEqual(record["destination"], self.vfp.SAVE_FOLDER_DLL)
        self.assertEqual(hashlib.sha256((ROOT / record["source"]).read_bytes()).hexdigest().upper(),
                         record["sha256"])

    def test_the_choice_is_written_only_when_given(self) -> None:
        vfp = self.vfp
        rows = vfp._attach_save_folder("vv1", self.rows("VVFP A.dll"))
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            choice = out / patcher_files.PATCHER_FILES_FOLDER / sf.CHOICE_FILE
            vfp._write_save_folder_choice(out, rows)
            self.assertFalse(choice.exists())
            vfp.set_save_folder_choice(r"E:\Saves\\")
            vfp._write_save_folder_choice(out, rows)
            self.assertEqual(sf.parse_choice(choice.read_bytes()), sf.Choice(Path(r"E:\Saves")))
            vfp.set_save_folder_choice("")
            vfp._write_save_folder_choice(out, rows)
            self.assertEqual(sf.parse_choice(choice.read_bytes()), sf.Choice(None))
        with self.assertRaises(vfp.PatcherError):
            vfp.set_save_folder_choice("relative")


if __name__ == "__main__":
    unittest.main()
