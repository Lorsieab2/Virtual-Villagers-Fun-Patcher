"""The log folders the checker's walks start from (log_roots) when one of them is itself a junction (#1042's walks never
enter a link below a root, but a root is followed):

  * a Logs folder the player moved to another drive, leaving a junction, is still followed: its logs are still
    listed for Repair Saves & Logs (old_words) and for Last Names and every other log reader (log_files);
  * a Logs folder that stands for the save folder itself, or a folder holding it, is never walked: every .txt under
    it -- the Backups' copies, a player's own files -- would be read as a log and rewritten;
  * a save folder reached through a junction keeps every root (both sides are compared with links followed).

The junctions are real (mklink /J); a test skips when one cannot be made.  Each link is removed by itself (os.rmdir
on the link) before its temporary folder is.  Nothing here reads or writes the real Documents.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import test_junction_safe_tree_and_word_edits as edits  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_save_layout as layout  # noqa: E402
from test_junction_safe_links import LinkFolder, write  # noqa: E402

LOGS = edits.LOGS
BIRTHS = edits.BIRTHS
OLD_WORDS = edits.OLD_WORDS
OWN_LOG = (f"{layout.save_root(1)}/{layout.SAVE_LOGS}/{layout.DEATHS_LOGS}/"
           "Virtual Villagers 1 Deaths Log 1.txt").replace("\\", "/")


class LogRootLinks(LinkFolder):

    def setUp(self) -> None:
        super().setUp()
        self.checker = tools.load_checker()

    def own_log(self, folder: Path) -> Path:
        return write(folder / OWN_LOG, OLD_WORDS)

    def twin(self) -> dict[str, bytes]:
        """The same repair in a folder with no links: what the save's logs must become (made once: a repaired log's
        words are never translated twice)."""
        folder = self.tmp / "Twin"
        if folder.exists():
            return edits.files(folder)
        write(folder / LOGS / BIRTHS, OLD_WORDS)
        self.own_log(folder)
        tools.fix_log_words(folder, 1)
        return edits.files(folder)

    def found(self, folder: Path) -> list[Path]:
        return [f.path for f in self.finishes(lambda: self.checker.old_words(folder, 1))]

    def test_logs_moved_through_a_junction_are_still_listed(self) -> None:
        folder = self.tmp / "Save"
        own = self.own_log(folder)
        moved = self.tmp / "Other Drive" / "Patcher Logs"
        write(moved / BIRTHS, OLD_WORDS)
        self.junction(folder / LOGS, moved)
        self.assertIn(folder / LOGS, self.checker.log_roots(folder))
        self.assertEqual(sorted(self.found(folder)), sorted([folder / LOGS / BIRTHS, own]))
        self.assertEqual(self.checker.log_files(folder), [folder / LOGS / BIRTHS, own])

    def test_a_logs_root_that_is_the_save_folder_is_not_walked(self) -> None:
        for n, root in enumerate((LOGS, "VVFP Logs", f"{layout.save_root(2)}/{layout.SAVE_LOGS}")):
            with self.subTest(root=root):
                folder = self.tmp / f"Save {n}"
                own = self.own_log(folder)
                backup = write(folder / "Backups" / "Backup 2026-12-01 09-00-00" / LOGS / BIRTHS, OLD_WORDS)
                notes = write(folder / "My Notes.txt", OLD_WORDS)
                self.junction(folder / root, folder)
                self.assertNotIn(folder / root, self.checker.log_roots(folder))
                self.assertEqual(self.found(folder), [own], "only the save's own log, once")
                self.assertEqual(self.checker.log_files(folder), [own])
                self.finishes(lambda: tools.fix_log_words(folder, 1))
                self.assertEqual(backup.read_bytes(), OLD_WORDS, "the backup's copy is not rewritten")
                self.assertEqual(notes.read_bytes(), OLD_WORDS, "a file that is not a log is not rewritten")
                self.assertEqual(own.read_bytes(), self.twin()[OWN_LOG], "the save's own log is corrected as before")

    def test_a_logs_root_that_holds_the_save_folder_is_not_walked(self) -> None:
        folder = self.tmp / "Games" / "Save"
        own = self.own_log(folder)
        outside = write(self.tmp / "Outside" / "Virtual Villagers 1 Deaths Log 1.txt", OLD_WORDS)
        self.junction(folder / LOGS, self.tmp)
        self.assertNotIn(folder / LOGS, self.checker.log_roots(folder))
        self.assertEqual(self.found(folder), [own])
        self.finishes(lambda: tools.fix_log_words(folder, 1))
        self.assertEqual(outside.read_bytes(), OLD_WORDS, "nothing outside the save folder is touched")
        self.assertEqual(own.read_bytes(), self.twin()[OWN_LOG])

    def test_a_save_folder_reached_through_a_junction_keeps_every_root(self) -> None:
        real = self.tmp / "Real Save"
        write(real / LOGS / BIRTHS, OLD_WORDS)
        self.own_log(real)
        folder = self.junction(self.tmp / "Linked Save", real)
        roots = self.checker.log_roots(folder)
        self.assertEqual(len(roots), len(self.checker.LOG_FOLDERS) + len(layout.SLOTS), roots)
        self.assertEqual(sorted(self.found(folder)), sorted([folder / LOGS / BIRTHS, folder / OWN_LOG]))
        self.finishes(lambda: tools.fix_log_words(folder, 1))
        self.assertEqual({k: v for k, v in edits.files(real).items() if k in (f"{LOGS}/{BIRTHS}", OWN_LOG)},
                         {k: v for k, v in self.twin().items() if k in (f"{LOGS}/{BIRTHS}", OWN_LOG)})

    def test_holds(self) -> None:
        folder = self.tmp / "Save"
        folder.mkdir()
        self.assertTrue(lp.holds(folder, folder))
        self.assertTrue(lp.holds(self.tmp, folder))
        self.assertFalse(lp.holds(folder / LOGS, folder))
        self.assertFalse(lp.holds(self.tmp / "Sibling", folder))
        if os.name == "nt":
            self.assertTrue(lp.holds(str(self.tmp).upper(), folder), "compared without case")


if __name__ == "__main__":
    import unittest
    unittest.main()
