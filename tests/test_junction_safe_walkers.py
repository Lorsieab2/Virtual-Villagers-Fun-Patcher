"""The last walks of the player's folders that went through links (the walker audit after #1042-#1044).

On Python 3.13, Path.rglob, os.walk and Path.is_dir enter or follow a Windows junction.  Each walk here now
never does:

  * Reconcile's Repairs-log entries (vv_reconcile _Builder.files), which set how many records each repair may
    have taken out of a log: a junction back to the logs looped, and "VVFP Logs" a junction to the Logs folder
    (or to the save folder, reaching the Backups' copies) counted an entry twice -- hiding a record that was
    really lost;
  * Restore A New Home Parents' logs (vv1_parents_restore _log_files), whose records decide the parents written
    into the save: a junction to another village's logs steered them, and one back to the logs looped;
  * the backups the second faction is looked for in (vv3_second_faction _candidates): a folder in Backups linked
    to one outside the save folder is not a backup;
  * an interrupted save copy's leftovers (vv_fun_patcher _recover_interrupted_save_copies): a junction under a
    ".copy-backup-" or ".copy-stage-" name is never finished or undone through, so no save is moved through it;
  * the player's files carried over when the patched game folder is replaced (vv_fun_patcher
    _carry_over_player_files, from apply_patch): never through a link, whatever apply_patch checks first, and
    exactly the copy the rglob walk made for a folder with no links.

Each linked folder is compared with an unlinked twin: the same answers, nothing counted twice, nothing outside
read or written.  The junctions are real (mklink /J); a test skips when one cannot be made.

Restore A New Home Parents now also reads the retired "VVFP Logs" folder, as the checker's log_roots do: on a save
with no links, ParentsRestoreVVFPLogs compares its file with the one main's rglob walk writes, case by case, and
names the cases that differ.  Each link is removed
by itself (os.rmdir on the link) before its temporary folder is.  Nothing here reads or writes the real Documents.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import patcher_files  # noqa: E402
import test_reconcile as trc  # noqa: E402
import test_vv1_parents_restore as trestore  # noqa: E402
import vv1_parents_restore as restore  # noqa: E402
import vv3_second_faction as faction  # noqa: E402
import vv_fun_patcher as vfp  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_reconcile as rc  # noqa: E402
import vv_save_layout as layout  # noqa: E402
from test_junction_safe_links import LinkFolder, write  # noqa: E402

LOGS = layout.LOGS
REPAIRS = f"{LOGS}/Save 1/{layout.REPAIRS_LOGS}"


def files(folder: Path) -> dict[str, bytes]:
    """Every file under `folder` (never through a link) by its relative path, with its bytes."""
    return {p.relative_to(folder).as_posix(): lp.read_bytes(p) for p in lp.walk(folder)}


# ---------------------------------------------------------------------------------------------------------------
# 1. Reconcile: the Repairs-log entries
# ---------------------------------------------------------------------------------------------------------------

class ReconcileRepairsEntries(LinkFolder):
    """A Births log down to 1 record from the 3 of the copy kept before a repair whose Repairs entry took 1 out:
    1 record may be lost, and the player is asked.  An entry counted twice would make it a note."""

    def village(self, name: str) -> trc.Village:
        v = trc.Village(self.tmp / name, 2, trc.fixture("vv2-huttest-1"))
        x = v.people(v.save_path(1).read_bytes())[0]
        path = v.births(v.birth(1, x))
        copy = path.with_name(path.name + ".before-v1.35.69-repair")
        copy.write_bytes(path.read_bytes() + "".join(v.birth(n, x, f"Lostchild{n}") for n in (2, 3))
                         .replace("\n", "\r\n").encode("latin-1"))
        made = datetime(2026, 10, 11, 20, 6, 21).timestamp()       # the copy is made with its repair
        os.utime(copy, (made, made))
        log = v.log(layout.REPAIRS_LOGS, "Virtual Villagers 2 Repairs Log 1.txt",
                    "Repair 1\n  Date: 2026-10-11 20:06:21\n  Duplicate backfilled Arrived record removed: "
                    f"{path.relative_to(v.folder)} -- 1 villager(s)\n\n")
        # A backup of the save folder holds a copy of the Repairs log: never read as the save's own.
        kept = v.folder / "Backups" / "Backup 2026-10-12 09-00-00" / log.relative_to(v.folder)
        write(kept, log.read_bytes())
        return v

    def reconciled(self, v: trc.Village) -> tuple[list[tuple[str, str]], int]:
        """The file findings (questions and notes) and how many Repairs logs were read."""
        read: list[str] = []
        real = rc._repair_entries

        def counted(text: str):
            read.append(text)
            return real(text)

        with mock.patch.object(rc, "_repair_entries", counted):
            rec = self.finishes(lambda: rc.reconcile(v.folder, 2, 1))
        found = [("ask", f.text) for f in rec.questions if f.topic == "file"]
        found += [("note", f.text) for f in rec.notes if f.topic == "file"]
        return sorted(found), len(read)

    def twin(self) -> tuple[list[tuple[str, str]], int]:
        found, read = self.reconciled(self.village("Twin"))
        self.assertEqual(read, 1, "the twin reads its one Repairs log once")
        self.assertTrue(any(kind == "ask" and "1 record(s) may be lost" in text for kind, text in found), found)
        return found, read

    def check(self, v: trc.Village) -> None:
        backups = files(v.folder / "Backups")
        self.assertEqual(self.reconciled(v), self.twin(), "the same questions as the unlinked twin, each entry once")
        self.assertEqual(files(v.folder / "Backups"), backups)

    def test_vvfp_logs_a_junction_to_the_logs_counts_each_entry_once(self) -> None:
        v = self.village("Save")
        self.junction(v.folder / "VVFP Logs", v.folder / LOGS)
        self.check(v)

    def test_a_junction_back_to_the_logs_does_not_loop(self) -> None:
        v = self.village("Save")
        self.junction(v.folder / REPAIRS / "Again", v.folder / LOGS)
        self.check(v)

    def test_a_logs_root_linked_to_the_save_folder_does_not_read_the_backups(self) -> None:
        v = self.village("Save")
        self.junction(v.folder / "VVFP Logs", v.folder)
        self.check(v)


# ---------------------------------------------------------------------------------------------------------------
# 2. Restore A New Home Parents: the logs
# ---------------------------------------------------------------------------------------------------------------

BIRTHS_PATTERN = "Virtual Villagers 1 Births and Conceptions Log *.txt"


class ParentsRestoreLogs(LinkFolder):
    """test_vv1_parents_restore's village: Alba's parents come back from a copy the Births log agrees with."""

    def village(self) -> trestore.RestoreTests:
        case = trestore.RestoreTests("test_only_ever_adds")
        case.setUp()
        self.addCleanup(case.tearDown)               # after the junctions made later (cleanups run last first)
        return case

    def listed(self, folder: Path) -> list[str]:
        return [p.relative_to(folder).as_posix()
                for p in self.finishes(lambda: restore._log_files(folder, BIRTHS_PATTERN))]

    def twin(self) -> tuple[trestore.RestoreTests, list[str], list[str]]:
        case = self.village()
        lines = restore.plan(case.folder, trestore.SLOT).lines()
        self.assertTrue(any(line.startswith("Alba Bahati: parents restored") for line in lines), lines)
        self.assertTrue(any(line.startswith("Fatai Alosaka: parents restored") for line in lines), lines)
        return case, self.listed(case.folder), lines

    def test_a_junction_back_to_the_logs_does_not_loop(self) -> None:
        _, listed, lines = self.twin()
        case = self.village()
        self.junction(case.folder / LOGS / "Births and Conceptions" / "Again", case.folder / LOGS)
        self.assertEqual(self.listed(case.folder), listed, "each log once")
        self.assertEqual(self.finishes(lambda: restore.plan(case.folder, trestore.SLOT)).lines(), lines)

    def test_a_save_logs_folder_linked_to_the_logs_lists_each_log_once(self) -> None:
        _, listed, lines = self.twin()
        case = self.village()
        self.junction(case.folder / layout.save_root(2) / layout.SAVE_LOGS, case.folder / LOGS)
        self.junction(case.folder / "VVFP Logs", case.folder / LOGS)
        self.assertEqual(self.listed(case.folder), listed, "each log once")
        self.assertEqual(restore.plan(case.folder, trestore.SLOT).lines(), lines)

    def test_another_villages_logs_behind_a_junction_do_not_steer_the_parents(self) -> None:
        twin, _, lines = self.twin()
        trestore.restore.restore(twin.folder, trestore.SLOT, processes=trestore.Idle())
        case = self.village()
        other = case.root / "Other Village" / "Births and Conceptions"
        log = other / "Virtual Villagers 1 Births and Conceptions Log 1.txt"
        # A Birth record of that village's own Fatai: read as this one's, it would contradict the copy, and her
        # parents would not come back.
        write(log, (trestore.LOG_HEADER + "Birth 1\n  Child: Fatai Alosaka\n    Sex: Female\n    Head: 10\n"
                    "    Body: 11\n  Mother: Somebody Else\n    Head: 1\n    Body: 1\n  Father: Nobody Known\n"
                    "    Head: 2\n    Body: 2\n\n").encode("latin-1"))
        outside = files(other)
        self.junction(case.folder / LOGS / "Births and Conceptions" / "Other Village", other)
        self.assertEqual(restore.plan(case.folder, trestore.SLOT).lines(), lines)
        self.finishes(lambda: restore.restore(case.folder, trestore.SLOT, processes=trestore.Idle()))
        self.assertEqual(case.path.read_bytes(), twin.path.read_bytes(), "the parents the twin is given")
        self.assertEqual(files(other), outside, "nothing outside is written")


def rglob_log_files(folder: Path, pattern: str) -> list[Path]:
    """_log_files before #1048, as on main: rglob over the older layout's Logs folder and each save's own Logs
    folder -- never the retired "VVFP Logs"."""
    roots = [Path(folder) / layout.LOGS] + [Path(folder) / layout.save_root(s) / layout.SAVE_LOGS
                                             for s in layout.SLOTS]
    return [path for root in roots if root.is_dir() for path in sorted(root.rglob(pattern))]


def parents_by_villager(data: bytes) -> dict[str, tuple[str, str]]:
    """Each villager a parentage file names (its departed list too) -> (father, mother)."""
    t = restore.Table(bytearray(data[:restore.SIZE]), restore.departed_list(data))
    return {t.identity(i)[0]: t.names(i) for i in range(t.size()) if t.identity(i)}


def changed(before: bytes, after: bytes) -> dict[str, tuple]:
    """Each villager whose parents differ between two parentage files: (before, after), None where not named."""
    old, new = parents_by_villager(before), parents_by_villager(after)
    return {name: (old.get(name), new.get(name)) for name in sorted(set(old) | set(new))
            if old.get(name) != new.get(name)}


def with_parents(data: bytes, name: str, parents: bytes) -> bytes:
    """A parentage file's bytes with one villager's parents (looks bytes and the two names) replaced."""
    t = restore.Table(bytearray(data[:restore.SIZE]), restore.departed_list(data))
    [at] = [i for i in range(restore.COUNT) if t.identity(i) and t.identity(i)[0] == name]
    t.put_parents(at, parents)
    return t.to_bytes()


VVFP_BIRTHS = "VVFP Logs/Births and Conceptions/Virtual Villagers 1 Births and Conceptions Log 1.txt"
NO_PARENTS = bytes(4 + 2 * restore.NAME)


def birth(n: int, child: str, head: int, body: int, mother: str, father: str) -> str:
    return (f"Birth {n}\n  Child: {child}\n    Sex: Female\n    Head: {head}\n    Body: {body}\n  Skills:\n"
            f"    Farming 1\n  Mother: {mother}\n    Head: 1\n    Body: 1\n  Father: {father}\n    Head: 2\n"
            "    Body: 2\n  Born as: Single birth\n\n")


class ParentsRestoreVVFPLogs(unittest.TestCase):
    """#1048's one change of behavior on a save with no links: Restore A New Home Parents now also reads the retired
    "VVFP Logs" folder (the checker's log_roots), as Check Saves & Logs, the family tree and the renames already did.

    "VVFP Logs" is the patcher's first name for its logs folder, renamed to "Virtual Villagers Fun Patcher Logs".  The
    parentage exporter moves an older build's Births and Conceptions files out of it into the shared Logs folder,
    but never over a file of the same number there, so a file left behind holds records found nowhere else.

    Each case restores two identical saves, normal and unlinked (test_vv1_parents_restore's village), one with
    main's rglob _log_files and one with this branch's, and compares the parentage file written, byte for byte.
    Only a Births and Conceptions or Deaths log of A New Home in "VVFP Logs" can change it:

      IDENTICAL  (a) a copy of the Logs folder; (b) an empty folder, or only logs restore never reads (an older
                 build's "Parentage Log" stem included); (c) a Birth record found nowhere else that agrees with the
                 copy, or is another save's; (d) a conflicting Birth record while the copy agrees with the Logs;
                 (e) an exact older duplicate.
      DIFFERENT  (b) a Death record found nowhere else: a villager the file dropped comes back as departed;
                 (c) a Birth record found nowhere else that contradicts the copy: that villager is not restored
                 (a conflict); an Arrived record found nowhere else: that villager is not restored;
                 (d) a conflicting Birth record that agrees with the copy while the Logs disagree: that villager IS
                 restored, and no conflict is reported;
                 (e) a duplicate from before Number Duplicate Names: the parent's older, unnumbered name is
                 written, not the Births log's numbered one."""

    def village(self) -> tuple[Path, Path]:
        case = trestore.RestoreTests("test_only_ever_adds")
        case.setUp()
        self.addCleanup(case.tearDown)
        return case.folder, case.path

    @staticmethod
    def put(folder: Path, logs: dict[str, str | None]) -> None:
        """Each log (a relative path) written; None: only the folder made."""
        for relative, text in logs.items():
            target = folder / relative
            if text is None:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="latin-1")

    def written(self, make, logs: dict[str, str | None], walk) -> tuple[bytes, restore.Plan]:
        folder, path = make()
        self.put(folder, logs)
        with mock.patch.object(restore, "_log_files", walk):
            work = restore.restore(folder, trestore.SLOT, processes=trestore.Idle()).plan
        return path.read_bytes(), work

    def twins(self, logs: dict[str, str | None], make=None) -> tuple[tuple[bytes, restore.Plan], ...]:
        """(before #1048, with #1048): the file written and the plan."""
        make = make or self.village
        return self.written(make, logs, rglob_log_files), self.written(make, logs, restore._log_files)

    def identical(self, logs: dict[str, str | None], make=None) -> tuple[restore.Plan, restore.Plan]:
        (before, old), (after, new) = self.twins(logs, make)
        self.assertEqual(after, before, "the same parents table, byte for byte")
        self.assertEqual([(r.name, r.father, r.mother, r.departed) for r in new.restored],
                         [(r.name, r.father, r.mother, r.departed) for r in old.restored])
        return old, new

    # --- the walk itself ------------------------------------------------------------------------------------

    def test_the_vvfp_logs_births_log_is_read_now_and_was_not_before(self) -> None:
        folder, _ = self.village()
        self.put(folder, {VVFP_BIRTHS: trestore.LOG_HEADER})
        self.assertNotIn(folder / VVFP_BIRTHS, rglob_log_files(folder, BIRTHS_PATTERN))
        self.assertIn(folder / VVFP_BIRTHS, restore._log_files(folder, BIRTHS_PATTERN))

    # --- (a) a copy of the Logs: IDENTICAL ------------------------------------------------------------------

    def test_a_a_copy_of_the_logs_is_identical(self) -> None:
        def copied() -> tuple[Path, Path]:
            folder, path = self.village()
            shutil.copytree(folder / LOGS, folder / "VVFP Logs")
            return folder, path

        old, new = self.identical({}, copied)
        self.assertEqual(new.conflicts, old.conflicts)
        self.assertIn("Alba Bahati", [r.name for r in new.restored])

    # --- (b) no Births log there: IDENTICAL; a Deaths log there: DIFFERENT ----------------------------------

    def test_b_an_empty_vvfp_logs_is_identical(self) -> None:
        self.identical({"VVFP Logs": None})

    def test_b_logs_restore_never_reads_are_identical(self) -> None:
        contradicting = trestore.LOG_HEADER + birth(1, "Fatai Alosaka", 10, 11, "Somebody Else", "Nobody Known")
        self.identical({
            "VVFP Logs/Tribe History/Village History.txt": trestore.LOG_HEADER + "Population: 5\n\n",
            "VVFP Logs/Village Statistics/Virtual Villagers 1 Village Statistics 1.txt":
                trestore.LOG_HEADER + "Day 1\n  Population: 5\n\n",
            "VVFP Logs/Tribe Population/Virtual Villagers 1 Tribe Population 1.txt": trestore.LOG_HEADER + "5\n",
            # An older build's file name ("Parentage Log"): no build of restore reads it, so even a Birth record
            # that contradicts the copy changes nothing.
            "VVFP Logs/Tribe Parental Records/Virtual Villagers 1 Parentage Log 1.txt": contradicting,
        })

    def test_b_a_death_record_found_nowhere_else_differs(self) -> None:
        # No build wrote a Deaths log into "VVFP Logs" (it was renamed before there was one); a player's copy can.
        # "Al", an older name the file dropped, has no Death record in the Logs, so is never brought back -- until
        # one is read here: then the copy's parents come back for "Al" as a departed villager.
        (before, old), (after, new) = self.twins({
            "VVFP Logs/Deaths and Disappearances/Virtual Villagers 1 Deaths Log 1.txt":
                trestore.LOG_HEADER + "Death 1\n  Name: Al\n  Age at death: 1600\n\n"})
        self.assertNotEqual(after, before)
        self.assertEqual(changed(before, after), {"Al": (None, ("Bram", "Cora"))})
        self.assertEqual([r.name for r in new.restored if r.name not in {o.name for o in old.restored}], ["Al"])
        self.assertTrue(next(r for r in new.restored if r.name == "Al").departed)

    # --- (c) a Birth record found nowhere else -------------------------------------------------------------

    def test_c_a_birth_record_that_agrees_with_the_copy_is_identical(self) -> None:
        self.identical({VVFP_BIRTHS: trestore.LOG_HEADER
                        + birth(1, "Fatai Alosaka", 10, 11, "Hawa Bahati", "Ponui Alosaka")})

    def test_c_another_saves_birth_record_is_identical(self) -> None:
        self.identical({VVFP_BIRTHS: "Village: Other Tribe (Save 2)\n"
                        + birth(1, "Fatai Alosaka", 10, 11, "Somebody Else", "Nobody Known")})

    def test_c_a_birth_record_that_contradicts_the_copy_differs(self) -> None:
        # Before: Fatai's parents came back from the copy.  Now: her own Birth record says otherwise, so they are
        # not given back and the player is told (the module's rule for a Birth record in the Logs).
        (before, old), (after, new) = self.twins({VVFP_BIRTHS: trestore.LOG_HEADER
                                                  + birth(1, "Fatai Alosaka", 10, 11, "Somebody Else", "Nobody Known")})
        self.assertEqual(changed(before, after), {"Fatai Alosaka": (("Ponui Alosaka", "Hawa Bahati"), ("", ""))})
        self.assertEqual(after, with_parents(before, "Fatai Alosaka", NO_PARENTS), "nothing else differs")
        self.assertFalse(any("Fatai Alosaka" in c for c in old.conflicts))
        self.assertTrue(any(c.startswith("Fatai Alosaka -- the copy says father Ponui Alosaka, mother Hawa Bahati; "
                                         "the Births log says father Nobody Known, mother Somebody Else")
                            for c in new.conflicts), new.conflicts)

    def test_c_an_arrived_record_found_nowhere_else_differs(self) -> None:
        # An arrival has no parents (the owner's rule): before, Fatai's came back from the copy; now they do not,
        # and nothing is reported.
        (before, old), (after, new) = self.twins({VVFP_BIRTHS: trestore.LOG_HEADER
                                                  + "Arrived 1\n  Name: Fatai Alosaka\n  How: The Bachelors\n\n"})
        self.assertEqual(after, with_parents(before, "Fatai Alosaka", NO_PARENTS))
        self.assertIn("Fatai Alosaka", [r.name for r in old.restored])
        self.assertNotIn("Fatai Alosaka", [r.name for r in new.restored])
        self.assertEqual(new.conflicts, old.conflicts)

    # --- (d) a conflicting Birth record for the same villager ----------------------------------------------

    def test_d_a_conflicting_record_while_the_copy_agrees_with_the_logs_is_identical(self) -> None:
        # Alba: the Logs and the copy say Bram and Cora, "VVFP Logs" another pair; restored either way.  Cleo: the
        # Logs say Dax and Eda, the copy Bram and Cora, "VVFP Logs" a third pair; a conflict either way -- only the
        # report now lists both Birth records.
        old, new = self.identical({VVFP_BIRTHS: trestore.LOG_HEADER
                                   + birth(1, "Alba Bahati", 4, 5, "Somebody Else", "Nobody Known")
                                   + birth(2, "Cleo Bahati", 6, 7, "Old Mother", "Old Father")})
        self.assertEqual([c.split(" -- ")[0] for c in new.conflicts], [c.split(" -- ")[0] for c in old.conflicts])
        self.assertIn("father Old Father, mother Old Mother", next(c for c in new.conflicts if "Cleo" in c))

    def test_d_a_conflicting_record_that_agrees_with_the_copy_differs(self) -> None:
        # Cleo: the Logs say Dax and Eda, the copy Bram and Cora.  Before: a conflict, nothing guessed.  With a
        # Birth record in "VVFP Logs" that says Bram and Cora, the copy agrees with one of her Birth records, so her
        # parents are written from it -- and the conflict between her two Birth records is not reported.
        paths: list[Path] = []

        def village() -> tuple[Path, Path]:
            made = self.village()
            paths.append(made[1])
            return made

        (before, old), (after, new) = self.twins({VVFP_BIRTHS: trestore.LOG_HEADER
                                                  + birth(1, "Cleo Bahati", 6, 7, "Cora Bahati", "Bram Bahati")},
                                                 village)
        self.assertEqual(changed(before, after), {"Cleo Bahati": (("", ""), ("Bram Bahati", "Cora Bahati"))})
        copy = paths[-1].with_name(paths[-1].name + ".before-v1.35.58-repair")      # the fixture's older copy
        self.assertEqual(after, with_parents(before, "Cleo Bahati", restore.read_table(copy, 1, False).parents(2)),
                         "nothing else differs")
        self.assertTrue(any("Cleo Bahati" in c for c in old.conflicts))
        self.assertFalse(any("Cleo Bahati" in c for c in new.conflicts))

    # --- (e) an older duplicate ----------------------------------------------------------------------------

    def test_e_an_exact_older_duplicate_is_identical(self) -> None:
        self.identical({VVFP_BIRTHS: trestore.LOG_HEADER
                        + birth(1, "Alba Bahati", 4, 5, "Cora Bahati", "Bram Bahati")})

    def test_e_a_duplicate_from_before_numbering_differs(self) -> None:
        # The owner's Awanatas (test_vv1_parents_restore NumberedSinceTheCopy): the copy and an older record say
        # "Lisha Akikai", the Logs "Lisha Akikai I".  Before: given back as "Lisha Akikai I".  Now the copy's name is
        # one of the Births logs' own, so it is written as the copy has it.  (The renames edit "VVFP Logs" too, so
        # such a record is left only where they could not reach it.)
        def numbered() -> tuple[Path, Path]:
            case = trestore.NumberedSinceTheCopy("test_given_back_under_the_births_logs_name")
            self.addCleanup(case.doCleanups)
            return case.build([(k, name, 2, 20 + k, 4 + k, 5 + k, 0, None, None, None)
                               for k, name in enumerate(trestore.AWANATA)])

        older = "".join(birth(k + 1, name, 4 + k, 5 + k, "Lisha Akikai", "Tadao Awanata")
                        for k, name in enumerate(trestore.AWANATA))
        (before, _), (after, _) = self.twins({VVFP_BIRTHS: trestore.LOG_HEADER + older}, numbered)
        self.assertEqual(changed(before, after),
                         {name: (("Tadao Awanata", "Lisha Akikai I"), ("Tadao Awanata", "Lisha Akikai"))
                          for name in trestore.AWANATA})


# ---------------------------------------------------------------------------------------------------------------
# 3. The second faction: the backups' copies
# ---------------------------------------------------------------------------------------------------------------

class SecondFactionCandidates(LinkFolder):
    BASE = "Virtual Villagers - The Secret City"

    def save_folder(self, name: str) -> Path:
        folder = self.tmp / name / "Virtual Villagers - The Secret City - Modded"
        write(folder / f"{self.BASE}1.ldw", b"slot one")
        write(folder / "Backups" / "Backup 2026-10-25 21-58-47" / f"{self.BASE}1.ldw", b"backed up")
        return folder

    def candidates(self, folder: Path) -> list[tuple[str, str]]:
        return [(c.relative_to(folder).as_posix(), f.relative_to(folder).as_posix())
                for c, f in faction._candidates(folder, 1, self.BASE)]

    def test_a_linked_folder_in_backups_is_not_a_candidate(self) -> None:
        twin = self.candidates(self.save_folder("Twin"))
        self.assertEqual(len(twin), 2, twin)
        folder = self.save_folder("Save")
        outside = self.tmp / "Outside"
        write(outside / f"{self.BASE}1.ldw", b"another village")
        self.junction(folder / "Backups" / "Backup 2026-10-26 10-00-00", outside)
        self.assertEqual(self.candidates(folder), twin, "only the save folder's copy and its real backup's")


# ---------------------------------------------------------------------------------------------------------------
# 4. An interrupted save copy's leftovers
# ---------------------------------------------------------------------------------------------------------------

class InterruptedSaveCopyLinks(LinkFolder):
    SAVE = "Virtual Villagers - The Secret City1.ldw"

    def test_a_junction_named_like_a_copy_backup_is_not_moved_through(self) -> None:
        destination = self.tmp / "LDW" / "Virtual Villagers - The Secret City - Modded 256"
        new = write(destination / self.SAVE, b"the copied save")
        # A folder outside, holding a journal and "an original" as an uncommitted swap leaves them.
        outside = self.tmp / "Outside"
        original = write(outside / self.SAVE, b"a save that is not this one's")
        journal = {"originals": {self.SAVE: [original.stat().st_size, vfp.sha256(original)]},
                   "new": {self.SAVE: [new.stat().st_size, vfp.sha256(new)]}, "committed": False}
        write(outside / vfp.SAVE_COPY_JOURNAL, json.dumps(journal).encode("utf-8"))
        staged = write(self.tmp / "Staged" / self.SAVE, b"staged elsewhere").parent
        before = (files(outside), files(staged))
        backup_name, stage_name = vfp._save_copy_names(destination, "0" * 32)[1], \
            vfp._save_copy_names(destination, "1" * 32)[0]
        self.junction(backup_name, outside)
        self.junction(stage_name, staged)
        warnings = self.finishes(lambda: vfp._recover_interrupted_save_copies(destination))
        self.assertEqual(warnings, [])
        self.assertEqual((files(outside), files(staged)), before, "the junctions' folders are byte-identical")
        self.assertEqual(new.read_bytes(), b"the copied save", "the save in place is not swapped")
        self.assertTrue(os.path.lexists(backup_name) and os.path.lexists(stage_name))


# ---------------------------------------------------------------------------------------------------------------
# 5. Re-patching: the player's files carried over into the staging copy
# ---------------------------------------------------------------------------------------------------------------

class CarryOverPlayerFiles(LinkFolder):
    PATCHER = patcher_files.PATCHER_FILES_FOLDER
    OWNED = f"{PATCHER}/Owned Companion.dll"

    def game_folder(self, name: str) -> Path:
        """A patched game folder: the player's files (one past MAX_PATH), a companion the patcher owns, the
        collection's older folder and Player Events' files, and a file the new staging copy already has."""
        folder = self.tmp / name / "Game - Modded"
        write(folder / "Game.exe", b"old exe")
        write(folder / "My Notes.txt", b"notes")
        write(folder / self.PATCHER / "VVFP Save Folder.txt", b"C:\\Saves\n")
        write(folder / self.OWNED, b"old companion")
        write(folder / self.PATCHER / patcher_files.LEGACY_COLLECTION_FOLDER / "manifest.txt", b"old manifest")
        write(folder / self.PATCHER / patcher_files.LEGACY_COLLECTION_FOLDER / "mine.txt", b"player's")
        write(folder / self.PATCHER / "Events" / "pl_mine.lst", b"player events")
        deep = folder / "Mods" / ("d" * 120) / ("e" * 120) / "deep.txt"
        lp.makedirs(deep.parent)
        lp.extended(deep).write_bytes(b"deep")
        return folder

    def staging(self, name: str) -> Path:
        staging = self.tmp / name / "Staging"
        write(staging / "Game.exe", b"new exe")
        return staging

    def carried(self, folder: Path, staging: Path) -> dict[str, bytes]:
        owned = {self.OWNED.casefold()}
        self.finishes(lambda: vfp._carry_over_player_files(folder, staging, owned))
        return files(staging)

    @staticmethod
    def rglob_copy(output_folder: Path, staging_folder: Path, owned: set[str]) -> None:
        """apply_patch's copy before it walked with vv_long_paths.walk: rglob over the folder's long path."""
        long_output = patcher_files.long_path(output_folder)
        for prior in long_output.rglob("*"):
            if not prior.is_file():
                continue
            relative = prior.relative_to(long_output)
            if relative.as_posix().casefold() in owned:
                continue
            if vfp._legacy_collection_relative(relative) and vfp._LEGACY_COLLECTION_FILE.match(relative.name):
                continue
            if vfp._player_events_relative(relative):
                continue
            target = patcher_files.long_path(staging_folder) / relative
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(prior, target)

    def test_a_folder_with_no_links_is_carried_over_as_before(self) -> None:
        carried = self.carried(self.game_folder("Now"), self.staging("Now"))
        before = self.staging("Before")
        self.rglob_copy(self.game_folder("Before"), before, {self.OWNED.casefold()})
        self.assertEqual(carried, files(before), "exactly the copy the rglob walk made")
        self.assertEqual(carried["Game.exe"], b"new exe", "never over the staging copy's own file")
        self.assertIn("My Notes.txt", carried)
        self.assertTrue(any(name.endswith("/deep.txt") for name in carried), "a file past MAX_PATH is carried")
        self.assertNotIn(self.OWNED, carried)
        self.assertNotIn(f"{self.PATCHER}/{patcher_files.LEGACY_COLLECTION_FOLDER}/manifest.txt", carried)
        self.assertIn(f"{self.PATCHER}/{patcher_files.LEGACY_COLLECTION_FOLDER}/mine.txt", carried)

    def test_never_through_a_junction(self) -> None:
        twin = self.carried(self.game_folder("Twin"), self.staging("Twin"))
        folder = self.game_folder("Linked")
        outside = write(self.tmp / "Outside" / "secret.txt", b"not the player's game").parent
        before = files(outside)
        self.junction(folder / "Linked Folder", outside)
        self.junction(folder / "Mods" / "Again", folder)
        self.assertEqual(self.carried(folder, self.staging("Linked")), twin,
                         "only the folder's own files, each once")
        self.assertEqual(files(outside), before)


if __name__ == "__main__":
    unittest.main()
