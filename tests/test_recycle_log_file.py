"""The Recycle Log: every path left in place as too long for the Recycle Bin is also written to a FILE (the owner:
everything is logged in files), "VVFP Recycle Log.txt" in the patcher's own folder where the delete happened, with
the date and time and what was being deleted (src/vv_recycle.py RECYCLE_LOG).

The Windows call is mocked in every test (nothing reaches the real Recycle Bin), and a permanent delete fails the
test (tests/test_recycle_long_paths.py no_permanent_delete).
"""
from __future__ import annotations

import contextlib
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import test_copy_slot as tc  # noqa: E402
import test_delete_slot as tds  # noqa: E402
import vv_cie_graph as cg  # noqa: E402
import vv_cie_library_window as cie  # noqa: E402
import vv_delete_slot as ds  # noqa: E402
import vv_recycle as vr  # noqa: E402
import vv_save_layout  # noqa: E402
import vv_translations as tr  # noqa: E402
from test_recycle_long_paths import TempFolder, make_file, no_permanent_delete, path_of_length, there  # noqa: E402
from test_translations_window import GAME, write_translation  # noqa: E402

LINE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}  (?P<context>.+): left in place, too long for the Recycle "
                  r"Bin: (?P<path>.+)$")


@contextlib.contextmanager
def refusing_everything():
    """The limit lowered so that every path is too long; the Windows call mocked; no permanent delete."""
    with mock.patch.object(vr, "RECYCLE_BIN_PATH_LIMIT", 10), mock.patch.object(vr, "_shell_recycle", mock.Mock()), \
            no_permanent_delete():
        yield


def read_log(log: Path) -> list[re.Match]:
    lines = log.read_bytes().decode("utf-8").split("\r\n")
    assert lines[-1] == "", lines                  # one CRLF-ended line a path
    found = [LINE.match(line) for line in lines[:-1]]
    assert all(found), lines
    return found


class LogFileTests(TempFolder):
    def setUp(self) -> None:
        super().setUp()
        self.short = [make_file(self.temp / "a.txt"), make_file(self.temp / "b.txt")]
        self.long = [make_file(path_of_length(self.temp, 260)), make_file(path_of_length(self.temp, 270, "z"))]
        self.log = self.temp / "logs" / vr.RECYCLE_LOG

    def recycle(self, paths, log_file=None, context="Testing"):
        shell = mock.Mock()
        with mock.patch.object(vr, "_shell_recycle", shell), no_permanent_delete():
            refused = vr.recycle(paths, log_file=log_file or self.log, context=context)
        return refused, shell

    def test_each_refused_path_is_written_with_the_time_and_the_context(self) -> None:
        with self.assertLogs("vv_recycle", "WARNING") as console:
            refused, shell = self.recycle(self.short + self.long, context="Delete translation (A New Home)")
        shell.assert_called_once_with(self.short)
        self.assertEqual(refused, self.long)
        lines = read_log(self.log)
        self.assertEqual([m["path"] for m in lines], [vr.recycle_bin_path(p) for p in self.long])
        self.assertEqual({m["context"] for m in lines}, {"Delete translation (A New Home)"})
        self.assertNotIn("a.txt", self.log.read_text(encoding="utf-8"))
        self.assertEqual(len([o for o in console.output if "Left in place" in o]), 2)   # the console too
        self.assertTrue(all(there(p) for p in self.short + self.long))

    def test_the_log_is_appended_to_across_runs(self) -> None:
        with self.assertLogs("vv_recycle", "WARNING"):
            self.recycle(self.long, context="First")
            first = self.log.read_bytes()
            self.recycle(self.long[:1], context="Second")
        self.assertTrue(self.log.read_bytes().startswith(first))
        self.assertEqual([m["context"] for m in read_log(self.log)], ["First", "First", "Second"])

    def test_no_log_file_when_nothing_is_refused(self) -> None:
        refused, shell = self.recycle(self.short)
        self.assertEqual(refused, [])
        shell.assert_called_once_with(self.short)
        self.assertFalse(self.log.exists())
        self.assertFalse(self.log.parent.exists())

    def test_a_log_that_cannot_be_written_is_harmless(self) -> None:
        blocked = make_file(self.temp / "a file, not a folder") / vr.RECYCLE_LOG
        with self.assertLogs("vv_recycle", "WARNING") as console:
            refused, shell = self.recycle(self.short + self.long, log_file=blocked)
        shell.assert_called_once_with(self.short)                           # the recycle went on
        self.assertEqual(refused, self.long)
        self.assertTrue(any("could not be written" in o for o in console.output))
        self.assertEqual(len([o for o in console.output if "Left in place" in o]), 2)
        with self.assertLogs("vv_recycle", "WARNING"), mock.patch("builtins.open", side_effect=RuntimeError):
            refused, shell = self.recycle(self.long + self.short)           # any error, not only OSError
        shell.assert_called_once_with(self.short)
        self.assertTrue(all(there(p) for p in self.short + self.long))


class CallerLogTests(TempFolder):
    """Each caller writes its refusals to the log of the place it deletes in, saying what was being deleted."""

    def setUp(self) -> None:
        super().setUp()
        for name, value in (("TRANSLATIONS_DIR", self.temp / "Installed translations"),
                            ("LEGACY_DIR", self.temp / "translations")):
            patcher = mock.patch.object(tr, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_delete_translation(self) -> None:
        installed = tr.install_file(GAME, write_translation(self.temp / "fr.txt"))
        with refusing_everything(), self.assertLogs("vv_recycle", "WARNING"):
            tr.delete_installed(GAME, [installed])
        log = self.temp / "Installed translations" / vr.RECYCLE_LOG
        self.assertEqual(tr.translations_recycle_log(), log)
        (line,) = read_log(log)
        self.assertEqual(line["context"], f"Delete translation ({tr.TITLES[GAME]})")
        self.assertEqual(line["path"], vr.recycle_bin_path(installed))
        self.assertNotIn(log, [t.path for t in tr.installed(GAME)])          # never read as a translation

    def test_install_translation(self) -> None:
        source = write_translation(self.temp / "fr.txt")
        old = tr.legacy_dir(GAME) / tr.fmt.file_name(tr.TITLES[GAME], "Français")
        old.parent.mkdir(parents=True)
        old.write_bytes(source.read_bytes())
        with refusing_everything(), self.assertLogs("vv_recycle", "WARNING"):
            tr.install_file(GAME, source)
        (line,) = read_log(tr.translations_recycle_log())
        self.assertIn(f"Install translation ({tr.TITLES[GAME]})", line["context"])
        self.assertEqual(line["path"], vr.recycle_bin_path(old))

    def test_the_save_folder_log_is_in_the_patchers_own_folder(self) -> None:
        self.assertEqual(vr.SAVE_FOLDER_OWN, vv_save_layout.SAVES)
        self.assertEqual(vr.save_folder_recycle_log(self.temp), self.temp / vv_save_layout.SAVES / vr.RECYCLE_LOG)

    def test_custom_island_event_library(self) -> None:
        lib = cie.Library.__new__(cie.Library)
        lib.stem, lib.stem_folder, lib.window, lib.dirty = "My Event", self.temp, None, False
        lib.save_folder = lambda: self.temp
        lib.list_library, lib.refresh_now, lib.status = mock.Mock(), mock.Mock(), mock.Mock()
        library = cg.library_folder(self.temp)
        files = [make_file(library / ("My Event" + suffix)) for suffix in (cg.GRAPH_SUFFIX, cg.BINARY_SUFFIX)]
        with mock.patch.object(cie, "ASK_YES_NO", lambda *a, **k: True), \
                mock.patch.object(cie, "SHOW_ERROR", lambda *a, **k: None), \
                mock.patch.object(cie, "RECYCLE_SHELL", None), refusing_everything(), \
                self.assertLogs("vv_recycle", "WARNING"):
            lib.delete()
        log = self.temp / "Virtual Villagers Fun Patcher" / vr.RECYCLE_LOG
        self.assertEqual(vr.save_folder_recycle_log(self.temp), log)
        lines = read_log(log)
        self.assertEqual([m["path"] for m in lines], [vr.recycle_bin_path(p) for p in files])
        self.assertEqual({m["context"] for m in lines}, {"Custom Island Event Library, Delete My Event"})


class DeleteSlotLogTests(tds.Base):
    def test_the_save_folders_log_names_the_slot_and_every_kept_file(self) -> None:
        game, folder, _old = self.make("huttest", 4, "Modded")
        plan = ds.plan_delete(game, folder, 1)
        lengths = sorted(len(vr.recycle_bin_path(p)) for p in plan.files)
        limit = lengths[len(lengths) // 2]
        bin_ = tds.FakeBin(Path(self._tmp.name) / "bin")
        log = vr.save_folder_recycle_log(folder)
        with mock.patch.object(vr, "RECYCLE_BIN_PATH_LIMIT", limit), mock.patch.object(vr, "_shell_recycle", bin_), \
                no_permanent_delete(), self.assertLogs("vv_recycle", "WARNING"):
            result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=tds.NOW)
        self.assertTrue(result.too_long)
        lines = read_log(log)
        self.assertEqual(sorted(m["path"] for m in lines), sorted(vr.recycle_bin_path(p) for p in result.too_long))
        self.assertEqual({m["context"] for m in lines}, {f"Delete Player Slot, Save 1 of {folder}"})
        self.assertTrue(log.is_file())                                        # never sent with the slot's files
        self.assertNotIn(str(log).casefold(), {str(p).casefold() for p in ds.plan_delete(game, folder, 2).files})

    def test_no_log_when_every_file_fits(self) -> None:
        game, folder, _old = self.make("huttest", 2, "Modded")
        bin_ = tds.FakeBin(Path(self._tmp.name) / "bin")
        with mock.patch.object(vr, "RECYCLE_BIN_PATH_LIMIT", 10_000), mock.patch.object(vr, "_shell_recycle", bin_):
            result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=tds.NOW)
        self.assertEqual(result.too_long, [])
        self.assertFalse(vr.save_folder_recycle_log(folder).exists())


if __name__ == "__main__":
    unittest.main()
