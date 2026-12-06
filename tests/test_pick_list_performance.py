"""Pick Island Event's list with the shipped collection: the work it does, pinned (the owner, 2026-12-05: "when
loading all the added events + the override toggle in vv the games freeze or get slow").

Emulated with the stock executables and the Story TEST build, over the patcher's own "Virtual Villagers Fun Patcher
Files\\Events" folder served from the repository's assets (the feature's companion_files) -- a few of its groups,
so a run stays short; the counters (VvfpStoryPerf) are per row or per group, so they hold for the whole folder:

* the list is filled once when the picker opens; ticking the override checks every event once more (as the library
  buys them), and unticking it or ticking it again checks none -- the lists already made are shown again, the same
  rows, words and possibilities as a fresh fill makes;
* the manifests are read once: opening the picker again, or the natural draw, reads none while they are the same
  files, and reads them all again once one changes;
* each fill looks the "talking" preference up once (not once per villager per role per event), and reads the
  village's families at most once;
* a queued event waiting for an age gap or kinship the village can not fill, whose check is a long search, is
  checked again a second or more later rather than every frame; a quick check still runs every frame.
"""
from __future__ import annotations

import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src"))

import test_story_custom_island_event as sci  # noqa: E402

GAMES = [g for g in sci.GAMES if sci.HAVE_EMULATOR and sci.TEST_DLL.is_file() and sci.have_stock(g)]
if GAMES:
    import test_pick_collection_list as tpl  # noqa: E402
    import vv_cie_graph as cg  # noqa: E402
    from test_story_cie_graph_runtime import Run  # noqa: E402

PERF = ("cg_loads", "refusals", "eligible", "searches", "list_fills", "list_checks", "list_restores", "index_scans",
        "kin_reads", "pref_lookups")
GROUPS = 3                   # the first groups of the folder (by name) the emulated folder serves
CAP = 4096


class Folder:
    """The game's "Virtual Villagers Fun Patcher Files\\Events" as the patcher installs it (its first GROUPS
    manifests, every other file), served to the emulated companion: CreateFileW / ReadFile / FindFirstFileW / ...
    `stamp` is each manifest's last write as FindFirstFileW reports it (a change: a new stamp)."""

    MARK = "virtual villagers fun patcher files\\"

    def __init__(self, game: int):
        feature = json.loads((ROOT / "data" / f"vv{game}_isola_grand_event_collection_feature.json")
                             .read_text(encoding="utf-8"))
        self.files = {f["destination"].replace("/", "\\").lower(): ROOT / f["source"]
                      for f in feature["companion_files"]}
        lists = sorted(k for k in self.files if k.endswith(".lst"))
        for k in lists[GROUPS:]:
            del self.files[k]
        self.stamp = {k: 1 for k in self.files}
        self.handles: dict[int, list] = {}
        self.finds: dict[int, list] = {}
        self.next = 0x100
        self.opens = 0

    def rel(self, path: str):
        at = path.lower().find(self.MARK)
        return None if at < 0 else path.lower()[at + len(self.MARK):]

    def install(self, p) -> None:
        def handle(data: bytes) -> int:
            h = self.next
            self.next += 4
            self.handles[h] = [data, 0]
            return h

        def create(q):
            rel = self.rel(q.wstring(q.arg(0), 1024))
            if rel in self.files and not (q.arg(1) & 0x40000000):
                self.opens += 1
                return handle(self.files[rel].read_bytes()), 28
            if rel is not None and rel.endswith("problems.txt"):
                return handle(b""), 28
            return 0xFFFFFFFF, 28

        def size(q):
            if q.arg(1):
                q.put32(q.arg(1), 0)
            return len(self.handles[q.arg(0)][0]), 8

        def read(q):
            h, buf, n, got = q.arg(0), q.arg(1), q.arg(2), q.arg(3)
            data, pos = self.handles[h]
            chunk = data[pos:pos + n]
            q.write(buf, chunk)
            self.handles[h][1] = pos + len(chunk)
            if got:
                q.put32(got, len(chunk))
            return 1, 20

        def write(q):
            if q.arg(3):
                q.put32(q.arg(3), q.arg(2))
            return 1, 20

        def close(q):
            self.handles.pop(q.arg(0), None)
            return 1, 4

        def found(q, at: int, key: str) -> None:
            q.write(at, bytes(592))
            q.put32(at, 0x80)
            q.put32(at + 20, self.stamp[key])                     # ftLastWriteTime
            q.put32(at + 32, self.files[key].stat().st_size)      # nFileSizeLow
            q.write(at + 44, Path(key).name.encode("utf-16-le") + b"\0\0")

        def find_first(q):
            rel = self.rel(q.wstring(q.arg(0), 1024))
            if rel is None:
                return 0xFFFFFFFF, 8
            folder, _, mask = rel.rpartition("\\")
            keys = sorted(k for k in self.files if k.startswith(folder + "\\") and k.endswith(mask[1:]))
            if not keys:
                return 0xFFFFFFFF, 8
            h = self.next
            self.next += 4
            self.finds[h] = keys[1:]
            found(q, q.arg(1), keys[0])
            return h, 8

        def find_next(q):
            rest = self.finds.get(q.arg(0), [])
            if not rest:
                return 0, 8
            found(q, q.arg(1), rest.pop(0))
            return 1, 8

        def attrs(q):
            return (0x80 if self.rel(q.wstring(q.arg(0), 1024)) in self.files else 0xFFFFFFFF), 4

        def attrs_ex(q):
            rel = self.rel(q.wstring(q.arg(0), 1024))
            if rel not in self.files:
                return 0, 12
            q.write(q.arg(2), struct.pack("<9I", 0x80, 0, 0, 0, 0, self.stamp[rel], 0, 0,
                                          self.files[rel].stat().st_size))
            return 1, 12

        def cmp_time(q):
            a, b = q.read(q.arg(0), 8), q.read(q.arg(1), 8)
            return (0 if a == b else (0xFFFFFFFF if a < b else 1)), 8

        def cmpi_w(q):
            a, b = q.wstring(q.arg(0)).lower(), q.wstring(q.arg(1)).lower()
            return (0 if a == b else (1 if a > b else 0xFFFFFFFF)), 8

        h = p.api_handlers
        h.update({"CreateFileW": create, "GetFileSize": size, "ReadFile": read, "WriteFile": write,
                  "CloseHandle": close,
                  "FindFirstFileW": find_first, "FindNextFileW": find_next, "FindClose": lambda q: (1, 4),
                  "GetFileAttributesW": attrs, "GetFileAttributesExW": attrs_ex, "CompareFileTime": cmp_time,
                  "lstrcmpiW": cmpi_w})


class List:
    """One game's Story companion, a village of 16 villagers of every age, and the emulated folder."""

    def __init__(self, game: str):
        self.n = int(game[2])
        self.picker = tpl.Picker(game, 0)
        p = self.p = self.picker.p
        for i in range(16):
            years = (3, 9, 16, 22, 30, 41, 55, 68)[i % 8]
            self.picker.st.village.put(i, sex="m" if i % 2 else "f", years=years, name=f"V{i}")
        self.folder = Folder(self.n)
        self.folder.install(p)
        tpl.install(self.picker, f"vv{self.n}\nvv{self.n}_story_cheat_upgrades\nvv{self.n}_scrolling_popups\n"
                                 f"vv{self.n}_isola_grand_event_collection\n")
        p.export("VvfpStoryProbeGraphScroll", 1)
        p.export("VvfpStoryProbeCollectionManifest", 0, 0, 0)     # the folder's own manifests and files
        p.export("VvfpStoryProbeCollectionCieg", 0, 0)
        self.bufs = [p.alloc(4 * CAP) for _ in range(4)]

    def perf(self) -> dict:
        at = self.p.exports["VvfpStoryPerf"]
        return dict(zip(PERF, struct.unpack(f"<{len(PERF)}i", self.p.read(at, 4 * len(PERF)))))

    def work(self, call) -> dict:
        """What `call` did: the counters' change, and the files it opened."""
        before, opens = self.perf(), self.folder.opens
        call()
        after = self.perf()
        return {**{k: after[k] - before[k] for k in PERF}, "opens": self.folder.opens - opens}

    def listed(self) -> list[tuple]:
        """The list as it stands: (k, possible, the row's words' sum) per row."""
        n = self.p.call(self.p.exports["VvfpStoryProbeMoreListed"], [*self.bufs, CAP], limit=0)
        k, possible, _over, words = (struct.unpack(f"<{n}{c}", self.p.read(b, 4 * n))
                                     for b, c in zip(self.bufs, "iiiI"))
        return list(zip(k, possible, words))

    def fill(self, override: int) -> None:
        """Every event checked afresh (sm_fill), strict (0) or with the override (1)."""
        self.p.export("VvfpStoryProbeMoreOverride", override)
        self.p.call(self.p.exports["VvfpStoryProbeMoreList"], [self.n, self.bufs[0], self.bufs[1], CAP], limit=0)
        self.p.export("VvfpStoryProbeMoreOverride", 0)

    def open(self) -> None:
        self.p.call(self.p.exports["VvfpStoryProbeChooserOpen"], [self.n, 0], limit=0)

    def override(self, on: int) -> None:
        self.p.call(self.p.exports["VvfpStoryProbeChooserOverride"], [on], limit=0)


# The picker itself opens in the first three games here (A New Home .. The Secret City); in The Tree of Life and
# New Believers its own event list runs game code the emulator does not carry, so there the fills are pinned.
CHOOSER_GAMES = [g for g in GAMES if g in ("vv1", "vv2", "vv3")]


@unittest.skipUnless(GAMES, "needs unicorn, pefile, the stock executables and the Story TEST build")
class TheListIsFilledOnce(unittest.TestCase):
    def test_the_override_toggle_checks_every_event_at_most_once_more(self) -> None:
        for game in CHOOSER_GAMES:
            with self.subTest(game=game):
                t = List(game)
                opened = t.work(t.open)
                rows = opened["list_checks"]
                self.assertGreater(rows, 50)
                self.assertEqual((opened["list_fills"], opened["refusals"] >= rows), (1, True))
                self.assertEqual(opened["index_scans"], GROUPS, "each manifest read once to weigh its group")
                self.assertLessEqual(opened["pref_lookups"], 1, "the talking preference looked up once")
                self.assertLessEqual(opened["kin_reads"], 1, "the families read at most once")
                strict = t.listed()
                ticked = t.work(lambda: t.override(1))
                self.assertEqual((ticked["list_fills"], ticked["list_checks"], ticked["list_restores"]),
                                 (1, rows, 1), "ticked: the strict list shown again, every event checked once more")
                self.assertEqual(ticked["index_scans"], 0, "the manifests are not weighed again")
                prefer = t.listed()
                for on in (0, 1, 0, 1):
                    again = t.work(lambda: t.override(on))
                    self.assertEqual({k: again[k] for k in ("list_fills", "list_checks", "refusals", "cg_loads",
                                                            "opens")},
                                     dict.fromkeys(("list_fills", "list_checks", "refusals", "cg_loads", "opens"), 0),
                                     f"toggled to {on}: nothing checked again, no file read")
                    self.assertEqual(t.listed(), prefer if on else strict)
                # The lists shown again are the ones a fresh fill makes: the same rows, words and possibilities.
                t.fill(0)
                self.assertEqual(t.listed(), strict)
                t.fill(1)
                self.assertEqual(t.listed(), prefer)
                self.assertNotEqual(strict, prefer, "the override makes some event possible here")
                # A new opening checks the village again (once), the manifests still kept.
                reopened = t.work(t.open)
                self.assertEqual((reopened["list_fills"], reopened["index_scans"]), (1, 0))
                self.assertEqual(t.listed(), strict)


@unittest.skipUnless(GAMES, "needs unicorn, pefile, the stock executables and the Story TEST build")
class TheManifestsAreReadOnce(unittest.TestCase):
    def test_kept_while_the_same_files_and_read_again_once_one_changes(self) -> None:
        for game in GAMES:
            with self.subTest(game=game):
                t = List(game)
                first = t.work(lambda: t.fill(0))
                self.assertEqual(first["index_scans"], GROUPS)
                self.assertLessEqual(first["pref_lookups"], 1)
                self.assertLessEqual(first["kin_reads"], 1)
                listed = t.listed()
                second = t.work(lambda: t.fill(0))
                self.assertEqual(second["index_scans"], 0, "the same manifests: not read to weigh them again")
                self.assertEqual(second["pref_lookups"], 0, "the talking preference kept")
                self.assertEqual(t.listed(), listed)
                changed = sorted(k for k in t.folder.files if k.endswith(".lst"))[0]
                t.folder.stamp[changed] += 1                       # written again (the patcher, a reinstall)
                third = t.work(lambda: t.fill(0))
                self.assertEqual(third["index_scans"], GROUPS, "one manifest changed: every group weighed again")
                self.assertEqual(t.listed(), listed)


AGE_GAP = {
    "format": "vvfp-cie-graph", "version": 3, "title": "Old Friends", "games": [1, 2, 3, 4, 5],
    "roles": {"subject": {"kind": "villager", "min_age": 14}, "friend": {"kind": "villager", "min_age": 14},
              "third": {"kind": "villager", "min_age": 14},
              "fourth": {"kind": "villager", "min_age": 14, "max_age_gap": {"role": "subject", "years": 1}}},
    "start": "s",
    "nodes": {"s": {"text": "(name1) and (name2) meet."}},
}
VILLAGERS = 24                 # a search of 24 x 23 x 22 steps (and more) for each check: a long one


class Waiting:
    """A run of `graph` queued in a village of VILLAGERS (ages 20, 21, ...), then nobody a year apart any more."""

    def __init__(self, game: str, graph: dict):
        self.run = run = Run(game, [(i, "m" if i % 2 else "f", 20 + i, f"P{i}") for i in range(VILLAGERS)])
        self.queued = run.queue(cg.compile_graph(cg.load(graph)))
        for i in range(VILLAGERS):              # two years between each now
            run.v.put(i, sex="m" if i % 2 else "f", years=20 + 2 * i, name=f"P{i}")

    def searches(self, call) -> int:
        at = self.run.p.exports["VvfpStoryPerf"]
        before = struct.unpack("<4i", self.run.p.read(at, 16))[3]
        call()
        return struct.unpack("<4i", self.run.p.read(at, 16))[3] - before

    def frame(self) -> None:
        run = self.run
        run.p.tick += 300
        run.p.export("VvfpStoryProbeSetTick", run.p.tick)
        run.p.call(run.p.exports["VvfpStoryInstall"], [run.n], limit=0)

    def deliver(self) -> None:
        self.run.p.write(sci.TEXT_BUF, b"\0")
        self.run.p.call(self.run.p.exports["VvfpStoryProbeDeliver"], [self.run.n, sci.TEXT_BUF, 9000], limit=0)


@unittest.skipUnless(GAMES, "needs unicorn, pefile, the stock executables and the Story TEST build")
class AWaitingEventIsNotSearchedEveryFrame(unittest.TestCase):
    def test_a_quick_failed_check_still_runs_every_frame(self) -> None:
        graph = json.loads(json.dumps(AGE_GAP))
        del graph["roles"]["friend"], graph["roles"]["third"]
        graph["nodes"]["s"]["text"] = "(name1) meets a friend."
        for game in GAMES:
            with self.subTest(game=game):
                w = Waiting(game, graph)
                self.assertIsNone(w.queued)
                w.deliver()
                steps = [w.searches(w.frame) for _ in range(4)]
                self.assertTrue(all(0 < s <= 20000 for s in steps), steps)

    def test_a_long_failed_check_waits_a_second(self) -> None:
        for game in GAMES:
            with self.subTest(game=game):
                w = Waiting(game, AGE_GAP)
                run, searches, frame, deliver = w.run, w.searches, w.frame, w.deliver
                self.assertIsNone(w.queued, "two villagers a year apart: it could happen")
                self.assertGreater(searches(deliver), 20000, "the check is a long search, and it fails")
                self.assertEqual(run.state()["phase"], 1, "still queued, waiting")
                self.assertEqual([searches(frame) for _ in range(3)], [0, 0, 0],
                                 "not searched again within the second (300, 600, 900 ms)")
                self.assertGreater(searches(frame), 20000, "searched again after it (1,200 ms)")
                self.assertEqual(searches(frame), 0)
                # Once the village can fill the roles, the next check finds it as before.
                self.assertEqual(run.p.export("VvfpStoryProbeCustomHeld"), 1, "held while it waits")
                run.v.put(1, sex="m", years=20, name="P1")
                frames = 0
                while run.p.export("VvfpStoryProbeCustomHeld") == 1 and frames < 8:
                    frame()
                    frames += 1
                self.assertEqual(run.p.export("VvfpStoryProbeCustomHeld"), 0, "made due once the roles can be filled")
                self.assertLessEqual(frames, 4, "within the wait (a second, in frames of 300 ms)")


if __name__ == "__main__":
    unittest.main()
