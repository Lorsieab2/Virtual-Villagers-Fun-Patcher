"""New Believers' Origins upgrades log everything they change (the owner, 2026-12-06: "everything is important
and must be logged for everything in all vv and vf games").

Runs the shipped "VVFP VV5 Task9 Origins Icons.dll" in the emulator over the rendered New Believers executable
(tests/test_reset_corrupted_skills_vv4_vv5.py `_vv5`: the Task9 page's own routines, the game's charge routine
stubbed) with "VVFP Parentage Export.dll" stubbed as a companion finds it (tests/test_logs_everything.py
WriteVillageRecord): its VillagerChangesBegin / VillagerChangesEnd / WriteVillageWideRecord calls are recorded,
and VillagerChangesBegin keeps a copy of the first villager's record so each case proves the copy was taken
BEFORE the change and the end came AFTER it.

Where the page's routine runs here (Grant Full Mastery to All, both Equal Division of Labor rows, the three
skill-preference rows, the doublers, both Collections rows, Island Event and Barrel of Babies through the Tech
menu) it is the real one; the Details rows, Full Heal and the other "to All" rows are driven through the
companion's exports as the page calls them (ConfirmVV5Task9Action, the page's write, ShowVV5Task9Result).
What is proved:

* every villager-changing row begins when the player confirms and ends with its own name when its result
  says it ran (a corrupted-skill reset alone, a Running dislike cleared for free, a verified change with an
  unknown charge and a partly verified one included);
* the doublers (bought or removed), Complete / Reset All Collections, Island Event and Barrel of Babies:
  one "Village changed" record each, old -> new;
* Time Warp and each Choose Time Skip Amount step: one "Time warp" record with the world clock before -> after;
* a cancelled or refused purchase, a no-change result and a result for another row end nothing;
* with no Parentage Export every row works exactly as before.

Nothing here is verified live in a running game: UNCONFIRMED live.
"""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

try:
    import build_vv5_task9_native_actions as vv5_builder  # noqa: E402
    import test_reset_corrupted_skills_vv4_vv5 as rc  # noqa: E402
    import test_head_look as hl  # noqa: E402
    HAVE = hl.HAVE_EMULATOR and hl.stock_path(5).is_file() and rc.VV5_DLL.is_file()
except ImportError:  # pragma: no cover - environment dependent
    HAVE = False

SKIP = "needs unicorn, capstone, pefile, keystone, New Believers' stock executable and the built companion"

PAGE = 0x7C9000
TECH = 0x51D5F8
FLAGS = 0x51D388
FOUND = 0x4DBFC8 + 0x630
TROPHIES = (0x4DB400, 0x4DB40C, 0x4DB418)
WORLD_GLOBAL = 0x4DACE0
WORLD_GETTER = 0x425950
SPEED = 0x17D7C
EPOCH = 0x4C6250
STRIDE = 0x2F44
ACTIVE, MASK, FACTION, HEALTH, SEX, AGE = 0x1CD4, 0x1CE1, 0x1CEC, 0x1C40, 0x1B90, 0x1B8C
SICK, PREF, SKILLS, LIKES, RATE = 0x1C48, 0x1C74, 0x1C5C, 0x1C78, 0x1CC8
NAME = 0x1B30
IDOK, IDCANCEL = 1, 2
VILLAGE, TIME_WARP = 24, 25
PARENTAGE = 0x72000000
STORY = 0x74000000
USER32 = 0x75000000
F100 = 0x42C80000
NAN = 0x7FC00000

YOUTH, MASTERY, RUNNING, AGE18, HEAL = 0, 1, 2, 3, 4
RUNNING_ALL, MASTERY_ALL, AGE18_ALL = 20, 21, 22
SUCCESS, NO_CHANGE, INSUFFICIENT, CANCELLED, RECHECK, RETAINED, CHARGE_UNKNOWN = 0, 1, 3, 4, 5, 6, 7
REMOVED, PURCHASED, DISLIKE_CLEARED = 11, 12, 14


def f32(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


class Game:
    """New Believers with its Origins companion, a village of two living Believers (and a Heathen), and
    (unless `parentage` is False) the Parentage Export's change-log exports recorded in `calls`."""

    def __init__(self, parentage: bool = True):
        self.p = p = rc._vv5("collection_progression")
        self.calls: list[tuple] = []
        self.kept: bytes | None = None
        self.box_answers: list[str] = []
        self.host = 0
        stubs: dict[str, int] = {}
        if parentage:
            for name, fn in (("VillagerChangesBegin", self._begin), ("VillagerChangesEnd", self._end),
                             ("WriteVillageWideRecord", self._wide)):
                at = p.alloc(0x10)
                p.stub(at, fn)
                stubs[name] = at

        def attach(q):
            self.host = q.arg(1)
            return 1, 8

        def load_ex(q):
            path = q.wstring(q.arg(0))
            if parentage and path.endswith("\\VVFP Parentage Export.dll"):
                return PARENTAGE, 12
            if path.endswith("\\VVFP Story Upgrades.dll"):
                return STORY, 12
            return 0, 12

        story: dict[str, int] = {}

        def proc_address(q):
            module, name = q.arg(0), q.cstring(q.arg(1))
            if module == PARENTAGE:
                return stubs.get(name, 0), 8
            if module == STORY:
                if name not in story:
                    story[name] = p.alloc(0x10)
                    p.stub(story[name], attach if name == "VvfpStoryAttachHost" else (lambda q: (0, 4)))
                return story[name], 8
            if module == USER32:
                return (self.page_box if name == "MessageBoxA" else 0), 8
            return p.exports.get(name, 0), 8

        def load(q):
            name = q.cstring(q.arg(0))
            if name == "VVFP Origins Icons.dll":
                return p.dll_base, 4
            return (USER32 if name.upper() == "USER32.DLL" else 0), 4

        # The page's own MessageBoxA (Island Event, Barrel of Babies), found through USER32.dll.
        self.page_box = p.alloc(0x10)

        def page_box(q):
            p.messages.append(q.cstring(q.arg(1)))
            return p.message_answer, 16
        p.stub(self.page_box, page_box)
        p.api_handlers["LoadLibraryExW"] = load_ex
        p.api_handlers["LoadLibraryA"] = load
        p.api_handlers["GetProcAddress"] = proc_address
        # The game object (0x425950's, kept at 0x4DACE0): the timer and the speed live on it.
        self.world = p.alloc(0x18000)
        p.put32(WORLD_GLOBAL, self.world)
        p.put32(self.world + SPEED, 6)
        p.stub(WORLD_GETTER, lambda q: (self.world, 0))
        p.stub(0x413450, lambda q: (0, 8))            # the stat writer (Complete All Collections)
        p.stub(0x44E730, lambda q: (0, 12))           # the "collection completed" toasts
        p.put32(TECH, 5_000_000)
        self.kai = self.villager(0, "Kai", 0)
        self.lani = self.villager(1, "Lani", 1)
        self.heathen = self.villager(2, "Oke", 0, mask=2)

    def villager(self, slot: int, name: str, sex: int, *, mask: int = 0) -> int:
        p = self.p
        r = rc._vv5_villager(p, slot, [f32(10.0), 0, 0, 0, f32(5.0), 0], sex=sex, preference=-1, mask=mask)
        p.write(r + NAME, name.encode() + b"\0")
        p.put32(r + AGE, 800)
        p.put32(r + RATE, 1)
        p.write(r + LIKES, struct.pack("<3i", -1, -1, -1))
        return r

    # ---- the Parentage Export, stubbed ----------------------------------
    def _begin(self, q):
        self.calls.append(("begin", q.arg(0)))
        self.kept = self.p.read(self.kai, STRIDE)
        return 1, 4

    def _end(self, q):
        now = self.p.read(self.kai, STRIDE)
        self.calls.append(("end", q.arg(0), q.cstring(q.arg(1)), self.kept is not None and self.kept != now))
        self.kept = None
        return 1, 8

    def _wide(self, q):
        self.calls.append(("wide", q.arg(0), q.arg(1), q.cstring(q.arg(2))))
        return 1, 12

    # ---- the game ---------------------------------------------------------
    def tech(self) -> int:
        return struct.unpack("<i", self.p.read(TECH, 4))[0]

    def confirm(self, action: int, answer: int = IDOK) -> int:
        self.p.message_answer = answer
        try:
            return self.p.export("ConfirmVV5Task9Action", action, 0, 0)
        finally:
            self.p.message_answer = IDOK

    def result(self, action: int, status: int, a: int = 0, b: int = 0) -> None:
        self.p.export("ShowVV5Task9Result", action, status, a, b)

    def run(self, routine: str, answer: int = IDOK, **regs) -> None:
        self.p.message_answer = answer
        self.p.export("BeginOriginsOwner")             # the owner the page's boxes are parented on
        try:
            self.p.call(PAGE + vv5_builder.OFF[routine], regs=regs or None)
        finally:
            self.p.message_answer = IDOK

    def tech_menu(self, row: int, answer: int = IDOK) -> None:
        """The Technologies screen's Upgrades button: the menu (the companion's dialog) returns `row`, then the
        page runs it."""
        self.p.api_handlers["DialogBoxParamA"] = lambda q: (row & 0xFFFFFFFF, 20)
        self.p.export("BeginOriginsOwner")             # the page's modal_common round the menu
        self.run("tech_menu", answer)
        self.p.export("EndOriginsOwner")

    def now(self) -> int:
        return (self.p.FILETIME_NOW - 116444736000000000) // 10_000_000

    def set_clock(self, seconds: int) -> None:
        self.p.write(EPOCH, struct.pack("<q", self.now() - seconds))

    def epoch(self) -> int:
        return struct.unpack("<q", self.p.read(EPOCH, 8))[0]


@unittest.skipUnless(HAVE, SKIP)
class VillagerRowsBeginAndEnd(unittest.TestCase):
    """Each row: one begin when confirmed (before the change), one end with its name after its result."""

    def check(self, g: Game, action: int, change, result, name: str) -> None:
        self.assertEqual(g.confirm(action), 1)
        self.assertEqual(g.calls, [("begin", 5)], f"{name}: begin when confirmed")
        change()                                       # the page's write
        result()
        self.assertEqual(g.calls[1:], [("end", 5, name, True)],
                         f"{name}: one end, after the change, the copy taken before it")

    def test_villager_details_rows_and_the_exports_rows(self):
        cases = (
            (YOUTH, "Grant Youth", lambda g: g.p.put32(g.kai + AGE, 100), SUCCESS),
            (MASTERY, "Grant Full Mastery", lambda g: g.p.write(g.kai + SKILLS, struct.pack("<6I", *[F100] * 6)),
             SUCCESS),
            (RUNNING, "Grant Running", lambda g: g.p.put32(g.kai + LIKES, 38), SUCCESS),
            (AGE18, "Set Age to 18", lambda g: g.p.put32(g.kai + AGE, 360), SUCCESS),
            (HEAL, "Full Heal / Cure All", lambda g: g.p.put32(g.kai + HEALTH, 100), SUCCESS),
            (RUNNING_ALL, "Grant Running to All Villagers", lambda g: g.p.put32(g.kai + LIKES, 38), SUCCESS),
            (AGE18_ALL, "All Villagers are Exactly 18", lambda g: g.p.put32(g.kai + AGE, 360), SUCCESS),
            (YOUTH, "Grant Youth", lambda g: g.p.put32(g.kai + AGE, 100), CHARGE_UNKNOWN),
            (HEAL, "Full Heal / Cure All", lambda g: g.p.put32(g.kai + HEALTH, 100), RETAINED),
            (RUNNING, "Grant Running", lambda g: g.p.put32(g.kai + LIKES + 12, -1), DISLIKE_CLEARED),
        )
        for action, name, change, status in cases:
            with self.subTest(name=name, status=status):
                g = Game()
                self.check(g, action, lambda: change(g), lambda: g.result(action, status), name)

    def test_a_corrupted_skill_reset_with_nothing_else_is_logged(self):
        g = Game()
        g.p.put32(g.kai + SKILLS + 4, NAN)
        self.check(g, MASTERY, lambda: g.p.put32(g.kai + SKILLS + 4, 0),
                   lambda: g.result(MASTERY, NO_CHANGE, 1), "Grant Full Mastery")
        self.assertTrue(g.p.messages[-1].endswith("Reset 1 corrupted skill value."))

    def test_grant_full_mastery_to_all_on_the_page(self):
        g = Game()
        g.p.write(g.kai + SKILLS + 4, struct.pack("<I", NAN))
        g.run("mastery_all")
        self.assertEqual(g.calls, [("begin", 5), ("end", 5, "Grant Full Mastery to All Villagers", True)])
        self.assertEqual(rc._vv5_skills(g.p, g.heathen)[0], f32(10.0), "a Heathen is never touched")

    def test_equal_division_on_the_page(self):
        for routine, name in (("division_parenting", "Equal Division of Labor (Includes Parenting)"),
                              ("division_no_parenting", "Equal Division of Labor (No Parenting)")):
            with self.subTest(name):
                g = Game()
                g.run(routine)
                self.assertEqual(g.calls, [("begin", 5), ("end", 5, name, True)])
                self.assertEqual(rc._vv5_pref(g.p, g.heathen), -1, "a Heathen is never touched")

    def test_skill_preference_rows_on_the_page(self):
        for row, name, pref in ((13, "Clear All Skill Preferences", 3),
                                (14, "Check Highest Skill (Includes Parenting)", -1),
                                (15, "Check Highest Skill (No Parenting)", -1)):
            with self.subTest(name):
                g = Game()
                g.p.put32(g.kai + PREF, pref)
                g.p.put32(g.lani + PREF, pref)
                g.run("skill_rows", ebx=row)
                self.assertEqual(g.calls, [("begin", 5), ("end", 5, name, True)])

    def test_a_skill_preference_reset_alone_is_logged(self):
        g = Game()
        g.p.write(g.kai + SKILLS, struct.pack("<I", NAN))
        g.run("skill_rows", ebx=13)                    # nobody has a preference to clear
        self.assertEqual(g.calls, [("begin", 5), ("end", 5, "Clear All Skill Preferences", True)])
        self.assertEqual(g.tech(), 5_000_000, "nothing else changed: nothing charged")


@unittest.skipUnless(HAVE, SKIP)
class NothingEndsWithoutItsOwnResult(unittest.TestCase):
    def test_a_cancelled_confirmation_logs_nothing(self):
        g = Game()
        self.assertEqual(g.confirm(YOUTH, IDCANCEL), 0)
        g.result(YOUTH, SUCCESS)
        self.assertEqual(g.calls, [], "cancelled: no begin, and a later result ends nothing")

    def test_a_cancel_forgets_the_row_confirmed_before_it(self):
        g = Game()
        g.confirm(YOUTH)
        g.confirm(YOUTH, IDCANCEL)
        g.result(YOUTH, SUCCESS)
        self.assertEqual(g.calls, [("begin", 5)])

    def test_a_result_for_another_row_ends_nothing(self):
        g = Game()
        g.confirm(YOUTH)
        g.result(MASTERY, SUCCESS)
        g.result(AGE18_ALL, SUCCESS)
        self.assertEqual(g.calls, [("begin", 5)])
        g.result(YOUTH, SUCCESS)
        self.assertEqual(g.calls[1:], [("end", 5, "Grant Youth", False)])

    def test_refused_and_no_change_results_end_nothing_and_forget_the_row(self):
        for status in (NO_CHANGE, INSUFFICIENT, CANCELLED, RECHECK, 8, 10, 13):
            with self.subTest(status=status):
                g = Game()
                g.confirm(RUNNING_ALL)
                g.result(RUNNING_ALL, status)
                g.result(RUNNING_ALL, SUCCESS)
                self.assertEqual(g.calls, [("begin", 5)])

    def test_cancelled_and_refused_page_rows_log_nothing(self):
        g = Game()
        g.run("mastery_all", IDCANCEL)
        g.run("division_parenting", IDCANCEL)
        g.run("skill_rows", IDCANCEL, ebx=13)
        g.p.put32(TECH, 10)
        g.run("mastery_all")
        g.run("skill_rows", ebx=14)
        self.assertEqual(g.calls, [])
        self.assertEqual(g.p.messages[-1], "Not enough tech points.")

    def test_a_page_row_with_nothing_to_change_ends_nothing(self):
        g = Game()
        g.run("skill_rows", ebx=13)                    # nobody has a preference to clear
        self.assertEqual(g.calls, [("begin", 5)], "no end: nothing ran")
        g.result(26, SUCCESS)
        self.assertEqual(g.calls, [("begin", 5)], "and it is forgotten")


@unittest.skipUnless(HAVE, SKIP)
class VillageRowsWriteVillageChanged(unittest.TestCase):
    def test_the_doublers_bought_and_removed(self):
        for row, bit, name in ((3, 1, "Tech Point Doubler"), (4, 2, "Food Point Doubler")):
            with self.subTest(name):
                g = Game()
                g.tech_menu(row)
                self.assertEqual(g.p.messages[-1], f"{name} completed.")
                g.tech_menu(row)
                self.assertEqual(g.p.messages[-1], f"{name} was removed. No refund was issued.")
                self.assertEqual(g.calls, [
                    ("wide", 5, VILLAGE, f"  {name}: off -> on\n  Tech points: 5000000 -> 4500000\n"
                                         f"  Changed by: {name}\n"),
                    ("wide", 5, VILLAGE, f"  {name}: on -> off\n  Changed by: {name}\n"),
                ])
                self.assertEqual(g.p.u32(FLAGS) & bit, 0)

    def test_a_cancelled_doubler_logs_nothing(self):
        g = Game()
        g.tech_menu(3, IDCANCEL)
        g.p.export("GetOriginsOwner")
        self.assertEqual(g.calls, [])

    def test_the_collections(self):
        g = Game()
        for i in range(0x50, 0x5A):
            g.p.put32(FOUND + 4 * i, 1)
        g.tech_menu(9)
        g.p.write(TROPHIES[0], b"\x01")                # the stat writer, stubbed here, earns them
        g.tech_menu(10)
        self.assertEqual(g.calls, [
            ("wide", 5, VILLAGE, "  Collectibles found: 10 -> 48\n  Tech points: 5000000 -> 4000000\n"
                                 "  Changed by: Complete All Collections\n"),
            ("wide", 5, VILLAGE, "  Collectibles found: 48 -> 0\n  Collection trophies earned: 1 -> 0\n"
                                 "  Tech points: 4000000 -> 3000000\n  Changed by: Reset All Collections\n"),
        ])
        g.tech_menu(10)                                # nothing left to reset
        self.assertEqual(len(g.calls), 2)

    def test_island_event_and_barrel_of_babies(self):
        for row, token, name, price in ((1, 0x10, "Island Event", 30_000), (2, 0x08, "Barrel of Babies", 75_000)):
            with self.subTest(name):
                g = Game()
                g.tech_menu(row)
                self.assertEqual(g.p.messages[-1], f"{name} completed.")
                self.assertEqual(g.calls, [("wide", 5, VILLAGE,
                                            f"  {name}: on its way\n  Tech points: 5000000 -> {5_000_000 - price}\n"
                                            f"  Changed by: {name}\n")])
                self.assertTrue(g.p.u32(FLAGS) & token)
                g.tech_menu(row)                       # already on its way: refused, nothing more
                self.assertEqual(len(g.calls), 1)

    def test_cancelled_and_refused_island_events_log_nothing(self):
        g = Game()
        g.tech_menu(1, IDCANCEL)
        g.p.put32(TECH, 10)
        g.tech_menu(1)
        self.assertEqual(g.p.messages[-1], "Not enough tech points.")
        g.p.put32(FLAGS, 0x10)                         # bought some other way: not this purchase
        g.p.export("GetOriginsOwner")
        self.assertEqual(g.calls, [])

    def test_the_expanded_page_names_its_doublers(self):
        """The Expanded-256 page passes the doubler's row (3, 4): its result names the doubler."""
        g = Game()
        g.p.api_handlers["DialogBoxParamA"] = lambda q: (3, 20)
        g.p.export("ShowOriginsUpgradeMenuState", 0, 0)
        g.p.put32(FLAGS, 1)
        g.p.put32(TECH, 4_500_000)
        g.result(AGE18, PURCHASED)
        self.assertEqual(g.p.messages[-1], "Tech Point Doubler completed.")
        self.assertEqual(g.calls, [("wide", 5, VILLAGE, "  Tech Point Doubler: off -> on\n"
                                   "  Tech points: 5000000 -> 4500000\n  Changed by: Tech Point Doubler\n")])


@unittest.skipUnless(HAVE, SKIP)
class TimeWarpWritesOneTimeWarpRecord(unittest.TestCase):
    def test_time_warp(self):
        for speed, years, word in ((10, 3, "slow"), (6, 6, "normal"), (3, 12, "fast")):
            with self.subTest(word):
                g = Game()
                g.p.put32(g.world + SPEED, speed)
                g.set_clock(5000)
                epoch = g.epoch()
                self.assertEqual(g.p.export("ShowVv5TimeWarp", 50_000), 1)
                delta = years * 20 * 60 * speed
                self.assertEqual(g.calls, [("wide", 5, TIME_WARP,
                                            f"  Time: {years} years ({word} speed)\n"
                                            f"  World clock: 5000 -> {5000 + delta} (seconds)\n"
                                            "  Changed by: Time Warp\n")], "one record, no begin/end")
                self.assertEqual(g.epoch(), epoch - delta)
                self.assertEqual(g.p.u32(g.kai + AGE), 800 + years * 20)

    def test_cancelled_paused_and_unaffordable_warps_log_nothing(self):
        g = Game()
        g.p.message_answer = IDCANCEL
        self.assertEqual(g.p.export("ShowVv5TimeWarp", 50_000), 0)
        g.p.message_answer = IDOK
        g.p.put32(g.world + SPEED, 999)
        self.assertEqual(g.p.export("ShowVv5TimeWarp", 50_000), 2)
        g.p.put32(g.world + SPEED, 6)
        g.p.put32(TECH, 10)
        self.assertEqual(g.p.export("ShowVv5TimeWarp", 50_000), 2)
        self.assertEqual(g.calls, [])

    def test_each_time_skip_step(self):
        g = Game()
        g.tech_menu(-1)                                # the menu once: the Story DLL gets the host table
        self.assertNotEqual(g.host, 0)
        step = g.p.u32(g.host + 20)                    # vvfp_story_host.time_skip_step
        g.calls.clear()
        g.p.put32(g.world + SPEED, 3)
        g.set_clock(100)
        self.assertEqual(g.p.call(step, [30]), 12)
        self.assertEqual(g.p.call(step, [5]), 5)
        self.assertEqual(g.calls, [
            ("wide", 5, TIME_WARP, "  Time: 12 years (fast speed)\n  World clock: 100 -> 43300 (seconds)\n"
                                   "  Changed by: Choose Time Skip Amount\n"),
            ("wide", 5, TIME_WARP, "  Time: 5 years (fast speed)\n  World clock: 43300 -> 61300 (seconds)\n"
                                   "  Changed by: Choose Time Skip Amount\n"),
        ])
        g.p.put32(g.world + SPEED, 999)
        self.assertEqual(g.p.call(step, [5]), 0xFFFFFFFF, "paused: no step")
        self.assertEqual(len(g.calls), 2)


@unittest.skipUnless(HAVE, SKIP)
class WithoutTheParentageExport(unittest.TestCase):
    """No "VVFP Parentage Export.dll": every row works exactly as before."""

    def test_every_row_still_works(self):
        g = Game(parentage=False)
        self.assertEqual(g.confirm(YOUTH), 1)
        g.result(YOUTH, SUCCESS)
        self.assertEqual(g.p.messages[-1], "Grant Youth completed.")
        g.run("mastery_all")
        self.assertEqual(rc._vv5_skills(g.p, g.kai), [F100] * 6)
        g.tech_menu(4)
        self.assertEqual(g.p.messages[-1], "Food Point Doubler completed.")
        g.tech_menu(1)
        self.assertEqual(g.p.messages[-1], "Island Event completed.")
        g.set_clock(5000)
        self.assertEqual(g.p.export("ShowVv5TimeWarp", 50_000), 1)
        self.assertEqual(g.p.messages[-1], "Advanced 6 years.")
        self.assertEqual(g.p.u32(g.kai + AGE), 920)
        g.run("skill_rows", ebx=14)
        self.assertEqual(rc._vv5_pref(g.p, g.kai), 0)
        self.assertEqual(g.p.call(g.p.u32(g.host + 20), [6]), 6)
        self.assertEqual(g.calls, [])


class TheTreeOfLifeIsNeverRead(unittest.TestCase):
    """"VVFP Origins Icons.dll" is this companion in The Tree of Life's experimental Expanded-256 Time Warp too
    (data/vv4_expanded_time_warp.json): its menu and owner exports run there, so the village rows read New
    Believers' addresses only once the executable is known to be New Believers."""

    def test_the_village_reads_are_gated(self):
        src = (ROOT / "native/vv5_task9_origins/vv5_task9_origins.c").read_text(encoding="utf-8")
        body = src[src.index("static void vv5_log_menu_row(int row) {"):]
        body = body[:body.index("\n}\n")]
        self.assertIn("vv5_log_in_vv5()", body)
        self.assertIn("0x8D, 0x44, 0x24, 0xF8, 0x83, 0xEC, 0x0C, 0x50, 0xE8", src)


if __name__ == "__main__":
    unittest.main()
