"""The log folders the checker's walks start from (log_roots) when one of them is itself a junction (#1042's walks never
enter a link below a root, but a root is followed):

  * a Logs folder the player moved to another drive, leaving a junction, is still followed: its logs are still
    listed for Repair Saves & Logs (old_words) and for Last Names and every other log reader (log_files);
  * a Logs folder that stands for the save folder itself, or a folder holding it, is never walked: every .txt under
    it -- the Backups' copies, a player's own files -- would be read as a log and rewritten;
  * a save folder reached through a junction keeps every root (both sides are compared with links followed);
  * two roots that are one folder ("VVFP Logs" a junction to the Logs folder, a save's Logs folder a junction into
    it), or a root that reaches an earlier one's logs again, list each log ONCE (by its real path, the first root's
    path kept): a repair or rename planned from one reading of a log never edits it twice.  The word fix, Last
    Names, Rename Tribe and the misfiled records' move leave exactly the bytes they leave in a twin folder with no
    links.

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
import test_misfiled_records as mf  # noqa: E402
import test_tribe_rename as tr  # noqa: E402
import vv_last_names as ln  # noqa: E402
import vv_log_additions as additions  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_misfiled_records as misfiled  # noqa: E402
import vv_save_layout as layout  # noqa: E402
import vv_tribe_rename as rename  # noqa: E402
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


SAVE_1_LOGS = f"{layout.save_root(1)}/{layout.SAVE_LOGS}".replace("\\", "/")
SAVE_2_LOGS = f"{layout.save_root(2)}/{layout.SAVE_LOGS}".replace("\\", "/")
SAVE_2_LOG = OWN_LOG.replace(layout.save_root(1).replace("\\", "/"), layout.save_root(2).replace("\\", "/"))


class OverlappingRoots(LinkFolder):
    """Two log roots that are one folder, or a root that reaches an earlier root's logs again: each log once."""

    # Each layout: the files written (relative path -> bytes), then (link, target) junctions made after them.
    LAYOUTS = {
        "VVFP Logs is a junction to the Logs folder": (
            {f"{LOGS}/{BIRTHS}": OLD_WORDS, OWN_LOG: OLD_WORDS}, [("VVFP Logs", LOGS)]),
        "a save's Logs folder is a junction to the Logs folder": (
            {f"{LOGS}/{BIRTHS}": OLD_WORDS, SAVE_2_LOG: OLD_WORDS}, [(SAVE_1_LOGS, LOGS)]),
        "a save's Logs folder is a junction into the Logs folder": (
            {f"{LOGS}/{BIRTHS}": OLD_WORDS, f"{LOGS}/Save 1/{BIRTHS}": OLD_WORDS, SAVE_2_LOG: OLD_WORDS},
            [(SAVE_1_LOGS, f"{LOGS}/Save 1")]),
        # Not one root inside another: Save 2's Logs folder holds Save 1's, so its walk reaches Save 1's logs again.
        "a later root reaches an earlier root's logs": (
            {f"{LOGS}/{BIRTHS}": OLD_WORDS, OWN_LOG: OLD_WORDS}, [(SAVE_2_LOGS, layout.save_root(1))]),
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

    def found(self, folder: Path) -> list[Path]:
        return [f.path for f in self.finishes(lambda: self.checker.old_words(folder, 1))]

    def test_each_log_is_listed_once(self) -> None:
        for n, name in enumerate(self.LAYOUTS):
            with self.subTest(layout=name):
                folder = self.make(name, self.tmp / f"Save {n}")
                twin = self.make(name, self.tmp / f"Twin {n}", links=False)
                same = [folder / p.relative_to(twin) for p in self.checker.log_files(twin)]
                self.assertEqual(self.checker.log_files(folder), same)
                same = sorted(folder / p.relative_to(twin) for p in self.found(twin))
                self.assertEqual(sorted(self.found(folder)), same,
                                 "each log once, by the path of the first root that reaches it")

    def test_the_word_fix_through_two_roots_is_the_same_as_through_one(self) -> None:
        for n, name in enumerate(self.LAYOUTS):
            with self.subTest(layout=name):
                folder = self.make(name, self.tmp / f"Save {n}")
                twin = self.make(name, self.tmp / f"Twin {n}", links=False)
                tools.fix_log_words(twin, 1)
                self.finishes(lambda: tools.fix_log_words(folder, 1))
                self.assertEqual(edits.files(folder), edits.files(twin), "the same bytes as with one root")
                word = self.checker.WORD_FIXES[1]["heights"].encode("ascii")
                self.assertEqual(edits.files(folder)[f"{LOGS}/{BIRTHS}"], OLD_WORDS.replace(b"heights", word))

    def test_the_first_root_wins(self) -> None:
        cases = (
            # The Logs folder is the junction, "VVFP Logs" the real folder: the Logs folder still comes first.
            (LOGS, "VVFP Logs", LOGS),
            # Save 2's Logs folder a junction to Save 1's, then the other way round: Save 1's always comes first.
            (SAVE_2_LOGS, SAVE_1_LOGS, SAVE_1_LOGS),
            (SAVE_1_LOGS, SAVE_2_LOGS, SAVE_1_LOGS),
        )
        for n, (link, target, first) in enumerate(cases):
            with self.subTest(link=link, target=target):
                folder = self.tmp / f"Save {n}"
                write(folder / target / BIRTHS, OLD_WORDS)
                self.junction(folder / link, folder / target)
                roots = self.checker.log_roots(folder)
                self.assertIn(folder / first, roots)
                self.assertNotIn(folder / (target if first == link else link), roots)
                self.assertEqual(self.found(folder), [folder / first / BIRTHS])
                self.assertEqual(self.checker.log_files(folder), [folder / first / BIRTHS])

    def test_last_names_through_two_roots_is_the_same_as_through_one(self) -> None:
        names = log_edits.LastNamesLogs
        for n, link in enumerate(("VVFP Logs", SAVE_1_LOGS)):
            with self.subTest(link=link):
                folder = names.make_save(self, self.tmp / f"Save {n}")
                twin = names.make_save(self, self.tmp / f"Twin {n}")
                self.junction(folder / link, folder / LOGS)
                ln.give_last_names(twin, 3, 1, names.chosen(self, twin), log_edits.NoGame(), log_edits.NOW)
                result = self.finishes(lambda: ln.give_last_names(folder, 3, 1, names.chosen(self, folder),
                                                                  log_edits.NoGame(), log_edits.NOW))
                self.assertEqual(len(result.files), len({lp.real_key(p) for p in result.files}), result.files)
                self.assertEqual(log_edits.files(folder / LOGS), log_edits.files(twin / LOGS))
                self.assertIn(b"Pregnancy: Aipi Wikimak -- father Ago Akikai",
                              log_edits.files(folder / LOGS)["Repairs/Virtual Villagers 3 Repairs Log 1.txt"])

    def test_rename_tribe_through_two_roots_is_the_same_as_through_one(self) -> None:
        self.documents = self.tmp / "Documents"
        made = {}
        for suffix in ("Modded", "Twin"):
            game, folder = tr.SaveFolderTest.make_folder(self, "huttest", 1, suffix)
            tr.LogTests.make_logs(self, folder, 1, log_edits.OLD_TRIBE)
            made[suffix] = (game, folder)
        game, folder = made["Modded"]
        self.junction(folder / SAVE_1_LOGS, folder / rename.LOGS_FOLDER)
        found = [t.path for t in rename._village_logs(game, folder, 1)]
        self.assertEqual(len(found), len({lp.real_key(p) for p in found}), found)
        twin = rename.rename_tribe(*made["Twin"], 1, "New Name", tr.FakeProcesses(), log_edits.NOW)
        result = self.finishes(lambda: rename.rename_tribe(game, folder, 1, "New Name", tr.FakeProcesses(),
                                                           log_edits.NOW))
        self.assertEqual(len(result.notes), len(twin.notes), result.notes)
        self.assertEqual(log_edits.files(folder), log_edits.files(made["Twin"][1]))

    def test_misfiled_records_through_two_folders_are_moved_once(self) -> None:
        fixtures = {}
        for name in ("Save", "Twin"):
            fixtures[name] = mf.Fixture(self.tmp / name)
            fixtures[name].build()
        fx = fixtures["Save"]
        # The older layout's "...Logs\Save 1" folder, a junction to the save's own Logs folder.
        self.junction(fx.folder / LOGS / "Save 1", fx.folder / SAVE_1_LOGS)
        kinds = {name: misfiled.plan(f.folder, 3, 1) for name, f in fixtures.items()}
        self.assertEqual(len(kinds["Save"].inserts), len(kinds["Twin"].inserts))
        self.assertEqual(len(kinds["Save"].removes), len(kinds["Twin"].removes))
        for name, kind in kinds.items():
            additions.apply(fixtures[name].folder, [kind], {kind.id}, {k: misfiled.MOVE_IT for k in kind.questions})
        for slot in (1, 2):
            self.assertEqual(fx.births(slot).read_bytes(), fixtures["Twin"].births(slot).read_bytes())

    def test_unique_by_real(self) -> None:
        folder = write(self.tmp / "Logs" / "a.txt").parent
        write(folder / "b.txt")
        self.assertEqual(lp.unique_by_real([folder / "a.txt", folder / "b.txt", folder / "a.txt"]),
                         [folder / "a.txt", folder / "b.txt"])
        if os.name == "nt":
            self.assertEqual(lp.unique_by_real([folder / "a.txt", Path(str(folder / "a.txt").upper())]),
                             [folder / "a.txt"], "compared without case")
        link = self.junction(self.tmp / "Link", folder)
        self.assertEqual(lp.unique_by_real([link / "b.txt", folder / "a.txt", folder / "b.txt"]),
                         [link / "b.txt", folder / "a.txt"], "the first path that reaches a file is kept")
        self.assertEqual(lp.unique_by_real([(1, folder / "a.txt"), (2, link / "a.txt")], path=lambda item: item[1]),
                         [(1, folder / "a.txt")])


if __name__ == "__main__":
    import unittest
    unittest.main()
