"""The log folders the checker's walks start from (log_roots) when one of them is itself a junction (#1042's walks never
enter a link below a root, but a root is followed):

  * a Logs folder the player moved to another drive, leaving a junction, is still followed: its logs are still
    listed for Repair Saves & Logs (old_words) and for Last Names and every other log reader (log_files);
  * a Logs folder that stands for the save folder itself, or a folder holding it, is never walked: every .txt under
    it -- the Backups' copies, a player's own files -- would be read as a log and rewritten;
  * a save folder reached through a junction keeps every root (both sides are compared with links followed);
  * a Logs folder that holds a folder of save content, or is inside one (the checker's save_content: the older
    layout's Data, each save's own Data with its Copies Made Before Repairs, the Backups, the Family Trees), is never
    walked either: Save 2's Logs folder a junction to Save 1's folder would have Save 1's Copies Index.txt read as a
    log and rewritten by the word fix and Last Names.  A Logs folder moved out of the save folder is still followed;
  * the LDW folder's Save Folder Backups (src/vv_save_folder.py) is save content too, though it sits beside the save
    folder: a Logs folder junctioned to it, or into one backup in it, is never walked, and none of the backups' .txt
    files is rewritten by the word fix or Last Names.  A Logs folder moved beside it is still followed.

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

import test_junction_safe_log_edits as log_edits  # noqa: E402
import test_junction_safe_tree_and_word_edits as edits  # noqa: E402
import vv_last_names as ln  # noqa: E402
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


SAVE_1 = layout.save_root(1).replace("\\", "/")
SAVE_1_DATA = f"{SAVE_1}/{layout.SAVE_DATA}"
SAVE_2_LOGS = f"{layout.save_root(2)}/{layout.SAVE_LOGS}".replace("\\", "/")
COPIES_INDEX = f"{SAVE_1_DATA}/{layout.COPIES}/Copies Index.txt"
# A Copies Index (src/vv_repair_copies.py) whose lines read like a log's -- an old like or dislike word, a
# Conception record of Last Names' villagers -- so the word fix or Last Names would change it if either reached it.
INDEX_TEXT = (b"# The copies kept before repairs in this folder: the copy, the file it is a copy of (its place in the "
              b"save folder), why, and when.\r\n" + OLD_WORDS
              + b"Village: Tribe (Save 1)\r\nConception 1\r\n  Mother: Aipi\r\n    Head: 7\r\n    Body: 8\r\n"
              b"  Father: Ago\r\n    Head: 5\r\n    Body: 6\r\n\r\n")


class SaveContentRoots(LinkFolder):
    """A log root that, links followed, holds save content or is inside it (the checker's save_content) is never
    walked; a Logs folder moved out of the save folder still is."""

    def setUp(self) -> None:
        super().setUp()
        self.checker = tools.load_checker()

    def found(self, folder: Path) -> list[Path]:
        return [f.path for f in self.finishes(lambda: self.checker.old_words(folder, 1))]

    def test_a_logs_root_junctioned_to_another_save_lists_nothing_from_its_data(self) -> None:
        folder = self.tmp / "Save"
        own = write(folder / OWN_LOG, OLD_WORDS)
        index = write(folder / COPIES_INDEX, INDEX_TEXT)
        self.junction(folder / SAVE_2_LOGS, folder / SAVE_1)
        data = folder / SAVE_1_DATA
        self.assertNotIn(folder / SAVE_2_LOGS, self.checker.log_roots(folder))
        self.assertEqual(self.found(folder), [own], "only Save 1's own log, through its own Logs folder")
        self.assertEqual(self.checker.log_files(folder), [own])
        self.assertFalse([p for p in self.checker.log_files(folder) + self.found(folder)
                          if p.is_relative_to(folder / SAVE_2_LOGS) or p.is_relative_to(data)])
        self.assertEqual(index.read_bytes(), INDEX_TEXT)

    def test_the_copies_index_is_not_edited_by_the_word_fix_or_last_names(self) -> None:
        names = log_edits.LastNamesLogs
        made = {}
        for name in ("Save", "Twin"):
            folder = names.make_save(self, self.tmp / name)
            write(folder / COPIES_INDEX, INDEX_TEXT)
            made[name] = folder
        folder, twin = made["Save"], made["Twin"]
        self.junction(folder / SAVE_2_LOGS, folder / SAVE_1)
        tools.fix_log_words(twin, 1)
        ln.give_last_names(twin, 3, 1, names.chosen(self, twin), log_edits.NoGame(), log_edits.NOW)
        self.finishes(lambda: tools.fix_log_words(folder, 1))
        self.assertEqual((folder / COPIES_INDEX).read_bytes(), INDEX_TEXT, "the word fix leaves the index as it was")
        result = self.finishes(lambda: ln.give_last_names(folder, 3, 1, names.chosen(self, folder),
                                                          log_edits.NoGame(), log_edits.NOW))
        self.assertEqual((folder / COPIES_INDEX).read_bytes(), INDEX_TEXT, "Last Names leaves the index as it was")
        self.assertFalse([p for p in result.files if p.is_relative_to(folder / SAVE_2_LOGS)], result.files)
        self.assertEqual(edits.files(folder / LOGS), edits.files(twin / LOGS), "the logs are renamed as before")
        self.assertIn(b"  Father: Ago Akikai\r\n", edits.files(folder / LOGS)[
            "Births and Conceptions/Virtual Villagers 3 Births and Conceptions Log 1.txt"])

    def test_a_logs_root_junctioned_into_save_content_is_not_walked(self) -> None:
        reports = f"{layout.TREES}/{layout.TREE_REPORTS}"
        targets = (self.checker.BACKUPS, f"{self.checker.BACKUPS}/2026-12-01 0900/{LOGS}", layout.DATA,
                   f"{layout.DATA}/{layout.COPIES}", SAVE_1_DATA, f"{SAVE_1_DATA}/{layout.COPIES}", reports)
        for n, target in enumerate(targets):
            root = (LOGS, "VVFP Logs", SAVE_2_LOGS)[n % 3]
            with self.subTest(root=root, target=target):
                folder = self.tmp / f"Save {n}"
                own = write(folder / OWN_LOG, OLD_WORDS)
                kept = write(folder / target / "Births and Conceptions" / "Kept.txt", OLD_WORDS)
                self.junction(folder / root, folder / target)
                self.assertNotIn(folder / root, self.checker.log_roots(folder))
                self.assertEqual(self.found(folder), [own])
                self.assertEqual(self.checker.log_files(folder), [own])
                self.finishes(lambda: tools.fix_log_words(folder, 1))
                self.assertEqual(kept.read_bytes(), OLD_WORDS, "nothing in the save content is rewritten")

    def test_logs_moved_out_of_the_save_folder_are_still_listed(self) -> None:
        folder = self.tmp / "Save"
        own = write(folder / OWN_LOG, OLD_WORDS)
        for content in (COPIES_INDEX, f"{layout.DATA}/{layout.COPIES}/Copies Index.txt",
                        f"{self.checker.BACKUPS}/2026-12-01 0900/{LOGS}/{BIRTHS}",
                        f"{layout.TREES}/{layout.TREE_REPORTS}/Report.txt"):
            write(folder / content, OLD_WORDS)
        moved = self.tmp / "Other Drive"
        write(moved / "Patcher Logs" / BIRTHS, OLD_WORDS)
        write(moved / "Save 2 Logs" / BIRTHS, OLD_WORDS)
        self.junction(folder / LOGS, moved / "Patcher Logs")
        self.junction(folder / SAVE_2_LOGS, moved / "Save 2 Logs")
        roots = self.checker.log_roots(folder)
        self.assertIn(folder / LOGS, roots)
        self.assertIn(folder / SAVE_2_LOGS, roots)
        self.assertEqual(sorted(self.found(folder)),
                         sorted([folder / LOGS / BIRTHS, own, folder / SAVE_2_LOGS / BIRTHS]))
        self.assertEqual(self.checker.log_files(folder), [folder / LOGS / BIRTHS, own, folder / SAVE_2_LOGS / BIRTHS])

    def save_folder_backups(self) -> tuple[Path, Path, Path]:
        """<tmp>\\LDW\\Save, its LDW folder's Save Folder Backups, and one backup in it: a copy of the save folder whose
        logs name the same village (src/vv_save_folder.py)."""
        folder = self.tmp / "LDW" / "Save"
        backups = folder.parent / self.checker.SAVE_FOLDER_BACKUPS
        backup = log_edits.LastNamesLogs.make_save(self, backups / "Save 2026-12-01 09-00")
        write(backup / LOGS / BIRTHS, OLD_WORDS)
        write(backup / OWN_LOG, OLD_WORDS)
        write(backups / "Other Game 2026-11-20 18-30" / LOGS / BIRTHS, OLD_WORDS)
        return folder, backups, backup

    def test_a_logs_root_junctioned_into_save_folder_backups_is_not_walked(self) -> None:
        _, backups, backup = self.save_folder_backups()
        before = edits.files(backups)
        for n, (root, target) in enumerate((("VVFP Logs", backups), (SAVE_2_LOGS, backup), (LOGS, backup / LOGS))):
            with self.subTest(root=root, target=target):
                folder = backups.parent / f"Save {n}"
                own = write(folder / OWN_LOG, OLD_WORDS)
                self.junction(folder / root, target)
                self.assertNotIn(folder / root, self.checker.log_roots(folder))
                self.assertEqual(self.found(folder), [own])
                self.assertEqual(self.checker.log_files(folder), [own])
                self.finishes(lambda: tools.fix_log_words(folder, 1))
                self.assertEqual(edits.files(backups), before, "nothing in Save Folder Backups is rewritten")

    def test_save_folder_backups_are_not_edited_by_last_names_or_the_word_fix(self) -> None:
        names = log_edits.LastNamesLogs
        folder, backups, backup = self.save_folder_backups()
        names.make_save(self, folder)
        twin = names.make_save(self, self.tmp / "Twin LDW" / "Save")
        before = edits.files(backups)
        self.junction(folder / SAVE_2_LOGS, backup)
        ln.give_last_names(twin, 3, 1, names.chosen(self, twin), log_edits.NoGame(), log_edits.NOW)
        tools.fix_log_words(twin, 1)
        result = self.finishes(lambda: ln.give_last_names(folder, 3, 1, names.chosen(self, folder),
                                                          log_edits.NoGame(), log_edits.NOW))
        self.assertEqual(edits.files(backups), before, "Last Names leaves Save Folder Backups as they were")
        self.assertFalse([p for p in result.files if p.is_relative_to(folder / SAVE_2_LOGS)], result.files)
        self.finishes(lambda: tools.fix_log_words(folder, 1))
        self.assertEqual(edits.files(backups), before, "the word fix leaves Save Folder Backups as they were")
        self.assertEqual(edits.files(folder / LOGS), edits.files(twin / LOGS), "the logs are renamed as before")
        self.assertIn(b"  Father: Ago Akikai\r\n", edits.files(folder / LOGS)[
            "Births and Conceptions/Virtual Villagers 3 Births and Conceptions Log 1.txt"])

    def test_logs_moved_beside_save_folder_backups_are_still_listed(self) -> None:
        folder = self.save_folder_backups()[0]
        own = write(folder / OWN_LOG, OLD_WORDS)
        moved = folder.parent / "Moved Logs"
        write(moved / BIRTHS, OLD_WORDS)
        write(self.tmp / "Other Drive" / "Save 2 Logs" / BIRTHS, OLD_WORDS)
        self.junction(folder / LOGS, moved)
        self.junction(folder / SAVE_2_LOGS, self.tmp / "Other Drive" / "Save 2 Logs")
        roots = self.checker.log_roots(folder)
        self.assertIn(folder / LOGS, roots)
        self.assertIn(folder / SAVE_2_LOGS, roots)
        self.assertEqual(self.checker.log_files(folder), [folder / LOGS / BIRTHS, own, folder / SAVE_2_LOGS / BIRTHS])
        self.assertEqual(sorted(self.found(folder)),
                         sorted([folder / LOGS / BIRTHS, own, folder / SAVE_2_LOGS / BIRTHS]))

    def test_save_content(self) -> None:
        import vv_save_backup
        import vv_save_folder
        folder = self.tmp / "LDW" / "Save"
        self.assertEqual(self.checker.BACKUPS, vv_save_backup.BACKUPS_FOLDER)
        self.assertEqual(self.checker.SAVE_FOLDER_BACKUPS, vv_save_folder.BACKUPS)
        self.assertEqual(self.checker.save_content(folder),
                         [folder / layout.DATA]
                         + [folder / layout.save_root(s) / layout.SAVE_DATA for s in layout.SLOTS]
                         + [folder / "Backups", self.tmp / "LDW" / "Save Folder Backups", folder / layout.TREES])


if __name__ == "__main__":
    import unittest
    unittest.main()
