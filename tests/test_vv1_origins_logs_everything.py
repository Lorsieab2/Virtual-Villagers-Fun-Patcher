"""A New Home's Origins upgrades log everything they change (the owner, 2026-12-06: "everything is important and
must be logged for everything in all vv and vf games").

Runs the shipped "VVFP VV1 Origins Icons.dll" in the emulator (tests/story_emulator.py, the village of
tests/sex_change_origins_emulation.py) with "VVFP Parentage Export.dll" stubbed as a companion finds it
(tests/test_logs_everything.py WriteVillageRecord): its VillagerChangesBegin / VillagerChangesEnd /
WriteVillageWideRecord calls are recorded, and VillagerChangesBegin keeps a copy of the first villager's record
so each case proves the copy was taken BEFORE the change and the end came AFTER it.

The executable does most rows (its menu code calls ShowOriginsPermanentChangeConfirm, makes the change and then
calls the row's result export); here the test stands in for the executable's write between the two calls.  What
is proved:

* every villager-changing row -- Grant Youth, Grant Full Mastery, Grant Running (a Running dislike cleared for
  free included), Set Age to 18, Full Heal / Cure All, Grant Running / Full Mastery to All, All Villagers are
  Exactly 18, both Equal Division of Labor rows, Clear All Skill Preferences and both Check Highest Skill rows --
  begins when the player confirms and ends with its own name when its result says it ran;
* Island Event, Barrel of Babies and the two doublers (bought or removed): one "Village changed" record each;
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
    HAVE = hl.HAVE_EMULATOR and hl.stock_path(1).is_file() and GAMES[1]["dll"].is_file()
except ImportError:  # pragma: no cover - environment dependent
    HAVE = False

WORLD_PTR = 0x48AEDC
TECH, TECH_DOUBLER, FOOD_DOUBLER, SPEED, VILLAGERS = 0xA2FC, 0x9E90, 0x9E94, 0xA318, 0xADE8
EPOCH = 0x4860F0
AGE, HEALTH, LIKES, DISLIKES, SICK, PREF = 0x348, 0x344, 0x398, 0x3A8, 0x354, 0x3D0
SKILLS = 0x3BC
IDOK, IDCANCEL = 1, 2
VILLAGE, TIME_WARP = 24, 25
STORY = 0x74000000
WM_COMMAND = 0x111
CLEAR_PREFS, HIGHEST_PARENTING, HIGHEST_NO_PARENTING = 1012, 1013, 1014


class Game:
    """A New Home with its Origins companion, a village of two living villagers, and (unless `parentage` is
    False) the Parentage Export's change-log exports recorded in `calls`."""

    def __init__(self, parentage: bool = True):
        self.v = Village(1, hl.stock_exe(1))
        self.p = p = self.v.p
        self.calls: list[tuple] = []
        self.kept: bytes | None = None
        p.api_handlers["GetForegroundWindow"] = lambda q: (0x1234, 0)
        if parentage:
            WriteVillageRecord(p, {"VillagerChangesBegin": self._begin, "VillagerChangesEnd": self._end,
                                   "WriteVillageWideRecord": self._wide})
        self.world = p.u32(WORLD_PTR)
        p.put32(self.world + VILLAGERS, self.v.records)
        p.put32(self.world + TECH, 5_000_000)
        p.put32(self.world + SPEED, 6)
        for i, name in enumerate(("Kai", "Lani")):
            r = self.v.villager(i, name, 1 + i)
            p.put32(r + HEALTH, 100)
            p.put32(r + AGE, 800)
            p.write(r + LIKES, struct.pack("<4i", 3, -1, -1, -1))
            p.write(r + DISLIKES, struct.pack("<4i", -1, -1, -1, -1))
            p.put32(r + PREF, 1)
        self.kai = self.v.record(0)

    # ---- the Parentage Export, stubbed ----------------------------------
    def _begin(self, q):
        self.calls.append(("begin", q.arg(0)))
        self.kept = self.p.read(self.kai, 0x3D8)
        return 1, 4

    def _end(self, q):
        now = self.p.read(self.kai, 0x3D8)
        self.calls.append(("end", q.arg(0), q.cstring(q.arg(1)), self.kept is not None and self.kept != now))
        self.kept = None
        return 1, 8

    def _wide(self, q):
        self.calls.append(("wide", q.arg(0), q.arg(1), q.cstring(q.arg(2))))
        return 1, 12

    # ---- the game ---------------------------------------------------------
    def tech(self) -> int:
        return struct.unpack("<i", self.p.read(self.world + TECH, 4))[0]

    def confirm(self, is_detail: int, row: int, cost: int = 1_000_000, answer: int = IDOK) -> int:
        self.p.message_answer = answer
        try:
            return self.p.export("ShowOriginsPermanentChangeConfirm", is_detail, row, cost)
        finally:
            self.p.message_answer = IDOK

    def row_message(self, is_detail: int, row: int, status: int) -> None:
        self.p.export("ShowOriginsRowMessage", is_detail, row, status)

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
        p.export("ShowOriginsUpgradeMenu", 0, 0)
        return found["proc"], found["host"]

    def buy_prefs(self, proc: int, button: int, answer: int = IDOK) -> int:
        self.p.message_answer = answer
        try:
            return self.p.call(proc, [0x5000, WM_COMMAND, button, 0])
        finally:
            self.p.message_answer = IDOK


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, A New Home's stock executable and the built companion")
class VillagerRowsBeginAndEnd(unittest.TestCase):
    """Each row: one begin when confirmed (before the change), one end with its name after its result."""

    def check(self, g: Game, is_detail: int, row: int, change, result, name: str) -> None:
        self.assertEqual(g.confirm(is_detail, row), 1)
        self.assertEqual(g.calls, [("begin", 1)], f"{name}: begin when confirmed")
        change()                                       # the executable's write
        result()
        self.assertEqual(g.calls[1:], [("end", 1, name, True)],
                         f"{name}: one end, after the change, the copy taken before it")

    def test_villager_details_rows(self):
        cases = (
            (0, "Grant Youth", lambda g: g.p.put32(g.kai + AGE, 100)),
            (1, "Grant Full Mastery", lambda g: g.p.write(g.kai + SKILLS, struct.pack("<5i", *[100] * 5))),
            (2, "Grant Running", lambda g: g.p.put32(g.kai + LIKES + 4, 38)),
            (3, "Set Age to 18", lambda g: g.p.put32(g.kai + AGE, 360)),
        )
        for row, name, change in cases:
            with self.subTest(name):
                g = Game()
                self.check(g, 1, row, lambda: change(g), lambda: g.row_message(1, row, 0), name)
                self.assertEqual(g.p.messages[-1], f"{name} completed.")

    def test_a_running_dislike_cleared_for_free_is_logged(self):
        g = Game()
        g.p.put32(g.kai + DISLIKES, 38)
        self.check(g, 1, 2, lambda: g.p.put32(g.kai + DISLIKES, -1), lambda: g.row_message(1, 2, 5),
                   "Grant Running")

    def test_tech_rows(self):
        def counts(g):
            male, female = g.p.alloc(20), g.p.alloc(20)
            g.p.write(male, struct.pack("<5i", 1, 0, 0, 0, 0))
            g.p.write(female, struct.pack("<5i", 0, 1, 0, 0, 0))
            return male, female

        def equal(g, parenting):
            male, female = counts(g)
            g.p.export("ShowOriginsEqualDivisionResult", 2, 0, parenting, male, female, 0)

        cases = (
            (5, "Full Heal / Cure All", lambda g: g.p.put32(g.kai + HEALTH, 100) or g.p.write(g.kai + SICK, b"\0"),
             lambda g: g.p.export("ShowOriginsCureResult", 1, 1), lambda g: g.p.put32(g.kai + HEALTH, 40)),
            (6, "Grant Running to All Villagers", lambda g: g.p.put32(g.kai + LIKES + 4, 38),
             lambda g: g.p.export("ShowOriginsVillageWideResult", 6, 2, 0, 0, 0), None),
            (7, "Grant Full Mastery to All Villagers",
             lambda g: g.p.write(g.kai + SKILLS, struct.pack("<5i", *[100] * 5)),
             lambda g: g.p.export("ShowOriginsMasteryResult", 2, 0), None),
            (8, "All Villagers are Exactly 18", lambda g: g.p.put32(g.kai + AGE, 360),
             lambda g: g.p.export("ShowOriginsAgeResult", 2, 0, 0), None),
            (9, "Equal Division of Labor (Includes Parenting)", lambda g: g.p.put32(g.kai + PREF, 4),
             lambda g: equal(g, 1), None),
            (10, "Equal Division of Labor (No Parenting)", lambda g: g.p.put32(g.kai + PREF, 4),
             lambda g: equal(g, 0), None),
        )
        for row, name, change, result, setup in cases:
            with self.subTest(name):
                g = Game()
                if setup:
                    setup(g)
                self.check(g, 0, row, lambda: change(g), lambda: result(g), name)

    def test_skill_preference_rows(self):
        for button, name, setup in (
                (CLEAR_PREFS, "Clear All Skill Preferences", None),
                (HIGHEST_PARENTING, "Check Highest Skill (Includes Parenting)",
                 lambda g: g.p.put32(g.kai + 0x3C0, 50)),
                (HIGHEST_NO_PARENTING, "Check Highest Skill (No Parenting)",
                 lambda g: g.p.put32(g.kai + 0x3C0, 50))):
            with self.subTest(name):
                g = Game()
                if setup:
                    setup(g)
                proc, _ = g.open_tech_menu()
                g.calls.clear()
                g.buy_prefs(proc, button)
                self.assertEqual(g.calls, [("begin", 1), ("end", 1, name, True)])
                self.assertEqual(g.tech(), 5_000_000 - (500_000 if button == CLEAR_PREFS else 1_000_000))

    def test_a_corrupted_skill_reset_with_no_other_change_is_logged(self):
        g = Game()
        g.p.put32(g.kai + PREF, 0)
        g.p.put32(g.v.record(1) + PREF, 0)
        g.p.put32(g.kai + SKILLS, 5000)                 # out of range: reset to 100 (skill_repair.h)
        proc, _ = g.open_tech_menu()
        g.calls.clear()
        g.buy_prefs(proc, CLEAR_PREFS)
        self.assertEqual(g.calls, [("begin", 1), ("end", 1, "Clear All Skill Preferences", True)])
        self.assertEqual(g.tech(), 5_000_000, "nothing else changed: nothing charged")


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, A New Home's stock executable and the built companion")
class NothingEndsWithoutItsOwnResult(unittest.TestCase):
    def test_a_cancelled_confirmation_logs_nothing(self):
        g = Game()
        self.assertEqual(g.confirm(1, 0, answer=IDCANCEL), 0)
        g.row_message(1, 0, 0)
        self.assertEqual(g.calls, [], "cancelled: no begin, and a later result ends nothing")

    def test_a_cancel_forgets_the_row_confirmed_before_it(self):
        g = Game()
        g.confirm(1, 0)
        g.confirm(1, 0, answer=IDCANCEL)
        g.row_message(1, 0, 0)
        self.assertEqual(g.calls, [("begin", 1)])

    def test_a_result_for_another_row_ends_nothing(self):
        g = Game()
        g.confirm(1, 0)
        g.row_message(1, 1, 0)                          # another Details row
        g.p.export("ShowOriginsMasteryResult", 1, 0)    # a Tech row's result
        g.row_message(0, 0, 0)                          # the Tech screen's row 0
        self.assertEqual(g.calls, [("begin", 1)])

    def test_no_change_results_end_nothing_and_forget_the_row(self):
        g = Game()
        g.confirm(0, 6)
        g.row_message(0, 6, 1)                          # "Everyone already likes running..."
        g.p.export("ShowOriginsVillageWideResult", 6, 1, 0, 0, 0)
        g.confirm(1, 3)
        g.row_message(1, 3, 1)
        g.row_message(1, 3, 0)
        self.assertEqual(g.calls, [("begin", 1), ("begin", 1)])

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
        self.assertEqual(g.calls, [("begin", 1)], "no end: nothing ran")


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, A New Home's stock executable and the built companion")
class VillageRowsWriteVillageChanged(unittest.TestCase):
    def test_island_event_and_barrel_of_babies(self):
        for row, name in ((1, "Island Event"), (2, "Barrel of Babies")):
            with self.subTest(name):
                g = Game()
                g.confirm(0, row, 300_000)
                self.assertEqual(g.calls, [], "no villager copy for a village row")
                g.p.put32(g.world + TECH, 4_700_000)    # the executable's charge
                g.row_message(0, row, 0)
                self.assertEqual(g.calls, [("wide", 1, VILLAGE,
                                            f"  {name}: on its way\n  Tech points: 5000000 -> 4700000\n"
                                            f"  Changed by: {name}\n")])

    def test_the_doublers_bought_and_removed(self):
        for row, field, name in ((3, TECH_DOUBLER, "Tech Point Doubler"), (4, FOOD_DOUBLER, "Food Point Doubler")):
            with self.subTest(name):
                g = Game()
                g.confirm(0, row, 500_000)
                g.p.put32(g.world + field, 1)
                g.p.put32(g.world + TECH, 4_500_000)
                g.row_message(0, row, 0)
                g.p.put32(g.world + field, 0)            # remove_doubler: no confirmation, no charge
                g.row_message(0, row, 3)
                self.assertEqual(g.calls, [
                    ("wide", 1, VILLAGE, f"  {name}: off -> on\n  Tech points: 5000000 -> 4500000\n"
                                         f"  Changed by: {name}\n"),
                    ("wide", 1, VILLAGE, f"  {name}: on -> off\n  Changed by: {name}\n"),
                ])
                self.assertEqual(g.p.messages[-1], f"{name} was removed. No refund was issued.")

    def test_free_upgrades_leave_out_the_unchanged_tech_points(self):
        g = Game()
        g.confirm(0, 3, 0)
        g.p.put32(g.world + TECH_DOUBLER, 1)
        g.row_message(0, 3, 0)
        self.assertEqual(g.calls, [("wide", 1, VILLAGE,
                                    "  Tech Point Doubler: off -> on\n  Changed by: Tech Point Doubler\n")])

    def test_a_village_row_without_its_result_logs_nothing(self):
        g = Game()
        g.confirm(0, 1, 300_000)                         # then "Not enough tech points." from the executable
        g.row_message(0, 2, 4)                           # the Barrel's population refusal
        g.confirm(0, 4, 500_000, answer=IDCANCEL)
        g.row_message(0, 4, 0)
        self.assertEqual(g.calls, [])


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, A New Home's stock executable and the built companion")
class TimeWarpWritesOneTimeWarpRecord(unittest.TestCase):
    def test_time_warp(self):
        for speed, years, word in ((10, 3, "slow"), (6, 6, "normal"), (3, 12, "fast")):
            with self.subTest(word):
                g = Game()
                g.p.put32(g.world + SPEED, speed)
                g.p.put32(EPOCH, g.now() - 5000)
                self.assertEqual(g.p.export("ShowOriginsTimeWarp", g.world, 100_000), 1)
                delta = years * 20 * 60 * speed
                self.assertEqual(g.calls, [("wide", 1, TIME_WARP,
                                            f"  Time: {years} years ({word} speed)\n"
                                            f"  World clock: 5000 -> {5000 + delta} (seconds)\n"
                                            "  Changed by: Time Warp\n")], "one record, no begin/end")
                self.assertEqual(g.p.u32(EPOCH), g.now() - 5000 - delta)
                self.assertEqual(g.p.u32(g.kai + AGE), 800 + years * 20)

    def test_cancelled_paused_and_unaffordable_warps_log_nothing(self):
        g = Game()
        g.p.message_answer = IDCANCEL
        self.assertEqual(g.p.export("ShowOriginsTimeWarp", g.world, 100_000), 0)
        g.p.message_answer = IDOK
        g.p.put32(g.world + SPEED, 999)
        self.assertEqual(g.p.export("ShowOriginsTimeWarp", g.world, 100_000), 2)
        g.p.put32(g.world + SPEED, 6)
        g.p.put32(g.world + TECH, 10)
        self.assertEqual(g.p.export("ShowOriginsTimeWarp", g.world, 100_000), 2)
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
            ("wide", 1, TIME_WARP, "  Time: 12 years (fast speed)\n  World clock: 100 -> 43300 (seconds)\n"
                                   "  Changed by: Choose Time Skip Amount\n"),
            ("wide", 1, TIME_WARP, "  Time: 5 years (fast speed)\n  World clock: 43300 -> 61300 (seconds)\n"
                                   "  Changed by: Choose Time Skip Amount\n"),
        ])
        g.p.put32(g.world + SPEED, 999)
        self.assertEqual(g.p.call(step, [5]), 0xFFFFFFFF, "paused: no step")
        self.assertEqual(len(g.calls), 2)


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, A New Home's stock executable and the built companion")
class WithoutTheParentageExport(unittest.TestCase):
    """No "VVFP Parentage Export.dll": every row works exactly as before."""

    def test_every_row_still_works(self):
        g = Game(parentage=False)
        self.assertEqual(g.confirm(1, 0), 1)
        g.row_message(1, 0, 0)
        self.assertEqual(g.p.messages[-1], "Grant Youth completed.")
        self.assertEqual(g.confirm(0, 4, 500_000), 1)
        g.row_message(0, 4, 0)
        g.row_message(0, 4, 3)
        self.assertEqual(g.p.messages[-1], "Food Point Doubler was removed. No refund was issued.")
        g.p.export("ShowOriginsCureResult", 1, 0)
        self.assertEqual(g.p.messages[-1], "Cured sickness from 1 villager.\r\n\r\nRestored 0 villagers to full health.")
        g.p.put32(EPOCH, g.now() - 5000)
        self.assertEqual(g.p.export("ShowOriginsTimeWarp", g.world, 100_000), 1)
        self.assertEqual(g.p.messages[-1], "Advanced 6 years.")
        self.assertEqual(g.p.u32(g.kai + AGE), 920)
        self.assertEqual(g.tech(), 4_900_000)
        proc, host = g.open_tech_menu()
        g.buy_prefs(proc, CLEAR_PREFS)
        self.assertEqual(g.p.u32(g.kai + PREF), 0)
        self.assertEqual(g.tech(), 4_400_000)
        self.assertEqual(g.p.call(g.p.u32(host + 20), [6]), 6)
        self.assertEqual(g.calls, [])


if __name__ == "__main__":
    unittest.main()
