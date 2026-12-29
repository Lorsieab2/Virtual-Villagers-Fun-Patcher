"""Repair Saves & Logs' "Shorten Long File Names..." (src/vv_shorten_names.py; the owner, 2026-12-29: "for the
patcher files in the save folder use short filenames. I keep getting path too long errors").

An older build's backups and repair copies, some past 259 characters, are renamed with Windows' long paths
turned off (`MaxPath`): every byte and time stays, Restore Saves lists and restores the same, and every reader
of the copies still finds them.  Nothing happens while the game runs, or if the folder changed since the list."""
from __future__ import annotations

import os
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import test_log_tools as tl  # noqa: E402
import vv1_parents_restore as parents  # noqa: E402
import vv_history_revision as hr  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_reconcile as rc  # noqa: E402
import vv_repair_copies as copies  # noqa: E402
import vv_save_backup as backup  # noqa: E402
import vv_save_layout as layout  # noqa: E402
import vv_shorten_names as sn  # noqa: E402
import test_history_undo as undo  # noqa: E402
import test_long_paths as long_paths  # noqa: E402
from test_long_paths import MaxPath, OLD_COPIES, put  # noqa: E402

SHARED = f"{layout.DATA}\\{layout.COPIES}"
OWN = f"{layout.SAVES}\\Save 1\\Data\\{layout.COPIES}"
OLD_BACKUPS = {
    "Backup 2026-10-01 10-00-00": (datetime(2026, 10, 1, 10, 0, 0), ""),         # test_log_tools' own
    "Backup 2026-10-01 12-30-05": (datetime(2026, 10, 1, 12, 30, 5), ""),
    "Backup 2026-10-01 12-30-05 (2) (before restore)": (datetime(2026, 10, 1, 12, 30, 5), "(before restore)"),
    "Backup 2026-10-01 12-30-59 before parents restore": (datetime(2026, 10, 1, 12, 30, 59), "(before parents restore)"),
    "Backup 2026-10-02 09-00-00 (before repair re-arm)": (datetime(2026, 10, 2, 9, 0, 0), "(before repair re-arm)"),
}


def tree(folder: Path) -> dict[str, tuple[bytes, int]]:
    return {str(p.relative_to(folder)): (lp.read_bytes(p), lp.stat(p).st_mtime_ns) for p in lp.walk(folder)}


class ShortenTests(long_paths.LongSaveFolder):
    def setUp(self) -> None:
        super().setUp()
        self.live = tree(self.folder)
        for k, name in enumerate(OLD_BACKUPS):
            for rel in ("huttest.dat", *OLD_COPIES, f"{layout.LOGS}\\Deaths\\Virtual Villagers 1 Deaths Log 1.txt"):
                put(self.folder / "Backups" / name / rel, f"{k} {rel}".encode())
        put(self.folder / "Backups" / "Backup 2026-10-03 09-00-00 INCOMPLETE" / "x.dat", b"x")
        put(self.folder / "Backups" / "My own - Copy" / "x.dat", b"mine")

    def run_it(self) -> sn.Result:
        return sn.shorten(self.folder, tl.FakeProcesses(), confirmed=sn.plan(self.folder))

    def listed(self) -> list:
        return [(i.when, i.suffix, i.file_count, i.size, i.villages) for i in backup.list_backups(self.folder)]

    def contents(self) -> list[dict]:
        return [{str(k): (lp.read_bytes(v), lp.stat(v).st_mtime_ns) for k, v in backup.backup_contents(i.path).items()}
                for i in backup.list_backups(self.folder)]

    # The inherited tests are test_long_paths' own; only the fixture is wanted here.
    for _name in [n for n in dir(long_paths.LongSaveFolder) if n.startswith("test_")]:
        locals()[_name] = None
    del _name

    def test_every_backup_is_short_listed_as_before_and_whole(self) -> None:
        with MaxPath():
            before, held = self.listed(), self.contents()
            self.assertEqual({(w, s) for w, s, *_ in before}, set(OLD_BACKUPS.values()))
            result = self.run_it()
            self.assertEqual(result.problems, [])
            self.assertEqual(result.backups, 6)
            self.assertEqual(self.listed(), before, "the same dates, labels, sizes and order")
            self.assertEqual(self.contents(), held, "every file at its own place, its bytes and time kept")
            self.assertEqual({i.path.name for i in backup.list_backups(self.folder)},
                             {"2026-10-01 1000", "2026-10-01 1230", "2026-10-01 1230 2", "2026-10-01 1230 3", "2026-10-02 0900"})
            for path in lp.walk(self.folder):
                self.assertFalse(lp.too_long(path), str(path))
            # A copy that stopped part-way gets this build's name for one and is still never listed; a folder
            # of the player's own keeps its name.
            self.assertTrue((self.folder / "Backups" / "2026-10-03 0900 INCOMPLETE" / "x.dat").is_file())
            self.assertTrue((self.folder / "Backups" / "My own - Copy" / "x.dat").is_file())

    def test_a_restore_after_it_puts_every_long_file_back_at_its_own_place(self) -> None:
        with MaxPath():
            self.run_it()
            first = backup.list_backups(self.folder)[-2]
            backup.restore_backup(self.folder, first.path, processes=tl.FakeProcesses(), now=datetime(2026, 12, 29))
            for rel in OLD_COPIES:
                self.assertEqual(lp.read_bytes(self.folder / rel), f"1 {rel}".encode())

    def test_the_copies_are_short_and_the_index_says_what_they_are(self) -> None:
        with MaxPath():
            result = self.run_it()
            self.assertEqual((result.copies, result.problems), (3, []))
            kept = {k.was: k for k in copies.all_kept(self.folder)}
            self.assertEqual(set(kept), {rel.rpartition("\\")[2] for rel in OLD_COPIES})
            for k, rel in enumerate(OLD_COPIES):
                entry = kept[rel.rpartition("\\")[2]]
                self.assertEqual(lp.read_bytes(entry.copy), f"older copy {k}".encode())
                self.assertEqual(str(entry.copy.parent.relative_to(self.folder)), OWN if rel.startswith(layout.SAVES + "\\") else SHARED)
                self.assertTrue(copies.BAK.match(entry.copy.name))
            births, repaired, restored = (kept[rel.rpartition("\\")[2]] for rel in OLD_COPIES)
            self.assertEqual(births.original, f"{layout.LOGS}\\Save 1\\Births and Conceptions\\"
                                              "Virtual Villagers 1 Births and Conceptions Log 1.txt")
            self.assertEqual((births.reason, births.when), ("before-rename-records-20261014-000007", "2026-10-14 00:00:07"))
            self.assertEqual(repaired.reason, "before-v1.35.58-repair")
            self.assertEqual(restored.reason, "before-parents-restore")
            self.assertEqual(restored.original, f"{layout.SAVES}\\Save 1\\Data\\Parents (A New Home)\\"
                                                "Virtual Villagers 1 Parentage Records - Save 1.dat")
            # The folders the copies were in are gone; the copies' own folder and everything else stay.
            for top in (SHARED, OWN):
                self.assertFalse([p for p in (self.folder / top).iterdir() if p.is_dir()])
            now = tree(self.folder)
            for rel, was in self.live.items():
                if rel not in OLD_COPIES and not rel.startswith("Backups\\"):
                    self.assertEqual(now[rel], was, rel)

    def test_the_readers_find_the_same_copies(self) -> None:
        log = self.folder / layout.LOGS / "Save 1" / "Births and Conceptions" / "Virtual Villagers 1 Births and Conceptions Log 1.txt"
        put(log, b"Village: Hut (Save 1)\n")
        root = self.folder / SHARED

        def found() -> tuple:
            return (sorted(lp.read_bytes(p) for p in rc._copies_of(log, root, self.folder)),
                    sorted(lp.read_bytes(p) for p in parents.copies(self.folder, 1)))
        with MaxPath():
            before = found()
            self.assertEqual(before[0], [b"older copy 0"])
            self.assertIn(b"older copy 1", before[1])
            self.run_it()
            self.assertEqual(found(), before)

    def test_pressed_again_there_is_nothing_to_do(self) -> None:
        with MaxPath():
            self.run_it()
            after = tree(self.folder)
            self.assertTrue(sn.plan(self.folder).empty)
            self.run_it()
            self.assertEqual(tree(self.folder), after)

    def test_a_running_game_or_a_changed_folder_changes_nothing(self) -> None:
        before = tree(self.folder)
        seen = sn.plan(self.folder)
        running = mock.Mock()
        running.find.return_value = [7]
        with self.assertRaises(sn.ShortenError):
            sn.shorten(self.folder, running, confirmed=seen)
        self.assertEqual(tree(self.folder), before)
        extra = put(self.folder / "Backups" / "Backup 2026-12-01 10-00-00" / "a.dat", b"a")
        with self.assertRaises(sn.ShortenError):
            sn.shorten(self.folder, tl.FakeProcesses(), confirmed=seen)
        extra.unlink()
        extra.parent.rmdir()
        self.assertEqual(tree(self.folder), before)

    def test_a_refused_rename_keeps_that_one_whole_and_goes_on(self) -> None:
        held = self.contents()
        real = sn._rename

        def refuse(old, new):
            if "Backup 2026-10-02" in old.name or old == self.old[OLD_COPIES[2]]:
                raise PermissionError(13, "in use")
            real(old, new)
        with mock.patch.object(sn, "_rename", refuse):
            result = self.run_it()
        self.assertEqual((result.backups, result.copies, len(result.problems)), (5, 2, 2))
        self.assertEqual(self.contents(), held, "listed under its older name still, nothing lost")
        self.assertIn("Backup 2026-10-02 09-00-00 (before repair re-arm)",
                      {i.path.name for i in backup.list_backups(self.folder)})
        self.assertEqual(lp.read_bytes(self.old[OLD_COPIES[2]]), b"older copy 2")
        self.assertEqual(self.run_it().problems, [], "and the next press finishes it")
        self.assertEqual(self.contents(), held)

    def test_stopped_inside_a_backup_every_file_is_still_found(self) -> None:
        held = self.contents()
        real, calls = sn._rename, []

        def stop(old, new):
            calls.append(old)
            if backup.LONG_PATHS in str(new) and len([c for c in calls]) > 2:
                raise KeyboardInterrupt
            real(old, new)
        with mock.patch.object(sn, "_rename", stop), self.assertRaises(KeyboardInterrupt):
            self.run_it()
        self.assertEqual(self.contents(), held)
        self.assertEqual(self.run_it().problems, [])
        self.assertEqual(self.contents(), held)

    def test_a_link_is_never_followed(self) -> None:
        import _winapi
        outside = Path(self._tmp.name) / "outside"
        put(outside / "Virtual Villagers 1 Deaths Log 1.txt.before-v1.35.58-repair", b"theirs")
        for place in (self.folder / "Backups" / "Backup 2026-11-01 10-00-00", self.folder / SHARED / "linked"):
            _winapi.CreateJunction(str(outside), str(lp.extended(place)))
            self.addCleanup(lambda p=place: os.rmdir(lp.extended(p)) if lp.exists(p) else None)
        self.run_it()
        self.assertEqual([p.name for p in outside.iterdir()], ["Virtual Villagers 1 Deaths Log 1.txt.before-v1.35.58-repair"])
        self.assertTrue(lp.exists(self.folder / "Backups" / "Backup 2026-11-01 10-00-00"))

    def test_the_list_says_what_changes(self) -> None:
        text = sn.plan(self.folder).describe()
        self.assertIn("  Backup 2026-10-02 09-00-00 (before repair re-arm)\n    -> 2026-10-02 0900", text)
        self.assertIn("Parentage Records - Save 1.dat.bak<number>", text)
        self.assertIn("nothing is deleted", text)


class UndoTests(undo.Base):
    def test_undelete_villagers_still_finds_copies_renamed_since(self) -> None:
        """The Repairs log names the copies an older build made by their long names."""
        s = self.scene(1)
        folder, before = s.v.folder, undo.logs(s)
        s.revise()
        names = {}
        for kept in copies.all_kept(folder):
            shared = kept.copy.parent == folder / layout.DATA / layout.COPIES
            place = kept.original if shared else str(Path(kept.original).relative_to(f"{layout.SAVES}\\Save 1"))
            older = kept.copy.parent / (place + hr.BACKUP_SUFFIX)
            older.parent.mkdir(parents=True, exist_ok=True)
            kept.copy.rename(older)
            names[kept.copy.name] = older.name
        self.assertTrue(names)
        for index in list(folder.rglob(copies.INDEX)):
            index.unlink()
        for log in folder.rglob("Virtual Villagers 1 Repairs Log *.txt"):
            data = log.read_bytes()
            for short, long in names.items():
                data = data.replace(short.encode(), long.encode())
            log.write_bytes(data)
        self.assertTrue(hr.undo_plan(folder, 1, 1).files, "an older build's folder")
        result = sn.shorten(folder, undo.FakeProcesses(), confirmed=sn.plan(folder))
        self.assertEqual((result.copies, result.problems), (len(names), []))
        self.undo(s)
        after = undo.logs(s)
        for path in before:
            self.assertEqual(after[path], before[path], path.name)


class NameTests(unittest.TestCase):
    def test_the_older_names_are_taken_apart(self) -> None:
        for name, want in {
            "A 1.txt.before-v1.35.58-repair": ("A 1.txt", "before-v1.35.58-repair"),
            "A 1.txt.before-v1.35.58-repair-4 (before move to save folder)": ("A 1.txt", "before-v1.35.58-repair"),
            "A 1.txt (before move to save folder)-10": ("A 1.txt", "before move to save folder"),
            "A 1.txt.before-history-revision-20261114-101112": ("A 1.txt", "before-history-revision-20261114-101112"),
            "A 1.txt.before-history-revision-2": ("A 1.txt", "before-history-revision"),
        }.items():
            with self.subTest(name):
                base, suffix = sn._split(name)
                self.assertEqual((base, sn._reason(suffix)), want)
        for name in ("A 1.txt", "A 1.txt.bak1", ".before-x", "Genealogy - Save 1.html"):
            self.assertIsNone(sn._split(name), name)


class WiringTests(unittest.TestCase):
    def test_the_button_asks_with_the_list_first(self) -> None:
        source = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        self.assertIn('text="Shorten Long File Names..."', source)
        body = source[source.index("    def _shorten_long_names("):source.index("    def _move_to_save_folders_dialog(")]
        order = [body.index(part) for part in ("running_game_count(folder)", "vv_shorten_names.plan(folder)",
                                               "_move_to_save_folders_dialog(", "vv_shorten_names.shorten(folder, confirmed=work)")]
        self.assertEqual(order, sorted(order))


if __name__ == "__main__":
    unittest.main()
