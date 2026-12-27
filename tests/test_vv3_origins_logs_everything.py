"""The Secret City's Origins upgrades log everything they change (the owner, 2026-12-06: "everything is important
and must be logged for everything in all vv and vf games").  The same records, in the same words, as A New Home's
(tests/test_vv1_origins_logs_everything.py).

Runs the built "VVFP VV3 Full Mastery Candidate.dll" (shipped as "VVFP Origins Icons.dll") beside the stock
executable in the emulator (tests/story_emulator.py), with a small village in the game's own record table and
"VVFP Parentage Export.dll" stubbed as a companion finds it (tests/test_logs_everything.py WriteVillageRecord):
its VillagerChangesBegin / VillagerChangesEnd / WriteVillageWideRecord calls are recorded, and
VillagerChangesBegin keeps a copy of the first villager's record so each case proves the copy was taken BEFORE
the change and the end came AFTER it.

The Secret City's Upgrades menu is this companion's dialog: the player's OK on a row ends the dialog with it,
and the executable's payload then makes the change.  Here the dialog procedure itself is run (WM_INITDIALOG, the
Buy click and the OK), the menu export returns the confirmed row, and the test stands in for the payload's write.
Rows whose result the payload shows itself (the Villager Details rows, Full Heal / Cure All, the Collections
rows) are settled by the companion's thread timer -- fired here by hand -- or, for a Villager Details or
Collections row, at the menu's next opening.  A Villager Details row writes only the villager it changed
(VillagerChangesEndSlots): another villager's everyday change before the settle is never the row's.

What is proved:

* every villager-changing row -- Grant Youth, Grant Full Mastery, Grant Running (a Running dislike cleared for
  free included), Set Age to 18, Full Heal / Cure All, Grant Running / Full Mastery to All, All Villagers are
  Exactly 18, both Equal Division of Labor rows, Clear All Skill Preferences and both Check Highest Skill rows --
  begins when the player confirms and ends with its own name once it has run;
* Island Event, Barrel of Babies, the two doublers (bought or removed) and Complete / Reset All Collections:
  one "Village changed" record each;
* Time Warp and each Choose Time Skip Amount step: one "Time warp" record with the world clock before -> after;
* Both Factions: Nature and Magic: each level of the second faction is one "Village changed" record;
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

DLL = ROOT / "data" / "candidates" / "VVFP VV3 Full Mastery Candidate.dll"

try:
    import test_head_look as hl  # noqa: E402
    from story_emulator import Process  # noqa: E402
    from test_logs_everything import WriteVillageRecord  # noqa: E402
    HAVE = hl.HAVE_EMULATOR and hl.stock_path(3).is_file() and DLL.is_file()
except ImportError:  # pragma: no cover - environment dependent
    HAVE = False

RECORDS, BOUND, STRIDE = 0x59E124, 0x42883A, 0x1F8C
TECH, DOUBLERS, FOUND = 0x582644, 0x5824D0, 0x58F438
MANAGER, SPEED, EPOCH, ADD_AGE = 0x4B309C, 0x12F20, 0x4A4210, 0x45C640
ACTIVE, AGE, SEX, NAME, HEALTH, SICK, SKILLS, PREF, LIKES, DISLIKES = (
    0xF10, 0xDC4, 0xDC8, 0xDD4, 0xE78, 0xE89, 0xEAC, 0xEC0, 0xFB4, 0xFC0)
IDOK, IDCANCEL = 1, 2
VILLAGE, TIME_WARP = 24, 25
WM_INITDIALOG, WM_COMMAND, WM_TIMER = 0x110, 0x111, 0x113
STATE_VILLAGER, STATE_VILLAGE_WIDE = 0x10000, 0x20000
STORY = 0x74000000
TIMER_ID = 77

# The user32 calls the menu's dialog makes, answered with nothing (name -> bytes of arguments popped).
QUIET = {"GetDlgItem": 8, "ShowWindow": 8, "SetDlgItemTextA": 12, "EnableWindow": 8, "GetWindowLongA": 8,
         "SetWindowLongA": 12, "GetClientRect": 8, "GetWindowRect": 8, "AdjustWindowRectEx": 16,
         "SetWindowPos": 28, "SetPropA": 12, "GetWindow": 8, "MonitorFromWindow": 8, "GetMonitorInfoA": 8,
         "SetForegroundWindow": 4, "MapWindowPoints": 16, "MapDialogRect": 8, "SendMessageA": 16,
         "SetWindowTextW": 8, "SetDlgItemTextW": 12, "GetActiveWindow": 0, "InvalidateRect": 12,
         "GetPropA": 8, "RemovePropA": 8, "SetWindowTextA": 8,
         # Both scroll bars on the menu (native/shared/scroll_both.h).
         "GetPropW": 8, "IsWindowUnicode": 4, "SetPropW": 12, "GetWindowLongW": 8, "GetSystemMetrics": 4,
         "GetMonitorInfoW": 8, "SetWindowLongW": 12, "ShowScrollBar": 12, "RemovePropW": 8,
         "RegisterWindowMessageW": 4, "PostMessageW": 16}


class Game:
    """The Secret City with its Origins companion, a village of two living villagers, and (unless `parentage` is
    False) the Parentage Export's change-log exports recorded in `calls`."""

    def __init__(self, parentage: bool = True, story: bool = False):
        self.p = p = Process(hl.stock_exe(3), DLL)
        self.calls: list[tuple] = []
        self.kept: bytes | None = None
        self.timers: list[tuple[int, int]] = []           # (id, procedure) set
        self.ended: int | None = None
        self.end_slots: list[int] = []                    # the slots each VillagerChangesEndSlot(s) named
        self.forgot = 0                                   # ends with no name: the copy forgotten, nothing written
        h = p.api_handlers
        for name, pop in QUIET.items():
            h[name] = lambda q, pop=pop: (0, pop)
        h["GetForegroundWindow"] = lambda q: (0x1234, 0)
        h["EndDialog"] = self._end_dialog
        h["SetTimer"] = self._set_timer
        h["KillTimer"] = self._kill_timer
        h["VirtualAlloc"] = lambda q: (0, 16)
        if parentage:
            WriteVillageRecord(p, {"VillagerChangesBegin": self._begin, "VillagerChangesEnd": self._end,
                                   "VillagerChangesEndSlot": self._end_slot,
                                   "VillagerChangesEndSlots": self._end_slots,
                                   "WriteVillageWideRecord": self._wide})
        p.mu.mem_map(0x6E0000, 0x1000)                     # the patch's own .vv3md page (pending flags, slot)
        p.put32(BOUND, 8)                                  # two villagers, room for a barrel
        p.put32(TECH, 5_000_000)
        self.world = p.alloc(0x13000)
        p.put32(MANAGER, self.world)
        p.put32(self.world + SPEED, 6)
        # The Barrel row's capacity, asked when the Tech menu is drawn: the living population, the population
        # technologies and the nature level.
        p.stub(0x45E8F0, lambda q: (2, 0))
        p.stub(0x42DE40, lambda q: (0, 4))
        p.stub(0x426FC0, lambda q: (0, 4))
        p.stub(ADD_AGE, lambda q: (q.put32(q.reg("ecx"), q.u32(q.reg("ecx")) + q.arg(0)) or 0, 4))
        for i, name in enumerate(("Kai", "Lani")):
            r = self.record(i)
            p.write(r + ACTIVE, b"\x01")
            p.write(r + SEX, bytes([i]))
            p.write(r + NAME, name.encode() + b"\0")
            p.put32(r + HEALTH, 100)
            p.put32(r + AGE, 800)
            p.write(r + LIKES, struct.pack("<3i", 3, -1, -1))
            p.write(r + DISLIKES, struct.pack("<3i", -1, -1, -1))
            p.put32(r + PREF, 1)
        self.kai = self.record(0)
        self.host = self._story() if story else 0
        self.proc = self._dialog_procedure()

    @staticmethod
    def record(i: int) -> int:
        return RECORDS + i * STRIDE

    # ---- the Parentage Export, stubbed ----------------------------------
    def _begin(self, q):
        self.calls.append(("begin", q.arg(0)))
        self.kept = self.p.read(self.kai, STRIDE)
        return 1, 4

    def _end(self, q):
        if q.arg(1) == 0:
            self.forgot += 1
            self.kept = None
            return 0, 8
        now = self.p.read(self.kai, STRIDE)
        self.calls.append(("end", q.arg(0), q.cstring(q.arg(1)), self.kept is not None and self.kept != now))
        self.kept = None
        return 1, 8

    def _end_slot(self, q):
        now = self.p.read(self.kai, STRIDE)
        self.calls.append(("end", q.arg(0), q.cstring(q.arg(1)), self.kept is not None and self.kept != now))
        self.end_slots.append(q.arg(2))
        self.kept = None
        return 1, 12

    def _end_slots(self, q):
        now = self.p.read(self.kai, STRIDE)
        self.calls.append(("end", q.arg(0), q.cstring(q.arg(1)), self.kept is not None and self.kept != now))
        self.end_slots.extend(struct.unpack(f"<{q.arg(3)}i", self.p.read(q.arg(2), 4 * q.arg(3))))
        self.kept = None
        return 1, 16

    def _wide(self, q):
        self.calls.append(("wide", q.arg(0), q.arg(1), q.cstring(q.arg(2))))
        return 1, 12

    # ---- the windows ------------------------------------------------------
    def _end_dialog(self, q):
        self.ended = q.arg(1)
        return 1, 8

    def _set_timer(self, q):
        self.timers.append((TIMER_ID, q.arg(3)))
        return TIMER_ID, 16

    def _kill_timer(self, q):
        self.timers = [t for t in self.timers if t[0] != q.arg(1)]
        return 1, 8

    def fire_timer(self) -> None:
        """The first message loop after the payload's write (its result box): the timer's procedure runs."""
        for tid, proc in list(self.timers):
            self.p.call(proc, [0, WM_TIMER, tid, 0])

    def _dialog_procedure(self) -> int:
        found: dict[str, int] = {}

        def dialog(q):
            found["proc"] = q.arg(3)
            return 0xFFFFFFFF, 20                          # the player closed the menu
        self.p.api_handlers["DialogBoxParamA"] = dialog
        self.p.export("ShowOriginsUpgradeMenuState", 0, 0)
        return found["proc"]

    # ---- the game ---------------------------------------------------------
    def tech(self) -> int:
        return struct.unpack("<i", self.p.read(TECH, 4))[0]

    def menu(self, is_detail: int, row: int, answer: int = IDOK, owned: int = 0) -> int:
        """The Upgrades menu opened, the row's Buy clicked and the confirmation answered: what the menu export
        hands the payload (the row, or -1)."""
        p = self.p
        state = (STATE_VILLAGER if is_detail else STATE_VILLAGE_WIDE) | owned
        p.call(self.proc, [0x5000, WM_INITDIALOG, 0, state])
        self.ended = None
        p.message_answer = answer
        try:
            p.call(self.proc, [0x5000, WM_COMMAND, 1000 + row, 0])
        finally:
            p.message_answer = IDOK
        value = 0xFFFFFFFF if self.ended is None else self.ended
        p.api_handlers["DialogBoxParamA"] = lambda q: (value, 20)
        got = p.export("ShowOriginsUpgradeMenuState", is_detail, owned)
        return got - (1 << 32) if got >= 1 << 31 else got

    def reopen(self) -> None:
        """The Villager Details payload's loop opens the menu again (the player then closes it)."""
        self.p.api_handlers["DialogBoxParamA"] = lambda q: (0xFFFFFFFF, 20)
        self.p.export("ShowOriginsUpgradeMenuState", 1, 0)

    def result(self, code: int) -> None:
        self.p.export("ShowOriginsUpgradeResult", code)

    def now(self) -> int:
        return (self.p.FILETIME_NOW - 116444736000000000) // 10_000_000

    def _story(self) -> int:
        """"VVFP Story Upgrades.dll" stubbed (not free), before the menu first loads it: the story host table
        this companion hands it."""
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
        p.api_handlers["LoadLibraryExW"] = story_load
        p.api_handlers["GetProcAddress"] = story_proc
        p.api_handlers["DialogBoxParamA"] = lambda q: (0xFFFFFFFF, 20)
        p.export("ShowOriginsUpgradeMenuState", 0, 0)
        return found["host"]


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, The Secret City's stock executable and the built companion")
class VillagerRowsBeginAndEnd(unittest.TestCase):
    """Each row: one begin when confirmed (before the change), one end with its name after it ran."""

    def confirm(self, g: Game, is_detail: int, row: int, name: str) -> None:
        self.assertEqual(g.menu(is_detail, row), row, f"{name}: the menu hands the payload the row")
        self.assertEqual(g.calls, [("begin", 3)], f"{name}: begin when confirmed")

    def test_villager_details_rows_end_when_the_menu_reopens(self):
        cases = (
            (0, "Grant Youth", lambda g: g.p.put32(g.kai + AGE, 100)),
            (1, "Grant Full Mastery", lambda g: g.p.write(g.kai + SKILLS, struct.pack("<5i", *[100] * 5))),
            (2, "Grant Running", lambda g: g.p.put32(g.kai + LIKES + 4, 38)),
            (3, "Set Age to 18", lambda g: g.p.put32(g.kai + AGE, 360)),
        )
        for row, name, change in cases:
            with self.subTest(name):
                g = Game()
                self.confirm(g, 1, row, name)
                change(g)                                   # the payload's write, then its own result box
                g.reopen()
                self.assertEqual(g.calls[1:], [("end", 3, name, True)])
                g.fire_timer()
                g.reopen()
                self.assertEqual(len(g.calls), 2, "settled once")

    def test_a_details_row_writes_only_the_villager_it_changed(self):
        """Review of #961: between the result and the settle the game goes on; Lani a year older and her health
        down must never be written as Kai's Grant Youth."""
        lani = Game.record(1)
        for settle in ("timer", "reopen"):
            with self.subTest(settle):
                g = Game()
                self.confirm(g, 1, 0, "Grant Youth")
                g.p.put32(g.kai + AGE, 100)                # the payload's write
                g.p.put32(lani + AGE, 801)                 # everyday life before the settle
                g.p.put32(lani + HEALTH, 90)
                g.fire_timer() if settle == "timer" else g.reopen()
                self.assertEqual(g.calls[1:], [("end", 3, "Grant Youth", True)])
                self.assertEqual(g.end_slots, [0], "Kai alone")

    def test_a_details_row_with_only_everyday_changes_writes_nothing(self):
        g = Game()
        self.confirm(g, 1, 0, "Grant Youth")
        g.p.put32(Game.record(1) + AGE, 801)               # only a year older: no villager the row changed
        g.p.put32(Game.record(1) + HEALTH, 90)
        g.fire_timer()
        self.assertEqual(g.calls[1:], [])
        self.assertEqual(g.forgot, 1, "the copy is forgotten")

    def test_every_details_row_writes_its_record_however_small_the_change(self):
        """The owner's 'everything must be logged' rule: the row knows how it changes its villager, so a change that
        looks everyday (a year younger, one year to 18, one skill 97 to 100) is still written -- while Lani ages."""
        lani = Game.record(1)
        cases = (
            (0, "Grant Youth", lambda g: g.p.put32(g.kai + AGE, 101), lambda g: g.p.put32(g.kai + AGE, 100)),
            (1, "Grant Full Mastery", lambda g: g.p.write(g.kai + SKILLS, struct.pack("<5i", 100, 100, 97, 100, 100)),
             lambda g: g.p.write(g.kai + SKILLS, struct.pack("<5i", *[100] * 5))),
            (2, "Grant Running", lambda g: None, lambda g: g.p.write(g.kai + DISLIKES, struct.pack("<3i", 3, -1, -1))),
            (3, "Set Age to 18", lambda g: g.p.put32(g.kai + AGE, 359), lambda g: g.p.put32(g.kai + AGE, 360)),
        )
        for row, name, before, change in cases:
            for settle in ("timer", "reopen"):
                with self.subTest(name=name, settle=settle):
                    g = Game()
                    before(g)
                    self.confirm(g, 1, row, name)
                    change(g)                               # the payload's write
                    g.p.put32(lani + AGE, 801)              # everyday life before the settle
                    g.fire_timer() if settle == "timer" else g.reopen()
                    self.assertEqual(g.calls[1:], [("end", 3, name, True)])
                    self.assertEqual(g.end_slots, [0], "Kai alone")

    def test_a_details_row_used_on_two_villagers_writes_both(self):
        """The owner's rule, 2026-12-07: when two villagers both changed as the row changes them before the
        settle, the player used it on both, and each is written -- never neither."""
        lani = Game.record(1)
        for settle in ("timer", "reopen"):
            with self.subTest(settle):
                g = Game()
                g.p.put32(lani + AGE, 359)
                self.confirm(g, 1, 3, "Set Age to 18")
                g.p.put32(g.kai + AGE, 360)                # Set Age to 18 on Kai...
                g.p.put32(lani + AGE, 360)                 # ...and on Lani, within one window
                g.fire_timer() if settle == "timer" else g.reopen()
                self.assertEqual(g.calls[1:], [("end", 3, "Set Age to 18", True)], "one pass")
                self.assertEqual(g.end_slots, [0, 1], "Kai and Lani")

    def test_full_heal_on_a_mildly_sick_villager_is_written(self):
        g = Game()
        g.p.put32(g.kai + HEALTH, 95)
        self.confirm(g, 0, 5, "Full Heal / Cure All")
        g.p.put32(g.kai + HEALTH, 100)                     # health up only
        g.fire_timer()
        self.assertEqual(g.calls[1:], [("end", 3, "Full Heal / Cure All", True)])
        self.assertEqual(g.end_slots, [])

    def test_a_village_wide_row_is_never_settled_at_the_next_opening(self):
        """Full Heal's timer missed: by the next opening the game has gone on, so nothing is written."""
        g = Game()
        g.p.put32(g.kai + HEALTH, 40)
        self.confirm(g, 0, 5, "Full Heal / Cure All")
        g.p.put32(g.kai + HEALTH, 100)
        g.reopen()
        self.assertEqual(g.calls[1:], [])
        self.assertEqual(g.forgot, 1)

    def test_villager_details_rows_end_in_the_payloads_result_box(self):
        g = Game()
        self.confirm(g, 1, 0, "Grant Youth")
        self.assertEqual(len(g.timers), 1, "the settle timer is set at the confirmation")
        g.p.put32(g.kai + AGE, 100)
        g.fire_timer()
        self.assertEqual(g.calls[1:], [("end", 3, "Grant Youth", True)])
        self.assertEqual(g.timers, [], "the timer is killed")
        g.reopen()
        self.assertEqual(len(g.calls), 2)

    def test_a_running_dislike_cleared_for_free_is_logged(self):
        g = Game()
        g.p.write(g.kai + LIKES, struct.pack("<3i", 3, 4, 5))
        g.p.put32(g.kai + DISLIKES, 38)
        self.confirm(g, 1, 2, "Grant Running")
        g.p.put32(g.kai + DISLIKES, -1)
        g.result(21)
        self.assertEqual(g.calls[1:], [("end", 3, "Grant Running", True)])
        self.assertTrue(g.p.messages[-1].startswith("This villager's Likes are full"))
        self.assertEqual(g.timers, [])

    def test_full_heal(self):
        g = Game()
        g.p.put32(g.kai + HEALTH, 40)
        g.p.write(g.kai + SICK, b"\x01")
        self.confirm(g, 0, 5, "Full Heal / Cure All")
        g.p.put32(g.kai + HEALTH, 100)
        g.p.write(g.kai + SICK, b"\x00")
        g.fire_timer()
        self.assertEqual(g.calls[1:], [("end", 3, "Full Heal / Cure All", True)])

    def test_village_wide_rows(self):
        cases = (
            (6, "Grant Running to All Villagers", lambda g: g.p.put32(g.kai + LIKES + 4, 38)),
            (7, "Grant Full Mastery to All Villagers",
             lambda g: g.p.write(g.kai + SKILLS, struct.pack("<5i", *[100] * 5))),
            (8, "All Villagers are Exactly 18", lambda g: g.p.put32(g.kai + AGE, 360)),
        )
        for row, name, change in cases:
            with self.subTest(name):
                g = Game()
                self.confirm(g, 0, row, name)
                self.assertNotEqual(g.p.export("PrepareOriginsVillageWide", row), 0)
                change(g)
                g.p.export("ShowOriginsVillageWideResult", row)
                self.assertEqual(g.calls[1:], [("end", 3, name, True)])
                self.assertEqual(g.timers, [])

    def test_equal_division_of_labor(self):
        for parenting, name in ((1, "Equal Division of Labor (Includes Parenting)"),
                                (0, "Equal Division of Labor (No Parenting)")):
            with self.subTest(name):
                g = Game()
                g.p.put32(g.kai + SKILLS + 4 * 4, 90)       # Kai is best at Building
                g.p.put32(g.kai + PREF, 2)
                self.assertEqual(g.menu(0, 12 - parenting), 12 - parenting)
                self.assertEqual(g.calls, [], "its own transaction begins it")
                self.assertEqual(g.p.export("EqualDivisionOfLabor", parenting), 2)
                self.assertEqual(g.calls, [("begin", 3), ("end", 3, name, True)])

    def test_skill_preference_rows(self):
        for row, name in ((14, "Clear All Skill Preferences"),
                          (15, "Check Highest Skill (Includes Parenting)"),
                          (16, "Check Highest Skill (No Parenting)")):
            with self.subTest(name):
                g = Game()
                g.p.put32(g.kai + SKILLS, 50)               # Kai's highest skill is Farming
                self.assertEqual(g.menu(0, row), -1, "run by the companion; the menu closes")
                self.assertEqual(g.calls, [("begin", 3), ("end", 3, name, True)])
                self.assertEqual(g.tech(), 5_000_000 - (500_000 if row == 14 else 1_000_000))

    def test_a_corrupted_skill_reset_with_no_other_change_is_logged(self):
        g = Game()
        g.p.put32(g.kai + PREF, -1)
        g.p.put32(g.record(1) + PREF, -1)
        g.p.put32(g.kai + SKILLS, 5000)                     # out of range: reset (skill_repair.h)
        g.menu(0, 14)
        self.assertEqual(g.calls, [("begin", 3), ("end", 3, "Clear All Skill Preferences", True)])
        self.assertEqual(g.tech(), 5_000_000, "nothing else changed: nothing charged")


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, The Secret City's stock executable and the built companion")
class NothingEndsWithoutItsOwnResult(unittest.TestCase):
    def test_a_cancelled_confirmation_logs_nothing(self):
        g = Game()
        self.assertEqual(g.menu(1, 0, answer=IDCANCEL), -1)
        g.p.put32(g.kai + AGE, 100)
        g.fire_timer()
        g.reopen()
        self.assertEqual(g.calls, [], "cancelled: no begin, and nothing later ends it")
        self.assertEqual(g.timers, [])

    def test_a_result_for_another_row_ends_nothing(self):
        g = Game()
        g.menu(1, 2)
        g.result(1)                                         # the Island Event's
        g.result(7)                                         # the Barrel's
        g.p.export("PrepareOriginsVillageWide", 6)
        g.p.export("ShowOriginsVillageWideResult", 6)       # a Tech row's
        self.assertEqual(g.calls, [("begin", 3)])

    def test_no_change_results_end_nothing(self):
        g = Game()
        g.p.put32(g.kai + LIKES + 4, 38)
        g.menu(1, 2)
        g.result(20)                                        # "This villager already likes Running."
        g.reopen()
        g.menu(0, 6)
        g.p.put32(g.record(1) + LIKES + 4, 38)
        self.assertEqual(g.p.export("PrepareOriginsVillageWide", 6), 0)
        g.p.export("ShowOriginsVillageWideResult", 6)       # "Everyone already likes running..."
        g.fire_timer()
        self.assertEqual(g.calls, [("begin", 3), ("begin", 3)])

    def test_a_refused_row_ends_nothing(self):
        """The payload's own "Not enough tech points." box (or a no-change refund): nothing changed."""
        for row in (0, 5, 6):
            with self.subTest(row=row):
                g = Game()
                g.menu(0 if row else 1, row)
                g.fire_timer()
                g.reopen()
                self.assertEqual(g.calls, [("begin", 3)])

    def test_a_tick_after_an_unsettled_refusal_is_not_logged(self):
        """The timer settles a refused Cure in the payload's own box; a later change is never its."""
        g = Game()
        g.menu(0, 5)
        g.fire_timer()
        g.p.put32(g.kai + HEALTH, 70)                       # the game's own tick, later
        g.reopen()
        self.assertEqual(g.calls, [("begin", 3)])

    def test_cancelled_and_refused_skill_preference_rows_log_nothing(self):
        g = Game()
        g.menu(0, 14, answer=IDCANCEL)
        self.assertEqual(g.calls, [], "cancelled")
        g.p.put32(TECH, 10)
        g.menu(0, 14)
        self.assertEqual(g.calls, [], "not enough tech points")
        self.assertEqual(g.p.messages[-1], "Not enough tech points.")
        g.p.put32(TECH, 5_000_000)
        g.menu(0, 11)
        g.p.put32(TECH, 10)
        g.p.export("EqualDivisionOfLabor", 1)
        self.assertEqual(g.calls, [], "Equal Division: not enough tech points")

    def test_a_skill_preference_row_with_nothing_to_change_ends_nothing(self):
        g = Game()
        g.p.put32(g.kai + PREF, -1)
        g.p.put32(g.record(1) + PREF, -1)
        g.menu(0, 14)
        self.assertEqual(g.calls, [("begin", 3)], "no end: nothing ran")


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, The Secret City's stock executable and the built companion")
class VillageRowsWriteVillageChanged(unittest.TestCase):
    def test_island_event_and_barrel_of_babies(self):
        for row, code, name in ((1, 1, "Island Event"), (2, 7, "Barrel of Babies")):
            with self.subTest(name):
                g = Game()
                self.assertEqual(g.menu(0, row), row)
                self.assertEqual(g.calls, [], "no villager copy for a village row")
                g.p.put32(TECH, 4_970_000)                  # the payload's charge
                g.result(code)
                self.assertEqual(g.calls, [("wide", 3, VILLAGE,
                                            f"  {name}: on its way\n  Tech points: 5000000 -> 4970000\n"
                                            f"  Changed by: {name}\n")])
                self.assertEqual(g.timers, [])

    def test_the_doublers_bought_and_removed(self):
        for row, bit, bought, removed, name in ((3, 1, 2, 4, "Tech Point Doubler"),
                                                (4, 2, 3, 5, "Food Point Doubler")):
            with self.subTest(name):
                g = Game()
                self.assertEqual(g.menu(0, row), row)
                g.p.put32(DOUBLERS, bit)
                g.p.put32(TECH, 4_500_000)
                g.result(bought)
                self.assertEqual(g.menu(0, row, owned=1 << row), row, "Remove: no confirmation")
                g.p.put32(DOUBLERS, 0)
                g.result(removed)
                self.assertEqual(g.calls, [
                    ("wide", 3, VILLAGE, f"  {name}: off -> on\n  Tech points: 5000000 -> 4500000\n"
                                         f"  Changed by: {name}\n"),
                    ("wide", 3, VILLAGE, f"  {name}: on -> off\n  Changed by: {name}\n"),
                ])
                self.assertEqual(g.p.messages[-1], f"{name} was removed. No refund was issued.")

    def test_free_upgrades_leave_out_the_unchanged_tech_points(self):
        g = Game()
        g.menu(0, 3)
        g.p.put32(DOUBLERS, 1)
        g.result(2)
        self.assertEqual(g.calls, [("wide", 3, VILLAGE,
                                    "  Tech Point Doubler: off -> on\n  Changed by: Tech Point Doubler\n")])

    def test_the_collections(self):
        g = Game()
        for found in (52, 53, 60):
            g.p.put32(FOUND + 4 * found, 1)
        g.menu(0, 9)
        for found in range(52, 100):
            g.p.put32(FOUND + 4 * found, 1)
        g.p.put32(TECH, 4_000_000)
        g.fire_timer()                                      # in the payload's own result box
        g.menu(0, 10)
        for found in range(52, 100):
            g.p.put32(FOUND + 4 * found, 0)
        g.p.put32(TECH, 3_000_000)
        g.reopen()                                          # or the menu's next opening
        self.assertEqual(g.calls, [
            ("wide", 3, VILLAGE, "  Collectibles found: 3 -> 48\n  Tech points: 5000000 -> 4000000\n"
                                 "  Changed by: Complete All Collections\n"),
            ("wide", 3, VILLAGE, "  Collectibles found: 48 -> 0\n  Tech points: 4000000 -> 3000000\n"
                                 "  Changed by: Reset All Collections\n"),
        ])

    def test_a_village_row_without_its_result_logs_nothing(self):
        g = Game()
        g.menu(0, 1)                                        # then "Not enough tech points." from the payload
        g.fire_timer()
        g.menu(0, 2)
        g.result(6)                                         # the Barrel's population refusal
        g.menu(0, 9)
        g.result(8)                                         # "All collectibles are already found."
        g.menu(0, 4, answer=IDCANCEL)
        g.result(3)
        self.assertEqual(g.calls, [])


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, The Secret City's stock executable and the built companion")
class TimeWarpWritesOneTimeWarpRecord(unittest.TestCase):
    def test_time_warp(self):
        for speed, years, word in ((10, 3, "slow"), (6, 6, "normal"), (3, 12, "fast")):
            with self.subTest(word):
                g = Game()
                g.p.put32(g.world + SPEED, speed)
                g.p.put32(EPOCH, g.now() - 5000)
                self.assertEqual(g.p.export("ShowVV3TimeWarp", 50_000), 1)
                delta = years * 20 * 60 * speed
                self.assertEqual(g.calls, [("wide", 3, TIME_WARP,
                                            f"  Time: {years} years ({word} speed)\n"
                                            f"  World clock: 5000 -> {5000 + delta} (seconds)\n"
                                            "  Changed by: Time Warp\n")], "one record, no begin/end")
                self.assertEqual(g.p.u32(EPOCH), g.now() - 5000 - delta)
                self.assertEqual(g.p.u32(g.kai + AGE), 800 + years * 20)
                self.assertEqual(g.tech(), 4_950_000)

    def test_cancelled_paused_and_unaffordable_warps_log_nothing(self):
        g = Game()
        g.p.message_answer = IDCANCEL
        self.assertEqual(g.p.export("ShowVV3TimeWarp", 50_000), 0)
        g.p.message_answer = IDOK
        g.p.put32(g.world + SPEED, 999)
        self.assertEqual(g.p.export("ShowVV3TimeWarp", 50_000), 2)
        g.p.put32(g.world + SPEED, 6)
        g.p.put32(TECH, 10)
        self.assertEqual(g.p.export("ShowVV3TimeWarp", 50_000), 2)
        self.assertEqual(g.calls, [])

    def test_each_time_skip_step(self):
        g = Game(story=True)
        step = g.p.u32(g.host + 20)                           # vvfp_story_host.time_skip_step
        g.calls.clear()
        g.p.put32(g.world + SPEED, 3)
        g.p.put32(EPOCH, g.now() - 100)
        self.assertEqual(g.p.call(step, [30]), 12)
        self.assertEqual(g.p.call(step, [5]), 5)
        self.assertEqual(g.calls, [
            ("wide", 3, TIME_WARP, "  Time: 12 years (fast speed)\n  World clock: 100 -> 43300 (seconds)\n"
                                   "  Changed by: Choose Time Skip Amount\n"),
            ("wide", 3, TIME_WARP, "  Time: 5 years (fast speed)\n  World clock: 43300 -> 61300 (seconds)\n"
                                   "  Changed by: Choose Time Skip Amount\n"),
        ])
        g.p.put32(g.world + SPEED, 999)
        self.assertEqual(g.p.call(step, [5]), 0xFFFFFFFF, "paused: no step")
        self.assertEqual(len(g.calls), 2)


@unittest.skipUnless(HAVE, "needs unicorn, capstone, pefile, The Secret City's stock executable and the built companion")
class WithoutTheParentageExport(unittest.TestCase):
    """No "VVFP Parentage Export.dll": every row works exactly as before."""

    def test_every_row_still_works(self):
        g = Game(parentage=False)
        self.assertEqual(g.menu(1, 0), 0)
        g.p.put32(g.kai + AGE, 100)
        g.fire_timer()
        g.reopen()
        self.assertEqual(g.menu(0, 4), 4)
        g.p.put32(DOUBLERS, 2)
        g.result(3)
        self.assertEqual(g.p.messages[-1], "Food Point Doubler completed.")
        g.p.put32(EPOCH, g.now() - 5000)
        self.assertEqual(g.p.export("ShowVV3TimeWarp", 50_000), 1)
        self.assertEqual(g.p.messages[-1], "Advanced 6 years.")
        self.assertEqual(g.p.u32(g.kai + AGE), 220)
        self.assertEqual(g.tech(), 4_950_000)
        g.menu(0, 14)
        self.assertEqual(g.p.u32(g.kai + PREF), 0xFFFFFFFF)
        self.assertEqual(g.tech(), 4_450_000)
        self.assertEqual(g.calls, [])
        g = Game(parentage=False, story=True)
        g.p.put32(EPOCH, g.now() - 5000)
        self.assertEqual(g.p.call(g.p.u32(g.host + 20), [6]), 6)
        self.assertEqual(g.p.u32(g.kai + AGE), 920)


try:
    import test_vv3_both_factions as tbf  # noqa: E402
    HAVE_FACTIONS = HAVE and tbf.HAVE_EMULATOR and tbf.have_stock() and tbf.DLL.is_file()
except ImportError:  # pragma: no cover - environment dependent
    HAVE_FACTIONS = False


@unittest.skipUnless(HAVE_FACTIONS, "needs the emulator, The Secret City's stock executable and the built companion")
class TheSecondFactionWritesVillageChanged(unittest.TestCase):
    """Both Factions: Nature and Magic ("VVFP VV3 Both Factions.dll"): each level of the second faction -- what
    only this row lets a village buy -- is one "Village changed" record; the first faction's are the stock
    game's own purchases."""

    def game(self, parentage: bool = True):
        g = tbf.Game()
        calls: list[tuple] = []
        if parentage:
            # The stubbed export is no game routine: the plain stub (tbf.Game checks a game routine's pops).
            checked = g.proc.stub
            del g.proc.stub
            WriteVillageRecord(g.proc, {"WriteVillageWideRecord": lambda q: (
                calls.append((q.arg(0), q.arg(1), q.cstring(q.arg(2)))) or 1, 12)})
            g.proc.stub = checked
        return g, calls

    def test_each_level_of_the_second_faction(self):
        for first, second, word in ((tbf.NATURE, tbf.MAGIC, "Magic"), (tbf.MAGIC, tbf.NATURE, "Nature")):
            with self.subTest(second=word):
                g, calls = self.game()
                g.points(1_000_000)
                g.buy(first)
                self.assertEqual(calls, [], "the first faction: the stock game's purchase")
                expected, points = [], g.points()
                for lvl in range(3):
                    g.buy(second)
                    now = g.points()
                    expected.append((3, VILLAGE, f"  Faction of {word} level: {lvl} -> {lvl + 1}\n"
                                                 f"  Tech points: {points} -> {now}\n"
                                                 "  Changed by: Both Factions: Nature and Magic\n"))
                    points = now
                g.buy(first)
                self.assertEqual(calls, expected)

    def test_a_refused_purchase_and_no_parentage_export(self):
        g, calls = self.game()
        g.points(1_000_000)
        g.buy(tbf.NATURE)
        g.points(1)
        g.buy(tbf.MAGIC)
        self.assertEqual((g.level(tbf.MAGIC), calls), (0, []), "not enough points: nothing bought, nothing logged")
        g, calls = self.game(parentage=False)
        g.points(1_000_000)
        g.buy(tbf.NATURE)
        g.buy(tbf.MAGIC)
        self.assertEqual((g.level(tbf.NATURE), g.level(tbf.MAGIC)), (1, 1))


if __name__ == "__main__":
    unittest.main()
