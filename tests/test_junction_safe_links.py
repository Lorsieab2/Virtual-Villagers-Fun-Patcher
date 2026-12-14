"""Links in the folders the patcher copies, moves, backs up or deletes (src/vv_recycle.py is_link, the one link
test; ported from the Fish & Plant Tycoon Fix Patcher's finding).

os.path.islink and Path.is_symlink do not see a Windows junction, and os.walk, Path.rglob and shutil.copytree all
enter one: a copy-everything walk could follow a junction out of the save folder, and a junction to its own parent
would loop.  Every save-folder walk here must neither enter nor copy through a junction or symbolic link, and must
still copy a cloud placeholder (OneDrive), whose reparse tag is not a name surrogate.  The copy of the game folder
still copies through its links (as it always has), and only refuses a link that would make it loop.

The junctions are real (mklink /J, which needs no administrator rights); a test skips when one cannot be made.
Each is removed by itself (os.rmdir on the link) before its temporary folder is.  Nothing here reads or writes the
real Documents.
"""
from __future__ import annotations

import os
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import transparency  # noqa: E402
import vv_copy_slot  # noqa: E402
import vv_delete_slot  # noqa: E402
import vv_fun_patcher  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_recycle  # noqa: E402
import vv_save_backup as backup  # noqa: E402
import vv_save_folder as sf  # noqa: E402

NOW = datetime(2026, 12, 13, 10, 30, 0)
STEM = "Virtual Villagers - The Secret City - Modded"
WINDOWS = sys.platform == "win32"
ONEDRIVE_TAG = 0x9000701A            # IO_REPARSE_TAG_CLOUD_7: a cloud placeholder, not a name surrogate
_real_lstat = os.lstat


def write(path: Path, data: bytes = b"data") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


class LinkFolder(unittest.TestCase):
    """A temporary folder (under TEMP) and the junctions made in it, each removed by itself first."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def junction(self, link: Path, target: Path) -> Path:
        if not WINDOWS:
            self.skipTest("junctions are a Windows feature")
        link.parent.mkdir(parents=True, exist_ok=True)
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                              capture_output=True, text=True)
        if made.returncode != 0 or not os.path.lexists(link):
            self.skipTest(f"a junction could not be made here ({(made.stderr or made.stdout).strip()})")
        self.addCleanup(self._remove_link, link)
        return link

    def directory_symlink(self, link: Path, target: Path) -> Path:
        link.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.symlink(target, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this account cannot make symbolic links")
        self.addCleanup(self._remove_link, link)
        return link

    @staticmethod
    def _remove_link(link: Path) -> None:
        # The link itself, never what it points to (never rmtree through it).
        if os.path.lexists(link):
            try:
                os.rmdir(link)
            except OSError:
                os.unlink(link)

    def outside(self) -> Path:
        """A folder outside the save folder, holding a file no walk may reach."""
        return write(self.tmp / "Outside" / "secret.txt", b"not a save").parent

    def finishes(self, work, seconds: float = 60.0):
        """Run ``work`` and fail (rather than hang the suite) if it loops."""
        done: dict = {}

        def run() -> None:
            try:
                done["result"] = work()
            except BaseException as exc:           # noqa: BLE001 -- re-raised below
                done["error"] = exc

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        thread.join(seconds)
        self.assertFalse(thread.is_alive(), "the walk did not finish: it looped through a junction")
        if "error" in done:
            raise done["error"]
        return done["result"]


def placeholder_lstat(tag: int, marked: str):
    """os.lstat as Windows reports a reparse point with ``tag`` for every path whose name contains ``marked``."""

    def fake(path, *args, **kwargs):
        found = _real_lstat(path, *args, **kwargs)
        if marked not in os.fspath(path):
            return found
        return SimpleNamespace(st_mode=found.st_mode, st_size=found.st_size, st_mtime=found.st_mtime,
                               st_file_attributes=getattr(found, "st_file_attributes", 0) | 0x400,
                               st_reparse_tag=tag)
    return fake


class IsLinkTests(LinkFolder):
    def test_a_junction_is_a_link(self) -> None:
        link = self.junction(self.tmp / "link", self.outside())
        self.assertFalse(os.path.islink(link))          # the gap: Python's own test misses it
        self.assertTrue(vv_recycle.is_link(link))
        self.assertTrue(vv_recycle.is_link(str(link)))
        with os.scandir(self.tmp) as scan:
            entry = next(e for e in scan if e.name == "link")
        self.assertTrue(vv_recycle.is_link(entry))

    def test_a_directory_symlink_is_a_link(self) -> None:
        link = self.directory_symlink(self.tmp / "link", self.outside())
        self.assertTrue(vv_recycle.is_link(link))

    def test_a_folder_and_a_file_are_not(self) -> None:
        folder = self.outside()
        self.assertFalse(vv_recycle.is_link(folder))
        self.assertFalse(vv_recycle.is_link(folder / "secret.txt"))

    def test_something_gone_is_not_a_link(self) -> None:
        self.assertFalse(vv_recycle.is_link(self.tmp / "never made"))

    def test_the_one_helper_everywhere(self) -> None:
        self.assertIs(lp.is_link, vv_recycle.is_link)
        self.assertIs(backup._is_link, vv_recycle.is_link)
        self.assertIs(sf.is_link, vv_recycle.is_link)

    def test_a_long_junction_is_seen(self) -> None:
        if not WINDOWS:
            self.skipTest("Windows paths")
        deep = self.tmp / ("d" * 120) / ("e" * 120)
        lp.makedirs(deep)
        link = deep / ("junction " + "j" * 40)
        self.assertTrue(lp.too_long(link))
        made = subprocess.run(["cmd", "/c", "mklink", "/J", os.fspath(lp.extended(link)), str(self.outside())],
                              capture_output=True, text=True)
        if made.returncode != 0:
            self.skipTest("mklink does not take a long path here")
        self.addCleanup(lambda: os.rmdir(lp.extended(link)) if os.path.lexists(lp.extended(link)) else None)
        self.assertTrue(vv_recycle.is_link(link))

    def test_a_cloud_placeholder_is_not_a_link(self) -> None:
        folder = self.outside()
        with mock.patch.object(os, "lstat", placeholder_lstat(ONEDRIVE_TAG, "Outside")):
            self.assertFalse(vv_recycle.is_link(folder))
            self.assertFalse(vv_recycle.is_link(folder / "secret.txt"))
        # The same mock with the name-surrogate bit is a link: the mock is what is read.
        with mock.patch.object(os, "lstat", placeholder_lstat(ONEDRIVE_TAG | 0x20000000, "Outside")):
            self.assertTrue(vv_recycle.is_link(folder))

    def test_without_windows_fields_it_is_islinks_answer(self) -> None:
        plain = SimpleNamespace(st_mode=stat.S_IFDIR | 0o755)
        symlink = SimpleNamespace(st_mode=stat.S_IFLNK | 0o777)
        with mock.patch.object(os, "lstat", return_value=plain):
            self.assertFalse(vv_recycle.is_link(self.tmp))
        with mock.patch.object(os, "lstat", return_value=symlink):
            self.assertTrue(vv_recycle.is_link(self.tmp))


class SaveFolderSwitchTests(LinkFolder):
    """Custom Save Folder's copy-everything inventory (vv_save_folder.files_in and the Save Folder Backups listing)."""

    def save_folder(self) -> Path:
        folder = self.tmp / "LDW" / STEM
        write(folder / "Virtual Villagers - The Secret City1.ldw", b"slot one")
        write(folder / "Virtual Villagers Fun Patcher" / "Save 1" / "Logs" / "log.txt", b"log")
        return folder

    def test_files_in_does_not_walk_into_a_junction(self) -> None:
        folder = self.save_folder()
        self.junction(folder / "Virtual Villagers Fun Patcher" / "linked", self.outside())
        found = sf.files_in(folder)
        self.assertEqual(sorted(p.as_posix() for p in found),
                         ["Virtual Villagers - The Secret City1.ldw", "Virtual Villagers Fun Patcher/Save 1/Logs/log.txt"])

    def test_a_junction_loop_does_not_hang(self) -> None:
        folder = self.save_folder()
        self.junction(folder / "Virtual Villagers Fun Patcher" / "loop", folder)
        self.junction(folder / "Virtual Villagers Fun Patcher" / "Save 1" / "loop", folder)
        found = self.finishes(lambda: sf.files_in(folder))
        self.assertEqual(len(found), 2)

    def test_the_backups_listing_passes_a_linked_backup_by(self) -> None:
        folder = self.save_folder()
        ldw = folder.parent
        real = write(ldw / sf.BACKUPS / f"{STEM} 2026-12-01 09-00" / "kept.ldw", b"kept").parent
        self.junction(real / "linked", self.outside())
        self.junction(ldw / sf.BACKUPS / f"{STEM} 2026-12-02 09-00", self.outside())
        found = [relative.as_posix() for relative, _path in sf.inventory(ldw, STEM)]
        self.assertIn(f"{sf.BACKUPS}/{STEM} 2026-12-01 09-00/kept.ldw", found)
        self.assertFalse([r for r in found if "secret.txt" in r or "2026-12-02" in r], found)

    def test_a_cloud_placeholder_is_still_copied(self) -> None:
        folder = self.save_folder()
        write(folder / "Cloud Folder" / "synced.txt", b"in OneDrive")
        with mock.patch.object(os, "lstat", placeholder_lstat(ONEDRIVE_TAG, "Cloud Folder")):
            found = [p.as_posix() for p in sf.files_in(folder)]
        self.assertIn("Cloud Folder/synced.txt", found)


class BackupTests(LinkFolder):
    """Back Up Saves (vv_save_backup: files_to_back_up and the copy)."""

    def save_folder(self) -> Path:
        folder = self.tmp / "Documents" / "LDW" / STEM
        write(folder / "Virtual Villagers - The Secret City0.ldw", b"slot zero")
        write(folder / "Virtual Villagers - The Secret City1.ldw", b"slot one")
        write(folder / "Virtual Villagers Fun Patcher Data" / "Masks" / "masks_1.dat", b"masks")
        return folder

    def test_a_backup_does_not_copy_a_junctions_files(self) -> None:
        folder = self.save_folder()
        self.junction(folder / "Virtual Villagers Fun Patcher Data" / "linked", self.outside())
        self.junction(folder / "Virtual Villagers Fun Patcher Data" / "loop", folder)
        made = self.finishes(lambda: backup.copy_save_folder(folder, NOW))
        copied = [p.relative_to(made.backup_folder).as_posix() for p in lp.walk(made.backup_folder)]
        self.assertFalse([p for p in copied if "secret.txt" in p or "linked" in p or "loop" in p], copied)
        self.assertIn("Virtual Villagers Fun Patcher Data/Masks/masks_1.dat", copied)
        for name in ("linked", "loop"):
            self.assertFalse(os.path.lexists(made.backup_folder / "Virtual Villagers Fun Patcher Data" / name))

    def test_a_cloud_placeholder_is_still_backed_up(self) -> None:
        folder = self.save_folder()
        write(folder / "Cloud Folder" / "synced.txt", b"in OneDrive")
        with mock.patch.object(os, "lstat", placeholder_lstat(ONEDRIVE_TAG, "Cloud Folder")):
            relatives = [r.as_posix() for r in backup.files_to_back_up(folder)]
        self.assertIn("Cloud Folder/synced.txt", relatives)


class EmptyFolderRemovalTests(LinkFolder):
    """Delete, Move and Copy Player Slot remove the folders they emptied: never through a junction."""

    def test_folders_never_lists_through_a_link(self) -> None:
        root = self.tmp / "root"
        (root / "a" / "b").mkdir(parents=True)
        self.junction(root / "a" / "linked", self.outside())
        self.junction(root / "loop", root)
        found = self.finishes(lambda: lp.folders(root))
        self.assertEqual([p.relative_to(root).as_posix() for p in found], ["a/b", "a"])

    def test_delete_slot_leaves_the_folders_a_junction_points_to(self) -> None:
        root = self.tmp / "Save 1"
        (root / "emptied" / "deeper").mkdir(parents=True)
        elsewhere = self.tmp / "Elsewhere"
        (elsewhere / "empty").mkdir(parents=True)
        self.junction(root / "linked", elsewhere)
        self.finishes(lambda: vv_delete_slot._remove_empty([root]))
        self.assertTrue((elsewhere / "empty").is_dir())
        self.assertFalse((root / "emptied").exists())
        self.assertTrue(os.path.lexists(root / "linked"))

    def test_a_rolled_back_copy_leaves_the_folders_a_junction_points_to(self) -> None:
        aside = self.tmp / "Backups" / "Replaced"
        (aside / "emptied").mkdir(parents=True)
        elsewhere = self.tmp / "Elsewhere"
        (elsewhere / "empty").mkdir(parents=True)
        self.junction(aside / "linked", elsewhere)
        self.finishes(lambda: vv_copy_slot._drop_empty_aside(aside))
        self.assertTrue((elsewhere / "empty").is_dir())
        self.assertFalse((aside / "emptied").exists())


class GameFolderCopyTests(LinkFolder):
    """The patcher's copy of the game folder (vv_fun_patcher._copy_game_folder_direct) goes THROUGH a link, as it
    always has: a linked folder is copied as real files.  Only a link back to a folder the copy is already inside
    is refused, before anything is copied, since copying it would never end."""

    def game(self) -> Path:
        game = self.tmp / "Games" / "Virtual Villagers"
        write(game / "Virtual Villagers.exe", b"MZ game")
        write(game / "Images" / "picture.png", b"picture")
        return game

    def copy(self, game: Path, output: Path | None = None) -> Path:
        output = output or self.tmp / "Output"
        destination = output / "Virtual Villagers - Modded"
        self.finishes(lambda: vv_fun_patcher._copy_game_folder_direct(game, destination, False, output))
        return destination

    def refused(self, game: Path, output: Path | None = None) -> str:
        output = output or self.tmp / "Output"
        with self.assertRaises(vv_fun_patcher.PatcherError) as caught:
            self.finishes(lambda: vv_fun_patcher._copy_game_folder_direct(
                game, output / "Virtual Villagers - Modded", False, output))
        self.assertFalse((output / "Virtual Villagers - Modded").exists())
        return str(caught.exception)

    def test_a_junctioned_folder_is_copied_through_as_real_files(self) -> None:
        game = self.game()
        self.junction(game / "Images" / "linked", self.outside())
        copy = self.copy(game)
        self.assertEqual((copy / "Images" / "linked" / "secret.txt").read_bytes(), b"not a save")
        self.assertFalse(vv_recycle.is_link(copy / "Images" / "linked"))      # a real folder in the copy
        self.assertTrue((copy / "Images" / "picture.png").is_file())
        compared = transparency.directory_comparison(game, copy)
        self.assertEqual(compared["removed"], [])
        self.assertEqual(compared["unchanged_count"], 3)

    def test_a_junction_to_the_game_folder_is_refused(self) -> None:
        game = self.game()
        self.junction(game / "Images" / "loop", game)
        message = self.refused(game)
        self.assertIn("would never end", message)
        self.assertIn("Nothing was copied", message)
        self.assertIn(str(game / "Images" / "loop"), message)

    def test_a_junction_to_a_folder_holding_the_game_folder_is_refused(self) -> None:
        game = self.game()
        self.junction(game / "up", game.parent)
        self.assertIn("would never end", self.refused(game))

    def test_a_loop_inside_a_linked_folder_is_refused(self) -> None:
        game = self.game()
        elsewhere = self.outside()
        self.junction(game / "linked", elsewhere)
        self.junction(elsewhere / "back", elsewhere)
        self.assertIn("would never end", self.refused(game))

    def test_the_path_length_check_refuses_the_same_loop_first(self) -> None:
        game = self.game()
        self.junction(game / "loop", game)
        with self.assertRaises(vv_fun_patcher.PatcherError):
            self.finishes(lambda: vv_fun_patcher._game_opened_relatives([], None, game))

    def test_a_copy_inside_the_game_folder_is_refused(self) -> None:
        game = self.game()
        self.refused(game, output=game)
        self.refused(game, output=game / "Images")
        # ...also when reached through a junction elsewhere.
        self.refused(game, output=self.junction(self.tmp / "Shortcut", game))


if __name__ == "__main__":
    unittest.main()
