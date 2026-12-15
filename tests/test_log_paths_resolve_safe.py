"""A save's Logs folder moved to another drive, a junction left in its place (src/vv_save_layout.py place_in).

Repair Saves & Logs' word fix stopped at the first log behind such a junction with a raw ValueError:
vv_repair_copies.copies_folder and vv_log_tools.older_copy_place placed the log by its path with every link
followed, which is on the other drive, so no longer "relative to" the save folder.  A log's place is now its
path as given (both made absolute, no link followed): a moved Logs folder simply works, and the copies kept
before a repair go in the save folder's own Copies Made Before Repairs, exactly where an unmoved twin's go,
never onto the other drive.  A save with no links is placed exactly as before (the place with the links
followed, names as on disk).

The junctions are real (mklink /J, which needs no administrator rights); a test skips when one cannot be made.
The "other drive" is a temporary folder of its own, outside the save folder.  Each junction is removed by
itself (os.rmdir on the link) before any temporary folder is.  Nothing here reads or writes the real Documents.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_history_revision as hr  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_repair_copies as copies  # noqa: E402
import vv_save_layout as layout  # noqa: E402
from short_temp import short_spelling  # noqa: E402
from test_history_revision import Scene  # noqa: E402
from test_junction_safe_links import LinkFolder, write  # noqa: E402
from test_log_tools import DATA, LOGS, NOW, FakeProcesses, FolderTest  # noqa: E402

OWN_LOGS = f"{layout.SAVES}/Save 1/{layout.SAVE_LOGS}"          # the save's own Logs folder
OWN_COPIES = f"{layout.SAVES}/Save 1/{layout.SAVE_DATA}/{layout.COPIES}"
SHARED_COPIES = f"{DATA}/{layout.COPIES}"
HISTORY = "Tribe History/Village History.txt"
OLD = (b"=== Virtual Villagers 1 -- 2026-10-01 10:00:00 ===\r\nVillage: Hut (Save 1)\r\n"
       b"Villager 1\r\n  Name: Ana\r\n  Likes: heights\r\n  Dislikes: jokes\r\n\r\n")
BIRTHS = "Births and Conceptions/Virtual Villagers 1 Births and Conceptions Log 1.txt"
BIRTHS_OLD = (b"Village: Hut (Save 1)\r\nVillager 2\r\n  Name: Kito\r\n  Likes: heights\r\n"
              b"  Dislikes: rough wood\r\n\r\n")


# The places as the code computed them before (every link followed), for a save with no links.
def old_place(folder: Path, path: Path) -> Path:
    return Path(path).resolve().relative_to(Path(folder).resolve())


def old_older_layout(folder: Path, path: Path) -> str | None:
    parts = old_place(folder, path).parts
    if len(parts) < 3 or parts[0].lower() != layout.SAVES.lower() or parts[1].lower() != "save 1":
        return None
    rest = "\\".join(parts[3:])
    return {layout.SAVE_LOGS.lower(): layout.slot_folder(1), layout.SAVE_DATA.lower(): DATA}[parts[2].lower()] + \
        (f"\\{rest}" if rest else "")


def old_copies_folder(folder: Path, path: Path) -> Path:
    relative = old_place(folder, path)
    if old_older_layout(folder, path) is not None:
        return Path(folder) / relative.parts[0] / relative.parts[1] / layout.SAVE_DATA / layout.COPIES
    return Path(folder) / DATA / layout.COPIES


def old_older_copy_place(folder: Path, path: Path, suffix: str) -> Path:
    relative = old_place(folder, path)
    if old_older_layout(folder, path) is not None:
        target = Path(folder) / relative.parts[0] / relative.parts[1] / layout.SAVE_DATA / layout.COPIES / \
            Path(*relative.parts[2:])
    else:
        target = Path(folder) / DATA / layout.COPIES / relative
    return target.with_name(target.name + suffix)


def old_copy_places(folder: Path, path: Path, suffix: str) -> list[Path]:
    out = [old_older_copy_place(folder, path, suffix)]
    older = old_older_layout(folder, path)
    if older is not None:
        target = Path(folder) / DATA / layout.COPIES / Path(*older.split("\\"))
        out.append(target.with_name(target.name + suffix))
    return out


def tree(folder: Path) -> dict[str, bytes]:
    """Every file under ``folder`` (through ``folder`` itself when it is a junction, never through one inside)."""
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in lp.walk(folder)} if folder.is_dir() else {}


def index_lines(copies_folder: Path) -> list[list[str]]:
    """The copies index's lines without their time (each copy's own clock)."""
    index = copies_folder / copies.INDEX
    if not index.is_file():
        return []
    return [line.split("\t")[:3] for line in index.read_bytes().decode("utf-8").splitlines()
            if line and not line.startswith("#")]


class MovedLogs(LinkFolder):
    """A save folder, its twin with nothing moved, and a separate folder standing for the other drive."""

    def setUp(self) -> None:
        super().setUp()
        # Made before any junction, so removed after every link (addCleanup runs last-in, first-out).
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        self.drive = Path(short_spelling(other.name))
        self.tmp = Path(short_spelling(str(self.tmp)))

    def move(self, folder: Path, logs: str) -> Path:
        """``folder``'s ``logs`` folder moved onto the other drive, a junction left in its place."""
        target = self.drive / f"{folder.name} Moved {logs.replace('/', ' ')}"
        target.parent.mkdir(parents=True, exist_ok=True)
        source = folder / logs
        if source.is_dir():
            shutil.move(str(source), str(target))
        else:
            target.mkdir()
        return self.junction(source, target)


class PlacesTests(MovedLogs):
    """copies_folder, older_copy_place and the places built on them, for a log behind a junctioned Logs folder."""

    def pair(self, logs: str) -> tuple[Path, Path, Path, Path]:
        """(save folder, its log behind a junction, twin folder, the twin's same log, unmoved)."""
        folder, twin = self.tmp / "Save", self.tmp / "Twin"
        for f in (folder, twin):
            write(f / logs / HISTORY, OLD)
        self.move(folder, logs)
        return folder, folder / logs / HISTORY, twin, twin / logs / HISTORY

    def places(self, folder: Path, path: Path) -> dict[str, object]:
        def rel(p: Path) -> str:
            return Path(p).relative_to(folder).as_posix()
        return {
            "copies_folder": rel(copies.copies_folder(folder, path)),
            "relative": copies._relative(folder, path),
            "older_layout": layout.older_layout(folder, path),
            "older_copy_place": rel(tools.older_copy_place(folder, path, tools.WORD_BACKUP_SUFFIX)),
            "copy_places": [rel(p) for p in tools.copy_places(folder, path, tools.WORD_BACKUP_SUFFIX)],
        }

    def test_the_shared_logs_folder_moved(self) -> None:
        folder, log, twin, twin_log = self.pair(LOGS)
        self.assertFalse(log.resolve().is_relative_to(folder.resolve()), "the log really is behind the junction")
        got = self.places(folder, log)
        self.assertEqual(got, self.places(twin, twin_log))
        self.assertEqual(got["copies_folder"], SHARED_COPIES)
        self.assertEqual(got["relative"], f"{LOGS}\\Tribe History\\Village History.txt")

    def test_the_saves_own_logs_folder_moved(self) -> None:
        folder, log, twin, twin_log = self.pair(OWN_LOGS)
        got = self.places(folder, log)
        self.assertEqual(got, self.places(twin, twin_log))
        self.assertEqual(got["copies_folder"], OWN_COPIES, "the save's own copies, never the shared ones")
        self.assertEqual(got["older_layout"], f"{LOGS}\\Save 1\\Tribe History\\Village History.txt")

    def test_long_path_forms(self) -> None:
        for logs in (LOGS, OWN_LOGS):
            with self.subTest(logs=logs):
                folder, log, twin, twin_log = self.pair(logs)
                want = self.places(twin, twin_log)
                self.assertEqual(self.places(folder, lp.extended(log)), want, "the log in its extended form")
                self.assertEqual(copies.copies_folder(lp.extended(folder), log), lp.extended(folder) /
                                 Path(want["copies_folder"]), "the folder in its extended form")
                self.assertEqual(copies._relative(lp.extended(folder), lp.extended(log)), want["relative"])
                shutil.rmtree(self.tmp / "Twin")
                self._remove_link(folder / logs)
                shutil.rmtree(folder)

    def test_the_long_path_forms_are_vv_long_paths_own(self) -> None:
        """vv_save_layout keeps its own copy of the prefixes (it imports only the standard library)."""
        folder, log, _twin, _twin_log = self.pair(LOGS)
        for path in (log, folder, Path("\\\\server\\share\\Save\\Logs\\a.txt"), Path("relative\\a.txt")):
            for given in (path, lp.extended(path)):
                with self.subTest(path=str(given)):
                    self.assertEqual(layout._plain(given), str(lp.plain(given)))
                    self.assertEqual(layout._absolute(given), lp.plain(lp.extended(given)))
        self.assertEqual(layout._followed(log), Path(lp.plain(os.path.realpath(lp.extended(log)))))

    def test_a_new_copy_goes_in_the_save_folder(self) -> None:
        for logs, place in ((LOGS, SHARED_COPIES), (OWN_LOGS, OWN_COPIES)):
            with self.subTest(logs=logs):
                folder, log, twin, twin_log = self.pair(logs)
                made = tools.copy_before_repair(folder, log, tools.WORD_BACKUP_SUFFIX)
                twins = tools.copy_before_repair(twin, twin_log, tools.WORD_BACKUP_SUFFIX)
                self.assertEqual(made.relative_to(folder), twins.relative_to(twin))
                self.assertEqual(made.parent, folder / place)
                self.assertEqual(index_lines(made.parent), index_lines(twins.parent))
                self.assertFalse([p for p in lp.walk(self.drive) if layout.COPIES in p.parts],
                                 "nothing goes onto the other drive")
                made.write_bytes(OLD)
                self.assertEqual(copies.kept_copies(folder, log, tools.WORD_BACKUP_SUFFIX), [made])
                shutil.rmtree(self.tmp / "Twin")
                self._remove_link(folder / logs)
                shutil.rmtree(folder)

    def test_a_path_outside_the_save_folder_is_a_clear_error(self) -> None:
        folder = self.tmp / "Save"
        stray = write(self.drive / "Elsewhere" / "Village History.txt", OLD)
        with self.assertRaises(layout.PlaceError) as raised:
            copies.copies_folder(folder, stray)
        self.assertIn("is not inside the save folder", str(raised.exception))
        self.assertIsNone(layout.older_layout(folder, stray))
        self.assertEqual(copies.kept_copies(folder, stray), [])
        for place in (lambda: tools.older_copy_place(folder, stray, tools.WORD_BACKUP_SUFFIX),
                      lambda: tools.copy_before_repair(folder, stray, tools.WORD_BACKUP_SUFFIX)):
            with self.assertRaises(tools.LogToolError) as raised:
                place()
            self.assertIn(str(stray), str(raised.exception))
        self.assertFalse((folder / DATA).exists(), "nothing was made")


class UnmovedTests(MovedLogs):
    """A save with no links is placed exactly as before: the place with every link followed, names as on disk."""

    def test_every_place_is_the_old_one(self) -> None:
        folder = self.tmp / "Save"
        for logs in (LOGS, OWN_LOGS):
            write(folder / logs / HISTORY, OLD)
            write(folder / logs / BIRTHS, BIRTHS_OLD)
        write(folder / DATA / "Parentage" / "Virtual Villagers 1 Parentage Records - Save 1.dat", b"p")
        write(folder / f"{layout.SAVES}/Save 1/{layout.SAVE_DATA}/Graves/Virtual Villagers 1 Graves - Save 1.dat",
              b"g")
        long_name = Path(os.path.realpath(folder))                       # the folder under its long name
        upper = Path(str(folder).upper())                                # as a player may type it
        files = [p for p in folder.rglob("*") if p.is_file()]
        self.assertEqual(len(files), 6)
        # Every spelling the old code took (it refused a long-path prefix on only one of the two).
        spellings = [(f, p) for f in (folder, long_name, upper)
                     for p in (lambda p: p, lambda p: long_name / p.relative_to(folder))]
        spellings.append((lp.extended(folder), lp.extended))
        for given, spelled in spellings:
            for path in files:
                path_given = spelled(path)
                with self.subTest(folder=str(given), path=str(path_given)):
                    self.assertEqual(copies._relative(given, path_given), str(old_place(given, path_given)))
                    self.assertEqual(layout.older_layout(given, path_given), old_older_layout(given, path_given))
                    self.assertEqual(copies.copies_folder(given, path_given), old_copies_folder(given, path_given))
                    self.assertEqual(tools.older_copy_place(given, path_given, tools.WORD_BACKUP_SUFFIX),
                                     old_older_copy_place(given, path_given, tools.WORD_BACKUP_SUFFIX))
                    self.assertEqual(tools.copy_places(given, path_given, tools.WORD_BACKUP_SUFFIX),
                                     old_copy_places(given, path_given, tools.WORD_BACKUP_SUFFIX))

    def test_a_link_inside_the_save_folder_to_another_place_in_it(self) -> None:
        """The save's own Logs moved within the save folder: still the save's own place, as for an unmoved log."""
        folder = self.tmp / "Save"
        write(folder / "Moved Logs" / HISTORY, OLD)
        self.junction(folder / OWN_LOGS, folder / "Moved Logs")
        log = folder / OWN_LOGS / HISTORY
        self.assertEqual(copies.copies_folder(folder, log), folder / OWN_COPIES)
        self.assertEqual(copies._relative(folder, log), str(Path(OWN_LOGS) / HISTORY))


class EarlierIndexNamesTests(MovedLogs):
    """A Logs folder linked to another place INSIDE the save folder (Codex review on #1045).  The builds before
    place_in indexed the copies of a log behind it by its place with every link followed ("Moved Logs\\..."), and
    an older build kept its long-named copy at that place: they are still found, beside the new copies (indexed
    by the place as given), each once."""

    def moved_inside(self, logs: str) -> tuple[Path, Path]:
        """(save folder, its log behind a junction from ``logs`` to the save folder's own "Moved Logs")."""
        folder = self.tmp / "Save"
        write(folder / "Moved Logs" / HISTORY, OLD)
        self.junction(folder / logs, folder / "Moved Logs")
        log = folder / logs / HISTORY
        self.assertEqual(old_place(folder, log), Path("Moved Logs") / HISTORY, "the earlier name really differs")
        return folder, log

    def earlier_copy(self, folder: Path, log: Path) -> Path:
        """A copy as a build before place_in kept it: in its Copies Made Before Repairs, indexed by the place
        with every link followed."""
        place = old_copies_folder(folder, log)
        copy = write(place / f"{copies.short_name(log.name)}.bak1", OLD)
        line = "\t".join((copy.name, str(old_place(folder, log)), copies.reason_of(tools.WORD_BACKUP_SUFFIX),
                          "2026-10-01 10:00:00"))
        with open(place / copies.INDEX, "ab") as handle:
            handle.write(line.encode("utf-8") + b"\r\n")
        return copy

    def test_a_copy_indexed_with_the_links_followed_is_still_found(self) -> None:
        for logs in (LOGS, OWN_LOGS):
            with self.subTest(logs=logs):
                folder, log = self.moved_inside(logs)
                earlier = self.earlier_copy(folder, log)
                self.assertEqual(copies.kept_copies(folder, log, tools.WORD_BACKUP_SUFFIX), [earlier])
                made = tools.copy_before_repair(folder, log, tools.WORD_BACKUP_SUFFIX)
                made.write_bytes(OLD)
                self.assertEqual(index_lines(made.parent)[-1][1], str(Path(logs) / HISTORY),
                                 "a new copy is indexed by the place as given")
                self.assertEqual(copies.kept_copies(folder, log, tools.WORD_BACKUP_SUFFIX), [earlier, made],
                                 "both, each once, oldest first")
                self.assertEqual(copies.kept_copies(folder, log), [earlier, made])
                self._remove_link(folder / logs)
                shutil.rmtree(folder)

    def test_an_older_builds_copy_at_the_place_with_the_links_followed(self) -> None:
        for logs in (LOGS, OWN_LOGS):
            with self.subTest(logs=logs):
                folder, log = self.moved_inside(logs)
                places = tools.copy_places(folder, log, tools.WORD_BACKUP_SUFFIX)
                self.assertEqual(places[0], tools.older_copy_place(folder, log, tools.WORD_BACKUP_SUFFIX),
                                 "the place as given first")
                self.assertIn(old_older_copy_place(folder, log, tools.WORD_BACKUP_SUFFIX), places)
                self.assertEqual(len(places), len(set(places)), "each place once")
                self._remove_link(folder / logs)
                shutil.rmtree(folder)

    def test_undelete_finds_the_copies_a_build_before_made(self) -> None:
        """vv_history_revision.undo_plan finds a history revision's copies by kept_copies."""
        root = self.tmp / "Village"
        root.mkdir()
        s = Scene(root, 1)
        folder = s.v.folder
        shutil.move(str(folder / layout.LOGS), str(folder / "Moved Logs"))
        self.junction(folder / layout.LOGS, folder / "Moved Logs")
        s.revise()
        want = hr.undo_plan(folder, 1, 1)
        self.assertIsNotNone(want)
        self.assertGreaterEqual(len(want.files), 3)
        # Indexed as a build before place_in indexed them: by the place with every link followed.
        renamed = 0
        for place in copies._all_copies_folders(folder):
            index = place / copies.INDEX
            if not index.is_file():
                continue
            lines = index.read_bytes().decode("utf-8").split("\r\n")
            for k, line in enumerate(lines):
                parts = line.split("\t")
                if len(parts) > 1 and parts[1].startswith(layout.LOGS + "\\"):
                    parts[1] = str(old_place(folder, folder / parts[1]))
                    self.assertTrue(parts[1].startswith("Moved Logs\\"))
                    lines[k] = "\t".join(parts)
                    renamed += 1
            index.write_bytes("\r\n".join(lines).encode("utf-8"))
        self.assertGreaterEqual(renamed, len(want.files))
        got = hr.undo_plan(folder, 1, 1)
        self.assertIsNotNone(got, "the copies are still found")
        self.assertEqual(got.refused, [])
        self.assertEqual([(f.log, f.copy, f.restored) for f in got.files],
                         [(f.log, f.copy, f.restored) for f in want.files])


class RepairWordsTests(MovedLogs, FolderTest):
    """Repair Saves & Logs (vv_log_tools.approve_repair, as the patcher window runs it) over a moved Logs folder:
    it completes, the logs are fixed exactly as the twin's are, and the copies land where the twin's do."""

    def setUp(self) -> None:
        MovedLogs.setUp(self)
        self.documents = self.tmp / "Documents"

    def tearDown(self) -> None:
        pass                                     # MovedLogs' cleanups remove everything, links first

    def save(self, name: str, logs: str) -> Path:
        folder = self.make_folder("huttest", 1, name)
        self.write(folder, f"{logs}/{HISTORY}", OLD)
        self.write(folder, f"{logs}/{BIRTHS}", BIRTHS_OLD)
        return folder

    def repaired(self, logs: str, move: bool) -> tuple[Path, Path, object]:
        folder = self.save("Moved" if move else "Twin", logs)
        if move:
            self.move(folder, logs)
        result = self.finishes(lambda: tools.approve_repair(folder, 1, 1, FakeProcesses(), NOW, chosen={"words"}))
        return folder, folder / logs, result

    def check(self, logs: str, copies_place: str) -> None:
        twin, twin_logs, want = self.repaired(logs, move=False)
        folder, moved_logs, got = self.repaired(logs, move=True)
        self.assertFalse(Path(os.path.realpath(moved_logs)).is_relative_to(os.path.realpath(folder)),
                         "the Logs folder really is on the other drive")
        self.assertEqual([(w.name, w.count, w.backup) for w in got.words],
                         [(w.name, w.count, w.backup) for w in want.words])
        self.assertEqual(len(got.words), 2)
        self.assertEqual(tree(moved_logs), tree(twin_logs), "the logs are fixed exactly as the twin's")
        self.assertIn(b"  Likes: rough wood\r\n  Dislikes: sleeping\r\n", (moved_logs / HISTORY).read_bytes())
        made, twins = tree(folder / copies_place), tree(twin / copies_place)
        self.assertEqual(sorted(made), sorted(twins), "the copies are where the twin's are, under the same names")
        self.assertEqual({k: v for k, v in made.items() if k != copies.INDEX},
                         {k: v for k, v in twins.items() if k != copies.INDEX})
        self.assertEqual(index_lines(folder / copies_place), index_lines(twin / copies_place))
        self.assertEqual(len(index_lines(folder / copies_place)), 2)
        def rest(f: Path) -> dict[str, bytes]:
            """The rest of the save folder (not through the junction): the words' boundaries and all."""
            return {k: v for k, v in tree(f).items() if not k.startswith(("Backups/", logs + "/"))
                    and not k.endswith("/" + copies.INDEX)}
        self.assertEqual(rest(folder), rest(twin))
        self.assertFalse([p for p in lp.walk(self.drive) if layout.COPIES in p.parts],
                         "no copy goes onto the other drive")

    def test_the_shared_logs_folder_moved(self) -> None:
        self.check(LOGS, SHARED_COPIES)

    def test_the_saves_own_logs_folder_moved(self) -> None:
        self.check(OWN_LOGS, OWN_COPIES)

    def test_fix_log_words_itself(self) -> None:
        for logs in (LOGS, OWN_LOGS):
            with self.subTest(logs=logs):
                twin = self.save(f"Twin {len(logs)}", logs)
                folder = self.save(f"Moved {len(logs)}", logs)
                self.move(folder, logs)
                want = tools.fix_log_words(twin, 1)
                got = self.finishes(lambda: tools.fix_log_words(folder, 1))
                self.assertEqual([(w.name, w.count, w.backup) for w in got],
                                 [(w.name, w.count, w.backup) for w in want])
                self.assertEqual(tree(folder / logs), tree(twin / logs))


if __name__ == "__main__":
    import unittest
    unittest.main()
