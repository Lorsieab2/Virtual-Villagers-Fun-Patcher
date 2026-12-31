"""The Earthquake reaches a later Heathen Chief and Masters (New Believers; the owner, 2026-12-30: "after the last heathen
has been completed and the first chief has been converted, all heathens including further chiefs should be able to be
converted via earthquakes! I have a bug where a second chief spawned and they can't be converted with earthquakes").

EMULATED, on the executable the patcher renders for each row: each companion that holds native/shared/
later_heathens_quake.h is started as its loader starts it, then the Earthquake God Power's own loop (0x41F744..0x41F7D2)
runs over a table of villagers, with the game's own Faith routine 0x468020 and conversion test 0x467F90.  Stood in for:
rand, the clock, and what the conversion 0x4668B0 does on the screen (its record of who joined is kept).

NOT verified here: an Earthquake in a running game.
"""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

try:
    from story_emulator import STACK_TOP
    from test_companion_installs_all_or_none import HAVE_EMULATOR, Machine, render, stock_path
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False
    Machine = object

RECORDS, STRIDE = 0x554148 + 0x48, 0x2F44
PRESENT, HEALTH, HEATHEN, FAITH, WAIT, ROLE = 0x1CD4, 0x1C40, 0x1CEC, 0x1CF0, 0x1CF4, 0x1CFC
PROGRESS, NEEDED = 0x51E008, 0x51DF30
LAST_HEATHEN, CHIEF = 25, 16
SITE, STOCK = 0x41F76B, bytes.fromhex("8B86FC1C0000")
COMPANIONS = {
    "aging": ("assets/heathen_aging/VVFP Heathen Aging.dll", "vv5_heathen_tribe_evolution",
              ("VVFP Heathen Tribe Evolution.txt",)),
    "former": ("assets/heathen_aging/VVFP Heathen Aging.dll", "vv5_former_villagers_keep_aging",
               ("VVFP Heathen Aging Former.txt",)),
    "masks": ("assets/heathens_keep_masks/VVFP Heathens Keep Masks.dll", "vv5_heathens_keep_masks_when_converted", ()),
}


class Island(Machine):
    def __init__(self, which: str, start: bool = True, exe: bytes | None = None):
        dll, row, present = COMPANIONS[which]
        super().__init__(exe or render(5, (row,), "stock"), ROOT / dll, present=present)
        if start:
            self.export("VvfpStartup", 5, 0)
        self.joined: list[int] = []
        game = self.alloc(0x18000)
        self.write(game + 0x17E39, b"\x01")                       # the island runs
        self.stub(0x425950, lambda p: (game, 0))
        self.stub(0x4036E0, lambda p: (1000, 0))
        self.stub(0x403660, lambda p: (6, 0))                     # 6 + 2: Faith +8
        self.stub(0x4668B0, self._joins)
        for puzzle in range(32):
            self.put32(NEEDED + 4 * puzzle, 1)
            self.put32(PROGRESS + 8 * puzzle, 0)

    def _joins(self, p):
        self.joined.append((p.reg("ecx") - RECORDS) // STRIDE)
        return 0, 0

    def solve(self, *puzzles):
        for puzzle in puzzles:
            self.put32(PROGRESS + 8 * puzzle, 1)

    def villager(self, index: int, role: int, faith: int, heathen: bool = True, health: int = 90):
        r = RECORDS + index * STRIDE
        self.write(r + PRESENT, b"\x01")
        self.put32(r + HEALTH, health)
        self.write(r + HEATHEN, bytes([heathen]))
        self.put32(r + FAITH, faith)
        self.put32(r + WAIT, 0)
        self.put32(r + ROLE, role)

    def quake(self):
        self.joined = []
        self.set_reg("esp", STACK_TOP - 0x4000)
        self.set_reg("ebx", 0)
        self.run(0x41F744, 0x41F7D2)

    def get(self, index: int, at: int) -> int:
        return struct.unpack("<i", self.read(RECORDS + index * STRIDE + at, 4))[0]


@unittest.skipUnless(HAVE_EMULATOR and stock_path(5).is_file(), "unicorn/pefile or the stock game is missing")
class LaterChief(unittest.TestCase):
    def test_the_stock_game_never_reaches_a_chief(self):
        v = Island("aging", start=False)
        v.solve(LAST_HEATHEN, CHIEF)
        v.villager(0, 13, -3)
        v.quake()
        self.assertEqual((v.get(0, FAITH), v.joined), (-3, []))

    def test_every_heathen_once_the_last_heathen_is_solved(self):
        for which in COMPANIONS:
            v = Island(which)
            v.solve(LAST_HEATHEN)                              # The Heathen Chief is not needed (2026-12-31)
            for i, role in enumerate(range(18)):
                v.villager(i, role, -20)
            v.quake()
            with self.subTest(which):
                self.assertEqual([v.get(i, FAITH) for i in range(18)], [-12] * 18)
                self.assertEqual([v.get(i, ROLE) for i in range(18)], list(range(18)))     # the role is not written
                self.assertEqual({v.get(i, WAIT) for i in range(18)}, {1000 + 0x1C20})
                v.quake()
                self.assertEqual(v.joined, [])
                v.quake()                                          # -4 + 8: above 0, they join
                self.assertEqual(v.joined, list(range(18)))

    def test_not_before_it_is_solved(self):
        for which in COMPANIONS:
            for solved in ((), (CHIEF,), (24, 26, 15, 17)):
                v = Island(which)
                v.solve(*solved)
                for i, role in enumerate(range(18)):
                    v.villager(i, role, -20)
                v.quake()
                with self.subTest(which, solved=solved):
                    self.assertEqual([v.get(i, FAITH) for i in range(18)], [-12] * 12 + [-20] * 6)

    def test_the_retired_chief_and_the_dead_are_as_before(self):
        for which in COMPANIONS:
            v = Island(which)
            v.solve(LAST_HEATHEN, CHIEF)
            v.villager(0, 13, 40, heathen=False)                   # the tribe's Retired Chief
            v.villager(1, 13, -20, health=0)
            v.villager(2, 0, 40, heathen=False)
            v.quake()
            with self.subTest(which):
                self.assertEqual([v.get(i, FAITH) for i in range(3)], [40, -20, 48])

    def test_a_taken_site_is_left_alone_and_the_rest_still_works(self):
        import pefile
        for which, name in (("aging", "VvfpHeathenAgingInstalled"), ("masks", "VvfpHeathensKeepMasksInstalled")):
            exe = bytearray(render(5, (COMPANIONS[which][1],), "stock"))
            pe = pefile.PE(data=bytes(exe))
            at = pe.get_offset_from_rva(SITE - pe.OPTIONAL_HEADER.ImageBase)
            self.assertEqual(exe[at:at + 6], STOCK)
            exe[at:at + 6] = b"\xE9\x01\x02\x03\x04\x90"           # another companion was first
            v = Island(which, exe=bytes(exe))
            with self.subTest(which):
                self.assertEqual(v.read(SITE, 6), b"\xE9\x01\x02\x03\x04\x90")
                self.assertEqual(v.export(name), 1)


if __name__ == "__main__":
    unittest.main()
