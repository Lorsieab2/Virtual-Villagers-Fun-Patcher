"""The Tree of Life's Origins upgrades log everything they change (the owner, 2026-12-06: "everything is important
and must be logged for everything in all vv and vf games").

Runs the shipped "VVFP VV4 Origins Icons.dll" in the emulator (tests/story_emulator.py) beside the stock executable,
a village of two living villagers in the game's own record table, with "VVFP Parentage Export.dll" stubbed as a
companion finds it (tests/test_logs_everything.py WriteVillageRecord): its VillagerChangesBegin / VillagerChangesEnd /
WriteVillageWideRecord calls are recorded, and VillagerChangesBegin keeps a copy of the first villager's record so
each case proves the copy was taken BEFORE the change and the end came AFTER it.

The menus are the companion's own dialog procedure (upgrade_dialog, opened through ShowOriginsUpgradeMenuState and
driven with WM_INITDIALOG / WM_COMMAND); the executable's payload (scripts/build_vv4_origins_feature.py) dispatches
the row the dialog returns, makes the change and calls the row's result export -- here the test stands in for the
payload's write between the two.  What is proved:

* every villager-changing row -- Grant Youth, Grant Full Mastery, Grant Running, Set Age to 18 (Details), Full Heal /
  Cure All, Grant Running / Full Mastery to All, All Villagers are Exactly 18, both Equal Division of Labor rows,
  Clear All Skill Preferences and both Check Highest Skill rows -- begins when the player confirms and ends with its
  own name when its result says it ran; the free changes (a Running dislike cleared, a corrupted skill reset) are
  logged with the row's name too;
* Island Event, Barrel of Babies, the two doublers (bought or removed) and Complete / Reset All Collections: one
  "Village changed" record each;
* Time Warp and each Choose Time Skip Amount step: one "Time warp" record with the world clock before -> after;
* a cancelled or refused purchase, a no-change result and a result for another row end nothing;
* with no Parentage Export every row works exactly as before.

The Barrel of Babies refund (native/shared/barrel_refund.h, reached from the game's island trigger) is pinned on the
source.  Nothing here is verified live in a running game: UNCONFIRMED live.
"""
from __future__ import annotations

import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src"))

STOCK = ROOT / "research" / "stock-executables" / "Virtual Villagers - The Tree of Life.exe"
DLL = ROOT / "assets" / "origins" / "VVFP VV4 Origins Icons.dll"
SOURCE = ROOT / "native" / "vv4_origins_icons" / "vv4_origins_icons.c"

try:
    from story_emulator import Process  # noqa: E402
    from test_logs_everything import WriteVillageRecord  # noqa: E402
    HAVE = STOCK.is_file() and DLL.is_file()
except ImportError:  # pragma: no cover - environment dependent
    HAVE = False

MANAGER_IMM = 0x488D71                   # the stock `mov ecx, <villager manager>`; records at +0x44
STRIDE = 0x2E3C
ACTIVE, GHOST, HEALTH, SICK, AGE, SEX = 0x1CC4, 0x1CC7, 0x1C40, 0x1C48, 0x1B8C, 0x1B90
SKILLS, PREF, LIKES, DISLIKES = 0x1C5C, 0x1C70, 0x1E60, 0x1E6C
TECH, DOUBLERS = 0x4D6F88, 0x4D6E10
COLLECTIBLES = 0x4CC918
WORLD_GLOBAL, SPEED, EPOCH = 0x4CB51C, 0x17110, 0x4B8230
DETAIL_RECORD = 0x728D40
F100, F10 = 0x42C80000, 0x41200000
IDOK, IDCANCEL = 1, 2
VILLAGE, TIME_WARP = 24, 25
WM_INITDIALOG, WM_COMMAND = 0x110, 0x111
STATE_VILLAGER, STATE_VILLAGE_WIDE = 0x10000, 0xA0000
BUY_FIRST = 1000
WINDOW_APIS = {"GetDlgItem": (0x2222, 8), "ShowWindow": (1, 8), "SetDlgItemTextA": (1, 12),
               "EnableWindow": (1, 8), "GetWindowLongA": (0, 8), "GetClientRect": (1, 8), "SetWindowLongA": (0, 12),
               "AdjustWindowRectEx": (1, 16), "SetWindowPos": (1, 28), "GetWindowRect": (1, 8),
               "SetPropA": (1, 12), "SetForegroundWindow": (1, 4), "EndDialog": (1, 8),
               # The story buttons' grid below the rows (native/shared/story_layout.h), answered with nothing.
               "MapDialogRect": (1, 8), "MapWindowPoints": (0, 16), "GetWindow": (0, 8),
               "GetWindowTextW": (0, 12), "SendMessageW": (0, 16), "GetDC": (0, 4), "ReleaseDC": (1, 8),
               "SelectObject": (0, 8), "GetSystemMetrics": (0, 4), "MonitorFromWindow": (0, 8),
               "GetMonitorInfoW": (0, 8), "GetWindowLongW": (0, 8), "SetWindowLongW": (0, 12), "SetPropW": (1, 12),
               "GetPropW": (0, 8), "RemovePropW": (0, 8), "IsWindowUnicode": (0, 4), "GetScrollInfo": (0, 12),
               "SetScrollInfo": (0, 16),
               # Both scroll bars on the menu (native/shared/scroll_both.h).
               "ShowScrollBar": (1, 12), "RegisterWindowMessageW": (0, 4), "PostMessageW": (1, 16)}


def f32(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


class Game:
    """The Tree of Life with its Origins companion, a village of two living villagers, and (unless `parentage` is
    False) the Parentage Export's change-log exports recorded in `calls`."""

    def __init__(self, parentage: bool = True):
        self.p = p = Process(STOCK.read_bytes(), DLL)
        self.calls: list[tuple] = []
        self.kept: bytes | None = None
        self.label = "Buy"
        self.proc = 0
        h = p.api_handlers
        h["GetForegroundWindow"] = lambda q: (0x1234, 0)
        for name, (value, pop) in WINDOW_APIS.items():
            h[name] = (lambda v, n: (lambda q: (v, n)))(value, pop)
        h["SetRect"] = self._set_rect
        h["GetDlgItemTextA"] = self._label
        h["DialogBoxParamA"] = self._dialog
        if parentage:
            WriteVillageRecord(p, {"VillagerChangesBegin": self._begin, "VillagerChangesEnd": self._end,
                                   "WriteVillageWideRecord": self._wide})
        # The game's own routines the companion calls, as they behave: the tech-point adder (thiscall, ret 4),
        # remove-from-dislikes (thiscall, ret 4), the stat writer (ret 8) and the goal writer (ret 0xC).
        p.stub(0x41E300, self._add_tech)
        p.stub(0x45D1C0, self._remove_dislike)
        p.stub(0x412F90, lambda q: (0, 8))
        p.stub(0x44B890, lambda q: (0, 12))
        self.base = p.u32(MANAGER_IMM) + 0x44
        for i in range(p.u32(0x42001C)):
            p.write(self.base + i * STRIDE + ACTIVE, b"\0")
        p.put32(TECH, 5_000_000)
        for i in range(2):
            r = self.record(i)
            p.write(r + ACTIVE, b"\x01")
            p.write(r + GHOST, b"\0")
            p.put32(r + HEALTH, 100)
            p.put32(r + AGE, 800)
            p.put32(r + SEX, i)
            p.write(r + SKILLS, struct.pack("<5I", *[F10] * 5))
            p.put32(r + PREF, 0)
            p.write(r + LIKES, struct.pack("<3i", 3, -1, -1))
            p.write(r + DISLIKES, struct.pack("<3i", -1, -1, -1))
        self.kai = self.record(0)
        self.world = p.alloc(SPEED + 0x100)
        p.put32(WORLD_GLOBAL, self.world)
        p.put32(self.world + SPEED, 6)

    def record(self, i: int) -> int:
        return self.base + i * STRIDE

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

    # ---- the game's routines and windows ---------------------------------
    def _add_tech(self, q):
        at = q.reg("ecx")
        q.put32(at, (q.u32(at) + q.arg(0)) & 0xFFFFFFFF)
        return 0, 4

    def _remove_dislike(self, q):
        at, value = q.reg("ecx"), q.arg(0)
        slots = list(struct.unpack("<3i", q.read(at, 12)))
        if value in slots:
            slots.remove(value)
            slots.append(-1)
        q.write(at, struct.pack("<3i", *slots))
        return 0, 4

    def _set_rect(self, q):
        """SetRect(rect, left, top, right, bottom), as user32 writes it."""
        q.write(q.arg(0), struct.pack("<4I", *(q.arg(i) for i in range(1, 5))))
        return 1, 20

    def _label(self, q):
        q.write(q.arg(2), self.label.encode() + b"\0")
        return len(self.label), 16

    def _dialog(self, q):
        self.proc = q.arg(3)
        return 0xFFFFFFFF, 20                          # the player closed the menu

    # ---- the menus ----------------------------------------------------------
    def tech(self) -> int:
        return struct.unpack("<i", self.p.read(TECH, 4))[0]

    def open_menu(self, villager: int, state: int = 0) -> None:
        """The menu opened (ShowOriginsUpgradeMenuState) and initialised with the payload's state word."""
        self.p.export("ShowOriginsUpgradeMenuState", villager, state if not villager else state)
        param = state | (STATE_VILLAGER if villager else STATE_VILLAGE_WIDE)
        if villager:
            self.p.put32(DETAIL_RECORD, self.kai)
        self.p.call(self.proc, [0x5000, WM_INITDIALOG, 0, param])

    def click(self, row: int, answer: int = IDOK, label: str = "Buy") -> int:
        self.label = label
        self.p.message_answer = answer
        try:
            return self.p.call(self.proc, [0x5000, WM_COMMAND, BUY_FIRST + row, 0])
        finally:
            self.p.message_answer = IDOK

    def text(self, value: str) -> int:
        at = self.p.alloc(len(value) + 1)
        self.p.write(at, value.encode() + b"\0")
        return at

    def message(self, text: str, title: str = "Origins Upgrades") -> None:
        """The payload's status popup (ShowOriginsUpgradeMessage)."""
        self.p.export("ShowOriginsUpgradeMessage", self.text(title), self.text(text))

    def village_wide(self, command: int, answer: int = IDOK) -> int:
        self.p.message_answer = answer
        try:
            return self.p.export("ConfirmOriginsVillageWide", command)
        finally:
            self.p.message_answer = IDOK

    def now(self) -> int:
        return (self.p.FILETIME_NOW - 116444736000000000) // 10_000_000

    def put_epoch(self, value: int) -> None:
        self.p.write(EPOCH, struct.pack("<q", value))

    def host(self) -> int:
        """The story host table this companion hands "VVFP Story Upgrades.dll" (its Choose Time Skip Amount step):
        found through the Story DLL's attach, stubbed."""
        p = self.p
        load, gpa = p.api_handlers.get("LoadLibraryExW"), p.api_handlers.get("GetProcAddress")
        story = 0x74000000
        found: dict[str, int] = {}

        def attach(q):
            found["host"] = q.arg(1)
            return 1, 8

        def story_load(q):
            if q.wstring(q.arg(0)).endswith("\\VVFP Story Upgrades.dll"):
                return story, 12
            return load(q) if load else (0, 12)

        def story_proc(q):
            if q.arg(0) != story:
                return gpa(q) if gpa else (0, 8)
            at = p.alloc(0x10)
            p.stub(at, attach if q.cstring(q.arg(1)) == "VvfpStoryAttachHost" else (lambda q: (0, 4)))
            return at, 8
        p.api_handlers["LoadLibraryExW"] = story_load
        p.api_handlers["GetProcAddress"] = story_proc
        p.export("ShowOriginsUpgradeMenuState", 0, 0)
        p.api_handlers["LoadLibraryExW"], p.api_handlers["GetProcAddress"] = load, gpa
        return found["host"]


SKIP = "needs unicorn, capstone, pefile, The Tree of Life's stock executable and the built companion"


@unittest.skipUnless(HAVE, SKIP)
class VillagerRowsBeginAndEnd(unittest.TestCase):
    """Each row: one begin when confirmed (before the change), one end with its name after its result."""

    def test_villager_details_rows(self):
        cases = (
            (0, "Grant Youth", lambda g: g.p.put32(g.kai + AGE, 100)),
            (1, "Grant Full Mastery", lambda g: g.p.write(g.kai + SKILLS, struct.pack("<5I", *[F100] * 5))),
            (2, "Grant Running", lambda g: g.p.put32(g.kai + LIKES + 4, 38)),
            (3, "Set Age to 18", lambda g: g.p.put32(g.kai + AGE, 360)),
        )
        for row, name, change in cases:
            with self.subTest(name):
                g = Game()
                g.open_menu(1)
                g.click(row)
                self.assertTrue(g.p.messages[-1].startswith(f"Do you want to buy {name} for "))
                self.assertEqual(g.calls, [("begin", 4)], f"{name}: begin when confirmed")
                change(g)                              # the payload's write
                g.message("Purchased.", "Villager Upgrades")
                self.assertEqual(g.calls[1:], [("end", 4, name, True)],
                                 f"{name}: one end, after the change, the copy taken before it")
                self.assertEqual(g.p.messages[-1], f"{name} completed.")

    def test_mastery_not_verified_keeps_its_writes_and_is_logged(self):
        g = Game()
        g.open_menu(1)
        g.click(1)
        g.p.put32(g.kai + SKILLS, F100)                # the writes before the failed check stay
        g.message("Mastery not verified.", "Villager Upgrades")
        self.assertEqual(g.calls, [("begin", 4), ("end", 4, "Grant Full Mastery", True)])

    def test_a_running_dislike_cleared_for_free_is_logged(self):
        g = Game()
        g.p.write(g.kai + LIKES, struct.pack("<3i", 3, 5, 7))
        g.p.write(g.kai + DISLIKES, struct.pack("<3i", 38, -1, -1))
        g.open_menu(1, 0x400 | 0x2000)                 # Likes full, a Running dislike (the payload's bits)
        g.click(2)
        self.assertEqual(g.calls, [("begin", 4), ("end", 4, "Grant Running", True)])
        self.assertEqual(struct.unpack("<3i", g.p.read(g.kai + DISLIKES, 12)), (-1, -1, -1))
        self.assertIn("its Running dislike was removed", g.p.messages[-1])

    def test_a_corrupted_skill_reset_with_nothing_to_buy_is_logged(self):
        g = Game()
        g.p.write(g.kai + SKILLS, struct.pack("<5I", F100, F100, F100, F100, f32(150.0)))
        g.open_menu(1)
        g.click(1)
        self.assertEqual(g.calls, [("begin", 4), ("end", 4, "Grant Full Mastery", True)])
        self.assertEqual(g.tech(), 5_000_000)

    def test_tech_rows_the_payload_runs(self):
        cases = (
            (5, "Full Heal / Cure All", lambda g: g.p.put32(g.kai + HEALTH, 100) or g.p.write(g.kai + SICK, b"\0"),
             lambda g: g.p.export("ShowOriginsCureResult", 1, 1),
             lambda g: g.p.put32(g.kai + HEALTH, 40) or g.p.write(g.kai + SICK, b"\x01")),
            (6, "Grant Running to All Villagers", lambda g: g.p.put32(g.kai + LIKES + 4, 38),
             lambda g: g.p.export("ShowOriginsVillageWideResult", 6, 0, 0, 0), None),
            (7, "Grant Full Mastery to All Villagers",
             lambda g: g.p.write(g.kai + SKILLS, struct.pack("<5I", *[F100] * 5)),
             lambda g: g.p.export("ShowOriginsVillageWideResult", 7, 0, 0, 0), None),
            (8, "All Villagers are Exactly 18", lambda g: g.p.put32(g.kai + AGE, 360),
             lambda g: g.p.export("ShowOriginsVillageWideResult", 8, 0, 0, 0), None),
        )
        for row, name, change, result, setup in cases:
            with self.subTest(name):
                g = Game()
                if setup:
                    setup(g)
                g.open_menu(0)
                g.click(row)
                if row >= 6:
                    self.assertEqual(g.calls, [], "the village-wide rows confirm in ConfirmOriginsVillageWide")
                    self.assertEqual(g.village_wide(row), 1)
                self.assertEqual(g.calls, [("begin", 4)], f"{name}: begin when confirmed")
                change(g)
                result(g)
                self.assertEqual(g.calls[1:], [("end", 4, name, True)])

    def test_equal_division_rows(self):
        for row, export, name in ((11, "ApplyVV4EqualDivisionParenting", "Equal Division of Labor (Includes Parenting)"),
                                  (12, "ApplyVV4EqualDivisionNoParenting", "Equal Division of Labor (No Parenting)")):
            with self.subTest(name):
                g = Game()
                g.p.put32(g.kai + PREF, 3)             # Research; his one seat is Farming
                g.open_menu(0)
                g.click(row)
                self.assertEqual(g.calls, [("begin", 4)])
                g.p.put32(TECH, 4_000_000)             # the payload's charge
                self.assertEqual(g.p.export(export), 2)
                self.assertEqual(g.calls[1:], [("end", 4, name, True)])

    def test_skill_preference_rows(self):
        for row, name, cost in ((13, "Clear All Skill Preferences", 500_000),
                                (14, "Check Highest Skill (Includes Parenting)", 1_000_000),
                                (15, "Check Highest Skill (No Parenting)", 1_000_000)):
            with self.subTest(name):
                g = Game()
                g.p.put32(g.kai + SKILLS + 12, F100)    # Research is Kai's highest
                g.open_menu(0)
                g.click(row)
                self.assertEqual(g.calls, [("begin", 4), ("end", 4, name, True)])
                self.assertEqual(g.tech(), 5_000_000 - cost)

    def test_a_skill_preference_row_with_only_a_reset_is_logged(self):
        g = Game()
        for i in range(2):
            g.p.put32(g.record(i) + PREF, -1)
        g.p.put32(g.kai + SKILLS, f32(-4.0))           # corrupted: reset to 0
        g.open_menu(0)
        g.click(13)
        self.assertEqual(g.calls, [("begin", 4), ("end", 4, "Clear All Skill Preferences", True)])
        self.assertEqual(g.tech(), 5_000_000, "nothing else changed: nothing charged")

    def test_the_village_wide_free_changes_are_logged(self):
        g = Game()
        for i in range(2):
            g.p.write(g.record(i) + LIKES, struct.pack("<3i", 3, 5, 7))
        g.p.write(g.kai + DISLIKES, struct.pack("<3i", 38, -1, -1))
        self.assertEqual(g.village_wide(6), 0)
        self.assertEqual(g.calls, [("begin", 4), ("end", 4, "Grant Running to All Villagers", True)])
        g = Game()
        for i in range(2):
            g.p.write(g.record(i) + SKILLS, struct.pack("<5I", *[F100] * 5))
        g.p.put32(g.kai + SKILLS, f32(300.0))
        self.assertEqual(g.village_wide(7), 0)
        self.assertEqual(g.calls, [("begin", 4), ("end", 4, "Grant Full Mastery to All Villagers", True)])


@unittest.skipUnless(HAVE, SKIP)
class NothingEndsWithoutItsOwnResult(unittest.TestCase):
    def test_a_cancelled_confirmation_logs_nothing(self):
        g = Game()
        g.open_menu(1)
        g.click(0, answer=IDCANCEL)
        g.message("Purchased.", "Villager Upgrades")
        self.assertEqual(g.calls, [], "cancelled: no begin, and a later result ends nothing")

    def test_a_refused_purchase_ends_nothing_and_forgets_the_row(self):
        for refusal in ("Not enough tech points.", "Not living.", "Running cannot be added."):
            with self.subTest(refusal):
                g = Game()
                g.open_menu(1)
                g.click(0)
                g.message(refusal, "Villager Upgrades")
                g.message("Purchased.", "Villager Upgrades")
                self.assertEqual(g.calls, [("begin", 4)])

    def test_a_result_for_another_row_ends_nothing(self):
        g = Game()
        g.open_menu(1)
        g.click(0)
        g.p.export("ShowOriginsCureResult", 1, 1)
        g.p.export("ShowOriginsVillageWideResult", 7, 0, 0, 0)
        g.p.export("ApplyVV4EqualDivisionParenting")
        self.assertEqual(g.calls, [("begin", 4)])

    def test_village_wide_cancelled_or_nothing_to_change(self):
        g = Game()
        g.open_menu(0)
        g.click(8)
        self.assertEqual(g.village_wide(8, answer=IDCANCEL), 0)
        g.p.export("ShowOriginsVillageWideResult", 8, 0, 0, 0)
        for i in range(2):
            g.p.put32(g.record(i) + AGE, 360)
        self.assertEqual(g.village_wide(8), 0)          # "Everyone is already exactly 18."
        g.p.export("ShowOriginsVillageWideResult", 8, 0, 0, 0)
        self.assertEqual(g.calls, [])

    def test_a_skill_preference_row_cancelled_refused_or_with_nothing_to_change(self):
        g = Game()
        g.open_menu(0)
        g.click(13, answer=IDCANCEL)
        self.assertEqual(g.calls, [], "cancelled")
        g.p.put32(TECH, 10)
        g.click(13)
        self.assertEqual(g.calls, [], "not enough tech points")
        self.assertEqual(g.p.messages[-1], "Not enough tech points.")
        g.p.put32(TECH, 5_000_000)
        for i in range(2):
            g.p.put32(g.record(i) + PREF, -1)
        g.click(13)
        self.assertEqual(g.calls, [("begin", 4)], "no end: nothing ran")

    def test_equal_division_with_nobody_eligible_ends_nothing(self):
        g = Game()
        g.open_menu(0)
        g.click(11)
        for i in range(2):
            g.p.put32(g.record(i) + HEALTH, 0)
        self.assertEqual(g.p.export("ApplyVV4EqualDivisionParenting"), 0)
        self.assertEqual(g.calls, [("begin", 4)])


@unittest.skipUnless(HAVE, SKIP)
class VillageRowsWriteVillageChanged(unittest.TestCase):
    def test_island_event_and_barrel_of_babies(self):
        for row, name, cost in ((1, "Island Event", 30_000), (2, "Barrel of Babies", 75_000)):
            with self.subTest(name):
                g = Game()
                g.open_menu(0)
                g.click(row)
                self.assertEqual(g.calls, [], "no villager copy for a village row")
                g.p.put32(TECH, 5_000_000 - cost)       # the payload's charge
                g.message("Purchased.")
                self.assertEqual(g.calls, [("wide", 4, VILLAGE,
                                            f"  {name}: on its way\n  Tech points: 5000000 -> {5_000_000 - cost}\n"
                                            f"  Changed by: {name}\n")])
                self.assertEqual(g.p.messages[-1], f"{name} completed.")

    def test_the_doublers_bought_and_removed(self):
        for row, bit, name in ((3, 1, "Tech Point Doubler"), (4, 2, "Food Point Doubler")):
            with self.subTest(name):
                g = Game()
                g.open_menu(0)
                g.click(row)
                g.p.put32(DOUBLERS, bit)
                g.p.put32(TECH, 4_500_000)
                g.message("Purchased.")
                g.open_menu(0, bit << 3)
                n = len(g.p.messages)
                g.click(row, label="Remove")             # no confirmation, no charge
                self.assertEqual(len(g.p.messages), n, "no prompt for a removal")
                g.p.put32(DOUBLERS, 0)
                g.message("Removed.")
                self.assertEqual(g.calls, [
                    ("wide", 4, VILLAGE, f"  {name}: off -> on\n  Tech points: 5000000 -> 4500000\n"
                                         f"  Changed by: {name}\n"),
                    ("wide", 4, VILLAGE, f"  {name}: on -> off\n  Changed by: {name}\n"),
                ])
                self.assertEqual(g.p.messages[-1], f"{name} was removed. No refund was issued.")

    def test_free_upgrades_leave_out_the_unchanged_tech_points(self):
        g = Game()
        g.open_menu(0)
        g.click(3)
        g.p.put32(DOUBLERS, 1)
        g.message("Purchased.")
        self.assertEqual(g.calls, [("wide", 4, VILLAGE,
                                    "  Tech Point Doubler: off -> on\n  Changed by: Tech Point Doubler\n")])

    def test_complete_and_reset_all_collections(self):
        g = Game()
        g.p.write(COLLECTIBLES, struct.pack("<48I", *([1] * 12 + [0] * 36)))
        g.open_menu(0)
        g.click(9)
        g.p.put32(TECH, 4_000_000)                     # the payload's charge, before the apply
        self.assertEqual(g.p.export("ApplyVV4CompleteCollections"), 36)
        g.open_menu(0)
        g.click(10)
        g.p.put32(TECH, 3_000_000)
        self.assertEqual(g.p.export("ApplyVV4ResetCollections"), 48)
        self.assertEqual(g.calls, [
            ("wide", 4, VILLAGE, "  Collectibles found: 12 -> 48\n  Tech points: 5000000 -> 4000000\n"
                                 "  Changed by: Complete All Collections\n"),
            ("wide", 4, VILLAGE, "  Collectibles found: 48 -> 0\n  Tech points: 4000000 -> 3000000\n"
                                 "  Changed by: Reset All Collections\n"),
        ])

    def test_collections_with_nothing_to_change_log_nothing(self):
        g = Game()
        g.open_menu(0)
        g.click(10)
        self.assertEqual(g.p.export("ApplyVV4ResetCollections"), 0)
        self.assertEqual(g.calls, [])

    def test_a_village_row_without_its_result_logs_nothing(self):
        g = Game()
        g.open_menu(0)
        g.click(1)
        g.message("Not enough tech points.")
        g.message("Purchased.")
        g.click(4, answer=IDCANCEL)
        g.message("Purchased.")
        self.assertEqual(g.calls, [])


@unittest.skipUnless(HAVE, SKIP)
class TimeWarpWritesOneTimeWarpRecord(unittest.TestCase):
    def test_time_warp(self):
        for speed, years, word in ((10, 3, "slow"), (6, 6, "normal"), (3, 12, "fast")):
            with self.subTest(word):
                g = Game()
                g.p.put32(g.world + SPEED, speed)
                g.put_epoch(g.now() - 5000)
                self.assertEqual(g.p.export("ShowVv4TimeWarp", 50_000), 1)
                delta = years * 20 * 60 * speed
                self.assertEqual(g.calls, [("wide", 4, TIME_WARP,
                                            f"  Time: {years} years ({word} speed)\n"
                                            f"  World clock: 5000 -> {5000 + delta} (seconds)\n"
                                            "  Changed by: Time Warp\n")], "one record, no begin/end")
                self.assertEqual(struct.unpack("<q", g.p.read(EPOCH, 8))[0], g.now() - 5000 - delta)
                self.assertEqual(g.p.u32(g.kai + AGE), 800 + years * 20)

    def test_cancelled_paused_and_refused_warps_log_nothing(self):
        g = Game()
        g.p.message_answer = IDCANCEL
        self.assertEqual(g.p.export("ShowVv4TimeWarp", 50_000), 0)
        g.p.message_answer = IDOK
        g.p.put32(g.world + SPEED, 999)
        self.assertEqual(g.p.export("ShowVv4TimeWarp", 50_000), 2)
        g.p.put32(g.world + SPEED, 6)
        for i in range(2):
            g.p.write(g.record(i) + ACTIVE, b"\0")
        self.assertEqual(g.p.export("ShowVv4TimeWarp", 50_000), 2, "nobody in the village")
        self.assertEqual(g.calls, [])

    def test_each_time_skip_step(self):
        g = Game()
        step = g.p.u32(g.host() + 20)                   # vvfp_story_host.time_skip_step
        g.calls.clear()
        g.p.put32(g.world + SPEED, 3)
        g.put_epoch(g.now() - 100)
        self.assertEqual(g.p.call(step, [30]), 12)
        self.assertEqual(g.p.call(step, [5]), 5)
        self.assertEqual(g.calls, [
            ("wide", 4, TIME_WARP, "  Time: 12 years (fast speed)\n  World clock: 100 -> 43300 (seconds)\n"
                                   "  Changed by: Choose Time Skip Amount\n"),
            ("wide", 4, TIME_WARP, "  Time: 5 years (fast speed)\n  World clock: 43300 -> 61300 (seconds)\n"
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
        g.open_menu(1)
        g.click(0)
        g.message("Purchased.", "Villager Upgrades")
        self.assertEqual(g.p.messages[-1], "Grant Youth completed.")
        g.open_menu(0)
        g.click(4)
        g.message("Purchased.")
        self.assertEqual(g.p.messages[-1], "Food Point Doubler completed.")
        g.p.export("ShowOriginsCureResult", 1, 0)
        self.assertEqual(g.p.messages[-1], "Cured sickness from 1 villager.\r\n\r\nRestored 0 villagers to full health.")
        g.put_epoch(g.now() - 5000)
        self.assertEqual(g.p.export("ShowVv4TimeWarp", 50_000), 1)
        self.assertEqual(g.p.messages[-1], "Advanced 6 years.")
        self.assertEqual(g.p.u32(g.kai + AGE), 920)
        g.open_menu(0)
        g.click(13)
        self.assertEqual(g.p.u32(g.kai + PREF), 0xFFFFFFFF)
        self.assertEqual(g.tech(), 4_500_000)
        g.open_menu(0)
        g.click(11)
        self.assertEqual(g.p.export("ApplyVV4EqualDivisionNoParenting"), 2)
        self.assertEqual(g.p.export("ApplyVV4CompleteCollections"), 48)
        self.assertEqual(g.calls, [])


class TheBarrelRefundIsLogged(unittest.TestCase):
    """A Barrel of Babies that can never arrive is refunded from the game's island trigger
    (native/shared/barrel_refund.h vv_br_due -> the game's `withdrawn`): one "Village changed" record."""

    def test_the_refund_writes_one_village_record(self):
        src = SOURCE.read_text(encoding="utf-8")
        withdrawn = src[src.index("static void vv4_br_withdrawn(void) {"):]
        withdrawn = withdrawn[:withdrawn.index("\n}\n")]
        self.assertIn("vv4_log_barrel_refunded(price > 0 ? price : 0);", withdrawn)
        refunded = src[src.index("static void vv4_log_barrel_refunded(int price) {"):]
        refunded = refunded[:refunded.index("\n}\n")]
        self.assertIn('"  Barrel of Babies: on its way -> canceled (nobody left to receive it)\\n"', refunded)
        self.assertIn("vv4_log_tech() - price, 1", refunded, "the tech points before the refund -> after")
        shared = (ROOT / "native" / "shared" / "barrel_refund.h").read_text(encoding="utf-8")
        due = shared[shared.index("static int __cdecl vv_br_due("):]
        self.assertLess(due.index("*g->tech += price;"), due.index("g->withdrawn();"),
                        "the refund is in the tech points when the record reads them")

    def test_every_log_text_function_is_named_vv4_log(self):
        src = SOURCE.read_text(encoding="utf-8")
        for call in ("vv_change_log_village(", "vv_change_log_end("):
            for at in [m.start() for m in re.finditer(re.escape(call), src)]:
                head = src.rfind("\nstatic ", 0, at)
                self.assertRegex(src[head:head + 60], r"\nstatic \w+ \*?vv4_log_\w+\(",
                                 f"{call} outside a vv4_log_* function")


if __name__ == "__main__":
    unittest.main()
