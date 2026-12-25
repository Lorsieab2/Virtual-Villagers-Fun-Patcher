"""Delete Player Slot: every file tied to a save slot to the Recycle Bin (src/vv_delete_slot.py; the Copy Player
Slot window's Delete choice).

The owner (2026-11-23): the slot's save, logs, sidecars, repair copies, family tree files and its files inside
every backup go to the Recycle Bin -- "NOT images".  Every game, from Move Player Slot's test folders
(tests/test_move_slot.py), in a throwaway Documents folder with a fake process list and a FAKE Recycle Bin (a
folder in the temporary directory): the real Recycle Bin is never touched here.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import test_copy_slot as tc  # noqa: E402
import test_move_slot as tm  # noqa: E402
import vv_copy_slot as cs  # noqa: E402
import vv_copy_slot_window as window  # noqa: E402
import vv_delete_slot as ds  # noqa: E402
from patcher_files import long_path  # noqa: E402
import vv_move_slot as ms  # noqa: E402
import vv_repair_copies as rc  # noqa: E402
import vv_save_backup as backup  # noqa: E402
import vv_tribe_rename as rename  # noqa: E402

NOW = tc.NOW
OWN, OLD_DATA, TREES = tc.OWN, tc.OLD_DATA, tc.TREES


class FakeBin:
    """The Recycle Bin, faked: each file moved into a folder of the test's own; ``fail_on`` makes that call
    (counting from 1) fail before moving anything."""

    def __init__(self, place: Path, fail_on: int | None = None):
        self.place = place
        self.place.mkdir(parents=True, exist_ok=True)
        self.calls: list[list[Path]] = []        # what each call was handed: files, or whole folders
        self.files: list[Path] = []              # every file those held
        self.fail_on = fail_on

    def __call__(self, paths):
        self.calls.append(list(paths))
        if self.fail_on is not None and len(self.calls) == self.fail_on:
            raise OSError("the Recycle Bin refused (test)")
        for path in paths:
            self.files += sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
            stored = self.place / f"{sum(len(c) for c in self.calls)}-{len(os.listdir(self.place))}-{path.name}"
            os.rename(long_path(path), long_path(stored))
            self.kept.append((path, stored))

    @property
    def kept(self) -> list:
        if not hasattr(self, "_kept"):
            self._kept = []
        return self._kept

    def restore_all(self) -> None:
        """Windows' "Restore all items": every file back at its own place (its folder made again)."""
        for original, stored in self.kept:
            long_path(original.parent).mkdir(parents=True, exist_ok=True)
            os.rename(long_path(stored), long_path(original))
        self._kept = []

    @property
    def sent(self) -> list[Path]:
        """Every FILE that went (a folder sent whole: each file in it)."""
        return list(self.files)


class Base(tm.Base):
    def make(self, tag: str, number: int, suffix: str):
        """Move Player Slot's folder (slot 1: the village and every kind of file, pictures too; slot 2: an
        earlier village's leftovers), a repair copy whose short name lost the slot, a backup of the whole
        folder, and a set-aside folder for each of slots 1 and 2."""
        game, folder, old = super().make(tag, number, suffix)
        shared = f"{OLD_DATA}\\Copies Made Before Repairs"
        titles = f"{OLD_DATA}\\Custom Titles\\Custom Titles - Save 1.dat"
        self.put(folder, f"{shared}\\A very long sidecar name that is cut sh.dat.bak1", b"long copy")
        self.put(folder, f"{shared}\\Graves - Save 2.dat.bak1", b"slot two's")
        self.put(folder, f"{shared}\\{rc.INDEX}", (
            f"# head\r\nA very long sidecar name that is cut sh.dat.bak1\t{titles}\tbefore-z\t2026-11-20 10:00:00\r\n"
            f"Graves - Save 2.dat.bak1\t{OLD_DATA}\\Graves\\Virtual Villagers {number} Graves - Save 2.dat"
            f"\tbefore-y\t2026-11-20 10:00:00\r\n").encode())
        self.put(folder, f"{TREES}\\Virtual Villagers {number} Family Tree - Save 1.png", b"a tree picture")
        backup.copy_save_folder(folder, NOW, suffix="(before copy)")
        for slot in (1, 2):
            aside = cs.set_aside_folder(folder, NOW, slot, f"Earlier {slot}")
            (aside / OWN / f"Save {slot}" / "Data").mkdir(parents=True)
            (aside / OWN / f"Save {slot}" / "Data" / f"x - Save {slot}.dat").write_bytes(b"set aside")
        return game, folder, old

    def everything(self, folder: Path) -> dict[str, bytes]:
        return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


class DeleteTests(Base):
    def test_every_game_sends_every_file_of_the_slot_to_the_recycle_bin(self) -> None:
        for tag, number, suffix in tc.CASES:
            with self.subTest(game=number, build=tag):
                game, folder, old = self.make(tag, number, suffix)
                (snapshot,) = [p for p in (folder / "Backups").iterdir() if p.is_dir() and not p.name.endswith(("S1", "S2"))]
                before = self.everything(folder)
                live = ms.slot_everything(game, folder, 1)
                inside = ms.slot_everything(game, snapshot, 1)
                pictures = [p for p in live + inside if ds.is_picture(p)]
                self.assertTrue(pictures)
                bin_ = FakeBin(Path(self._tmp.name) / f"bin{number}{tag}")
                result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
                self.assertIsNone(result.problem)
                after = self.everything(folder)
                sent = {str(p).casefold() for p in bin_.sent}
                self.assertEqual(sent, {str(p).casefold() for p in result.recycled})
                # The slot is empty: only its pictures are left, here and in the backup.
                self.assertEqual(sorted(map(str, ms.slot_everything(game, folder, 1) + ms.slot_everything(game, snapshot, 1))),
                                 sorted(map(str, pictures)))
                for path in live + inside:
                    self.assertEqual(str(path).casefold() in sent, not ds.is_picture(path), path)
                self.assertFalse(game.save_path(folder, 1).exists())
                self.assertFalse(game.save_path(snapshot, 1).exists())
                # The repair copy whose name lost the slot went too; its index line stays for a Recycle Bin
                # restore, and the readers no longer find it (it is not there).
                shared = folder / OLD_DATA / "Copies Made Before Repairs"
                self.assertFalse((shared / "A very long sidecar name that is cut sh.dat.bak1").exists())
                self.assertEqual(sorted(e.copy.name for e in rc.all_kept(folder) if e.copy.parent == shared),
                                 ["Graves - Save 2.dat.bak1"])
                # Slot 1's set-aside folder and its Backups index line are gone; slot 2's stay.
                index = backup.backups_index(folder / "Backups")
                self.assertNotIn("2026-10-31 1200 s1", index)
                self.assertFalse((folder / "Backups" / "2026-10-31 1200 S1").exists())
                self.assertIn("2026-10-31 1200 s2", index)
                self.assertTrue((folder / "Backups" / "2026-10-31 1200 S2" / OWN / "Save 2" / "Data" / "x - Save 2.dat").is_file())
                deleted = [v for v in index.values() if v[0] == ds.KIND_DELETED]
                self.assertEqual(len(deleted), 1)
                self.assertIn(f"Save 1 - {old} - {len(result.recycled)} file(s) sent to the Recycle Bin", deleted[0][3])
                # The slot list: Save 1 is the empty slot; the other slots as they were.
                new = game.index_path(folder).read_bytes()
                old_index = before[game.index_path(folder).name]
                self.assertEqual(rename.index_name(game, new, 1), rename.EMPTY_SLOT)
                self.assertEqual(new[cs.FLAG_OFFSET[number]], 0)
                for slot in (2, 3, 4, 5):
                    at = game.index_offset(slot)
                    self.assertEqual(new[at:at + game.index_stride], old_index[at:at + game.index_stride])
                # Every other file -- every other slot's, here and in the backup -- is exactly as it was.
                gone = {Path(p).relative_to(folder).as_posix() for p in result.recycled}
                changed = {game.index_path(folder).name, "Backups/Backups Index.txt"}   # no Copies Index changes
                for name, data in before.items():
                    if name in gone:
                        self.assertNotIn(name, after)
                    elif name not in changed:
                        self.assertEqual(after.get(name), data, name)
                # The backup is still offered, with slot 1 empty.
                (info,) = backup.list_backups(folder)
                self.assertNotIn(1, {s for s, v in info.villages.items() if v})
                self.assertFalse((folder / OWN / "Save 1" / "Data").exists())

    def test_a_running_game_or_a_changed_slot_is_refused(self) -> None:
        game, folder, _old = self.make("huttest", 5, "Modded 256")
        before = self.everything(folder)
        bin_ = FakeBin(Path(self._tmp.name) / "bin")
        with self.assertRaisesRegex(ds.GameRunning, "Delete Player Slot never"):
            ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses([4242]), now=NOW, recycle=bin_)
        source = cs.read_slots(game, folder).sources[0]
        with self.assertRaises(ds.GameRunning):
            window.confirm_and_delete(lambda *a: True, lambda *a: True, lambda work: work(), game, folder, source,
                                      processes=tc.FakeProcesses([4242]), now=NOW, recycle=bin_)
        shown = ds.plan_delete(game, folder, 1).signature()
        graves = folder / OWN / "Save 1" / "Data" / "Graves" / "Virtual Villagers 5 Graves - Save 1.dat"
        graves.write_bytes(graves.read_bytes() + b"!")
        before[graves.relative_to(folder).as_posix()] = graves.read_bytes()
        with self.assertRaisesRegex(ds.DeleteError, "changed after you confirmed"):
            ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, expected=shown, recycle=bin_)
        self.assertEqual(bin_.calls, [])
        self.assertEqual(self.everything(folder), before)

    def test_a_refused_batch_stops_and_says_what_went(self) -> None:
        game, folder, _old = self.make("huttest", 3, "Modded")
        index_before = game.index_path(folder).read_bytes()
        # The first call (the save folder's own files) refused: nothing went, the slot list is as it was.
        bin_ = FakeBin(Path(self._tmp.name) / "bin1", fail_on=1)
        result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
        self.assertIn("could not send every file", result.problem)
        self.assertEqual(result.recycled, [])
        self.assertTrue(game.save_path(folder, 1).is_file())
        self.assertEqual(game.index_path(folder).read_bytes(), index_before)
        self.assertTrue(all(p.exists() for p in result.not_recycled))
        # The second call (the backup's) refused: the slot's own files went, the slot list says empty, the
        # backup's files of the slot are still there and listed.
        bin_ = FakeBin(Path(self._tmp.name) / "bin2", fail_on=2)
        result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
        self.assertIn("Backups", result.problem)
        self.assertFalse(game.save_path(folder, 1).exists())
        self.assertEqual(rename.index_name(game, game.index_path(folder).read_bytes(), 1), rename.EMPTY_SLOT)
        self.assertTrue(result.not_recycled)
        self.assertTrue(all(p.exists() and "Backups" in p.parts for p in result.not_recycled))
        self.assertTrue(all(not p.exists() for p in result.recycled))


class FastTests(Base):
    """The owner (2026-11-25): "make the delete player slot files faster (almost instant)".  One Recycle Bin call
    for each part (the save folder, each backup, each set-aside folder), a folder holding nothing but the
    slot's files sent whole -- the same files, every one still checked afterwards."""

    def test_one_call_for_each_part_and_slot_folders_go_whole(self) -> None:
        game, folder, _old = self.make("huttest", 4, "Modded")
        for n in range(300):                                     # a long-lived village: hundreds of logs
            self.put(folder, f"{OWN}\\Save 1\\Logs\\Daily\\Day {n} - Save 1.txt", b"a day")
        plan = ds.plan_delete(game, folder, 1)
        bin_ = FakeBin(Path(self._tmp.name) / "bin")
        result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
        self.assertIsNone(result.problem)
        self.assertEqual(len(bin_.calls), len([g for g in plan.groups if g.files]))
        self.assertIn(folder / OWN / "Save 1", bin_.calls[0])     # 300+ files, one item
        self.assertLess(len(bin_.calls[0]), 40)
        # Exactly the planned files went: no more, no fewer.
        self.assertEqual(sorted(str(p).casefold() for p in bin_.sent), sorted(str(p).casefold() for p in plan.files))
        self.assertEqual(sorted(map(str, result.recycled)), sorted(map(str, plan.files)))
        self.assertEqual(result.not_recycled, [])

    def test_a_folder_with_a_picture_or_another_file_is_never_sent_whole(self) -> None:
        game, folder, _old = self.make("huttest", 2, "Modded")
        root = folder / OWN / "Save 1"
        for n in range(ds.WHOLE_FOLDER_FROM):
            self.put(folder, f"{OWN}\\Save 1\\Logs\\Daily\\Day {n} - Save 1.txt", b"a day")
            self.put(folder, f"{OWN}\\Save 1\\Data\\Daily\\Day {n} - Save 1.dat", b"a day")
        picture = root / "Data" / "Village photo - Save 1.png"
        picture.write_bytes(b"a picture")
        plan = ds.plan_delete(game, folder, 1)
        (main,) = [g for g in plan.groups if g.where == ""]
        self.assertIn(picture, main.pictures)
        items = [place for place, _held in ds._recycle_items(main.root, main.files)]
        self.assertNotIn(root, items)
        self.assertNotIn(root / "Data", items)
        self.assertIn(root / "Data" / "Daily", items)         # a whole folder beside the picture still goes whole
        small = [p for p in main.files if (folder / OLD_DATA / "Custom Titles") in p.parents]
        self.assertTrue(small)
        self.assertTrue(set(small) <= set(items))                # a folder of a few files: the files themselves
        # A file the plan does not list (one not shown to the player) keeps its folder from going whole.
        logs = root / "Logs"
        listed = [p for p in main.files if logs in p.parents]
        self.assertIn(logs, [place for place, _ in ds._recycle_items(main.root, listed)])
        items = [place for place, _ in ds._recycle_items(main.root, listed[1:])]
        self.assertNotIn(logs, items)
        self.assertNotIn(listed[0], items)
        self.assertTrue(set(listed[1:]) <= {p for _, held in ds._recycle_items(main.root, listed[1:]) for p in held})
        bin_ = FakeBin(Path(self._tmp.name) / "bin")
        result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
        self.assertIsNone(result.problem)
        self.assertEqual(picture.read_bytes(), b"a picture")
        self.assertNotIn(str(picture).casefold(), {str(p).casefold() for p in bin_.sent})

    def test_files_left_behind_by_a_call_that_said_yes_are_reported_exactly(self) -> None:
        game, folder, _old = self.make("huttest", 3, "Modded")
        bin_ = FakeBin(Path(self._tmp.name) / "bin")
        stuck = game.save_path(folder, 1)

        def leaves_the_save(paths):              # Windows says yes, but one file is still there
            bin_([p for p in paths if p != stuck])

        plan = ds.plan_delete(game, folder, 1)
        result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=leaves_the_save)
        self.assertIn("could not send every file", result.problem)
        later = {str(p) for g in plan.groups if g.where for p in g.files}       # the backups', never sent
        self.assertEqual(sorted(map(str, result.not_recycled)), sorted(later | {str(stuck)}))
        self.assertEqual(sorted(map(str, result.recycled + result.not_recycled)), sorted(map(str, plan.files)))
        self.assertTrue(all(not p.exists() for p in result.recycled))
        self.assertEqual(len(bin_.calls), 1)     # stopped: no backup was touched
        self.assertTrue(stuck.is_file())

    def test_a_running_game_sends_nothing(self) -> None:
        game, folder, _old = self.make("huttest", 1, "Modded")
        before = self.everything(folder)
        bin_ = FakeBin(Path(self._tmp.name) / "bin")
        with self.assertRaises(ds.GameRunning):
            ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses([77]), now=NOW, recycle=bin_)
        self.assertEqual(bin_.calls, [])
        self.assertEqual(self.everything(folder), before)


class LongPathPictureTests(Base):
    """Codex review on #847: a backup keeps a long file under a short name in its Long Paths folder, and that
    name can lose the extension: a picture there is told by its own place, and stays."""

    def test_a_long_picture_in_a_backup_stays_and_a_long_sidecar_goes(self) -> None:
        for tag, number, suffix in tc.CASES[:5]:
            with self.subTest(game=number):
                game, folder, _old = self.make(tag, number, suffix)
                (snapshot,) = [p for p in (folder / "Backups").iterdir()
                               if p.is_dir() and not p.name.endswith(("S1", "S2"))]
                long = snapshot / backup.LONG_PATHS
                long.mkdir(exist_ok=True)                 # a backup may already keep long files
                picture = long / "91 Genealogy - Save 1 - Page 2 of a very lo"
                sidecar = long / "92 Graves - Save 1 kept under a long name s"
                picture.write_bytes(b"a picture")
                sidecar.write_bytes(b"graves")
                index = long / backup.LONG_PATHS_INDEX
                index.write_bytes((index.read_bytes() if index.exists() else b"") + (
                    f"{picture.name}\t{TREES}\\Reports\\Virtual Villagers {number} Genealogy - Save 1 - Page 2 of a "
                    f"very long report.png\r\n"
                    f"{sidecar.name}\t{OWN}\\Save 1\\Data\\Graves\\Virtual Villagers {number} Graves kept under a "
                    f"long name - Save 1.dat\r\n").encode())
                plan = ds.plan_delete(game, folder, 1)
                self.assertIn(f"Kept (pictures):  {picture.relative_to(folder)}", plan.preview())
                bin_ = FakeBin(Path(self._tmp.name) / f"bin{number}")
                result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
                self.assertIsNone(result.problem)
                self.assertTrue(picture.is_file())
                self.assertFalse(sidecar.exists())
                self.assertIn(str(sidecar).casefold(), {str(p).casefold() for p in bin_.sent})
                self.assertNotIn(str(picture).casefold(), {str(p).casefold() for p in bin_.sent})

    def test_a_backups_long_copies_and_long_index_are_followed(self) -> None:
        """Codex review on #847: in a backup, an indexed repair copy kept under a short name in Long Paths --
        and the Copies Index itself kept there -- are read where they are stored."""
        for tag, number, suffix in tc.CASES[:5]:
            with self.subTest(game=number):
                game, folder, _old = self.make(tag, number, suffix)
                (snapshot,) = [p for p in (folder / "Backups").iterdir()
                               if p.is_dir() and not p.name.endswith(("S1", "S2"))]
                long = snapshot / backup.LONG_PATHS
                long.mkdir(exist_ok=True)
                copies = f"{OLD_DATA}\\Copies Made Before Repairs"
                mine = f"{tc.OLD_LOGS}\\Save 1\\Deaths and Disappearances\\Virtual Villagers {number} Deaths Log 1.txt"
                theirs = f"{tc.OLD_LOGS}\\Save 2\\Deaths and Disappearances\\Virtual Villagers {number} Deaths Log 1.txt"
                index_here = snapshot / copies / rc.INDEX
                lines = index_here.read_bytes() + (
                    f"Deaths Log 1.txt.bak1\t{mine}\tbefore-x\t2026-11-20 10:00:00\r\n"
                    f"Deaths Log 1.txt.bak2\t{mine}\tbefore-x\t2026-11-20 10:00:00\r\n"
                    f"Deaths Log 1.txt.bak3\t{theirs}\tbefore-x\t2026-11-20 10:00:00\r\n").encode()
                index_here.unlink()                                 # the index too is kept under a short name
                (long / "93 Copies Index.txt").write_bytes(lines)
                (long / "94 Deaths Log 1.txt.bak1").write_bytes(b"mine, long")
                (snapshot / copies / "Deaths Log 1.txt.bak2").write_bytes(b"mine, at its place")
                (snapshot / copies / "Deaths Log 1.txt.bak3").write_bytes(b"theirs")
                places = long / backup.LONG_PATHS_INDEX
                places.write_bytes((places.read_bytes() if places.exists() else b"") + (
                    f"93 Copies Index.txt\t{copies}\\{rc.INDEX}\r\n"
                    f"94 Deaths Log 1.txt.bak1\t{copies}\\Deaths Log 1.txt.bak1\r\n").encode())
                bin_ = FakeBin(Path(self._tmp.name) / f"bin{number}")
                result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
                self.assertIsNone(result.problem)
                self.assertFalse((long / "94 Deaths Log 1.txt.bak1").exists())
                self.assertFalse((snapshot / copies / "Deaths Log 1.txt.bak2").exists())
                self.assertEqual((snapshot / copies / "Deaths Log 1.txt.bak3").read_bytes(), b"theirs")
                self.assertEqual((long / "93 Copies Index.txt").read_bytes(), lines)     # kept as it was

    def test_a_kept_copy_of_a_picture_is_a_picture(self) -> None:
        self.assertTrue(ds.is_picture(Path("Genealogy - Save 1.png.bak1")))
        self.assertTrue(ds.is_picture(Path("x - Save 1.png.before-repair")))
        self.assertFalse(ds.is_picture(Path("Genealogy - Save 1.txt.bak1")))


class OwnershipTests(Base):
    """Codex review on #847: a repair copy with no slot in its name is the slot's by its original; a
    set-aside folder is the slot's by its label's own slot field, never by a village named "A - Save 1 - B"."""

    def test_an_index_only_copy_goes_and_another_slots_stays(self) -> None:
        game, folder, old = self.make("huttest", 1, "Modded")
        shared = folder / OLD_DATA / "Copies Made Before Repairs"
        mine = f"{tc.OLD_LOGS}\\Save 1\\Deaths and Disappearances\\Virtual Villagers 1 Deaths Log 1.txt"
        theirs = f"{tc.OLD_LOGS}\\Save 2\\Deaths and Disappearances\\Virtual Villagers 1 Deaths Log 1.txt"
        (shared / "Deaths Log 1.txt.bak1").write_bytes(b"mine")
        (shared / "Deaths Log 1.txt.bak2").write_bytes(b"theirs")
        with open(shared / rc.INDEX, "ab") as index:
            index.write(f"Deaths Log 1.txt.bak1\t{mine}\tbefore-x\t2026-11-20 10:00:00\r\n"
                        f"Deaths Log 1.txt.bak2\t{theirs}\tbefore-x\t2026-11-20 10:00:00\r\n".encode())
        bin_ = FakeBin(Path(self._tmp.name) / "bin")
        ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
        self.assertFalse((shared / "Deaths Log 1.txt.bak1").exists())
        self.assertEqual((shared / "Deaths Log 1.txt.bak2").read_bytes(), b"theirs")
        found = [e.copy.name for e in rc.all_kept(folder)]
        self.assertIn("Deaths Log 1.txt.bak2", found)
        self.assertNotIn("Deaths Log 1.txt.bak1", found)

    def test_a_recycle_bin_restore_brings_every_copy_back_indexed(self) -> None:
        """Codex review on #847: the Copies Index lines stay, so putting the files back from the Recycle Bin
        makes every repair copy -- the save folder's and each backup's -- found again."""
        for tag, number, suffix in tc.CASES[:5]:
            with self.subTest(game=number):
                game, folder, _old = self.make(tag, number, suffix)
                (snapshot,) = [p for p in (folder / "Backups").iterdir()
                               if p.is_dir() and not p.name.endswith(("S1", "S2"))]
                before = {str(e.copy) for root in (folder, snapshot) for e in rc.all_kept(root)}
                self.assertTrue(any("cut sh" in c for c in before))
                bin_ = FakeBin(Path(self._tmp.name) / f"bin{number}")
                ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
                self.assertLess(len({str(e.copy) for root in (folder, snapshot) for e in rc.all_kept(root)}),
                                len(before))
                bin_.restore_all()
                self.assertEqual({str(e.copy) for root in (folder, snapshot) for e in rc.all_kept(root)}, before)
                titles = folder / OLD_DATA / "Custom Titles" / "Custom Titles - Save 1.dat"
                self.assertIn("A very long sidecar name that is cut sh.dat.bak1",
                              [p.name for p in rc.kept_copies(folder, titles)])

    def test_a_village_named_like_a_slot_never_claims_another_slots_set_aside_folder(self) -> None:
        game, folder, _old = self.make("huttest", 3, "Modded")
        later = NOW.replace(minute=5)
        aside = cs.set_aside_folder(folder, later, 2, "A - Save 1 - B")
        (aside / "x - Save 2.dat").write_bytes(b"slot two's")
        self.assertEqual(cs.set_aside_slot("Replaced by copy 2026-10-31 12-05-00 - Save 2 - A - Save 1 - B"), 2)
        self.assertEqual(cs.set_aside_slot("Replaced by move 2026-10-31 12-05-00 - Save 1 - X"), 1)
        self.assertIsNone(cs.set_aside_slot("Something - Save 1 - else"))
        plan = ds.plan_delete(game, folder, 1)
        self.assertNotIn(aside, [g.aside for g in plan.groups])
        bin_ = FakeBin(Path(self._tmp.name) / "bin")
        ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
        self.assertEqual((aside / "x - Save 2.dat").read_bytes(), b"slot two's")


class DeletableSlotsTests(Base):
    """Codex review on #847: Delete lists every slot with any file it would find -- not only readable saves --
    so a delete that stopped part-way can be finished, and leftovers or an unreadable save can be deleted."""

    def test_every_slot_with_files_is_listed_with_its_label(self) -> None:
        for tag, number, suffix in tc.CASES:
            with self.subTest(game=number, build=tag):
                game, folder, old = self.make(tag, number, suffix)
                self.put(folder, game.save_path(folder, 4).name, b"not a save")
                self.assertEqual(ds.deletable_slots(game, folder), [
                    (1, f"Save 1: {old}"), (2, "Save 2: (no save -- leftover files)"), (4, "Save 4: (unreadable save)")])

    def test_a_stopped_delete_can_be_finished(self) -> None:
        game, folder, _old = self.make("huttest", 5, "Modded 256")
        bin_ = FakeBin(Path(self._tmp.name) / "bin", fail_on=2)          # the backup's batch refused
        result = ds.delete_slot(game, folder, 1, processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
        self.assertTrue(result.not_recycled)
        self.assertNotIn(1, [s.slot for s in cs.read_slots(game, folder).sources])   # Copy/Move no longer list it
        self.assertIn((1, "Save 1: (no save -- leftover files)"), ds.deletable_slots(game, folder))
        again = FakeBin(Path(self._tmp.name) / "bin2")
        source = dict(ds.deletable_slots(game, folder))
        self.assertIn(1, source)
        result = window.confirm_and_delete(lambda *a: True, lambda *a: True, lambda work: work(), game, folder, 1,
                                           processes=tc.FakeProcesses(), now=NOW, recycle=again)
        self.assertIsNone(result.problem)
        self.assertTrue(all(not p.exists() for p in result.recycled))
        self.assertNotIn(1, dict(ds.deletable_slots(game, folder)))


class WindowListTests(Base):
    """The real window: switching to Delete lists Delete's own slots; switching back lists readable saves."""

    def setUp(self) -> None:
        super().setUp()
        self.root = tc._tk_root()
        if self.root is None:
            self.skipTest("no Tk display")

    def tearDown(self) -> None:
        self.root.destroy()
        super().tearDown()

    def test_the_delete_choice_lists_every_slot_with_files(self) -> None:
        import tkinter as tk
        from tkinter import ttk
        from unittest import mock
        game, folder, old = self.make("huttest", 5, "Modded")
        root = self.root
        root.builds = [type("B", (), {"title": g.title})() for g in rename.GAMES]
        root.status_var = tk.StringVar(master=root)
        root._run_with_wait = lambda text, work: work()
        with mock.patch.object(backup, "documents_folder", return_value=self.documents):
            window.open_copy_slot(root, root.builds[4])
        dialog = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)][-1]

        def find(widget, cls):
            out = []
            for child in widget.winfo_children():
                out += ([child] if isinstance(child, cls) else []) + find(child, cls)
            return out

        root.update()
        source_box = [c for c in find(dialog, ttk.Combobox)][2]
        self.assertEqual(list(source_box.cget("values")), [f"Save 1: {old}"])
        find(dialog, ttk.Radiobutton)[2].invoke()                          # Delete
        root.update()
        self.assertEqual(list(source_box.cget("values")),
                         [f"Save 1: {old}", "Save 2: (no save -- leftover files)"])
        find(dialog, ttk.Radiobutton)[0].invoke()                          # back to Copy
        root.update()
        self.assertEqual(list(source_box.cget("values")), [f"Save 1: {old}"])
        dialog.destroy()


class ConfirmationTests(Base):
    def test_no_at_either_question_changes_nothing(self) -> None:
        for preview_says, final_says in ((False, True), (True, False)):
            with self.subTest(preview=preview_says, final=final_says):
                game, folder, old = self.make("huttest", 2, f"Modded {preview_says}")
                before = self.everything(folder)
                asked, shown = [], []

                def preview(parent, title, message, lines, question):
                    shown.append((title, message, lines, question))
                    return preview_says

                def ask(parent, title, message):
                    asked.append(message)
                    return final_says

                bin_ = FakeBin(Path(self._tmp.name) / f"bin{preview_says}")
                source = cs.read_slots(game, folder).sources[0]
                result = window.confirm_and_delete(ask, preview, lambda work: work(), game, folder, source,
                                                   processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
                self.assertIsNone(result)
                self.assertEqual(bin_.calls, [])
                self.assertEqual(self.everything(folder), before)
                ((title, message, lines, question),) = shown
                self.assertEqual((title, question), ("Delete Player Slot", "Delete it?"))
                self.assertIn("goes to the Recycle Bin", message)
                self.assertIn("Pictures stay where they are", message)
                text = "\n".join(lines)
                self.assertIn(f"Recycled:  {game.save_path(folder, 1).name}", text)
                self.assertIn(f"Kept (pictures):  {TREES}\\Virtual Villagers 2 Family Tree - Save 1.png", text)
                self.assertIn("Recycled:  Backups\\", text)
                if preview_says:
                    self.assertEqual(len(asked), 1)
                    self.assertIn(f"Delete {old} from Save 1?", asked[0])

    def test_yes_to_both_recycles(self) -> None:
        game, folder, _old = self.make("huttest", 4, "Modded")
        bin_ = FakeBin(Path(self._tmp.name) / "bin")
        source = cs.read_slots(game, folder).sources[0]
        result = window.confirm_and_delete(lambda *a: True, lambda *a: True, lambda work: work(), game, folder, source,
                                           processes=tc.FakeProcesses(), now=NOW, recycle=bin_)
        self.assertIsNone(result.problem)
        self.assertFalse(game.save_path(folder, 1).exists())


class GuiWiringTests(unittest.TestCase):
    def test_the_copy_window_offers_delete_through_both_questions(self) -> None:
        source = (ROOT / "src" / "vv_copy_slot_window.py").read_text(encoding="utf-8")
        body = source[source.index("def open_copy_slot("):]
        self.assertIn('value="delete"', body)
        self.assertIn("confirm_and_delete(\n                ask_yes_no, ask_preview,", body)
        self.assertNotIn("vv_delete_slot.delete_slot(", body)
        module = (ROOT / "src" / "vv_delete_slot.py").read_text(encoding="utf-8")
        self.assertIn("vv_recycle.recycle(paths, ", module)          # the shell's Recycle Bin, never a delete
        self.assertNotIn("unlink(", module)
        self.assertNotIn("rmtree", module)


if __name__ == "__main__":
    unittest.main()
