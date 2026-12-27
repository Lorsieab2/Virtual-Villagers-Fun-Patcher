"""Logs the player moved to another drive, leaving a junction in their place (the owner: "Back them up first").

Last Names, Rename Tribe and Repair Saves & Logs edit a save's logs where they are, through a log folder that is a
junction (scripts/vvfp_consistency_check.py log_roots), after backing the save folder up (vv_save_backup.
copy_save_folder).  That backup must hold those logs too, as real files at the place they would have if the folder
had not been moved, and a restore must write them back through the junction to where they really are: never
replacing the junction with a real folder, and never deleting anything where the logs really are.

The junctions are real (mklink /J, which needs no administrator rights); a test skips when one cannot be made.
The "other drive" is a temporary folder of its own, outside the save folder's.  Each junction is removed by itself
(os.rmdir on the link) before any temporary folder is.  Nothing here reads or writes the real Documents.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import test_junction_safe_log_edits as edits  # noqa: E402
import test_log_tools as log_tests  # noqa: E402
import vv_last_names as ln  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_save_backup as backup  # noqa: E402
import vv_save_layout as layout  # noqa: E402
from test_junction_safe_links import LinkFolder, write  # noqa: E402
from test_last_names_rename import NoGame  # noqa: E402

NOW = datetime(2026, 12, 14, 9, 0, 0)
LATER = datetime(2026, 12, 14, 9, 30, 0)
LOGS = layout.LOGS                                         # "Virtual Villagers Fun Patcher Logs"
LEGACY = "VVFP Logs"
SAVE1_LOGS = f"{layout.SAVES}/Save 1/{layout.SAVE_LOGS}"   # "Virtual Villagers Fun Patcher\Save 1\Logs"
TREES = layout.TREES                                       # "Virtual Villagers Fun Patcher Family Trees"


def files(folder: Path, *, backups: bool = False) -> dict[str, bytes]:
    """Every file in ``folder`` (its Backups left out unless ``backups``), never through a link."""
    return {path.relative_to(folder).as_posix(): lp.read_bytes(path) for path in lp.walk(folder)
            if backups or "Backups" not in path.relative_to(folder).parts}


def under(found: dict[str, bytes], place: str) -> dict[str, bytes]:
    """The files of ``found`` in the folder ``place``, relative to it."""
    return {name[len(place) + 1:]: data for name, data in found.items() if name.startswith(place + "/")}


class MovedLogsTest(LinkFolder):
    """A save folder, and an "other drive" in a temporary folder of its own."""

    def setUp(self) -> None:
        super().setUp()
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)              # after every junction made later (cleanups run last first)
        self.other = Path(other.name) / "Other Drive"
        self.other.mkdir()

    def make_save(self, name: str = "Save") -> Path:
        folder = self.tmp / name
        write(folder / "Game1.ldw", b"ldwg save 1")
        write(folder / "Game0.ldw", b"ldwg slot list")
        write(folder / LOGS / "Tribe History" / "Village History 1.txt", b"Village: Hut (Save 1)\r\nshared\r\n")
        write(folder / LOGS / "Births and Conceptions" / "Virtual Villagers 3 Births and Conceptions Log 1.txt",
              b"Village: Hut (Save 1)\r\nConception 1\r\n")
        write(folder / LEGACY / "Virtual Villagers 3 Deaths Log 1.txt", b"Village: Hut (Save 1)\r\nolder\r\n")
        write(folder / SAVE1_LOGS / "Tribe History" / "Village History 1.txt", b"Village: Hut (Save 1)\r\nown\r\n")
        write(folder / SAVE1_LOGS / "Repairs Made" / "Virtual Villagers 3 Repairs Log 1.txt", b"repairs\r\n")
        write(folder / layout.SAVES / "Save 1" / layout.SAVE_DATA / "Village Masks - Save 1.dat", b"masks")
        write(folder / TREES / "Hut.vvtree", b'{"game": 3, "slot": 1, "tribe": "Hut"}')
        return folder

    def move(self, folder: Path, place: str) -> Path:
        """Move ``place`` (a folder in the save folder) to the other drive and leave a junction to it."""
        target = self.other / place.replace("/", " - ")
        shutil.move(str(folder / place), str(target))
        self.junction(folder / place, target)
        return target

    def assert_still_the_link(self, folder: Path, place: str, target: Path) -> None:
        link = folder / place
        self.assertTrue(backup._is_link(link), f"{place} is still the player's junction")
        self.assertEqual(os.path.normcase(os.path.realpath(link)), os.path.normcase(os.path.realpath(target)))


class BackupTests(MovedLogsTest):
    """copy_save_folder: the moved logs are in the backup, as real files at their unmoved place."""

    def test_a_moved_log_folder_is_in_the_backup_as_real_files(self) -> None:
        for n, place in enumerate((SAVE1_LOGS, LOGS, LEGACY, TREES), 1):
            with self.subTest(place=place):
                folder = self.make_save(f"Save {n}")
                unmoved = files(folder)
                target = self.move(folder, place)
                on_the_drive = files(target)
                made = backup.copy_save_folder(folder, NOW)
                # The backup is exactly the save as if the folder had not been moved: every file once,
                # byte for byte, at its own place -- and real files, never a link.
                self.assertEqual(files(made.backup_folder), unmoved)
                self.assertEqual(lp.links(made.backup_folder), [])
                self.assertEqual(sorted(str(f.relative) for f in made.files),
                                 sorted(str(Path(name)) for name in unmoved))
                self.assertEqual(backup.recorded_moved_folders(made.backup_folder), [Path(place)])
                # ... and listed, counted and restored as any other backup's files.
                self.assertEqual({p.as_posix() for p in backup.backup_contents(made.backup_folder)}, set(unmoved))
                self.assertEqual(backup.list_backups(folder)[0].file_count, len(unmoved))
                self.assertTrue(backup.unchanged_since(made))
                # Nothing on the other drive changed, and the junction is still the junction.
                self.assertEqual(files(target), on_the_drive)
                self.assert_still_the_link(folder, place, target)

    def test_a_moved_folder_on_the_way_to_the_logs(self) -> None:
        folder = self.make_save()
        unmoved = files(folder)
        self.move(folder, layout.SAVES)          # "Virtual Villagers Fun Patcher": every save's Logs and Data
        made = backup.copy_save_folder(folder, NOW)
        # Each save's Logs is copied through it; its Data, not a log folder, is passed by as any link is.
        data = f"{layout.SAVES}/Save 1/{layout.SAVE_DATA}/"
        self.assertEqual(files(made.backup_folder), {k: v for k, v in unmoved.items() if not k.startswith(data)})
        self.assertEqual(backup.recorded_moved_folders(made.backup_folder), [Path(SAVE1_LOGS)])

    def test_a_link_to_the_save_folder_or_above_or_inside_it_is_not_followed(self) -> None:
        folder = self.make_save()
        for place in (LOGS, LEGACY, TREES):
            shutil.rmtree(folder / place)
        self.junction(folder / LOGS, folder)                                   # the save folder itself
        self.junction(folder / LEGACY, self.tmp)                               # a folder holding it
        self.junction(folder / TREES, folder / layout.SAVES)                   # a folder inside it
        self.junction(folder / layout.SAVES / "Save 2" / layout.SAVE_LOGS, folder / SAVE1_LOGS)
        self.assertEqual(backup.moved_log_folders(folder), [])
        made = self.finishes(lambda: backup.copy_save_folder(folder, NOW))
        # No loop, nothing doubled: each real file once, at its own place, as before.
        self.assertEqual(files(made.backup_folder), files(folder))
        self.assertEqual(len(made.files), len(files(folder)))
        self.assertEqual(backup.recorded_moved_folders(made.backup_folder), [])

    def test_two_log_folders_moved_to_one_place_are_copied_once(self) -> None:
        folder = self.make_save()
        target = self.move(folder, LOGS)
        shutil.rmtree(folder / LEGACY)
        self.junction(folder / LEGACY, target)        # "VVFP Logs" leads to the same logs
        made = backup.copy_save_folder(folder, NOW)
        copied = files(made.backup_folder)
        self.assertEqual(under(copied, LOGS), files(target))
        self.assertEqual(under(copied, LEGACY), {}, "each real file is copied once, at the first place")
        self.assertEqual(len(made.files), len(copied))

    def test_an_unmoved_save_is_backed_up_exactly_as_before(self) -> None:
        folder = self.make_save()
        # A link that is not a log folder (the Data folder moved) is still never followed.
        write(self.other / "Data" / "elsewhere.dat", b"not copied")
        self.junction(folder / layout.DATA, self.other / "Data")
        self.assertEqual(backup.moved_log_folders(folder), [])
        self.assertEqual(backup.moved_log_files(folder), [])
        made = backup.copy_save_folder(folder, NOW)
        self.assertEqual(files(made.backup_folder), files(folder))
        self.assertEqual([f.relative for f in made.files], backup.files_to_back_up(folder))
        # Its line in the Backups index is the five fields every build wrote.
        index = lp.read_bytes(folder / backup.BACKUPS_FOLDER / backup.BACKUPS_INDEX).decode("utf-8")
        self.assertEqual(index.splitlines()[1:], [f"{made.backup_folder.name}\tbackup\t2026-12-14 09-00-00\t1\t"])

    def test_a_damaged_index_names_no_other_folder(self) -> None:
        folder = self.make_save()
        made = backup.copy_save_folder(folder, NOW)
        index = folder / backup.BACKUPS_FOLDER / backup.BACKUPS_INDEX
        with open(index, "ab") as handle:
            handle.write(f"{made.backup_folder.name}\tbackup\t2026-12-14 09-00-00\t1\t\tmoved logs: Game1.ldw|..|"
                         f"{LOGS}\r\n".encode("utf-8"))
        self.assertEqual(backup.recorded_moved_folders(made.backup_folder), [Path(LOGS)])


class RestoreTests(MovedLogsTest):
    """restore_backup: the logs go back through the junction to where they really are."""

    def test_the_logs_are_written_back_through_the_link(self) -> None:
        folder = self.make_save()
        target = self.move(folder, SAVE1_LOGS)
        original = files(target)
        made = backup.copy_save_folder(folder, NOW)
        history = target / "Tribe History" / "Village History 1.txt"
        history.write_bytes(b"edited after the backup")
        write(target / "Tribe History" / "Village History 2.txt", b"a newer log, only on the other drive")
        plan = backup.plan_restore(folder, made.backup_folder)
        self.assertEqual(plan.replace, [Path(SAVE1_LOGS) / "Tribe History" / "Village History 1.txt"])
        self.assertEqual(plan.remove, [])
        self.assertEqual(plan.kept, [Path(SAVE1_LOGS) / "Tribe History" / "Village History 2.txt"])
        result = backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        # The backup's logs are back where they really are; the newer log is kept, never deleted there.
        self.assertEqual(files(target), {**original, "Tribe History/Village History 2.txt":
                                         b"a newer log, only on the other drive"})
        self.assert_still_the_link(folder, SAVE1_LOGS, target)
        # The logs as they were before the restore are in its own backup, as real files.
        before = files(result.before_restore.backup_folder)
        self.assertEqual(before[f"{SAVE1_LOGS}/Tribe History/Village History 1.txt"], b"edited after the backup")

    def test_a_restore_is_refused_when_the_link_is_gone(self) -> None:
        folder = self.make_save()
        target = self.move(folder, LOGS)
        made = backup.copy_save_folder(folder, NOW)
        (target / "Tribe History" / "Village History 1.txt").write_bytes(b"edited after the backup")
        on_the_drive = files(target)
        os.rmdir(folder / LOGS)                     # the player removed the junction (the link only)
        everything = files(folder, backups=True)
        with self.assertRaises(backup.RestoreRefused) as refused:
            backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        self.assertIn(f"{Path(LOGS)} was a link to another folder", str(refused.exception))
        self.assertFalse(os.path.lexists(folder / LOGS), "no real folder is made in place of the link")
        self.assertEqual(files(folder, backups=True), everything, "nothing was changed")
        self.assertEqual(files(target), on_the_drive)
        # A folder the player puts there is restored into as any folder is; the other drive is not touched.
        (folder / LOGS).mkdir()
        backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        self.assertEqual(under(files(folder), LOGS), under(files(made.backup_folder), LOGS))
        self.assertEqual(files(target), on_the_drive)
        shutil.rmtree(folder / LOGS)                # the real folder made here (never a link)

    def test_a_restore_is_refused_through_a_link_whose_folder_is_not_there(self) -> None:
        folder = self.make_save()
        target = self.move(folder, SAVE1_LOGS)
        made = backup.copy_save_folder(folder, NOW)
        (target / "Repairs Made" / "Virtual Villagers 3 Repairs Log 1.txt").write_bytes(b"edited")
        unplugged = target.with_name(target.name + " (unplugged)")
        os.rename(target, unplugged)                # the drive is not connected: the junction leads nowhere
        self.addCleanup(lambda: os.rename(unplugged, target) if unplugged.exists() else None)
        with self.assertRaises(backup.RestoreRefused) as refused:
            backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        self.assertIn("a folder that is not there now", str(refused.exception))
        self.assertTrue(backup._is_link(folder / SAVE1_LOGS), "the junction is left as it is")
        self.assertFalse(target.exists(), "nothing is made where the junction leads")

    def test_a_restore_is_refused_when_two_log_folders_now_lead_to_one_place(self) -> None:
        folder = self.make_save()
        target = self.move(folder, LOGS)
        legacy = self.move(folder, LEGACY)
        write(legacy / "Tribe History" / "Village History 1.txt", b"the older layout's own")
        made = backup.copy_save_folder(folder, NOW)
        os.rmdir(folder / LEGACY)
        self.junction(folder / LEGACY, target)      # both lead to one place now
        with self.assertRaises(backup.RestoreRefused) as refused:
            backup.plan_restore(folder, made.backup_folder)
        self.assertIn("are one file now", str(refused.exception))

    def test_a_restore_is_refused_through_a_link_inside_the_moved_folder(self) -> None:
        # Codex review on #1046: History/a.txt is backed up, then History becomes a junction to Current, in the
        # same moved folder.  The backup never enters that junction (moved_log_files), so the restore must not
        # write through it either: History/a.txt would overwrite Current/a.txt, a file it lists as kept.
        folder = self.make_save()
        target = self.move(folder, LOGS)
        write(target / "History" / "a.txt", b"Village: Hut (Save 1)\r\nas backed up\r\n")
        made = backup.copy_save_folder(folder, NOW)
        write(target / "Current" / "a.txt", b"Village: Hut (Save 1)\r\nonly on the other drive\r\n")
        shutil.rmtree(target / "History")
        self.junction(target / "History", target / "Current")
        on_the_drive = files(target)
        everything = files(folder, backups=True)
        for restore in (lambda: backup.plan_restore(folder, made.backup_folder),
                        lambda: backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)):
            with self.assertRaises(backup.RestoreRefused) as refused:
                restore()
            self.assertIn(f"{Path(LOGS) / 'History'} in {folder.name} is a link", str(refused.exception))
            self.assertIn("Nothing was changed", str(refused.exception))
            # Nothing changed, byte for byte, on the other drive or in the save (no before-restore backup either).
            self.assertEqual(files(target), on_the_drive)
            self.assertEqual(files(folder, backups=True), everything)
            self.assertEqual(len(backup.list_backups(folder)), 1)
            self.assertTrue(backup._is_link(target / "History"), "the junction is left as it is")
            self.assert_still_the_link(folder, LOGS, target)

    def test_a_link_inside_the_moved_folder_the_restore_does_not_write_through(self) -> None:
        # A link below the moved folder that no file of the restore goes through is left alone, as the backup
        # leaves it, and the restore goes ahead as before.
        folder = self.make_save()
        target = self.move(folder, LOGS)
        write(self.other / "Elsewhere" / "b.txt", b"never copied, never restored")
        self.junction(target / "Elsewhere", self.other / "Elsewhere")
        made = backup.copy_save_folder(folder, NOW)
        self.assertNotIn(Path(LOGS) / "Elsewhere" / "b.txt", [f.relative for f in made.files])
        (target / "Tribe History" / "Village History 1.txt").write_bytes(b"edited after the backup")
        backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        self.assertEqual(files(target), under(files(made.backup_folder), LOGS))
        self.assertEqual(lp.read_bytes(self.other / "Elsewhere" / "b.txt"), b"never copied, never restored")
        self.assertTrue(backup._is_link(target / "Elsewhere"))


class LastNamesOverMovedLogs(MovedLogsTest):
    """End to end: Give villagers last names (the GUI's vv_last_names.give_last_names) over a save whose logs were
    moved, then restoring the backup it made first."""

    def test_last_names_then_restore_gives_back_the_original_logs(self) -> None:
        for n, place in enumerate((LOGS, SAVE1_LOGS), 1):
            with self.subTest(place=place):
                folder = edits.LastNamesLogs.make_save(self, self.tmp / f"Save {n}")
                if place != LOGS:
                    shutil.move(str(folder / LOGS), str(folder / place))   # the save's own Logs instead
                target = self.move(folder, place)
                original = files(target)
                save = (folder / "Virtual Villagers - The Secret City1.ldw").read_bytes()
                result = ln.give_last_names(folder, 3, 1, edits.LastNamesLogs.chosen(self, folder), NoGame(), NOW)
                renamed = files(target)
                self.assertNotEqual(renamed, original, "the logs were renamed where they really are")
                self.assertEqual(under(files(result.backup.backup_folder), place), original,
                                 "the backup taken first holds the logs as they were")
                backup.restore_backup(folder, result.backup.backup_folder, processes=NoGame(), now=LATER)
                self.assertEqual(files(target), original, "the original logs are back on the other drive")
                self.assertEqual((folder / "Virtual Villagers - The Secret City1.ldw").read_bytes(), save)
                self.assert_still_the_link(folder, place, target)


class RepairOverMovedLogs(MovedLogsTest):
    """Repair Saves & Logs' word fix (vv_log_tools.approve_repair, which backs up with copy_save_folder too) over a
    save whose shared Logs folder was moved, then restoring the backup it made first."""

    write = staticmethod(log_tests.FolderTest.write)

    def test_repair_then_restore_gives_back_the_original_logs(self) -> None:
        self.documents = self.tmp / "Documents"
        folder = log_tests.FolderTest.make_folder(self, "huttest", 1, "Modded")
        self.write(folder, log_tests.HISTORY, log_tests.LogWordsTests.OLD + log_tests.LogWordsTests.NEW)
        self.write(folder, log_tests.WORDS_DAT.format(game=1),
                   f"{len(log_tests.LogWordsTests.OLD)}\t{Path(log_tests.HISTORY)}\r\n".encode())
        target = self.move(folder, LOGS)
        original = files(target)
        try:
            tools.approve_repair(folder, 1, 1, log_tests.FakeProcesses(), NOW)
            fixed = True
        except ValueError:
            # The word fix's copy before a repair (vv_repair_copies.copies_folder) cannot yet name a log reached
            # through a moved Logs folder, so it stops before changing that log; the backup was taken first.
            fixed = False
        self.assertEqual(files(target) != original, fixed, "the log is changed only by a word fix that ran")
        made = backup.list_backups(folder)[0]                      # the backup the repair took first
        self.assertEqual(made.suffix, tools.BACKUP_LABEL)
        self.assertEqual(under(files(made.path), LOGS), original)
        backup.restore_backup(folder, made.path, processes=log_tests.FakeProcesses(), now=LATER)
        after = files(target)
        self.assertEqual({name: after.get(name) for name in original}, original)
        self.assert_still_the_link(folder, LOGS, target)


class LogRootsTests(MovedLogsTest):
    def test_the_log_folders_are_the_checkers_and_the_family_trees(self) -> None:
        folder = self.tmp / "Save"
        checker = tools.load_checker()
        self.assertEqual(list(backup.LOG_ROOTS), [p.relative_to(folder) for p in checker.log_roots(folder)]
                         + [Path(TREES)])


if __name__ == "__main__":
    import unittest
    unittest.main()
