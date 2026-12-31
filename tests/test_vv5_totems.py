"""New Believers' totems, run from the game's own bytes, stock and patched: the finished Rainbow Totem's messages (Fix
Vanilla Bugs) and The Restored Pain Totem Keeps Its Lightning (scripts/build_vv5_totem_features.py)."""

from __future__ import annotations

import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import build_vv5_totem_features as B
import vv_fun_patcher as patcher

FIX = next(p for p in json.loads(B.BUILDS.read_text(encoding="utf-8"))["fun_patches"] if p["id"] == B.FIX_ID)
RAINBOW = [p for p in FIX["patches"] if int(p["offset"], 16) == B.START - B.BASE]
PAIN = json.loads(B.OUT.read_text(encoding="utf-8"))
SAY, NAME, DROP = "say", "name", "drop"
VILLAGER, STACK, RETURN = 0x900000, 0xA0F000, 0xB00000


def run(patched: bool, event: int, solved: bool, handler: int = B.START) -> tuple[list[tuple], int]:
    import pefile
    from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP, UC_X86_REG_ESP

    data = bytearray(B.EXE.read_bytes())
    if patched:
        for patch in RAINBOW:
            at, before, after = int(patch["offset"], 16), bytes.fromhex(patch["before"]), bytes.fromhex(patch["after"])
            assert data[at:at + len(before)] == before and len(before) == len(after)
            data[at:at + len(after)] = after
    pe = pefile.PE(data=bytes(data), fast_load=True)
    image = pe.get_memory_mapped_image()
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(B.BASE, (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF)
    uc.mem_write(B.BASE, image)
    for base in (VILLAGER, STACK & ~0xFFFF, RETURN):
        uc.mem_map(base, 0x10000)
    uc.mem_write(VILLAGER + 0x1B90, struct.pack("<I", 1))
    said: list[tuple] = []
    stubs = {B.SAY: (SAY, 2), B.SAY_NAME: (NAME, 4), B.DROP: (DROP, 2)}

    def word(at: int) -> int:
        return struct.unpack("<I", uc.mem_read(at, 4))[0]

    def hook(_uc, address, _size, _data):
        esp = uc.reg_read(UC_X86_REG_ESP)
        result = None
        if address == B.SOLVED:
            said_puzzle.append(word(esp + 4))
            result, count = int(solved), 1
        elif address in stubs:
            kind, count = stubs[address]
            said.append((kind, uc.reg_read(UC_X86_REG_ECX), *(word(esp + 4 + 4 * i) for i in range(count))))
            result = 0x12345678
        if result is not None:
            uc.reg_write(UC_X86_REG_EAX, result)
            uc.reg_write(UC_X86_REG_EIP, word(esp))
            uc.reg_write(UC_X86_REG_ESP, esp + 4 + 4 * count)

    said_puzzle: list[int] = []
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.mem_write(STACK, struct.pack("<III", RETURN, event, VILLAGER))
    uc.reg_write(UC_X86_REG_ESP, STACK)
    uc.emu_start(handler, RETURN, count=20000)
    assert uc.reg_read(UC_X86_REG_EIP) == RETURN and uc.reg_read(UC_X86_REG_ESP) == STACK + 4
    if handler == B.START:
        assert set(said_puzzle) <= {12}
    assert uc.reg_read(UC_X86_REG_EAX) & 0xFF == 1
    dropped = word(VILLAGER + 0x1C54)
    return [entry[:3] if entry[0] == DROP else entry for entry in said], dropped


@unittest.skipUnless(B.EXE.is_file(), "stock New Believers executable not available")
class Handler(unittest.TestCase):
    SEEN = [(NAME, 0x520F68, 0x254, VILLAGER + 0x1B9C, 1, 0)]

    def test_the_finished_totem(self) -> None:
        self.assertEqual(run(True, 1, True), (self.SEEN, 0))
        self.assertEqual(run(True, 2, True), ([], 0))
        self.assertEqual(run(True, 0, True), ([], 0))
        # what was wrong in the stock game
        self.assertEqual(run(False, 1, True), ([], 0))
        self.assertEqual([x[2] for x in run(False, 2, True)[0]], [0x25F])

    def test_as_the_other_totems(self) -> None:
        for other in (0x43A5B0, 0x439540, 0x43C250, 0x433150):     # Pain, Hungry, Knowing, Blocking
            for event in (0, 1, 2):
                self.assertEqual(run(False, event, True, other), run(True, event, True), (hex(other), event))

    def test_the_unfinished_totem_is_as_stock(self) -> None:
        for event in (0, 1, 2, 3, 0xFFFFFFFF):
            with self.subTest(event=event):
                self.assertEqual(run(True, event, False), run(False, event, False))
        self.assertEqual(run(True, 1, False)[0], [(SAY, 0x520F68, 0x252, 0xFFFFFFFF)])
        self.assertEqual(run(True, 0, False)[1], 0x16)

    def test_the_row_is_the_generator_s(self) -> None:
        self.assertEqual(RAINBOW[0]["after"], B.handler().hex().upper())


@unittest.skipUnless(B.EXE.is_file(), "stock New Believers executable not available")
class PainTotem(unittest.TestCase):
    """The totem's update 0x43A240 with its real live test 0x43A090 and solved test; sounds and effects are stubs."""

    THIS = 0x51DF00

    def setUp(self) -> None:
        import pefile
        from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc

        self.machines = {}
        for patched in (False, True):
            data = bytearray(B.EXE.read_bytes())
            for patch in PAIN["patches"] if patched else ():
                at, before, after = (int(patch["offset"], 16), bytes.fromhex(patch["before"]),
                                     bytes.fromhex(patch["after"]))
                self.assertEqual(data[at:at + len(before)], before)
                self.assertEqual(len(before), len(after))
                data[at:at + len(after)] = after
            pe = pefile.PE(data=bytes(data), fast_load=True)
            uc = Uc(UC_ARCH_X86, UC_MODE_32)
            uc.mem_map(B.BASE, (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF)
            uc.mem_write(B.BASE, pe.get_memory_mapped_image())
            uc.mem_map(0xA00000, 0x10000)
            uc.mem_map(RETURN, 0x1000)
            state = {"sounds": 0, "effects": set(), "made": [], "now": 1000}
            uc.hook_add(UC_HOOK_CODE, self.hook, state)
            self.machines[patched] = (uc, state)

    @staticmethod
    def hook(uc, address, _size, state) -> None:
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP

        esp = uc.reg_read(UC_X86_REG_ESP)

        def arg(i: int) -> int:
            return struct.unpack("<i", uc.mem_read(esp + 4 + 4 * i, 4))[0]

        if address == 0x41DA00:
            result, pop = state["sounds"], 1
        elif address == 0x41D460:
            state["sounds"] += 1
            result, pop = 0, 9
        elif address == 0x41D5A0:
            state["sounds"] -= 1
            result, pop = 0, 1
        elif address == 0x41E300:
            result, pop = next(i for i in range(16) if i not in state["effects"]), 10
            state["effects"].add(result)
            state["made"].append((arg(1), arg(2), arg(6)))
        elif address == 0x41E380:
            state["effects"].discard(arg(0))
            result, pop = 0, 1
        elif address == 0x425950:
            result, pop = 0x700000, 0
        elif address == 0x4036E0:
            result, pop = state["now"], 0
        else:
            return
        uc.reg_write(UC_X86_REG_EAX, result & 0xFFFFFFFF)
        uc.reg_write(UC_X86_REG_EIP, struct.unpack("<I", uc.mem_read(esp, 4))[0])
        uc.reg_write(UC_X86_REG_ESP, esp + 4 + 4 * pop)

    def call(self, patched: bool, function: int) -> int:
        from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBP, UC_X86_REG_EBX, UC_X86_REG_ECX,
                                       UC_X86_REG_EDI, UC_X86_REG_EIP, UC_X86_REG_ESI, UC_X86_REG_ESP)

        uc, _state = self.machines[patched]
        kept = {UC_X86_REG_EBX: 0x11, UC_X86_REG_ESI: 0x22, UC_X86_REG_EDI: 0x33, UC_X86_REG_EBP: 0x44}
        for register, value in kept.items():
            uc.reg_write(register, value)
        uc.mem_write(STACK, struct.pack("<I", RETURN))
        uc.reg_write(UC_X86_REG_ESP, STACK)
        uc.reg_write(UC_X86_REG_ECX, self.THIS)
        uc.emu_start(function, RETURN, count=5000)
        self.assertEqual(uc.reg_read(UC_X86_REG_EIP), RETURN)
        self.assertEqual(uc.reg_read(UC_X86_REG_ESP), STACK + 4)
        self.assertEqual({register: uc.reg_read(register) for register in kept}, kept)
        return uc.reg_read(UC_X86_REG_EAX) & 0xFF

    def put(self, patched: bool, solved: bool, until: int = 0, slot: int | None = None) -> None:
        uc, state = self.machines[patched]
        uc.mem_write(0x51E008 + 8 * 11, struct.pack("<i", 5 if solved else 0))
        uc.mem_write(0x51DF30 + 4 * 11, struct.pack("<i", 5))
        uc.mem_write(self.THIS + 0x10, struct.pack("<I", until))
        if slot is not None:
            uc.mem_write(self.THIS + 0x14, struct.pack("<i", slot))
            state["effects"] = {slot} - {-1}

    def update(self, patched: bool, times: int = 3) -> tuple[int, int]:
        for _ in range(times):
            self.call(patched, 0x43A240)
        state = self.machines[patched][1]
        return state["sounds"], len(state["effects"])

    def test_a_life_of_the_totem(self) -> None:
        for patched in (False, True):
            with self.subTest(patched=patched):
                state = self.machines[patched][1]
                state["effects"] = {0, 1}                       # two other effects are on the screen
                self.put(patched, False)
                self.machines[patched][0].mem_write(self.THIS + 0x14, b"\xFF" * 4)
                self.assertEqual(self.update(patched), (1, 3))          # live: the sound and the lightning
                self.put(patched, False, until=1075)
                self.assertEqual(self.update(patched), (0, 2))          # struck by lightning: 75 quiet seconds
                state["now"] = 1075
                self.assertEqual(self.update(patched), (1, 3))
                self.put(patched, True)
                self.assertEqual(self.update(patched), (0, 3 if patched else 2))
                self.assertEqual(self.call(patched, 0x43A090), 0)       # finished: it shocks nobody
                self.assertEqual(set(state["made"]), {(508, 1235, 7)})

    def test_a_village_whose_totem_is_already_finished(self) -> None:
        for patched, effects in ((False, 0), (True, 1)):
            self.put(patched, True, slot=-1)
            self.assertEqual(self.update(patched, 50), (0, effects))
            self.assertEqual(self.call(patched, 0x43A090), 0)

    def test_the_bytes(self) -> None:
        stock = B.EXE.read_bytes()
        code, end = B.lightning()
        self.assertEqual(PAIN["patches"][1]["after"], code.hex().upper())
        self.assertEqual(struct.unpack("<i", bytes.fromhex(PAIN["patches"][0]["after"]))[0] + B.RETARGET + 4, end)
        self.assertEqual(stock[B.RETARGET - B.BASE - 2:B.RETARGET - B.BASE], b"\x0F\x85")


class Rows(unittest.TestCase):
    def test_the_fix_is_in_fix_vanilla_bugs(self) -> None:
        self.assertEqual(len(RAINBOW), 1)
        self.assertIn(B.RAINBOW_DESCRIPTION, FIX["description"])
        self.assertTrue(FIX["description"].endswith(" **Needs no other patch.**"))
        self.assertIn(B.RAINBOW_CHANGE, FIX["behavior_changes"])

    def test_the_lightning_is_off_and_needs_guardians(self) -> None:
        import vv_fun_patcher_gui as gui

        self.assertIn(PAIN["id"], {row.id for row in patcher.load_public_fun_patches()})
        self.assertFalse(gui.owners_default_fun_patch_selection(PAIN["id"]))
        self.assertFalse(gui.default_fun_patch_selection(PAIN["id"]))
        isola = "vv5_guardians_of_isola_rewrite"
        with self.assertRaisesRegex(patcher.PatcherError, isola):
            patcher.resolve_fun_patch_ids([PAIN["id"]], game_id="vv5")
        self.assertIn(PAIN["id"], patcher.resolve_fun_patch_ids([isola, PAIN["id"]], game_id="vv5"))


if __name__ == "__main__":
    unittest.main()
