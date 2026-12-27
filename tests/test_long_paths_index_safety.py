"""A backup's Long Paths index names only places inside the save folder (src/vv_save_backup.py long_places).

Each line of "Long Paths (Fun Patcher)\\Long Paths Index.txt" is "<stored name>\\t<place in the save folder>",
and a restore writes the stored file to that place.  A damaged or hand-edited line whose place is not one
copy_save_folder writes -- one that climbs out of the save folder, is absolute, rooted, on a drive or a share,
or is in the patcher's own Backups or Long Paths folder -- is passed by: never restored, never written, while
the index's other lines restore as before.  And whatever a place says, the restore refuses, before anything is
written, a file that would land outside the save folder (a junction on its way, say).

Everything runs in a temporary folder; no real save folder is read or written."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path, PureWindowsPath
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_long_paths as lp  # noqa: E402
import vv_save_backup as backup  # noqa: E402
from test_long_paths import MaxPath  # noqa: E402

WINDOWS = os.name == "nt"
NOW = datetime(2026, 12, 13, 9, 0, 0)

# Places no index line may name, whatever it is stored as.
FORGED = (
    "..\\..\\outside.txt",
    "../outside.txt",
    "Save Data\\..\\..\\outside.txt",
    "C:\\x",
    "C:x",
    "\\x",
    "/x",
    "\\\\server\\share\\x",
    "//server/share/x",
    "",
    "Backups\\x",
    "backups\\x",
    "BACKUPS/x",
    "Backups.\\x",
    "Backups \\x",
    "Long Paths (Fun Patcher)\\x",
    "long paths (fun patcher)\\x",
    "LONG PATHS (FUN PATCHER)/x",
    "x.txt:stream",
    "x\0.txt",
    "Save Data\\x.txt.",
    "Save Data\\x.txt ",
    ".\\x",
    "Save Data\\\\x",
)


class FakeProcesses:
    """No game running."""

    def find(self, exe_name):
        return []


class OwnPlace(unittest.TestCase):
    def test_every_forged_place_is_refused(self) -> None:
        for place in FORGED:
            with self.subTest(place=place):
                self.assertIsNone(backup._own_place(place))

    def test_a_place_in_the_save_folder_is_kept(self) -> None:
        for place, expected in (
            ("Save 1.ldw", Path("Save 1.ldw")),
            ("Virtual Villagers Fun Patcher Data\\Copies Made Before Repairs\\a.dat.before-repair",
             Path("Virtual Villagers Fun Patcher Data", "Copies Made Before Repairs", "a.dat.before-repair")),
            ("Logs/Save 1/x.txt", Path("Logs", "Save 1", "x.txt")),
            ("Backups Index\\x", Path("Backups Index", "x")),     # only the folders themselves are refused
            ("Old Backups\\x", Path("Old Backups", "x")),
        ):
            with self.subTest(place=place):
                self.assertEqual(backup._own_place(place), expected)

    def test_a_stored_name_is_one_plain_name(self) -> None:
        self.assertTrue(backup._stored_name("1 Births and Conceptions Log 1.txt"))
        for stored in ("", ".", "..", "..\\x", "a/b", "D:x", "x:stream", "x\0"):
            with self.subTest(stored=stored):
                self.assertFalse(backup._stored_name(stored))


@unittest.skipUnless(WINDOWS, "Windows paths")
class ForgedIndex(unittest.TestCase):
    """A save folder with one file deep enough to be kept in its backup's Long Paths folder, and a backup whose
    index has every forged line added beside the genuine one."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: lp.rmtree(self.tmp) if lp.exists(self.tmp) else None)
        self.ldw = self.tmp / "Documents" / "LDW"
        self.folder = self.ldw / "Some Game - Modded"     # no game's name: nothing to pause
        self.short = self.put(self.folder / "Save 1.ldw", b"the short save")
        parts = ["Save Data"]
        while len(str(self.folder.joinpath(*parts, "long file.txt"))) <= 270:
            parts.append("deep " + "d" * 95)
        self.relative = Path(*parts, "long file.txt")
        self.long = self.put(self.folder / self.relative, b"the long file")
        self.assertGreater(len(str(self.long)), 260)
        with MaxPath():
            self.made = backup.copy_save_folder(self.folder, NOW).backup_folder
        self.index = self.made / backup.LONG_PATHS / backup.LONG_PATHS_INDEX
        self.genuine = lp.read_bytes(self.index).decode("utf-8")
        self.assertIn(f"\t{self.relative}", self.genuine, "the long file is in the Long Paths folder")

    @staticmethod
    def put(path: Path, data: bytes) -> Path:
        lp.makedirs(path.parent)
        lp.extended(path).write_bytes(data)
        return path

    def forge(self, places) -> None:
        """Add a line for each place, each stored as its own file in the Long Paths folder."""
        lines = []
        for number, place in enumerate(places, start=90):
            stored = f"{number} forged"
            self.put(self.made / backup.LONG_PATHS / stored, f"forged {number}".encode())
            lines.append(f"{stored}\t{place}\r\n")
        lp.extended(self.index).write_bytes((self.genuine + "".join(lines)).encode("utf-8"))

    def written_places(self) -> list[str]:
        """The forged places a restore could write inside the temporary folder: every one but those on a drive
        or a share of their own (written there were the check ever undone), and the absolute and rooted forms
        of a place outside the save folder in the temporary folder."""
        return [place for place in FORGED if not PureWindowsPath(place).anchor] + self.outside_places()

    def outside_places(self) -> list[str]:
        """The absolute and rooted forms of a place outside the save folder, inside the temporary folder."""
        outside = self.tmp / "outside.txt"
        return [str(outside), str(outside)[2:], str(outside).replace("\\", "/")]

    def everything_else(self) -> dict[str, bytes]:
        """Every file under the temporary folder outside the save folder."""
        return {str(p): lp.read_bytes(p) for p in lp.walk(self.tmp)
                if not p.is_relative_to(self.folder)}

    def forged_files(self) -> list[Path]:
        """Any file a forged line could have put anywhere: named like a forged place, outside the backup's
        Long Paths folder."""
        names = {"outside.txt", "x", "x.txt"}
        return [p for p in lp.walk(self.tmp) if p.name.casefold() in names]

    def test_only_the_genuine_line_is_read(self) -> None:
        self.forge(FORGED + tuple(self.outside_places()))
        self.assertEqual(backup.long_places(self.made),
                         {self.relative: self.made / backup.LONG_PATHS / "1 long file.txt"})
        contents = backup.backup_contents(self.made)
        self.assertEqual(set(contents), {Path("Save 1.ldw"), self.relative})

    def test_a_restore_writes_nothing_a_forged_line_names(self) -> None:
        self.forge(self.written_places())
        elsewhere = self.everything_else()
        lp.extended(self.long).write_bytes(b"changed since")
        lp.extended(self.short).write_bytes(b"changed too")
        with MaxPath():
            result = backup.restore_backup(self.folder, self.made, None, FakeProcesses(), NOW + timedelta(minutes=1))
        # The genuine long file and the short save are restored...
        self.assertEqual(set(result.plan.replace), {Path("Save 1.ldw"), self.relative})
        self.assertEqual(result.plan.add, [])
        self.assertEqual(lp.read_bytes(self.long), b"the long file")
        self.assertEqual(lp.read_bytes(self.short), b"the short save")
        # ...and nothing a forged line names was written, in the save folder or outside it.
        self.assertEqual(self.forged_files(), [])
        self.assertFalse(lp.exists(self.folder / backup.LONG_PATHS))
        after = self.everything_else()
        new = set(after) - set(elsewhere)
        self.assertEqual({k: v for k, v in after.items() if k in elsewhere}, elsewhere, "nothing outside changed")
        self.assertEqual(new, set(), "nothing new outside the save folder")
        made_now = {p.relative_to(self.folder) for p in lp.walk(self.folder)
                    if not p.relative_to(self.folder).parts[0] == backup.BACKUPS_FOLDER}
        self.assertEqual(made_now, {Path("Save 1.ldw"), self.relative})

    def test_a_normal_long_path_still_restores(self) -> None:
        lp.unlink(self.long)
        with MaxPath():
            result = backup.restore_backup(self.folder, self.made, None, FakeProcesses(), NOW + timedelta(minutes=1))
        self.assertEqual(result.plan.add, [self.relative])
        self.assertEqual(lp.read_bytes(self.long), b"the long file")

    def test_the_containment_check_holds_without_the_place_check(self) -> None:
        """Were a forged place let through, the restore still refuses it before anything is written."""
        for place in ("..\\..\\outside.txt", "Backups\\x", self.outside_places()[0]):
            with self.subTest(place=place):
                self.forge([place])
                before = {str(p): lp.read_bytes(p) for p in lp.walk(self.tmp)}
                with mock.patch.object(backup, "_own_place", lambda text: Path(text) if text else None):
                    self.assertIn(Path(place), backup.long_places(self.made), "the place check is bypassed")
                    with self.assertRaises(backup.RestoreRefused):
                        backup.restore_backup(self.folder, self.made, None, FakeProcesses(),
                                              NOW + timedelta(minutes=1))
                self.assertEqual({str(p): lp.read_bytes(p) for p in lp.walk(self.tmp)}, before,
                                 "nothing was written, not even the before-restore backup")

    def test_a_junction_on_the_way_out_is_refused(self) -> None:
        """A place that looks like one in the save folder but runs through a junction to elsewhere."""
        import _winapi
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        link = self.folder / "linked"
        _winapi.CreateJunction(str(elsewhere), str(link))
        self.addCleanup(lambda: os.rmdir(link) if os.path.lexists(link) else None)
        self.forge(["linked\\x.txt"])
        self.assertIn(Path("linked", "x.txt"), backup.long_places(self.made), "a place the index may name")
        before = {str(p): lp.read_bytes(p) for p in lp.walk(self.tmp)}
        with self.assertRaises(backup.RestoreRefused):
            backup.restore_backup(self.folder, self.made, None, FakeProcesses(), NOW + timedelta(minutes=1))
        self.assertFalse((elsewhere / "x.txt").exists())
        self.assertEqual({str(p): lp.read_bytes(p) for p in lp.walk(self.tmp)}, before)

    def test_a_stored_name_on_a_drive_or_in_a_stream_is_refused(self) -> None:
        """The stored half too: "D:name" names a file in a drive's current folder, never in the Long Paths
        folder (a backup's game speed would rewrite it where it is)."""
        self.put(self.made / backup.LONG_PATHS / "1 long file.txt:stream", b"a stream")
        lines = [f"{str(self.made)[:2]}1 long file.txt\tSave 2.ldw", "1 long file.txt:stream\tSave 3.ldw",
                 "..\tSave 4.ldw", f"..\\{self.made.name}\\Save 1.ldw\tSave 5.ldw"]
        lp.extended(self.index).write_bytes((self.genuine + "\r\n".join(lines) + "\r\n").encode("utf-8"))
        self.assertEqual(set(backup.long_places(self.made)), {self.relative})


if __name__ == "__main__":
    unittest.main()
