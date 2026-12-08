"""The Lost Children's Origins upgrades log everything they change (the owner, 2026-12-06: "everything is
important and must be logged for everything in all vv and vf games"), as A New Home's do
(tests/test_vv1_origins_logs_everything.py).

Runs the shipped "VVFP VV2 Origins Icons.dll" in the emulator (tests/story_emulator.py, the village of
tests/sex_change_origins_emulation.py) with "VVFP Parentage Export.dll" stubbed as a companion finds it
(tests/test_logs_everything.py WriteVillageRecord): its VillagerChangesBegin / VillagerChangesEnd /
WriteVillageWideRecord calls are recorded, and VillagerChangesBegin keeps a copy of the first villager's record
so each case proves the copy was taken BEFORE the change and the end came AFTER it.

The executable's Tech and Details menus call ConfirmVV2Upgrade, make the change (or call the companion's
ApplyVV2* export, which makes it) and then call the row's result export; here the test stands in for the
executable's write between the two calls.  What is proved:

* every villager-changing row -- Grant Youth, Grant Full Mastery, Grant Running (a Running dislike cleared for
  free included), Set Age to 18, Full Heal / Cure All, Grant Running / Full Mastery to All, All Villagers are
  Exactly 18, both Equal Division of Labor rows, Clear All Skill Preferences and both Check Highest Skill rows --
  begins when the player confirms and ends with its own name when its result says it ran;
* Island Event, Barrel of Babies, the two doublers (bought or removed) and Complete / Reset All Collections:
  one "Village changed" record each;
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

try:
    import test_head_look as hl  # noqa: E402
    from sex_change_origins_emulation import GAMES, Village  # noqa: E402
    from test_logs_everything import WriteVillageRecord  # noqa: E402
    HAVE = hl.HAVE_EMULATOR and hl.stock_path(2).is_file() and GAMES[2]["dll"].is_file()
except ImportError:  # pragma: no cover - environment dependent
    HAVE = False

WORLD_PTR = 0x4997BC
TECH, DOUBLERS, SPEED, POOL, COLLECTIBLES, SLOT_FIELD = 0x2EADC, 0x2EAE8, 0x2EB08, 0x305A4, 0x2E720, 0x30378
EPOCH = 0x4950F0
FIRE_GOAL = 0x4257A0
AGE, HEALTH, SICK, LIKES, DISLIKES, SKILLS, PREF = 0x530, 0x52C, 0x53C, 0x5F0, 0x6E8, 0x7E4, 0x7F8
KEPT = 0x800                                         # the record's bytes the stub compares (all the above)
IDOK, IDCANCEL = 1, 2
VILLAGE, TIME_WARP = 24, 25
STORY = 0x74000000
WM_COMMAND = 0x111
CLEAR_PREFS, HIGHEST_PARENTING, HIGHEST_NO_PARENTING = 1014, 1015, 1016
SUCCESS, NO_CHANGE, INSUFFICIENT, INVALID, NO_SLOT, REMOVED, POP_FULL, DISLIKE_ONLY = 0, 1, 2, 3, 4, 5, 7, 8


class Game:
    """The Lost Children with its Origins companion, a village of two living villagers, and (unless `parentage`
    is False) the Parentage Export's change-log exports recorded in `calls`."""

    def __init__(self, parentage: bool = True):
        self.v = Village(2, hl.stock_exe(2))
        self.p = p = self.v.p
        self.calls: list[tuple] = []
        self.kept: bytes | None = None
        p.api_handlers["GetForegroundWindow"] = lambda q: (0x1234, 0)
        if parentage:
            WriteVillageRecord(p, {"VillagerChangesBegin": self._begin, "VillagerChangesEnd": self._end,
                                   "WriteVillageWideRecord": self._wide})
        # The village object, large enough for the Time Warp's record pool at +0x305A4.
        self.world = p.alloc(0x31000)
        p.put32(self.world + SLOT_FIELD, self.v.slot)
        p.put32(WORLD_PTR, self.world)
        p.put32(self.world + POOL, self.v.records)
        p.put32(self.world + TECH, 5_000_000)
        p.put32(self.world + SPEED, 6)
        self.goals: list[int] = []
        p.stub(FIRE_GOAL, lambda q: (self.goals.append(q.arg(0)) or 1, 8))
        for i, name in enumerate(("Kai", "Lani")):
            r = self.v.villager(i, name, 1 + i)
            p.put32(r + HEALTH, 100)
            p.put32(r + AGE, 800)
            p.put32(r + AGE + 4, 800)
            p.write(r + LIKES, struct.pack("<62i", 3, *[-1] * 61))
            p.write(r + DISLIKES, struct.pack("<62i", *[-1] * 62))
            p.write(r + SKILLS, struct.pack("<5i", 10, 20, 30, 40, 50))
            p.put32(r + PREF, 1)
        self.kai = self.v.record(0)

    # ---- the Parentage Export, stubbed ----------------------------------
    def _begin(self, q):
        self.calls.append(("begin", q.arg(0)))
        self.kept = self.p.read(self.kai, KEPT)
        return 1, 4

    def _end(self, q):
        now = self.p.read(self.kai, KEPT)
        self.calls.append(("end", q.arg(0), q.cstring(q.arg(1)), self.kept is not None and self.kept != now))
        self.kept = None
        return 1, 8

    def _wide(self, q):
        self.calls.append(("wide", q.arg(0), q.arg(1), q.cstring(q.arg(2))))
        return 1, 12

    # ---- the game ---------------------------------------------------------
    def tech(self) -> int:
        return struct.unpack("<i", self.p.read(self.world + TECH, 4))[0]

    def confirm(self, action: int, answer: int = IDOK) -> int:
        self.p.message_answer = answer
        try:
            return self.p.export("ConfirmVV2Upgrade", action)
        finally:
            self.p.message_answer = IDOK

    def result(self, action: int, status: int, a: int = 0, b: int = 0) -> None:
        self.p.export("ShowVV2UpgradeResult", action, status, a, b, 0, 0)

    def now(self) -> int:
        return (self.p.FILETIME_NOW - 116444736000000000) // 10_000_000

    def open_tech_menu(self) -> tuple[int, int]:
        """The Tech menu opened once, with "VVFP Story Upgrades.dll" stubbed (not free): the dialog procedure and
        the story host table this companion hands the Story DLL."""
        p = self.p
        load, gpa = p.api_handlers.get("LoadLibraryExW"), p.api_handlers.get("GetProcAddress")
        found: dict[str, int] = {}

        def attach(q):
            found["host"] = q.arg(1)
            return 1, 8

        def story_load(q):
            if q.wstring(q.arg(0)).endswith("\\VVFP Story Upgrades.dll"):
                return STORY, 12
            return load(q) if load else (0, 12)

        def story_proc(q):
            if q.arg(0) != STORY:
                return gpa(q) if gpa else (0, 8)
            name = q.cstring(q.arg(1))
            at = p.alloc(0x10)
            p.stub(at, attach if name == "VvfpStoryAttachHost" else (lambda q: (0, 4)))
            return at, 8

        def dialog(q):
            found["proc"] = q.arg(3)
            return 0xFFFFFFFF, 20                      # the player closed the menu
        p.api_handlers["LoadLibraryExW"] = story_load
        p.api_handlers["GetProcAddress"] = story_proc
        p.api_handlers["DialogBoxParamA"] = dialog
        p.export("ShowVV2UpgradeMenuState", 0, 0)
        return found["proc"], found["host"]

    def buy_prefs(self, proc: int, button: int, answer: int = IDOK) -> int:
        self.p.message_answer = answer
        try:
            return self.p.call(proc, [0x5000, WM_COMMAND, button, 0])
        finally:
            self.p.message_answer = IDOK


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, The Lost Children's stock executable and the built "
                           "companion")
class VillagerRowsBeginAndEnd(unittest.TestCase):
    """Each row: one begin when confirmed (before the change), one end with its name after its result."""

    def check(self, g: Game, action: int, change, result, name: str) -> None:
        self.assertEqual(g.confirm(action), 1)
        self.assertEqual(g.calls, [("begin", 2)], f"{name}: begin when confirmed")
        change()                                       # the executable's write (none for the companion's rows)
        result()
        self.assertEqual(g.calls[1:], [("end", 2, name, True)],
                         f"{name}: one end, after the change, the copy taken before it")

    def test_villager_details_rows(self):
        cases = (
            (100, "Grant Youth", lambda g: g.p.put32(g.kai + AGE, 100)),
            (101, "Grant Full Mastery", lambda g: g.p.write(g.kai + SKILLS, struct.pack("<5i", *[100] * 5))),
            (102, "Grant Running", lambda g: g.p.put32(g.kai + LIKES + 4, 38)),
            (103, "Set Age to 18", lambda g: g.p.put32(g.kai + AGE, 360)),
        )
        for action, name, change in cases:
            with self.subTest(name):
                g = Game()
                self.check(g, action, lambda: change(g), lambda: g.result(action, SUCCESS), name)
                self.assertEqual(g.p.messages[-1], f"{name} completed.")

    def test_a_running_dislike_cleared_for_free_is_logged(self):
        g = Game()
        g.p.put32(g.kai + DISLIKES, 38)
        self.check(g, 102, lambda: g.p.put32(g.kai + DISLIKES, -1), lambda: g.result(102, DISLIKE_ONLY),
                   "Grant Running")

    def test_full_heal_cure_all(self):
        g = Game()
        g.p.put32(g.kai + HEALTH, 40)
        g.p.put32(g.kai + SICK, 1)
        self.check(g, 5, lambda: (g.p.put32(g.kai + HEALTH, 100), g.p.put32(g.kai + SICK, 0)),
                   lambda: g.p.export("ShowVV2CureResult", 1, 1), "Full Heal / Cure All")

    def test_the_companions_own_rows(self):
        cases = (
            (6, "Grant Running to All Villagers", lambda g: g.p.export("ApplyVV2RunningToAll", g.v.records)),
            (7, "Grant Full Mastery to All Villagers", lambda g: g.p.export("ApplyVV2MasteryToAll", g.v.records)),
            (8, "All Villagers are Exactly 18", lambda g: g.p.export("ApplyVV2AgeToAll", g.v.records)),
            (11, "Equal Division of Labor (Includes Parenting)",
             lambda g: g.p.export("ApplyVV2EqualDivision", g.v.records, 1)),
            (12, "Equal Division of Labor (No Parenting)",
             lambda g: g.p.export("ApplyVV2EqualDivision", g.v.records, 0)),
        )
        for action, name, apply in cases:
            with self.subTest(name):
                g = Game()
                if action >= 11:
                    g.p.put32(g.kai + PREF, 0)          # so Kai's seat is a change whatever it is
                self.check(g, action, lambda: None, lambda: self.assertEqual(apply(g), 1), name)

    def test_skill_preference_rows(self):
        for button, name in ((CLEAR_PREFS, "Clear All Skill Preferences"),
                             (HIGHEST_PARENTING, "Check Highest Skill (Includes Parenting)"),
                             (HIGHEST_NO_PARENTING, "Check Highest Skill (No Parenting)")):
            with self.subTest(name):
                g = Game()
                proc, _ = g.open_tech_menu()
                g.calls.clear()
                g.buy_prefs(proc, button)
                self.assertEqual(g.calls, [("begin", 2), ("end", 2, name, True)])
                self.assertEqual(g.tech(), 5_000_000 - (500_000 if button == CLEAR_PREFS else 1_000_000))

    def test_a_corrupted_skill_reset_with_no_other_change_is_logged(self):
        g = Game()
        g.p.put32(g.kai + PREF, 0)
        g.p.put32(g.v.record(1) + PREF, 0)
        g.p.put32(g.kai + SKILLS, 5000)                 # out of range: reset (skill_repair.h)
        proc, _ = g.open_tech_menu()
        g.calls.clear()
        g.buy_prefs(proc, CLEAR_PREFS)
        self.assertEqual(g.calls, [("begin", 2), ("end", 2, "Clear All Skill Preferences", True)])
        self.assertEqual(g.tech(), 5_000_000, "nothing else changed: nothing charged")


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, The Lost Children's stock executable and the built "
                           "companion")
class NothingEndsWithoutItsOwnResult(unittest.TestCase):
    def test_a_cancelled_confirmation_logs_nothing(self):
        g = Game()
        self.assertEqual(g.confirm(100, answer=IDCANCEL), 0)
        g.result(100, SUCCESS)
        self.assertEqual(g.calls, [], "cancelled: no begin, and a later result ends nothing")

    def test_a_cancel_forgets_the_row_confirmed_before_it(self):
        g = Game()
        g.confirm(100)
        g.confirm(100, answer=IDCANCEL)
        g.result(100, SUCCESS)
        self.assertEqual(g.calls, [("begin", 2)])

    def test_a_result_for_another_row_ends_nothing(self):
        g = Game()
        g.confirm(100)
        g.result(101, SUCCESS)                          # another Details row
        g.p.export("ShowVV2CureResult", 1, 1)           # a Tech row's result
        g.result(1, SUCCESS)                            # the Tech screen's Island Event
        self.assertEqual(g.calls, [("begin", 2)])

    def test_no_change_and_refused_results_end_nothing_and_forget_the_row(self):
        g = Game()
        g.confirm(6)
        g.p.put32(g.kai + LIKES + 4, 38)
        g.p.put32(g.v.record(1) + LIKES + 4, 38)
        self.assertEqual(g.p.export("ApplyVV2RunningToAll", g.v.records), 0, "everyone already likes Running")
        g.p.put32(g.kai + LIKES + 4, -1)
        g.p.export("ApplyVV2RunningToAll", g.v.records)   # a later run without its own confirmation
        g.confirm(103)
        g.result(103, NO_CHANGE)
        g.result(103, SUCCESS)
        g.confirm(5)
        g.result(5, INSUFFICIENT)                       # the cure's afford check
        g.p.export("ShowVV2CureResult", 1, 1)
        g.confirm(102)
        g.result(102, NO_SLOT)
        g.result(102, SUCCESS)
        self.assertEqual(g.calls, [("begin", 2)] * 4)

    def test_an_equal_division_with_nobody_eligible_ends_nothing(self):
        g = Game()
        g.confirm(11)
        g.p.write(g.kai + 0x30, b"\0")
        g.p.write(g.v.record(1) + 0x30, b"\0")
        self.assertEqual(g.p.export("ApplyVV2EqualDivision", g.v.records, 1), 0)
        self.assertEqual(g.calls, [("begin", 2)])

    def test_cancelled_and_refused_skill_preference_rows_log_nothing(self):
        g = Game()
        proc, _ = g.open_tech_menu()
        g.calls.clear()
        g.buy_prefs(proc, CLEAR_PREFS, answer=IDCANCEL)
        self.assertEqual(g.calls, [], "cancelled")
        g.p.put32(g.world + TECH, 10)
        g.buy_prefs(proc, CLEAR_PREFS)
        self.assertEqual(g.calls, [], "not enough tech points")
        self.assertEqual(g.p.messages[-1], "Not enough tech points.")

    def test_a_skill_preference_row_with_nothing_to_change_ends_nothing(self):
        g = Game()
        g.p.put32(g.kai + PREF, 0)
        g.p.put32(g.v.record(1) + PREF, 0)
        proc, _ = g.open_tech_menu()
        g.calls.clear()
        g.buy_prefs(proc, CLEAR_PREFS)
        self.assertEqual(g.calls, [("begin", 2)], "no end: nothing ran")


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, The Lost Children's stock executable and the built "
                           "companion")
class VillageRowsWriteVillageChanged(unittest.TestCase):
    def test_island_event_and_barrel_of_babies(self):
        for action, name in ((1, "Island Event"), (2, "Barrel of Babies")):
            with self.subTest(name):
                g = Game()
                g.confirm(action)
                self.assertEqual(g.calls, [], "no villager copy for a village row")
                g.p.put32(g.world + TECH, 4_700_000)    # the executable's charge
                g.result(action, SUCCESS)
                self.assertEqual(g.calls, [("wide", 2, VILLAGE,
                                            f"  {name}: on its way\n  Tech points: 5000000 -> 4700000\n"
                                            f"  Changed by: {name}\n")])

    def test_the_doublers_bought_and_removed(self):
        for action, bit, name in ((3, 1, "Tech Point Doubler"), (4, 2, "Food Point Doubler")):
            with self.subTest(name):
                g = Game()
                g.confirm(action)
                g.p.put32(g.world + DOUBLERS, bit)
                g.p.put32(g.world + TECH, 4_500_000)
                g.result(action, SUCCESS)
                g.p.put32(g.world + DOUBLERS, 0)         # the removal: no confirmation, no charge
                g.result(action, REMOVED)
                self.assertEqual(g.calls, [
                    ("wide", 2, VILLAGE, f"  {name}: off -> on\n  Tech points: 5000000 -> 4500000\n"
                                         f"  Changed by: {name}\n"),
                    ("wide", 2, VILLAGE, f"  {name}: on -> off\n  Changed by: {name}\n"),
                ])
                self.assertEqual(g.p.messages[-1], f"{name} was removed. No refund was issued.")

    def test_free_upgrades_leave_out_the_unchanged_tech_points(self):
        g = Game()
        g.confirm(3)
        g.p.put32(g.world + DOUBLERS, 1)
        g.result(3, SUCCESS)
        self.assertEqual(g.calls, [("wide", 2, VILLAGE,
                                    "  Tech Point Doubler: off -> on\n  Changed by: Tech Point Doubler\n")])

    def test_complete_and_reset_all_collections(self):
        g = Game()
        g.p.write(g.world + COLLECTIBLES, b"\1" * 10 + b"\0" * 38)
        g.p.write(g.world + 0x20F, b"\1\1\0\0\0")       # two collection goals pending
        g.confirm(9)
        self.assertEqual(g.p.export("ApplyVV2Collections", g.world, 9), 1)
        self.assertEqual(len(g.goals), 2)
        g.confirm(10)
        self.assertEqual(g.p.export("ApplyVV2Collections", g.world, 10), 1)
        self.assertEqual(g.calls, [
            ("wide", 2, VILLAGE, "  Collectibles found: 10 -> 48\n  Collection goals triggered: 2\n"
                                 "  Tech points: 5000000 -> 4000000\n  Changed by: Complete All Collections\n"),
            ("wide", 2, VILLAGE, "  Collectibles found: 48 -> 0\n  Tech points: 5000000 -> 4000000\n"
                                 "  Changed by: Reset All Collections\n"),
        ], "the Tech menu charges the 1,000,000 after the export returns")
        self.assertEqual(g.p.messages[-1], "Cleared all 48 collectibles.")

    def test_collections_with_nothing_to_change_log_nothing(self):
        g = Game()
        g.p.write(g.world + 0x20F, b"\1" * 5)
        g.confirm(10)
        self.assertEqual(g.p.export("ApplyVV2Collections", g.world, 10), 0)
        self.assertEqual(g.calls, [])

    def test_a_village_row_without_its_result_logs_nothing(self):
        g = Game()
        g.confirm(1)                                     # then "Not enough tech points." from the executable
        g.result(2, POP_FULL)                            # the Barrel's population refusal
        g.confirm(4, answer=IDCANCEL)
        g.result(4, SUCCESS)
        self.assertEqual(g.calls, [])


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, The Lost Children's stock executable and the built "
                           "companion")
class TimeWarpWritesOneTimeWarpRecord(unittest.TestCase):
    def test_time_warp(self):
        for speed, years, word in ((10, 3, "slow"), (6, 6, "normal"), (3, 12, "fast")):
            with self.subTest(word):
                g = Game()
                g.p.put32(g.world + SPEED, speed)
                g.p.put32(EPOCH, g.now() - 5000)
                self.assertEqual(g.p.export("ShowVV2TimeWarp", g.world, 50_000), 1)
                delta = years * 20 * 60 * speed
                self.assertEqual(g.calls, [("wide", 2, TIME_WARP,
                                            f"  Time: {years} years ({word} speed)\n"
                                            f"  World clock: 5000 -> {5000 + delta} (seconds)\n"
                                            "  Changed by: Time Warp\n")], "one record, no begin/end")
                self.assertEqual(g.p.u32(EPOCH), g.now() - 5000 - delta)
                self.assertEqual(g.p.u32(g.kai + AGE), 800 + years * 20)

    def test_cancelled_paused_and_unaffordable_warps_log_nothing(self):
        g = Game()
        g.p.message_answer = IDCANCEL
        self.assertEqual(g.p.export("ShowVV2TimeWarp", g.world, 50_000), 0)
        g.p.message_answer = IDOK
        g.p.put32(g.world + SPEED, 999)
        self.assertEqual(g.p.export("ShowVV2TimeWarp", g.world, 50_000), 2)
        g.p.put32(g.world + SPEED, 6)
        g.p.put32(g.world + TECH, 10)
        self.assertEqual(g.p.export("ShowVV2TimeWarp", g.world, 50_000), 2)
        self.assertEqual(g.calls, [])

    def test_each_time_skip_step(self):
        g = Game()
        _, host = g.open_tech_menu()
        step = g.p.u32(host + 20)                        # vvfp_story_host.time_skip_step
        g.calls.clear()
        g.p.put32(g.world + SPEED, 3)
        g.p.put32(EPOCH, g.now() - 100)
        self.assertEqual(g.p.call(step, [30]), 12)
        self.assertEqual(g.p.call(step, [5]), 5)
        self.assertEqual(g.calls, [
            ("wide", 2, TIME_WARP, "  Time: 12 years (fast speed)\n  World clock: 100 -> 43300 (seconds)\n"
                                   "  Changed by: Choose Time Skip Amount\n"),
            ("wide", 2, TIME_WARP, "  Time: 5 years (fast speed)\n  World clock: 43300 -> 61300 (seconds)\n"
                                   "  Changed by: Choose Time Skip Amount\n"),
        ])
        g.p.put32(g.world + SPEED, 999)
        self.assertEqual(g.p.call(step, [5]), 0xFFFFFFFF, "paused: no step")
        self.assertEqual(len(g.calls), 2)


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, The Lost Children's stock executable and the built "
                           "companion")
class WithoutTheParentageExport(unittest.TestCase):
    """No "VVFP Parentage Export.dll": every row works exactly as before."""

    def test_every_row_still_works(self):
        g = Game(parentage=False)
        proc, host = g.open_tech_menu()                  # first: the story stub is loaded once
        self.assertEqual(g.confirm(100), 1)
        g.result(100, SUCCESS)
        self.assertEqual(g.p.messages[-1], "Grant Youth completed.")
        self.assertEqual(g.confirm(4), 1)
        g.result(4, SUCCESS)
        g.result(4, REMOVED)
        self.assertEqual(g.p.messages[-1], "Food Point Doubler was removed. No refund was issued.")
        g.p.export("ShowVV2CureResult", 1, 0)
        self.assertEqual(g.p.messages[-1],
                         "Cured sickness from 1 villager.\r\n\r\nRestored 0 villagers to full health.")
        self.assertEqual(g.confirm(7), 1)
        self.assertEqual(g.p.export("ApplyVV2MasteryToAll", g.v.records), 1)
        self.assertEqual(g.p.u32(g.kai + SKILLS), 100)
        self.assertEqual(g.confirm(9), 1)
        self.assertEqual(g.p.export("ApplyVV2Collections", g.world, 9), 1)
        g.p.put32(EPOCH, g.now() - 5000)
        self.assertEqual(g.p.export("ShowVV2TimeWarp", g.world, 50_000), 1)
        self.assertEqual(g.p.messages[-1], "Advanced 6 years.")
        self.assertEqual(g.p.u32(g.kai + AGE), 920)
        self.assertEqual(g.tech(), 4_950_000)
        g.buy_prefs(proc, CLEAR_PREFS)
        self.assertEqual(g.p.u32(g.kai + PREF), 0)
        self.assertEqual(g.tech(), 4_450_000)
        self.assertEqual(g.p.call(g.p.u32(host + 20), [6]), 6)
        self.assertEqual(g.calls, [])


if __name__ == "__main__":
    unittest.main()
