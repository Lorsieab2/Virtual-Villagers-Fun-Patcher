"""Check Saves & Logs' log listing (the checker's log_files) stays fast with 1,000 logs, with the same answers.

The link-safe listing (#1042-#1049) resolved every log's real path (os.path.realpath, a file open each) to list each
log once, and every log root's about 30 times to check it against the save folder and its save content: with 1,000
logs log_files took about three times as long.  Now each folder is resolved once (vv_long_paths.unique_by_real
`walked`, holds `keys`): a file `walk` listed is never a link, so it really is where its folder really is.

The answers are unchanged: the same keys as resolving each file, through a junctioned root, past 260 characters, and
for a path that cannot be resolved.  The speed is checked as a count of path resolutions (exact, never flaky) and,
generously, as a time against the same listing without the link checks.  The junctions are real (mklink /J); a test
skips when one cannot be made."""
from __future__ import annotations

import os
import statistics
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_log_tools as tools  # noqa: E402
import vv_long_paths as lp  # noqa: E402
import vv_save_layout as layout  # noqa: E402
from test_junction_safe_links import LinkFolder, write  # noqa: E402

LOGS = 1000


class LogFilesSpeed(LinkFolder):

    def setUp(self) -> None:
        super().setUp()
        self.checker = tools.load_checker()

    def save(self, name: str = "Save") -> Path:
        """A save folder with 1,000 logs: half in the older layout's shared Logs, half in Save 1's own Logs."""
        game = self.tmp / name
        shared = game / self.checker.LOGS / "Births and Conceptions"
        own = game / layout.save_root(1) / layout.SAVE_LOGS / layout.DEATHS_LOGS
        for folder in (shared, own):
            folder.mkdir(parents=True)
        for i in range(LOGS // 2):
            (shared / f"Virtual Villagers 1 Births Log {i}.txt").write_bytes(b"x\r\n")
            (own / f"Virtual Villagers 1 Deaths Log {i}.txt").write_bytes(b"x\r\n")
        return game

    def unlinked_listing(self, game: Path) -> list[Path]:
        """log_files as it was before the link checks (no root checks, no dedupe): the baseline for the time."""
        shared, slots = [], []
        roots = ([game / top for top in self.checker.LOG_FOLDERS]
                 + [game / layout.save_root(s) / layout.SAVE_LOGS for s in layout.SLOTS])
        for root in roots:
            if root.is_dir():
                for p in sorted((f for f in lp.walk(root, errors=[]) if f.match("*.txt")), key=self.checker._natural):
                    if not self.checker.not_a_log(game, p):
                        (slots if layout.is_slot_folder(p) else shared).append(p)
        return shared + sorted(slots, key=lambda p: (layout.is_slot_folder(p), self.checker._natural(p)))

    def test_each_folder_is_resolved_once_not_each_log(self) -> None:
        game = self.save()
        real = os.path.realpath
        with mock.patch.object(os.path, "realpath", side_effect=real) as resolved:
            found = self.checker.log_files(game)
        self.assertEqual(len(found), LOGS)
        self.assertEqual(found, self.unlinked_listing(game), "no link: the same listing as without the checks")
        self.assertLess(resolved.call_count, 50, "one resolution per folder, not per log (was 1,308)")

    def test_not_much_slower_than_the_unlinked_listing(self) -> None:
        game = self.save()
        new, old = [], []
        for _ in range(5):                     # interleaved: a busy machine slows both alike
            start = time.perf_counter()
            self.checker.log_files(game)
            new.append(time.perf_counter() - start)
            start = time.perf_counter()
            self.unlinked_listing(game)
            old.append(time.perf_counter() - start)
        ratio = statistics.median(new) / statistics.median(old)
        # About 1.2 now; about 4.3 when every log was resolved (553 ms against 128 ms on a slow PC).
        self.assertLess(ratio, 2.5, f"log_files took {ratio:.1f} times the unlinked listing")

    def test_walked_keys_are_the_per_file_keys(self) -> None:
        folder = write(self.tmp / "Moved" / "Births" / "a.txt").parent
        write(folder / "B.TXT")
        deep = self.tmp / "Moved" / ("d" * 120) / ("e" * 120)
        write(lp.extended(deep / "long.txt"))
        self.assertTrue(lp.too_long(deep / "long.txt"))
        link = self.junction(self.tmp / "Save" / "Logs", self.tmp / "Moved")
        walked = list(lp.walk(link)) + list(lp.walk(self.tmp / "Moved"))       # every file twice: via the link too
        missing = self.tmp / "Gone" / "x.txt"                                     # cannot be opened: by its folder
        cases = walked + [missing, Path("relative.txt")]
        self.assertEqual(lp.unique_by_real(cases, walked=True), lp.unique_by_real(cases))
        self.assertEqual(lp.unique_by_real(walked, walked=True), list(lp.walk(link)), "the first path is kept")
        folders: dict = {}
        for p in walked:
            folder_key = lp._key(os.path.dirname(p), folders)
            self.assertEqual(os.path.join(folder_key, os.path.normcase(p.name)), lp.real_key(p))

    def test_holds_with_keys_gives_the_same_answers(self) -> None:
        logs = self.checker.LOGS
        game = write(self.tmp / "Save" / logs / "a.txt").parent.parent
        self.junction(game / "VVFP Logs", game / logs)                                  # one folder twice
        self.junction(game / layout.save_root(2) / layout.SAVE_LOGS, game)              # the save folder itself
        write(game / layout.save_root(1) / layout.SAVE_DATA / "data.txt")
        self.junction(game / layout.save_root(3) / layout.SAVE_LOGS, game / layout.save_root(1))  # holds Save 1's Data
        paths = [game, game / logs, game / "VVFP Logs", game / layout.save_root(2) / layout.SAVE_LOGS,
                 game / "Missing" / "Logs", self.tmp]
        keys: dict = {}
        for a in paths:
            for b in paths:
                with self.subTest(root=a, folder=b):
                    self.assertEqual(lp.holds(a, b, keys), lp.holds(a, b))
        with mock.patch.object(lp, "real_key", side_effect=OSError("refused")):
            self.assertFalse(lp.holds(game, game, {}), "a path that cannot be resolved holds nothing")
        real_holds = lp.holds
        with mock.patch.object(lp, "holds", lambda root, folder, keys=None: real_holds(root, folder)):
            uncached = (self.checker.safe_log_roots(game), self.checker.log_roots(game))
        self.assertEqual((self.checker.safe_log_roots(game), self.checker.log_roots(game)), uncached)
        kept = self.checker.log_roots(game)
        self.assertIn(game / logs, kept)
        for refused in (Path("VVFP Logs"), Path(layout.save_root(2)) / layout.SAVE_LOGS,
                        Path(layout.save_root(3)) / layout.SAVE_LOGS):
            self.assertNotIn(game / refused, kept)


if __name__ == "__main__":
    unittest.main()
