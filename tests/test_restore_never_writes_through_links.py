"""Restore Saves never writes or removes a file through a link inside the save folder ("nothing may corrupt game
data").

A backup never follows a junction or symbolic link inside the save folder (vv_save_backup.files_to_back_up), so a
restore must never write through one either.  Before this rule a backup holding A/a.dat, restored after A became a
junction to B in the same save folder, planned to add A/a.dat and remove B/a.dat (B/a.dat was not in the backup):
it wrote A/a.dat through the junction over B/a.dat, then deleted B/a.dat, and reported success.  Both files were
gone from the save; the old B/a.dat was left only in the "(before restore)" backup.

Now plan_restore refuses, before the "(before restore)" backup is made, when a folder on the way to a file the
restore would replace, add or remove (or the file itself) is a link.  The only links followed are the log folders
the player moved (vv_save_backup.moved_log_folders) and the links on the way to them, as before; below such a
folder the rule of #1046 (_link_below) applies.

The junctions are real (mklink /J, which needs no administrator rights); a test skips when one cannot be made.
Nothing here reads or writes the real Documents.
"""
from __future__ import annotations

import os
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_long_paths as lp  # noqa: E402
import vv_save_backup as backup  # noqa: E402
import vv_save_layout as layout  # noqa: E402
from test_backup_moved_logs import LATER, NOW, SAVE1_LOGS, MovedLogsTest, files, under  # noqa: E402
from test_junction_safe_links import write  # noqa: E402
from test_last_names_rename import NoGame  # noqa: E402


def same_place(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


class LinkInsideTheSaveFolder(MovedLogsTest):
    """A junction inside an ordinary save folder, to another folder in it."""

    def test_a_restore_never_writes_through_a_junction_to_another_folder_of_the_save(self) -> None:
        # The repro: the backup holds A/a.dat; later A becomes a junction to B, and B/a.dat exists.
        folder = self.make_save()
        write(folder / "A" / "a.dat", b"A's file, as backed up")
        made = backup.copy_save_folder(folder, NOW)
        write(folder / "B" / "a.dat", b"B's own file, never backed up")
        shutil.rmtree(folder / "A")
        self.junction(folder / "A", folder / "B")
        everything = files(folder, backups=True)
        in_b = files(folder / "B")
        for restore in (lambda: backup.plan_restore(folder, made.backup_folder),
                        lambda: backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)):
            with self.assertRaises(backup.RestoreRefused) as refused:
                restore()
            message = str(refused.exception)
            self.assertIn(f"{Path('A')} in {folder.name} is a link", message)
            self.assertIn(f"{Path('A') / 'a.dat'} cannot be put back", message)
            self.assertIn("Nothing was changed", message)
            # Nothing changed, byte for byte: every file in the save (Backups too) and the junction's target; no
            # "(before restore)" backup was made, and the junction is still the junction.
            self.assertEqual(files(folder, backups=True), everything)
            self.assertEqual(files(folder / "B"), in_b)
            self.assertEqual(len(backup.list_backups(folder)), 1)
            self.assertTrue(backup._is_link(folder / "A"), "the junction is left as it is")
            self.assertTrue(same_place(folder / "A", folder / "B"))

    def test_a_restore_never_writes_through_a_junction_out_of_the_save_folder(self) -> None:
        # The same through a junction that leads out of the save folder (a moved Data folder): the file there is
        # in no backup, so writing over it could never be undone.
        folder = self.make_save()
        write(folder / layout.DATA / "x.dat", b"as backed up")
        made = backup.copy_save_folder(folder, NOW)
        write(self.other / "Data" / "x.dat", b"only on the other drive")
        shutil.rmtree(folder / layout.DATA)
        self.junction(folder / layout.DATA, self.other / "Data")
        everything = files(folder, backups=True)
        with self.assertRaises(backup.RestoreRefused) as refused:
            backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        self.assertIn(f"{Path(layout.DATA)} in {folder.name} is a link", str(refused.exception))
        self.assertEqual(files(folder, backups=True), everything)
        self.assertEqual(lp.read_bytes(self.other / "Data" / "x.dat"), b"only on the other drive")
        self.assertEqual(len(backup.list_backups(folder)), 1)

    def test_a_restore_with_no_link_on_its_way_is_exactly_as_without_any_link(self) -> None:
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

    def test_a_link_on_the_way_to_the_logs_is_followed_for_the_logs_only(self) -> None:
        # "Virtual Villagers Fun Patcher" (every save's Logs and Data) moved to the other drive: each save's Logs
        # is backed up and restored through it, as #1046 does.
        folder = self.make_save()
        target = self.move(folder, layout.SAVES)
        logs = target / "Save 1" / layout.SAVE_LOGS
        made = backup.copy_save_folder(folder, NOW)
        (logs / "Tribe History" / "Village History 1.txt").write_bytes(b"edited after the backup")
        backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        self.assertEqual(files(logs), under(files(made.backup_folder), SAVE1_LOGS))
        self.assert_still_the_link(folder, layout.SAVES, target)

    def test_a_link_on_the_way_to_the_logs_is_never_written_through_for_other_files(self) -> None:
        # A backup made before that folder was moved holds Save 1's Data too, which no backup copies through the
        # link: putting it back through the link is refused, nothing changed.
        folder = self.make_save()
        made = backup.copy_save_folder(folder, NOW)
        target = self.move(folder, layout.SAVES)
        data = target / "Save 1" / layout.SAVE_DATA / "Village Masks - Save 1.dat"
        data.write_bytes(b"masks changed on the other drive")
        everything = files(folder, backups=True)
        on_the_drive = files(target)
        with self.assertRaises(backup.RestoreRefused) as refused:
            backup.restore_backup(folder, made.backup_folder, processes=NoGame(), now=LATER)
        self.assertIn(f"{Path(layout.SAVES)} in {folder.name} is a link", str(refused.exception))
        self.assertIn("Nothing was changed", str(refused.exception))
        self.assertEqual(files(folder, backups=True), everything)
        self.assertEqual(files(target), on_the_drive)
        self.assertEqual(len(backup.list_backups(folder)), 1)
        self.assert_still_the_link(folder, layout.SAVES, target)


if __name__ == "__main__":
    unittest.main()
