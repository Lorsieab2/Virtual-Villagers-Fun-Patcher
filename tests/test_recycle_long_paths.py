"""Paths too long for the Recycle Bin (src/vv_translations.py: recycle, too_long_for_recycle_bin).

Found by the sister Virtual Families project: SHFileOperationW with FO_DELETE and FOF_ALLOWUNDO cannot put a path of
260 characters or more (MAX_PATH, its terminating NUL included) in the Recycle Bin, and Windows may then delete it for
good -- silently, with FOF_NOCONFIRMATION.  Every Recycle Bin call of the patcher goes through
vv_translations.recycle, which leaves such a path where it is, still sends the others, and logs each full path; each
caller names them to the player (up to 25, then "...and N more").

The Windows call is mocked in every test: nothing reaches the real Recycle Bin.  A permanent delete (os.remove,
os.unlink, shutil.rmtree, Path.unlink) fails the test wherever a path is refused or a recycle fails.
"""
from __future__ import annotations

import contextlib
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import patcher_files  # noqa: E402
import test_copy_slot as tc  # noqa: E402
import test_delete_slot as tds  # noqa: E402
import vv_cie_graph as cg  # noqa: E402
import vv_cie_library_window as cie  # noqa: E402
import vv_copy_slot_window as slot_window  # noqa: E402
import vv_delete_slot as ds  # noqa: E402
import vv_save_backup as backup  # noqa: E402
import vv_translations as tr  # noqa: E402
from test_translations_window import GAME, write_translation  # noqa: E402

FO_DELETE, FOF_ALLOWUNDO = 3, 0x40


@contextlib.contextmanager
def no_permanent_delete():
    """Every way to delete a file for good fails the test (and is counted, should a caller swallow the error)."""
    calls: list = []

    def refuse(name):
        def deleting(*args, **kwargs):
            calls.append((name, args))
            raise AssertionError(f"a permanent delete: {name}{args}")
        return deleting

    with mock.patch("os.remove", refuse("os.remove")), mock.patch("os.unlink", refuse("os.unlink")), \
            mock.patch("shutil.rmtree", refuse("shutil.rmtree")), \
            mock.patch.object(Path, "unlink", refuse("Path.unlink")):
        yield calls
    if calls:
        raise AssertionError(f"permanent deletes: {calls}")


def path_of_length(folder: Path, length: int, fill: str = "x") -> Path:
    """A path in ``folder`` whose Recycle Bin entry (pFrom) is exactly ``length`` UTF-16 units long."""
    room = length - patcher_files.windows_length(tr.recycle_bin_path(folder)) - 1
    return folder / (fill * room)


def make_file(path: Path, data: bytes = b"x") -> Path:
    target = patcher_files.long_path(path)          # any length, long paths turned on or not
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return path


def there(path: Path) -> bool:
    return patcher_files.long_path(path).exists()


class TempFolder(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = Path(tempfile.mkdtemp(prefix="vvfp-recycle-")).resolve()
        self.addCleanup(shutil.rmtree, patcher_files.long_path(self.temp), True)


class TheRuleTests(TempFolder):
    def test_260_or_more_counted_on_the_pfrom_entry_is_too_long(self) -> None:
        """MAX_PATH is 260 WITH the terminating NUL: 259 characters fit, 260 do not."""
        self.assertEqual(tr.RECYCLE_BIN_PATH_LIMIT, 260)
        fits, too_long = path_of_length(self.temp, 259), path_of_length(self.temp, 260)
        self.assertEqual(len(tr.recycle_bin_path(fits)), 259)
        self.assertEqual(len(tr.recycle_bin_path(too_long)), 260)
        self.assertFalse(tr.too_long_for_recycle_bin(fits))
        self.assertTrue(tr.too_long_for_recycle_bin(too_long))
        self.assertTrue(tr.too_long_for_recycle_bin(path_of_length(self.temp, 400)))
        self.assertTrue(tr.too_long_for_recycle_bin(make_file(path_of_length(self.temp, 261))))

    def test_the_absolute_normalized_path_is_counted(self) -> None:
        """The string Windows receives, not the one the caller wrote: ".." taken out, the folder made absolute."""
        fits = path_of_length(self.temp, 259)
        roundabout = self.temp / ("y" * 40) / ".." / fits.name
        self.assertGreaterEqual(len(str(roundabout)), 260)
        self.assertEqual(tr.recycle_bin_path(roundabout), tr.recycle_bin_path(fits))
        self.assertFalse(tr.too_long_for_recycle_bin(roundabout))

    def test_utf16_units_are_counted(self) -> None:
        """The buffer holds UTF-16 units: a character outside the BMP takes two."""
        name = path_of_length(self.temp, 258).name + "\U0001F600"
        path = self.temp / name
        self.assertEqual(len(tr.recycle_bin_path(path)), 259)
        self.assertTrue(tr.too_long_for_recycle_bin(path))

    def test_a_folder_holding_a_long_path_is_too_long(self) -> None:
        """A folder goes whole: everything in it goes into the Recycle Bin too."""
        folder = self.temp / "short folder"
        make_file(folder / "a.txt")
        self.assertFalse(tr.too_long_for_recycle_bin(folder))
        inner = folder / "deeper"
        make_file(path_of_length(inner, 260))
        self.assertTrue(tr.too_long_for_recycle_bin(folder))
        self.assertTrue(tr.too_long_for_recycle_bin(inner))
        self.assertFalse(tr.too_long_for_recycle_bin(folder / "a.txt"))


class RecycleTests(TempFolder):
    def test_a_mixed_batch_sends_the_short_and_keeps_the_long(self) -> None:
        short = [make_file(self.temp / "a.txt"), make_file(self.temp / "b.txt")]
        long = [make_file(path_of_length(self.temp, 260)), make_file(path_of_length(self.temp, 280, "z"))]
        shell = mock.Mock()
        with mock.patch.object(tr, "_shell_recycle", shell), no_permanent_delete(), \
                self.assertLogs("vv_translations", "WARNING") as logs:
            refused = tr.recycle([short[0], long[0], short[1], long[1]])
        shell.assert_called_once_with(short)                                   # one call, only the short ones
        self.assertEqual(refused, long)
        self.assertTrue(all(there(p) for p in short + long))                   # mocked: nothing moved
        logged = "\n".join(logs.output)
        for path in long:
            self.assertIn(tr.recycle_bin_path(path), logged)                   # each refused path, in full
        for path in short:
            self.assertNotIn(str(path), logged)
        message = tr.refused_message(refused)
        self.assertIn("2 path(s) were too long for the Recycle Bin", message)
        for path in long:
            self.assertIn(f"  {path}", message)
        self.assertNotIn("...and", message)

    def test_an_all_long_batch_never_calls_windows(self) -> None:
        long = [make_file(path_of_length(self.temp, 260 + n, chr(ord("a") + n))) for n in range(3)]
        shell = mock.Mock()
        with mock.patch.object(tr, "_shell_recycle", shell), no_permanent_delete(), \
                self.assertLogs("vv_translations", "WARNING") as logs:
            refused = tr.recycle(long)
        shell.assert_not_called()
        self.assertEqual(refused, long)
        self.assertTrue(all(there(p) for p in long))
        self.assertEqual(len(logs.output), 3)
        self.assertIn("3 path(s) were too long", tr.refused_message(refused))

    def test_more_than_25_refused_are_counted(self) -> None:
        long = [path_of_length(self.temp / f"{n:02d}", 300) for n in range(30)]
        with mock.patch.object(tr, "_shell_recycle", mock.Mock()) as shell, self.assertLogs("vv_translations"):
            refused = tr.recycle(long)
        shell.assert_not_called()
        message = tr.refused_message(refused)
        self.assertTrue(message.startswith("30 path(s) were too long"))
        for path in long[:25]:
            self.assertIn(f"  {path}", message)
        for path in long[25:]:
            self.assertNotIn(str(path), message)
        self.assertTrue(message.endswith("\n  ...and 5 more"))
        self.assertEqual(message.count("\n  "), 26)

    def test_a_failed_recycle_never_deletes_for_good(self) -> None:
        files = [make_file(self.temp / "a.txt"), make_file(path_of_length(self.temp, 270))]
        refusing = mock.Mock(side_effect=tr.RecycleBinUnavailable("refused (test)"))
        with mock.patch.object(tr, "_shell_recycle", refusing), no_permanent_delete(), \
                self.assertLogs("vv_translations", "WARNING"):
            with self.assertRaises(tr.RecycleBinUnavailable):
                tr.recycle(files)
        refusing.assert_called_once_with(files[:1])
        self.assertTrue(all(there(p) for p in files))

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_every_windows_call_asks_for_the_recycle_bin(self) -> None:
        """FO_DELETE always with FOF_ALLOWUNDO; the long ones never reach pFrom, and the Windows call itself
        refuses one before asking Windows anything."""
        short = [make_file(self.temp / "a.txt"), make_file(self.temp / "b.txt")]
        long = make_file(path_of_length(self.temp, 280))
        seen, shell32 = fake_shell32()
        tr._recycle_bin_roots.clear()
        self.addCleanup(tr._recycle_bin_roots.clear)
        with mock.patch("ctypes.WinDLL", return_value=shell32), mock.patch.object(tr, "_drive_is_fixed",
                                                                                 return_value=True), \
                no_permanent_delete(), self.assertLogs("vv_translations", "WARNING"):
            self.assertEqual(tr.recycle(short + [long]), [long])
            self.assertEqual(tr.recycle(short[:1]), [])
            with self.assertRaises(tr.RecycleBinUnavailable):
                tr._shell_recycle([short[0], long])
        self.assertEqual(len(seen.ops), 2)
        for function, flags in seen.ops:
            self.assertEqual(function, FO_DELETE)
            self.assertTrue(flags & FOF_ALLOWUNDO)
        self.assertEqual(seen.lists, [[tr.recycle_bin_path(p) for p in short], [tr.recycle_bin_path(short[0])]])
        self.assertTrue(all(there(p) for p in short + [long]))

    def test_every_shell_delete_in_the_source_sets_allowundo(self) -> None:
        """The only shell delete is vv_translations._shell_recycle's SHFileOperationW (no IFileOperation, no
        send2trash), and every fFlags it sets has FOF_ALLOWUNDO."""
        calls = re.compile(r"\.SHFileOperation\w*|IFileOperation|send2trash|FO_DELETE\b")
        users = [p.name for p in sorted((ROOT / "src").rglob("*.py"))
                 if calls.search(p.read_text(encoding="utf-8", errors="replace"))]
        self.assertEqual(users, ["vv_translations.py"])
        source = (ROOT / "src" / "vv_translations.py").read_text(encoding="utf-8")
        flags = [line for line in source.splitlines() if "fFlags =" in line]
        self.assertTrue(flags)
        self.assertTrue(all("FOF_ALLOWUNDO" in line for line in flags), flags)


def fake_shell32():
    """SHQueryRecycleBinW says yes; SHFileOperationW records (wFunc, fFlags) and the whole pFrom list."""
    seen = SimpleNamespace(roots=[], ops=[], lists=[])

    def query(root, info):
        seen.roots.append(root)
        return 0

    def operation(op):
        import ctypes
        obj = op._obj
        seen.ops.append((obj.wFunc, obj.fFlags))
        address = ctypes.c_void_p.from_buffer(obj, type(obj).pFrom.offset).value
        text, at = [], 0
        while True:
            part = ctypes.wstring_at(address + at * ctypes.sizeof(ctypes.c_wchar))
            if not part:
                break
            text.append(part)
            at += len(part) + 1
        seen.lists.append(text)
        obj.fAnyOperationsAborted = False
        return 0

    return seen, SimpleNamespace(SHQueryRecycleBinW=query, SHFileOperationW=operation)


# ---- every caller goes through the helper ----------------------------------------------------------------------
#
# The limit is lowered for these, so that ordinary paths in the temporary folder count as too long: the callers'
# wiring is what is tested here (the exact limit is tested above).

class TranslationsCallerTests(TempFolder):
    def setUp(self) -> None:
        super().setUp()
        for name, value in (("TRANSLATIONS_DIR", self.temp / "Installed translations"),
                            ("LEGACY_DIR", self.temp / "translations")):
            patcher = mock.patch.object(tr, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_delete_installed_keeps_and_names_the_long_one(self) -> None:
        short = tr.install_file(GAME, write_translation(self.temp / "fr.txt"))
        long = tr.install_file(GAME, write_translation(self.temp / "fr2.txt", translator="Someone Else"))
        self.assertGreater(len(tr.recycle_bin_path(long)), len(tr.recycle_bin_path(short)))
        bin_ = self.temp / "bin"
        bin_.mkdir()
        shell = mock.Mock(side_effect=lambda paths: [os.replace(p, bin_ / p.name) for p in paths])   # the move
        with mock.patch.object(tr, "RECYCLE_BIN_PATH_LIMIT", len(tr.recycle_bin_path(long))), \
                mock.patch.object(tr, "_shell_recycle", shell), no_permanent_delete(), \
                self.assertLogs("vv_translations", "WARNING") as logs:
            deleted, problems = tr.delete_installed(GAME, [short, long])
        shell.assert_called_once_with([short])
        self.assertEqual(deleted, [short])
        self.assertTrue(long.is_file())
        self.assertIn(tr.recycle_bin_path(long), "\n".join(logs.output))
        (problem,) = problems
        self.assertIn("1 path(s) were too long for the Recycle Bin", problem)
        self.assertIn(f"  {long}", problem)

    def test_delete_installed_all_long_never_calls_windows(self) -> None:
        installed = tr.install_file(GAME, write_translation(self.temp / "fr.txt"))
        shell = mock.Mock()
        with mock.patch.object(tr, "RECYCLE_BIN_PATH_LIMIT", 10), mock.patch.object(tr, "_shell_recycle", shell), \
                no_permanent_delete(), self.assertLogs("vv_translations", "WARNING"):
            deleted, problems = tr.delete_installed(GAME, [installed])
        shell.assert_not_called()
        self.assertEqual(deleted, [])
        self.assertTrue(installed.is_file())
        self.assertEqual(len(problems), 1)
        self.assertIn(str(installed), problems[0])

    def test_install_file_keeps_a_long_older_layout_file(self) -> None:
        """An older-layout file of the same translation is replaced through the Recycle Bin: kept (both stay)
        when its path is too long for it."""
        source = write_translation(self.temp / "fr.txt")
        old = tr.legacy_dir(GAME) / tr.fmt.file_name(tr.TITLES[GAME], "Français")
        old.parent.mkdir(parents=True)
        shutil.copyfile(source, old)
        shell = mock.Mock()
        with mock.patch.object(tr, "RECYCLE_BIN_PATH_LIMIT", 10), mock.patch.object(tr, "_shell_recycle", shell), \
                no_permanent_delete(), self.assertLogs("vv_translations", "WARNING") as logs:
            installed = tr.install_file(GAME, source)
        shell.assert_not_called()
        self.assertTrue(old.is_file())
        self.assertTrue(installed.is_file())
        self.assertIn(tr.recycle_bin_path(old), "\n".join(logs.output))


class CustomIslandEventCallerTests(TempFolder):
    def library(self, stem: str):
        lib = cie.Library.__new__(cie.Library)
        lib.stem, lib.stem_folder, lib.window, lib.dirty = stem, self.temp, None, False
        lib.save_folder = lambda: self.temp
        lib.list_library, lib.refresh_now, lib.status = mock.Mock(), mock.Mock(), mock.Mock()
        files = [make_file(cg.library_folder(self.temp) / (stem + suffix))
                 for suffix in (cg.GRAPH_SUFFIX, cg.BINARY_SUFFIX)]
        return lib, files

    def delete(self, lib, limit: int):
        shown: list[str] = []
        shell = mock.Mock()
        with mock.patch.object(cie, "ASK_YES_NO", lambda *a, **k: True), \
                mock.patch.object(cie, "SHOW_ERROR", lambda *a, **k: shown.append(a[1])), \
                mock.patch.object(cie, "RECYCLE_SHELL", None), mock.patch.object(tr, "RECYCLE_BIN_PATH_LIMIT", limit), \
                mock.patch.object(tr, "_shell_recycle", shell), no_permanent_delete():
            lib.delete()
        return shown, shell

    def test_a_long_event_stays_and_is_named(self) -> None:
        lib, files = self.library("My Event")
        with self.assertLogs("vv_translations", "WARNING"):
            shown, shell = self.delete(lib, 10)
        shell.assert_not_called()
        (message,) = shown
        self.assertIn("My Event: 2 path(s) were too long for the Recycle Bin", message)
        for path in files:
            self.assertIn(f"  {path}", message)
            self.assertTrue(path.is_file())
        self.assertEqual(lib.stem, "My Event")                                  # still open as that event
        lib.list_library.assert_not_called()

    def test_a_short_event_goes_through_the_helper(self) -> None:
        lib, files = self.library("My Event")
        shown, shell = self.delete(lib, tr.RECYCLE_BIN_PATH_LIMIT)
        shell.assert_called_once_with(files)
        self.assertEqual(shown, [])
        self.assertIsNone(lib.stem)


class DeleteSlotCallerTests(tds.Base):
    def test_long_files_stay_named_and_logged_and_the_rest_go(self) -> None:
        game, folder, _old = self.make("huttest", 4, "Modded")
        daily = folder / tds.OWN / "Save 1" / "Logs" / "Daily"
        for n in range(ds.WHOLE_FOLDER_FROM + 5):                    # a folder that would go whole
            self.put(folder, f"{tds.OWN}\\Save 1\\Logs\\Daily\\Day {n} - Save 1.txt", b"a day")
        limit = len(tr.recycle_bin_path(daily / "Day 10 - Save 1.txt")) + 30
        stuck = daily / ("Day 99 - Save 1 kept under a name long enough to pass the lowered limit" + ".txt")
        stuck.write_bytes(b"a long day")
        plan = ds.plan_delete(game, folder, 1)
        expected = [p for p in plan.files if patcher_files.windows_length(tr.recycle_bin_path(p)) >= limit]
        self.assertIn(stuck, expected)
        self.assertTrue(len(expected) < len(plan.files))
        bin_ = tds.FakeBin(Path(self._tmp.name) / "bin")
        with mock.patch.object(tr, "RECYCLE_BIN_PATH_LIMIT", limit), mock.patch.object(tr, "_shell_recycle", bin_), \
                no_permanent_delete(), self.assertLogs("vv_translations", "WARNING") as logs:
            result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=tds.NOW)   # the real path
        self.assertIsNone(result.problem)
        self.assertEqual(sorted(map(str, result.too_long)), sorted(map(str, expected)))
        self.assertTrue(all(p.exists() for p in result.too_long))
        self.assertEqual(sorted(map(str, result.recycled + result.too_long)), sorted(map(str, plan.files)))
        self.assertFalse(any(p.exists() for p in result.recycled))
        # Windows was never handed a long path, nor a folder holding one: the Daily folder went file by file.
        for call in bin_.calls:
            for item in call:
                self.assertLess(len(tr.recycle_bin_path(item)), limit)
        self.assertNotIn(daily, [item for call in bin_.calls for item in call])
        self.assertTrue(all(len(tr.recycle_bin_path(p)) < limit for p in bin_.sent))
        logged = "\n".join(logs.output)
        for path in expected:
            self.assertIn(tr.recycle_bin_path(path), logged)
        # The player is told (the result window's message), and the Backups index line counts them.
        note = slot_window.too_long_note(result, folder)
        self.assertIn(f"{len(expected)} path(s) were too long for the Recycle Bin", note)
        for path in expected[:25]:
            self.assertIn(f"  {path.relative_to(folder)}", note)
        self.assertEqual("...and" in note, len(expected) > 25)
        deleted = [v for v in backup.backups_index(folder / "Backups").values() if v[0] == ds.KIND_DELETED]
        self.assertIn(f"{len(expected)} left in place as too long for the Recycle Bin", deleted[0][3])

    def test_the_note_names_25_then_counts(self) -> None:
        folder = Path("C:/saves/Virtual Villagers")
        result = ds.DeleteResult(folder, 1, "Village", too_long=[folder / f"f{n:02d}.dat" for n in range(40)])
        note = slot_window.too_long_note(result, folder)
        self.assertIn("  f24.dat", note)
        self.assertNotIn("f25.dat", note)
        self.assertTrue(note.endswith("  ...and 15 more"))
        self.assertEqual(slot_window.too_long_note(ds.DeleteResult(folder, 1, None), folder), "")

    def test_the_slot_delete_goes_through_the_helper(self) -> None:
        module = (ROOT / "src" / "vv_delete_slot.py").read_text(encoding="utf-8")
        self.assertIn("return vv_translations.recycle(paths, ", module)
        self.assertIn("vv_translations.too_long_for_recycle_bin(folder)", module)


if __name__ == "__main__":
    unittest.main()
