"""Links in the save's logs, which Last Names and Rename Tribe edit in place (src/vv_last_names.py,
src/vv_tribe_rename.py, and the checker's log_files that Last Names renames in).

Path.rglob and Path.iterdir go through a Windows junction, so a log edit could reach files outside the save
folder, and a junction to its own parent would loop.  Every walk that feeds those edits must neither enter nor
loop through a junction or symbolic link, and must never edit a file that is itself one; the logs that are
really in the save folder are edited exactly as before (each run is compared with the same run in a twin
folder with no links).

The junctions are real (mklink /J, which needs no administrator rights); a test skips when one cannot be made.
Each is removed by itself (os.rmdir on the link) before its temporary folder is.  Nothing here reads or writes the
real Documents.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import test_tribe_rename as tr  # noqa: E402
import vv_last_names as ln  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_tribe_rename as rename  # noqa: E402
from test_junction_safe_links import LinkFolder, write  # noqa: E402
from test_last_names_rename import LOGS, TABLE, NoGame, entry  # noqa: E402

NOW = datetime(2026, 12, 14, 9, 0, 0)
OLD_TRIBE = "Kalahuna Tribe 1"


def crlf(text: str) -> bytes:
    return text.replace("\n", "\r\n").encode("ascii")


def files(folder: Path) -> dict[str, bytes]:
    """Every file in ``folder`` but its backups, never through a link."""
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in lp.walk(folder)
            if "Backups" not in path.relative_to(folder).parts}


class LastNamesLogs(LinkFolder):
    """Give villagers last names: the logs (checker.log_files) and the Repairs logs."""

    def make_save(self, folder: Path) -> Path:
        people = [entry("Ago", 0, 1, 5, 6), entry("Aipi", 1, 50, 7, 8, expecting=("Ago", 5, 6))]
        write(folder / "Virtual Villagers - The Secret City1.ldw",
              bytes(bytearray(b"ldwg" + bytes(TABLE - 4)) + b"".join(people) + bytes(64)))
        logs = folder / LOGS
        write(logs / "Tribe History" / "Village History 1.txt",
              crlf("=== Virtual Villagers 3 -- 2026-10-01 ===\nVillage: Tribe (Save 1)\n"
                   "Villager 1\n  Name: Ago\n  Head: 5\n  Body: 6\n\n"
                   "Villager 2\n  Name: Aipi\n  Head: 7\n  Body: 8\n\n"))
        write(logs / "Births and Conceptions" / "Virtual Villagers 3 Births and Conceptions Log 1.txt",
              crlf("Village: Tribe (Save 1)\nConception 1\n  Mother: Aipi\n    Head: 7\n    Body: 8\n"
                   "  Father: Ago\n    Head: 5\n    Body: 6\n\n"))
        write(logs / "Repairs" / "Virtual Villagers 3 Repairs Log 1.txt",
              crlf("Village: Tribe (Save 1)\nPregnancy: Aipi -- father Ago (was unknown)\n"))
        return folder

    def chosen(self, folder: Path) -> dict[tuple, str]:
        people = {v.name: v for v in ln.living(folder, 3, 1)}
        return {people["Ago"].identity: "Akikai", people["Aipi"].identity: "Wikimak"}

    def outside_logs(self) -> Path:
        """Logs outside the save folder, naming the same village: no rename may reach them."""
        outside = self.tmp / "Outside"
        write(outside / "Births and Conceptions" / "Virtual Villagers 3 Births and Conceptions Log 1.txt",
              crlf("Village: Tribe (Save 1)\nConception 1\n  Mother: Aipi\n    Head: 7\n    Body: 8\n"
                   "  Father: Ago\n    Head: 5\n    Body: 6\n\n"))
        write(outside / "Repairs Made" / "Virtual Villagers 3 Repairs Log 1.txt",
              crlf("Village: Tribe (Save 1)\nPregnancy: Aipi -- father Ago (was unknown)\n"))
        return outside

    def twin(self) -> dict[str, bytes]:
        """The same rename in a folder with no links: what the save's logs must become."""
        folder = self.make_save(self.tmp / "Twin")
        ln.give_last_names(folder, 3, 1, self.chosen(folder), NoGame(), NOW)
        return files(folder / LOGS)

    def test_a_junction_out_of_the_logs_is_not_entered(self) -> None:
        folder = self.make_save(self.tmp / "Save")
        outside = self.outside_logs()
        self.junction(folder / LOGS / "Save 1", outside)                          # a folder of logs
        self.junction(folder / LOGS / "Repairs Made", outside / "Repairs Made")   # the Repairs log's own folder
        checker = tools.load_checker()
        linked = (folder / LOGS / "Save 1", folder / LOGS / "Repairs Made")
        self.assertFalse([p for p in checker.log_files(folder) if p.is_relative_to(linked[0])], "the logs list no link")
        before = files(outside)
        result = self.finishes(lambda: ln.give_last_names(folder, 3, 1, self.chosen(folder), NoGame(), NOW))
        self.assertEqual(files(outside), before, "nothing outside the save folder is touched")
        self.assertFalse([p for p in result.files if p.is_relative_to(linked[0]) or p.is_relative_to(linked[1])],
                         result.files)
        self.assertEqual(files(folder / LOGS), self.twin(), "the save's own logs are renamed exactly as before")

    def test_the_logs_are_still_renamed(self) -> None:
        after = self.twin()
        self.assertIn(b"  Father: Ago Akikai\r\n",
                      after["Births and Conceptions/Virtual Villagers 3 Births and Conceptions Log 1.txt"])
        self.assertEqual(after["Repairs/Virtual Villagers 3 Repairs Log 1.txt"],
                         crlf("Village: Tribe (Save 1)\nPregnancy: Aipi Wikimak -- father Ago Akikai (was unknown)\n"))

    def test_a_junction_loop_does_not_hang(self) -> None:
        folder = self.make_save(self.tmp / "Save")
        self.junction(folder / LOGS / "Births and Conceptions" / "loop", folder / LOGS)
        self.junction(folder / LOGS / "Repairs" / "loop", folder)
        checker = tools.load_checker()
        found = self.finishes(lambda: checker.log_files(folder))
        self.assertFalse([p for p in found if "loop" in p.parts], found)
        self.finishes(lambda: ln.give_last_names(folder, 3, 1, self.chosen(folder), NoGame(), NOW))
        self.assertEqual(files(folder / LOGS), self.twin())


class RenameTribeLogs(LinkFolder):
    """Rename Tribe: the note it adds to each of the village's logs (vv_tribe_rename._village_logs)."""

    def setUp(self) -> None:
        super().setUp()
        self.documents = self.tmp / "Documents"

    def make(self, suffix: str) -> tuple[rename.GameSaves, Path]:
        game, folder = tr.SaveFolderTest.make_folder(self, "huttest", 1, suffix)
        tr.LogTests.make_logs(self, folder, 1, OLD_TRIBE)
        return game, folder

    def twin(self) -> dict[str, bytes]:
        game, folder = self.make("Twin")
        rename.rename_tribe(game, folder, 1, "New Name", tr.FakeProcesses(), NOW)
        return files(folder)

    def outside_logs(self) -> Path:
        """Logs outside the save folder, naming the same village: no note may be added to them."""
        outside = self.tmp / "Outside"
        header = f"Village: {OLD_TRIBE} (Save 1)\n"
        tr.write_log(outside / "Births and Conceptions" / "Virtual Villagers 1 Births and Conceptions Log 7.txt",
                     header + "Conception 1\n\n")
        tr.write_log(outside / "Deaths" / "Virtual Villagers 1 Deaths Log 7.txt", header + "Death 1\n  Name: C\n\n")
        tr.write_log(outside / "Village Statistics" / "Village Statistics v2 - Save 1.txt",
                     "Virtual Villagers\nVillage Statistics\n" + header + "\nFood Gathered: 1\n")
        tr.write_log(outside / "Tribe History" / "Village History 9.txt",
                     "=== Virtual Villagers -- 2026-09-26 14:30:48 ===\n" + header + "\nVillager 1\n\n")
        return outside

    def test_a_junction_out_of_the_logs_is_not_entered(self) -> None:
        game, folder = self.make("Modded")
        outside = self.outside_logs()
        # A folder of the slot's logs, and one record folder, each a junction to the logs outside.
        self.junction(folder / rename.LOGS_FOLDER / "Save 1", outside)
        self.junction(folder / rename.LEGACY_LOGS_FOLDER / "Births and Conceptions", outside / "Births and Conceptions")
        found = [t.path for t in rename._village_logs(game, folder, 1)]
        self.assertFalse([p for p in found if "Save 1" in p.parts
                          or ("Births and Conceptions" in p.parts and rename.LEGACY_LOGS_FOLDER in p.parts)], found)
        before = files(outside)
        result = self.finishes(lambda: rename.rename_tribe(game, folder, 1, "New Name", tr.FakeProcesses(), NOW))
        self.assertEqual(files(outside), before, "nothing outside the save folder is touched")
        self.assertEqual(len(result.notes), 8, result.notes)
        self.assertEqual(files(folder), self.twin(), "the save's own logs get their notes exactly as before")

    def test_the_logs_still_get_their_notes(self) -> None:
        after = self.twin()
        births = next(data for name, data in after.items()
                      if name.endswith("Births and Conceptions/Virtual Villagers 1 Births and Conceptions Log 1.txt"))
        self.assertTrue(births.endswith(b"Tribe renamed from Kalahuna Tribe 1 to New Name on 2026-12-14\r\n\r\n"))

    def test_a_junction_loop_does_not_hang(self) -> None:
        game, folder = self.make("Modded")
        logs = folder / rename.LOGS_FOLDER
        self.junction(logs / "Deaths" / "loop", logs)
        self.junction(logs / "Save 1", logs)
        found = self.finishes(lambda: rename._village_logs(game, folder, 1))
        self.assertFalse([t.path for t in found if "loop" in t.path.parts or "Save 1" in t.path.parts])
        self.finishes(lambda: rename.rename_tribe(game, folder, 1, "New Name", tr.FakeProcesses(), NOW))


if __name__ == "__main__":
    import unittest
    unittest.main()
