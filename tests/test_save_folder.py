"""The save root a patched copy uses (src/vv_save_folder.py; docs/wip/custom-save-folder-plan.md).

Every folder here is under a temporary folder: nothing reads or writes the real Documents.
"""
from __future__ import annotations

import os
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


def _tree(base: Path, files: dict[str, bytes]) -> None:
    for name, data in files.items():
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def _read(base: Path) -> dict[str, bytes]:
    return {str(p.relative_to(base)): p.read_bytes() for p in sorted(base.rglob("*")) if p.is_file()}


class SwitchTests(unittest.TestCase):
    """A switch copies everything and verifies it; files already in the target are backed up first and then
    replaced or kept, as the player answers; nothing is ever deleted (the owner, 2026-12-11)."""

    GAME = "Virtual Villagers - Modded"
    IN_USE = {
        "Virtual Villagers0.ldw": b"slot zero, in use",
        "Virtual Villagers1.ldw": b"slot one, in use",
        "ldwLog.txt": b"the game's log",
        "Virtual Villagers Fun Patcher/Save 1/Data/notes.dat": b"patcher data",
    }

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.source = base / "Documents" / "LDW" / self.GAME
        self.destination = base / "D" / "My Saves" / "LDW" / self.GAME
        _tree(self.source, self.IN_USE)

    def test_everything_is_copied_and_verified_and_the_originals_stay(self) -> None:
        plan = sf.plan_switch(self.source, self.destination)
        self.assertEqual(plan.clashes, [])
        result = sf.apply_switch(plan)
        self.assertEqual(_read(self.destination), _read(self.source))
        self.assertEqual(_read(self.source), {k.replace("/", "\\"): v for k, v in self.IN_USE.items()})
        self.assertEqual(len(result.copied), 4)
        self.assertIsNone(result.backup)
        self.assertFalse((self.destination.parent / sf.BACKUPS).exists())

    def test_files_already_there_are_backed_up_then_replaced(self) -> None:
        _tree(self.destination, {"Virtual Villagers0.ldw": b"slot zero, already there", "other.txt": b"theirs"})
        now = __import__("datetime").datetime(2026, 12, 11, 9, 5)
        plan = sf.plan_switch(self.source, self.destination, now=now)
        self.assertEqual([str(p) for p in plan.clashes], [f"{self.GAME}\\Virtual Villagers0.ldw"])
        self.assertEqual(plan.backup, self.destination.parent / "Save Folder Backups"
                         / f"{self.GAME} 2026-12-11 09-05")
        result = sf.apply_switch(plan, sf.KEEP_COPIED)
        # The backup keeps the files as they were laid out under LDW.
        self.assertEqual((plan.backup / self.GAME / "Virtual Villagers0.ldw").read_bytes(), b"slot zero, already there")
        self.assertEqual((self.destination / "Virtual Villagers0.ldw").read_bytes(), b"slot zero, in use")
        self.assertEqual((self.destination / "other.txt").read_bytes(), b"theirs")
        self.assertEqual(result.backup, plan.backup)
        self.assertEqual(result.kept, [])

    def test_keeping_the_ones_already_there_still_backs_them_up(self) -> None:
        _tree(self.destination, {"Virtual Villagers0.ldw": b"slot zero, already there"})
        plan = sf.plan_switch(self.source, self.destination)
        result = sf.apply_switch(plan, sf.KEEP_EXISTING)
        self.assertEqual((self.destination / "Virtual Villagers0.ldw").read_bytes(), b"slot zero, already there")
        self.assertEqual((plan.backup / self.GAME / "Virtual Villagers0.ldw").read_bytes(), b"slot zero, already there")
        self.assertEqual((self.destination / "Virtual Villagers1.ldw").read_bytes(), b"slot one, in use")
        self.assertEqual([str(p) for p in result.kept], [f"{self.GAME}\\Virtual Villagers0.ldw"])

    def test_a_second_backup_in_the_same_minute_gets_its_own_folder(self) -> None:
        _tree(self.destination, {"Virtual Villagers0.ldw": b"x"})
        now = __import__("datetime").datetime(2026, 12, 11, 9, 5)
        first = sf.plan_switch(self.source, self.destination, now=now)
        sf.apply_switch(first)
        second = sf.plan_switch(self.source, self.destination, now=now)
        self.assertEqual(second.backup.name, f"{self.GAME} 2026-12-11 09-05 (2)")

    def test_a_file_that_does_not_verify_stops_the_switch(self) -> None:
        plan = sf.plan_switch(self.source, self.destination)
        real = sf._digest

        def digest(path):
            size, value = real(path)
            return (size, "different") if Path(path).name == "ldwLog.txt" and "My Saves" in str(path) else (size, value)

        logged: list[str] = []
        with mock.patch.object(sf, "_digest", side_effect=digest):
            with self.assertRaises(sf.SwitchError) as caught:
                sf.apply_switch(plan, log=logged.extend)
        self.assertIn("NOT changed", str(caught.exception))
        self.assertIn("ldwLog.txt", str(caught.exception))
        self.assertTrue(any("failed to copy" in line for line in logged))
        self.assertEqual(_read(self.source), {k.replace("/", "\\"): v for k, v in self.IN_USE.items()})

    def test_the_question_lists_each_family_with_dates(self) -> None:
        _tree(self.destination, {"Virtual Villagers0.ldw": b"x",
                                 "Virtual Villagers Fun Patcher/Save 1/Data/notes.dat": b"y"})
        lines = sf.clash_lines(sf.plan_switch(self.source, self.destination))
        self.assertEqual(len(lines), 2)
        self.assertTrue(any(line.startswith("Virtual Villagers0.ldw: being copied 20") and "already there 20" in line
                            for line in lines), lines)
        self.assertIn("Virtual Villagers Fun Patcher\\ (1 file)", lines)

    def test_the_backups_are_never_a_save_folder(self) -> None:
        backup = self.destination.parent / sf.BACKUPS / f"{self.GAME} 2026-12-11 09-05"
        self.assertTrue(sf.is_backup_folder(backup))
        self.assertTrue(sf.is_backup_folder(self.destination.parent / sf.BACKUPS))
        self.assertFalse(sf.is_backup_folder(self.destination))
        _tree(backup, {"Virtual Villagers0.ldw": b"old"})
        sf.remember_roots([self.destination.parent.parent])
        self.addCleanup(sf.remember_roots, [])
        import vv_save_backup
        found = vv_save_backup.find_save_folders("Virtual Villagers", self.source.parent.parent)
        self.assertTrue(found)
        self.assertFalse(any(sf.is_backup_folder(f) for f in found))

    def test_the_switch_log_keeps_every_line(self) -> None:
        exe = Path(self.temp.name) / "Game" / "Virtual Villagers - Modded.exe"
        sf.switch_log(exe, ["one", "two"])
        sf.switch_log(exe, ["three"])
        log = exe.parent / patcher_files.PATCHER_FILES_FOLDER / sf.SWITCH_LOG
        self.assertEqual([line.split("  ", 1)[1] for line in log.read_text(encoding="utf-8").splitlines()],
                         ["one", "two", "three"])


class WindowLayoutTests(unittest.TestCase):
    """The window shows both scroll bars, always, and can be resized (the owner, 2026-12-12: "just mainly windows
    dialogues"; src/scroll_both.py, shared by the LDW patchers).  Its message boxes stay plain."""

    def test_both_bars_always_and_resizable(self) -> None:
        import tkinter as tk
        from tkinter import ttk
        import scroll_both
        import vv_save_folder_window as window
        try:
            app = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"no display: {exc}")
        self.addCleanup(app.destroy)
        app.geometry("1x1+-3000+-3000")        # shown (a dialog of a withdrawn window is never mapped), off screen
        with mock.patch.object(window, "ships_companion", return_value=True):
            window.open_save_folder(app)
        dialog = next(w for w in app.winfo_children() if isinstance(w, tk.Toplevel))
        for _ in range(3):
            app.update()
        area = next(w for w in dialog.winfo_children() if isinstance(w, scroll_both.ScrollFrame))
        for bar in (area.vbar, area.hbar):
            self.assertTrue(bar.winfo_ismapped(), bar.cget("orient"))
            self.assertFalse(bar.live, bar.cget("orient"))          # grayed: everything fits at the opening size
        self.assertEqual(tuple(bool(x) for x in dialog.resizable()), (True, True))
        width, height = dialog.winfo_width(), dialog.winfo_height()
        self.assertEqual(dialog.minsize(), (min(width, max(scroll_both.MIN_WIDTH, width // 3)),
                                            min(height, max(scroll_both.MIN_HEIGHT, height // 3))))
        # Every button, Copy Everything Here Now included, is inside the scrolling area.
        buttons = []
        stack = [area.inner]
        while stack:
            widget = stack.pop()
            stack.extend(widget.winfo_children())
            if isinstance(widget, ttk.Button):
                buttons.append(widget.cget("text"))
        self.assertIn(window.COPY_NOW, buttons)
        self.assertIn("Close", buttons)
        dialog.geometry("300x200")
        for _ in range(3):
            app.update()
        self.assertTrue(area.vbar.live)
        self.assertTrue(area.hbar.live)


class WindowSwitchTests(unittest.TestCase):
    """The choice file is written only after the copy verified; Cancel and failures switch nothing."""

    def setUp(self) -> None:
        import vv_save_folder_window as window
        self.window = window
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.exe = base / "Game" / "Virtual Villagers - Modded.exe"
        (self.exe.parent / patcher_files.PATCHER_FILES_FOLDER).mkdir(parents=True)
        self.exe.write_bytes(b"")
        self.documents = base / "Documents"
        _tree(self.documents / "LDW" / "Virtual Villagers - Modded", {"Virtual Villagers0.ldw": b"in use"})
        self.root = base / "Picked"
        patches = [mock.patch.object(window, "ships_companion", return_value=True),
                   mock.patch.object(window, "game_running", return_value=False),
                   mock.patch.object(sf, "documents_folder", return_value=self.documents),
                   mock.patch.object(window.messagebox, "showinfo"),
                   mock.patch.object(window.messagebox, "showerror"),
                   mock.patch.object(window.messagebox, "askokcancel", return_value=True),
                   mock.patch.object(window.messagebox, "askyesnocancel",
                                     side_effect=AssertionError("an unexpected question"))]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def choice(self) -> Path:
        return self.exe.parent / patcher_files.PATCHER_FILES_FOLDER / sf.CHOICE_FILE

    def test_a_switch_copies_then_writes_the_choice(self) -> None:
        remembered: list[Path] = []
        self.assertTrue(self.window.change(None, self.exe, str(self.root), remembered.append))
        self.assertEqual((self.root / "LDW" / "Virtual Villagers - Modded" / "Virtual Villagers0.ldw").read_bytes(),
                         b"in use")
        self.assertEqual(sf.read_choice(self.exe).root, self.root)
        self.assertEqual(remembered, [self.root])
        # And back to Documents: the folder in use (the picked one) is copied back the same way.
        (self.root / "LDW" / "Virtual Villagers - Modded" / "Virtual Villagers1.ldw").write_bytes(b"new slot")
        (self.root / "LDW" / "Virtual Villagers - Modded" / "Virtual Villagers0.ldw").write_bytes(b"played on")
        # Documents still holds the original slot 0: one question, answered "use the ones being copied".
        with mock.patch.object(self.window.messagebox, "askyesnocancel", return_value=True) as asked:
            self.assertTrue(self.window.change(None, self.exe, None, remembered.append))
        self.assertEqual(asked.call_count, 1)
        self.assertEqual((self.documents / "LDW" / "Virtual Villagers - Modded" / "Virtual Villagers1.ldw")
                         .read_bytes(), b"new slot")
        backups = list((self.documents / "LDW" / sf.BACKUPS).iterdir())
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "Virtual Villagers - Modded" / "Virtual Villagers0.ldw").read_bytes(),
                         b"in use")
        self.assertEqual((self.documents / "LDW" / "Virtual Villagers - Modded" / "Virtual Villagers0.ldw")
                         .read_bytes(), b"played on")
        self.assertIsNone(sf.read_choice(self.exe).root)
        self.assertEqual(sf.read_choice(self.exe).previous, str(self.root))

    def test_files_already_there_and_identical_ask_nothing(self) -> None:
        _tree(self.root / "LDW" / "Virtual Villagers - Modded", {"Virtual Villagers0.ldw": b"in use"})
        self.assertTrue(self.window.change(None, self.exe, str(self.root), lambda root: None))
        self.assertFalse((self.root / "LDW" / sf.BACKUPS).exists())
        self.assertEqual(sf.read_choice(self.exe).previous, "")

    def test_cancel_at_the_question_switches_nothing(self) -> None:
        _tree(self.root / "LDW" / "Virtual Villagers - Modded", {"Virtual Villagers0.ldw": b"already there"})
        with mock.patch.object(self.window.messagebox, "askyesnocancel", return_value=None) as asked:
            self.assertFalse(self.window.change(None, self.exe, str(self.root), lambda root: None))
        self.assertEqual(asked.call_count, 1)
        self.assertFalse(self.choice().exists())
        self.assertFalse((self.root / "LDW" / sf.BACKUPS).exists())

    def test_one_question_per_switch_and_a_failure_writes_no_choice(self) -> None:
        _tree(self.root / "LDW" / "Virtual Villagers - Modded",
              {"Virtual Villagers0.ldw": b"already there", "ldwLog.txt": b"theirs"})
        _tree(self.documents / "LDW" / "Virtual Villagers - Modded", {"ldwLog.txt": b"ours"})
        with mock.patch.object(self.window.messagebox, "askyesnocancel", return_value=True) as asked, \
                mock.patch.object(sf, "_copy_verified", side_effect=OSError("disk full")):
            self.assertFalse(self.window.change(None, self.exe, str(self.root), lambda root: None))
        self.assertEqual(asked.call_count, 1)
        self.assertFalse(self.choice().exists())

    def test_a_folder_that_cannot_be_read_switches_nothing(self) -> None:
        # Codex (#994): os.walk skipped an unreadable folder silently, so the switch "succeeded" without its files.
        def refuse(path):
            raise PermissionError(13, "Access is denied", str(path))
        with mock.patch.object(sf.os, "scandir", side_effect=refuse):
            with self.assertRaises(sf.SwitchError):
                sf.files_in(self.documents / "LDW" / "Virtual Villagers - Modded")
            self.assertFalse(self.window.change(None, self.exe, str(self.root), lambda root: None))
        self.assertFalse(self.choice().exists())
        self.assertFalse((self.root / "LDW" / "Virtual Villagers - Modded").exists())
        self.assertIn("could not be read", self.window.messagebox.showerror.call_args[0][1])

    def test_saves_made_in_documents_while_the_folder_was_unusable_are_never_left_behind(self) -> None:
        # Codex (#994): when the chosen folder could not be used, the game saved in Documents for that session; a
        # switch from the chosen folder would copy its older saves and leave the newer ones behind.
        self.assertTrue(self.window.change(None, self.exe, str(self.root), lambda root: None))
        fallback = self.documents / "LDW" / "Virtual Villagers - Modded" / "Virtual Villagers0.ldw"
        fallback.write_bytes(b"played while the folder was away")
        later = (self.root / "LDW" / "Virtual Villagers - Modded" / "Virtual Villagers0.ldw").stat().st_mtime + 60
        os.utime(fallback, (later, later))
        other = Path(self.temp.name) / "Other"
        self.assertFalse(self.window.change(None, self.exe, str(other), lambda root: None))
        self.assertEqual(sf.read_choice(self.exe).root, self.root)
        self.assertFalse((other / "LDW").exists())
        self.assertIn("newer", self.window.messagebox.showerror.call_args[0][1])
        # The way out the message gives: back to Documents, keeping the newer files already there.
        with mock.patch.object(self.window.messagebox, "askyesnocancel", return_value=False):
            self.assertTrue(self.window.change(None, self.exe, None, lambda root: None))
        self.assertEqual(fallback.read_bytes(), b"played while the folder was away")
        self.assertIsNone(sf.read_choice(self.exe).root)

    def test_a_newer_save_in_documents_is_not_hidden_by_another_village_played_later(self) -> None:
        # The Virtual Families patchers' finding (2026-12-27): the newest file of each WHOLE folder was compared.
        self.assertTrue(self.window.change(None, self.exe, str(self.root), lambda root: None))
        name = "Virtual Villagers - Modded"
        used, documents = self.root / "LDW" / name, self.documents / "LDW" / name
        base = (used / "Virtual Villagers0.ldw").stat().st_mtime
        (documents / "Virtual Villagers0.ldw").write_bytes(b"played while the folder was away")
        os.utime(documents / "Virtual Villagers0.ldw", (base + 60, base + 60))
        (used / "Virtual Villagers3.ldw").write_bytes(b"another village, played later")
        os.utime(used / "Virtual Villagers3.ldw", (base + 600, base + 600))
        (documents / "Virtual Villagers3.ldw").write_bytes(b"that village before")
        os.utime(documents / "Virtual Villagers3.ldw", (base - 600, base - 600))
        found = sf.newer_fallback_saves(used, documents)
        self.assertEqual((found.files, found.mixed), ((Path("Virtual Villagers0.ldw"),), True))
        other = Path(self.temp.name) / "Other"
        with mock.patch.object(self.window.messagebox, "askyesno", return_value=False) as asked:
            self.assertFalse(self.window.change(None, self.exe, str(other), lambda root: None))
        self.assertIn("Virtual Villagers0.ldw", asked.call_args[0][1])
        self.assertFalse((other / "LDW").exists())
        self.assertEqual(sf.read_choice(self.exe).root, self.root)
        with mock.patch.object(self.window.messagebox, "askyesno", return_value=True):
            self.assertTrue(self.window.change(None, self.exe, str(other), lambda root: None))
        self.assertEqual((documents / "Virtual Villagers0.ldw").read_bytes(), b"played while the folder was away")

    def test_a_village_started_in_the_folder_in_use_makes_it_mixed(self) -> None:
        # Codex, PR #1067: it has no namesake in Documents, so nothing said that Documents lacks it.
        self.assertTrue(self.window.change(None, self.exe, str(self.root), lambda root: None))
        name = "Virtual Villagers - Modded"
        used, documents = self.root / "LDW" / name, self.documents / "LDW" / name
        now = used.stat().st_mtime
        (documents / "Virtual Villagers0.ldw").write_bytes(b"played while the folder was away")
        os.utime(documents / "Virtual Villagers0.ldw", (now + 60, now + 60))
        self.assertFalse(sf.newer_fallback_saves(used, documents).mixed)
        started = used / "Virtual Villagers4.ldw"
        started.write_bytes(b"a village started here")
        os.utime(started, (now - 90000, now - 90000))
        self.assertFalse(sf.newer_fallback_saves(used, documents).mixed, "copied in with the switch: not newer")
        os.utime(started, (now + 30, now + 30))
        found = sf.newer_fallback_saves(used, documents)
        self.assertEqual((found.files, found.mixed), ((Path("Virtual Villagers0.ldw"),), True))
        with mock.patch.object(self.window.messagebox, "askyesno", return_value=False) as asked:
            self.assertFalse(self.window.change(None, self.exe, str(Path(self.temp.name) / "Other"),
                                                lambda root: None))
        asked.assert_called_once()

    def test_files_only_in_documents_count_only_when_written_after_the_switch(self) -> None:
        self.assertTrue(self.window.change(None, self.exe, str(self.root), lambda root: None))
        name = "Virtual Villagers - Modded"
        used, documents = self.root / "LDW" / name, self.documents / "LDW" / name
        extra = documents / "Virtual Villagers4.ldw"
        extra.write_bytes(b"x")
        now = used.stat().st_mtime
        os.utime(extra, (now - 90000, now - 90000))
        old = [os.utime(p, (now - 80000, now - 80000)) for p in used.rglob("*") if p.is_file()]
        self.assertTrue(old)
        for p in documents.rglob("*"):
            if p.is_file() and p != extra:
                os.utime(p, (now - 80000, now - 80000))
        self.assertIsNone(sf.newer_fallback_saves(used, documents), "older: removed from the folder in use since")
        os.utime(extra, (now + 60, now + 60))
        found = sf.newer_fallback_saves(used, documents)
        self.assertEqual((found.files, found.mixed), ((Path("Virtual Villagers4.ldw"),), False))

    def test_files_deeper_than_windows_short_limit_are_compared(self) -> None:
        # Codex, PR #1067: with long paths off in Windows, a plain open() of such a path fails.
        base = Path(self.temp.name)
        deep = Path(*["a deep folder of the patcher's logs"] * 8, "log.txt")
        seen = []
        real = sf._digest
        for name in ("One", "Two"):
            path = sf.patcher_files.long_path(base / name / deep)
            path.parent.mkdir(parents=True)
            path.write_bytes(b"same")
        self.addCleanup(__import__("shutil").rmtree, str(sf.patcher_files.long_path(base / "One")), True)
        self.addCleanup(__import__("shutil").rmtree, str(sf.patcher_files.long_path(base / "Two")), True)
        os.utime(sf.patcher_files.long_path(base / "Two" / deep), (1, 1))
        with mock.patch.object(sf, "_digest", side_effect=lambda path: (seen.append(str(path)), real(path))[1]):
            self.assertIsNone(sf.newer_fallback_saves(base / "Two", base / "One"), "the same bytes")
        self.assertEqual(len(seen), 2)
        self.assertTrue(all(path.startswith("\\\\?\\") for path in seen), seen)

    def test_a_locked_file_stops_the_switch_with_a_message(self) -> None:
        there = self.root / "LDW" / "Virtual Villagers - Modded" / "Virtual Villagers0.ldw"
        there.parent.mkdir(parents=True)
        there.write_bytes(b"already here")

        def locked(path):
            raise PermissionError(13, "The process cannot access the file", str(path))
        with mock.patch.object(sf, "_digest", side_effect=locked):
            self.assertFalse(self.window.change(None, self.exe, str(self.root), lambda root: None))
        self.assertIn("could not be read", self.window.messagebox.showerror.call_args[0][1])
        self.assertFalse(self.choice().exists())
        self.assertEqual(there.read_bytes(), b"already here")

    def test_a_running_game_switches_nothing(self) -> None:
        with mock.patch.object(self.window, "game_running", return_value=True):
            self.assertFalse(self.window.change(None, self.exe, str(self.root), lambda root: None))
        self.assertFalse(self.choice().exists())
        self.assertFalse(self.root.exists())


class InventoryTests(unittest.TestCase):
    """A switch copies EVERY file the game and the patcher keep for the copy, wherever it is under the save root's
    LDW folder, in the same layout (the owner, 2026-12-12: "how about existing files and backups and everythng? i
    want that too!").  One test per location of plan section 6's inventory."""

    GAME = "Virtual Villagers - Modded"
    EXE = "Virtual Villagers - Modded.v2.exe"       # the engine cuts at the first dot; older companions at the last
    TWIN = "Virtual Villagers - Modded.v2"

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.documents = self.base / "Documents"
        self.ldw = self.documents / "LDW"
        self.new_root = self.base / "D" / "My Saves"
        self.exe = self.base / "Game" / self.EXE
        self.source = self.ldw / self.GAME
        self.destination = self.new_root / "LDW" / self.GAME
        sf.remember_roots([])
        self.addCleanup(sf.remember_roots, [])

    def plan(self, **kwargs) -> sf.SwitchPlan:
        return sf.plan_switch(self.source, self.destination, exe=self.exe, **kwargs)

    def assert_copied(self, files: dict[str, bytes]) -> None:
        """Planned, copied in the same layout under the new LDW, verified, and the originals untouched."""
        _tree(self.ldw, files)
        plan = self.plan()
        wanted = {k.replace("/", "\\").casefold() for k in files}
        self.assertTrue(wanted <= {str(p).casefold() for p in plan.files}, (wanted, plan.files))
        sf.apply_switch(plan)
        for relative, data in files.items():
            self.assertEqual((self.new_root / "LDW" / relative).read_bytes(), data, relative)
            self.assertEqual((self.ldw / relative).read_bytes(), data, relative)

    def test_the_saves_their_older_generations_and_the_games_log(self) -> None:
        self.assert_copied({f"{self.GAME}/Virtual Villagers0.ldw": b"slot 0",
                            f"{self.GAME}/Virtual Villagers20.ldw": b"slot 0's own backup (slot + 20)",
                            f"{self.GAME}/Virtual Villagers40.ldw": b"the older generation (slot + 40)",
                            f"{self.GAME}/ldwLog.txt": b"the game's log"})

    def test_the_patchers_logs_and_data_for_each_save(self) -> None:
        save = f"{self.GAME}/Virtual Villagers Fun Patcher/Save 0"
        self.assert_copied({f"{save}/Logs/Statistics - Save 0.txt": b"statistics",
                            f"{save}/Logs/Elders - Save 0.txt": b"elders",
                            f"{save}/Logs/Family Tree - Save 0.txt": b"family tree",
                            f"{save}/Logs/Retroactive Log - Save 0.txt": b"retroactive",
                            f"{save}/Data/Faith Loss/Believers Kept - Save 0.dat": b"sidecar",
                            f"{save}/Data/Heathen Tribe/Heathen Puzzles - Save 0.dat": b"sidecar"})

    def test_the_older_layouts_and_loose_sidecars(self) -> None:
        self.assert_copied({f"{self.GAME}/Virtual Villagers Fun Patcher Logs/Births - Save 0.txt": b"old logs",
                            f"{self.GAME}/Virtual Villagers Fun Patcher Data/Village Masks - Save 0.dat": b"old",
                            f"{self.GAME}/vv1_parents_0.dat": b"oldest"})

    def test_back_up_saves_backups_and_their_index(self) -> None:
        self.assert_copied({f"{self.GAME}/Backups/2026-12-01 1200/Virtual Villagers0.ldw": b"a backup",
                            f"{self.GAME}/Backups/Backups Index.txt": b"the index"})

    def test_the_custom_island_event_library(self) -> None:
        self.assert_copied({f"{self.GAME}/Virtual Villagers Fun Patcher/Custom Island Events/Mine.json": b"event",
                            f"{self.GAME}/Virtual Villagers Fun Patcher/Custom Island Events/Mine.cieg": b"compiled"})

    def test_the_folder_older_companions_named_up_to_the_last_dot(self) -> None:
        self.assert_copied({f"{self.TWIN}/Virtual Villagers Fun Patcher Data/Paid - Save 0.dat": b"paid",
                            f"{self.TWIN}/Cross-Check - Save 0.dat": b"cross-check"})

    def test_earlier_save_folder_backups_here_and_in_every_known_root(self) -> None:
        elsewhere = self.base / "E" / "Older Root"
        _tree(elsewhere / "LDW" / sf.BACKUPS, {f"{self.GAME} 2026-11-01 08-00 (2)/Virtual Villagers0.ldw": b"older"})
        self.assert_copied({f"{sf.BACKUPS}/{self.GAME} 2026-12-01 10-00/Virtual Villagers0.ldw": b"earlier"})
        plan = self.plan(other_roots=[self.documents, elsewhere])
        sf.apply_switch(plan)
        self.assertEqual((self.new_root / "LDW" / sf.BACKUPS / f"{self.GAME} 2026-11-01 08-00 (2)"
                          / "Virtual Villagers0.ldw").read_bytes(), b"older")

    def test_nothing_of_another_game_and_nothing_beside_the_exe(self) -> None:
        _tree(self.ldw, {f"{self.GAME}/Virtual Villagers0.ldw": b"ours",
                         "Virtual Villagers 2 - Modded/Virtual Villagers0.ldw": b"another copy",
                         f"{sf.BACKUPS}/Virtual Villagers 2 - Modded 2026-12-01 10-00/x.ldw": b"another copy's",
                         f"{sf.BACKUPS}/{self.GAME} notes/x.txt": b"not a backup name"})
        _tree(self.exe.parent, {f"{patcher_files.PATCHER_FILES_FOLDER}/{sf.CHOICE_FILE}": b"stays",
                                "Picture Studio Pictures/Everything/a.png": b"stays"})
        self.assertEqual([str(p) for p in self.plan().files], [f"{self.GAME}\\Virtual Villagers0.ldw"])

    def test_a_file_found_twice_is_copied_once_from_the_ldw_in_use(self) -> None:
        name = f"{sf.BACKUPS}/{self.GAME} 2026-12-01 10-00/Virtual Villagers0.ldw"
        elsewhere = self.base / "E"
        _tree(self.ldw, {name: b"from the folder in use"})
        _tree(elsewhere / "LDW", {name: b"from elsewhere"})
        plan = self.plan(other_roots=[elsewhere])
        self.assertEqual(len(plan.files), 1)
        sf.apply_switch(plan)
        self.assertEqual((self.new_root / "LDW" / name).read_bytes(), b"from the folder in use")

    def test_identical_files_already_there_are_neither_asked_about_nor_copied(self) -> None:
        files = {f"{self.GAME}/Virtual Villagers0.ldw": b"slot 0", f"{self.GAME}/ldwLog.txt": b"log"}
        self.assert_copied(files)
        again = self.plan()
        self.assertEqual((again.files, again.clashes), ([], []))
        self.assertEqual(len(again.same), 2)
        result = sf.apply_switch(again)
        self.assertEqual((result.copied, len(result.same)), ([], 2))
        self.assertFalse((self.new_root / "LDW" / sf.BACKUPS).exists())

    def test_the_new_backup_never_takes_the_name_of_one_being_copied(self) -> None:
        now = __import__("datetime").datetime(2026, 12, 11, 9, 5)
        _tree(self.ldw, {f"{sf.BACKUPS}/{self.GAME} 2026-12-11 09-05/Virtual Villagers0.ldw": b"earlier",
                         f"{self.GAME}/Virtual Villagers0.ldw": b"in use"})
        _tree(self.destination, {"Virtual Villagers0.ldw": b"already there"})
        plan = self.plan(now=now)
        self.assertEqual(plan.backup.name, f"{self.GAME} 2026-12-11 09-05 (2)")
        sf.apply_switch(plan)
        self.assertEqual((plan.backup / self.GAME / "Virtual Villagers0.ldw").read_bytes(), b"already there")
        self.assertEqual((self.new_root / "LDW" / sf.BACKUPS / f"{self.GAME} 2026-12-11 09-05"
                          / "Virtual Villagers0.ldw").read_bytes(), b"earlier")

    def test_a_clash_in_any_location_is_in_the_one_question(self) -> None:
        _tree(self.ldw, {f"{self.TWIN}/a.dat": b"ours", f"{self.GAME}/Backups/Backups Index.txt": b"ours"})
        _tree(self.new_root / "LDW", {f"{self.TWIN}/a.dat": b"theirs", f"{self.GAME}/Backups/Backups Index.txt": b"x"})
        lines = sf.clash_lines(self.plan())
        self.assertEqual(sorted(lines), sorted([f"{self.TWIN}\\ (1 file)", "Backups\\ (1 file)"]))


class PreviousRootTests(unittest.TestCase):
    """The choice file remembers the save root used before the last switch (previous=), for Copy Everything Here
    Now; the companion ignores the line (tests/test_save_folder_companion.py)."""

    def test_previous_round_trips(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / patcher_files.PATCHER_FILES_FOLDER
            folder.mkdir()
            exe = Path(temp) / "Game - Modded.exe"
            sf.write_choice(folder, Path(temp) / "New", previous=str(Path(temp) / "Old"))
            self.assertEqual(sf.read_choice(exe).previous, str(Path(temp) / "Old"))
            sf.write_choice(folder, None, previous="")
            self.assertEqual(sf.read_choice(exe).previous, "")
            sf.write_choice(folder, None)
            self.assertIsNone(sf.read_choice(exe).previous)

    def test_a_previous_line_that_is_not_a_folder_is_not_known(self) -> None:
        self.assertIsNone(sf.parse_choice(b"version=1\nfolder=\nprevious=relative\\path\n").previous)
        self.assertTrue(sf.parse_choice(b"version=1\nfolder=\nprevious=relative\\path\n").usable)


class CopyNowTests(unittest.TestCase):
    """Copy Everything Here Now: the same copy as a switch, from the earlier save root to the one in use, without
    switching; the choice file is not touched."""

    GAME = "Virtual Villagers - Modded"

    def setUp(self) -> None:
        import vv_save_folder_window as window
        self.window = window
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.exe = base / "Game" / f"{self.GAME}.exe"
        (self.exe.parent / patcher_files.PATCHER_FILES_FOLDER).mkdir(parents=True)
        self.exe.write_bytes(b"")
        self.documents = base / "Documents"
        self.old = self.documents / "LDW" / self.GAME
        _tree(self.old, {"Virtual Villagers0.ldw": b"in use"})
        self.root = base / "Picked"
        self.new = self.root / "LDW" / self.GAME
        sf.remember_roots([])
        self.addCleanup(sf.remember_roots, [])
        self.info = mock.patch.object(window.messagebox, "showinfo").start()
        patches = [mock.patch.object(window, "ships_companion", return_value=True),
                   mock.patch.object(window, "game_running", return_value=False),
                   mock.patch.object(sf, "documents_folder", return_value=self.documents),
                   mock.patch.object(window.messagebox, "showerror"),
                   mock.patch.object(window.messagebox, "askokcancel", return_value=True),
                   mock.patch.object(window.messagebox, "askyesnocancel",
                                     side_effect=AssertionError("an unexpected question"))]
        for patch in patches:
            patch.start()
        self.addCleanup(mock.patch.stopall)
        self.assertTrue(window.change(None, self.exe, str(self.root), lambda root: None))
        self.choice = (self.exe.parent / patcher_files.PATCHER_FILES_FOLDER / sf.CHOICE_FILE).read_bytes()

    def test_files_made_in_the_old_folder_later_are_copied_and_nothing_is_switched(self) -> None:
        _tree(self.old, {"Virtual Villagers1.ldw": b"made later",
                         "Virtual Villagers Fun Patcher/Save 1/Logs/Statistics - Save 1.txt": b"later"})
        self.assertTrue(self.window.copy_now(None, self.exe))
        self.assertEqual((self.new / "Virtual Villagers1.ldw").read_bytes(), b"made later")
        self.assertEqual((self.new / "Virtual Villagers Fun Patcher/Save 1/Logs/Statistics - Save 1.txt")
                         .read_bytes(), b"later")
        self.assertEqual((self.exe.parent / patcher_files.PATCHER_FILES_FOLDER / sf.CHOICE_FILE).read_bytes(),
                         self.choice)
        self.assertIn("Copied and checked 2 file(s)", self.info.call_args.args[1])
        log = (self.exe.parent / patcher_files.PATCHER_FILES_FOLDER / sf.SWITCH_LOG).read_text(encoding="utf-8")
        self.assertIn("Copy Everything Here Now: Copied and verified 2 file(s)", log)

    def test_a_second_run_finds_everything_already_here(self) -> None:
        self.assertFalse(self.window.copy_now(None, self.exe))
        self.assertIn("already here", self.info.call_args.args[1])

    def test_a_file_here_that_differs_is_the_one_question_and_cancel_copies_nothing(self) -> None:
        (self.old / "Virtual Villagers0.ldw").write_bytes(b"played on in the old folder")
        _tree(self.old, {"Virtual Villagers2.ldw": b"new"})
        with mock.patch.object(self.window.messagebox, "askyesnocancel", return_value=None) as asked:
            self.assertFalse(self.window.copy_now(None, self.exe))
        self.assertEqual(asked.call_count, 1)
        self.assertIn("Cancel: copy nothing.", asked.call_args.args[1])
        self.assertFalse((self.new / "Virtual Villagers2.ldw").exists())
        with mock.patch.object(self.window.messagebox, "askyesnocancel", return_value=False):
            self.assertTrue(self.window.copy_now(None, self.exe))
        self.assertEqual((self.new / "Virtual Villagers0.ldw").read_bytes(), b"in use")
        self.assertEqual((self.new / "Virtual Villagers2.ldw").read_bytes(), b"new")
        backups = list((self.root / "LDW" / sf.BACKUPS).iterdir())
        self.assertEqual((backups[0] / self.GAME / "Virtual Villagers0.ldw").read_bytes(), b"in use")

    def test_a_choice_made_before_previous_was_recorded_copies_from_documents(self) -> None:
        sf.write_choice(self.exe.parent / patcher_files.PATCHER_FILES_FOLDER, self.root)
        _tree(self.old, {"Virtual Villagers3.ldw": b"later"})
        self.assertTrue(self.window.copy_now(None, self.exe))
        self.assertEqual((self.new / "Virtual Villagers3.ldw").read_bytes(), b"later")

    def test_no_earlier_folder_means_nothing_to_copy(self) -> None:
        sf.write_choice(self.exe.parent / patcher_files.PATCHER_FILES_FOLDER, None)
        self.assertFalse(self.window.copy_now(None, self.exe))
        self.assertIn("No earlier save folder", self.info.call_args.args[1])

    def test_a_running_game_copies_nothing(self) -> None:
        _tree(self.old, {"Virtual Villagers1.ldw": b"made later"})
        with mock.patch.object(self.window, "game_running", return_value=True):
            self.assertFalse(self.window.copy_now(None, self.exe))
        self.assertFalse((self.new / "Virtual Villagers1.ldw").exists())

    def test_the_button_is_in_the_translation_template(self) -> None:
        import json
        rows = json.loads((Path(__file__).resolve().parents[1] / "data" / "translations" / "patcher_strings.json")
                          .read_text(encoding="utf-8"))["strings"]
        self.assertIn({"stem": "vvfp.gui/save_folder.copy_now", "english": self.window.COPY_NOW},
                      [{"stem": r["stem"], "english": r["english"]} for r in rows])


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


JA_TITLE = "保存フォルダー"
JA_TEXT = "選んだ保存フォルダーを使えませんでした。今回は %s に保存します。"


def japanese(path: Path, title: str | None = JA_TITLE, text: str | None = JA_TEXT) -> Path:
    """A Japanese Translation.txt with the notice's two template rows (either left untranslated when None)."""
    import vv_translation_format as fmt
    tf = fmt.TranslationFile()
    tf.set_info("@language", "Language", "日本語")
    tf.set_info("@code", "Language code", "ja")
    for n, (english, translation) in enumerate(((sf.NOTICE_TITLE, title), (sf.NOTICE_TEXT, text))):
        tf.rows.append(fmt.Row(fmt.make_key("vvfp.save_folder", f"vvfp_save_folder.give_up_at_start.s{n}", english),
                               english, translation or ""))
    fmt.write_file(path, tf)
    return path


class NoticeLineTests(unittest.TestCase):
    """The start notice in the copy's language (the main VV chat's decision, 2026-12-12): two optional lines of the
    choice file, notice_title= and notice_text=, written already translated by the patcher.  A line the companion
    would not use is never written, and the companion shows its English without it."""

    def test_the_english_is_the_companions_and_the_templates(self) -> None:
        import json
        source = (ROOT / "native" / "vvfp_save_folder" / "vvfp_save_folder.c").read_text(encoding="utf-8")
        self.assertIn(f'NOTICE_ENGLISH[] = L"{sf.NOTICE_TEXT}";', source)
        self.assertIn(f'L"{sf.NOTICE_TITLE}"', source)
        header = (ROOT / "native" / "vvfp_save_folder" / "save_root.h").read_text(encoding="utf-8")
        self.assertIn(f"#define SAVE_ROOT_TITLE_CAP {sf.NOTICE_TITLE_CAP}", header)
        self.assertIn(f"#define SAVE_ROOT_TEXT_CAP {sf.NOTICE_TEXT_CAP}", header)
        self.assertIn(f"#define SAVE_ROOT_FILE_CAP {sf.CHOICE_FILE_CAP}", header)
        rows = json.loads((ROOT / "data" / "translations" / "patcher_strings.json").read_text(encoding="utf-8"))
        english = {r["stem"]: r["english"] for r in rows["strings"]}
        self.assertEqual(english["vvfp.save_folder/vvfp_save_folder.give_up_at_start.s0"], sf.NOTICE_TITLE)
        self.assertEqual(english["vvfp.save_folder/vvfp_save_folder.give_up_at_start.s1"], sf.NOTICE_TEXT)

    def test_without_the_lines_the_file_is_as_before(self) -> None:
        text = sf.choice_text(r"D:\Saves")
        self.assertNotIn("notice_", text)
        self.assertEqual(sf.parse_choice(text.encode()), sf.Choice(Path(r"D:\Saves")))

    def test_with_the_lines_they_round_trip(self) -> None:
        words = JA_TEXT + "\n二行目 \\ と %s"
        text = sf.choice_text(r"D:\Saves", (JA_TITLE, words))
        self.assertIn(f"\nnotice_title={JA_TITLE}\n", text)
        self.assertIn("notice_text=" + JA_TEXT + "\\n二行目 \\\\ と %s\n", text)
        choice = sf.parse_choice(text.encode("utf-8"))
        self.assertEqual(choice, sf.Choice(Path(r"D:\Saves"), notice_title=JA_TITLE, notice_text=words))
        self.assertEqual(sf.parse_choice(sf.choice_text(None, (None, "x")).encode()),
                         sf.Choice(None, notice_text="x"))

    def test_escapes(self) -> None:
        self.assertEqual(sf.escape_notice("a\\b\nc"), "a\\\\b\\nc")
        self.assertEqual(sf.escape_notice("a\r\nb\tc"), "a\\nb c")
        self.assertIsNone(sf.escape_notice("a\x01b"))
        self.assertEqual(sf.unescape_notice("a\\\\b\\nc", 64), "a\\b\nc")
        for bad in ("a\\tb", "a\\", "a\\x", "a\tb", ""):
            with self.subTest(value=bad):
                self.assertIsNone(sf.unescape_notice(bad, 64))
        self.assertIsNone(sf.unescape_notice(None, 64))

    def test_the_caps_count_wide_characters(self) -> None:
        self.assertEqual(sf.unescape_notice("x" * 64, 64), "x" * 64)
        self.assertIsNone(sf.unescape_notice("x" * 65, 64))
        self.assertEqual(sf.unescape_notice("\U0001F600" * 32, 64), "\U0001F600" * 32)   # 64 UTF-16 units
        self.assertIsNone(sf.unescape_notice("\U0001F600" * 33, 64))
        self.assertEqual(sf.unescape_notice("\\n" * 1024, 1024), "\n" * 1024)            # counted unescaped
        text = sf.choice_text(None, ("t" * 65, "あ" * 1025))
        self.assertNotIn("notice_", text)
        text = sf.choice_text(None, ("t" * 64, "あ" * 1024))
        self.assertEqual(sf.parse_choice(text.encode()), sf.Choice(None, notice_title="t" * 64,
                                                                   notice_text="あ" * 1024))
        self.assertLess(len(text.encode("utf-8")), sf.CHOICE_FILE_CAP)

    def test_a_bad_line_never_makes_the_choice_unusable(self) -> None:
        data = f"version=1\nfolder=D:\\Saves\nnotice_title={'x' * 200}\nnotice_text=\\q\n".encode()
        self.assertEqual(sf.parse_choice(data), sf.Choice(Path(r"D:\Saves")))

    def test_the_patcher_finds_the_copys_language(self) -> None:
        import vv_translations as vt
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp)
            self.assertEqual(sf.notice_for(game), (None, None))
            japanese(vt.runtime_path(game))
            self.assertEqual(sf.notice_for(game), (JA_TITLE, JA_TEXT))
            japanese(vt.runtime_path(game), title=None)
            self.assertEqual(sf.notice_for(game), (None, JA_TEXT))
            japanese(vt.runtime_path(game), title="長" * 65)
            self.assertEqual(sf.notice_for(game), (None, JA_TEXT))

    def test_a_language_applied_to_the_copy_rewrites_the_lines(self) -> None:
        import vv_translations as vt
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp) / "game"
            files = game / patcher_files.PATCHER_FILES_FOLDER
            sf.write_choice(files, r"D:\Saves")
            source = japanese(Path(temp) / "ja.txt")
            vt.apply_choice(game, source)
            choice = sf.parse_choice((files / sf.CHOICE_FILE).read_bytes())
            self.assertEqual(choice, sf.Choice(Path(r"D:\Saves"), notice_title=JA_TITLE, notice_text=JA_TEXT))
            vt.apply_choice(game, None)
            self.assertEqual(sf.parse_choice((files / sf.CHOICE_FILE).read_bytes()), sf.Choice(Path(r"D:\Saves")))
            # A file that is not a usable choice is the player's to fix: left as it is.
            (files / sf.CHOICE_FILE).write_bytes(b"version=2\nfolder=D:\\X\n")
            vt.apply_choice(game, source)
            self.assertEqual((files / sf.CHOICE_FILE).read_bytes(), b"version=2\nfolder=D:\\X\n")

    def test_the_patcher_writes_the_lines_for_a_japanese_copy(self) -> None:
        import vv_fun_patcher as vfp
        import vv_translations as vt
        self.addCleanup(vfp.set_save_folder_choice, None)
        rows = vfp._attach_save_folder("vv1", [vfp.Record({"id": "vv1_row0",
                                                           "companion_files": [{"destination": "VVFP A.dll"}]})])
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            japanese(vt.runtime_path(out))
            vfp.set_save_folder_choice(r"E:\Saves")
            vfp._write_save_folder_choice(out, rows)
            choice = sf.parse_choice((out / patcher_files.PATCHER_FILES_FOLDER / sf.CHOICE_FILE).read_bytes())
            self.assertEqual(choice, sf.Choice(Path(r"E:\Saves"), notice_title=JA_TITLE, notice_text=JA_TEXT))

if __name__ == "__main__":
    unittest.main()
