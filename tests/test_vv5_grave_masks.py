"""New Believers: a grave's portrait wears the mask its villager wore in life -- "VVFP Grave Masks.dll", the rows
"Heathen Masks on the Shrine to the Ancestors" and "Masks on the Mausoleum's Graves" (the owner, 2026-12-07).

EMULATED on the stock New Believers executable: the companion is started as the start-up chain starts it, then the
game's own code runs: the Mausoleum screen's row draw of one grave (0x43F749..0x43F93B, ebp the grave), whose head
draw `call 0x409CA0` at 0x43F910 the companion splices, and the game's own roster writer 0x464C70 (the burial's,
into the believers' Roster of the Dead 0x5481A8 or the Heathens' table), whose entry it splices.  Stood in for: the
row's text draws 0x409EB0 / 0x409BA0, the body fetches 0x451D00 / 0x451CA0, the head fetch 0x451DA0 (it answers an
offset and a sheet made from the head it is asked for, so a mask's fetch is told from the head's), the draw 0x409CA0
(recorded), rand 0x403660 and the epitaph text lookups 0x450D40 / 0x4506D0; "VVFP Heathen Mausoleum.dll"'s table and
the Origins companion's VvfpMaskOf are answered by the test.  The companion's file and the Deaths log live in an
in-memory file system, so what it writes and reads is real.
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
    from test_companion_installs_all_or_none import HAVE_EMULATOR, Machine, render, stock_path, whole_catalog
    from story_emulator import RETURN, STACK_TOP
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

DLL = ROOT / "assets" / "grave_masks" / "VVFP Grave Masks.dll"
SHRINE_FLAG = "VVFP Shrine Grave Masks.txt"
MAUSOLEUM_FLAG = "VVFP Mausoleum Grave Masks.txt"
MODES = ("stock", "collection_progression", "immediate_fixed")

MANAGER = 0x554148
RECORDS = MANAGER + 0x48
STRIDE = 0x2F44
AGE, SEX, NAME, HEAD, BODY = 0x1B8C, 0x1B90, 0x1B9C, 0x1BB8, 0x1BBC
HEALTH, CAUSE, PRESENT, FACTION, ORANGE, RED, ROLE = 0x1C40, 0x1C44, 0x1CD4, 0x1CEC, 0x1CED, 0x1CEE, 0x1CFC
ROSTER = 0x5481A8
ENTRY = 0x5C
SAVE_MANAGER = 0x4DACE0
SITES = {0x43F910: bytes.fromhex("E88BA3FCFF"), 0x464C70: bytes.fromhex("5155568 94C2408".replace(" ", ""))}
FAKE_MAUSOLEUM, FAKE_ORIGINS = 0x6F100000, 0x6F200000
MASK_SHEET = 0x7000_0000          # the stood-in fetch's sheet for head h: MASK_SHEET + h
DATA_FILE = ("C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save {0}\\Data\\Grave Masks\\"
             "Grave Masks - Save {0}.dat")
DEATHS_LOG = ("C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save {0}\\Logs\\Deaths and Disappearances\\"
              "Virtual Villagers 5 Deaths Log {1}.txt")
BLUE, ORANGE_MASK, RED_MASK, PURPLE, CHIEF = 1, 2, 3, 4, 5      # mask_line.h's numbers


def _skip() -> str | None:
    if not HAVE_EMULATOR:
        return "unicorn/pefile not installed"
    if not stock_path(5).is_file():
        return "stock executable not present (inputs/)"
    if not DLL.is_file():
        return f"{DLL} missing"
    return None


class Village(Machine):
    def __init__(self, flags: tuple[str, ...] = (SHRINE_FLAG, MAUSOLEUM_FLAG), *, exe: bytes | None = None,
                 mutate: tuple[int, int] | None = None, files: dict[str, bytes] | None = None):
        image = bytearray(exe if exe is not None else stock_path(5).read_bytes())
        if mutate is not None:
            image[mutate[0] - 0x400000] ^= mutate[1]
        super().__init__(bytes(image), DLL, present=flags)
        self.files: dict[str, bytes] = dict(files or {})
        self.handles: dict[int, list] = {}
        self.last_error = 0
        self.tick = 1000
        self.cosmetic: dict[int, int] = {}            # record -> the Origins companion's mask (1..5)
        self.draws: list[tuple[int, ...]] = []
        self.fetches: list[tuple[int, int, int, int]] = []
        self.heathens = self.alloc(0xBB84)
        for name, fn in (("CreateFileA", self._create_file), ("ReadFile", self._read_file),
                         ("WriteFile", self._write_file), ("FlushFileBuffers", lambda p: (1, 4)),
                         ("CloseHandle", self._close), ("MoveFileExA", self._move_file),
                         ("DeleteFileA", self._delete_file), ("GetLastError", lambda p: (p.last_error, 0)),
                         ("CreateDirectoryA", lambda p: (1, 8)), ("SHGetSpecialFolderPathA", self._documents),
                         ("GetFileAttributesA", self._attributes), ("GetFileSize", self._size),
                         ("GetModuleHandleA", self._module), ("GetProcAddress", self._proc),
                         ("GetTickCount", self._tick)):
            self.api_handlers[name] = fn
        self.table_at = self.alloc(0x40)
        self.stub(self.table_at, lambda p: (p.heathens, 0))
        self.stub(self.table_at + 0x10, lambda p: (p.heathen_count(), 0))
        self.stub(self.table_at + 0x20, lambda p: (p.cosmetic.get(p.arg(0), 0), 4))
        # The row draw's routines.
        self.stub(0x409EB0, lambda p: (0, 20))
        self.stub(0x409BA0, lambda p: (0, 16))
        self.stub(0x409B90, lambda p: (0, 12))
        self.stub(0x451D00, self._body_fetch(8))
        self.stub(0x451CA0, self._body_fetch(6))
        self.stub(0x451DA0, self._head_fetch)
        self.stub(0x409CA0, self._draw)
        # The writer's.
        self.words = self.alloc(0x1000)
        self.stub(0x403660, lambda p: (0, 0))
        self.stub(0x450D40, lambda p: (p.arg(0), 4))
        self.stub(0x4506D0, self._text)
        self.save_manager = self.alloc(0x18000)
        self.put32(SAVE_MANAGER, self.save_manager)
        self.slot(1)
        self.export("VvfpStartup", 5, 0)
        self.installed = self.export("VvfpGraveMasksInstalled")

    # ---- the APIs -----------------------------------------------------------------------------------------
    def _tick(self, p):
        return self.tick, 0

    def _documents(self, p):
        p.write(p.arg(1), b"C:\\Docs\0")
        return 1, 16

    def _module(self, p):
        if p.arg(0) == 0:
            return 0x400000, 4
        name = p.cstring(p.arg(0))
        return {"VVFP Heathen Mausoleum.dll": FAKE_MAUSOLEUM, "VVFP Origins Icons.dll": FAKE_ORIGINS}.get(name, 0), 4

    def _proc(self, p):
        module, name = p.arg(0), p.cstring(p.arg(1))
        if module == FAKE_MAUSOLEUM and name == "VvfpHeathenMausoleumTable":
            return self.table_at, 8
        if module == FAKE_MAUSOLEUM and name == "VvfpHeathenMausoleumCount":
            return self.table_at + 0x10, 8
        if module == FAKE_ORIGINS and name == "VvfpMaskOf":
            return self.table_at + 0x20, 8
        return 0, 8

    def _attributes(self, p):
        return (0x20 if p.cstring(p.arg(0)) in self.files else 0xFFFFFFFF), 4

    def _size(self, p):
        return len(self.files[self.handles[p.arg(0)][0]]), 8

    def _create_file(self, p):
        name, disposition = p.cstring(p.arg(0)), p.arg(4)
        if disposition == 3 and name not in self.files:                 # OPEN_EXISTING
            self.last_error = 2
            return 0xFFFFFFFF, 28
        if disposition != 3:
            self.files[name] = b""
        handle = 0x500 + len(self.handles) * 4
        while handle in self.handles:
            handle += 4
        self.handles[handle] = [name, 0]
        return handle, 28

    def _read_file(self, p):
        name, pos = self.handles[p.arg(0)]
        data = self.files[name][pos:pos + p.arg(2)]
        p.write(p.arg(1), data)
        p.put32(p.arg(3), len(data))
        self.handles[p.arg(0)][1] = pos + len(data)
        return 1, 20

    def _write_file(self, p):
        name = self.handles[p.arg(0)][0]
        self.files[name] += p.read(p.arg(1), p.arg(2))
        p.put32(p.arg(3), p.arg(2))
        return 1, 20

    def _close(self, p):
        self.handles.pop(p.arg(0), None)
        return 1, 4

    def _move_file(self, p):
        src, dst = p.cstring(p.arg(0)), p.cstring(p.arg(1))
        self.files[dst] = self.files.pop(src)
        return 1, 12

    def _delete_file(self, p):
        return int(self.files.pop(p.cstring(p.arg(0)), None) is not None), 4

    # ---- the game's routines stood in for -----------------------------------------------------------------
    def _text(self, p):
        at = self.words + (p.reg("ecx") & 0x3F) * 16
        p.write(at, b"Ep%d\0" % (p.reg("ecx") & 0x3FF))
        return at, 0

    def _body_fetch(self, pop_args: int):
        def fetch(p):
            out = p.arg(0)
            p.put32(out, 0)
            p.put32(out + 4, 0)
            return out, 4 * pop_args
        return fetch

    def _head_fetch(self, p):
        """(out, turn, sex, head, float scale, &sheet, &base): the cell's offset (head-dependent) and its sheet."""
        out, turn, sex, head, scale, sheet, base = (p.arg(i) for i in range(7))
        self.fetches.append((turn, sex, head, scale))
        p.put32(out, head * 2 + 1)
        p.put32(out + 4, head * 3 + 2)
        if sheet:
            p.put32(sheet, MASK_SHEET + head)
        if base:
            p.put32(base, 0)
        return out, 28

    def _draw(self, p):
        self.draws.append((p.reg("ecx"),) + tuple(p.arg(i) for i in range(7)))
        return 0, 28

    # ---- the village --------------------------------------------------------------------------------------
    def slot(self, slot: int) -> None:
        self.put32(self.save_manager + 0x17D80, slot)

    def heathen_count(self) -> int:
        n = 0
        while n < 500 and self.u32(self.heathens + n * ENTRY + 0x1C) != 0:
            n += 1
        return n

    def record(self, index: int, *, name: str, heathen: bool = False, age: int = 900, head: int = 4,
               body: int = 7, sex: int = 0, orange: bool = False, red: bool = False, role: int = 0) -> int:
        r = RECORDS + index * STRIDE
        self.write(r, bytes(STRIDE))
        self.write(r + NAME, name.encode("latin-1") + b"\0")
        self.put32(r + AGE, age)
        self.put32(r + SEX, sex)
        self.put32(r + HEAD, head)
        self.put32(r + BODY, body)
        self.put32(r + CAUSE, 2)
        self.write(r + FACTION, b"\x01" if heathen else b"\x00")
        self.write(r + ORANGE, b"\x01" if orange else b"\x00")
        self.write(r + RED, b"\x01" if red else b"\x00")
        self.put32(r + ROLE, role)
        return r

    def bury(self, record: int, *, shrine: bool) -> int:
        """The game's own roster writer 0x464C70 (thiscall (record, burier id)) on the believers' roster or the
        Heathens' table: the grave it wrote."""
        roster = self.heathens if shrine else ROSTER
        place = self.heathen_count() if shrine else self._stock_count()
        assert self.call(0x464C70, [record, 1001], ecx=roster) & 0xFF == 1
        return roster + place * ENTRY

    def _stock_count(self) -> int:
        n = 0
        while n < 500 and self.u32(ROSTER + n * ENTRY + 0x1C) != 0:
            n += 1
        return n

    def grave(self, *, shrine: bool, name: str, age: int = 900, head: int = 4, body: int = 7,
              sex: int = 0) -> int:
        """A grave written straight into a roster, as one dug before this companion was there."""
        at = (self.heathens + self.heathen_count() * ENTRY) if shrine else ROSTER + self._stock_count() * ENTRY
        self.write(at, bytes(ENTRY))
        self.write(at, name.encode("latin-1") + b"\0")
        self.put32(at + 0x1C, age)
        self.put32(at + 0x20, head)
        self.put32(at + 0x24, body)
        self.put32(at + 0x28, 1)
        self.put32(at + 0x34, 2)
        self.write(at + 0x33, b"\x01" if sex == 0 else b"\x00")
        return at

    def row(self, grave: int) -> list[tuple[int, ...]]:
        """The Mausoleum screen's row draw of `grave` (0x43F749..0x43F93B): the draws it made, after the body's."""
        renderer = self.alloc(0x10)
        self.set_reg("esp", STACK_TOP - 0x4000)
        self.write(STACK_TOP - 0x4000, bytes(0x200))
        self.set_reg("ebp", grave)
        self.set_reg("ebx", renderer)
        self.set_reg("esi", 300)
        self.set_reg("edi", 200)
        self.draws.clear()
        self.fetches.clear()
        self.run(0x43F749, 0x43F93B)
        assert all(d[0] == renderer for d in self.draws)
        return [d[1:] for d in self.draws]

    def proven(self, grave: int) -> int:
        return self.export("VvfpGraveMasksProven", grave)

    def kept(self, slot: int = 1) -> list[tuple[int, int, int, int, int, str]]:
        data = self.files.get(DATA_FILE.format(slot))
        if data is None:
            return []
        magic, version, game, count, file_slot = struct.unpack_from("<5I", data)
        assert (magic, version, game, file_slot) == (0x314D4756, 1, 5, slot)
        out = []
        for i in range(count):
            roster, mask, _, _, age, head, body = struct.unpack_from("<4B3i", data, 20 + i * 48)
            name = data[20 + i * 48 + 16: 20 + i * 48 + 48].split(b"\0")[0].decode("latin-1")
            out.append((roster, mask, age, head, body, name))
        return out


def death_record(n: int, name: str, *, age: int, head: int, body: int, grave: str, mask: str | None,
                 heathen: bool = False) -> str:
    lines = [f"Death {n}", f"  Name: {name}"]
    if mask:
        lines.append(f"  Mask: {mask}")
    if heathen:
        lines.append("  Faction: Isolan")
    lines += [f"  Age at death: {age}", "  Sex: Male", "  Cause of death: Old age", f"  Grave: {grave}",
              "  Epitaph: Nature's Friend", f"  Head: {head}", f"  Body: {body}", "  Likes: (none)",
              "  Dislikes: (none)", ""]
    return "\r\n".join(lines)


def deaths_log(*records: str) -> bytes:
    return ("Village: Test Tribe 1 (Save 1)\r\n\r\n" + "\r\n".join(records)).encode("latin-1")


@unittest.skipIf(_skip(), _skip() or "")
class GraveMasks(unittest.TestCase):
    def setUp(self):
        self.stock = stock_path(5).read_bytes()

    def head_and_mask(self, draws):
        self.assertEqual(len(draws), 3, draws)
        return draws[1], draws[2]

    # ---- the install ------------------------------------------------------------------------------------------
    def test_installs_with_either_row_and_not_without(self):
        self.assertEqual(Village((SHRINE_FLAG,)).installed, 1)
        self.assertEqual(Village((MAUSOLEUM_FLAG,)).installed, 1)
        self.assertEqual(Village(()).installed, 0)

    def test_the_sites_are_the_stock_bytes(self):
        for va, stock in SITES.items():
            self.assertEqual(self.stock[va - 0x400000: va - 0x400000 + len(stock)], stock, hex(va))

    def test_one_wrong_stock_byte_at_either_site_installs_nothing(self):
        for va in SITES:
            self.assertEqual(Village(mutate=(va + 1, 0x01)).installed, 0, hex(va))

    def test_the_sites_are_stock_in_every_mode_and_with_the_whole_catalog(self):
        for mode in MODES:
            exe = render(5, whole_catalog(5), mode)
            for va, stock in SITES.items():
                self.assertEqual(exe[va - 0x400000: va - 0x400000 + len(stock)], stock, (mode, hex(va)))
            self.assertEqual(Village(exe=exe).installed, 1, mode)

    # ---- off: the game's own portrait -------------------------------------------------------------------------
    def test_off_every_grave_is_drawn_as_the_stock_game_draws_it(self):
        def draws(flags, *, shrine):
            v = Village(flags)
            r = v.record(3, name="Pele", heathen=shrine, orange=True)
            v.cosmetic[r] = PURPLE
            return v.row(v.bury(r, shrine=shrine))
        for shrine, other_row in ((True, (MAUSOLEUM_FLAG,)), (False, (SHRINE_FLAG,))):
            stock = draws((), shrine=shrine)
            self.assertEqual(len(stock), 2, "the body and the head, nothing else")
            self.assertEqual(draws(other_row, shrine=shrine), stock, "the other row's toggle leaves this roster be")

    # ---- on: the mask, the game's own art, on the head --------------------------------------------------------
    def test_a_shrine_grave_wears_the_heathens_own_mask(self):
        v = Village((SHRINE_FLAG,))
        r = v.record(3, name="Palanke", heathen=True, orange=True, head=9, body=2)
        grave = v.bury(r, shrine=True)
        self.assertEqual(v.proven(grave), ORANGE_MASK)
        head, mask = self.head_and_mask(v.row(grave))
        kind = ORANGE_MASK - 1
        self.assertEqual(mask[0], MASK_SHEET + 0x1E + kind, "the mask sheet the game's own fetch answers")
        self.assertEqual((mask[3], mask[4]), (kind, 5), "row = the mask, column = the portrait's front facing")
        self.assertEqual((mask[5], mask[6]), (head[5], head[6]), "the head's own scale")
        # At the head's place: the head's offset put back, the mask's taken off (as the village draws it).
        head_off = (9 * 2 + 1, 9 * 3 + 2)
        mask_off = ((0x1E + kind) * 2 + 1, (0x1E + kind) * 3 + 2)
        self.assertEqual((mask[1], mask[2]),
                         (head[1] + head_off[0] - mask_off[0], head[2] + head_off[1] - mask_off[1]))
        game_head_fetch, ours_head, ours_mask = v.fetches[-3:]
        self.assertEqual(ours_head, game_head_fetch, "the head's offset asked exactly as the row asks it")
        self.assertEqual(ours_mask[:2] + ours_mask[3:], (5, game_head_fetch[1], game_head_fetch[3]),
                         "the same facing and float scale")
        self.assertEqual(ours_mask[2], 0x1E + kind)

    def test_each_heathen_look_red_purple_and_the_chief(self):
        for kw, expected in (({"red": True}, RED_MASK), ({"role": 14}, PURPLE), ({"role": 12}, PURPLE),
                             ({"role": 13}, CHIEF), ({}, BLUE)):
            v = Village((SHRINE_FLAG,))
            grave = v.bury(v.record(5, name="Amoa", heathen=True, **kw), shrine=True)
            _, mask = self.head_and_mask(v.row(grave))
            self.assertEqual(mask[3], expected - 1, kw)

    def test_a_mausoleum_grave_wears_a_believers_mask_and_off_does_not(self):
        v = Village((MAUSOLEUM_FLAG,))
        r = v.record(4, name="Maupiti", head=29, body=1)
        v.cosmetic[r] = PURPLE                    # a former Master who kept the purple mask
        grave = v.bury(r, shrine=False)
        _, mask = self.head_and_mask(v.row(grave))
        self.assertEqual((mask[0], mask[3]), (MASK_SHEET + 0x1E + 3, 3))
        v2 = Village((SHRINE_FLAG,))
        r2 = v2.record(4, name="Maupiti", head=29, body=1)
        v2.cosmetic[r2] = PURPLE
        self.assertEqual(len(v2.row(v2.bury(r2, shrine=False))), 2, "Masks on the Mausoleum's Graves off")

    def test_a_believer_who_wore_no_mask_is_drawn_without_one(self):
        v = Village()
        grave = v.bury(v.record(4, name="Lolo"), shrine=False)
        self.assertEqual(v.proven(grave), 0)
        self.assertEqual(len(v.row(grave)), 2)
        self.assertEqual(v.kept()[-1][:2], (0, 0), "kept as no mask")

    def test_a_childs_grave_gives_the_mask_the_childs_own_scale(self):
        v = Village((SHRINE_FLAG,))
        grave = v.bury(v.record(6, name="Kiri", heathen=True, age=150), shrine=True)
        head, mask = self.head_and_mask(v.row(grave))
        self.assertEqual(mask[5], head[5])
        game_head_fetch, _, ours_mask = v.fetches[-3:]
        self.assertNotEqual(game_head_fetch[3], 0x3F800000, "a child's portrait is smaller")
        self.assertEqual(ours_mask[3], game_head_fetch[3])

    # ---- the mask at death ------------------------------------------------------------------------------------
    def test_the_mask_is_kept_at_the_death_so_a_reused_slot_never_changes_it(self):
        v = Village()
        r = v.record(7, name="Yakani", heathen=True, red=True, head=28, body=29)
        grave = v.bury(r, shrine=True)
        self.assertEqual(v.kept(), [(1, RED_MASK, 900, 28, 29, "Yakani")])
        # The slot is reused by a newborn believer with another mask: the grave keeps the mask worn in life.
        v.record(7, name="Baby", age=1)
        v.cosmetic[r] = BLUE
        v.tick += 5000
        self.assertEqual(v.proven(grave), RED_MASK)

    def test_a_full_roster_writes_no_grave_and_keeps_no_mask(self):
        v = Village()
        for n in range(500):
            v.grave(shrine=False, name=f"Old{n}")
        r = v.record(3, name="Kapono", heathen=True, red=True)
        self.assertEqual(v.call(0x464C70, [r, 1001], ecx=ROSTER) & 0xFF, 0)
        self.assertEqual(v.kept(), [])

    def test_the_file_is_read_again_in_the_next_session(self):
        v = Village()
        grave_names = []
        r = v.record(2, name="Haapiti", heathen=True, role=15, head=11, body=3)
        v.bury(r, shrine=True)
        grave_names.append("Haapiti")
        later = Village(files=v.files)
        grave = later.grave(shrine=True, name="Haapiti", head=11, body=3)
        self.assertEqual(later.proven(grave), PURPLE)
        self.assertEqual(len(later.row(grave)), 3)

    def test_another_slots_file_proves_nothing_here(self):
        v = Village()
        v.bury(v.record(2, name="Haapiti", heathen=True, red=True), shrine=True)
        later = Village(files=v.files)
        later.slot(2)
        self.assertEqual(later.proven(later.grave(shrine=True, name="Haapiti")), 0)

    def test_a_grave_of_the_other_roster_is_not_this_ones(self):
        v = Village()
        v.bury(v.record(2, name="Twin", heathen=True, red=True), shrine=True)
        self.assertEqual(v.proven(v.grave(shrine=False, name="Twin")), 0)

    # ---- older graves: only what is proven --------------------------------------------------------------------
    def test_an_unproven_older_grave_stays_unmasked(self):
        v = Village()
        for shrine in (True, False):
            grave = v.grave(shrine=shrine, name="Urahia", head=23, body=0)
            self.assertEqual(v.proven(grave), 0)
            self.assertEqual(len(v.row(grave)), 2, "no mask is ever invented")

    def test_the_deaths_logs_mask_line_proves_an_older_grave(self):
        log = deaths_log(
            death_record(13, "Palanke Salongo", age=1299, head=9, body=2, mask="Orange Mask", heathen=True,
                         grave="the Shrine to the Ancestors (Adept Devotee)"),
            death_record(1, "Maupiti Peponi", age=1303, head=29, body=1, mask="Purple Mask",
                         grave="Master Farmer"),
            death_record(2, "Haapiti Peponi", age=1308, head=5, body=6, mask=None, grave="Master Farmer"))
        v = Village(files={DEATHS_LOG.format(1, 1): log})
        shrine = v.grave(shrine=True, name="Palanke Salongo", age=1299, head=9, body=2)
        believer = v.grave(shrine=False, name="Maupiti Peponi", age=1303, head=29, body=1)
        bare = v.grave(shrine=False, name="Haapiti Peponi", age=1308, head=5, body=6)
        self.assertEqual((v.proven(shrine), v.proven(believer), v.proven(bare)), (ORANGE_MASK, PURPLE, 0))
        self.assertEqual(self.head_and_mask(v.row(shrine))[1][3], ORANGE_MASK - 1)
        self.assertEqual(len(v.row(bare)), 2)

    def test_a_log_record_must_match_name_age_head_body_and_roster(self):
        log = deaths_log(death_record(3, "Amoa", age=1339, head=17, body=19, mask="Red Mask", heathen=True,
                                      grave="the Shrine to the Ancestors (Adept Scientist)"))
        v = Village(files={DEATHS_LOG.format(1, 1): log})
        self.assertEqual(v.proven(v.grave(shrine=True, name="Amoa", age=1339, head=17, body=19)), RED_MASK)
        for other in ({"age": 1340}, {"head": 18}, {"body": 20}, {"name": "Amoa2"}):
            kw = {"name": "Amoa", "age": 1339, "head": 17, "body": 19} | other
            self.assertEqual(v.proven(v.grave(shrine=True, **kw)), 0, other)
        self.assertEqual(v.proven(v.grave(shrine=False, name="Amoa", age=1339, head=17, body=19)), 0,
                         "a Shrine grave's record proves nothing for the believers' Mausoleum")

    def test_log_records_that_disagree_prove_nothing(self):
        log = deaths_log(
            death_record(3, "Amoa", age=1339, head=17, body=19, mask="Red Mask", grave="Master Doctor"),
            death_record(4, "Amoa", age=1339, head=17, body=19, mask="Blue Mask", grave="Master Doctor"))
        v = Village(files={DEATHS_LOG.format(1, 1): log})
        self.assertEqual(v.proven(v.grave(shrine=False, name="Amoa", age=1339, head=17, body=19)), 0)

    def test_the_later_numbered_logs_and_the_tribal_chiefs_mask_are_read(self):
        files = {DEATHS_LOG.format(1, 1): deaths_log(),
                 DEATHS_LOG.format(1, 2): deaths_log(death_record(
                     9, "Chief", age=1500, head=3, body=3, mask="Tribal Chief Mask", grave="Master Builder"))}
        v = Village(files=files)
        self.assertEqual(v.proven(v.grave(shrine=False, name="Chief", age=1500, head=3, body=3)), CHIEF)

    def test_what_was_kept_at_the_death_comes_before_the_log(self):
        v = Village()
        r = v.record(2, name="Kai", red=True, heathen=True, head=4, body=7)
        grave = v.bury(r, shrine=True)
        v.files[DEATHS_LOG.format(1, 1)] = deaths_log(death_record(
            1, "Kai", age=900, head=4, body=7, mask="Blue Mask", heathen=True,
            grave="the Shrine to the Ancestors (Adept Farmer)"))
        v.tick += 5000
        self.assertEqual(v.proven(grave), RED_MASK)


class GraveMasksDocumented(unittest.TestCase):

    def test_each_row_is_registered_bundled_and_documented(self):
        import json
        sys.path.insert(0, str(ROOT / "scripts"))
        import build_release
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        log = (ROOT / "docs" / "transparency-log.md").read_text(encoding="utf-8")
        guide = json.loads((ROOT / "data" / "how_to_use.json").read_text(encoding="utf-8"))
        for row_id, name in (("vv5_shrine_grave_masks", "Heathen Masks on the Shrine to the Ancestors"),
                             ("vv5_mausoleum_grave_masks", "Masks on the Mausoleum's Graves")):
            with self.subTest(row=row_id):
                row = json.loads((ROOT / "data" / f"{row_id}_feature.json").read_text(encoding="utf-8"))
                self.assertEqual(row["name"], name)
                self.assertIn(f"data/{row_id}_feature.json", build_release.FILES)
                self.assertIn(f"- Patch ID: `{row_id}`", readme)
                self.assertIn(row["description"], readme)
                self.assertIn(f"#### {name} (`{row_id}`)", log)
                self.assertEqual(len([e for e in guide["patches"] if row_id in e.get("ids", [])]), 1)
        self.assertIn("assets/grave_masks/VVFP Grave Masks.dll", build_release.FILES)

    def test_the_third_word_starts_it_at_bit_28(self):
        sys.path.insert(0, str(ROOT / "src"))
        import vv_fun_patcher as patcher
        header = (ROOT / "native" / "shared" / "startup_companions_3.h").read_text(encoding="utf-8")
        names = [line.strip().strip('",') for line in header.split("VVFP_STARTUP_COMPANIONS_3[] = {")[1]
                 .split("};")[0].splitlines() if line.strip().startswith('"')]
        self.assertEqual(names, list(patcher.STARTUP_LOADER_COMPANIONS_3))
        self.assertEqual(names.index("VVFP Grave Masks.dll"), 28)


if __name__ == "__main__":
    unittest.main()
