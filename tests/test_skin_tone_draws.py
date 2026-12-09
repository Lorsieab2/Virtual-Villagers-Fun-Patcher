"""Skin tones: the draws of The Secret City, The Tree of Life and New Believers ("VVFP Skin Tones.dll").

The DLL is run in the emulated game (tests/story_emulator.py, the Head Look's village and disk).  In The
Tree of Life and New Believers each site is the game's own `call` of the routine that fetches a villager's
head or body sheet, pointed at a stub that calls that routine and then hands on the villager's tone's copy
of the sheet.  In The Secret City the sites are the entries of the village's draw and of the thunk the
Villager Details portrait and an island event's figure call, where the sheet is the first argument.

Proved here, per game: every site installed, or none (a site that does not hold the game's own bytes; another
game); the fetcher gets the game's own arguments and its answer comes back untouched; a villager with a tone
gets that tone's sheet, built once by the game's own constructor from the game's own description of the
sheet, under the name "vvfp_skin_<NN>_<the game's name>"; the game's own sheet stays when a picture of the
set is missing, when the load fails, for a chosen Game's own, for a register that is no villager, and for a sheet that
is not a villager's (a mask); and all of it in the patcher's three modes with every patch.

The game's fetcher, allocator and sheet constructor are stood in for (they read the picture files through
the engine); the pictures are names on the emulator's disk -- a test-only sheet, nothing drawn.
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
    import pefile

    from head_look_emulation import Game
    from story_emulator import STACK_TOP
    from test_head_look import MODES, rendered, stock_exe, stock_path

    HAVE_EMULATOR = True
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

DLL = ROOT / "assets" / "skin_tones" / "VVFP Skin Tones.dll"
GAMES_OWN = 15


def write_twins(g, twins: str | None) -> None:
    """The Twins and triplets sliders the patcher writes beside the companions ("<same> <inherit> <random>")."""
    if twins is not None:
        folder = g.p.exe_path.decode().rsplit("\\", 1)[0]
        g.disk.folders.add((folder + "\\Virtual Villagers Fun Patcher Files").lower())
        g.disk.files[(folder + "\\Virtual Villagers Fun Patcher Files\\VVFP Skin Tones Twins.txt").lower()] = (
            twins.encode())

# native/vvfp_skin_tones/vvfp_skin_tones.c VV4_DRAWS / VV5_DRAWS.
DRAWS = {
    4: dict(alloc=0x470C5C, grid=0x40ABA0, one=0x40AB10, sheets=0x4C3B88, table=0x4E00E0,
            head=0x44EA00, body=0x44E960, head_sites=(0x467F36, 0x45F6BA, 0x45F99C),
            body_sites=(0x4681C7, 0x45F616, 0x45F917), grave_sites=(0x43D00F, 0x43CF8C), graves=0x5025C8,
            carry_desc=0x4C37C8, carry_rows=6, carry_entry=0x466770, carry_item=0x1CDC, carry_draw=0x44C640,
            carry_args=3, carry_return=0x4680D7, detail=0x409AD0, carry_extra=(0x4667DE, 0x466805),
            detail_sites=(0x45F75E, 0x45F787, 0x45F7AF, 0x45FA4E, 0x45FA73, 0x45FA99)),
    5: dict(alloc=0x47BBDC, grid=0x40B0A0, one=0x40B010, sheets=0x4D1DA8, table=0x5258B8,
            head=0x451DA0, body=0x451D00, head_sites=(0x47233B, 0x466DB7, 0x4670CC),
            body_sites=(0x472683, 0x466D17, 0x467047), grave_sites=(0x43F8DF, 0x43F85C), graves=0x5481A8,
            carry_desc=0x4D1A78, carry_rows=7, carry_entry=0x4701C0, carry_item=0x1D0C, carry_draw=0x44F380,
            carry_args=4, carry_return=0x472551, detail=0x409D00, carry_extra=(0x470232, 0x47025B),
            detail_sites=(0x466E81, 0x466EAA, 0x466ED3, 0x46717E, 0x4671A3, 0x4671C9)),
}
CARRY_STOCK = bytes.fromhex("8b44240456")       # the carried-item draw's entry: mov eax, [esp+4]; push esi
CARRYING = 0x1C4C                               # pregnant or nursing (The Tree of Life and New Believers)
LITTER = 0x1C50
BABY = 3                                        # the baby's cell on carrying.png, and the carried item
CLOTH_SACKS_SITE = 0x4667B4                     # "VVFP Cloth Sacks.dll"'s: never ours
SHEETS = ("female_heads", "female_bodies", "female_actions", "male_heads", "male_bodies", "male_actions",
          "bigheads", "bigbodies.png")
# files across, down; columns, rows -- the game's own descriptions (checked in test_the_sheet_descriptions).
GRIDS = ((2, 1, 16, 30), (2, 3, 32, 30), (1, 3, 17, 30), (2, 1, 16, 30), (2, 3, 32, 30), (1, 3, 17, 30),
         (2, 1, 12, 30), (0, 0, 2, 30))


def have(game: int) -> bool:
    return HAVE_EMULATOR and stock_path(game).is_file() and DLL.is_file()


# The Villager Details parents' draws (native/vvfp_skin_tones/vvfp_skin_tones.c VV2_DRAWS / VV3_DRAWS): the thunk,
# its four calls (father's body, head, mother's body, head), the child's register, the parents' names and looks.
PARENTS = {
    2: dict(thunk=0x4095D0, sites=(0x4458B6, 0x4458DF, 0x44590D, 0x44593B), reg="edi", father=0x57D, mother=0x596,
            looks=(0x5B0, 0x5B4, 0x5B8, 0x5BC), sheets=(6, 4, 2, 0)),
    3: dict(thunk=0x409F80, sites=(0x456C05, 0x456C31, 0x456C5E, 0x456C8C), reg="esi", father=0xDF8, mother=0xE11,
            looks=(0xE2C, 0xE30, 0xE34, 0xE38), sheets=(6, 4, 2, 0)),
}


def parent_draw(t, game: int, n: int, child: int, sheet: int) -> int:
    """Run the Details parents' call number `n` as the game reaches it; the sheet the thunk is then given."""
    p, d = t.p, PARENTS[game]
    esp = STACK_TOP - 0x4000
    args = (sheet, 0x50, 0xAA, 11, 0x3F4CCCCD)
    for i, value in enumerate(args):
        p.put32(esp + 4 * i, value)
    regs = dict(esp=esp, esi=0x55555555, edi=0x22222222, ecx=0x0C0C0C0C, eax=0x0A0A0A0A, edx=0x0D0D0D0D,
                ebx=0x11111111, ebp=0x33333333)
    regs[d["reg"]] = child
    for name, value in regs.items():
        p.set_reg(name, value)
    t.g.later()
    site = d["sites"][n]
    p.run(site, d["thunk"])
    assert p.reg("esp") == esp - 4 and p.u32(esp - 4) == site + 5, "the call's own return address"
    for name in ("esi", "edi", "ecx", "eax", "edx", "ebx", "ebp"):
        assert p.reg(name) == regs[name], name
    assert [p.u32(esp + 4 * i) for i in range(1, len(args))] == list(args[1:]), "the other arguments"
    return p.u32(esp)


def parents_family(t, game: int, own_tone=None):
    """A child (tone 1) whose father Keoni4 lives (tone 4) and whose mother Lani5 died (tone 9 in her
    snapshot); the child's record keeps their names and looks."""
    d = PARENTS[game]
    child = t.villager(0, i=3)
    father = t.villager(0, i=4)
    p = t.p
    p.write(child + d["father"], b"Keoni4\0")             # (the parents' names are part of who the child is)
    p.write(child + d["mother"], b"Lani5\0")
    for at, value in zip(d["looks"], (4, 7, 6, 9)):
        p.put32(child + at, value)
    for record, tone in ((child, 1), (father, 4)):      # once both are in the village
        t.g.later()
        assert p.export("VvfpSkinToneSet", game, record, tone) == 1
    path, data = snapshot_file(game, 1, [("Lani5", 1300, 6, 9, 9)])
    t.g.disk.files[path] = data
    return child, father


def snapshot_file(game: int, slot: int, people: list[tuple[str, int, int, int, int]]) -> tuple[str, bytes]:
    """The emulated disk's path and the bytes of a version-2 Revive snapshot file (src/vv_revive_backfill.py's
    writer) holding (name, age at death, head, body, tone) for each departed villager."""
    import vv_revive_backfill as rb
    age_at, _sex, name_at, _cap, head_at, body_at = rb.LAYOUT[game][:6]
    stride = {1: 0x3D8, 2: 0xE48C, 3: 0x1F8C, 4: 0x2E3C, 5: 0x2F44}[game]
    snaps = []
    for name, age, head, body, tone in people:
        record = bytearray(stride)
        record[name_at:name_at + len(name)] = name.encode()
        struct.pack_into("<iii", record, 0, 0, 0, 0)
        for at, value in ((age_at, age), (head_at, head), (body_at, body)):
            struct.pack_into("<i", record, at, value)
        data = b"".join(bytes(record[o:o + n]) for o, n in rb.SAVED[game])
        snaps.append(rb.Snapshot(game, data, flags=rb.SKIN, skin_tone=tone, skin_birth=tone))
    path = (f"C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save {slot}\\Data\\Revive Snapshots\\"
            f"Virtual Villagers {game} Revive Snapshots - Save {slot}.dat")
    return path.lower(), rb.build(game, snaps)


def departed_file(game: int, slot: int, people: list[tuple[str, int, int, int, int, int]]) -> tuple[str, bytes]:
    """The emulated disk's path and the bytes of the Skin Tones window's departed file (src/vv_skin_tones.py
    pack_departed) giving (name, age at death or -1, head, body, tone, birth tone) for each departed villager."""
    import vv_skin_tones as vst
    entries = [vst.Departed(name.encode(), age, head, body, tone, birth) for name, age, head, body, tone, birth in people]
    path = (f"C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save {slot}\\Data\\Skin Tones\\"
            f"{vst.departed_name(slot)}")
    return path.lower(), vst.pack_departed(game, entries)


def put_departed(t, path: str, data: bytes) -> None:
    """The departed file on the emulated disk, its folders with it (the patcher makes them when it writes it)."""
    t.g.disk.files[path] = data
    folder = path.rsplit("\\", 1)[0]
    while folder.count("\\") > 1:
        t.g.disk.folders.add(folder)
        folder = folder.rsplit("\\", 1)[0]


# The record's head and body (native/shared/sex_change.h VV_SEX_LAYOUT), as VvfpSkinToneGive reads them.
LOOKS = {1: (0x360, 0x364), 2: (0x548, 0x54C), 3: (0xDF0, 0xDF4), 4: (0x1BB8, 0x1BBC), 5: (0x1BB8, 0x1BBC)}


def revive_check(case, t, game: int) -> None:
    """Revive's write (VvfpSkinToneGive with the snapshot's tone 3, birth 3): a villager whose name, head and body
    the departed file gives tone 6 (birth 2) keeps 6, and the snapshot's birth tone; with no birth tone in the
    snapshot, the entry's.  Anyone else keeps the snapshot's."""
    p = t.p
    head_at, body_at = LOOKS[game]
    back = t.g.villager(5, "Lani5", age=900)
    other = t.g.villager(6, "Lani6", age=900)
    for record in (back, other):
        p.put32(record + head_at, 6)
        p.put32(record + body_at, 9)
    path, data = departed_file(game, 1, [("Lani5", -1, 6, 9, 6, 2), ("Lani6", -1, 6, 8, 7, 0)])
    put_departed(t, path, data)
    t.g.later()
    case.assertEqual(p.export("VvfpSkinToneGive", game, back, 3 | (3 << 8)), 1)
    t.g.later()
    case.assertEqual(p.export("VvfpSkinToneOf", game, back), 6 | (3 << 8), "the departed file's tone")
    case.assertEqual(p.export("VvfpSkinToneGive", game, back, 3), 1)
    t.g.later()
    case.assertEqual(p.export("VvfpSkinToneOf", game, back), 6 | (2 << 8), "and its birth tone when none was kept")
    case.assertEqual(p.export("VvfpSkinToneGive", game, other, 3 | (3 << 8)), 1)
    t.g.later()
    case.assertEqual(p.export("VvfpSkinToneOf", game, other), 3 | (3 << 8), "other looks: the snapshot's tone")
    # A snapshot that kept no tone (Revive hands over 0) never comes back untoned (the owner: "everyone gets
    # whatever skin tone they're set to"): the departed file's tone (Default/Base Game too), else the last tone a
    # Revive snapshot of that name and looks kept, else one rolled as a random villager's.
    kept = t.g.villager(7, "Lani7", age=900)
    rolled = t.g.villager(8, "Lani8", age=900)
    default = t.g.villager(9, "Lani9", age=900)
    for record, looks in ((kept, (6, 10)), (rolled, (6, 11)), (default, (6, 12))):
        p.put32(record + head_at, looks[0])
        p.put32(record + body_at, looks[1])
    path, data = departed_file(game, 1, [("Lani5", -1, 6, 9, 6, 2), ("Lani6", -1, 6, 8, 7, 0),
                                         ("Lani9", -1, 6, 12, 15, 0)])
    put_departed(t, path, data)
    snap_path, snap_data = snapshot_file(game, 1, [("Lani7", 1300, 6, 10, 4)])
    t.g.disk.files[snap_path] = snap_data
    t.g.later()
    for record, want, why in ((back, 6, "no tone kept: the departed file's"),
                              (kept, 4, "no tone kept, none in the departed file: the last snapshot's"),
                              (default, 15, "the departed file's Default/Base Game is kept as set")):
        case.assertEqual(p.export("VvfpSkinToneGive", game, record, 0), 1, why)
        t.g.later()
        case.assertEqual(p.export("VvfpSkinToneOf", game, record) & 0xFF, want, why)
    case.assertEqual(p.export("VvfpSkinToneGive", game, rolled, 0), 1)
    t.g.later()
    case.assertIn(p.export("VvfpSkinToneOf", game, rolled) & 0xFF, range(1, 11), "nothing known: a rolled tone")


class Draws:
    """One game with the DLL started, a villager, and the engine's routines stood in for."""

    def __init__(self, game: int, exe: bytes | None = None, start: bool = True, twins: str | None = None):
        self.game, self.d = game, DRAWS[game]
        self.g = Game(game, exe if exe is not None else stock_exe(game), start=False, dll=DLL)
        write_twins(self.g, twins)
        p = self.p = self.g.p
        p.api_handlers["QueryPerformanceCounter"] = self._counter
        self.own = []                       # the game's own eight sheets, as its registry holds them
        for k in range(8):
            sheet = p.alloc(0x40)
            p.put32(self.d["sheets"] + k * 0x30 + 0x2C, sheet)
            self.own.append(sheet)
        self.own_carrying = p.alloc(0x40)       # carrying.png, as the registry holds it
        p.put32(self.d["carry_desc"] + 0x2C, self.own_carrying)
        self.manager = p.alloc(0x40)            # the sprite manager: +0x24 carrying.png, +0x28 the other items
        self.other_items = p.alloc(0x40)
        p.put32(self.manager + 0x24, self.own_carrying)
        p.put32(self.manager + 0x28, self.other_items)
        self.fetched, self.built, self.fail_load = [], [], False
        self.drawn = []
        self.next_sheet = self.own[3]
        p.stub(self.d["head"], lambda p: self._fetch(p, 5, 0x1C))
        p.stub(self.d["body"], lambda p: self._fetch(p, 6, 0x20))
        p.stub(self.d["carry_draw"], self._world_draw)
        p.stub(self.d["detail"], self._detail_draw)
        p.stub(self.d["alloc"], lambda p: (p.alloc(0x70), 0))
        p.stub(self.d["grid"], lambda p: self._construct(p, 6))
        p.stub(self.d["one"], lambda p: self._construct(p, 3))
        if start:
            p.export("VvfpStartup", game, 0)
        self.images = p.exe_path.decode().rsplit("\\", 1)[0] + "\\Images\\"

    def _counter(self, p):
        p.write(p.arg(0), struct.pack("<Q", 0x1234567))
        return 1, 4

    def _fetch(self, p, out_at: int, pop: int):
        """The game's fetcher: the sheet through its out pointer, its first argument back."""
        args = [p.arg(i) for i in range(pop // 4)]
        self.fetched.append((p.reg("ecx"), args))
        if args[out_at]:
            p.put32(args[out_at], self.next_sheet)
        return args[0], pop

    def _construct(self, p, count: int):
        obj = p.reg("ecx")
        args = [p.arg(i) for i in range(count)]
        name = p.cstring(args[0])
        self.built.append((name,) + ((p.cstring(args[1]),) + tuple(args[2:]) if count == 6 else tuple(args[1:])))
        p.put32(obj + 0x10, 0 if self.fail_load else 40)       # the cell width: 0 after a load that failed
        return obj, 4 * count

    def _world_draw(self, p):
        """The world draw the carried item calls: thiscall(sheet, x, y, cell, alpha)."""
        self.drawn.append((p.arg(0), p.arg(3), p.u32(self.manager + 0x24), p.reg("ecx")))
        return 0, 0x14

    def _detail_draw(self, p):
        """The Details figures' draw: thiscall(sheet, x, y, cell, scale, 0)."""
        self.drawn.append((p.arg(0), p.arg(3), [p.arg(i) for i in range(1, 6)], p.reg("ecx")))
        return 0, 0x18

    def carrying_picture(self, tone: int) -> None:
        self.g.disk.files[(self.images + f"vvfp_skin_{tone:02d}_carrying.png").lower()] = b"png"

    def carrier(self, tone: int, i: int = 3, conceived: bool = True, carrying: int = 1, litter: int = 1):
        """A villager of `tone` holding the baby (the carried item 3); (record, the baby's tone kept at a
        conception, or 0 when `conceived` is False)."""
        record = self.villager(tone, i)
        p = self.p
        p.put32(record + CARRYING, carrying)
        p.put32(record + LITTER, litter)
        p.put32(record + self.d["carry_item"], BABY)
        held = 0
        if conceived:
            self.g.later()
            held = p.export("VvfpSkinToneConceived", self.game, record, 0)
            # A tone 1..10, or Default/Base Game (GAMES_OWN, 15): since #910 it is one of the eleven tones a baby
            # can be given at a conception (the 5% surprise and Random inheritance both pick from all eleven).
            assert 1 <= held <= 10 or held == GAMES_OWN, held
        return record, held

    def carry(self, record: int, item: int | None = None) -> list:
        """The village's carried-item draw entered for `record`; (sheet, cell) of each of its draws."""
        p, d = self.p, self.d
        if item is not None:
            p.put32(record + d["carry_item"], item)
        esp = STACK_TOP - 0x4000
        args = [record, 120, 212, 0x3F800000][:d["carry_args"]]
        p.put32(esp, d["carry_return"])
        for i, value in enumerate(args):
            p.put32(esp + 4 + 4 * i, value)
        self.drawn.clear()
        self.g.later()
        for name, value in (("esp", esp), ("ecx", self.manager), ("esi", 0x11111111), ("ebx", 0x22222222),
                            ("edi", 0x33333333), ("ebp", 0x44444444)):
            p.set_reg(name, value)
        p.run(d["carry_entry"], d["carry_return"])
        assert p.reg("esp") == esp + 4 + 4 * len(args), "the draw's arguments were not popped once"
        assert (p.reg("esi"), p.reg("ebx"), p.reg("edi"), p.reg("ebp")) == (0x11111111, 0x22222222, 0x33333333,
                                                                          0x44444444)
        assert p.u32(self.manager + 0x24) == self.own_carrying, "the manager's carrying sheet was not put back"
        for n, (sheet, _, then, ecx) in enumerate(self.drawn):
            assert ecx == 0x4DB9F8 if self.game == 4 else ecx == 0x521078
            assert then == sheet or sheet == self.other_items or n > 0
        return [(sheet, cell) for sheet, cell, _, _ in self.drawn]

    def detail(self, site: int, record: int, sheet: int, cell: int = BABY) -> int:
        """A Details figure's `call` of the draw as the game reaches it; the sheet the draw then got."""
        p = self.p
        esp = STACK_TOP - 0x4000
        args = [sheet, 30, 40, cell, 0xC8, 0]
        for i, value in enumerate(args):
            p.put32(esp + 4 * i, value)
        self.drawn.clear()
        self.g.later()
        for name, value in (("esp", esp), ("esi", record), ("ecx", 0x0C0C0C0C), ("ebx", 0x11111111),
                            ("edi", 0x22222222), ("ebp", 0x33333333)):
            p.set_reg(name, value)
        p.run(site, site + 5)
        assert p.reg("esp") == esp + 0x18, "the draw's arguments were not popped once"
        assert (p.reg("esi"), p.reg("ebx"), p.reg("edi"), p.reg("ebp")) == (record, 0x11111111, 0x22222222, 0x33333333)
        assert len(self.drawn) == 1
        got, got_cell, rest, ecx = self.drawn[0]
        assert ecx == 0x0C0C0C0C and got_cell == cell and rest == args[1:], "the draw's own arguments changed"
        return got

    def picture(self, tone: int, k: int, missing: int = -1) -> None:
        """Every file of tone `tone`'s copy of sheet `k` on the disk (but number `missing`)."""
        across, down, _, _ = GRIDS[k]
        base = f"vvfp_skin_{tone:02d}_{SHEETS[k]}"
        names = [f"{base}{a}{d}.png" for a in range(across) for d in range(down)] if across else [base]
        for n, name in enumerate(names):
            if n != missing:
                self.g.disk.files[(self.images + name).lower()] = b"png"

    def villager(self, tone: int, i: int = 3) -> int:
        record = self.g.villager(i, f"Keoni{i}", age=600)
        if tone:
            self.g.later()
            assert self.p.export("VvfpSkinToneSet", self.game, record, tone) == 1
        return record

    def draw(self, site: int, record: int, sheet: int, ebp: int = 0x33333333) -> int:
        """Run the site's `call` as the game reaches it; the sheet the draw would then use."""
        p, head = self.p, site in self.d["head_sites"] or site == self.d["grave_sites"][0]
        count = 7 if head else 8
        esp = STACK_TOP - 0x4000
        out, point = p.alloc(8), p.alloc(8)
        args = [point, 5, 0, 7, 0x3F800000, out, 0] if head else [point, 3, 0, 9, 4, 0x3F800000, out, 0]
        for i, value in enumerate(args):
            p.put32(esp + 4 * i, value)
        p.put32(out, 0)
        self.next_sheet = sheet
        self.fetched.clear()
        self.g.later()
        for name, value in (("esp", esp), ("esi", record), ("ecx", self.d["table"]), ("ebx", 0x11111111),
                            ("edi", 0x22222222), ("ebp", ebp)):
            p.set_reg(name, value)
        p.run(site, site + 5)
        assert p.reg("esp") == esp + 4 * count, "the fetcher's arguments were not popped once"
        assert p.reg("eax") == point, "the fetcher's answer did not come back"
        assert (p.reg("esi"), p.reg("ebx"), p.reg("edi"), p.reg("ebp")) == (record, 0x11111111, 0x22222222, ebp)
        assert self.fetched == [(self.d["table"], args)], "the fetcher did not get the game's own arguments"
        return p.u32(out)


class _Base:
    GAME = 0

    def sites(self):
        d = DRAWS[self.GAME]
        return [(va, d["head"]) for va in d["head_sites"]] + [(va, d["body"]) for va in d["body_sites"]]

    def stock_call(self, va: int, target: int) -> bytes:
        return b"\xE8" + struct.pack("<i", target - (va + 5))

    def all_sites(self):
        """Every site of the game: (va, its stock five bytes, the opcode written there)."""
        d = DRAWS[self.GAME]
        calls = (self.sites() + [(va, d["detail"]) for va in d["detail_sites"]]
                 + [(va, d["carry_draw"]) for va in d["carry_extra"]]
                 + list(zip(d["grave_sites"], (d["head"], d["body"]))))
        return [(va, self.stock_call(va, target), b"\xE8") for va, target in calls] + [
            (d["carry_entry"], CARRY_STOCK, b"\xE9")]

    def test_the_sites_are_the_games_own_calls(self):
        pe = pefile.PE(data=stock_exe(self.GAME))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        for va, stock, _ in self.all_sites():
            with self.subTest(site=hex(va)):
                self.assertEqual(image[va - base:va - base + 5], stock)

    def test_the_carried_item_and_the_details_baby(self):
        """The carried-item draw reads the item at the record's carry field and draws an item below 0x50 (VV4
        0x46) from the manager's +0x24 sheet with the item as the cell, any twin or triplet again by the
        litter; each Details block is gated by the carrying field and draws cell 3 from the same sheet."""
        pe = pefile.PE(data=stock_exe(self.GAME))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        d = DRAWS[self.GAME]
        entry = image[d["carry_entry"] - base:d["carry_entry"] - base + 0xA0]
        self.assertEqual(entry[5:11], b"\x8b\xb0" + struct.pack("<I", d["carry_item"]), "mov esi, [eax + item]")
        self.assertEqual(entry.count(b"\x8b\x47\x24") + entry.count(b"\x8b\x57\x24") + entry.count(b"\x8b\x4f\x24"), 3,
                         "three reads of the manager's +0x24 sheet")
        self.assertEqual(entry.count(b"\x83\xb9" + struct.pack("<I", LITTER)) + entry.count(b"\x83\xb8" + struct.pack("<I", LITTER)), 2)
        global_sheet = {4: 0x50E58C, 5: 0x55416C}[self.GAME]
        for va in d["detail_sites"]:
            block = image[va - base - 0x30:va - base]
            with self.subTest(site=hex(va)):
                self.assertIn(b"\x6a\x03", block, "cell 3")
                self.assertIn(struct.pack("<I", global_sheet), block, "the manager's carrying sheet")
        # carrying.png's description: one file, 13 columns.
        fields = struct.unpack_from("<12I", image, d["carry_desc"] - base)
        name = image[fields[1] - base:fields[1] - base + 16].split(b"\0")[0]
        self.assertEqual((name, fields[2], fields[3], fields[5]), (b"carrying.png", 13, d["carry_rows"], 0))

    def test_the_sheet_descriptions(self):
        pe = pefile.PE(data=stock_exe(self.GAME))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        for k, name in enumerate(SHEETS):
            at = DRAWS[self.GAME]["sheets"] + k * 0x30 - base
            fields = struct.unpack_from("<8I", image, at)
            got = image[fields[1] - base:fields[1] - base + 32].split(b"\0")[0].decode()
            with self.subTest(sheet=name):
                self.assertEqual((got, fields[5], fields[6], fields[2], fields[3]), (name,) + GRIDS[k])

    def test_installs_every_site(self):
        t = Draws(self.GAME)
        self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 1)
        for va, stock, opcode in self.all_sites():
            with self.subTest(site=hex(va)):
                now = t.p.read(va, 5)
                self.assertEqual(now[:1], opcode)
                self.assertNotEqual(now, stock)
        if self.GAME == 4:
            self.assertEqual(t.p.read(CLOTH_SACKS_SITE, 5), self.stock_call(CLOTH_SACKS_SITE, DRAWS[4]["carry_draw"]),
                             "the Cloth Sacks' carried-item call is left alone")

    def test_all_or_nothing(self):
        for va, _, _ in self.all_sites():
            for k in (0, 4):
                exe = bytearray(stock_exe(self.GAME))
                pe = pefile.PE(data=bytes(exe))
                exe[pe.get_offset_from_rva(va + k - 0x400000)] ^= 0xFF
                t = Draws(self.GAME, bytes(exe))
                with self.subTest(site=hex(va), byte=k):
                    self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 0)
                    for other, stock, _ in self.all_sites():
                        if other != va:
                            self.assertEqual(t.p.read(other, 5), stock)

    def test_another_game_installs_nothing(self):
        t = Draws(self.GAME, start=False)
        t.p.export("VvfpStartup", 3, 0)
        self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 0)
        for va, stock, _ in self.all_sites():
            self.assertEqual(t.p.read(va, 5), stock)

    # ---- the held baby ----------------------------------------------------------------------------

    def test_the_memorial_list_reads_the_grave_in_ebp(self):
        """Each memorial figure's grave comes from the roster's accessor into EBP (VV4 0x45D650 / VV5 0x464E70
        on the roster); the fetches read its head +0x20 and body +0x24, the old-head test its age +0x1C."""
        pe = pefile.PE(data=stock_exe(self.GAME))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        d = DRAWS[self.GAME]
        body_va = d["grave_sites"][1]
        before = image[body_va - base - 0x90:body_va - base]
        self.assertIn(b"\x81\x7d\x1c\x4c\x04\x00\x00", before, "cmp dword [ebp+0x1c], 0x44c")
        self.assertIn(b"\x8b\x55\x24", before, "mov edx, [ebp+0x24]")
        head_va = d["grave_sites"][0]
        self.assertIn(b"\x8b\x55\x20", image[head_va - base - 0x30:head_va - base], "mov edx, [ebp+0x20]")
        accessor = image[body_va - base - 0x200:body_va - base]
        self.assertIn(b"\xb9" + struct.pack("<I", d["graves"]), accessor, "mov ecx, <the roster>")
        self.assertIn(b"\x8b\xe8", accessor, "mov ebp, eax")

    def grave(self, n: int, name: str, age: int, head: int, body: int, base: int | None = None) -> int:
        at = (DRAWS[self.GAME]["graves"] if base is None else base) + n * 0x5C
        p = self.t.p
        p.write(at, name.encode().ljust(0x19, b"\0"))
        for off, value in ((0x1C, age), (0x20, head), (0x24, body)):
            p.put32(at + off, value)
        return at

    def test_the_memorial_figure_is_drawn_in_the_departed_villagers_tone(self):
        t = self.t = Draws(self.GAME)
        d = DRAWS[self.GAME]
        t.villager(0)                                   # a village to sync against
        path, data = snapshot_file(self.GAME, 1, [("Malia", 1250, 6, 9, 8), ("Malia", 900, 2, 3, 2)])
        t.g.disk.files[path] = data
        for k in (0, 1):
            t.picture(8, k)
            t.picture(2, k)
        grave = self.grave(2, "Malia", 1250, 6, 9)
        head = t.draw(d["grave_sites"][0], 0x44444444, t.own[0], ebp=grave)
        self.assertNotIn(head, t.own)
        self.assertEqual(t.built[-1][0], "vvfp_skin_08_female_heads")
        body = t.draw(d["grave_sites"][1], 0x44444444, t.own[1], ebp=grave)
        self.assertNotIn(body, t.own)
        self.assertEqual(t.built[-1][0], "vvfp_skin_08_female_bodies")
        # the other Malia (another age at death, other looks): her own tone
        other = self.grave(3, "Malia", 900, 2, 3)
        t.draw(d["grave_sites"][0], 0x44444444, t.own[0], ebp=other)
        self.assertEqual(t.built[-1][0], "vvfp_skin_02_female_heads")
        # no snapshot of that person, a grave outside the roster (and no Heathen Mausoleum), a mask: the game's own
        nobody = self.grave(4, "Malia", 1250, 7, 9)
        self.assertEqual(t.draw(d["grave_sites"][0], 0x44444444, t.own[0], ebp=nobody), t.own[0])
        outside = self.grave(0, "Malia", 1250, 6, 9, base=t.p.alloc(0x200))
        self.assertEqual(t.draw(d["grave_sites"][0], 0x44444444, t.own[0], ebp=outside), t.own[0])
        mask = t.p.alloc(0x40)
        self.assertEqual(t.draw(d["grave_sites"][0], 0x44444444, mask, ebp=grave), mask)

    def _departed_graves(self, departed: bytes | None):
        """Four graves, a snapshot for Malia (tone 8) and Pua (tone 8), and `departed` as the departed file; the
        name of the sheet each grave's head and body are drawn from (None: the game's own)."""
        t = self.t = Draws(self.GAME)
        d = DRAWS[self.GAME]
        t.villager(0)
        path, data = snapshot_file(self.GAME, 1, [("Malia", 1250, 6, 9, 8), ("Pua", 900, 3, 4, 8)])
        t.g.disk.files[path] = data
        if departed is not None:
            put_departed(t, departed_file(self.GAME, 1, [])[0], departed)
        for tone in (3, 5, 7, 8):
            for k in (0, 1):
                t.picture(tone, k)
        graves = {"Malia": self.grave(2, "Malia", 1250, 6, 9), "Kai": self.grave(3, "Kai", 1100, 2, 3),
                  "Noe": self.grave(4, "Noe", 1300, 1, 2), "Pua": self.grave(5, "Pua", 900, 3, 4)}
        built, names = {}, {}
        for who, grave in graves.items():
            got = []
            for site, k in zip(d["grave_sites"], (0, 1)):
                before = len(t.built)
                sheet = t.draw(site, 0x44444444, t.own[k], ebp=grave)
                if len(t.built) == before + 1:
                    names[sheet] = t.built[-1][0]           # a tone's sheet, built the first time it is drawn
                got.append(None if sheet == t.own[k] else names[sheet])
            built[who] = tuple(got)
        return built

    def test_the_departed_file_gives_each_grave_its_tone(self):
        """The Skin Tones window's departed file: Malia 3 (over her snapshot's 8), Kai 5 (no snapshot), Noe 7 (no
        age at death known: any grave of that name and looks), Pua Default/Base Game (the game's own over her
        snapshot's 8)."""
        _, departed = departed_file(self.GAME, 1, [
            ("Malia", 1250, 6, 9, 3, 3), ("Kai", 1100, 2, 3, 5, 0), ("Noe", -1, 1, 2, 7, 7),
            ("Pua", 900, 3, 4, GAMES_OWN, 0), ("Kai", 1100, 2, 4, 8, 0)])
        built = self._departed_graves(departed)
        self.assertEqual(built, {
            "Malia": ("vvfp_skin_03_female_heads", "vvfp_skin_03_female_bodies"),
            "Kai": ("vvfp_skin_05_female_heads", "vvfp_skin_05_female_bodies"),
            "Noe": ("vvfp_skin_07_female_heads", "vvfp_skin_07_female_bodies"),
            "Pua": (None, None)})

    def test_without_the_departed_file_the_snapshots_tone(self):
        built = self._departed_graves(None)
        self.assertEqual(built, {"Malia": ("vvfp_skin_08_female_heads", "vvfp_skin_08_female_bodies"),
                                 "Kai": (None, None), "Noe": (None, None),
                                 "Pua": ("vvfp_skin_08_female_heads", "vvfp_skin_08_female_bodies")})
        # another game's file, or one whose count is not its size: nobody is in it
        _, other = departed_file(3 if self.GAME != 3 else 4, 1, [("Malia", 1250, 6, 9, 3, 3)])
        _, short = departed_file(self.GAME, 1, [("Malia", 1250, 6, 9, 3, 3)])
        for bad in (other, short[:-1]):
            with self.subTest(size=len(bad)):
                self.assertEqual(self._departed_graves(bad)["Malia"],
                                 ("vvfp_skin_08_female_heads", "vvfp_skin_08_female_bodies"))

    def test_revive_keeps_the_departed_files_tone(self):
        t = self.t = Draws(self.GAME)
        t.villager(0)
        revive_check(self, t, self.GAME)

    def test_the_skin_tones_windows_entries_are_drawn_in_their_tone(self):
        """The Skin Tones window end to end (src/vv_skin_tones_everyone.py new_files, the bytes Apply writes): Malia
        (died at 1250, a snapshot of tone 8) set to 5, and Kai (no snapshot) and Noe (gone, no age) set by a
        whole-generation Set to 7: each grave is drawn from that tone's sheet."""
        import vv_skin_tones_everyone as everyone
        people = everyone.People(Path("."), self.GAME, 1, "Tribe", [
            everyone.Entry(1, "Malia", "Female", 1, "Died", 8, False, key=(b"Malia", 1250, 6, 9), head=6, body=9),
            everyone.Entry(2, "Kai", "Female", 2, "Died", 0, False, key=(b"Kai", 1100, 2, 3), head=2, body=3),
            everyone.Entry(3, "Noe", "Female", 2, "Disappeared", 0, False, key=(b"Noe", -1, 1, 2), head=1, body=2),
            everyone.Entry(4, "Pua", "Female", 2, "Died", 8, False, key=(b"Pua", 900, 3, 4), head=3, body=4)],
            None, None)
        changes = {1: 5, **everyone.plan_generation(people, 2, 7, hand_set={4})}
        self.assertEqual(changes, {1: 5, 2: 7, 3: 7}, "Pua was set by hand: the generation's Set leaves her")
        _main, departed = everyone.new_files(people, changes)
        built = self._departed_graves(departed)
        self.assertEqual(built["Malia"], ("vvfp_skin_05_female_heads", "vvfp_skin_05_female_bodies"))
        self.assertEqual(built["Kai"], ("vvfp_skin_07_female_heads", "vvfp_skin_07_female_bodies"))
        self.assertEqual(built["Noe"], ("vvfp_skin_07_female_heads", "vvfp_skin_07_female_bodies"))
        self.assertEqual(built["Pua"], ("vvfp_skin_08_female_heads", "vvfp_skin_08_female_bodies"), "her snapshot's")

    def test_the_memorial_keeps_the_games_own_without_snapshots(self):
        t = self.t = Draws(self.GAME)
        d = DRAWS[self.GAME]
        t.villager(0)
        t.picture(8, 0)
        grave = self.grave(2, "Malia", 1250, 6, 9)
        self.assertEqual(t.draw(d["grave_sites"][0], 0x44444444, t.own[0], ebp=grave), t.own[0])

    def test_the_held_baby_is_drawn_in_its_own_tone_in_the_village(self):
        t = Draws(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, held = t.carrier(2, litter=3)
        drawn = t.carry(record)
        self.assertEqual(len(drawn), 3, "the baby and two more of the litter")
        sheets = {sheet for sheet, _ in drawn}
        self.assertEqual(len(sheets), 1, "triplets are alike")
        self.assertNotIn(t.own_carrying, sheets)
        self.assertEqual([cell for _, cell in drawn], [BABY] * 3)
        self.assertEqual(t.built, [(f"vvfp_skin_{held:02d}_carrying.png", 13, DRAWS[self.GAME]["carry_rows"])],
                         "the baby's own tone (not the carrier's), built once by the game's own description")
        self.assertEqual(t.carry(record), drawn, "the same sheet every time")
        self.assertEqual(len(t.built), 1)

    def test_the_held_baby_is_drawn_in_its_own_tone_in_the_details(self):
        t = Draws(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, held = t.carrier(9)
        seen = set()
        for site in DRAWS[self.GAME]["detail_sites"]:
            with self.subTest(site=hex(site)):
                got = t.detail(site, record, t.own_carrying)
                self.assertNotEqual(got, t.own_carrying)
                seen.add(got)
                other = t.p.alloc(0x40)
                self.assertEqual(t.detail(site, record, other), other, "a sheet that is not carrying.png")
                self.assertEqual(t.detail(site, record, t.own_carrying, cell=4), t.own_carrying, "a cell that is no baby")
        self.assertEqual(len(seen), 1)
        self.assertEqual(t.built, [(f"vvfp_skin_{held:02d}_carrying.png", 13, DRAWS[self.GAME]["carry_rows"])])
        village = t.carry(record)
        self.assertEqual(village[0][0], seen.pop(), "the village and the Details: the same baby")

    def test_the_held_baby_is_chosen_on_first_sight(self):
        t = Draws(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, _ = t.carrier(6, conceived=False, litter=2)
        self.assertEqual(t.p.export("VvfpSkinTonePending", self.GAME, record), 0)
        drawn = t.carry(record)
        held = t.p.export("VvfpSkinTonePending", self.GAME, record)
        self.assertTrue(1 <= held <= 10, "chosen and kept")
        self.assertEqual(len({sheet for sheet, _ in drawn}), 1, "twins are alike")
        self.assertEqual(t.built, [(f"vvfp_skin_{held:02d}_carrying.png", 13, DRAWS[self.GAME]["carry_rows"])])
        self.assertEqual(t.p.export("VvfpSkinToneGet", self.GAME, record), 6, "the carrier's own tone is untouched")
        self.assertEqual(t.carry(record), drawn)
        self.assertEqual(t.p.export("VvfpSkinTonePending", self.GAME, record), held, "chosen once")

    def test_the_games_own_carrying_otherwise(self):
        t = Draws(self.GAME)
        record, held = t.carrier(4)
        self.assertEqual(t.carry(record), [(t.own_carrying, BABY)], "no picture of the baby's tone")
        self.assertEqual(t.detail(DRAWS[self.GAME]["detail_sites"][0], record, t.own_carrying), t.own_carrying)
        t2 = Draws(self.GAME)
        for tone in range(1, 11):
            t2.carrying_picture(tone)
        fruit, _ = t2.carrier(5, i=4, conceived=False, carrying=0)
        self.assertEqual(t2.carry(fruit, item=7), [(t2.own_carrying, 7)], "a carried item that is no baby")
        self.assertEqual(t2.carry(fruit, item=BABY), [(t2.own_carrying, BABY)],
                         "item 3 with no baby's tone kept and nobody pregnant or nursing: nothing is chosen")
        self.assertEqual(t2.p.export("VvfpSkinTonePending", self.GAME, fruit), 0)
        item = 0x50 if self.GAME == 5 else 0x46
        self.assertEqual(t2.carry(fruit, item=item), [(t2.other_items, 0)], "the other items' sheet")
        nobody = t2.g.record(40)
        t2.p.put32(nobody + DRAWS[self.GAME]["carry_item"], BABY)
        t2.p.put32(nobody + CARRYING, 1)
        self.assertEqual(t2.carry(nobody), [(t2.own_carrying, BABY)], "a record nobody holds")
        self.assertEqual(t2.built, [])

    def test_a_carrying_load_that_fails_keeps_the_games_own(self):
        t = Draws(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, _ = t.carrier(3)
        t.fail_load = True
        self.assertEqual(t.carry(record), [(t.own_carrying, BABY)])
        t.fail_load = False
        self.assertEqual(t.carry(record), [(t.own_carrying, BABY)], "tried once, not again in this session")
        self.assertEqual(len(t.built), 1)

    def test_a_villager_with_a_tone_is_drawn_from_that_tones_sheet(self):
        t = Draws(self.GAME)
        record = t.villager(7)
        for k in range(8):
            t.picture(7, k)
        seen = {}
        for site, _ in self.sites():
            head = site in DRAWS[self.GAME]["head_sites"]
            for k in ((0, 3, 6) if head else (1, 2, 4, 5, 7)):
                with self.subTest(site=hex(site), sheet=SHEETS[k]):
                    got = t.draw(site, record, t.own[k])
                    self.assertNotIn(got, t.own, "the game's own sheet was handed on")
                    self.assertNotEqual(got, 0)
                    self.assertEqual(seen.setdefault(k, got), got, "one sheet for a tone, however often drawn")
        across = {k: GRIDS[k] for k in range(8)}
        expected = sorted(
            (f"vvfp_skin_07_{SHEETS[k]}",) + ((".png",) + across[k] if across[k][0] else across[k][2:]) for k in range(8))
        self.assertEqual(sorted(t.built), expected, "each built once, by the game's own description")

    def test_another_tone_is_another_sheet(self):
        t = Draws(self.GAME)
        a, b = t.villager(2, 3), t.villager(9, 4)
        t.picture(2, 3)
        t.picture(9, 3)
        site = DRAWS[self.GAME]["head_sites"][0]
        first, second = t.draw(site, a, t.own[3]), t.draw(site, b, t.own[3])
        self.assertNotEqual(first, second)
        self.assertEqual({name for name, *_ in t.built}, {"vvfp_skin_02_male_heads", "vvfp_skin_09_male_heads"})

    def test_the_games_own_sheet_when_the_tones_is_not_all_there(self):
        site = DRAWS[self.GAME]["body_sites"][0]
        for missing in range(6):                            # male_bodies is six files
            t = Draws(self.GAME)
            record = t.villager(5)
            t.picture(5, 4, missing=missing)
            with self.subTest(missing=missing):
                self.assertEqual(t.draw(site, record, t.own[4]), t.own[4])
                self.assertEqual(t.built, [], "nothing is loaded from half a set")
        t = Draws(self.GAME)
        record = t.villager(5)
        self.assertEqual(t.draw(site, record, t.own[7]), t.own[7], "no picture at all")
        t.picture(5, 4)
        self.assertNotIn(t.draw(site, record, t.own[4]), t.own, "the whole set is there")
        self.assertEqual(t.draw(site, record, t.own[1]), t.own[1], "the women's bodies of that tone are not there")

    def test_a_load_that_fails_keeps_the_games_own(self):
        t = Draws(self.GAME)
        record = t.villager(5)
        t.picture(5, 3)
        t.fail_load = True
        site = DRAWS[self.GAME]["head_sites"][0]
        self.assertEqual(t.draw(site, record, t.own[3]), t.own[3])
        t.fail_load = False
        self.assertEqual(t.draw(site, record, t.own[3]), t.own[3], "tried once, not again in this session")
        self.assertEqual(len(t.built), 1)

    def test_games_own_chosen_and_no_villager_and_other_sheets_are_the_games_own(self):
        t = Draws(self.GAME)
        record = t.villager(GAMES_OWN)
        for k in range(8):
            for tone in range(1, 11):
                t.picture(tone, k)
        head, body = DRAWS[self.GAME]["head_sites"][0], DRAWS[self.GAME]["body_sites"][0]
        self.assertEqual(t.draw(head, record, t.own[3]), t.own[3], "Game's own chosen")
        self.assertEqual(t.draw(body, record, t.own[4]), t.own[4], "Game's own chosen")
        toned = t.villager(4, 6)
        mask_sheet = t.p.alloc(0x40)
        self.assertEqual(t.draw(head, toned, mask_sheet), mask_sheet, "a sheet that is not a villager's (a mask)")
        self.assertEqual(t.draw(head, toned + 8, t.own[3]), t.own[3], "ESI is not a villager's record")
        self.assertEqual(t.draw(head, t.g.record(40), t.own[3]), t.own[3], "a record nobody holds")
        self.assertEqual(t.built, [])
        self.assertNotIn(t.draw(head, toned, t.own[3]), t.own, "and the villager with a tone is still toned")

    def test_every_mode_with_every_patch(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                t = Draws(self.GAME, rendered(self.GAME, mode))
                self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 1)
                record = t.villager(8)
                t.picture(8, 0)
                t.picture(8, 1)
                d = DRAWS[self.GAME]
                self.assertNotIn(t.draw(d["head_sites"][0], record, t.own[0]), t.own)
                self.assertNotIn(t.draw(d["body_sites"][0], record, t.own[1]), t.own)
                self.assertEqual(t.draw(d["body_sites"][0], record, t.own[4]), t.own[4])
                for tone in range(1, 11):
                    t.carrying_picture(tone)
                # A conception may roll Default/Base Game (15, one of the eleven tones since #910): that baby is
                # drawn with the game's own carrying art.  Conceive until one rolls a real tone, which is toned.
                toned = False
                for i in range(5, 13):
                    carrier, held = t.carrier(5, i=i)
                    if held == GAMES_OWN:
                        self.assertEqual(t.carry(carrier)[0][0], t.own_carrying)
                        self.assertEqual(t.detail(d["detail_sites"][3], carrier, t.own_carrying), t.own_carrying)
                        continue
                    self.assertNotEqual(t.carry(carrier)[0][0], t.own_carrying)
                    self.assertNotEqual(t.detail(d["detail_sites"][3], carrier, t.own_carrying), t.own_carrying)
                    toned = True
                    break
                self.assertTrue(toned, "no conception rolled a real tone")


# ---- The Secret City ------------------------------------------------------------------------------

VV3 = dict(alloc=0x46EC93, grid=0x40AF90, one=0x40AF10, sheets=0x4AAE60, slots=0x59E110 + 0x127C20,
           slot_at=(0x10, 0x18, 0x00, 0x08, 0x14, 0x1C, 0x04, 0x0C), village=0x42E5E0, thunk=0x409FB0,
           entry=0x4093A0, renderer=0x58F6F8,
           # the held baby: carrying.png (id 0x71, 13 x 4) kept at manager + 0x127C44; the carried-item draw (the
           # record's item +0xF20, the litter +0xE90) through the world draw; the Details portrait's three draws of
           # cell 3 (ESI the record, gated by the expecting field +0xE8C).
           manager=0x59E110, carry_slot=0x59E110 + 0x127C44, carry_desc=0x4A95A0 + 0x71 * 0x30, carry_entry=0x45F7E0,
           carry_item=0xF20, litter=0xE90, carrying=0xE8C, world_draw=0x42E510, detail_draw=0x409FC0,
           detail_sites=(0x456B56, 0x456B80, 0x456BAB), carry_extra=(0x45F855, 0x45F87E))
SHEETS3 = ("female_heads.png", "female_heads_old.png", "female_bodies", "female_actions", "male_heads.png",
           "male_heads_old.png", "male_bodies", "male_actions")
GRIDS3 = ((0, 0, 8, 30), (0, 0, 8, 30), (2, 3, 32, 30), (1, 3, 17, 30)) * 2
VILLAGE_STOCK, THUNK_STOCK = bytes.fromhex("db44240853"), bytes.fromhex("8b09e9e9f3ffff")


class Draws3:
    """The Secret City with the DLL started and the engine's allocator and constructors stood in for."""

    def __init__(self, exe: bytes | None = None, start_as: int = 3, twins: str | None = None):
        self.g = Game(3, exe if exe is not None else stock_exe(3), start=False, dll=DLL)
        write_twins(self.g, twins)
        p = self.p = self.g.p
        p.api_handlers["QueryPerformanceCounter"] = lambda p: (p.write(p.arg(0), struct.pack("<Q", 0x1234567)) or 1, 4)
        self.own = []
        for k in range(8):
            sheet = p.alloc(0x40)
            p.put32(VV3["slots"] + VV3["slot_at"][k], sheet)
            self.own.append(sheet)
        self.built, self.fail_load = [], False
        self.own_carrying = p.alloc(0x40)       # carrying.png, as the manager keeps it
        p.put32(VV3["carry_slot"], self.own_carrying)
        self.drawn = []
        p.stub(VV3["alloc"], lambda p: (p.alloc(0x34), 0))
        p.stub(VV3["grid"], lambda p: self._construct(p, 6))
        p.stub(VV3["one"], lambda p: self._construct(p, 3))
        p.stub(VV3["world_draw"], self._world_draw)
        p.stub(VV3["detail_draw"], self._detail_draw)
        p.export("VvfpStartup", start_as, 0)
        self.images = p.exe_path.decode().rsplit("\\", 1)[0] + "\\Images\\"

    def _world_draw(self, p):
        """The world draw the carried item calls: thiscall(sheet, x, y, cell, scale)."""
        self.drawn.append((p.arg(0), p.arg(3), p.u32(VV3["carry_slot"]), p.reg("ecx")))
        return 0, 0x14

    def _detail_draw(self, p):
        """The Details portrait's draw: thiscall(sheet, x, y, cell, scale, 1)."""
        self.drawn.append((p.arg(0), p.arg(3), [p.arg(i) for i in range(1, 6)], p.reg("ecx")))
        return 0, 0x18

    def carrying_picture(self, tone: int) -> None:
        self.g.disk.files[(self.images + f"vvfp_skin_{tone:02d}_carrying.png").lower()] = b"png"

    def carrier(self, tone: int, i: int = 3, conceived: bool = True, carrying: int = 1, litter: int = 1):
        record = self.villager(tone, i)
        p = self.p
        p.put32(record + VV3["carrying"], carrying)
        p.put32(record + VV3["litter"], litter)
        p.put32(record + VV3["carry_item"], BABY)
        held = 0
        if conceived:
            self.g.later()
            held = p.export("VvfpSkinToneConceived", 3, record, 0)
            assert 1 <= held <= 10 or held == GAMES_OWN, held
        return record, held

    def carry(self, record: int, item: int | None = None) -> list:
        """The village's carried-item draw entered for `record`; (sheet, cell) of each of its draws."""
        p = self.p
        if item is not None:
            p.put32(record + VV3["carry_item"], item)
        esp = STACK_TOP - 0x4000
        stop = VV3["carry_entry"] + 0xAA        # the nops after its `ret 0xC`: a return address that is no code
        for i, value in enumerate((stop, record, 120, 212)):
            p.put32(esp + 4 * i, value)
        self.drawn.clear()
        self.g.later()
        for name, value in (("esp", esp), ("ecx", VV3["manager"]), ("esi", 0x11111111), ("ebx", 0x22222222),
                            ("edi", 0x33333333), ("ebp", 0x44444444)):
            p.set_reg(name, value)
        p.run(VV3["carry_entry"], stop)
        assert p.reg("esp") == esp + 0x10, "the draw's arguments were not popped once"
        assert (p.reg("esi"), p.reg("ebx"), p.reg("edi"), p.reg("ebp")) == (0x11111111, 0x22222222, 0x33333333,
                                                                          0x44444444)
        assert p.u32(VV3["carry_slot"]) == self.own_carrying, "the manager's carrying sheet was not put back"
        for n, (sheet, _, then, ecx) in enumerate(self.drawn):
            assert ecx == VV3["renderer"] and (then == sheet or n > 0)
        return [(sheet, cell) for sheet, cell, _, _ in self.drawn]

    def detail(self, site: int, record: int, sheet: int, cell: int = BABY) -> int:
        """A Details portrait's `call` of the draw as the game reaches it; the sheet the draw then got."""
        p = self.p
        esp = STACK_TOP - 0x4000
        args = [sheet, 0x78, 0xFD, cell, 0xC8, 1]
        for i, value in enumerate(args):
            p.put32(esp + 4 * i, value)
        self.drawn.clear()
        self.g.later()
        for name, value in (("esp", esp), ("esi", record), ("ecx", 0x0C0C0C0C), ("ebx", 0x11111111),
                            ("edi", 0x22222222), ("ebp", 0x33333333)):
            p.set_reg(name, value)
        p.run(site, site + 5)
        assert p.reg("esp") == esp + 0x18, "the draw's arguments were not popped once"
        assert (p.reg("esi"), p.reg("ebx"), p.reg("edi"), p.reg("ebp")) == (record, 0x11111111, 0x22222222, 0x33333333)
        assert len(self.drawn) == 1
        got, got_cell, rest, ecx = self.drawn[0]
        assert ecx == 0x0C0C0C0C and got_cell == cell and rest == args[1:], "the draw's own arguments changed"
        return got

    def _construct(self, p, count: int):
        obj = p.reg("ecx")
        args = [p.arg(i) for i in range(count)]
        name = p.cstring(args[0])
        self.built.append((name,) + ((p.cstring(args[1]),) + tuple(args[2:]) if count == 6 else tuple(args[1:])))
        p.put32(obj + 0x10, 0 if self.fail_load else 40)
        return obj, 4 * count

    def picture(self, tone: int, k: int, missing: int = -1) -> None:
        across, down, _, _ = GRIDS3[k]
        base = f"vvfp_skin_{tone:02d}_{SHEETS3[k]}"
        names = [f"{base}{a}{d}.png" for a in range(across) for d in range(down)] if across else [base]
        for n, name in enumerate(names):
            if n != missing:
                self.g.disk.files[(self.images + name).lower()] = b"png"

    def villager(self, tone: int, i: int = 3) -> int:
        record = self.g.villager(i, f"Keoni{i}", age=600)
        if tone:
            self.g.later()
            assert self.p.export("VvfpSkinToneSet", 3, record, tone) == 1
        return record

    def _enter(self, start: int, until: int, esi: int, sheet: int, ecx: int):
        p = self.p
        esp = STACK_TOP - 0x4000
        for i, value in enumerate((0x00C0FFEE, sheet, 120, 212, 9, 5, 0x3F800000)):
            p.put32(esp + 4 * i, value)
        regs = dict(esp=esp, esi=esi, ecx=ecx, eax=0x0A0A0A0A, edx=0x0D0D0D0D, ebx=0x11111111, edi=0x22222222,
                    ebp=0x33333333)
        for name, value in regs.items():
            p.set_reg(name, value)
        self.g.later()
        p.run(start, until)
        return esp, regs

    def village(self, record: int, sheet: int) -> int:
        """The village's draw entered for a villager; the sheet it then draws from."""
        p = self.p
        esp, regs = self._enter(VV3["village"], VV3["village"] + 5, record, sheet, VV3["renderer"])
        assert p.reg("esp") == esp - 4 and p.u32(esp - 4) == regs["ebx"], "the entry's own `push ebx` was not run once"
        for name in ("esi", "ecx", "eax", "edx", "ebx", "edi", "ebp"):
            assert p.reg(name) == regs[name], name
        assert [p.u32(esp + 4 * i) for i in (0, 2, 3, 4, 5, 6)] == [0x00C0FFEE, 120, 212, 9, 5, 0x3F800000]
        return p.u32(esp + 4)

    def thunk(self, esi: int, sheet: int) -> int:
        """The thunk entered (the Villager Details portrait, a figure, or the village's draw after it)."""
        p = self.p
        holder = p.alloc(8)
        p.put32(holder, 0x00ABCDEF)
        esp, regs = self._enter(VV3["thunk"], VV3["entry"], esi, sheet, holder)
        assert p.reg("esp") == esp and p.reg("ecx") == 0x00ABCDEF, "the thunk's own `mov ecx, [ecx]` was not run once"
        for name in ("esi", "eax", "edx", "ebx", "edi", "ebp"):
            assert p.reg(name) == regs[name], name
        return p.u32(esp + 4)


@unittest.skipUnless(HAVE_EMULATOR and have(3), "unicorn/pefile, the stock VV3 or the DLL is missing")
class TheSecretCity(unittest.TestCase):
    def test_the_sites_and_the_sheet_descriptions(self):
        pe = pefile.PE(data=stock_exe(3))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        self.assertEqual(image[VV3["village"] - base:VV3["village"] - base + 5], VILLAGE_STOCK)
        self.assertEqual(image[VV3["thunk"] - base:VV3["thunk"] - base + 7], THUNK_STOCK)
        for k, name in enumerate(SHEETS3):
            fields = struct.unpack_from("<8I", image, VV3["sheets"] + k * 0x30 - base)
            got = image[fields[1] - base:fields[1] - base + 32].split(b"\0")[0].decode()
            with self.subTest(sheet=name):
                self.assertEqual((fields[0], got, fields[5], fields[6], fields[2], fields[3]), (0x84 + k, name) + GRIDS3[k])
        # The loader 0x45C730 stores sheet 0x84 + k at manager + 0x127C20 + slot_at[k]: `mov [esi + disp32], eax`.
        loader = image[0x45C730 - base:0x45C730 - base + 0x110]
        for k, at in enumerate(VV3["slot_at"]):
            push = loader.index(b"\x68" + struct.pack("<I", 0x84 + k))
            store = loader.index(b"\x89\x86" + struct.pack("<I", 0x127C20 + at))
            self.assertLess(push, store, SHEETS3[k])

    def test_installs_both_sites(self):
        t = Draws3()
        self.assertEqual(t.p.export("VvfpSkinToneDrawn", 3), 1)
        self.assertEqual(t.p.read(VV3["village"], 1), b"\xE9")
        self.assertEqual(t.p.read(VV3["thunk"], 1) + t.p.read(VV3["thunk"] + 5, 2), b"\xE9\x90\x90")

    def test_all_or_nothing(self):
        for va, stock in ((VV3["village"], VILLAGE_STOCK), (VV3["thunk"], THUNK_STOCK)):
            for k in (0, len(stock) - 1):
                exe = bytearray(stock_exe(3))
                pe = pefile.PE(data=bytes(exe))
                exe[pe.get_offset_from_rva(va + k - 0x400000)] ^= 0xFF
                t = Draws3(bytes(exe))
                with self.subTest(site=hex(va), byte=k):
                    self.assertEqual(t.p.export("VvfpSkinToneDrawn", 3), 0)
                    other, other_stock = ((VV3["thunk"], THUNK_STOCK) if va == VV3["village"]
                                          else (VV3["village"], VILLAGE_STOCK))
                    self.assertEqual(t.p.read(other, len(other_stock)), other_stock)

    def test_another_game_installs_nothing(self):
        t = Draws3(start_as=2)
        self.assertEqual(t.p.export("VvfpSkinToneDrawn", 3), 0)
        self.assertEqual(t.p.read(VV3["village"], 5), VILLAGE_STOCK)
        self.assertEqual(t.p.read(VV3["thunk"], 7), THUNK_STOCK)

    def test_a_villager_with_a_tone_is_drawn_from_that_tones_sheet(self):
        t = Draws3()
        record = t.villager(7)
        for k in range(8):
            t.picture(7, k)
        for k in range(8):
            with self.subTest(sheet=SHEETS3[k]):
                in_village = t.village(record, t.own[k])
                self.assertNotIn(in_village, t.own)
                self.assertEqual(t.thunk(record, t.own[k]), in_village, "the Details portrait: the same sheet")
                # The village's draw goes on to the thunk with the renderer in ESI and the sheet already chosen.
                self.assertEqual(t.thunk(VV3["renderer"], in_village), in_village)
        expected = sorted((f"vvfp_skin_07_{SHEETS3[k]}",) + ((".png",) + GRIDS3[k] if GRIDS3[k][0] else GRIDS3[k][2:])
                          for k in range(8))
        self.assertEqual(sorted(t.built), expected, "each built once, by the game's own description")

    def test_the_details_parents_are_drawn_in_their_own_tones(self):
        pe = pefile.PE(data=stock_exe(3))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        d = PARENTS[3]
        for site in d["sites"]:
            self.assertEqual(image[site - base:site - base + 5], b"\xE8" + struct.pack("<i", d["thunk"] - (site + 5)))
        # sheets: male bodies, male heads, female bodies, female heads; looks: the father's body, head, mother's...
        for site, k, look in zip(d["sites"], d["sheets"], (d["looks"][1], d["looks"][0], d["looks"][3], d["looks"][2])):
            block = image[site - base - 0x2C:site - base]
            with self.subTest(site=hex(site)):
                self.assertIn(struct.pack("<I", VV3["slots"] + VV3["slot_at"][k]), block)
                self.assertIn(struct.pack("<I", look), block)
        t = Draws3()
        for k in range(8):
            for tone in (1, 4, 9):
                t.picture(tone, k)
        child, _ = parents_family(t, 3)
        for n, (k, tone) in enumerate(zip(d["sheets"], (4, 4, 9, 9))):
            with self.subTest(call=n):
                got = parent_draw(t, 3, n, child, t.own[k])
                self.assertNotIn(got, t.own)
                self.assertEqual(t.built[-1][0], f"vvfp_skin_{tone:02d}_{SHEETS3[k]}")
        # a mother with no snapshot of those looks keeps the game's own; so does a register that is no villager
        t.p.put32(child + d["looks"][2], 5)
        self.assertEqual(parent_draw(t, 3, 3, child, t.own[0]), t.own[0])
        self.assertEqual(parent_draw(t, 3, 0, 0x01234567, t.own[6]), t.own[6])

    def test_the_details_parents_take_the_departed_files_tone(self):
        """The departed mother Lani5 drawn in the departed file's tone 7, not her snapshot's 9; the living father
        Keoni4 still in his own tone 4 though the file names a Keoni4 of his looks."""
        d = PARENTS[3]
        t = Draws3()
        for k in range(8):
            for tone in (4, 7, 9):
                t.picture(tone, k)
        child, _ = parents_family(t, 3)
        put_departed(t, *departed_file(3, 1, [("Lani5", 1300, 6, 9, 7, 7), ("Keoni4", -1, 4, 7, 9, 9)]))
        for n, (k, tone) in enumerate(zip(d["sheets"], (4, 4, 7, 7))):
            with self.subTest(call=n):
                got = parent_draw(t, 3, n, child, t.own[k])
                self.assertNotIn(got, t.own)
                self.assertEqual(t.built[-1][0], f"vvfp_skin_{tone:02d}_{SHEETS3[k]}")

    def test_revive_keeps_the_departed_files_tone(self):
        t = Draws3()
        t.villager(0)
        revive_check(self, t, 3)

    def test_the_games_own_sheet_otherwise(self):
        t = Draws3()
        toned, own = t.villager(4, 3), t.villager(GAMES_OWN, 4)
        t.picture(4, 4)                                             # only the men's young heads of tone 4
        t.picture(4, 6, missing=2)                                  # the men's bodies: one file short
        for tone in range(1, 11):
            t.picture(tone, 0)
        self.assertNotIn(t.village(toned, t.own[4]), t.own)
        self.assertEqual(t.village(toned, t.own[5]), t.own[5], "no picture of that sheet")
        self.assertEqual(t.village(toned, t.own[6]), t.own[6], "half a set")
        self.assertEqual(t.village(own, t.own[0]), t.own[0], "Game's own chosen")
        self.assertEqual(t.thunk(own, t.own[0]), t.own[0], "Game's own chosen")
        skeleton = t.p.alloc(0x40)
        self.assertEqual(t.village(toned, skeleton), skeleton, "a sheet that is not a villager's")
        self.assertEqual(t.thunk(VV3["renderer"], t.own[4]), t.own[4], "ESI is not a villager")
        self.assertEqual(t.village(t.g.record(40), t.own[4]), t.own[4], "a record nobody holds")

    def test_a_load_that_fails_keeps_the_games_own(self):
        t = Draws3()
        record = t.villager(5)
        t.picture(5, 4)
        t.fail_load = True
        self.assertEqual(t.village(record, t.own[4]), t.own[4])
        t.fail_load = False
        self.assertEqual(t.village(record, t.own[4]), t.own[4], "tried once, not again in this session")
        self.assertEqual(len(t.built), 1)

    def test_every_mode_with_every_patch(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                t = Draws3(rendered(3, mode))
                self.assertEqual(t.p.export("VvfpSkinToneDrawn", 3), 1)
                record = t.villager(8)
                t.picture(8, 0)
                self.assertNotIn(t.village(record, t.own[0]), t.own)
                self.assertNotIn(t.thunk(record, t.own[0]), t.own)
                self.assertEqual(t.village(record, t.own[2]), t.own[2])
                for tone in range(1, 11):
                    t.carrying_picture(tone)
                mother, held = t.carrier(6, i=5)
                drawn = t.carry(mother)
                self.assertEqual(drawn[0][0] == t.own_carrying, held == GAMES_OWN)
                self.assertEqual(t.detail(VV3["detail_sites"][0], mother, t.own_carrying), drawn[0][0])

    # ---- the held baby (the owner, 2026-12-08: "make sure all the babies have the appropriate skin color too") ----

    def test_the_held_babys_draws_are_the_games_own(self):
        """0x45F7E0 begins `mov eax, [esp+4]; push esi`, reads the item at +0xF20 and draws an item below 0x34 from
        the manager's +0x127C44 with the item as the cell, twins and triplets again by the litter; the Details
        portrait's three calls draw cell 3 from the same sheet after testing the expecting field; carrying.png's
        description is one file, 13 x 4."""
        pe = pefile.PE(data=stock_exe(3))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        entry = image[VV3["carry_entry"] - base:VV3["carry_entry"] - base + 0xA8]
        self.assertEqual(entry[:11], bytes.fromhex("8b44240456") + b"\x8b\xb0" + struct.pack("<I", VV3["carry_item"]))
        self.assertEqual(entry.count(struct.pack("<I", 0x127C44)), 3, "three reads of the manager's carrying sheet")
        self.assertEqual(entry.count(struct.pack("<I", VV3["litter"])), 2)
        self.assertEqual(entry.count(b"\xe8" + struct.pack("<i", VV3["world_draw"] - (VV3["carry_entry"] + 0x49 + 5))),
                         1, "the first world draw")
        for site in VV3["detail_sites"]:
            with self.subTest(site=hex(site)):
                self.assertEqual(image[site - base:site - base + 5],
                                 b"\xE8" + struct.pack("<i", VV3["detail_draw"] - (site + 5)))
                block = image[site - base - 0x1D:site - base]
                self.assertIn(b"\x6a\x03", block, "cell 3")
                self.assertIn(struct.pack("<I", VV3["carry_slot"]), block, "the manager's carrying sheet")
        gate = image[VV3["detail_sites"][0] - base - 0x30:VV3["detail_sites"][0] - base]
        self.assertIn(b"\x8b\x86" + struct.pack("<I", VV3["carrying"]), gate, "mov eax, [esi + 0xE8C]")
        fields = struct.unpack_from("<12I", image, VV3["carry_desc"] - base)
        name = image[fields[1] - base:fields[1] - base + 16].split(b"\0")[0]
        self.assertEqual((fields[0], name, fields[2], fields[3], fields[5]), (0x71, b"carrying.png", 13, 4, 0))
        loader = image[0x45C7F9 - base:0x45C7F9 - base + 6]
        self.assertEqual(loader, b"\x89\x86" + struct.pack("<I", 0x127C44), "the loader keeps it there")

    def test_installs_the_held_babys_sites(self):
        t = Draws3()
        self.assertEqual(t.p.export("VvfpSkinToneDrawn", 3), 1)
        self.assertEqual(t.p.read(VV3["carry_entry"], 1), b"\xE9")
        for site in VV3["detail_sites"]:
            self.assertEqual(t.p.read(site, 1), b"\xE8")
            self.assertNotEqual(t.p.read(site, 5), b"\xE8" + struct.pack("<i", VV3["detail_draw"] - (site + 5)))
        for site in VV3["carry_extra"]:
            self.assertEqual(t.p.read(site, 1), b"\xE8")
            self.assertNotEqual(t.p.read(site, 5), b"\xE8" + struct.pack("<i", VV3["world_draw"] - (site + 5)))

    def test_the_held_babys_sites_all_or_nothing(self):
        sites = [(VV3["carry_entry"], bytes.fromhex("8b44240456"))] + [
            (va, b"\xE8" + struct.pack("<i", VV3["detail_draw"] - (va + 5))) for va in VV3["detail_sites"]] + [
            (va, b"\xE8" + struct.pack("<i", VV3["world_draw"] - (va + 5))) for va in VV3["carry_extra"]]
        for va, _ in sites:
            exe = bytearray(stock_exe(3))
            pe = pefile.PE(data=bytes(exe))
            exe[pe.get_offset_from_rva(va + 4 - 0x400000)] ^= 0xFF
            t = Draws3(bytes(exe))
            with self.subTest(site=hex(va)):
                self.assertEqual(t.p.export("VvfpSkinToneDrawn", 3), 0)
                self.assertEqual(t.p.read(VV3["village"], 5), VILLAGE_STOCK)
                for other, stock in sites:
                    if other != va:
                        self.assertEqual(t.p.read(other, 5), stock)

    def test_the_held_baby_is_drawn_in_its_own_tone(self):
        t = Draws3()
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, held = t.carrier(2, litter=3)
        drawn = t.carry(record)
        self.assertEqual(len(drawn), 3, "the baby and two more of the litter")
        self.assertEqual([cell for _, cell in drawn], [BABY] * 3)
        sheets = {sheet for sheet, _ in drawn}
        self.assertEqual(len(sheets), 1, "triplets are alike")
        if held == GAMES_OWN:
            self.assertEqual(sheets, {t.own_carrying}, "a baby of Default/Base Game: the game's own art")
            return
        self.assertNotIn(t.own_carrying, sheets)
        self.assertEqual(t.built, [(f"vvfp_skin_{held:02d}_carrying.png", 13, 4)],
                         "the baby's own tone (not the carrier's), built once by the game's own description")
        seen = {t.detail(site, record, t.own_carrying) for site in VV3["detail_sites"]}
        self.assertEqual(seen, sheets, "the Details portrait: the same baby")
        self.assertEqual(t.carry(record), drawn, "the same sheet every time")
        self.assertEqual(len(t.built), 1)

    def test_the_held_baby_is_chosen_on_first_sight(self):
        t = Draws3()
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, _ = t.carrier(6, conceived=False, litter=2)
        self.assertEqual(t.p.export("VvfpSkinTonePending", 3, record), 0)
        drawn = t.carry(record)
        held = t.p.export("VvfpSkinTonePending", 3, record)
        self.assertTrue(1 <= held <= 10, "chosen and kept")
        self.assertEqual(len({sheet for sheet, _ in drawn}), 1, "twins are alike")
        self.assertEqual(t.built, [(f"vvfp_skin_{held:02d}_carrying.png", 13, 4)])
        self.assertEqual(t.p.export("VvfpSkinToneGet", 3, record), 6, "the carrier's own tone is untouched")
        self.assertEqual(t.carry(record), drawn)

    def test_the_games_own_carrying_otherwise(self):
        t = Draws3()
        record, _ = t.carrier(4)
        self.assertEqual(t.carry(record), [(t.own_carrying, BABY)], "no picture of the baby's tone")
        self.assertEqual(t.detail(VV3["detail_sites"][0], record, t.own_carrying), t.own_carrying)
        t = Draws3()
        for tone in range(1, 11):
            t.carrying_picture(tone)
        fruit, _ = t.carrier(5, i=4, conceived=False, carrying=0)
        self.assertEqual(t.carry(fruit, item=7), [(t.own_carrying, 7)], "a carried item that is no baby")
        self.assertEqual(t.carry(fruit, item=BABY), [(t.own_carrying, BABY)],
                         "item 3 with no baby's tone kept and nobody expecting: nothing is chosen")
        self.assertEqual(t.p.export("VvfpSkinTonePending", 3, fruit), 0)
        other = t.p.alloc(0x40)
        mother, held = t.carrier(8, i=6)
        self.assertEqual(t.detail(VV3["detail_sites"][1], mother, other), other, "a sheet that is not carrying.png")
        self.assertEqual(t.detail(VV3["detail_sites"][1], mother, t.own_carrying, cell=4), t.own_carrying)
        nobody = t.g.record(40)
        t.p.put32(nobody + VV3["carry_item"], BABY)
        t.p.put32(nobody + VV3["carrying"], 1)
        self.assertEqual(t.carry(nobody), [(t.own_carrying, BABY)], "a record nobody holds")
        self.assertEqual(t.built, [])


# ---- A New Home and The Lost Children -------------------------------------------------------------

ENGINE_STOCK = bytes.fromhex("33c056578b7c241c")    # +7 of each engine draw: xor eax,eax; push esi; push edi; mov edi,[esp+0x1c]
GREY_HAIR_ENTRY = bytes.fromhex("83ec108b542424")   # its first two instructions: "VVFP VV1 Grey Hair.dll"'s splice
CELL_STOCK = bytes.fromhex("83ec1033c0")            # each cell draw's entry: sub esp, 0x10; xor eax, eax
OLD = {
    1: dict(pool=0x48B614, size=0x3E034, order=0x3DBDC, stride=0x3D8, alloc=0x44AF03, grid=0x40A0F0, one=0x40A070,
            engines=(0x408AF0, 0x408740), thunks=(0x409410, 0x4093C0), text_end=0x456580,
            # (slot, name, files across, down, columns, rows): the constructor calls at 0x43C099..0x43C1CE
            sheets=((0x3DFF4, "female_heads.png", 0, 0, 7, 20), (0x3DFE4, "female_bodies", 2, 2, 32, 20),
                    (0x3DFEC, "female_actions", 1, 2, 9, 20), (0x3DFF8, "male_heads.png", 0, 0, 7, 20),
                    (0x3DFE8, "male_bodies", 2, 2, 32, 20), (0x3DFF0, "male_actions", 1, 2, 9, 20)),
            details=0x43741B + 5, village=0x437AA8 + 5, map=(0x438A0E + 5, "pointer"), outside=0x4249A0,
            # the held baby: carrying.png (15 x 1) at gameobj + 0x3E000; the cell draws 0x4087B0 (thunk 0x4093D0,
            # "VVFP Golden Mushroom.dll"'s) and 0x408BA0 (thunk 0x409420); the expecting field +0x358; the returns
            # of a baby's draw in the Details portrait, of a carried item in the village and of one on the map.
            carry_slot=0x3E000, carry_grid=(15, 1), cells=(0x4087B0, 0x408BA0), cell_thunks=(0x4093D0, 0x409420),
            carrying=0x358, baby_details=0x437582 + 5, baby_village=0x437BFA + 5, baby_map=0x438FA6 + 5),
    2: dict(pool=0x499F24, size=0xE57600, order=0xE57090, stride=0xE48C, alloc=0x467F83, grid=0x40A2F0, one=0x40A270,
            engines=(0x408CF0, 0x408940), thunks=(0x409600, 0x4095B0), text_end=0x473C40,
            sheets=((0xE574A8, "female_heads.png", 0, 0, 7, 30), (0xE574B0, "female_heads_old.png", 0, 0, 7, 30),
                    (0xE57498, "female_bodies", 2, 3, 32, 30), (0xE574A0, "female_actions", 1, 3, 9, 30),
                    (0xE574AC, "male_heads.png", 0, 0, 7, 30), (0xE574B4, "male_heads_old.png", 0, 0, 7, 30),
                    (0xE5749C, "male_bodies", 2, 3, 32, 30), (0xE574A4, "male_actions", 1, 3, 9, 30)),
            details=0x4455CD + 5, village=0x445FB7 + 5, map=(0x447A37 + 5, "index"), outside=0x4249A0,
            carry_slot=0xE574BC, carry_grid=(13, 2), cells=(0x4089B0, 0x408DA0), cell_thunks=(0x4095C0, 0x409610),
            carrying=0x540, baby_details=0x4457E5 + 5, baby_village=0x446AB8 + 5, baby_map=0x4485FC + 5),
}
GREY = ("vvfp_grey_female_heads.png", "vvfp_grey_male_heads.png")


class DrawsOld:
    """A New Home or The Lost Children with the DLL started, its game object and villager sheets, and the
    engine's allocator and constructors stood in for."""

    def __init__(self, game: int, exe: bytes | None = None, start_as: int | None = None, grey_hair: bool = False,
                 engine_bytes: dict | None = None, twins: str | None = None):
        self.game, self.o = game, OLD[game]
        self.g = Game(game, exe if exe is not None else stock_exe(game), start=False, dll=DLL)
        write_twins(self.g, twins)
        p = self.p = self.g.p
        p.api_handlers["QueryPerformanceCounter"] = lambda p: (p.write(p.arg(0), struct.pack("<Q", 0x1234567)) or 1, 4)
        self.game_object = p.alloc(self.o["size"])
        p.put32(self.o["pool"], self.game_object)
        self.g.g["records"] = self.game_object          # the records are the game object's start
        self.own = []
        for slot, *_ in self.o["sheets"]:
            sheet = p.alloc(0x40)
            p.put32(self.game_object + slot, sheet)
            self.own.append(sheet)
        self.own_carrying = p.alloc(0x40)                # carrying.png, as the game object keeps it
        p.put32(self.game_object + self.o["carry_slot"], self.own_carrying)
        self.built, self.fail_load = [], False
        self.grey = [p.alloc(0x40), p.alloc(0x40)]       # Grey Hair's two grey sheets
        self.grey_records: set[int] = set()
        self.grey_asked = []
        p.stub(self.o["alloc"], lambda p: (p.alloc(0x34), 0))
        p.stub(self.o["grid"], lambda p: self._construct(p, 6))
        p.stub(self.o["one"], lambda p: self._construct(p, 3))
        if grey_hair:
            module, sheet_for = 0x0BAD0000, p.alloc(0x10)
            p.stub(sheet_for, self._grey_for)
            p.api_handlers["GetModuleHandleA"] = (
                lambda p: (module if p.cstring(p.arg(0)) == "VVFP VV1 Grey Hair.dll" else 0, 4))
            p.api_handlers["GetProcAddress"] = (
                lambda p: (sheet_for if p.arg(0) == module and p.cstring(p.arg(1)) == "Vv1GreyHairSheetFor" else 0, 8))
        else:
            p.api_handlers["GetModuleHandleA"] = lambda p: (0, 4)
        for va, data in (engine_bytes or {}).items():
            p.write(va, data)
        p.export("VvfpStartup", start_as or game, 0)
        self.images = p.exe_path.decode().rsplit("\\", 1)[0] + "\\Images\\"

    def _construct(self, p, count: int):
        obj = p.reg("ecx")
        args = [p.arg(i) for i in range(count)]
        name = p.cstring(args[0])
        self.built.append((name,) + ((p.cstring(args[1]),) + tuple(args[2:]) if count == 6 else tuple(args[1:])))
        p.put32(obj + 0x10, 0 if self.fail_load else 40)
        return obj, 4 * count

    def _grey_for(self, p):
        """Vv1GreyHairSheetFor(gameobj, record, young): stdcall, three arguments."""
        game, record, young = p.arg(0), p.arg(1), p.arg(2)
        self.grey_asked.append((game, record, young))
        if game == self.game_object and record in self.grey_records and young in (self.own[0], self.own[3]):
            return self.grey[young == self.own[3]], 12
        return young, 12

    def picture(self, tone: int, name: str, across: int = 0, down: int = 0, missing: int = -1) -> None:
        base = f"vvfp_skin_{tone:02d}_{name}"
        names = [f"{base}{a}{d}.png" for a in range(across) for d in range(down)] if across else [base]
        for n, file in enumerate(names):
            if n != missing:
                self.g.disk.files[(self.images + file).lower()] = b"png"

    def pictures(self, tone: int) -> None:
        for _, name, across, down, _, _ in self.o["sheets"]:
            self.picture(tone, name, across, down)

    def villager(self, tone: int, i: int = 3) -> int:
        record = self.g.villager(i, f"Keoni{i}", age=600)
        if tone:
            self.g.later()
            assert self.p.export("VvfpSkinToneSet", self.game, record, tone) == 1
        return record

    def index_of(self, record: int) -> int:
        return (record - self.game_object) // self.o["stride"]

    def draw(self, engine: int, sprite: int, *, ret: int, esi: int | None = None, edi: int = 0x22222222,
             ebp: int = 0x33333333, above: dict | None = None, from_entry: bool = False) -> int:
        """Engine draw `engine` (0 or 1) reached with these registers from `ret`; the sprite it then draws."""
        p = self.p
        entry = self.o["engines"][engine]
        esp = STACK_TOP - 0x4000
        args = [sprite, 120, 212, 4, 5, 0x64, 1]
        frame = [0x0F0F0F0F] * 4 + [ret] + args + [0x0E0E0E0E] * 20
        for k, value in (above or {}).items():
            frame[5 + k] = value
        for i, value in enumerate(frame):
            p.put32(esp + 4 * i, value)
        esi = self.game_object if esi is None else esi
        regs = dict(esi=esi, edi=edi, ebp=ebp, eax=0x0A0A0A0A, ecx=0x0C0C0C0C, edx=0x0D0D0D0D, ebx=0x11111111)
        for name, value in regs.items():
            p.set_reg(name, value)
        self.g.later()
        if from_entry:
            p.set_reg("esp", esp + 0x10)            # at the entry: the return address on top
            p.run(entry, entry + 0xF)
        else:
            p.set_reg("esp", esp)
            p.run(entry + 7, entry + 0xF)
        drawn = p.u32(esp + 0x14)
        assert p.reg("esp") == esp - 8, "the entry's own two pushes were not run once"
        assert (p.u32(esp - 8), p.u32(esp - 4)) == (edi, esi), "push esi; push edi"
        assert p.reg("edi") == drawn and p.reg("eax") == 0, "mov edi, [esp+0x1c]; xor eax, eax"
        for name in ("esi", "ebp", "ecx", "ebx"):
            assert p.reg(name) == regs[name], name
        assert [p.u32(esp + 0x10 + 4 * i) for i in range(1 + len(args))][2:] == args[1:], "the other arguments"
        return drawn

    def carrying_picture(self, tone: int) -> None:
        self.g.disk.files[(self.images + f"vvfp_skin_{tone:02d}_carrying.png").lower()] = b"png"

    def carrier(self, tone: int, i: int = 3, conceived: bool = True, carrying: int = 1) -> tuple[int, int]:
        """A villager of `tone` expecting (the game's own field: the baby is held, carried item 3); (record, the
        baby's tone kept at a conception, or 0 when `conceived` is False)."""
        record = self.villager(tone, i)
        self.p.put32(record + self.o["carrying"], carrying)
        held = 0
        if conceived:
            self.g.later()
            held = self.p.export("VvfpSkinToneConceived", self.game, record, 0)
            assert 1 <= held <= 10 or held == GAMES_OWN, held
        return record, held

    def cell(self, k: int, sprite: int, cell: int = BABY, *, ret: int, esi: int | None = None,
             edi: int = 0x22222222, ebp: int = 0x33333333) -> int:
        """The engine's cell draw `k` (0 the village's, 1 the scaled) entered from `ret` with these registers, as
        its thunk reaches it: the sprite it then draws."""
        p = self.p
        entry = self.o["cells"][k]
        esp = STACK_TOP - 0x4000
        args = [sprite, 120, 212, cell, 0xC8, 1]
        for i, value in enumerate([ret] + args + [0x0E0E0E0E] * 20):
            p.put32(esp + 4 * i, value)
        esi = self.game_object if esi is None else esi
        regs = dict(esi=esi, edi=edi, ebp=ebp, eax=0x0A0A0A0A, ecx=0x0C0C0C0C, edx=0x0D0D0D0D, ebx=0x11111111)
        for name, value in regs.items():
            p.set_reg(name, value)
        p.set_reg("esp", esp)
        self.g.later()
        p.run(entry, entry + 5)
        assert p.reg("esp") == esp - 0x10, "the entry's own `sub esp, 0x10` was not run once"
        assert p.reg("eax") == 0, "xor eax, eax"
        for name in ("esi", "edi", "ebp", "ecx", "edx", "ebx"):
            assert p.reg(name) == regs[name], name
        assert p.u32(esp) == ret and [p.u32(esp + 8 + 4 * i) for i in range(5)] == args[1:], "the other arguments"
        return p.u32(esp + 4)


class _Old:
    GAME = 0

    def sites(self):
        return [va + 7 for va in OLD[self.GAME]["engines"]]

    def test_the_engine_draws_and_the_sheets_are_the_games_own(self):
        o = OLD[self.GAME]
        pe = pefile.PE(data=stock_exe(self.GAME))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        for engine, thunk in zip(o["engines"], o["thunks"]):
            with self.subTest(engine=hex(engine)):
                self.assertEqual(image[engine - base:engine - base + 15], GREY_HAIR_ENTRY + ENGINE_STOCK)
                rel = struct.unpack_from("<i", image, thunk - base + 3)[0]
                self.assertEqual(image[thunk - base:thunk - base + 3], b"\x8b\x09\xe9", "mov ecx, [ecx]; jmp")
                self.assertEqual(thunk + 7 + rel, engine)
        text = [s for s in pe.sections if s.Name.rstrip(b"\0") == b".text"][0]
        self.assertEqual(base + text.VirtualAddress + text.Misc_VirtualSize, o["text_end"])
        # Each sheet: its constructor call names it (one file: name, columns, rows; a grid: name, ".png",
        # across, down, columns, rows), and the object is stored at its slot right after.
        for slot, name, across, down, cols, rows in o["sheets"]:
            with self.subTest(sheet=name):
                store = image.index(b"\x89\x86" + struct.pack("<I", slot), 0x3B000 if self.GAME == 1 else 0x4B000)
                at = image.index(b"\0" + name.encode() + b"\0") + 1 + base
                call = image.rindex(b"\x68" + struct.pack("<I", at), 0, store)
                self.assertLess(store - call, 0x30)
                block = image[call - 20:call]
                self.assertIn(bytes([0x6A, rows, 0x6A, cols]), block, "push rows; push columns")
                for value in ((across, down) if across else ()):
                    # 2 is pushed as EBP (mov ebp, 2 before the first sheet)
                    self.assertTrue(bytes([0x6A, value]) in block or (value == 2 and b"\x55" in block), (name, value))

    def test_installs_both_sites(self):
        t = DrawsOld(self.GAME)
        self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 1)
        for engine in OLD[self.GAME]["engines"]:
            self.assertEqual(t.p.read(engine, 7), GREY_HAIR_ENTRY, "the first two instructions are left alone")
            self.assertEqual(t.p.read(engine + 7, 1), b"\xE9")
            self.assertEqual(t.p.read(engine + 12, 3), b"\x90\x90\x90")

    def test_all_or_nothing(self):
        for va in self.sites():
            for k in (0, 7):
                exe = bytearray(stock_exe(self.GAME))
                pe = pefile.PE(data=bytes(exe))
                exe[pe.get_offset_from_rva(va + k - 0x400000)] ^= 0xFF
                t = DrawsOld(self.GAME, bytes(exe))
                with self.subTest(site=hex(va), byte=k):
                    self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 0)
                    for other in self.sites():
                        if other != va:
                            self.assertEqual(t.p.read(other, 8), ENGINE_STOCK)

    def test_another_game_installs_nothing(self):
        t = DrawsOld(self.GAME, start_as=3 - self.GAME)
        self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 0)
        for va in self.sites():
            self.assertEqual(t.p.read(va, 8), ENGINE_STOCK)

    def test_grey_hairs_splice_at_the_entry_before_or_after(self):
        """"VVFP VV1 Grey Hair.dll" splices the entries' first seven bytes and goes on at +7: in before this
        DLL starts, it changes nothing here; after, its stock bytes are still there for it."""
        engines = OLD[self.GAME]["engines"]
        t = DrawsOld(self.GAME, engine_bytes={va: b"\xE9\x00\x00\x00\x00\x90\x90" for va in engines})
        self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 1)
        t = DrawsOld(self.GAME)
        record = t.villager(6)
        t.pictures(6)
        o = OLD[self.GAME]
        got = t.draw(0, t.own[0], ret=o["details"], edi=record, from_entry=True)
        self.assertNotIn(got, t.own, "the whole draw from its entry")

    def test_a_villager_is_drawn_from_their_tones_sheets_everywhere(self):
        o = OLD[self.GAME]
        t = DrawsOld(self.GAME)
        record = t.villager(7, i=9)
        t.pictures(7)
        order_at = 37
        t.p.put32(t.game_object + o["order"] + 4 * order_at, t.index_of(record))
        map_ret, map_kind = o["map"]
        map_ebp = t.game_object + o["order"] + 4 * order_at if map_kind == "pointer" else order_at
        seen = {}
        for k, sheet in enumerate(t.own):
            for engine in (0, 1):
                for where, kw in (("details", dict(ret=o["details"], edi=record)),
                                  ("village", dict(ret=o["village"], edi=order_at)),
                                  ("map", dict(ret=map_ret, ebp=map_ebp, edi=0x445))):
                    with self.subTest(sheet=o["sheets"][k][1], engine=engine, where=where):
                        got = t.draw(engine, sheet, **kw)
                        self.assertNotIn(got, t.own)
                        self.assertEqual(seen.setdefault(k, got), got, "one sheet for a tone, however often drawn")
        expected = sorted((f"vvfp_skin_07_{name}",) + ((".png", across, down, cols, rows) if across else (cols, rows))
                          for _, name, across, down, cols, rows in o["sheets"])
        self.assertEqual(sorted(t.built), expected, "each built once, by the game's own constructor and arguments")

    def test_a_hook_of_a_patchs_own_code(self):
        """Called from a hook (the Origins mask hooks, the portrait's wrapper): the draw routine's return
        is found above it on the stack."""
        o = OLD[self.GAME]
        t = DrawsOld(self.GAME)
        record = t.villager(4)
        t.pictures(4)
        cave = o["text_end"] + 0x40
        for depth in (7, 8, 15):
            with self.subTest(depth=depth):
                self.assertNotIn(t.draw(0, t.own[0], ret=cave, edi=record, above={depth: o["details"]}), t.own)
        self.assertEqual(t.draw(0, t.own[0], ret=cave, edi=record, above={16: o["details"]}), t.own[0], "too far")
        self.assertEqual(t.draw(0, t.own[0], ret=cave, edi=record), t.own[0], "no draw routine above it")
        self.assertEqual(t.draw(0, t.own[0], ret=0x10001234, edi=record, above={8: o["details"]}), t.own[0],
                         "another module's own draw (Show Parents, the Change Appearance picker)")
        self.assertEqual(t.draw(0, t.own[0], ret=o["outside"], edi=record, above={8: o["details"]}), t.own[0],
                         "the game's own code outside the draw routines")

    def test_the_games_own_sheet_otherwise(self):
        o = OLD[self.GAME]
        t = DrawsOld(self.GAME)
        toned, own = t.villager(4, 3), t.villager(GAMES_OWN, 4)
        for tone in range(1, 11):
            t.pictures(tone)
        d = o["details"]
        self.assertEqual(t.draw(0, t.own[0], ret=d, edi=own), t.own[0], "Game's own chosen")
        other = t.p.alloc(0x40)
        self.assertEqual(t.draw(0, other, ret=d, edi=toned), other, "a sheet that is not a villager's (a mask)")
        self.assertEqual(t.draw(0, t.own[0], ret=d, edi=toned, esi=0x5A5A5A5A), t.own[0], "ESI is not the game")
        self.assertEqual(t.draw(0, t.own[0], ret=d, edi=toned + 8), t.own[0], "EDI is not a record")
        self.assertEqual(t.draw(0, t.own[0], ret=d, edi=t.g.record(40)), t.own[0], "a record nobody holds")
        self.assertEqual(t.draw(0, t.own[0], ret=o["village"], edi=256), t.own[0], "a count past the village")
        self.assertEqual(t.built, [])
        self.assertNotIn(t.draw(1, t.own[0], ret=d, edi=toned), t.own, "and the villager with a tone is toned")

    def test_half_a_set_or_a_failed_load_keeps_the_games_own(self):
        o = OLD[self.GAME]
        k = next(i for i, s in enumerate(o["sheets"]) if s[2] == 2)     # a sex's bodies
        _, name, across, down, _, _ = o["sheets"][k]
        for missing in range(across * down):
            t = DrawsOld(self.GAME)
            record = t.villager(5)
            t.picture(5, name, across, down, missing=missing)
            with self.subTest(missing=missing):
                self.assertEqual(t.draw(1, t.own[k], ret=o["details"], edi=record), t.own[k])
                self.assertEqual(t.built, [])
        t = DrawsOld(self.GAME)
        record = t.villager(5)
        t.pictures(5)
        t.fail_load = True
        self.assertEqual(t.draw(1, t.own[k], ret=o["details"], edi=record), t.own[k])
        t.fail_load = False
        self.assertEqual(t.draw(1, t.own[k], ret=o["details"], edi=record), t.own[k], "tried once")
        self.assertEqual(len(t.built), 1)

    def test_every_mode_with_every_patch(self):
        o = OLD[self.GAME]
        for mode in MODES:
            with self.subTest(mode=mode):
                t = DrawsOld(self.GAME, rendered(self.GAME, mode))
                self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 1)
                record = t.villager(8)
                t.pictures(8)
                self.assertNotIn(t.draw(0, t.own[0], ret=o["details"], edi=record), t.own)
                t.p.put32(t.game_object + o["order"] + 4 * 11, t.index_of(record))
                self.assertNotIn(t.draw(1, t.own[-1], ret=o["village"], edi=11), t.own)


    # ---- the held baby (the owner, 2026-12-08: "make sure all the babies have the appropriate skin color too (in
    # vv1 all of them are default)") ------------------------------------------------------------------------------

    def test_the_cell_draws_and_the_babys_draws_are_the_games_own(self):
        """Both cell draws begin `sub esp, 0x10; xor eax, eax` and are their thunks' targets; the Details portrait
        draws the carried item (the baby while expecting) through the scaled one, the village its carried items
        through the other, the map through the scaled one, each from the game object's carrying.png."""
        o = OLD[self.GAME]
        pe = pefile.PE(data=stock_exe(self.GAME))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        for entry, thunk in zip(o["cells"], o["cell_thunks"]):
            with self.subTest(entry=hex(entry)):
                self.assertEqual(image[entry - base:entry - base + 5], CELL_STOCK)
                self.assertEqual(image[thunk - base:thunk - base + 3], b"\x8b\x09\xe9")
                self.assertEqual(thunk + 7 + struct.unpack_from("<i", image, thunk - base + 3)[0], entry)
        slot = b"\x8b" + struct.pack("<I", o["carry_slot"])
        for ret, thunk in ((o["baby_details"], 1), (o["baby_village"], 0), (o["baby_map"], 1)):
            with self.subTest(ret=hex(ret)):
                call = ret - 5
                self.assertEqual(image[call - base:call - base + 5],
                                 b"\xE8" + struct.pack("<i", o["cell_thunks"][thunk] - ret))
                self.assertIn(slot[1:], image[call - base - 0x40:call - base], "the game object's carrying.png")
        gate = image[o["baby_details"] - base - 0x40:o["baby_details"] - base]
        self.assertIn(struct.pack("<I", o["carrying"]), gate, "the Details baby is gated by the expecting field")
        # carrying.png is one file of that grid, built by the game's single-sheet constructor.
        at = image.index(b"\0carrying.png\0") + 1 + base
        self.assertIn(b"\x68" + struct.pack("<I", at), image)

    def test_installs_the_cell_draws(self):
        t = DrawsOld(self.GAME)
        self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 1)
        for entry in OLD[self.GAME]["cells"]:
            self.assertEqual(t.p.read(entry, 1), b"\xE9")
            self.assertNotEqual(t.p.read(entry, 5), CELL_STOCK)

    def test_the_cell_draws_all_or_nothing(self):
        for va in OLD[self.GAME]["cells"]:
            for k in (0, 4):
                exe = bytearray(stock_exe(self.GAME))
                pe = pefile.PE(data=bytes(exe))
                exe[pe.get_offset_from_rva(va + k - 0x400000)] ^= 0xFF
                t = DrawsOld(self.GAME, bytes(exe))
                with self.subTest(site=hex(va), byte=k):
                    self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 0)
                    for other in self.sites():
                        self.assertEqual(t.p.read(other, 8), ENGINE_STOCK)
                    for other in OLD[self.GAME]["cells"]:
                        if other != va:
                            self.assertEqual(t.p.read(other, 5), CELL_STOCK)

    def baby_everywhere(self, t, record: int) -> dict:
        """The held baby drawn in the Details portrait, the village and on the map: the sheet each drew."""
        o = OLD[self.GAME]
        order_at = 21
        t.p.put32(t.game_object + o["order"] + 4 * order_at, t.index_of(record))
        map_ebp = t.game_object + o["order"] + 4 * order_at if o["map"][1] == "pointer" else order_at
        return {"details": t.cell(1, t.own_carrying, ret=o["baby_details"], edi=record),
                "village": t.cell(0, t.own_carrying, ret=o["baby_village"], edi=order_at),
                "map": t.cell(1, t.own_carrying, ret=o["baby_map"], ebp=map_ebp, edi=0x445)}

    def test_the_held_baby_is_drawn_in_its_own_tone_everywhere(self):
        o = OLD[self.GAME]
        t = DrawsOld(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, held = t.carrier(2)
        if held == GAMES_OWN:
            self.assertEqual(set(self.baby_everywhere(t, record).values()), {t.own_carrying})
            return
        drawn = self.baby_everywhere(t, record)
        sheets = set(drawn.values())
        self.assertEqual(len(sheets), 1, drawn)
        self.assertNotIn(t.own_carrying, sheets)
        self.assertEqual(t.built, [(f"vvfp_skin_{held:02d}_carrying.png",) + o["carry_grid"]],
                         "the baby's own tone (not the carrier's), built once by the game's own constructor")
        self.assertEqual(self.baby_everywhere(t, record), drawn, "the same sheet every time")
        self.assertEqual(len(t.built), 1)

    def test_the_held_baby_through_the_thunk(self):
        """Reached through the village's thunk (in A New Home "VVFP Golden Mushroom.dll"'s site, which goes on to
        the entry with the caller's return and registers): the same baby."""
        o = OLD[self.GAME]
        t = DrawsOld(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, held = t.carrier(7)
        p = t.p
        holder = p.alloc(8)
        p.put32(holder, 0x00ABCDEF)
        esp = STACK_TOP - 0x4000
        for i, value in enumerate([o["baby_details"], t.own_carrying, 30, 40, BABY]):
            p.put32(esp + 4 * i, value)
        for name, value in dict(esp=esp, esi=t.game_object, edi=record, ecx=holder).items():
            p.set_reg(name, value)
        t.g.later()
        p.run(o["cell_thunks"][0], o["cells"][0] + 5)
        self.assertEqual(p.reg("ecx"), 0x00ABCDEF)
        got = p.u32(esp + 4)
        if held == GAMES_OWN:
            self.assertEqual(got, t.own_carrying)
        else:
            self.assertNotEqual(got, t.own_carrying)
            self.assertEqual(t.built[-1][0], f"vvfp_skin_{held:02d}_carrying.png")

    def test_the_held_baby_is_chosen_on_first_sight_and_the_newborn_is_born_with_it(self):
        o = OLD[self.GAME]
        t = DrawsOld(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, _ = t.carrier(6, conceived=False)
        self.assertEqual(t.p.export("VvfpSkinTonePending", self.GAME, record), 0)
        drawn = self.baby_everywhere(t, record)
        held = t.p.export("VvfpSkinTonePending", self.GAME, record)
        self.assertTrue(1 <= held <= 10, "chosen and kept")
        self.assertEqual(len(set(drawn.values())), 1)
        self.assertNotIn(t.own_carrying, drawn.values())
        self.assertEqual(t.built, [(f"vvfp_skin_{held:02d}_carrying.png",) + o["carry_grid"]])
        self.assertEqual(t.p.export("VvfpSkinToneGet", self.GAME, record), 6, "the carrier's own tone is untouched")
        self.assertEqual(self.baby_everywhere(t, record), drawn)
        self.assertEqual(t.p.export("VvfpSkinTonePending", self.GAME, record), held, "chosen once")
        # The birth (Write Births and Conceptions Log tells it): the newborn is the baby that was held.
        child = t.g.villager(9, "Baby9", age=0)
        t.g.later()
        self.assertEqual(t.p.export("VvfpSkinToneBorn", self.GAME, child, record, 0, 1), held)
        self.assertEqual(t.p.export("VvfpSkinToneOf", self.GAME, child) & 0xFF, held)
        self.assertEqual(t.p.export("VvfpSkinTonePending", self.GAME, record), 0, "the promise is spent")

    def test_the_games_own_carrying_otherwise(self):
        o = OLD[self.GAME]
        t = DrawsOld(self.GAME)
        record, held = t.carrier(4)
        self.assertEqual(t.cell(1, t.own_carrying, ret=o["baby_details"], edi=record), t.own_carrying,
                         "no picture of the baby's tone")
        t = DrawsOld(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, held = t.carrier(4)
        other = t.p.alloc(0x40)
        d = o["baby_details"]
        self.assertEqual(t.cell(1, t.own_carrying, cell=4, ret=d, edi=record), t.own_carrying, "a cell that is no baby")
        self.assertEqual(t.cell(1, other, ret=d, edi=record), other, "a sheet that is not carrying.png")
        self.assertEqual(t.cell(1, t.own[0], ret=d, edi=record), t.own[0], "a villager sheet: never here")
        self.assertEqual(t.cell(1, t.own_carrying, ret=d, edi=record, esi=0x5A5A5A5A), t.own_carrying,
                         "ESI is not the game")
        self.assertEqual(t.cell(1, t.own_carrying, ret=o["outside"], edi=record), t.own_carrying,
                         "the game's own code outside the draw routines")
        self.assertEqual(t.cell(1, t.own_carrying, ret=0x10001234, edi=record), t.own_carrying, "another module")
        fruit, _ = t.carrier(5, i=4, conceived=False, carrying=0)
        self.assertEqual(t.cell(1, t.own_carrying, ret=d, edi=fruit), t.own_carrying,
                         "cell 3 with no baby's tone kept and nobody expecting: nothing is chosen")
        self.assertEqual(t.p.export("VvfpSkinTonePending", self.GAME, fruit), 0)
        self.assertEqual(t.cell(1, t.own_carrying, ret=d, edi=t.g.record(40)), t.own_carrying, "a record nobody holds")
        self.assertEqual(t.built, [], "nothing built for any of them")
        if held != GAMES_OWN:
            self.assertNotEqual(t.cell(1, t.own_carrying, ret=d, edi=record), t.own_carrying, "and the baby is toned")

    def test_the_held_baby_in_every_mode_with_every_patch(self):
        o = OLD[self.GAME]
        for mode in MODES:
            with self.subTest(mode=mode):
                t = DrawsOld(self.GAME, rendered(self.GAME, mode))
                self.assertEqual(t.p.export("VvfpSkinToneDrawn", self.GAME), 1)
                for tone in range(1, 11):
                    t.carrying_picture(tone)
                record, held = t.carrier(8)
                got = t.cell(1, t.own_carrying, ret=o["baby_details"], edi=record)
                self.assertEqual(got == t.own_carrying, held == GAMES_OWN)


@unittest.skipUnless(HAVE_EMULATOR and have(1), "unicorn/pefile, the stock VV1 or the DLL is missing")
class ANewHome(_Old, unittest.TestCase):
    GAME = 1

    def test_show_parents_asks_for_the_childs_and_each_parents_sheet(self):
        """VVFP VV1 Parentage.dll draws the parents and the child again from its own code: VvfpSkinToneSheetFor
        and VvfpSkinToneParentSheet hand it the tone's copies."""
        t = DrawsOld(1)
        for tone in (3, 5, 7):
            t.pictures(tone)
        child = t.villager(0, i=3)
        father = t.villager(0, i=4)
        p = t.p
        for record, tone in ((child, 3), (father, 5)):
            t.g.later()
            self.assertEqual(p.export("VvfpSkinToneSet", 1, record, tone), 1)
        path, data = snapshot_file(1, 1, [("Lani5", 1300, 6, 9, 7)])
        t.g.disk.files[path] = data
        t.g.later()
        got = p.export("VvfpSkinToneSheetFor", 1, child, t.own[0])
        self.assertNotIn(got, t.own)
        self.assertEqual(t.built[-1][0], "vvfp_skin_03_female_heads.png")
        names = {}
        for who in ("Keoni4", "Lani5", "Nobody"):
            names[who] = p.alloc(32)
            p.write(names[who], who.encode() + b"\0")
        self.assertNotIn(p.export("VvfpSkinToneParentSheet", 1, names["Keoni4"], 4, 7, t.own[4]), t.own)
        self.assertEqual(t.built[-1][0], "vvfp_skin_05_male_bodies")
        self.assertNotIn(p.export("VvfpSkinToneParentSheet", 1, names["Lani5"], 6, 9, t.own[0]), t.own)
        self.assertEqual(t.built[-1][0], "vvfp_skin_07_female_heads.png")
        for name, head, sheet in (("Lani5", 5, t.own[0]), ("Nobody", 6, t.own[0]), ("Keoni4", 4, 0x0BADF00D)):
            with self.subTest(name=name, head=head):
                self.assertEqual(p.export("VvfpSkinToneParentSheet", 1, names[name], head, 9, sheet), sheet)
        self.assertEqual(p.export("VvfpSkinToneSheetFor", 1, 0x01234567, t.own[0]), t.own[0])

    def test_show_parents_takes_the_departed_files_tone(self):
        """A departed parent with no living namesake: the departed file's tone 5 over the snapshot's 7; the file's
        Default/Base Game is the game's own sheet over a snapshot's tone."""
        t = DrawsOld(1)
        for tone in (5, 7):
            t.pictures(tone)
        t.villager(0, i=3)
        p = t.p
        path, data = snapshot_file(1, 1, [("Lani5", 1300, 6, 9, 7), ("Mele", 1200, 2, 3, 7)])
        t.g.disk.files[path] = data
        put_departed(t, *departed_file(1, 1, [("Lani5", 1300, 6, 9, 5, 5), ("Mele", -1, 2, 3, GAMES_OWN, 0)]))
        t.g.later()
        names = {}
        for who in ("Lani5", "Mele"):
            names[who] = p.alloc(32)
            p.write(names[who], who.encode() + b"\0")
        self.assertNotIn(p.export("VvfpSkinToneParentSheet", 1, names["Lani5"], 6, 9, t.own[0]), t.own)
        self.assertEqual(t.built[-1][0], "vvfp_skin_05_female_heads.png")
        self.assertEqual(p.export("VvfpSkinToneParentSheet", 1, names["Mele"], 2, 3, t.own[0]), t.own[0])

    def test_revive_keeps_the_departed_files_tone(self):
        t = DrawsOld(1)
        t.villager(0, i=3)
        revive_check(self, t, 1)

    def test_grey_hairs_grey_heads_in_the_villagers_tone(self):
        o = OLD[1]
        t = DrawsOld(1, grey_hair=True)
        man = t.villager(3, i=5)
        t.grey_records.add(man)
        t.pictures(3)
        for sex, name in enumerate(GREY):
            t.picture(3, name)
        t.p.put32(t.game_object + o["order"], t.index_of(man))
        got = t.draw(0, t.grey[1], ret=o["village"], edi=0)
        self.assertNotIn(got, t.grey + t.own)
        self.assertIn(("vvfp_skin_03_vvfp_grey_male_heads.png", 7, 20), t.built)
        self.assertEqual(t.draw(1, t.grey[1], ret=o["details"], edi=man), got, "the same copy everywhere")
        self.assertNotIn(t.draw(0, t.own[3], ret=o["details"], edi=man), t.own + [got], "his young heads' copy")
        self.assertIn((t.game_object, man, t.own[0]), t.grey_asked, "Grey Hair asked with the game's own young heads")
        woman = t.villager(3, i=6)
        self.assertEqual(t.draw(0, t.grey[1], ret=o["details"], edi=woman), t.grey[1],
                         "a grey sheet that is not this villager's")

    def test_grey_hairs_sheets_without_grey_hair_or_their_copies(self):
        o = OLD[1]
        t = DrawsOld(1)
        man = t.villager(3, i=5)
        t.picture(3, GREY[1])
        self.assertEqual(t.draw(0, t.grey[1], ret=o["details"], edi=man), t.grey[1], "Grey Hair not in the game")
        t = DrawsOld(1, grey_hair=True)
        man = t.villager(3, i=5)
        t.grey_records.add(man)
        self.assertEqual(t.draw(0, t.grey[1], ret=o["details"], edi=man), t.grey[1], "no copy of the grey heads")


@unittest.skipUnless(HAVE_EMULATOR and have(2), "unicorn/pefile, the stock VV2 or the DLL is missing")
class TheLostChildren(_Old, unittest.TestCase):
    def test_the_details_parents_are_drawn_in_their_own_tones(self):
        pe = pefile.PE(data=stock_exe(2))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        d = PARENTS[2]
        for site in d["sites"]:
            self.assertEqual(image[site - base:site - base + 5], b"\xE8" + struct.pack("<i", d["thunk"] - (site + 5)))
        # the thunk goes to the engine's third draw, not one of the two the villagers' own draws are toned in
        self.assertEqual(image[d["thunk"] - base:d["thunk"] - base + 2], b"\x8b\x09")
        t = DrawsOld(2)
        for tone in (1, 4, 9):
            t.pictures(tone)
        child, _ = parents_family(t, 2)
        names = [s[1] for s in OLD[2]["sheets"]]
        for n, (k, tone) in enumerate(zip(d["sheets"], (4, 4, 9, 9))):
            with self.subTest(call=n):
                got = parent_draw(t, 2, n, child, t.own[k])
                self.assertNotIn(got, t.own)
                self.assertEqual(t.built[-1][0], f"vvfp_skin_{tone:02d}_{names[k]}")
        t.p.write(child + d["father"], b"Nobody\0")
        self.assertEqual(parent_draw(t, 2, 1, child, t.own[4]), t.own[4])


    GAME = 2


@unittest.skipUnless(HAVE_EMULATOR and have(4), "unicorn/pefile, the stock VV4 or the DLL is missing")
class TheTreeOfLife(_Base, unittest.TestCase):
    GAME = 4


@unittest.skipUnless(HAVE_EMULATOR and have(5), "unicorn/pefile, the stock VV5 or the DLL is missing")
class NewBelievers(_Base, unittest.TestCase):
    """And the Heathens (the owner, 2026-11-28: "Yes everyone gets skin tones")."""
    GAME = 5
    FACTION, ORANGE, RED, ROLE = 0x1CEC, 0x1CED, 0x1CEE, 0x1CFC
    MASK_FETCH = 0x472945                       # the village draw's fetch of the mask (vv5_heathenheads.png)

    def heathen(self, t, i: int = 5, orange: int = 0) -> int:
        record = t.villager(0, i)
        t.p.write(record + self.FACTION, b"\x01")
        t.p.write(record + self.ORANGE, bytes([orange]))
        return record

    def test_a_heathens_body_and_head_come_from_the_same_fetches_and_the_mask_from_its_own(self):
        """The village draw 0x4720E0: the body fetch (0x472683) and the head fetch (0x47233B) come before the
        Heathen tests (cmp byte [esi+0x1CEC], 0 at 0x472729 and 0x472880), so a Heathen's body and head are
        drawn from the very sheets a believer's are; the mask is fetched afterwards, by its own call at
        0x472945, from the mask sheet, and that call is never a site."""
        pe = pefile.PE(data=stock_exe(5))
        image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        test = b"\x80\xbe\xec\x1c\x00\x00\x00"
        for va in (0x472729, 0x472880):
            self.assertEqual(image[va - base:va - base + 7], test, hex(va))
        self.assertLess(DRAWS[5]["head_sites"][0], DRAWS[5]["body_sites"][0])
        self.assertLess(DRAWS[5]["body_sites"][0], 0x472729)
        self.assertEqual(image[self.MASK_FETCH - base:self.MASK_FETCH - base + 5],
                         self.stock_call(self.MASK_FETCH, DRAWS[5]["head"]))
        t = Draws(5)
        self.assertEqual(t.p.read(self.MASK_FETCH, 5), self.stock_call(self.MASK_FETCH, DRAWS[5]["head"]),
                         "the mask's fetch is left alone")

    def test_a_heathen_is_given_a_tone_and_drawn_in_it_and_the_mask_never(self):
        t = Draws(5)
        record = self.heathen(t, orange=1)
        t.g.later()
        tone = t.p.export("VvfpSkinToneGet", 5, record)
        self.assertTrue(1 <= tone <= 10, "a Heathen with no tone is given one, as anyone is")
        for k in range(8):
            t.picture(tone, k)
        head, body = DRAWS[5]["head_sites"][0], DRAWS[5]["body_sites"][0]
        self.assertNotIn(t.draw(head, record, t.own[3]), t.own, "the Heathen's head: their tone's sheet")
        self.assertNotIn(t.draw(body, record, t.own[4]), t.own, "the Heathen's body: their tone's sheet")
        mask = t.p.alloc(0x40)                  # vv5_heathenheads.png: never one of the eight villager sheets
        self.assertEqual(t.draw(head, record, mask), mask, "the mask and its face paint are the game's own")
        # converting: the faction byte only; the tone stays and so does the sheet
        t.p.write(record + self.FACTION, b"\x00")
        t.g.later()
        self.assertEqual(t.p.export("VvfpSkinToneGet", 5, record), tone, "a Heathen who converts keeps their tone")
        self.assertNotIn(t.draw(head, record, t.own[3]), t.own, "and is drawn in it")
        self.assertEqual({name[:12] for name, *_ in t.built}, {f"vvfp_skin_{tone:02d}"})

    def test_a_heathens_grave_at_the_mud_hut_is_drawn_in_their_tone(self):
        """"VVFP Heathen Mausoleum.dll"'s own table (laid out as the roster, shown by the same screen and the same
        fetches): its graves are matched to the departed Heathens' snapshots as the roster's are."""
        t = self.t = Draws(5)
        p, d = t.p, DRAWS[5]
        t.villager(0)
        table = p.alloc(0xBB84)
        fake, table_stub, count_stub = 0x7A000000 | 0x1000, p.alloc(16), p.alloc(16)
        graves = {"count": 2}
        p.stub(table_stub, lambda pr: (table, 0))
        p.stub(count_stub, lambda pr: (graves["count"], 0))

        def module(pr):
            name = pr.cstring(pr.arg(0)) if pr.arg(0) else ""
            return (fake if name == "VVFP Heathen Mausoleum.dll" else 0), 4

        def proc(pr):
            if pr.arg(0) != fake:
                return 0, 8
            return {"VvfpHeathenMausoleumTable": table_stub, "VvfpHeathenMausoleumCount": count_stub}.get(
                pr.cstring(pr.arg(1)), 0), 8
        p.api_handlers["GetModuleHandleA"] = module
        p.api_handlers["GetProcAddress"] = proc
        path, data = snapshot_file(5, 1, [("Kekoa", 1300, 4, 5, 7)])
        t.g.disk.files[path] = data
        for k in (3, 4):
            t.picture(7, k)
        grave = self.grave(1, "Kekoa", 1300, 4, 5, base=table)
        got = t.draw(d["grave_sites"][0], 0x44444444, t.own[3], ebp=grave)
        self.assertNotIn(got, t.own)
        self.assertEqual(t.built[-1][0], "vvfp_skin_07_male_heads")
        self.assertNotIn(t.draw(d["grave_sites"][1], 0x44444444, t.own[4], ebp=grave), t.own)
        self.assertEqual(t.built[-1][0], "vvfp_skin_07_male_bodies")
        # a place past the shrine's graves, or no Heathen Mausoleum: the game's own
        graves["count"] = 1
        self.assertEqual(t.draw(d["grave_sites"][0], 0x44444444, t.own[3], ebp=grave), t.own[3])
        graves["count"] = 2
        p.api_handlers["GetModuleHandleA"] = lambda pr: (0, 4)
        self.assertEqual(t.draw(d["grave_sites"][0], 0x44444444, t.own[3], ebp=grave), t.own[3])


if __name__ == "__main__":
    unittest.main()
