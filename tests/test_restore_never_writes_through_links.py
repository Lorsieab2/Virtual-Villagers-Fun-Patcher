"""Restore Saves never lets one file of the save overwrite or remove another through a link ("nothing may corrupt
game data").

A backup never follows a junction or symbolic link inside the save folder (vv_save_backup.files_to_back_up), but a
restore writes through one.  Before this rule a backup holding A/a.dat, restored after A became a junction to B in
the same save folder, planned to add A/a.dat and remove B/a.dat (B/a.dat was not in the backup): it wrote A/a.dat
through the junction over B/a.dat, then deleted B/a.dat, and reported success.  Both files were gone from the save;
the old B/a.dat was left only in the "(before restore)" backup.

The loss needs two names of the save for one real file.  So plan_restore now resolves every file the restore
involves (each it would write or remove, each it keeps, each live file it sees) to its real place, and refuses,
before anything is changed, when two of them are one file and the restore writes or removes either.  A file the
backup holds that is now behind a link (a folder the player moved to another drive) is compared, backed up in the
"(before restore)" backup and written back through the link, as the moved log folders of #1046 are; a file only
behind such a link is never removed.  The Secret City's backups are linked again (relink_backups) only after every
refusal, so a refused restore changes nothing there either.

The junctions are real (mklink /J, which needs no administrator rights); a test skips when one cannot be made.
Nothing here reads or writes the real Documents.
"""
from __future__ import annotations

import gzip
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv3_second_faction as faction  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_save_backup as backup  # noqa: E402
import vv_save_layout as layout  # noqa: E402
from test_backup_keeps_second_faction import BASE, GAME_FOLDER, SAVE, faction_bytes  # noqa: E402
from test_backup_moved_logs import LATER, NOW, SAVE1_LOGS, MovedLogsTest, files, under  # noqa: E402
from test_junction_safe_links import write  # noqa: E402
from test_last_names_rename import NoGame  # noqa: E402

MASKS = f"{layout.SAVES}/Save 1/{layout.SAVE_DATA}/Village Masks - Save 1.dat"


def same_place(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def seen(folder: Path, links: dict[str, Path]) -> dict[str, bytes]:
    """Every file of ``folder`` as the game sees it: its own (Backups left out), and those behind each junction of
    ``links`` ({its place: where it leads}) at their place through it."""
    found = files(folder)
    for place, target in links.items():
        found.update({f"{place}/{name}": data for name, data in files(target).items()})
    return found


def refused_and_unchanged(test, folder: Path, made: Path, *also: Path) -> str:
    """plan_restore and restore_backup both refuse; nothing in the save (Backups too) or in ``also`` changed, and no
    "(before restore)" backup was made.  The refusal's message."""
    everything = files(folder, backups=True)
    elsewhere = [files(place) for place in also]
    message = ""
    for restore in (lambda: backup.plan_restore(folder, made),
                    lambda: backup.restore_backup(folder, made, processes=NoGame(), now=LATER)):
        with test.assertRaises(backup.RestoreRefused) as refused:
            restore()
        message = str(refused.exception)
        test.assertIn("Nothing was changed", message)
        test.assertEqual(files(folder, backups=True), everything)
        test.assertEqual([files(place) for place in also], elsewhere)
        test.assertEqual(len(backup.list_backups(folder)), 1)
    return message


class OneFileTwoNames(MovedLogsTest):
    """Two names of the save for one real file: refused, nothing changed."""

    def test_a_restore_never_writes_through_a_junction_to_another_folder_of_the_save(self) -> None:
        # The repro: the backup holds A/a.dat; later A becomes a junction to B, and B/a.dat exists.
        folder = self.make_save()
        write(folder / "A" / "a.dat", b"A's file, as backed up")
        made = backup.copy_save_folder(folder, NOW)
        write(folder / "B" / "a.dat", b"B's own file, never backed up")
        shutil.rmtree(folder / "A")
        self.junction(folder / "A", folder / "B")
        message = refused_and_unchanged(self, folder, made.backup_folder, folder / "B")
        self.assertIn(f"{Path('A')} in {folder.name} is a link", message)
        self.assertIn(f"{Path('A/a.dat')} and {Path('B/a.dat')} are one file now", message)
        self.assertEqual(lp.read_bytes(folder / "B" / "a.dat"), b"B's own file, never backed up")
        self.assertTrue(backup._is_link(folder / "A"), "the junction is left as it is")
        self.assertTrue(same_place(folder / "A", folder / "B"))

    def test_both_names_written(self) -> None:
        # The backup holds both A/a.dat and B/a.dat; A is now a junction to B, so the restore would write both.
        folder = self.make_save()
        write(folder / "A" / "a.dat", b"A's file, as backed up")
        write(folder / "B" / "a.dat", b"B's file, as backed up")
        made = backup.copy_save_folder(folder, NOW)
        (folder / "B" / "a.dat").write_bytes(b"B's file, played on")
        shutil.rmtree(folder / "A")
        self.junction(folder / "A", folder / "B")
        message = refused_and_unchanged(self, folder, made.backup_folder, folder / "B")
        self.assertIn(f"{Path('A')} in {folder.name} is a link", message)
        self.assertIn(f"{Path('A/a.dat')} and {Path('B/a.dat')} are one file now", message)
        self.assertTrue(backup._is_link(folder / "A"))


class ThroughALink(MovedLogsTest):
    """A folder of the save behind a link, with no other name for its files: restored through the link exactly
    as an unmoved twin is."""

    def twins(self, place: str, prepare, edit) -> None:
        """A save and its twin, each backed up, then ``place`` of one moved to the other drive behind a junction;
        both edited alike (``edit``) and restored.  Each ends as the other, byte for byte: what the game sees, and
        the "(before restore)" backup."""
        results = {}
        for name, moved in (("Twin", False), ("Moved", True)):
            folder = self.make_save(name)
            prepare(folder)
            made = backup.copy_save_folder(folder, NOW)
            links = {place: self.move(folder, place)} if moved else {}
            edit(folder)
            result = backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
            self.assertEqual(seen(folder, links), files(made.backup_folder), name)
            results[name] = (seen(folder, links), files(result.before_restore.backup_folder))
            if moved:
                self.assert_still_the_link(folder, place, links[place])
        self.assertEqual(results["Moved"], results["Twin"])

    def test_a_moved_data_folder_restores_as_its_twin(self) -> None:
        def prepare(folder: Path) -> None:
            write(folder / layout.DATA / "a.dat", b"a as backed up")
            write(folder / layout.DATA / "Deep" / "b.dat", b"b as backed up")

        def edit(folder: Path) -> None:
            (folder / layout.DATA / "a.dat").write_bytes(b"a played on")
            (folder / layout.DATA / "Deep" / "b.dat").unlink()
            (folder / "Game1.ldw").write_bytes(b"ldwg save 1, played on")

        self.twins(layout.DATA, prepare, edit)

    def test_a_moved_patcher_folder_restores_its_data_and_logs_as_its_twin(self) -> None:
        # "Virtual Villagers Fun Patcher" (every save's Logs and Data) moved to the other drive after the backup.
        def edit(folder: Path) -> None:
            (folder / MASKS).write_bytes(b"masks changed on the other drive")
            (folder / SAVE1_LOGS / "Tribe History" / "Village History 1.txt").write_bytes(b"edited")
            (folder / SAVE1_LOGS / "Repairs Made" / "Virtual Villagers 3 Repairs Log 1.txt").unlink()

        self.twins(layout.SAVES, lambda folder: None, edit)

    def test_a_file_only_behind_the_link_is_never_removed(self) -> None:
        folder = self.make_save()
        write(folder / layout.DATA / "a.dat", b"a as backed up")
        made = backup.copy_save_folder(folder, NOW)
        target = self.move(folder, layout.DATA)
        write(target / "new.dat", b"made on the other drive after the backup")
        backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        self.assertEqual(files(target), {"a.dat": b"a as backed up",
                                         "new.dat": b"made on the other drive after the backup"})

    def test_a_link_whose_folder_is_not_there_is_refused(self) -> None:
        folder = self.make_save()
        write(folder / layout.DATA / "a.dat", b"a as backed up")
        made = backup.copy_save_folder(folder, NOW)
        target = self.move(folder, layout.DATA)
        unplugged = target.with_name(target.name + " (unplugged)")
        os.rename(target, unplugged)                # the drive is not connected: the junction leads nowhere
        self.addCleanup(lambda: os.rename(unplugged, target) if unplugged.exists() else None)
        message = refused_and_unchanged(self, folder, made.backup_folder, unplugged)
        self.assertIn(f"{Path(layout.DATA)} in {folder.name} is a link to a folder that is not there now", message)
        self.assertFalse(target.exists(), "nothing is made where the junction leads")

    def test_a_link_into_the_backups_folder_is_refused(self) -> None:
        folder = self.make_save()
        write(folder / layout.DATA / "a.dat", b"a as backed up")
        made = backup.copy_save_folder(folder, NOW)
        inside = folder / backup.BACKUPS_FOLDER / "Kept by hand"
        shutil.move(str(folder / layout.DATA), str(inside))
        (inside / "a.dat").write_bytes(b"a changed in Backups")
        self.junction(folder / layout.DATA, inside)
        message = refused_and_unchanged(self, folder, made.backup_folder)
        self.assertIn(f"{Path(layout.DATA)} in {folder.name} is a link (a junction, say) into its Backups folder",
                      message)
        self.assertEqual(lp.read_bytes(inside / "a.dat"), b"a changed in Backups")

    def linked_file(self) -> tuple[Path, Path, Path]:
        """A save whose backup holds A/a.dat, A then moved to the other drive behind a junction: (the save, the
        backup, the file A/a.dat is on the other drive)."""
        folder = self.make_save()
        write(folder / "A" / "a.dat", b"a as backed up")
        made = backup.copy_save_folder(folder, NOW)
        target = self.move(folder, "A")
        return folder, made.backup_folder, target / "a.dat"

    def test_a_file_that_is_itself_a_link_behind_a_junction_is_refused(self) -> None:
        # Codex review on #1051: A is a junction to another drive and A/a.dat itself a symbolic link there.
        # Replacing it would put a real file in place of the player's link, which no backup could bring back.
        folder, made, place = self.linked_file()
        real = write(self.other / "real.dat", b"what the link leads to, changed since")
        place.unlink()
        try:
            os.symlink(real, place)
        except OSError:
            self.skipTest("this account cannot make symbolic links")
        message = refused_and_unchanged(self, folder, made, self.other)
        self.assertIn(f"{Path('A/a.dat')} in {folder.name} is a link (a symbolic link, say), and a restore never "
                      "replaces one", message)
        self.assertTrue(os.path.islink(place), "the link is left as it is")

    def test_a_file_reported_as_a_link_behind_a_junction_is_refused(self) -> None:
        # The same where symbolic links cannot be made: the link test reports A/a.dat as one (A is a real junction).
        folder, made, place = self.linked_file()
        place.write_bytes(b"changed on the other drive")
        is_link = backup._is_link
        named = os.path.normcase(str(folder / "A" / "a.dat"))

        def reported(item) -> bool:
            return is_link(item) or os.path.normcase(os.fspath(item)) == named

        with mock.patch.object(backup, "_is_link", reported):
            message = refused_and_unchanged(self, folder, made, self.other)
        self.assertIn(f"{Path('A/a.dat')} in {folder.name} is a link (a symbolic link, say)", message)
        self.assertEqual(lp.read_bytes(place), b"changed on the other drive")

    def unchanged_alias(self) -> tuple[Path, Path, Path]:
        """Codex review on #1051: the backup holds A/a.dat (X) and b.dat (Y); A then moved to the other drive
        behind a junction and its a.dat changed to Y.  (the save, the backup, A/a.dat on the other drive)."""
        folder = self.make_save()
        write(folder / "A" / "a.dat", b"X")
        write(folder / "b.dat", b"Y")
        made = backup.copy_save_folder(folder, NOW)
        target = self.move(folder, "A")
        (target / "a.dat").write_bytes(b"Y")
        return folder, made.backup_folder, target / "a.dat"

    def test_an_unchanged_file_that_is_a_link_to_a_file_the_restore_writes_is_refused(self) -> None:
        # b.dat a symbolic link to A/a.dat: it reads Y, as the backup's b.dat, so it is unchanged -- but putting X
        # back in A/a.dat would make it X too.
        folder, made, place = self.unchanged_alias()
        (folder / "b.dat").unlink()
        try:
            os.symlink(place, folder / "b.dat")
        except OSError:
            self.skipTest("this account cannot make symbolic links")
        message = refused_and_unchanged(self, folder, made, self.other)
        self.assertIn(f"A and b.dat in {folder.name} are links", message)
        self.assertIn(f"{Path('A/a.dat')} and b.dat are one file now", message)
        self.assertEqual(lp.read_bytes(place), b"Y")
        self.assertTrue(os.path.islink(folder / "b.dat"), "the link is left as it is")

    def test_an_unchanged_file_reported_as_a_link_to_a_file_the_restore_writes_is_refused(self) -> None:
        # The same where symbolic links cannot be made: b.dat (a real file reading Y) is reported as a link that
        # leads to A/a.dat.
        folder, made, place = self.unchanged_alias()
        is_link, real = backup._is_link, backup._real
        named = os.path.normcase(str(folder / "b.dat"))

        def reported(item) -> bool:
            return is_link(item) or os.path.normcase(os.fspath(item)) == named

        def leads(path) -> Path:
            return real(place) if os.path.normcase(os.fspath(path)) == named else real(path)

        with mock.patch.object(backup, "_is_link", reported), mock.patch.object(backup, "_real", leads):
            message = refused_and_unchanged(self, folder, made, self.other)
        self.assertIn(f"A and b.dat in {folder.name} are links", message)
        self.assertIn(f"{Path('A/a.dat')} and b.dat are one file now", message)
        self.assertEqual(lp.read_bytes(place), b"Y")

    def test_unrelated_junctions_change_nothing(self) -> None:
        # Junctions the restore writes through nowhere (one to another folder of the save, whose files it does
        # restore, and one out of it) change nothing: the result is byte for byte that of a twin with no link.
        results = {}
        for name, linked in (("Twin", False), ("Linked", True)):
            folder = self.make_save(name)
            write(folder / "B" / "b.dat", b"b as backed up")
            write(folder / "B" / "gone.dat", b"removed after the backup")
            write(folder / "Notes" / "n.txt", b"n as backed up")
            if linked:
                write(self.other / "Elsewhere" / "e.dat", b"never copied, never restored")
                self.junction(folder / "Elsewhere", self.other / "Elsewhere")
                self.junction(folder / "Mirror", folder / "B")
            made = backup.copy_save_folder(folder, NOW)
            (folder / "B" / "b.dat").write_bytes(b"b edited after the backup")
            (folder / "B" / "gone.dat").unlink()
            write(folder / "B" / "new.dat", b"made after the backup")
            (folder / "Game1.ldw").write_bytes(b"ldwg save 1, played on")
            plan = backup.plan_restore(folder, made.backup_folder)
            self.assertEqual(sorted(map(str, plan.replace)), sorted(map(str, (Path("B/b.dat"), Path("Game1.ldw")))))
            self.assertEqual(plan.add, [Path("B/gone.dat")])
            self.assertEqual(plan.remove, [Path("B/new.dat")])
            result = backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
            self.assertIsNotNone(result.before_restore)
            self.assertEqual(files(folder), files(made.backup_folder))
            results[name] = files(folder, backups=True)
            if linked:
                self.assertTrue(backup._is_link(folder / "Elsewhere"))
                self.assertTrue(backup._is_link(folder / "Mirror"))
                self.assertTrue(same_place(folder / "Mirror", folder / "B"))
                self.assertEqual(files(self.other / "Elsewhere"), {"e.dat": b"never copied, never restored"})
        self.assertEqual(results["Linked"], results["Twin"])


class MovedLogsStillRestore(MovedLogsTest):
    """The log folders the player moved, and the links on the way to them, are still followed as before."""

    def test_a_moved_save_logs_folder_restores_as_before(self) -> None:
        folder = self.make_save()
        target = self.move(folder, SAVE1_LOGS)
        made = backup.copy_save_folder(folder, NOW)
        (target / "Repairs Made" / "Virtual Villagers 3 Repairs Log 1.txt").write_bytes(b"edited")
        (folder / "Game1.ldw").write_bytes(b"ldwg save 1, played on")
        backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        self.assertEqual(files(target), under(files(made.backup_folder), SAVE1_LOGS))
        self.assertEqual(lp.read_bytes(folder / "Game1.ldw"), b"ldwg save 1")
        self.assert_still_the_link(folder, SAVE1_LOGS, target)

    def test_a_link_on_the_way_to_the_logs_is_followed(self) -> None:
        # The backup made after the patcher folder moved: each save's Logs restored through it, as #1046 does.
        folder = self.make_save()
        target = self.move(folder, layout.SAVES)
        logs = target / "Save 1" / layout.SAVE_LOGS
        made = backup.copy_save_folder(folder, NOW)
        (logs / "Tribe History" / "Village History 1.txt").write_bytes(b"edited after the backup")
        backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        self.assertEqual(files(logs), under(files(made.backup_folder), SAVE1_LOGS))
        self.assert_still_the_link(folder, layout.SAVES, target)


class LogsIntoBackups(MovedLogsTest):
    """Codex review on #1051: Backups moved to another drive behind a junction, and the save's Logs a junction into
    one of those backups.  That is no moved log folder: a backup never copies a backup's files, and a restore never
    writes into one."""

    def test_a_restore_never_writes_into_a_backup_through_the_logs(self) -> None:
        folder = self.make_save()
        history = Path(layout.LOGS) / "Tribe History" / "Village History 1.txt"
        first = backup.copy_save_folder(folder, NOW).backup_folder.name
        (folder / history).write_bytes(b"Village: Hut (Save 1)\r\nthe second backup's\r\n")
        second = backup.copy_save_folder(folder, LATER).backup_folder.name
        backups = self.move(folder, backup.BACKUPS_FOLDER)
        shutil.rmtree(folder / layout.LOGS)
        self.junction(folder / layout.LOGS, backups / second / layout.LOGS)
        # The backup side: no moved log folder, so a new backup would not copy the second backup's logs.
        self.assertEqual(backup.moved_log_folders(folder), [])
        save, elsewhere = files(folder), files(self.other)
        for restore in (lambda: backup.plan_restore(folder, folder / backup.BACKUPS_FOLDER / first),
                        lambda: backup.restore_backup(folder, folder / backup.BACKUPS_FOLDER / first,
                                                      processes=NoGame(), now=LATER + (LATER - NOW))):
            with self.assertRaises(backup.RestoreRefused) as refused:
                restore()
            # Both backups (on the other drive) and the save, byte for byte; no "(before restore)" backup.
            self.assertEqual(files(self.other), elsewhere)
            self.assertEqual(files(folder), save)
            self.assertEqual(len(backup.list_backups(folder)), 2)
            message = str(refused.exception)
            self.assertIn(f"{Path(layout.LOGS)} in {folder.name} is a link (a junction, say) into its Backups "
                          "folder", message)
            self.assertIn("Nothing was changed", message)
        self.assert_still_the_link(folder, backup.BACKUPS_FOLDER, backups)
        self.assert_still_the_link(folder, layout.LOGS, backups / second / layout.LOGS)


class SecretCityRefusal(MovedLogsTest):
    """The Secret City: a refused restore links no backup again first (relink_backups), so nothing changed."""

    def test_a_refused_restore_leaves_the_faction_files_in_backups_as_they_were(self) -> None:
        folder = self.tmp / GAME_FOLDER
        save = gzip.open(SAVE).read()
        write(folder / f"{BASE}1.ldw", save)
        write(faction.faction_file(folder, 1), faction_bytes(1, [faction.fingerprint(save)]))
        # A backup made before the patcher kept the faction link (relink_backups would link it again from the
        # game's own copy, the slot's N+20), holding A/a.dat.
        old = folder / backup.BACKUPS_FOLDER / "Backup 2026-10-25 21-58-47"
        write(old / f"{BASE}1.ldw", backup.pause_save_bytes(3, save))
        write(faction.faction_file(old, 1), faction.faction_file(folder, 1).read_bytes())
        write(old / "A" / "a.dat", b"A's file, as backed up")
        write(folder / f"{BASE}21.ldw", save)
        write(folder / "B" / "a.dat", b"B's own file")
        self.junction(folder / "A", folder / "B")
        everything = files(folder, backups=True)
        for restore in (lambda: backup.restore_backup(folder, old, processes=NoGame(), now=LATER),
                        lambda: backup.prepare_restore(folder, old)):
            with self.assertRaises(backup.RestoreRefused) as refused:
                restore()
            self.assertEqual(files(folder, backups=True), everything, "the faction files in Backups too")
            self.assertIn("are one file now", str(refused.exception))
        # Not refused, the same backup is linked again as before.
        shutil.rmtree(old / "A")
        backup.prepare_restore(folder, old)
        self.assertIsNotNone(faction.entry_for(faction.faction_file(old, 1),
                                               faction.fingerprint((old / f"{BASE}1.ldw").read_bytes())))


if __name__ == "__main__":
    unittest.main()
