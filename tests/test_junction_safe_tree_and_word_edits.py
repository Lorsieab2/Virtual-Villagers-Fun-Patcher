"""Links among the files Last Names, Rename Tribe and Repair Saves & Logs edit after the log walks (#1039):

  * the Family Tree Maker's saved trees (``*.vvtree``), which Last Names re-keys (vv_last_names._plan_family_trees)
    and Rename Tribe renames the tribe in (vv_tribe_rename);
  * the logs whose like and dislike words Repair Saves & Logs corrects (the checker's old_words, which
    vv_log_tools.fix_log_words rewrites), and the set-aside roster files the checker reports.

A tree or log that is itself a link stands for a file outside the save folder, and is never edited through it; a
junction under the logs is never entered, and a junction loop does not hang the walk.  The files that are really in
the save folder change exactly as before (each run is compared with the same run in a twin folder with no links).

The junctions are real (mklink /J); a test skips when one cannot be made.  A file symbolic link is real too when this
account may make one (the test skips otherwise); a second test has an ordinary file reported as a symbolic link
(a tree by os.lstat's reparse tag, a log by the walk's link test) so the same rule is checked either way.  Each link is removed by itself (os.rmdir or
os.unlink on the link) before its temporary folder is.  Nothing here reads or writes the real Documents.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import test_tribe_rename as tr  # noqa: E402
import vv_family_tree as ft  # noqa: E402
import vv_last_names as ln  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_repair_copies as repair_copies  # noqa: E402
import vv_save_layout as layout  # noqa: E402
import vv_tribe_rename as rename  # noqa: E402
from test_junction_safe_links import LinkFolder, placeholder_lstat, write  # noqa: E402

NOW = datetime(2026, 12, 14, 9, 0, 0)
NEW = "Renamed Tribe"
SYMLINK_TAG = 0xA000000C            # IO_REPARSE_TAG_SYMLINK: a name surrogate
LOGS = "Virtual Villagers Fun Patcher Logs"
DATA = "Virtual Villagers Fun Patcher Data"
BIRTHS = "Births and Conceptions/Virtual Villagers 1 Births and Conceptions Log 1.txt"
OLD_WORDS = b"Villager 1\r\n  Name: Abc\r\n  Likes: heights\r\n\r\n"
COPY_TIME = re.compile(rb"\t\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?=\r?\n)")


def files(folder: Path) -> dict[str, bytes]:
    """Every file in ``folder`` but its backups, never through a link."""
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in lp.walk(folder)
            if "Backups" not in path.relative_to(folder).parts}


def untimed(contents: dict[str, bytes]) -> dict[str, bytes]:
    """`contents` with the time on each line of a Copies Index (src/vv_repair_copies.py) left out: two runs a second
    apart write the same lines at different times."""
    return {name: COPY_TIME.sub(b"\t<time>", data) if name.endswith(repair_copies.INDEX) else data
            for name, data in contents.items()}


class SavedTreeLinks(LinkFolder):
    """A saved Family Tree that is a link: Rename Tribe and Last Names never edit it."""

    GAME = 3

    def setUp(self) -> None:
        super().setUp()
        self.documents = self.tmp / "Documents"

    def make(self, suffix: str) -> tuple[rename.GameSaves, Path, str]:
        game, folder = tr.SaveFolderTest.make_folder(self, "huttest", self.GAME, suffix)
        old = rename.save_name(game, game.save_path(folder, 1).read_bytes())
        self.tree(folder / ft.TREES / f"{old} (Save 1) Family Tree{ft.TREE_SUFFIX}", old)
        return game, folder, old

    def tree(self, path: Path, tribe: str) -> Path:
        return write(path, json.dumps({"format": 1, "game": self.GAME, "slot": 1, "tribe": tribe,
                                       "edits": {"marks": {"Abc": 1}}}, indent=1).encode("utf-8"))

    def planned(self, folder: Path) -> list[Path]:
        """The trees Last Names would rewrite (every one of the save's: the re-keying is made to change each)."""
        plan = SimpleNamespace(changes=[])
        with mock.patch.object(ft, "renamed_keys", lambda text, renames: text + " "):
            ln._plan_family_trees(plan, folder, self.GAME, 1, {})
        return [change.path for change in plan.changes]

    def twin(self) -> dict[str, bytes]:
        """The same rename in a folder with no links: what the save's own trees must become."""
        game, folder, _old = self.make("Twin")
        rename.rename_tribe(game, folder, 1, NEW, processes=tr.FakeProcesses(), now=NOW)
        return files(folder / ft.TREES)

    def check(self, game: rename.GameSaves, folder: Path, linked: Path, outside: Path) -> None:
        mine = next(p for p in (folder / ft.TREES).iterdir() if p != linked)
        self.assertEqual(self.planned(folder), [mine], "Last Names never re-keys a tree through a link")
        before = outside.read_bytes()
        result = rename.rename_tribe(game, folder, 1, NEW, processes=tr.FakeProcesses(), now=NOW)
        self.assertEqual(outside.read_bytes(), before, "the linked tree is not edited")
        self.assertNotIn(linked, result.data)
        self.assertIn(mine, result.data)
        self.assertEqual({k: v for k, v in files(folder / ft.TREES).items() if k != linked.name}, self.twin(),
                         "the save's own tree is renamed exactly as before")

    def test_a_tree_that_is_a_symbolic_link_is_not_edited(self) -> None:
        game, folder, old = self.make("Modded")
        outside = self.tree(self.tmp / "Outside" / f"Elsewhere{ft.TREE_SUFFIX}", old)
        linked = folder / ft.TREES / f"Linked Tree{ft.TREE_SUFFIX}"
        try:
            os.symlink(outside, linked)
        except (OSError, NotImplementedError):
            self.skipTest("this account cannot make symbolic links")
        self.addCleanup(self._remove_link, linked)
        self.check(game, folder, linked, outside)

    def test_a_tree_windows_calls_a_symbolic_link_is_not_edited(self) -> None:
        game, folder, old = self.make("Modded")
        linked = self.tree(folder / ft.TREES / f"Linked Tree{ft.TREE_SUFFIX}", old)
        with mock.patch.object(os, "lstat", placeholder_lstat(SYMLINK_TAG, "Linked Tree")):
            self.check(game, folder, linked, linked)

    def test_the_trees_are_still_renamed(self) -> None:
        after = self.twin()
        (data,) = after.values()
        self.assertEqual(json.loads(data)["tribe"], NEW)


class LogWordLinks(LinkFolder):
    """Repair Saves & Logs' like and dislike words (checker.old_words, vv_log_tools.fix_log_words)."""

    def make_save(self, folder: Path) -> Path:
        write(folder / LOGS / BIRTHS, OLD_WORDS)
        write(folder / layout.save_root(1) / layout.SAVE_LOGS / layout.DEATHS_LOGS
              / "Virtual Villagers 1 Deaths Log 1.txt", OLD_WORDS)
        return folder

    def outside_logs(self) -> Path:
        """Logs outside the save folder with the old words: no repair may reach them."""
        outside = self.tmp / "Outside"
        write(outside / "Virtual Villagers 1 Deaths Log 1.txt", OLD_WORDS)
        write(outside / "Virtual Villagers 1 Births and Conceptions Log 2.txt", OLD_WORDS)
        return outside

    def twin(self) -> dict[str, bytes]:
        """The same repair in a folder with no links: what the save's logs must become."""
        folder = self.make_save(self.tmp / "Twin")
        tools.fix_log_words(folder, 1)
        return files(folder)

    def test_a_junction_out_of_the_logs_is_not_entered(self) -> None:
        folder = self.make_save(self.tmp / "Save")
        outside = self.outside_logs()
        self.junction(folder / LOGS / "Deaths", outside)
        self.junction(folder / layout.save_root(1) / layout.SAVE_LOGS / "Unaccounted Villagers", outside)
        checker = tools.load_checker()
        found = [f.path for f in self.finishes(lambda: checker.old_words(folder, 1))]
        self.assertEqual(len(found), 2, found)
        self.assertFalse([p for p in found if p.is_relative_to(outside) or "Deaths" in p.parts
                          or "Unaccounted Villagers" in p.parts], found)
        before = files(outside)
        self.finishes(lambda: tools.fix_log_words(folder, 1))
        self.assertEqual(files(outside), before, "nothing outside the save folder is touched")
        self.assertEqual(untimed(files(folder)), untimed(self.twin()),
                         "the save's own logs are corrected exactly as before")

    def test_a_log_that_is_a_symbolic_link_is_not_edited(self) -> None:
        folder = self.make_save(self.tmp / "Save")
        outside = self.outside_logs() / "Virtual Villagers 1 Births and Conceptions Log 2.txt"
        linked = folder / LOGS / "Births and Conceptions" / outside.name
        try:
            os.symlink(outside, linked)
        except (OSError, NotImplementedError):
            self.skipTest("this account cannot make symbolic links")
        self.addCleanup(self._remove_link, linked)
        before = outside.read_bytes()
        tools.fix_log_words(folder, 1)
        self.assertEqual(outside.read_bytes(), before, "the linked log is not edited")
        self.assertTrue(os.path.islink(linked), "the link itself is left in place")
        self.assertEqual(untimed({k: v for k, v in files(folder).items() if not k.endswith(outside.name)}),
                         untimed(self.twin()))

    def test_a_log_windows_calls_a_symbolic_link_is_not_edited(self) -> None:
        folder = self.make_save(self.tmp / "Save")
        linked = write(folder / LOGS / "Births and Conceptions" / "Virtual Villagers 1 Births and Conceptions Log 2.txt",
                       OLD_WORDS)
        real = lp.is_link

        def is_link(item) -> bool:          # the walk examines each os.DirEntry, not os.lstat
            return "Conceptions Log 2" in getattr(item, "name", os.fspath(item)) or real(item)

        with mock.patch.object(lp, "is_link", is_link):
            tools.fix_log_words(folder, 1)
        self.assertEqual(linked.read_bytes(), OLD_WORDS, "the linked log is not edited")
        self.assertEqual(untimed({k: v for k, v in files(folder).items() if not k.endswith(linked.name)}),
                         untimed(self.twin()))

    def test_a_junction_loop_ends(self) -> None:
        folder = self.make_save(self.tmp / "Save")
        self.junction(folder / LOGS / "Births and Conceptions" / "loop", folder / LOGS)
        self.junction(folder / LOGS / "loop", folder)
        checker = tools.load_checker()
        found = [f.path for f in self.finishes(lambda: checker.old_words(folder, 1))]
        self.assertEqual(len(found), 2, found)
        self.assertFalse([p for p in found if "loop" in p.parts], found)
        self.finishes(lambda: tools.fix_log_words(folder, 1))
        self.assertEqual(untimed(files(folder)), untimed(self.twin()))

    def test_the_logs_are_still_corrected(self) -> None:
        after = self.twin()
        word = tools.load_checker().WORD_FIXES[1]["heights"].encode("ascii")
        self.assertEqual(after[f"{LOGS}/{BIRTHS}"], OLD_WORDS.replace(b"heights", word))


class SetAsideRosterLinks(LinkFolder):
    """The checker's note on a roster file set aside as another village's (check_rosters): read only, but a junction
    loop must neither hang it nor repeat the note."""

    def test_a_junction_loop_lists_each_file_once(self) -> None:
        folder = self.tmp / "Save"
        aside = write(folder / DATA / "Village Rosters" / "Virtual Villagers 1 Village Roster - Save 1.dat"
                      ".previous-village-1", b"aside")
        self.junction(aside.parent / "loop", folder / DATA)
        self.junction(folder / DATA / "loop", folder)
        checker = tools.load_checker()
        rep = checker.Report()
        self.finishes(lambda: checker.check_rosters(folder, 1, 1, [], rep))
        notes = [text for _, _, text in rep.lines if "previous-village" in text]
        self.assertEqual(len(notes), 1, notes)
        self.assertIn(aside.name, notes[0])


if __name__ == "__main__":
    import unittest
    unittest.main()
