"""Two of the log folders numbered_logs reads that are one folder behind a junction (src/vv_save_layout.py).

A slot's older "...Logs\\Save <S>\\<sub>" folder and its own "...\\Save <S>\\Logs\\<sub>" folder can be one folder
(either one a junction to the other).  numbered_logs then listed every log in it twice, and its readers counted its
records twice: the checker's game_logs (every Birth number reported as repeated), A New Home's parents restore
(_village) and the next Repair number (repairs_highest).  Each real file is now listed once, by the first path that
reaches it (vv_save_layout._real_key, the standard-library twin of vv_long_paths.real_key), so a linked save reads
exactly what a twin save with no links reads, and the next record still goes to the file it went to before
(append_target).  A save with no links is read exactly as before.

The checker's births_layout_files, whose files Repair Saves & Logs' additions rewrite (vv_log_additions.apply), read
the older layout's "VVFP Logs" even when it was a junction to the Logs folder (each log edited twice from one reading:
a second copy before repairs, of the already edited log) or to save content (a backup's log rewritten).  It now reads
only the Logs folders safe_log_roots keeps, each file once, and leaves the same bytes as a twin save with no links --
"VVFP Logs" a junction to the Logs folder's Archive included, which log_roots leaves out (Codex, #1049) though nothing
else lists the Archive's Births folders.

A reader that wants only some of those folders' files -- a slot's own, as Repair Saves & Logs' misfiled records
(src/vv_misfiled_records.py) or slot_first_logs do -- picks them from the files as listed and only then keeps each
once (numbered_logs' `keep`): a save's own Logs folder a junction to the shared Logs folder still has its logs
found as the slot's own (Codex, #1049), as in a twin save whose own Logs folder holds them.

The junctions are real (mklink /J, which needs no administrator rights); a test skips when one cannot be made.  Each
is removed by itself (os.rmdir on the link) before its temporary folder is.  Nothing here reads or writes the real
Documents.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import test_junction_safe_tree_and_word_edits as edits  # noqa: E402
import test_misfiled_records as mf  # noqa: E402
import vv1_parents_restore as parents  # noqa: E402
import vv_log_additions as additions  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_misfiled_records as misfiled  # noqa: E402
import vv_save_layout as layout  # noqa: E402
from test_junction_safe_links import LinkFolder, write  # noqa: E402

LOGS, SAVES = layout.LOGS, layout.SAVES
BIRTHS = "Births and Conceptions"
BIRTHS_STEM = "Virtual Villagers 1 Births and Conceptions Log"
REPAIRS_STEM = "Virtual Villagers 1 Repairs Log"


def births(first: int, village: str = "Hut") -> bytes:
    return (f"Village: {village} (Save 1)\r\nBirth {first}\r\n  Child: Ana\r\n\r\n"
            f"Birth {first + 1}\r\n  Child: Bo\r\n\r\n").encode("latin-1")


def repairs(first: int) -> bytes:
    return f"Village: Hut (Save 1)\r\nRepair {first}\r\n\r\nRepair {first + 1}\r\n\r\n".encode("latin-1")


def older(folder: Path, sub: str) -> Path:
    return layout.older_slot_log_folder(folder, sub, 1)


def own(folder: Path, sub: str) -> Path:
    return layout.own_slot_log_folder(folder, sub, 1)


class RealKey(LinkFolder):
    """vv_save_layout._real_key gives vv_long_paths.real_key's answer: this module imports only the standard
    library, so it keeps its own."""

    def assert_same_key(self, path: Path | str) -> None:
        self.assertEqual(layout._real_key(path), lp.real_key(path), str(path))

    def test_the_same_key_as_real_key(self) -> None:
        file = write(self.tmp / "Save" / "Log 1.txt")
        target = write(self.tmp / "Other Drive" / "Logs" / "Log 2.txt").parent
        link = self.junction(self.tmp / "Save" / "Linked", target)
        long = self.tmp.joinpath(*(["A Rather Long Folder Name For The Long Path Test"] * 6), "Log 3.txt")
        self.assertGreater(len(str(long)), 260)
        lp.makedirs(long.parent)
        self.addCleanup(lp.rmtree, self.tmp / "A Rather Long Folder Name For The Long Path Test")
        with open(lp.extended(long), "wb") as out:
            out.write(b"data")
        for path in (file,                                   # plain
                     lp.extended(file),                      # extended (\\?\)
                     str(file).upper(),                      # upper-case
                     link, link / "Log 2.txt",               # a junction
                     long, lp.extended(long),                # over 260 characters
                     self.tmp / "Missing" / "Log 4.txt"):    # not there
            with self.subTest(path=str(path)):
                self.assert_same_key(path)
        self.assertEqual(layout._real_key(link / "Log 2.txt"), layout._real_key(target / "Log 2.txt"))
        self.assertEqual(layout._real_key(str(file).upper()), layout._real_key(file))


class LinkedSlotFolders(LinkFolder):
    """A slot's older and own log folders one folder: read as a twin save with no links reads them."""
    maxDiff = None

    def setUp(self) -> None:
        super().setUp()
        self.checker = tools.load_checker()

    def save(self, name: str, files_in, link_from=None) -> Path:
        """A save folder with the slot's Births and Conceptions and Repairs Made logs in `files_in(folder, sub)`, and
        (`link_from`) another of the slot's folders for each a junction to it; plus a shared log of each."""
        folder = self.tmp / name
        write(folder / LOGS / BIRTHS / f"{BIRTHS_STEM} 1.txt", births(1, "Old"))
        write(folder / LOGS / layout.REPAIRS_LOGS / f"{REPAIRS_STEM} 1.txt", repairs(1))
        for sub, stem, text in ((BIRTHS, BIRTHS_STEM, births), (layout.REPAIRS_LOGS, REPAIRS_STEM, repairs)):
            write(files_in(folder, sub) / f"{stem} 1.txt", text(3))
            write(files_in(folder, sub) / f"{stem} 2.txt", text(5))
            if link_from is not None:
                self.junction(link_from(folder, sub), files_in(folder, sub))
        return folder

    def counts(self, folder: Path) -> dict:
        logs = self.checker.game_logs(folder, BIRTHS, BIRTHS_STEM, 1)
        return {
            "names": [p.name for p in layout.numbered_logs(folder, BIRTHS, BIRTHS_STEM, 1)],
            "game_logs": [p.name for p in logs],
            "births": sum(self.checker.is_birth_heading(line)
                          for p in logs for line in p.read_bytes().decode("latin-1").splitlines()),
            "repeated": self.checker.repeated_birth_numbers(folder, 1),
            "village": parents._village(folder, 1),
            "repairs_highest": layout.repairs_highest(folder, 1),
            "repairs files": len(layout.numbered_logs(folder, layout.REPAIRS_LOGS, REPAIRS_STEM, None)),
            "next repair file": layout.append_target(folder, layout.REPAIRS_LOGS, REPAIRS_STEM, 1, "Repair ").name,
        }

    def check(self, files_in, link_from) -> None:
        twin = self.counts(self.save("Twin", files_in))
        self.assertEqual(twin["births"], 6)
        self.assertEqual(twin["repeated"], {})
        self.assertEqual(twin["village"], "Village: Hut (Save 1)")
        self.assertEqual(twin["repairs_highest"], 6)
        self.assertEqual(twin["next repair file"], f"{REPAIRS_STEM} 2.txt")
        folder = self.save("Linked", files_in, link_from)
        self.assertEqual(self.counts(folder), twin)
        listed = layout.numbered_logs(folder, BIRTHS, BIRTHS_STEM, 1)
        self.assertEqual(len({lp.real_key(p) for p in listed}), len(listed), "each log once")

    def test_older_slot_folder_a_junction_to_its_own(self) -> None:
        self.check(own, older)

    def test_own_slot_folder_a_junction_to_the_older(self) -> None:
        self.check(older, own)

    def test_the_first_path_is_kept(self) -> None:
        folder = self.save("Linked", own, older)
        self.assertEqual(layout.numbered_logs(folder, BIRTHS, BIRTHS_STEM, 1),
                         [folder / LOGS / BIRTHS / f"{BIRTHS_STEM} 1.txt",
                          older(folder, BIRTHS) / f"{BIRTHS_STEM} 1.txt",
                          older(folder, BIRTHS) / f"{BIRTHS_STEM} 2.txt"])
        # A new record still goes to the routed (own) folder's last file, as in the twin.
        self.assertEqual(layout.append_target(folder, BIRTHS, BIRTHS_STEM, 1, "Birth"),
                         own(folder, BIRTHS) / f"{BIRTHS_STEM} 2.txt")


BIRTHS_3 = "Births and Conceptions/Virtual Villagers 3 Births and Conceptions Log 1.txt"
TWINS_BORN = (b"Village: Tribe (Save 1)\r\n"
              b"Conception 1\r\n  Mother: Ma\r\n    Head: 1\r\n    Body: 1\r\n  Father: Pa\r\n    Head: 2\r\n"
              b"    Body: 2\r\n  Babies in pregnancy: 2\r\n\r\n"
              b"Birth\r\n  Child: A\r\n    Head: 3\r\n    Body: 3\r\n  Mother: Ma\r\n    Head: 1\r\n    Body: 1\r\n"
              b"  Father: Pa\r\n    Head: 2\r\n    Body: 2\r\n\r\n"
              b"Birth\r\n  Child: B\r\n    Head: 4\r\n    Body: 4\r\n  Mother: Ma\r\n    Head: 1\r\n    Body: 1\r\n"
              b"  Father: Pa\r\n    Head: 2\r\n    Body: 2\r\n\r\n")
BACKUP_LOGS = f"Backups/Backup 2026-12-01 09-00-00/{LOGS}"


class BirthsLayoutLinks(LinkFolder):
    """The checker's births_layout_files, which Repair Saves & Logs' additions rewrite (vv_log_additions.apply): the
    older layout's "VVFP Logs" a junction to the Logs folder, or to a backup's Logs folder (save content)."""
    maxDiff = None

    # Each layout: the files written (relative path -> bytes), then (link, target) junctions made after them.
    LAYOUTS = {
        "VVFP Logs is a junction to the Logs folder": (
            {f"{LOGS}/{BIRTHS_3}": TWINS_BORN}, [("VVFP Logs", LOGS)]),
        "VVFP Logs is a junction to a backup's Logs folder": (
            {f"{LOGS}/{BIRTHS_3}": TWINS_BORN, f"{BACKUP_LOGS}/{BIRTHS_3}": TWINS_BORN}, [("VVFP Logs", BACKUP_LOGS)]),
    }

    def setUp(self) -> None:
        super().setUp()
        self.checker = tools.load_checker()

    def make(self, name: str, folder: Path, links: bool = True) -> Path:
        written, junctions = self.LAYOUTS[name]
        for rel, data in written.items():
            write(folder / rel, data)
        if links:
            for link, target in junctions:
                self.junction(folder / link, folder / target)
        return folder

    @staticmethod
    def files(folder: Path) -> dict[str, bytes]:
        """Every file in `folder`, its backups too, never through a link; a Copies Index's times left out."""
        return edits.untimed({path.relative_to(folder).as_posix(): path.read_bytes() for path in lp.walk(folder)})

    def born_as(self, folder: Path) -> tuple[dict[str, bytes], int]:
        """Every file after Repair Saves & Logs adds the Birth records' "Born as" lines, and how many it decided."""
        [kind] = [k for k in additions.plan(folder, 3, 1) if k.id == "born_as"]
        additions.apply(folder, [kind], {"born_as"}, {})
        return self.files(folder), kind.decided

    def test_each_file_is_listed_once(self) -> None:
        for n, name in enumerate(self.LAYOUTS):
            with self.subTest(layout=name):
                folder = self.make(name, self.tmp / f"Save {n}")
                self.assertEqual(self.checker.births_layout_files(folder, 3), [folder / LOGS / BIRTHS_3])

    def test_the_additions_leave_the_same_bytes_as_in_a_twin(self) -> None:
        for n, name in enumerate(self.LAYOUTS):
            with self.subTest(layout=name):
                twin, decided = self.born_as(self.make(name, self.tmp / f"Twin {n}", links=False))
                self.assertEqual(decided, 2, "the conception said 2 and two births follow")
                self.assertEqual(twin[f"{LOGS}/{BIRTHS_3}"].count(b"  Born as: Twin\r\n"), 2)
                linked, decided = self.born_as(self.make(name, self.tmp / f"Save {n}"))
                self.assertEqual(linked, twin, "byte for byte")
                self.assertEqual(decided, 2, "each Birth decided once")

    def test_a_junction_to_a_folder_inside_the_logs_folder_is_still_read(self) -> None:
        """"VVFP Logs" a junction to "...Logs\\Archive": log_roots leaves it out (the Logs folder's tree holds it),
        but births_layout_files reads only each root's own Births folders, never the Logs folder's Archive -- so it
        reads "VVFP Logs" all the same, and lists the archived log once."""
        twin = self.tmp / "Twin"
        write(twin / "VVFP Logs" / BIRTHS_3, TWINS_BORN)
        twin_files, decided = self.born_as(twin)
        self.assertEqual(decided, 2)
        folder = self.tmp / "Save"
        write(folder / LOGS / "Archive" / BIRTHS_3, TWINS_BORN)
        self.junction(folder / "VVFP Logs", folder / LOGS / "Archive")
        self.assertNotIn(folder / "VVFP Logs", self.checker.log_roots(folder), "log_roots as before")
        self.assertEqual(self.checker.births_layout_files(folder, 3), [folder / "VVFP Logs" / BIRTHS_3])
        linked, decided = self.born_as(folder)
        self.assertEqual(decided, 2, "each archived Birth decided once")
        # The archived log where the twin's is, its copy before repairs too: byte for byte.
        linked[f"VVFP Logs/{BIRTHS_3}"] = linked.pop(f"{LOGS}/Archive/{BIRTHS_3}")
        self.assertEqual(linked, twin_files)


class OwnLogsLinkedToTheSharedLogs(LinkFolder):
    """Save 1's own Logs folder a junction to the shared Logs folder (a layout test_junction_safe_log_roots also
    covers): the slot's logs are its own all the same, read and moved as in a twin save with no links."""
    maxDiff = None

    def fixtures(self) -> tuple[mf.Fixture, mf.Fixture]:
        """(the twin, the linked save): the same logs, the linked save's Save 1 logs written through the junction."""
        twin = mf.Fixture(self.tmp / "Twin")
        twin.build()
        linked = mf.Fixture(self.tmp / "Save")
        (linked.folder / LOGS).mkdir(parents=True)
        self.junction(linked.folder / layout.save_root(1) / layout.SAVE_LOGS, linked.folder / LOGS)
        linked.build()
        self.assertTrue((linked.folder / LOGS / BIRTHS / mf.BIRTHS).is_file(), "written into the shared folder")
        return twin, linked

    @staticmethod
    def own_logs(fx: mf.Fixture, slot: int) -> list[tuple]:
        return [(path.relative_to(fx.folder), sub, stem, marker)
                for path, sub, stem, marker in misfiled._own_logs(fx.folder, 3, slot)]

    def test_the_slot_finds_its_own_logs(self) -> None:
        twin, linked = self.fixtures()
        for slot in (1, 2):
            with self.subTest(slot=slot):
                self.assertTrue(self.own_logs(twin, slot))
                self.assertEqual(self.own_logs(linked, slot), self.own_logs(twin, slot))
                self.assertEqual(misfiled._logged_header(linked.folder, 3, slot),
                                 misfiled._logged_header(twin.folder, 3, slot))
        self.assertEqual(misfiled._logged_header(linked.folder, 3, 1), linked.h1)

    def test_a_record_already_moved_there_is_found(self) -> None:
        twin, linked = self.fixtures()
        stem = mf.BIRTHS[:-len(" 1.txt")]
        for fx in (twin, linked):
            with self.subTest(save=fx.folder.name):
                [record] = [b for b in additions.blocks(fx.births(2)) if b.heading == "Conception 285"]
                self.assertFalse(misfiled._already_there(fx.folder, 3, 1, BIRTHS, stem, record))
                with open(fx.births(1), "ab") as out:
                    out.write(("\r\n".join(record.lines + [misfiled.moved_note(2)]) + "\r\n\r\n").encode("latin-1"))
                self.assertTrue(misfiled._already_there(fx.folder, 3, 1, BIRTHS, stem, record))

    def test_held_records_are_offered_and_moved_once_each(self) -> None:
        twin, linked = self.fixtures()
        kinds = {fx.folder.name: misfiled.plan(fx.folder, 3, 1) for fx in (twin, linked)}
        self.assertEqual(sorted(q.text.split(" (")[0] for q in kinds["Twin"].questions.values()),
                         ["Conception 312", "Conception 316"])
        for name in ("Twin", "Save"):
            with self.subTest(save=name):
                kind = kinds[name]
                self.assertEqual(sorted(kind.questions), sorted(kinds["Twin"].questions))
                self.assertEqual(len(kind.inserts), 2, "each held record added once")
                self.assertEqual(len(kind.removes), 2, "each held record taken out once")
        for fx in (twin, linked):
            kind = kinds[fx.folder.name]
            additions.apply(fx.folder, [kind], {kind.id}, {k: misfiled.MOVE_IT for k in kind.questions})
        for slot in (1, 2):
            self.assertEqual(linked.births(slot).read_bytes(), twin.births(slot).read_bytes())


class NoLinks(LinkFolder):
    """A save with no links: every place's files, in the order they were always read."""

    def test_every_place_read_as_before(self) -> None:
        folder = self.tmp / "Save"
        sub, stem = layout.DEATHS_LOGS, "Virtual Villagers 2 Deaths Log"
        expected = {None: [], 2: []}
        for place in layout.log_folders(folder, sub):
            files = [write(place / f"{stem} {n}.txt") for n in (1, 2, 10)]
            write(place / f"{stem} notes.txt")
            expected[None] += files
            if layout.is_slot_folder(place) in (None, 2):
                expected[2] += files
        self.assertEqual(len(expected[None]), 3 * 12)
        for slot, files in expected.items():
            with self.subTest(slot=slot):
                self.assertEqual(layout.numbered_logs(folder, sub, stem, slot), files)
                self.assertEqual(layout._numbered_logs_as_listed(folder, sub, stem, slot), files)
