"""New Believers: "VVFP Heathen Life.dll" -- the Heathens' own camp life, workstream W-B of Heathen Tribe Expansion and
Evolution (docs/heathen-tribe-expansion-design.md sections 7, 8 and 10; the owner's decisions 8, 9, 10 and 17 in
docs/heathen-tribe-expansion-decisions.md).

EMULATED on the stock New Believers executable (and on the patcher's three population modes' renders): the companion
is started as the start-up chain starts it, then its bridge export VvfpHeathenLifeUnit (which "VVFP Heathen
Aging.dll" calls from its life-tick splice; tested here directly) and the game's own next-action picker from its
faction test 0x46F0BA run on hand-made records.  What runs is the game's code: the step adders (walk to an area
0x4744C0 with the walk picker 0x477B90 over the real walk map lcmap.dat, walk to a point 0x4745A0, gesture 0x474450,
wait 0x4747E0, carry 0x474D80, drop 0x474DE0, animation 0x475160) and the step queue they fill (record +0,
0x58-byte steps, type at +0).  Stood in for: rand 0x403660 (counted: the life unit never draws it), the village
object 0x425950 (difficulty, noni and crops), the string table 0x450D40 / 0x4506D0, the activity stop 0x473440 (clears
the queue, counted), the queue's start 0x473590 (counted), the position 0x466350, and the Heathen AI 0x46E9E0
(counted: the stock branch was taken).
"""
from __future__ import annotations

import itertools
import re
import struct
import sys
import unittest
from pathlib import Path
from typing import ClassVar

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

try:
    from story_emulator import API_STUBS, RETURN, STACK_TOP
    from unicorn import UC_HOOK_CODE
    from test_companion_installs_all_or_none import (
        HAVE_EMULATOR,
        Machine,
        render,
        stock_path,
        with_requirements,
    )
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

DLL = ROOT / "assets" / "heathen_life" / "VVFP Heathen Life.dll"
SOURCE = ROOT / "native" / "vvfp_heathen_life" / "vvfp_heathen_life.c"
LCMAP = ROOT / "research" / "game-data" / "vv5" / "lcmap.dat"
FLAG = "VVFP Heathen Tribe Evolution.txt"
OPTIONS = "VVFP Heathen Options.txt"

STOCK_MANAGER, STOCK_SLOTS = 0x554148, 150
BIG_MANAGER, BIG_SLOTS = 0x800000, 256
STRIDE = 0x2F44
AGE, SEX, NAME, HEALTH, CAUSE, SICK, PREGNANT, SKILLS = 0x1B8C, 0x1B90, 0x1B9C, 0x1C40, 0x1C44, 0x1C48, 0x1C4C, 0x1C5C
PRESENT, HELD, FACTION, ROLE, BEHAVIOUR, DOING, LIKES, DISLIKES = (
    0x1CD4, 0x1CD6, 0x1CEC, 0x1CFC, 0x1D10, 0x1D14, 0x1F5C, 0x1F68)
FARMING, PARENTING, HEALING, RESEARCH, BUILDING, DEVOTION = range(6)
LEARNING = 0x27
WORK = 0x2B                                            # the job chooser 0x46A3C0's work preference
PROCESSED = 0x1C3C                                     # the processed age: a catch-up is age - processed > 2
MEDICINE, FOOD, PEOPLE_CURED = 0x51D5D0, 0x51D34C, 0x51D368
LEARNING_TECH = 0x51D5D4                               # tech 2, Learning
WEATHER, MAP = 0x718EA0, 0x718EE8
PUZZLE_PROGRESS, PUZZLE_NEEDED = 0x51E008, 0x51DF30
SITE_OBJECTS = {3: 0x51DAB0, 4: 0x51DB40, 5: 0x51DC50}     # 0x4CBDC0: CClothingHut, CLoveShack, CNurseryHut
GAME_OBJECT = 0x30000000
DIFFICULTY, NONI, CROPS = 0x17D54, 0x17D58, 0x17D5C
SPEED = 0x17D7C                                       # the game speed; 999 and up while paused
PICK_SITE, PICK_FRAME = 0x46F0BA, 0x10
RAND, GAME, TEXTS, TEXT, STOP, START, POSITION, HEATHEN_AI = (
    0x403660, 0x425950, 0x450D40, 0x4506D0, 0x473440, 0x473590, 0x466350, 0x46E9E0)
GETPTD = 0x4817B5
TEACHER = 0x43A810
CURE_BEGIN, CURE_COUNT = 0x468C3C, 0x468D4D
STEP, STEPS = 0x58, 0x50
HE_LIFE_IDLE, HE_LIFE_UNIT, HE_LIFE_ROW, KEEP_SICK, HANDLED = 0, 1, 0x100, 1, 2
CAMP, NONI_AREA, CROP_AREA, LAKE, POOLS, STATUE, LAB = 0x39, 0x1A, 0x52, 0x69, 0x7C, 0x45, 0x0E
# Step types the believers' scripts use that do the work: the skill check (0x474780) and the payoff (0x474EF0).
SKILL_CHECK_STEP, PAYOFF_STEP = 0x0A, 0x14


def _areas() -> dict[int, tuple[int, int, int, int]]:
    """Each walk area's box in pixels (cell >> 4 & 0x7FF, 8 px cells), from the real lcmap.dat."""
    cells = struct.unpack("<102400I", LCMAP.read_bytes())
    box: dict[int, list[int]] = {}
    for i, cell in enumerate(cells):
        area = (cell >> 4) & 0x7FF
        x, y = (i % 320) * 8, (i // 320) * 8
        b = box.setdefault(area, [x, y, x, y])
        b[0], b[1], b[2], b[3] = min(b[0], x), min(b[1], y), max(b[2], x), max(b[3], y)
    return {a: tuple(b) for a, b in box.items()}


class Camp(Machine):
    """The stock game (or a rendered mode) with the companion started and the real walk map loaded."""

    def __init__(self, *, row: bool = True, options: str | None = None, exe: bytes | None = None,
                 spoil_site: bool = False, spoil: tuple[int, ...] = ()):
        exe = bytearray(exe if exe is not None else stock_path(5).read_bytes())
        if spoil_site:
            # Another patch's bytes at the picker's faction test: the companion must install nothing.
            exe[self._file_offset(bytes(exe), PICK_SITE)] ^= 0xFF
        for va in spoil:                                    # another patch's bytes at any other site
            exe[self._file_offset(bytes(exe), va)] ^= 0xFF
        super().__init__(bytes(exe), DLL, present=(FLAG,) if row else ())
        # Every instruction through Python is far too slow for the thousands of picks these tests run over the real
        # walk map (millions of instructions a test): only the API stubs and the stubbed routines are hooked, as in
        # tests/farmers_emulation_vv4.py, and the game's code and the companion run at the emulator's own speed.
        self._hooked: set[int] = set()
        self.mu.hook_del(self.code_hook)
        self.mu.hook_add(UC_HOOK_CODE, self._on_code, begin=API_STUBS, end=API_STUBS + 0xFFFF)
        for va in list(self.stubs):
            self._hook(va)
        self.time_limit_us = 120_000_000           # a runaway pick or life unit stops after two minutes, not a count
        self.options = options
        self.rand_calls = 0
        self.stopped: list[int] = []
        self.started: list[int] = []
        self.stock_ai: list[int] = []
        self.positions: dict[int, tuple[int, int]] = {}
        self.files: dict[int, list] = {}
        self.api_handlers["GetCurrentProcessId"] = lambda p: (0x1234, 0)
        # The game itself for NULL; no other companion is loaded.
        self.api_handlers["GetModuleHandleA"] = lambda p: ((0x400000 if p.arg(0) == 0 else 0), 4)
        self.api_handlers["CreateFileW"] = self._create_file
        self.api_handlers["ReadFile"] = self._read_file
        self.api_handlers["CloseHandle"] = lambda p: (1, 4)
        # The training file (section 5) in memory by name, so what is kept across a load is real.
        self.disk: dict[str, bytes] = {}
        self.last_error = 0
        for name, fn in (("CreateFileA", self._create_file_a), ("WriteFile", self._write_file),
                         ("FlushFileBuffers", lambda p: (1, 4)), ("MoveFileExA", self._move_file),
                         ("DeleteFileA", self._delete_file), ("GetLastError", lambda p: (p.last_error, 0)),
                         ("CreateDirectoryA", lambda p: (1, 8)), ("SHGetSpecialFolderPathA", self._documents)):
            self.api_handlers[name] = fn
        self.clock = 1000
        self.api_handlers["GetTickCount"] = lambda p: (p.clock, 0)
        self.tick = 5000
        self.stub(RAND, self._rand)
        self.stub(GAME, lambda p: (GAME_OBJECT, 0))
        self.mu.mem_map(GAME_OBJECT, 0x20000)
        self.put32(GAME_OBJECT + DIFFICULTY, 1)
        self.put32(GAME_OBJECT + NONI, 500)
        self.put32(GAME_OBJECT + CROPS, 300)
        self.put32(FOOD, 4000)
        self.put32(PEOPLE_CURED, 7)
        self.texts = self.alloc(0x100)
        self.words = self.alloc(0x4000)
        self.stub(TEXTS, lambda p: (self.texts, 0))
        self.stub(TEXT, self._text)
        self.stub(STOP, self._stop)
        self.stub(START, self._start)
        self.stub(POSITION, self._position)
        self.stub(HEATHEN_AI, self._stock_ai)
        # The C runtime's per-thread data (_getptd; this emulator has no TLS): the reachable-goal check
        # (native/shared/reachable_goal.h) saves and restores the rand seed at its +0x14.
        self.ptd = self.alloc(0x220)
        self.stub(GETPTD, lambda p: (self.ptd, 0))
        self.teacher = 0                                    # 0x43A810: someone teaching at the nursery school
        self.stub(TEACHER, lambda p: (self.teacher, 0))
        self.put32(MEDICINE, 1)
        for puzzle in range(32):                            # every puzzle unsolved unless a test solves it
            self.put32(PUZZLE_NEEDED + 4 * puzzle, 1)
            self.put32(PUZZLE_PROGRESS + 8 * puzzle, 0)
        self.write(MAP, LCMAP.read_bytes())                 # the real walk map (0x4775B0 loads it here)
        for area in range(0x87):                            # its 135 area boxes "to be measured" (0x4775B4)
            self.write(MAP + 0x64010 + 0x14 * area, b"\x01")
        manager, slots = self._table(bytes(exe))
        self.records, self.slots = manager + 0x48, slots
        self.export("VvfpStartup", 5, 0)
        self.installed = self.export("VvfpHeathenLifeInstalled")

    def stub(self, va: int, fn) -> None:
        super().stub(va, fn)
        self._hook(va)

    def _hook(self, va: int) -> None:
        """One code hook on a stubbed routine's first byte (once: a second would run the stand-in twice).  A test
        that takes a stand-in out of `stubs` lets the game's own routine run; the hook then does nothing."""
        if va not in self._hooked:
            self._hooked.add(va)
            self.mu.hook_add(UC_HOOK_CODE, self._on_code, begin=va, end=va)

    @staticmethod
    def _file_offset(exe: bytes, va: int) -> int:
        import pefile
        pe = pefile.PE(data=exe, fast_load=True)
        return pe.get_offset_from_rva(va - pe.OPTIONAL_HEADER.ImageBase)

    @staticmethod
    def _table(exe: bytes) -> tuple[int, int]:
        import pefile
        pe = pefile.PE(data=exe, fast_load=True)
        base = pe.OPTIONAL_HEADER.ImageBase
        manager = struct.unpack("<I", pe.get_data(0x94051, 4))[0]
        slots = struct.unpack("<I", pe.get_data(0x1F1E6, 4))[0]
        if manager == BIG_MANAGER and slots == BIG_SLOTS:
            return BIG_MANAGER, BIG_SLOTS
        return base + 0x154148, STOCK_SLOTS

    # ---- stand-ins --------------------------------------------------------------------------------------
    def _create_file(self, p):
        name = p.wstring(p.arg(0))
        if self.options is not None and name.endswith(OPTIONS):
            handle = 0x700 + 4 * len(self.files)
            self.files[handle] = [self.options.encode(), 0]
            return handle, 28
        return 0xFFFFFFFF, 28

    def _read_file(self, p):
        data, pos = self.files[p.arg(0)][:2]
        chunk = data[pos:pos + p.arg(2)]
        p.write(p.arg(1), chunk)
        p.put32(p.arg(3), len(chunk))
        self.files[p.arg(0)][1] = pos + len(chunk)
        return 1, 20

    def _documents(self, p):
        p.write(p.arg(1), b"C:\\Docs\0")
        return 1, 16

    def _create_file_a(self, p):
        name, disposition = p.cstring(p.arg(0)), p.arg(4)
        if disposition == 3 and name not in self.disk:               # OPEN_EXISTING
            self.last_error = 2
            return 0xFFFFFFFF, 28
        if disposition != 3:
            self.disk[name] = b""
        handle = 0x900 + 4 * len(self.files)
        self.files[handle] = [self.disk[name], 0, name]
        return handle, 28

    def _write_file(self, p):
        entry = self.files[p.arg(0)]
        entry[0] += p.read(p.arg(1), p.arg(2))
        self.disk[entry[2]] = entry[0]
        p.put32(p.arg(3), p.arg(2))
        return 1, 20

    def _move_file(self, p):
        self.disk[p.cstring(p.arg(1))] = self.disk.pop(p.cstring(p.arg(0)))
        return 1, 12

    def _delete_file(self, p):
        return int(self.disk.pop(p.cstring(p.arg(0)), None) is not None), 4

    def save_slot(self, slot: int) -> None:
        """The game's save manager (0x4DACE0) with its slot field (+0x17D80), as a loaded village has it."""
        if not getattr(self, "save_manager", 0):
            self.save_manager = self.alloc(0x17D80 + 0x10)
            self.put32(0x4DACE0, self.save_manager)
        self.put32(self.save_manager + 0x17D80, slot)

    def _rand(self, p):
        self.rand_calls += 1
        return 0, 0

    def _text(self, p):
        at = self.words + 0x20 * (p.arg(0) & 0x1FF)
        p.write(at, f"T{p.arg(0):X}".encode() + b"\0")
        return at, 4

    def _stop(self, p):
        record = p.reg("ecx")
        self.stopped.append(record)
        p.write(record, bytes(STEP * STEPS))
        p.put32(record + BEHAVIOUR, 0)
        return 0, 0

    def _start(self, p):
        self.started.append(p.reg("ecx"))
        return 0, 0

    def _position(self, p):
        out = p.arg(0)
        x, y = self.positions.get(p.reg("ecx"), (1990, 1610))
        p.put32(out, x)
        p.put32(out + 4, y)
        return out, 4

    def _stock_ai(self, p):
        self.stock_ai.append(p.reg("ecx"))
        return 0, 0

    # ---- records ----------------------------------------------------------------------------------------
    def record(self, index: int) -> int:
        return self.records + index * STRIDE

    def villager(self, index: int, *, heathen: bool = True, age: int = 600, role: int = 0, sex: int = 0,
                 health: int = 90, skills: tuple[float, ...] = (0.0,) * 6, likes: tuple[int, ...] = (1, 2, 3),
                 dislikes: tuple[int, ...] = (4, 5, 6)) -> int:
        r = self.record(index)
        self.write(r, bytes(STRIDE))
        self.write(r + NAME, f"V{index}".encode() + b"\0")
        self.put32(r + AGE, age)
        self.put32(r + PROCESSED, age)                  # live play: every unit processed (a catch-up lags it)
        self.put32(r + SEX, sex)
        self.put32(r + HEALTH, health)
        self.put32(r + CAUSE, 0xFFFFFFFF)
        self.write(r + SKILLS, struct.pack("<6f", *skills))
        self.write(r + LIKES, struct.pack("<3I", *likes))
        self.write(r + DISLIKES, struct.pack("<3I", *dislikes))
        self.write(r + PRESENT, b"\x01")
        self.write(r + FACTION, b"\x01" if heathen else b"\x00")
        self.put32(r + ROLE, role)
        return r

    def i32(self, record: int, offset: int) -> int:
        return struct.unpack("<i", self.read(record + offset, 4))[0]

    def skill(self, record: int, which: int) -> float:
        return struct.unpack("<f", self.read(record + SKILLS + 4 * which, 4))[0]

    def sick(self, record: int) -> bool:
        return self.read(record + SICK, 1) != b"\0"

    def steps(self, record: int) -> list[tuple[int, ...]]:
        out = []
        for k in range(STEPS):
            words = struct.unpack("<22I", self.read(record + k * STEP, STEP))
            if words[0] == 0:
                break
            out.append(words)
        return out

    def solve(self, puzzle: int) -> None:
        self.put32(PUZZLE_PROGRESS + 8 * puzzle, 1)

    def build(self, site: int, project: int, area: int, cells: int = 6) -> None:
        """A building put up: its object's project (+8) and walk area (+0x14), and its area stamped on the map."""
        obj = SITE_OBJECTS[site]
        self.put32(obj + 8, project)
        self.put32(obj + 0x14, area)
        self.solve(project)
        self.stamp(area, site, cells)

    def stamp(self, area: int, row: int, cells: int = 6) -> None:
        """A walk area stamped into a few cells of its own (x 1000.., y 1200 + 64 x row; the area bits only), as
        the game stamps a built building's area into the map."""
        for k in range(cells):
            cell = (1200 // 8 + 8 * row) * 320 + 1000 // 8 + k
            word = self.u32(MAP + 4 * cell)
            self.put32(MAP + 4 * cell, (word & ~(0x7FF << 4)) | (area << 4))
        self.tick += 3000                                   # the companion looks at the map afresh

    def drag_cure(self, healer: int, patient: int) -> None:
        """The drag-a-healer cure 0x468C10 (thiscall on the healer), the game's code from its start to its end;
        stood in for: its patient finder 0x4706F0 (answers `patient`), the skill check 0x46B270 (a pass), the
        messages 0x413450, the behaviour starter 0x465580, the say step 0x474910 and the step pop 0x4733F0."""
        self.stub(0x4706F0, lambda p: (patient, 0xC))
        self.stub(0x46B270, lambda p: (1, 8))
        self.stub(0x413450, lambda p: (0, 8))
        self.stub(0x465580, lambda p: (0, 8))
        self.stub(0x474910, lambda p: (0, 4))
        self.stub(0x4733F0, lambda p: (0, 4))
        self.call(0x468C10, ecx=healer)

    # ---- the game ---------------------------------------------------------------------------------------
    def unit(self, record: int, flags: int = HE_LIFE_UNIT | HE_LIFE_ROW) -> int:
        return self.export("VvfpHeathenLifeUnit", record, flags)

    def pick(self, record: int) -> None:
        """The picker 0x46F070 from its faction test 0x46F0BA: esi = edx = the record, ebx = 0, its frame (saved
        esi and ebx, 8 bytes of locals) on the stack above the return."""
        esp = STACK_TOP - 0x2000
        self.put32(esp + PICK_FRAME, RETURN)
        self.set_reg("esp", esp)
        self.set_reg("esi", record)
        self.set_reg("edx", record)
        self.set_reg("ebx", 0)
        self.run(PICK_SITE, RETURN)

    def snapshot(self, skip: list[tuple[int, int]]) -> bytes:
        """The believers' state: the executable's data from .data on (the villager table, food, statistics,
        projects, techs) and the village object, with `skip` ranges (the acting Heathens' records, the walk
        map's own area-box cache, the route search's scratch field) blanked."""
        start = 0x4C0000
        end = self.exe_base + self.exe_size
        data = bytearray(self.read(start, end - start))
        for begin, length in skip + [(MAP + 0x64000, 2048 * 20), ROUTE_FIELD]:
            lo, hi = max(begin, start), min(begin + length, end)
            if lo < hi:
                data[lo - start:hi - start] = bytes(hi - lo)
        return bytes(data) + self.read(GAME_OBJECT, 0x20000)


def _skip() -> str | None:
    if not HAVE_EMULATOR:
        return "unicorn/pefile not installed"
    if not stock_path(5).is_file():
        return "stock executable not present (inputs/)"
    if not LCMAP.is_file():
        return "research/game-data/vv5/lcmap.dat not present"
    if not DLL.is_file():
        return f"{DLL} missing"
    return None


# Each look's Details text (rule D, the owner 2026-12-04: "heathens doig jobs should preferably have the same labels as
# villagers doing the jobs."): the believers' own stock text for the same action, "T<id>" from the test's text table
# (0x450D40 / 0x4506D0), kept from the walk out to the end, as the believers' scripts keep it; only the walk back to
# the camp and looking at the love shack are the patcher's own (English with no translation chosen).
TEXT_NONI, TEXT_CROPS, TEXT_FISH = "T232", "T233", "T106"
TEXT_POOLS, TEXT_STATUE, TEXT_LAB = "T18A", "T16E", "T163"
TEXT_LOVE, TEXT_CLOTHING = "Looking at the love shack", "T145"
TEXT_NURSERY = "T35"                                        # the game's own "Going to play in the nursery"
# The statue and the mud hut both show the believers' own "Honoring" (0x16E), so a look is told apart by its place:
# picks() names an Honoring whose first walk is not into the statue's area MUD_HUT (Devotion at the mud hut, at the
# camp), never the statue's text.
MUD_HUT = "T16E at the mud hut"
TEXT_SICK, TEXT_EATING, TEXT_PRAISING = "T157", "T4C4", MUD_HUT
TEXT_WAITING = "T192"
TEXT_SWIM, TEXT_FALLS = "T189", "T4CF"
TEXT_HEALING = "T194"
TALK_TEXTS = {"T151", "T152", "T153", "T154", "T155", "T156", "T18E"}
# A two-person action names the other Heathen (the owner, 2026-12-05: "for heathens I like the labels "chatting with
# name" etc"): the believers' text, the joining word of each, then the partner's name ("T151 with V4", "T155 V4").
TALK_JOIN = {"T151": "with", "T152": "to", "T153": "with", "T154": "to", "T155": "", "T156": "", "T18E": "to"}


def talk(text: str) -> tuple[str, str] | None:
    """(the talk's text, the partner's name) of a talk's label, else None."""
    m = re.fullmatch(r"(T15[1-6]|T18E)(?: (with|to))? (\S.*)", text)
    if m is None or TALK_JOIN[m[1]] != (m[2] or ""):
        return None
    return m[1], m[3]


BACK = "Going back to the camp"
STATUE_LOOK = "Looking at the unfinished statue"
THEN = {
    TEXT_NONI: [TEXT_NONI, TEXT_NONI, TEXT_NONI],
    TEXT_CROPS: [TEXT_CROPS, TEXT_CROPS, TEXT_CROPS],
    TEXT_FISH: [TEXT_FISH, TEXT_FISH, TEXT_FISH],
    TEXT_POOLS: [TEXT_POOLS, BACK],
    TEXT_STATUE: [TEXT_STATUE, BACK],
    MUD_HUT: [TEXT_STATUE, BACK],                           # "Honoring" at the hut, then back
    TEXT_LAB: [TEXT_LAB, BACK],
    TEXT_LOVE: [TEXT_LOVE, BACK],
    TEXT_CLOTHING: [TEXT_CLOTHING, BACK],
    TEXT_NURSERY: [TEXT_NURSERY, BACK],
    TEXT_SICK: [TEXT_SICK],
    TEXT_EATING: [TEXT_EATING],
}
LEISURE_THEN = {
    "T1B9": ["T1B9", BACK],                                 # Cooling feet in the stream
    "T34D": ["T34D", BACK],                                 # Washing up in the stream
    "T4DF": ["T4DF", BACK],                                 # Relaxing
    "T4C1": ["T4C1", BACK],                                 # Watching the clouds
    "T4CE": ["T4CE", BACK],                                 # Enjoying the lake
    "T4CF": ["T4CF", BACK],                                 # Enjoying the waterfall
    "T189": ["T189", BACK],                                 # Going swimming
    "T4BB": ["T4BB", BACK],                                 # Dancing
    "T20F": ["T20F", BACK],                                 # Bathing
}
# The owner's rules of 2026-12-05: building practice, the lab chalkboard (the lab's "Researching"), the totems' own
# actions once a totem is down and the pool party -- each the believers' (or the Heathens' own) stock text.
TEXT_HUT, TEXT_FIX_MUD_HUT, TEXT_FIX_TOTEM = "T160", "T4BD", "T341"
TEXT_CHANT, TEXT_DEVOUR = "T324", "T327"
# The Heathens' guard duties ("Guarding a totem / the noni / the lab"): never this companion's once a totem's puzzle
# is solved (the owner, 2026-12-06), and before it the stock Heathen AI's.
GUARD_TEXTS = {"T331", "T332", "T333"}
TEXT_POOL_PARTY, TEXT_EMBRACE, TEXT_LISTEN = "T18B", "T193", "T18F"
BUILD_TEXTS = {TEXT_HUT, TEXT_FIX_MUD_HUT, TEXT_FIX_TOTEM}
TOTEM_TEXTS = {TEXT_CHANT, TEXT_DEVOUR}
PRACTICE = {FARMING: "Practicing Farming", PARENTING: "Practicing Parenting", HEALING: "Practicing Healing",
            BUILDING: "Practicing Building"}
LEISURE_THEN.update({text: [text, BACK] for text in BUILD_TEXTS | TOTEM_TEXTS | {TEXT_POOL_PARTY}})
THEN.update(LEISURE_THEN)
CAMP_TEXTS = {TEXT_EATING, TEXT_PRAISING}
FINDS = {                                                   # every find keeps "Looking for ..." (0x456C10)
    "T211": ("T211", "T211", {0x80, 0x81, 0x82}),
    "T212": ("T212", "T212", set(range(0x50, 0x80))),
}
FIND_GOING = {"T211", "T212"}
# Section 5's pace, out of the way of the tests of the looks: half the time out (picks() moves the clock).
FREE = "show_percent=100\nout_percent=50\naway_max=64\nsame_action_max=64\n"
DOORS = {TEXT_LOVE, TEXT_CLOTHING}
HARVESTS = {TEXT_NONI: (2, NONI_AREA, 0), TEXT_CROPS: (5, CROP_AREA, 0), TEXT_FISH: (10, LAKE, 0x38)}
TEXT_STEP = 6
# Every place open (the owner, 2026-12-04: a place only once the villagers restored it): the Fence, the Knowing
# Totem (the lab), the Hydroponic Farm, The Lake, the Rainbow Totem (the pools) and the carved Idol.
OPEN_ALL = (2, 4, 5, 10, 12, 14)
# The route search's scratch field (0x47AFC0 on 0x77E0A8: the goal, then 320 x 320 two-byte distances).  Every
# search rewrites all of it before it reads any (0x47B04C..0x47B108), and only the router 0x47B550 reads it, right
# after its own search (0x77E0A8 appears only at 0x47B573, 0x47B5B4, 0x47B5EB), so what it holds between two searches
# is never read: a reachable-goal question (native/shared/reachable_goal.h) leaves it as the walk's own search would.
ROUTE_FIELD = (0x77E0A8, 8 + 320 * 320 * 2)
PICK_GAP_MS = 20000                # the real time between two picks of one Heathen in these tests
LONGEST_STOCK_DETAILS = 37          # "Talking "mommy to mommy" with heathen" (0x268), the game's longest


def said(steps: list) -> list[str]:
    """The texts of a queue's text steps (type 6: the text at the step's +0x28), in order."""
    out = []
    for s in steps:
        if s[0] == TEXT_STEP:
            raw = struct.pack("<22I", *s)[0x28:0x28 + 0x27]
            out.append(raw.split(b"\0", 1)[0].decode("cp1252"))
    return out


def _inside(box: tuple[int, int, int, int], x: int, y: int) -> bool:
    return box[0] <= x <= box[2] + 7 and box[1] <= y <= box[3] + 7


_CELLS: list = []


def _cell_area(x: int, y: int) -> int:
    """The walk area of the real lcmap.dat cell under pixel (x, y) (8 px cells, 320 a row): exact, where two areas'
    boxes overlap (the bathing cells 0x37 and the red-mask bath 0x7D)."""
    if not _CELLS:
        _CELLS.extend(struct.unpack("<102400I", LCMAP.read_bytes()))
    return (_CELLS[(y // 8) * 320 + x // 8] >> 4) & 0x7FF


class _Base(unittest.TestCase):
    areas: ClassVar[dict[int, tuple[int, int, int, int]]] = {}

    @classmethod
    def setUpClass(cls) -> None:
        if not cls.areas:
            _Base.areas = _areas()

    def picks(self, camp: Camp, record: int, count: int, want: str | None = None,
              advance: bool = True, untrained: bool = False) -> list[tuple[str, list]]:
        """Up to `count` picks of a record with an empty queue: (Details text, steps) of each look queued.  With
        `advance`, one life unit of the record before each (section 5's cool-down counts units; a sickness it
        brings is taken away again).  With `untrained`, every skill is 0 again before each pick: a visit practises
        its skill, and the highest skill's places are then picked 85% of the time (OwnerRules1204), so a test about
        the places themselves would otherwise see one skill's places for hundreds of picks."""
        out = []
        for _ in range(count):
            if advance:
                camp.unit(record)
                camp.write(record + SICK, b"\x00")
            if untrained:
                camp.write(record + SKILLS, bytes(24))
            camp.clock += PICK_GAP_MS
            camp.write(record, bytes(STEP * STEPS))
            camp.write(record + DOING, bytes(0x27))
            camp.pick(record)
            steps = camp.steps(record)
            out.append((self.place(camp.cstring(record + DOING), steps), steps))
            if want is not None and out[-1][0] == want:
                break
        return out

    def walks(self, steps: list) -> list[tuple[int, int, int]]:
        return [(s[1], s[2], s[3]) for s in steps if s[0] == 4]      # (distance, x, y)

    def place(self, text: str, steps: list) -> str:
        """The look's text, with "Honoring" told apart by where it goes: into the statue's area it stays the statue's
        text; anywhere else (the mud hut, at the camp) it is MUD_HUT."""
        if text == TEXT_STATUE:
            walks = self.walks(steps)
            if not walks or not _inside(self.areas[STATUE], walks[0][1], walks[0][2]):
                return MUD_HUT
        return text


@unittest.skipIf(_skip(), _skip() or "")
class Installs(_Base):
    def test_the_row_installs_the_picker_splice_and_nothing_without_it(self):
        camp = Camp()
        self.assertEqual(camp.installed, 1)
        self.assertEqual(camp.read(PICK_SITE, 1), b"\xE9")
        off = Camp(row=False)
        self.assertEqual(off.installed, 0)
        self.assertEqual(off.read(PICK_SITE, 8), bytes.fromhex("389AEC1C0000740D"))
        sick = off.villager(3)
        off.write(sick + SICK, b"\x01")
        self.assertEqual(off.unit(sick), 0)                 # the stock rule: the skip clears the byte

    def test_another_patchs_bytes_at_the_picker_install_nothing(self):
        camp = Camp(spoil_site=True)
        self.assertEqual(camp.installed, 0)
        self.assertNotEqual(camp.read(PICK_SITE, 1), b"\xE9")
        sick = camp.villager(3)
        camp.write(sick + SICK, b"\x01")
        self.assertEqual(camp.unit(sick), 0)
        self.assertEqual(camp.unit(sick, HE_LIFE_IDLE | HE_LIFE_ROW), 0)

    def test_every_population_mode(self):
        """The three population modes (stock, collection_progression, immediate_fixed), each with and without 256
        Villagers (Experimental): the splice installs on each render, the bridge finds the last record of that
        build's own table (the 256 build's manager 0x800000), and a pick queues a look."""
        big = with_requirements(5, ["vv5_population_256"])
        for mode in ("stock", "collection_progression", "immediate_fixed"):
            for rows, slots in (((), STOCK_SLOTS), (big, BIG_SLOTS)):
                with self.subTest(mode=mode, slots=slots):
                    self._one_mode(render(5, rows, mode), slots)

    def _one_mode(self, exe: bytes, slots: int) -> None:
        camp = Camp(exe=exe, options="show_percent=100\n")
        self.assertEqual(camp.installed, 1)
        self.assertEqual(camp.slots, slots)
        last = camp.villager(camp.slots - 1)
        self.assertEqual(camp.unit(last, HE_LIFE_IDLE | HE_LIFE_ROW), HANDLED)
        camp.write(last + SICK, b"\x01")
        self.assertEqual(camp.unit(last, HE_LIFE_IDLE | HE_LIFE_ROW), KEEP_SICK | HANDLED)
        camp.write(last + SICK, b"\x00")
        # One pick can be the camp's own life (the stock Heathen AI, by the time-out share and the cool-downs); one
        # of a few picks queues a look.
        self.picks(camp, last, 10, advance=False)
        self.assertIn(last, camp.started)


@unittest.skipIf(_skip(), _skip() or "")
class BridgeBits(_Base):
    def test_the_return_bits(self):
        camp = Camp()
        heathen = camp.villager(3)
        believer = camp.villager(4, heathen=False)
        dead = camp.villager(5, health=0)
        row_idle, row_unit = HE_LIFE_IDLE | HE_LIFE_ROW, HE_LIFE_UNIT | HE_LIFE_ROW
        self.assertEqual(camp.unit(heathen, HE_LIFE_UNIT), 0, "without HE_LIFE_ROW: the stock rule")
        self.assertEqual(camp.unit(heathen, HE_LIFE_IDLE), 0)
        self.assertEqual(camp.unit(believer, row_idle), 0)
        self.assertEqual(camp.unit(dead, row_idle), 0)
        self.assertEqual(camp.unit(camp.record(3) + 4, row_idle), 0, "not a record's start")
        self.assertEqual(camp.unit(0x12345678, row_idle), 0, "outside the table")
        self.assertEqual(camp.unit(heathen, row_idle), HANDLED)
        camp.write(heathen + SICK, b"\x01")
        self.assertEqual(camp.unit(heathen, row_idle), KEEP_SICK | HANDLED)
        self.assertEqual(camp.unit(heathen, row_unit), KEEP_SICK | HANDLED)
        self.assertTrue(camp.sick(heathen), "no doctor and one unit: still sick (1 in 240 to get well alone)")


@unittest.skipIf(_skip(), _skip() or "")
class Sickness(_Base):
    def test_a_heathen_falls_sick_by_the_believers_rule_and_looks_it(self):
        camp = Camp()
        r = camp.villager(3, age=1200)                      # an elder at Medicine 1: 1,000 + 160 = 1,160
        for _ in range(1500):
            camp.unit(r)
            if camp.sick(r):
                break
        self.assertTrue(camp.sick(r))
        self.assertIn(r, camp.stopped)                      # as 0x472FAC stops a believer
        self.assertEqual(camp.cstring(r + DOING), TEXT_SICK)
        walks = self.walks(camp.steps(r))
        self.assertEqual(walks[0][0], 0x28)                 # the sick pace
        self.assertTrue(_inside(self.areas[CAMP], walks[0][1], walks[0][2]), "at the encampment")
        self.assertIn(9, [s[1] for s in camp.steps(r) if s[0] == 3], "the believers' sick pose (animation 9)")
        self.assertEqual(camp.u32(r + BEHAVIOUR), 0x9C)

    def test_the_easiest_difficulty_halves_the_rolls_twice(self):
        counts = {}
        for difficulty in (0, 1):
            camp = Camp()
            camp.put32(GAME_OBJECT + DIFFICULTY, difficulty)
            r = camp.villager(3, age=400)                   # not an elder: Medicine 1, rand(1440) <= 3
            n = 0
            for _ in range(6000):
                camp.unit(r)
                if camp.sick(r):
                    n += 1
                    camp.write(r + SICK, b"\x00")
            counts[difficulty] = n
        # 6,000 units: about 16.7 at difficulty 1, a quarter of that at 0.
        self.assertGreater(counts[1], 8)
        self.assertLess(counts[0], counts[1])
        self.assertLess(counts[0], 10)

    def test_the_puzzle_heathens_never_fall_sick(self):
        camp = Camp()
        for role in range(12, 18):
            r = camp.villager(3, age=1200, role=role)
            for _ in range(1500):
                camp.unit(r)
            self.assertFalse(camp.sick(r), role)

    def test_a_sick_protected_heathen_never_drops_below_the_floor_and_gets_well_alone(self):
        # Protected (a Chief or Master for show, HE_LIFE_HELD): the owner, 2026-12-04, "Chief anf protected heathens
        # can only die of Old age." -- the floor stays for them; an ordinary Heathen is mortal (Deaths).
        for options, floor in ((None, 21), ("sick_floor=40\n", 40)):
            with self.subTest(floor=floor):
                camp = Camp(options=options)
                r = camp.villager(3, health=floor + 9)
                camp.write(r + SICK, b"\x01")
                lowest, units = 100, 0
                while camp.sick(r) and units < 5000:
                    camp.unit(r, HE_LIFE_UNIT | HE_LIFE_ROW | HE_LIFE_HELD)
                    units += 1
                    lowest = min(lowest, camp.i32(r, HEALTH))
                self.assertFalse(camp.sick(r), "no Heathen can heal: well on their own")
                self.assertEqual(lowest, floor, "down to the floor, never below")
                self.assertEqual(camp.u32(r + CAUSE), 0xFFFFFFFF)

    def test_a_quiet_unit_never_draws_the_games_rand(self):
        camp = Camp()
        r = camp.villager(3, health=50)                     # held (HE_LIFE_HELD): never sick, no look queued
        for _ in range(500):
            camp.unit(r, HE_LIFE_UNIT | HE_LIFE_ROW | HE_LIFE_HELD)
        self.assertEqual(camp.rand_calls, 0)
        self.assertEqual(camp.i32(r, HEALTH), 100, "a well Heathen heals by the believers' +1")

    def test_nothing_reads_a_heathens_sex_but_the_embrace(self):
        """Villagers are villagers regardless of sex; the one exception is the owner's embrace rule of 2026-12-05
        ("with any Heathen of the opposite sex aged 18-49"): only embrace_partner() reads it."""
        text = SOURCE.read_text(encoding="utf-8")
        self.assertEqual(text.count("0x1B90"), 1, "only its define")
        uses = [m.start() for m in re.finditer(r"R_SEX\b", text)]
        body = text[text.index("static unsigned char *embrace_partner("):]
        body = body[:body.index("\n}\n")]
        self.assertEqual(len(uses), 1 + body.count("R_SEX"), "R_SEX read only in embrace_partner")


PAIN_TOTEM, HOSPITAL = 11, 0x25
TEXT_HOSPITAL = "TDE"                                       # "Recovering at the hospital" (0x45C140)


@unittest.skipIf(_skip(), _skip() or "")
class HospitalRest(_Base):
    """The owner, 2026-12-04: "sick heathens can go to the hospital to rest or the camp."  The believers' sick rest
    0x45C3A0 walks to the hospital (area 0x25, the sick pace 0x28, 0x45C700) once the Pain Totem (11) is solved."""

    def sick_picks(self, camp: Camp, count: int = 40) -> dict[str, list]:
        r = camp.villager(3)
        camp.write(r + SICK, b"\x01")
        seen: dict[str, list] = {}
        for text, steps in self.picks(camp, r, count, advance=False):
            seen.setdefault(text, steps)
        return seen

    def test_before_the_pain_totem_only_the_camp(self):
        seen = self.sick_picks(Camp())
        self.assertEqual(set(seen), {TEXT_SICK})

    def test_after_the_pain_totem_the_hospital_or_the_camp(self):
        camp = Camp()
        camp.solve(PAIN_TOTEM)
        seen = self.sick_picks(camp)
        self.assertEqual(set(seen), {TEXT_SICK, TEXT_HOSPITAL}, "about half each")
        steps = seen[TEXT_HOSPITAL]
        walks = self.walks(steps)
        self.assertEqual(walks[0][0], 0x28, "the sick pace")
        self.assertTrue(_inside(self.areas[HOSPITAL], walks[0][1], walks[0][2]), "at the hospital")
        self.assertEqual(said(steps), [TEXT_HOSPITAL])
        self.assertIn(9, [s[1] for s in steps if s[0] == 3], "the believers' sick pose (animation 9)")
        self.assertNotIn(SKILL_CHECK_STEP, [s[0] for s in steps])
        self.assertNotIn(PAYOFF_STEP, [s[0] for s in steps])

    def test_a_believer_at_the_hospital_does_not_keep_it(self):
        """The owner (2026-12-05): Heathens use spots even when believers are there."""
        camp = Camp()
        camp.solve(PAIN_TOTEM)
        believer = camp.villager(1, heathen=False)
        box = self.areas[HOSPITAL]
        camp.positions[believer] = ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2)
        self.assertEqual(set(self.sick_picks(camp)), {TEXT_SICK, TEXT_HOSPITAL}, "the shared spots")

    def test_the_puzzle_heathens_keep_their_stock_life(self):
        camp = Camp()
        camp.solve(PAIN_TOTEM)
        r = camp.villager(3, role=12)
        camp.write(r + SICK, b"\x01")
        camp.pick(r)
        self.assertEqual(camp.stock_ai, [r], "the Sick Heathen puzzle's Doctor: the stock Heathen AI")


HE_LIFE_DIES, HE_LIFE_STARVED = 4, 8


@unittest.skipIf(_skip(), _skip() or "")
class Deaths(_Base):
    """The owner, 2026-12-04: "nonprotected heathens can die from events, starvation, disease like normal villagers.",
    "let's say that the heathens "have" the same amount of food in their village as the believers. so if the
    believers starve so do the heathens." ("yes"), "Chief anf protected heathens can only die of Old age.", "Puzzle
    heathens can't get disease besides the sick heathen puzzle. And they cant starve", and show roles: "Protected".
    The believers' own unit (0x472D66..0x472F77) for an ordinary Heathen, reading the food store and never changing
    it; the last point is never written -- HE_LIFE_DIES (HE_LIFE_STARVED: cause 1) tells Heathen Aging."""

    def _until_dead(self, camp: Camp, r: int, units: int, flags: int = HE_LIFE_UNIT | HE_LIFE_ROW,
                    keep_sick: bool = False) -> int:
        for _ in range(units):
            camp.write(r + SICK, b"\x01" if keep_sick else b"\x00")   # one cause at a time
            answer = camp.unit(r, flags)
            self.assertGreater(camp.i32(r, HEALTH), 0, "the last point is never written here")
            if answer & HE_LIFE_DIES:
                return answer
        return 0

    def test_with_food_nobody_starves(self):
        camp = Camp()
        r = camp.villager(3, health=100)
        self.assertEqual(self._until_dead(camp, r, 2000), 0)
        self.assertEqual(camp.u32(FOOD), 4000, "the food store is never changed")

    def test_without_food_an_ordinary_heathen_starves_and_the_store_is_untouched(self):
        camp = Camp()
        camp.put32(FOOD, 0)
        r = camp.villager(3, health=12)
        answer = self._until_dead(camp, r, 2000)
        self.assertEqual(answer & (HE_LIFE_DIES | HE_LIFE_STARVED), HE_LIFE_DIES | HE_LIFE_STARVED)
        self.assertEqual(camp.u32(FOOD), 0)

    def test_low_food_starves_as_the_believers_0x472d97(self):
        camp = Camp()
        camp.put32(FOOD, 300)
        r = camp.villager(3, health=1)
        answer = 0
        for _ in range(400):                                # at 1 each unit: the meal's 15% takes it (0x472D97)
            camp.write(r + HEALTH, struct.pack("<i", 1))
            camp.write(r + SICK, b"\x00")
            answer = camp.unit(r)
            if answer & HE_LIFE_DIES:
                break
        self.assertEqual(answer & (HE_LIFE_DIES | HE_LIFE_STARVED), HE_LIFE_DIES | HE_LIFE_STARVED)
        self.assertEqual(camp.u32(FOOD), 300)

    def test_an_ordinary_heathen_can_die_of_disease(self):
        camp = Camp()
        r = camp.villager(3, health=6)
        answer = self._until_dead(camp, r, 3000, keep_sick=True)
        self.assertEqual(answer & (HE_LIFE_DIES | HE_LIFE_STARVED), HE_LIFE_DIES, "cause 0, Disease")

    def test_protected_heathens_never_starve_or_die_of_sickness(self):
        cases = [(role, HE_LIFE_UNIT | HE_LIFE_ROW) for role in range(12, 18)]
        cases.append((0, HE_LIFE_UNIT | HE_LIFE_ROW | HE_LIFE_HELD))            # a Chief or Master for show
        for role, flags in cases:
            with self.subTest(role=role, flags=flags):
                camp = Camp()
                camp.put32(FOOD, 0)
                r = camp.villager(3, role=role, health=25)
                self.assertEqual(self._until_dead(camp, r, 1500, flags), 0)
                self.assertFalse(camp.sick(r) and role != 0, "no new sickness for a puzzle Heathen")
                self.assertGreaterEqual(camp.i32(r, HEALTH), 21)
                self.assertEqual(camp.u32(FOOD), 0)

    def test_a_show_role_never_falls_sick(self):
        camp = Camp()
        r = camp.villager(3, age=1200)                      # an elder at Medicine 1: sick soon if ordinary
        for _ in range(1500):
            camp.unit(r, HE_LIFE_UNIT | HE_LIFE_ROW | HE_LIFE_HELD)
        self.assertFalse(camp.sick(r))


@unittest.skipIf(_skip(), _skip() or "")
class Doctors(_Base):
    def _camp(self, healing: float = 100.0):
        camp = Camp()
        patient = camp.villager(5)
        camp.write(patient + SICK, b"\x01")
        camp.positions[patient] = (1950, 1600)
        doctor = camp.villager(6, role=4, skills=(0, 0, healing, 0, 0, 0), likes=(LEARNING, 2, 3))
        puzzle = camp.villager(7, role=12, skills=(0, 0, 100, 0, 0, 0), likes=(LEARNING, 2, 3))
        believer = camp.villager(8, heathen=False, skills=(0, 0, 100, 0, 0, 0))
        return camp, patient, doctor, puzzle, believer

    def test_a_heathen_doctor_heals_and_people_cured_never_moves(self):
        camp, patient, doctor, puzzle, believer = self._camp()
        untouched = (camp.read(puzzle, STRIDE), camp.read(believer, STRIDE))
        camp.unit(patient)
        self.assertEqual(camp.cstring(doctor + DOING), TEXT_HEALING, "the believers' own Healing someone")
        self.assertEqual(said(camp.steps(doctor)), [BACK])
        self.assertEqual(camp.cstring(patient + DOING), TEXT_WAITING)
        first = self.walks(camp.steps(doctor))[0]
        self.assertEqual(first, (0x96, 1950, 1610), "the believers' healer walk: the patient's spot +10 down")
        self.assertTrue(camp.sick(patient))
        camp.unit(patient)
        self.assertFalse(camp.sick(patient))
        self.assertEqual(camp.u32(PEOPLE_CURED), 7, "Heathen cures never count in People Cured")
        self.assertEqual(camp.skill(doctor, HEALING), 100.0)
        self.assertEqual((camp.read(puzzle, STRIDE), camp.read(believer, STRIDE)), untouched)

    def test_a_patient_above_blocked_ground_gets_the_nearest_reachable_spot(self):
        """The believers' +10 walk with no check is the stock bug "VVFP Healer Walks.dll" fixes (the owner's New
        Believers village, 2026-12-07: "cannot get from ... (isBlocking=true)" over and over).  A patient whose spot
        +10 down is blocked on the real walk map: the doctor walks to the nearest point the game's router can reach
        (native/shared/reachable_goal.h), as the believers' healer now does; the doctor's router object is put back."""
        camp, patient, doctor, _, _ = self._camp()
        camp.positions[patient] = (1472, 908)              # 1472, 918 is blocked (tests/test_healer_walks.py)
        router = camp.read(doctor + 0x1F74, 0xFB0)
        camp.unit(patient)
        first = self.walks(camp.steps(doctor))[0]
        self.assertNotEqual(first, (0x96, 1472, 918))
        self.assertEqual(first, (0x96, 1480, 918), "8 pixels east: the first ring point the router reaches")
        self.assertEqual(camp.read(doctor + 0x1F74, 0xFB0), router)

    def test_the_doctor_practises_healing(self):
        camp, patient, doctor, _, _ = self._camp(healing=50.0)
        camp.unit(patient)
        camp.unit(patient)
        self.assertFalse(camp.sick(patient))
        self.assertEqual(camp.skill(doctor, HEALING), 52.0, "(70 - 50) / 18 = 1, doubled for liking Learning")

    def test_the_puzzle_heathen_doctor_is_never_one_of_them(self):
        camp = Camp()
        patient = camp.villager(5)
        camp.write(patient + SICK, b"\x01")
        puzzle = camp.villager(7, role=12, skills=(0, 0, 100, 0, 0, 0), likes=(LEARNING, 2, 3))
        before = camp.read(puzzle, STRIDE)
        units = 0
        while camp.sick(patient) and units < 5000:
            camp.unit(patient)
            units += 1
        self.assertFalse(camp.sick(patient), "with no Heathen able to heal, well on their own")
        self.assertGreater(units, 1)
        self.assertNotIn(puzzle, camp.stopped)
        self.assertEqual(camp.read(puzzle, STRIDE), before)
        self.assertEqual(camp.u32(PEOPLE_CURED), 7)


@unittest.skipIf(_skip(), _skip() or "")
class ShowHarvests(_Base):
    def test_each_harvest_waits_for_its_puzzle(self):
        camp = Camp(options=FREE)
        r = camp.villager(3)
        seen = {text for text, _ in self.picks(camp, r, 120)}
        self.assertFalse(seen & set(HARVESTS), "no puzzle solved: no harvest")
        opened: set[str] = set()
        for text, (puzzle, _, _) in HARVESTS.items():
            camp.solve(puzzle)
            opened.add(text)
            seen = {t for t, _ in self.picks(camp, r, 600, want=text)}
            self.assertIn(text, seen, f"puzzle {puzzle} solved")
            self.assertFalse((seen & set(HARVESTS)) - opened, "only the opened sources")

    def test_a_harvest_takes_nothing_and_walks_to_the_encampment(self):
        camp = Camp(options=FREE)
        r = camp.villager(3)
        for puzzle, _, _ in HARVESTS.values():
            camp.solve(puzzle)
        for text, (_, area, item) in HARVESTS.items():
            with self.subTest(harvest=text):
                found = None
                for _ in range(800):
                    camp.unit(r)
                    camp.write(r + SICK, b"\x00")
                    before, food = camp.snapshot([(r, STRIDE)]), camp.u32(FOOD)
                    (got, steps), = self.picks(camp, r, 1, advance=False)
                    self.assertEqual(camp.snapshot([(r, STRIDE)]), before, got)
                    self.assertEqual(camp.u32(FOOD), food, "no Heathen pick ever takes food")
                    if got == text:
                        found = steps
                        break
                self.assertIsNotNone(found)
                types = [s[0] for s in found]
                self.assertNotIn(SKILL_CHECK_STEP, types)
                self.assertNotIn(PAYOFF_STEP, types)
                walks = self.walks(found)
                self.assertTrue(_inside(self.areas[area], walks[0][1], walks[0][2]), "to the source")
                carried = types.index(0x12)
                self.assertEqual(found[carried][1], item)
                after = [s for s in found[carried:] if s[0] == 4]
                self.assertTrue(after and _inside(self.areas[CAMP], after[0][2], after[0][3]),
                                "carried to the encampment")
                self.assertFalse(_inside(self.areas[5], after[0][2], after[0][3]), "never the granary")
                self.assertEqual(types[-1], 0x13, "dropped there")
        self.assertEqual(camp.u32(GAME_OBJECT + NONI), 500)
        self.assertEqual(camp.u32(GAME_OBJECT + CROPS), 300)
        self.assertEqual(camp.u32(FOOD), 4000, "nothing harvested reaches the store, nothing is taken")


@unittest.skipIf(_skip(), _skip() or "")
class Facilities(_Base):
    def test_each_facility_visit_leaves_the_believers_state_byte_identical(self):
        camp = Camp(options=FREE)
        r = camp.villager(3)
        believer = camp.villager(4, heathen=False, skills=(50,) * 6)   # a believer whose record must not move
        camp.positions[believer] = (6000, 6000)            # away from every place (section 5: believers first)
        for puzzle in (4, 12, 14):                          # the lab, the pools, the Believer Idol carved
            camp.solve(puzzle)
        camp.build(5, 24, 0x20)                             # the Nursery Hut: never an adult's visit
        camp.build(4, 23, 0x11)                             # the Love Shack
        camp.build(3, 22, 0x10)                             # the Clothing Hut
        camp.teacher = 1
        stamped = {0x11: 4, 0x10: 3}
        want = {TEXT_POOLS: POOLS, TEXT_STATUE: STATUE, TEXT_LAB: LAB}
        waiting_sites: set[int] = set()
        for _ in range(1500):
            camp.unit(r)
            camp.write(r + SICK, b"\x00")
            before, food = camp.snapshot([(r, STRIDE)]), camp.u32(FOOD)
            (text, steps), = self.picks(camp, r, 1, advance=False, untrained=True)
            self.assertEqual(camp.snapshot([(r, STRIDE)]), before, text)
            self.assertEqual(camp.u32(FOOD), food, "no Heathen pick ever takes food")
            types = {s[0] for s in steps}
            self.assertNotIn(SKILL_CHECK_STEP, types)
            self.assertNotIn(PAYOFF_STEP, types)
            walks = self.walks(steps)
            if text in want:
                area = want.pop(text)
                if area in stamped:
                    self.assertEqual(walks[0][2] // 8 - 1200 // 8, 8 * stamped[area], text)
                else:
                    # (the lab's research: the research table, the lab or its chalkboard, the owner 2026-12-05)
                    places = (TABLE, LAB, PROOF) if area == LAB else (area,)
                    self.assertTrue(any(_inside(self.areas[a], walks[0][1], walks[0][2]) for a in places), text)
                self.assertTrue(_inside(self.areas[CAMP], walks[-1][1], walks[-1][2]), "back to the encampment")
            elif text in DOORS:                             # the Love Shack's or the Clothing Hut's door
                self.assertLessEqual(types, {3, 4, 0x0B, TEXT_STEP}, "no embrace, no clothes")
                row = (walks[0][2] // 8 - 1200 // 8) // 8
                self.assertEqual(row, 4 if text == TEXT_LOVE else 3, text)
                waiting_sites.add(row)
            self.assertNotEqual(text, TEXT_NURSERY, "adults never go to the nursery")
            if not want and waiting_sites == {3, 4}:
                break
        self.assertEqual(want, {})
        self.assertEqual(waiting_sites, {3, 4})

    def test_unbuilt_buildings_and_an_uncarved_idol_are_never_visited(self):
        camp = Camp(options=FREE)
        r = camp.villager(3)
        seen = {text for text, _ in self.picks(camp, r, 300)}
        self.assertFalse(seen & ({TEXT_STATUE, TEXT_NURSERY, TEXT_POOLS, TEXT_LAB, TEXT_SWIM} | DOORS),
                         "nothing the villagers have not restored")
        self.assertTrue({TEXT_EATING, TEXT_PRAISING} <= seen)

    def test_children_puzzle_heathens_and_believers_keep_the_stock_ai(self):
        camp = Camp(options=FREE)
        # (a child with nobody teaching at the nursery school: the stock children's routine)
        for record in (camp.villager(3, age=100), camp.villager(4, role=13), camp.villager(5, role=17)):
            camp.pick(record)
            self.assertEqual(camp.steps(record), [])
        self.assertEqual(len(camp.stock_ai), 3)
        camp.put32(WEATHER, 3)                              # rain: the stock shelter
        r = camp.villager(6)
        camp.pick(r)
        self.assertEqual(len(camp.stock_ai), 4)


@unittest.skipIf(_skip(), _skip() or "")
class AgeBands(_Base):
    """The owner (2026-11-26): Heathens do only what believers of their age do.  Children (under 280 units): only
    the nursery play, while someone teaches at the nursery school (0x46E433..0x46E472); adults and elders: every
    adult action (no age test in the dispatcher, chooser or player's job); the Love Shack door: 360 to 999 (the
    partner search 0x470A53 / 0x470A8F)."""

    def _camp(self) -> Camp:
        camp = Camp(options=FREE)
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        camp.build(4, 23, 0x11)                             # the Love Shack, its cells in row 4
        camp.build(3, 22, 0x10)                             # the Clothing Hut, row 3
        camp.stamp(0x22, 6)                                 # the nursery's play area, row 6
        return camp

    def _seen(self, camp: Camp, record: int, count: int) -> tuple[set[str], set[int]]:
        texts, door_rows = set(), set()
        for text, steps in self.picks(camp, record, count, untrained=True):
            texts.add(text)
            walks = self.walks(steps)
            if text in DOORS:
                door_rows.add((walks[0][2] // 8 - 1200 // 8) // 8)
        return texts, door_rows

    def test_a_child_plays_in_the_nursery_only_while_someone_teaches_and_brings_finds_home(self):
        camp = self._camp()
        child = camp.villager(3, age=200)
        texts, _ = self._seen(camp, child, 40)
        self.assertLessEqual(texts, {""} | FIND_GOING, "nobody teaching: finds or the stock children's routine")
        self.assertTrue(texts & FIND_GOING)
        camp.teacher = 1
        seen = set()
        for text, steps in self.picks(camp, child, 60):
            self.assertIn(text, {TEXT_NURSERY, ""} | FIND_GOING)
            seen.add(text)
            if text == TEXT_NURSERY:
                walks = self.walks(steps)
                self.assertEqual(walks[0][2] // 8 - 1200 // 8, 8 * 6, "to the nursery's play area 0x22")
                self.assertTrue(_inside(self.areas[CAMP], walks[-1][1], walks[-1][2]))
        self.assertIn(TEXT_NURSERY, seen)
        self.assertEqual(camp.u32(child + SKILLS + 4 * PARENTING), 0)

    def test_adults_never_go_to_the_nursery_and_do_adult_work(self):
        camp = self._camp()
        camp.teacher = 1
        r = camp.villager(3, age=280)
        texts, _ = self._seen(camp, r, 700)
        self.assertNotIn(TEXT_NURSERY, texts)
        self.assertFalse(texts & FIND_GOING, "a find is a child's")
        self.assertTrue({TEXT_NONI, TEXT_CROPS, TEXT_FISH, TEXT_POOLS, TEXT_STATUE, TEXT_LAB, TEXT_EATING,
                         TEXT_PRAISING} <= texts, texts)

    def test_retired_elders_do_leisure_but_no_jobs(self):
        """The owner (2026-11-26): elders "retire and go to the encampment"; (2026-12-05) retired Heathens do leisure
        like retired believers, but no jobs -- from the game's elder age (1,000 at Medicine 1, 0x46F790) no job's
        place (the harvests, the statue, the lab, the mud hut's Devotion), never the Love Shack."""
        camp = self._camp()
        camp.teacher = 1
        for age in (1000, 2000):
            with self.subTest(age=age):
                r = camp.villager(3, age=age)
                texts, rows = self._seen(camp, r, 300)
                shown = texts - {""}
                self.assertTrue(shown, texts)
                self.assertFalse(shown & ({TEXT_NONI, TEXT_CROPS, TEXT_FISH, TEXT_STATUE, TEXT_LAB, TEXT_PRAISING}
                                          | BUILD_TEXTS | TOTEM_TEXTS | set(PRACTICE.values())), texts)
                self.assertTrue(shown - {TEXT_EATING, BACK}, "leisure too, not only meals")
                self.assertIn(TEXT_POOLS, shown, "elders soak as the believers' elders (no elder branch, 0x46A3C0)")
                self.assertNotIn(4, rows, "no Love Shack")

    def test_the_love_shack_door_only_at_the_couples_ages(self):
        camp = self._camp()
        for age, love in ((280, False), (359, False), (360, True), (999, True)):
            with self.subTest(age=age):
                r = camp.villager(3, age=age)
                _, rows = self._seen(camp, r, 900)
                self.assertIn(3, rows, "the Clothing Hut door is any adult's below the elder age")
                self.assertEqual(4 in rows, love)


@unittest.skipIf(_skip(), _skip() or "")
class PeopleCured(_Base):
    """The drag-a-healer cure 0x468C10 counts People Cured (0x468D4D); a patient who is a Heathen when the cure
    begins never counts, with or without the Village Statistics row (whose own guard is left in place)."""

    def _cure(self, camp: Camp, heathen: bool) -> int:
        # (not disliking preference 4, which 0x468C83 tests before its own extra roll)
        healer = camp.villager(8, heathen=False, skills=(0, 0, 80, 0, 0, 0), dislikes=(7, 8, 9))
        patient = camp.villager(9, heathen=heathen)
        camp.write(patient + SICK, b"\x01")
        before = camp.u32(PEOPLE_CURED)
        camp.drag_cure(healer, patient)
        self.assertFalse(camp.sick(patient), "the game's own cure still cures")
        return camp.u32(PEOPLE_CURED) - before

    def test_a_heathen_patient_never_counts_and_a_believer_does(self):
        camp = Camp()
        self.assertEqual(camp.read(CURE_BEGIN, 1), b"\xE9")
        self.assertEqual(camp.read(CURE_COUNT, 1), b"\xE9")
        self.assertEqual(self._cure(camp, heathen=True), 0)
        self.assertEqual(self._cure(camp, heathen=False), 1)

    def test_without_the_row_nothing_changes_the_stock_count(self):
        camp = Camp(row=False)
        self.assertEqual(self._cure(camp, heathen=True), 1, "the stock game (no row) counts it")

    def test_the_statistics_rows_guard_is_left_alone(self):
        rows = with_requirements(5, ["vv5_write_village_statistics"])
        exe = render(5, rows, "collection_progression")
        camp = Camp(exe=exe)
        self.assertEqual(camp.installed, 1)
        begin, count = camp.read(CURE_BEGIN, 8), camp.read(CURE_COUNT, 7)
        stock = Camp(exe=exe, row=False)
        self.assertEqual((begin, count), (stock.read(CURE_BEGIN, 8), stock.read(CURE_COUNT, 7)),
                         "the row's detours, never patched twice")
        self.assertEqual(self._cure(camp, heathen=True), 0)
        self.assertEqual(self._cure(camp, heathen=False), 1)

    def test_other_bytes_at_a_cure_site_install_nothing(self):
        exe = bytearray(stock_path(5).read_bytes())
        exe[Camp._file_offset(bytes(exe), CURE_COUNT + 6)] = 0x02
        camp = Camp(exe=bytes(exe))
        self.assertEqual(camp.installed, 0)
        self.assertEqual(camp.read(PICK_SITE, 8), bytes.fromhex("389AEC1C0000740D"), "all or none")


@unittest.skipIf(_skip(), _skip() or "")
class Skills(_Base):
    def _after_show(self, text: str, which: int, value: float, opened: bool = False) -> float:
        camp = Camp(options=FREE)
        for puzzle in OPEN_ALL if opened else ():           # the lab needs the Knowing Totem (rule 4)
            camp.solve(puzzle)
        skills = [0.0] * 6
        skills[which] = value
        r = camp.villager(3, role=1, skills=tuple(skills), likes=(LEARNING, 2, 3))
        self.assertEqual(self.picks(camp, r, 800, want=text)[-1][0], text)
        camp.unit(r)
        return camp.skill(r, which)

    def test_a_show_actions_skill_grows_by_the_believers_rule(self):
        # 34 + 66 (liking Learning) passes every roll; (70 - 34) / 18 = 2, doubled: 4.
        self.assertEqual(self._after_show(TEXT_LAB, RESEARCH, 34.0, opened=True), 38.0)
        self.assertEqual(self._after_show(TEXT_PRAISING, DEVOTION, 34.0), 38.0, "Devotion at the mud hut")

    def test_role_practice_from_nothing(self):
        camp = Camp()
        camp.put32(MEDICINE, 3)                             # sickness rare (rand(5400) <= 2): practice not paused
        r = camp.villager(3, role=4, dislikes=(LEARNING, 5, 6))   # Healing, from 0, disliking Learning
        for _ in range(400):
            camp.unit(r)
            if camp.skill(r, HEALING) != 0.0:
                break
        # A pass: 7 from 0, halved: 3.  A failure at exactly 0: 4 (0x469D90).
        self.assertIn(camp.skill(r, HEALING), (3.0, 4.0))

    def test_the_villages_learning_tech_raises_a_heathens_practice_as_a_believers(self):
        # The owner, 2026-12-04: "when heathens practice skills they should actually gain skills" -- the believers'
        # check 0x46B270 adds Learning (tech 2, 0x51D5D4): +15 at level 2, +30 at level 3 (0x46B2BE..0x46B2D9).
        # From exactly 0 a pass gives 7 and a failure 4 (0x469D90), so the passes are counted.
        def passes(level: int) -> int:
            camp = Camp()
            camp.put32(LEARNING_TECH, level)
            camp.put32(MEDICINE, 3)                         # sickness rare: practice not paused
            r = camp.villager(3, role=2)                    # Research, practised on its role's units
            got = 0
            for _ in range(150):
                camp.write(r + SKILLS, bytes(24))
                for _ in range(600):
                    camp.unit(r)
                    camp.write(r + SICK, b"\x00")
                    if camp.skill(r, RESEARCH) != 0.0:
                        break
                got += camp.skill(r, RESEARCH) == 7.0
            return got
        low, high = passes(1), passes(3)
        self.assertTrue(35 <= low <= 70, low)               # rand(100) <= 33: about 34 in 100
        self.assertTrue(80 <= high <= 112, high)            # rand(100) <= 63: about 64 in 100
        self.assertGreater(high, low + 25)

    def test_practice_changes_only_the_heathens_own_skill(self):
        # No food, tech points, trophies or anything else of the village: the skill float of the Heathen's own
        # record is all that moves.
        camp = Camp()
        camp.put32(MEDICINE, 3)
        r = camp.villager(3, role=2, skills=(0, 0, 0, 30.0, 0, 0), likes=(LEARNING, 2, 3))
        before = camp.snapshot([(r, STRIDE)])
        food, tech = camp.read(FOOD, 4), camp.read(MEDICINE - 4, 24)
        for _ in range(600):
            camp.unit(r)
            camp.write(r + SICK, b"\x00")
            if camp.skill(r, RESEARCH) != 30.0:
                break
        self.assertEqual(camp.skill(r, RESEARCH), 34.0, "(70 - 30) / 18 = 2, doubled for a liker")
        self.assertEqual(camp.snapshot([(r, STRIDE)]), before)
        self.assertEqual((camp.read(FOOD, 4), camp.read(MEDICINE - 4, 24)), (food, tech))

    def test_a_skill_at_100_stays_and_others_are_untouched(self):
        camp = Camp()
        r = camp.villager(3, role=4, skills=(10, 20, 100, 30, 40, 50))
        for _ in range(400):
            camp.unit(r)
        self.assertEqual([camp.skill(r, k) for k in range(6)], [10.0, 20.0, 100.0, 30.0, 40.0, 50.0])


@unittest.skipIf(_skip(), _skip() or "")
class CatchUpTurns(_Base):
    """The owner (2026-12-11): "heathens should be able to practice skills etc during catch up too!! (like
    believers)".  The believers' unit gives 4 job turns 0x46E8E0 while the record is more than 2 units behind
    (0x4732EB), to an adult (0x4732FC) not sick or pregnant (0x4732F0, 0x4732F6), each with 20 health or more
    (0x46E90B); a Heathen's unit now gives the same turns, each a practice by the job chooser 0x46A3C0's odds."""

    def _gain(self, behind: int, units: int = 20, **kw) -> float:
        """Devotion gained over `units` units by a Heathen whose processed age is `behind` units behind its age.
        Role 4 (Healing) so the 1-in-20 role practice never touches Devotion: only a job turn can."""
        camp = Camp()
        camp.put32(MEDICINE, 3)                              # sickness rare: the turns are not paused by it
        health = kw.pop("health", 90)
        r = camp.villager(3, role=4, skills=(0, 0, 0, 0, 0, 34.0), likes=(LEARNING, WORK, 3), **kw)
        camp.put32(r + PROCESSED, camp.i32(r, AGE) - behind)
        for _ in range(units):
            camp.put32(r + HEALTH, health)
            camp.unit(r)
            camp.write(r + SICK, b"\x00")
        self.assertEqual(camp.rand_calls, 0, "the game's rand is never drawn")
        return camp.skill(r, DEVOTION) - 34.0

    def test_a_catch_up_unit_practises_the_job(self):
        self.assertEqual(self._gain(2), 0.0, "2 units behind: live play, no job turns (0x4732EB: jle)")
        self.assertGreater(self._gain(3), 20.0, "more than 2 behind: 4 turns a unit")

    def test_who_gets_no_turns(self):
        # A child (0x4732FC), a pregnant or nursing Heathen (0x4732F6), one under 20 health at the turn (0x46E90B;
        # set to 18 so the unit's +1 recovery leaves 19) and a retired elder (the owner, 2026-12-05: no jobs).
        self.assertEqual(self._gain(10, age=200), 0.0)
        self.assertEqual(self._gain(10, health=18), 0.0)
        self.assertEqual(self._gain(10, age=1400), 0.0, "an elder at Medicine 3 (160 x 3 + 840)")
        camp = Camp()
        camp.put32(MEDICINE, 3)
        r = camp.villager(3, role=4, skills=(0, 0, 0, 0, 0, 34.0), likes=(LEARNING, WORK, 3))
        camp.put32(r + PREGNANT, 500)
        camp.put32(r + PROCESSED, camp.i32(r, AGE) - 10)
        for _ in range(20):
            camp.unit(r)
        self.assertEqual(camp.skill(r, DEVOTION), 34.0)

    def test_puzzle_heathens_get_no_turns(self):
        camp = Camp()
        camp.put32(MEDICINE, 3)
        for role in (12, 13, 14, 15, 16, 17):              # every puzzle unsolved: "Puzzle heathens = vanilla game"
            r = camp.villager(3, role=role, skills=(0, 0, 0, 0, 0, 34.0), likes=(LEARNING, WORK, 3))
            camp.put32(r + PROCESSED, camp.i32(r, AGE) - 10)
            for _ in range(20):
                camp.unit(r)
            self.assertEqual(camp.skill(r, DEVOTION), 34.0, role)

    def test_disliking_work_rests_more(self):
        def passes(likes, dislikes) -> int:
            camp = Camp()
            camp.put32(MEDICINE, 3)
            r = camp.villager(3, role=4, skills=(0, 0, 0, 0, 0, 34.0), likes=likes, dislikes=dislikes)
            camp.put32(r + PROCESSED, camp.i32(r, AGE) - 10)
            got = 0
            for _ in range(100):
                # every skill put back, so Devotion stays the highest (the job) whatever role practice did
                camp.write(r + SKILLS, struct.pack("<6f", 0, 0, 0, 0, 0, 34.0))
                camp.unit(r)
                camp.write(r + SICK, b"\x00")
                got += camp.skill(r, DEVOTION) != 34.0
            return got
        # Units with any work: a liker of work never rests (each turn works on rand(100) < 74: about 99 in 100
        # units), a disliker rests 15 + 85 x 70 in 100 of the turns (about 57 in 100 units).
        liker, disliker = passes((LEARNING, WORK, 3), (4, 5, 6)), passes((LEARNING, 2, 3), (WORK, 5, 6))
        self.assertGreater(liker, 90, liker)
        self.assertTrue(35 <= disliker <= 78, disliker)

    def test_catch_up_changes_only_the_heathens_own_skills(self):
        camp = Camp()
        camp.put32(MEDICINE, 3)
        r = camp.villager(3, role=4, skills=(0, 0, 0, 0, 0, 34.0), likes=(LEARNING, WORK, 3))
        camp.put32(r + PROCESSED, camp.i32(r, AGE) - 10)
        before = camp.snapshot([(r, STRIDE)])
        food, tech, cured = camp.read(FOOD, 4), camp.read(MEDICINE - 4, 24), camp.read(PEOPLE_CURED, 4)
        for _ in range(10):
            camp.unit(r)
            camp.write(r + SICK, b"\x00")
        self.assertGreater(camp.skill(r, DEVOTION), 34.0)
        self.assertEqual(camp.snapshot([(r, STRIDE)]), before)
        self.assertEqual((camp.read(FOOD, 4), camp.read(MEDICINE - 4, 24), camp.read(PEOPLE_CURED, 4)),
                         (food, tech, cured))
        self.assertEqual(camp.started, [], "no step queued")


@unittest.skipIf(_skip(), _skip() or "")
class Labels(_Base):
    """Rule D (the owner, 2026-12-04: "heathens doig jobs should preferably have the same labels as villagers doing
    the jobs."): each look shows the believers' own stock text for that action from the start; the game's text
    step (type 6, 0x474270) right after the walk repeats it, and the walk back says "Going back to the camp" (the
    patcher's own: the believers have no text for it)."""

    def _camp(self) -> Camp:
        camp = Camp(options=FREE)
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        camp.build(4, 23, 0x11)
        camp.build(3, 22, 0x10)
        camp.stamp(0x22, 6)
        camp.teacher = 1
        return camp

    def _check(self, text: str, steps: list) -> None:
        self.assertIn(text, THEN, text)
        self.assertEqual(said(steps), THEN[text], text)
        types = [s[0] for s in steps]
        first_walk = types.index(4)
        self.assertEqual(types[first_walk + 1], TEXT_STEP, f"{text}: the 'there' text right after the walk")
        last = len(types) - 1 - types[::-1].index(TEXT_STEP)
        if THEN[text][-1] == BACK:
            self.assertEqual(types[last + 1], 4, f"{text}: the way-back text right before the walk back")
        if text in HARVESTS:
            self.assertEqual(types[last - 1], 4, f"{text}: dropping off right after the walk to the encampment")
            self.assertEqual(types[last - 2], TEXT_STEP, f"{text}: bringing it home right before that walk")
            self.assertEqual(types[-1], 0x13, f"{text}: the drop step last")

    def test_every_adult_look_says_where_and_what(self):
        camp = self._camp()
        r = camp.villager(3, age=600)
        # (unreachable here: the Pain and Hungry Totems' actions -- their puzzles are unsolved -- and a pool party,
        # which needs four other Heathens in the pools)
        # (the totems' own actions are checked in OwnerRules1205 and TotemsAndPuzzleReplacements1206)
        wanted = set(THEN) - {TEXT_NURSERY, TEXT_SICK, TEXT_POOL_PARTY} - TOTEM_TEXTS
        for text, steps in self.picks(camp, r, 3000, untrained=True):
            if text == "" or text in TOTEM_TEXTS | {TEXT_MEDICINE, TEXT_EXERCISE}:
                continue                                      # a chat with nobody free: the stock AI; medicine and
                                                              # exercise are BelieversSpots'
            self._check(text, steps)
            wanted.discard(text)
            if not wanted:
                break
        self.assertEqual(wanted, set())

    def test_the_childs_nursery_play_and_the_sick_look(self):
        camp = self._camp()
        child = camp.villager(3, age=200)
        text, steps = self.picks(camp, child, 200, want=TEXT_NURSERY)[-1]
        self.assertEqual(text, TEXT_NURSERY)
        self._check(text, steps)
        sick = camp.villager(4)
        camp.write(sick + SICK, b"\x01")
        (text, steps), = self.picks(camp, sick, 1, advance=False)
        self.assertEqual(text, TEXT_SICK)
        self._check(text, steps)

    def test_the_doctor_shows_the_believers_healing_text_whatever_the_name(self):
        for name in (b"Kalahuna Moonwhisperers", b"Kalahuna Moonwhisperer X"):
            with self.subTest(name=name):
                camp = Camp()
                patient = camp.villager(5)
                camp.write(patient + NAME, name + b"\0")
                camp.write(patient + SICK, b"\x01")
                doctor = camp.villager(6, role=4, skills=(0, 0, 50, 0, 0, 0))
                camp.unit(patient)
                self.assertEqual(camp.cstring(doctor + DOING), TEXT_HEALING, "Healing someone (0x45D068)")
                self.assertEqual(camp.cstring(patient + DOING), TEXT_WAITING, "Waiting for someone (0x45CFD0)")

    def test_every_label_fits_like_the_games_own(self):
        import re
        text = SOURCE.read_text(encoding="utf-8")
        labels = re.findall(r'vvfp_trf?\("vvfp\.heathen_life/[^"]+", "([^"]+)"', text)
        # (with Guardians of Isola Rewrite the walk to the mud hut keeps PR #925's "their village" words)
        # (the owner, 2026-12-12: the Chief's "Gathering the tribe")
        # (the owner, 2026-12-05: "they can say Practicing X instead of X (heathens)": the camp practice; "with" and
        # "to" join a two-person action to the partner's name)
        self.assertEqual(sorted(labels), ["Gathering the tribe", "Going back to the camp",
                                          "Going to the heart of their village", "Learning",
                                          "Looking at the love shack", "Looking at the unfinished statue",
                                          "Mourning", "Practicing Building", "Practicing Farming",
                                          "Practicing Healing", "Practicing Parenting",
                                          "Resting at their family's place", "Time with the family", "from",
                                          "to", "with"],
                         "only where the believers have no text")
        for english in labels:
            shown = english.replace("%s", "")
            self.assertLessEqual(len(shown), LONGEST_STOCK_DETAILS, english)
            self.assertNotIn("Waiting for someone", english)
            self.assertNotRegex(english, r"Practising", "American spelling")
        self.assertIn("#define LABEL_LONGEST 37", text)
        self.assertIn("R_DOING_CAP", text)


class StockLabels(unittest.TestCase):
    """Rule D: every label the believers have is their own stock text by id; the patcher's translation rows keep only
    the three labels the believers have no text for."""

    def test_the_stock_ids(self):
        import re
        text = SOURCE.read_text(encoding="utf-8")
        body = text[text.index("static int stock_id(int which) {"):text.index("static const char *label(int which) {")]
        ids = {int(x, 16) for x in re.findall(r"return (0x[0-9A-F]+);", body)}
        self.assertEqual(ids, {0x157, 0xDE, 0x4B7, 0x214, 0x192, 0x194, 0x232, 0x233, 0x106, 0x18A, 0x189, 0x16E,
                               0x163, 0x145, 0x4C4, 0x35, 0x1B9, 0x34D, 0x4DF, 0x4C1, 0x4CE, 0x4CF, 0x4BB, 0x20F,
                               0x211, 0x212, 0x160, 0x4BD, 0x341, 0x193, 0x18E, 0x18F, 0x324, 0x327, 0x18B})
        self.assertFalse(ids & {0x331, 0x332, 0x333}, "no guard duty is ever this companion's (the owner, 12-06)")
        self.assertNotIn(0x138, ids, "the bare skill words are the patcher's 'Practicing <skill>' now")
        self.assertIn("{ 0x151, 0x152, 0x153, 0x154, 0x155, 0x156, 0x18E }", text, "the talk's seven (0x4598A0)")

    def test_the_translation_rows(self):
        import json
        rows = json.loads((ROOT / "data/translations/patcher_strings.json").read_text(encoding="utf-8"))["strings"]
        stems = sorted(r["stem"].rsplit(".", 1)[1] for r in rows
                       if r.get("stem", "").startswith("vvfp.heathen_life/vvfp_heathen_life.label."))
        # camp_heart_go: the walk to the mud hut with Guardians of Isola Rewrite ("their village", PR #925)
        self.assertEqual(stems, ["back", "camp_heart_go", "family", "from", "gather", "learn", "love_look_at",
                                 "mourn", "practice_building", "practice_farming", "practice_healing",
                                 "practice_parenting", "rest", "statue_look", "to", "with"])


AWAY_FIRST = ({TEXT_NONI, TEXT_CROPS, TEXT_FISH, TEXT_POOLS, TEXT_STATUE, TEXT_LAB, TEXT_SWIM} | DOORS
              | set(LEISURE_THEN) | FIND_GOING)
ENCOUNTER, NEAR_TEST, ORANGE_TEST, BEHAVIOUR_START = 0x46E2E0, 0x476260, 0x4661F0, 0x452BD0
ORANGE, RED, FAITH, CARRY, SELF = 0x1CED, 0x1CEE, 0x1CF0, 0x1D0C, 0x1B88
HE_LIFE_HELD = 0x200
JOB_OF_TEXT = {TEXT_NONI: "farming", TEXT_CROPS: "farming", TEXT_FISH: "farming", TEXT_LAB: "research",
               TEXT_STATUE: "devotion", PRACTICE[FARMING]: "farming", PRACTICE[PARENTING]: "parenting",
               PRACTICE[HEALING]: "healing", PRACTICE[BUILDING]: "building", "T4B7": "healing", "T214": "building",
               TEXT_HUT: "building", TEXT_FIX_MUD_HUT: "building", TEXT_FIX_TOTEM: "building"}
TEXT_MEDICINE, TEXT_EXERCISE = "T4B7", "T214"               # Studying medicine, Doing exercise
MEDICINE_AREA, EXERCISE_LAPS = 0x24, (0x82, 0x27, 0x73, 0x83, 0x45, 0x73)
NEVER_AREAS = (0x05, 0x38, 0x7B)                       # the granary / food bin, the Mausoleum and its honoring spot


@unittest.skipIf(_skip(), _skip() or "")
class BelieversSpots(_Base):
    """The owner, 2026-12-04: "heathens can go to typical spots to practice their skills."  Healing: the believers'
    "Studying medicine" (0x4552A0) once the Pain Totem (11) is solved, areas 0x24 and 0x25; Building: their "Doing
    exercise" laps (0x456E50).  Look-only: no carry, no drop, no skill-check or payoff step."""

    def _seen(self, camp: Camp, skills: tuple, count: int = 120) -> dict[str, list]:
        r = camp.villager(3, skills=skills)
        seen: dict[str, list] = {}
        for text, steps in self.picks(camp, r, count):
            seen.setdefault(text, steps)
        return seen

    def _look_only(self, steps: list) -> None:
        types = [s[0] for s in steps]
        for kind in (SKILL_CHECK_STEP, PAYOFF_STEP, 0x12, 0x13):   # the carry (0x474D80) and drop (0x474DE0) too
            self.assertNotIn(kind, types)

    def _nowhere_forbidden(self, steps: list) -> None:
        for _, x, y in self.walks(steps):
            for area in NEVER_AREAS:
                if area in self.areas:
                    self.assertFalse(_inside(self.areas[area], x, y), hex(area))

    def test_a_healer_studies_medicine_once_the_pain_totem_is_solved(self):
        camp = Camp(options=FREE)
        self.assertNotIn(TEXT_MEDICINE, self._seen(camp, (0, 0, 80.0, 0, 0, 0)), "not before the Pain Totem")
        camp = Camp(options=FREE)
        camp.solve(PAIN_TOTEM)
        seen = self._seen(camp, (0, 0, 80.0, 0, 0, 0))
        self.assertIn(TEXT_MEDICINE, seen)
        steps = seen[TEXT_MEDICINE]
        walks = self.walks(steps)
        self.assertTrue(_inside(self.areas[MEDICINE_AREA], walks[0][1], walks[0][2]), "to area 0x24 first")
        for _, x, y in walks[1:-1]:
            self.assertTrue(_inside(self.areas[MEDICINE_AREA], x, y) or _inside(self.areas[HOSPITAL], x, y))
        self.assertTrue(_inside(self.areas[CAMP], walks[-1][1], walks[-1][2]), "then back to the camp")
        self.assertEqual(said(steps)[0], TEXT_MEDICINE)
        self._look_only(steps)
        self._nowhere_forbidden(steps)

    def test_a_builder_does_the_believers_exercise_laps(self):
        camp = Camp(options=FREE)
        seen = self._seen(camp, (0, 0, 0, 0, 80.0, 0))
        self.assertIn(TEXT_EXERCISE, seen)
        steps = seen[TEXT_EXERCISE]
        walks = self.walks(steps)
        for (_, x, y), area in zip(walks, EXERCISE_LAPS):
            self.assertTrue(_inside(self.areas[area], x, y), hex(area))
        self.assertEqual([w[0] for w in walks[:6]], [0x12C] * 6, "the script's distance")
        self.assertEqual(said(steps)[0], TEXT_EXERCISE)
        self._look_only(steps)
        self._nowhere_forbidden(steps)

    def test_a_believer_in_any_area_of_the_route_does_not_keep_it(self):
        """The owner (2026-12-05): Heathens use spots even when believers are there, "same for jobs and any other
        action" -- a believer standing in any area a route goes to (the hospital as well as 0x24 for medicine, each
        of the exercise laps) no longer keeps the Heathen from that outing."""
        cases = [(TEXT_MEDICINE, (0, 0, 80.0, 0, 0, 0), area) for area in (MEDICINE_AREA, HOSPITAL)]
        cases += [(TEXT_EXERCISE, (0, 0, 0, 0, 80.0, 0), area) for area in sorted(set(EXERCISE_LAPS))]
        for text, skills, area in cases:
            with self.subTest(look=text, area=hex(area)):
                camp = Camp(options=FREE)
                camp.solve(PAIN_TOTEM)
                believer = camp.villager(1, heathen=False)
                box = self.areas[area]
                camp.positions[believer] = ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2)
                self.assertIn(text, self._seen(camp, skills))

    def test_a_spot_practises_its_skill(self):
        camp = Camp(options=FREE)
        camp.solve(PAIN_TOTEM)
        r = camp.villager(3, skills=(0, 0, 30.0, 0, 0, 0))
        for _ in range(200):
            (text, _), = self.picks(camp, r, 1)
            if text == TEXT_MEDICINE:
                break
        self.assertEqual(text, TEXT_MEDICINE)
        before = camp.skill(r, HEALING)
        camp.unit(r)
        self.assertGreaterEqual(camp.skill(r, HEALING), before, "practised at the next unit (pass or fail)")

    def test_parenting_stays_at_the_camp_and_no_adult_goes_to_the_nursery(self):
        camp = Camp(options=FREE)
        for puzzle in OPEN_ALL + (PAIN_TOTEM,):
            camp.solve(puzzle)
        seen = self._seen(camp, (0, 80.0, 0, 0, 0, 0))
        self.assertNotIn(TEXT_NURSERY, seen)
        if PRACTICE[PARENTING] in seen:
            walks = self.walks(seen[PRACTICE[PARENTING]])
            self.assertTrue(all(_inside(self.areas[CAMP], x, y) for _, x, y in walks))


@unittest.skipIf(_skip(), _skip() or "")
class PuzzleHeathensVanilla(_Base):
    """The owner, 2026-12-04: "Hey. Puzzle heathens = vanilla game. Don't alter their puzzles or curing behavior".
    The stock life tick's Heathen skip clears every Heathen's sick byte (0x472CC0..0x472CD2), so a puzzle Heathen
    (roles 12..17) is never kept sick, never healed or cured by a Heathen healer, never practises, never holds a
    job, and no puzzle's progress moves."""

    def test_a_puzzle_heathens_sickness_is_left_to_the_stock_skip_and_no_healer_comes(self):
        for role in range(12, 18):
            with self.subTest(role=role):
                camp = Camp(options=FREE)
                r = camp.villager(3, role=role, health=100, skills=(0, 0, 50, 0, 0, 0))
                healer = camp.villager(6, role=4, skills=(0, 0, 100, 0, 0, 0))
                camp.write(r + SICK, b"\x01")
                for _ in range(40):
                    answer = camp.unit(r)
                    self.assertEqual(answer & KEEP_SICK, 0, "the stock skip clears it, as in the stock game")
                    self.assertEqual(camp.i32(r, HEALTH), 100, "no sick health loss")
                self.assertEqual(camp.steps(healer), [], "no Heathen healer is sent")

    def test_puzzle_heathens_never_practise_hold_a_job_or_move_a_puzzle(self):
        # (every puzzle Heathen's own puzzle unsolved: the Farmer's, role 16, is the Hydroponic Farm (5), and once
        # it is solved he lives the ordinary Heathen Life -- OwnerRules1205)
        camp = Camp(options=FREE)
        for puzzle in OPEN_ALL:
            if puzzle != 5:
                camp.solve(puzzle)
        camp.put32(MEDICINE, 3)
        puzzles = [camp.villager(3 + k, age=500, role=12 + k, skills=(30.0, 30.0, 30.0, 30.0, 30.0, 30.0),
                                 likes=(LEARNING, 2, 3)) for k in range(6)]
        tribe = [camp.villager(10 + i, age=400 + i) for i in range(8)]
        progress = camp.read(PUZZLE_PROGRESS, 8 * 32)
        before = [camp.read(p + SKILLS, 24) for p in puzzles]
        for _ in range(300):
            for p in puzzles:
                camp.unit(p)
            for r in tribe:
                camp.unit(r)
                camp.write(r + SICK, b"\x00")
        self.assertEqual([camp.read(p + SKILLS, 24) for p in puzzles], before, "no practice")
        self.assertEqual(camp.read(PUZZLE_PROGRESS, 8 * 32), progress, "no puzzle moved")
        for p in puzzles:
            self.assertFalse(camp.sick(p), "never sick by the new onset")


@unittest.skipIf(_skip(), _skip() or "")
class EvenJobs(_Base):
    """The owner, 2026-12-04: "for the heathen trive, besides the masters and chief there should be a roughly equal
    amount of all jobs".  Each show action picks or keeps a job by weight (the highest skill 3x, the job held 2x, a
    job under its even share up to 4x, one at or over it a quarter), so it stays a likelihood."""

    def _jobs(self, texts: list[str]) -> dict[str, int]:
        out: dict[str, int] = {}
        for text in texts:
            if text in JOB_OF_TEXT:
                out[JOB_OF_TEXT[text]] = out.get(JOB_OF_TEXT[text], 0) + 1
        return out

    def test_a_tribe_of_farmers_spreads_over_every_job_and_a_master_keeps_his_skill(self):
        camp = Camp(options=FREE)
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        tribe = [camp.villager(i, age=400 + i, skills=(80.0, 0, 0, 0, 0, 0)) for i in range(3, 15)]
        master = camp.villager(15, age=500, skills=(90.0, 0, 0, 0, 0, 0))   # a Master for show (HE_LIFE_HELD)
        chief = camp.villager(16, age=600, role=13)
        seen, master_seen = [], []
        for rnd in range(16):
            for r in tribe:
                (text, _), = self.picks(camp, r, 1)
                if rnd >= 6:
                    seen.append(text)
            camp.unit(master, HE_LIFE_UNIT | HE_LIFE_ROW | HE_LIFE_HELD)
            camp.write(master + SICK, b"\x00")
            (text, _), = self.picks(camp, master, 1, advance=False)
            master_seen.append(text)
        jobs = self._jobs(seen)
        total = sum(jobs.values())
        self.assertGreater(total, 40, seen)
        for job in ("farming", "research", "devotion", "parenting", "healing", "building"):
            self.assertGreaterEqual(100 * jobs.get(job, 0) // total, 6, (job, jobs))
        self.assertLessEqual(100 * jobs.get("farming", 0) // total, 40, jobs)
        held = self._jobs(master_seen)
        self.assertGreaterEqual(held.get("farming", 0), max(held.values()), ("the Master keeps his skill", held))
        camp.pick(chief)
        self.assertEqual(camp.steps(chief), [], "the Chief keeps the stock AI")

    def test_without_the_lab_research_is_no_job(self):
        camp = Camp(options=FREE)
        for puzzle in (2, 5, 10, 12, 14):                   # every place but the Knowing Totem's lab
            camp.solve(puzzle)
        tribe = [camp.villager(i, age=400 + i, skills=(0, 0, 0, 80.0, 0, 0)) for i in range(3, 9)]
        seen = []
        for _ in range(10):
            for r in tribe:
                seen.extend(t for t, _ in self.picks(camp, r, 1))
        jobs = self._jobs(seen)
        self.assertNotIn(TEXT_LAB, seen, "the lab is not restored")
        self.assertGreaterEqual(len(jobs), 3, ("research is not open: they spread over the others", jobs))


@unittest.skipIf(_skip(), _skip() or "")
class Pace(_Base):
    """The owner (2026-11-28): "heathens shouldn't all en-masse do a single action or stay in the encampment all the
    time. just occasional walking and doing stuff per heathen"; the believers stay primary; Quiet / Normal / Lively."""

    def _tribe(self, options: str, size: int) -> tuple[Camp, list[int]]:
        camp = Camp(options=options)
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        records = [camp.villager(i, age=400 + i) for i in range(size)]
        for r in records:
            for _ in range(40):                            # every one past its cool-down
                camp.unit(r)
            camp.write(r + SICK, b"\x00")
        return camp, records

    def test_a_tribe_of_fifty_never_goes_out_en_masse(self):
        # away_cap: the share out plus ten points of the tribe, rounded up; same_cap a quarter of it
        for busy, away_cap, same_cap in (("1", 13, 4), ("2", 18, 5), ("3", 23, 6)):
            with self.subTest(busyness=busy):
                camp, records = self._tribe(f"show_percent=100\nbusyness={busy}\n", 50)
                texts = [self.picks(camp, r, 1, advance=False)[0][0] for r in records]
                out = [t for t in texts if t in AWAY_FIRST]
                self.assertLessEqual(len(out), away_cap, out)
                self.assertGreater(len(out), 0)
                for text in set(out):
                    self.assertLessEqual(texts.count(text), same_cap, text)
                self.assertGreater(len(texts) - len(out), 25, "most of the camp stays at the camp")

    def test_about_a_quarter_of_each_heathens_time_is_spent_out(self):
        # the owner, 2026-12-04: "75% of the time is spent at their camp, 25% they are out doing things", "even
        # once the totems are torn down and puzzles solved" (every place open here); Quiet 15, Lively 35
        for busy, low, high in (("1", 8, 24), ("2", 17, 34), ("3", 26, 45)):
            with self.subTest(busyness=busy):
                camp = Camp(options=f"show_percent=100\nbusyness={busy}\naway_max=64\nsame_action_max=64\n")
                for puzzle in OPEN_ALL:
                    camp.solve(puzzle)
                r = camp.villager(3)
                texts = [t for t, _ in self.picks(camp, r, 240)]
                share = 100 * sum(t in AWAY_FIRST for t in texts) // len(texts)
                self.assertTrue(low <= share <= high, (busy, share))

    def test_a_long_outing_counts_in_full(self):
        # Codex (#914): an outing longer than one gap's limit (60 s) is counted in full, by the life tick's passes
        # (VvfpHeathenLifeUnit, idle ones included), not cut to 60 s at the next pick.  Ten minutes away put the
        # Heathen far over a quarter, so the next 20 picks (400 s) are all at the camp; counted as 60 s, they would
        # go out again within about a dozen.
        camp = Camp(options="show_percent=100\naway_max=64\nsame_action_max=64\n")
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        r = camp.villager(3)
        text = ""
        for _ in range(200):
            (text, _), = self.picks(camp, r, 1)
            if text in AWAY_FIRST:
                break
        self.assertIn(text, AWAY_FIRST)
        for _ in range(60):                                 # ten minutes out, a life-tick pass every 10 s
            camp.clock += 10000
            camp.unit(r, HE_LIFE_IDLE | HE_LIFE_ROW)
        texts = [t for t, _ in self.picks(camp, r, 20)]
        # (the totems' own actions keep their own rate whatever the time out says: THE TOTEMS' OWN ACTIONS GO ON)
        self.assertFalse(set(texts) & (AWAY_FIRST - TOTEM_TEXTS), texts)

    def test_paused_time_is_never_counted(self):
        # The game's pause adds 999 to the speed at game +0x17D7C (0x41B562..0x41B57E); the time routine 0x425E30
        # freezes the clock from it but still calls the life tick (0x4260EB), so its passes then count nothing.
        # The same ten minutes as above, paused: the Heathen goes out again within the next 20 picks.
        camp = Camp(options="show_percent=100\naway_max=64\nsame_action_max=64\n")
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        r = camp.villager(3)
        text = ""
        for _ in range(200):
            (text, _), = self.picks(camp, r, 1)
            if text in AWAY_FIRST:
                break
        self.assertIn(text, AWAY_FIRST)
        camp.put32(GAME_OBJECT + SPEED, 999 + 6)            # paused at speed 6
        for _ in range(60):
            camp.clock += 10000
            camp.unit(r, HE_LIFE_IDLE | HE_LIFE_ROW)
        camp.put32(GAME_OBJECT + SPEED, 6)                  # unpaused
        texts = [t for t, _ in self.picks(camp, r, 20)]
        self.assertTrue(set(texts) & AWAY_FIRST, texts)

    def test_each_heathen_waits_its_cool_down_between_outings(self):
        camp = Camp(options="show_percent=100\nouting_cooldown=5\nout_percent=100\n")
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        r = camp.villager(3)
        for _ in range(6):
            camp.unit(r)
        outings, units = [], 0
        for k in range(120):
            if k % 3 == 0:
                camp.unit(r)
                camp.write(r + SICK, b"\x00")
                units += 1
            (text, _), = self.picks(camp, r, 1, advance=False)
            if text in AWAY_FIRST:
                outings.append(units)
        self.assertGreater(len(outings), 3)
        gaps = [b - a for a, b in itertools.pairwise(outings)]
        self.assertTrue(all(gap >= 5 for gap in gaps), gaps)   # 5 units between outings
        self.assertIn(5, gaps, "and out again once the cool-down has passed")

    def test_a_heathen_at_the_camp_goes_out_once_their_time_comes(self):
        camp = Camp(options="show_percent=1\n")
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        r = camp.villager(3)
        texts = [t for t, _ in self.picks(camp, r, 60)]
        self.assertTrue(set(texts) & AWAY_FIRST, "out on their own time, whatever show_percent says")

    def test_a_place_a_believer_stands_in_is_shared(self):
        """The owner (2026-12-05): Heathens use spots even when believers are there; the believer is never
        stopped."""
        camp = Camp(options=FREE)
        camp.solve(4)                                       # the lab opens with the Knowing Totem (rule 4)
        r = camp.villager(3)
        box = self.areas[LAB]
        believer = camp.villager(4, heathen=False)
        camp.positions[believer] = (box[0] + 8, box[1] + 8)
        texts = {t for t, _ in self.picks(camp, r, 400, want=TEXT_LAB)}
        self.assertIn(TEXT_LAB, texts)
        self.assertNotIn(believer, camp.stopped)


@unittest.skipIf(_skip(), _skip() or "")
class Chats(_Base):
    def test_a_heathen_never_talks_to_a_believer(self):
        """The owner, 2026-12-05: "unconverted heathens should only interact with other heathens, like chatting
        telling jokes or stories. (just those types of actions)": an idle believer (and a believer child) is never
        stopped, posed or named; with no other Heathen free there is no talk."""
        camp = Camp(options=FREE)
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        r = camp.villager(3, skills=(0, 80.0, 0, 0, 0, 0))
        b = camp.villager(4, heathen=False)
        kid = camp.villager(5, heathen=False, age=200)
        for who in (b, kid):
            camp.put32(who + BEHAVIOUR, 0x9C)
            camp.put32(who + CARRY, 0xFFFFFFFF)
            camp.put32(who + FAITH, 55)
            camp.positions[who] = (6000, 6000)
            camp.write(who + DOING, b"Relaxing\0")
        before = camp.snapshot([(r, STRIDE)])
        texts = [t for t, _ in self.picks(camp, r, 600)]
        self.assertFalse([t for t in texts if t.split(" ")[0] in TALK_TEXTS | {TEXT_EMBRACE}], "no talk, story or embrace")
        for who in (b, kid):
            self.assertNotIn(who, camp.stopped)
            self.assertEqual(camp.cstring(who + DOING), "Relaxing")
        self.assertEqual(camp.snapshot([(r, STRIDE)]), before, "nothing of the believers' changed")

    def test_a_converted_former_heathen_is_a_believer_in_every_way(self):
        """The owner, 2026-12-06: "'heathens' means people in the heathen tribe and NOT converted ones."  Only the
        record's current tribe (+0x1CEC, the picker's own faction test 0x46F0BA) counts, never a Heathen role, mask
        or name it kept: a converted villager is never given a Heathen look, never a Heathen's partner."""
        camp = Camp(options=FREE)
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        r = camp.villager(3, skills=(0, 80.0, 0, 0, 0, 0))
        convert = camp.villager(4, heathen=False, role=5, sex=1)     # a former camp Heathen, her old role kept
        camp.write(convert + ORANGE, b"\x01")                        # and her old mask byte
        camp.put32(convert + BEHAVIOUR, 0x9C)
        camp.write(convert + DOING, b"Relaxing\0")
        texts = [t for t, _ in self.picks(camp, r, 400)]
        self.assertFalse([t for t in texts if talk(t)], "no talk with the convert")
        self.assertNotIn(convert, camp.stopped)
        self.assertEqual(camp.cstring(convert + DOING), "Relaxing")

    def test_a_believer_at_work_carrying_or_held_is_never_asked(self):
        camp = Camp(options=FREE)
        r = camp.villager(3)
        busy = [camp.villager(4 + k, heathen=False) for k in range(3)]
        camp.put32(busy[0] + BEHAVIOUR, 0x6C)              # harvesting noni
        camp.put32(busy[0] + CARRY, 0xFFFFFFFF)
        camp.put32(busy[1] + BEHAVIOUR, 0x13)
        camp.put32(busy[1] + CARRY, 0x38)                  # carrying a fish
        camp.put32(busy[2] + BEHAVIOUR, 0x13)
        camp.put32(busy[2] + CARRY, 0xFFFFFFFF)
        camp.write(busy[2] + HELD, b"\x01")                # the player holds them
        for b in busy:
            camp.positions[b] = (6000, 6000)
        self.picks(camp, r, 400)
        for b in busy:
            self.assertNotIn(b, camp.stopped)

    def test_two_heathens_chat_at_the_encampment(self):
        camp = Camp(options=FREE)
        r = camp.villager(3)
        other = camp.villager(4)
        camp.put32(other + BEHAVIOUR, 0x9C)                # the camp wander
        for text, steps in self.picks(camp, r, 600):
            if talk(text):
                break
        else:
            self.fail("no chat")
        self.assertEqual(talk(text)[1], "V4", "the label names the partner")
        self.assertIn(other, camp.stopped, "the partner stops to listen")
        self.assertEqual([s[1] for s in camp.steps(other) if s[0] == 3], [0x10], "the listening pose (animation 0x10)")

    def test_a_long_name_is_cut_to_fit_and_the_action_words_stay_whole(self):
        """The label is the believers' text, the joining word and the name, at most 37 bytes (the longest Details
        text the game writes itself); only the name is ever cut, and with no room for a letter of it the action words
        stand alone."""
        for words, name, want in (
                ("Chatting", "Kalahuna Moonwhisperer X", "Chatting with Kalahuna Moonwhisperer X"[:37]),
                ("Chatting", "Ana", "Chatting with Ana"),
                ("A very long stock text, 36 bytes ok", "Ana", "A very long stock text, 36 bytes ok")):
            with self.subTest(words=words, name=name):
                camp = Camp(options=FREE)
                r = camp.villager(3)
                other = camp.villager(4)
                camp.write(other + NAME, name.encode() + b"\0")
                camp.put32(other + BEHAVIOUR, 0x9C)
                text_of, spot = camp._text, camp.alloc(0x40)

                def text(p, words=words, text_of=text_of, spot=spot):
                    if p.arg(0) in (0x151, 0x153):
                        p.write(spot, words.encode() + b"\0")
                        return spot, 4
                    return text_of(p)
                camp.stub(TEXT, text)
                for shown, _ in self.picks(camp, r, 800):
                    if shown.startswith(words):
                        break
                else:
                    self.fail("no Chatting or Arguing")
                self.assertEqual(shown, want)
                self.assertLessEqual(len(shown), LONGEST_STOCK_DETAILS)

    def test_the_talk_is_one_of_the_believers_seven_texts(self):
        """0x4598A0: rand(7) picks Chatting, Telling a joke, Arguing, Complaining, Praising, Teaching or Telling a
        story, 1 in 7 each."""
        camp = Camp(options=FREE)
        r = camp.villager(3)
        # A partner listens until the game's picker next runs for them (their queue's end); these partners are never
        # picked here, so each listens once: forty of them, enough for the seven texts.
        for k in range(40):
            camp.put32(camp.villager(4 + k) + BEHAVIOUR, 0x9C)
        seen = set()
        for text, _ in self.picks(camp, r, 3000):
            if talk(text):
                seen.add(talk(text)[0])
            if seen == TALK_TEXTS:
                break
        self.assertEqual(seen, TALK_TEXTS)


@unittest.skipIf(_skip(), _skip() or "")
class Masks(_Base):
    """The owner (2026-11-27): "orange ones can still chase believers. red ones can still repel believers too."  The
    chase and the fright are the game's own encounter 0x46E2E0, started by nearness, whatever the Heathen is doing."""

    def _encounter(self, camp: Camp, heathen_record: int, believer: int) -> int:
        started: list[tuple[int, int]] = []
        camp.stub(NEAR_TEST, lambda p: (0, 0))
        camp.stub(ORANGE_TEST, lambda p: (0, 0))
        camp.stub(BEHAVIOUR_START, lambda p: (started.append((p.arg(0), p.arg(1))) or 0, 0xC))
        for r in (heathen_record, believer):
            camp.put32(r + SELF, r)
        esp = STACK_TOP - 0x3000
        camp.put32(esp, RETURN)
        camp.put32(esp + 4, believer)
        camp.set_reg("esp", esp)
        camp.set_reg("ecx", heathen_record)
        camp.run(ENCOUNTER, RETURN)
        return camp.reg("eax") & 0xFF

    def test_a_show_action_never_stops_a_chase_or_a_fright(self):
        for mask, heathen_behaviour, believer_behaviour in ((ORANGE, 0x14, 0x15), (RED, None, 0x16)):
            with self.subTest(mask=hex(mask)):
                camp = Camp(options=FREE)
                h = camp.villager(3)
                camp.write(h + mask, b"\x01")
                b = camp.villager(4, heathen=False)
                (text, _), = [x for x in self.picks(camp, h, 50) if x[0]][:1] or [("", [])]
                self.assertNotEqual(text, "", "the Heathen is on a show action")
                self.assertEqual(camp.u32(h + BEHAVIOUR), 0x9C)
                self.assertEqual(self._encounter(camp, h, b), 1, "the game's own encounter still starts")
                self.assertEqual(camp.u32(b + BEHAVIOUR), believer_behaviour)
                if heathen_behaviour is not None:
                    self.assertEqual(camp.u32(h + BEHAVIOUR), heathen_behaviour)

    def test_a_chasing_heathen_is_never_stopped_for_sickness_a_doctor_or_a_chat(self):
        camp = Camp(options=FREE)
        chaser = camp.villager(5, skills=(0, 0, 100, 0, 0, 0))
        camp.put32(chaser + BEHAVIOUR, 0x14)
        patient = camp.villager(6)
        camp.write(patient + SICK, b"\x01")
        camp.unit(patient)
        self.assertNotIn(chaser, camp.stopped, "never the doctor while chasing")
        talker = camp.villager(7)
        self.picks(camp, talker, 300)
        self.assertNotIn(chaser, camp.stopped, "never a chat partner while chasing")
        camp.put32(MEDICINE, 1)
        camp.write(chaser + SICK, b"\x00")
        for _ in range(3000):
            camp.unit(chaser)
            if camp.sick(chaser):
                break
        self.assertTrue(camp.sick(chaser))
        self.assertNotIn(chaser, camp.stopped, "sick, but the chase goes on")
        self.assertEqual(camp.u32(chaser + BEHAVIOUR), 0x14)


@unittest.skipIf(_skip(), _skip() or "")
class Finds(_Base):
    def test_a_childs_find_is_only_a_picture(self):
        camp = Camp(options=FREE)
        child = camp.villager(3, age=200)
        seen = set()
        for _ in range(400):
            camp.unit(child)
            camp.write(child + SICK, b"\x00")
            before = camp.snapshot([(child, STRIDE)])
            (text, steps), = self.picks(camp, child, 1, advance=False)
            self.assertEqual(camp.snapshot([(child, STRIDE)]), before, "nothing of the believers' changes")
            if text not in FIND_GOING or said(steps) == [BACK]:
                continue                                      # (a find with nothing found: Finds1206)
            first, carry_text, drop_text = said(steps)
            self.assertIn(first, FINDS)
            carry_label, drop_label, items = FINDS[first]
            self.assertEqual((carry_text, drop_text), (carry_label, drop_label))
            carried = [s[1] for s in steps if s[0] == 0x12]
            self.assertEqual(len(carried), 1)
            self.assertIn(carried[0], items)
            types = [s[0] for s in steps]
            # Never the game's drop step (0x13): with "Collectibles Stay Collected" its release listener credits an
            # item anywhere (Codex, PR #899).  The set-down is a pose; the carry is cleared by a plain write.
            self.assertNotIn(0x13, types, "never the game's drop step")
            walks = self.walks(steps)
            self.assertTrue(_inside(self.areas[CAMP], walks[-1][1], walks[-1][2]), "at the encampment")
            self.assertFalse(any(_inside(self.areas[a], walks[-1][1], walks[-1][2]) for a in (5, 0x0D, 0x36)),
                             "never where the drop handler counts it")
            self.assertNotIn(SKILL_CHECK_STEP, types)
            self.assertNotIn(PAYOFF_STEP, types)
            seen.add(first)
            # Cut short: the picture is taken away by a plain write, never a drop.
            camp.put32(child + CARRY, carried[0])
            self.picks(camp, child, 1)
            self.assertEqual(camp.i32(child, CARRY), -1)
            if seen == set(FINDS):
                break
        self.assertEqual(seen, set(FINDS))

    # The carry setter 0x466420 (thiscall on the record, (item, -1 none)) asks the pick-up listeners 0x413750 before
    # it stores an item (vf0 0x413DC0 takes the nearest real item of that kind off the map) and hands a released
    # item to the release listeners 0x4137C0 (vf1 0x4146B0 credits it; anywhere with "Collectibles Stay Collected").
    # The game's stop 0x473440 releases whatever is carried (0x473556: 0x466420(-1)).
    CARRY_SET, LISTEN_PICKUP, LISTEN_RELEASE = 0x466420, 0x413750, 0x4137C0
    SITE_PICKUP, SITE_RELEASE = 0x466434, 0x466464

    def _real_carry(self, camp: Camp) -> dict[str, list]:
        """The game's own stop and carry setter run (the stop's map test 0x4781E0 and its emotion reset 0x465DD0
        stood in for); the two listener dispatches counted (each answers as an empty registry would)."""
        heard: dict[str, list] = {"pickup": [], "release": []}
        del camp.stubs[STOP]
        camp.stub(0x4781E0, lambda p: (0, 0xC))
        camp.stub(0x465DD0, lambda p: (0, 0))
        camp.stub(self.LISTEN_PICKUP, lambda p: (heard["pickup"].append((p.arg(0), p.arg(1))) or 1, 8))
        camp.stub(self.LISTEN_RELEASE, lambda p: (heard["release"].append((p.arg(0), p.arg(1))) or 0, 8))
        return heard

    def _find(self, camp: Camp, child: int) -> int:
        """Pick until a find is queued; the item it will carry."""
        for _ in range(400):
            (text, steps), = self.picks(camp, child, 1)
            carried = [s[1] for s in steps if s[0] == 0x12]
            if text in FIND_GOING and carried:
                return carried[0]
        self.fail("no find was queued")

    def test_a_pretend_find_never_reaches_the_games_listeners(self):
        camp = Camp(options=FREE)
        child = camp.villager(3, age=200)
        believer = camp.villager(4, heathen=False, age=200)
        for r in (child, believer):
            camp.put32(r + 0x1B80, r)                       # the queue's record (0x473447)
            camp.put32(r + CARRY, 0xFFFFFFFF)               # empty hands
        item = self._find(camp, child)
        heard = self._real_carry(camp)
        # The carry step (0x474D80's step -> 0x466420(item)): the sprite shows, no listener is asked.
        camp.call(self.CARRY_SET, [item], ecx=child)
        self.assertEqual(camp.i32(child, CARRY), item)
        self.assertEqual(heard["pickup"], [], "a pretend find never takes a real item off the map")
        # The game's own stop (the player picking the child up, an event, ...): no release dispatch.
        camp.call(STOP, ecx=child)
        self.assertEqual(camp.i32(child, CARRY), -1)
        self.assertEqual(heard["release"], [], "a plain stop never releases a pretend find")
        # Sickness while carrying one: the sick look's stop, the game's own, releases nothing either.
        camp.stubs[STOP] = camp._stop
        item = self._find(camp, child)
        del camp.stubs[STOP]
        camp.call(self.CARRY_SET, [item], ecx=child)
        self.assertEqual(camp.i32(child, CARRY), item)
        camp.write(child + SICK, b"\x00")
        for _ in range(20000):                              # the onset's own rolls (1 in 1,440 a unit)
            camp.unit(child)
            if camp.sick(child):
                break
        self.assertTrue(camp.sick(child), "a unit brought the sickness")
        self.assertEqual(camp.i32(child, CARRY), -1)
        self.assertEqual(heard, {"pickup": [], "release": []}, "sickness never releases a pretend find")
        # A believer carrying a real item: asked once, released once, as in the stock game.
        camp.call(self.CARRY_SET, [0x80], ecx=believer)
        camp.call(STOP, ecx=believer)
        self.assertEqual(heard["pickup"], [(believer, 0x80)])
        self.assertEqual(heard["release"], [(believer, 0x80)])
        self.assertEqual(camp.i32(believer, CARRY), -1)

    def test_a_heathen_childs_real_pickup_is_the_stock_one(self):
        """The player drops the child on an item while a find is queued: the pick behaviour (0x23 mushroom, 0x24
        collectible, 0x4136FC) is set, so the item is the game's own -- asked for and released as stock."""
        camp = Camp(options=FREE)
        child = camp.villager(3, age=200)
        camp.put32(child + 0x1B80, child)
        camp.put32(child + CARRY, 0xFFFFFFFF)
        item = self._find(camp, child)
        heard = self._real_carry(camp)
        camp.call(STOP, ecx=child)                          # 0x4136E1: the drop stops the child first
        camp.put32(child + BEHAVIOUR, 0x23)                 # 0x465580(0x23)
        camp.call(self.CARRY_SET, [item], ecx=child)
        camp.call(STOP, ecx=child)
        self.assertEqual(heard["pickup"], [(child, item)])
        self.assertEqual(heard["release"], [(child, item)])

    def test_the_carry_guards_check_the_stock_bytes(self):
        camp = Camp()
        self.assertEqual(camp.installed, 1)
        for va in (self.SITE_PICKUP, self.SITE_RELEASE):
            with self.subTest(site=hex(va)):
                self.assertEqual(camp.read(va, 1), b"\xE8")
                target = (va + 5 + struct.unpack("<i", camp.read(va + 1, 4))[0]) & 0xFFFFFFFF
                self.assertNotIn(target, (self.LISTEN_PICKUP, self.LISTEN_RELEASE), "the guard, not the stock call")
                spoiled = Camp(spoil=(va,))
                self.assertEqual(spoiled.installed, 0, "another patch's bytes there: nothing installs")
                self.assertNotEqual(spoiled.read(PICK_SITE, 1), b"\xE9")
                for other in (self.SITE_PICKUP, self.SITE_RELEASE):
                    self.assertNotEqual(spoiled.read(other, 5), camp.read(other, 5), "all or none")

    def _trips(self, camp: Camp, child: int, count: int) -> list[list]:
        """The steps of `count` find trips (other picks skipped)."""
        out = []
        for _ in range(count * 40):
            (text, steps), = self.picks(camp, child, 1)
            if text in FIND_GOING:
                out.append(steps)
                if len(out) == count:
                    break
        self.assertEqual(len(out), count, "enough find trips")
        return out

    def test_sometimes_a_find_finds_nothing(self):
        """The owner, 2026-12-06: "sometimes heathen children find mushrooms/collectibles, sometimes not when they do
        their action. (cosmetic only)".  A trip with nothing found keeps "Looking for ..." and the walk there, then
        the search pose and the walk back: no pick-up animation (a sound step), no carry step, no sound, no drop, no
        skill check or payoff -- and nothing of the believers' changes.  About half the trips find something
        (FIND_PERCENT 50: the stock search 0x456C10 rolls nothing; a real pick-up needs a real item)."""
        camp = Camp(options=FREE)
        child = camp.villager(3, age=200)
        before = camp.snapshot([(child, STRIDE)])
        found = empty = 0
        for steps in self._trips(camp, child, 300):
            types = [s[0] for s in steps]
            if said(steps) == [BACK]:
                empty += 1
                for kind in (0x12, 0x13, SOUND_STEP, SKILL_CHECK_STEP, PAYOFF_STEP):
                    self.assertNotIn(kind, types, "nothing found: no pick-up, carry, sound or payoff")
                walks = self.walks(steps)
                self.assertEqual(len(walks), 2, "there and back")
                self.assertTrue(_inside(self.areas[CAMP], walks[-1][1], walks[-1][2]), "back at the encampment")
            else:
                found += 1
                self.assertEqual(types.count(0x12), 1, "a find carries its item")
                self.assertIn(SOUND_STEP, types, "the pick-up animation")
        self.assertEqual(camp.snapshot([(child, STRIDE)]), before, "cosmetic only")
        self.assertGreater(found, 0)
        self.assertGreater(empty, 0)
        self.assertTrue(0.38 < found / (found + empty) < 0.62, (found, empty))

    def test_nothing_found_queues_no_pretend_find(self):
        """An empty trip returns 0: no pretend find is queued, so a real carry afterwards (the player dropping the
        child on an item) is the game's own, asked for and released as stock."""
        camp = Camp(options=FREE)
        child = camp.villager(3, age=200)
        camp.put32(child + 0x1B80, child)
        camp.put32(child + CARRY, 0xFFFFFFFF)
        for _ in range(400):
            (text, steps), = self.picks(camp, child, 1)
            if text in FIND_GOING and said(steps) == [BACK]:
                break
        else:
            self.fail("no empty trip")
        heard = self._real_carry(camp)
        camp.call(self.CARRY_SET, [0x80], ecx=child)
        camp.call(STOP, ecx=child)
        self.assertEqual(heard["pickup"], [(child, 0x80)], "no pretend find was queued")
        self.assertEqual(heard["release"], [(child, 0x80)])


@unittest.skipIf(_skip(), _skip() or "")
class Training(_Base):
    """The owner (2026-11-27): "the untrained heathens should be allowed to choose a skill and practice it and
    eventually master them (same rate as believers, always evenly-distributed)"."""

    def test_untrained_heathens_choose_evenly_and_the_choice_is_kept_across_a_load(self):
        camp = Camp(options=FREE)
        camp.save_slot(2)
        records = [camp.villager(i, age=400 + i, role=0) for i in range(12)]
        for r in records:
            camp.clock += 2000
            camp.unit(r)
        camp.clock += 2000
        camp.unit(records[0])
        files = [name for name in camp.disk if name.endswith("Heathen Training - Save 2.dat")]
        self.assertEqual(len(files), 1, list(camp.disk))
        data = camp.disk[files[0]]
        magic, version, game, count, slot = struct.unpack_from("<5I", data)
        self.assertEqual((magic, version, game, count, slot), (0x31534856, 1, 5, 12, 2))
        skills = [struct.unpack_from("<2I", data, 20 + 8 * k)[1] for k in range(count)]
        self.assertEqual(sorted(skills.count(k) for k in range(6)), [2] * 6, "always evenly-distributed")
        # A new session: the same choices come back from the file.
        again = Camp(options=FREE)
        again.disk = dict(camp.disk)
        again.save_slot(2)
        for i in range(12):
            again.villager(i, age=400 + i, role=0)
        again.unit(again.record(0))
        again.clock += 2000
        again.write(again.record(5) + SKILLS, struct.pack("<6f", 25, 0, 0, 0, 0, 0))   # no longer untrained
        again.unit(again.record(5))
        again.clock += 2000
        again.unit(again.record(0))
        kept = again.disk[files[0]]
        self.assertEqual(kept[20:], data[20:], "kept by identity, never chosen again")

    def test_a_trainee_practises_its_skill_and_moves_on_once_mastered(self):
        camp = Camp(options=FREE)
        camp.save_slot(1)
        r = camp.villager(3, role=0, likes=(LEARNING, 2, 3))
        camp.unit(r)
        camp.clock += 2000
        camp.unit(r)
        name = next(n for n in camp.disk if n.endswith("Save 1.dat"))
        chosen = struct.unpack_from("<2I", camp.disk[name], 20)[1]
        start = camp.skill(r, chosen)
        self.picks(camp, r, 200)
        self.assertGreater(camp.skill(r, chosen), start, "practised by the believers' check")
        camp.write(r + SKILLS + 4 * chosen, struct.pack("<f", 100.0))
        camp.clock += 2000
        camp.unit(r)
        camp.clock += 2000
        camp.unit(r)
        after = struct.unpack_from("<2I", camp.disk[name], 20)[1]
        self.assertNotEqual(after, chosen, "mastered: the next skill")


@unittest.skipIf(_skip(), _skip() or "")
class UnfinishedStatue(_Base):
    """The owner (2026-11-27): "same skill practice rules apply to heathens with the heathen expansion patch too" --
    as a believer dropped on the statue carved to stage 1 or 2 (PR #898), a Heathen's visit there is half the time
    Devotion practiced and half the time they only look at it (the owner, 2026-12-05: "Instead of heathens being
    confused at the unfinished statue they should just look at it")."""

    def test_stage_one_or_two_honors_or_looks_half_and_half(self):
        for stage in (1, 2):
            with self.subTest(stage=stage):
                camp = Camp(options=FREE)
                camp.put32(0x51D950 + 8, stage)            # carved, the Idol puzzle not solved
                r = camp.villager(3, role=1, skills=(0, 0, 0, 0, 0, 34.0), likes=(LEARNING, 2, 3))
                kinds = {TEXT_STATUE: 0, STATUE_LOOK: 0}
                for text, steps in self.picks(camp, r, 1500):
                    if text == TEXT_STATUE:
                        kinds[said(steps)[0]] += 1
                        types = [s[0] for s in steps]
                        self.assertNotIn(SKILL_CHECK_STEP, types)
                        self.assertNotIn(PAYOFF_STEP, types)
                self.assertGreater(kinds[TEXT_STATUE], 3, kinds)
                self.assertGreater(kinds[STATUE_LOOK], 3, kinds)

    def test_a_look_is_no_confused_look(self):
        camp = Camp(options=FREE)
        camp.put32(0x51D950 + 8, 1)
        r = camp.villager(3, role=1, skills=(0, 0, 0, 0, 0, 34.0), likes=(LEARNING, 2, 3))
        for text, steps in self.picks(camp, r, 2000):
            if text == TEXT_STATUE and said(steps)[0] == STATUE_LOOK:
                self.assertNotIn(3, [s[0] for s in steps], "no Confused head shakes (type 3, 0x474370)")
                return
        self.fail("no look visit")

    def test_a_look_visit_practices_nothing(self):
        camp = Camp(options=FREE)
        camp.put32(0x51D950 + 8, 1)
        r = camp.villager(3, role=1, skills=(0, 0, 0, 0, 0, 34.0), likes=(LEARNING, 2, 3))
        for text, steps in self.picks(camp, r, 2000):
            if text == TEXT_STATUE and said(steps)[0] == STATUE_LOOK:
                break
        else:
            self.fail("no look visit")
        before = camp.skill(r, DEVOTION)
        camp.unit(r)
        self.assertEqual(camp.skill(r, DEVOTION), before, "a look: no Devotion practiced")

    def test_stage_zero_or_three_is_as_before(self):
        camp = Camp(options=FREE)
        r = camp.villager(3)
        for stage in (0, 3):
            camp.put32(0x51D950 + 8, stage)
            self.assertNotIn(TEXT_STATUE, {t for t, _ in self.picks(camp, r, 300)}, "not carved / not unfinished")



SWIM_STEP, DIVE_STEP, SOUND_STEP, EFFECT_STEP = 8, 0x0D, 0x1B, 0x16
OUT_FREE = "show_percent=100\nout_percent=100\naway_max=64\nsame_action_max=64\n"


@unittest.skipIf(_skip(), _skip() or "")
class OwnerRules1204(_Base):
    """The owner's rules of 2026-12-04: the villagers' own jobs with their animations, sounds and effects, for looks
    only; each place only once restored; the highest skill preferred (the game's tie-break), never forced; long
    stays; "Looking at", never "Waiting at"."""

    def _camp(self, puzzles=OPEN_ALL, options: str = OUT_FREE) -> Camp:
        camp = Camp(options=options)
        for puzzle in puzzles:
            camp.solve(puzzle)
        return camp

    def _looks(self, camp: Camp, record: int, count: int) -> list[tuple[str, list]]:
        return [(t, steps) for t, steps in self.picks(camp, record, count) if t]

    def test_each_place_waits_for_its_puzzle(self):
        for puzzle, text in ((4, TEXT_LAB), (12, TEXT_POOLS), (10, TEXT_SWIM), (10, TEXT_FISH)):
            with self.subTest(puzzle=puzzle, text=text):
                camp = self._camp(tuple(p for p in OPEN_ALL if p != puzzle))
                r = camp.villager(3)
                self.assertNotIn(text, {t for t, _ in self._looks(camp, r, 250)})

    def test_swimming_soaking_and_the_waterfall_are_the_believers_water_steps(self):
        camp = self._camp()
        r = camp.villager(3)
        want = {TEXT_SWIM: SWIM_STEP, TEXT_POOLS: SWIM_STEP, TEXT_FALLS: DIVE_STEP}
        before = camp.snapshot([(r, STRIDE)])
        for text, steps in self.picks(camp, r, 600, untrained=True):
            types = [s[0] for s in steps]
            self.assertNotIn(PAYOFF_STEP, types)
            self.assertNotIn(SKILL_CHECK_STEP, types)
            if text in want:
                self.assertIn(want.pop(text), types, text)
                self.assertIn(SWIM_STEP, types, "a swim in the water")
            if not want:
                break
        self.assertEqual(want, {})
        self.assertEqual(camp.snapshot([(r, STRIDE)]), before, "nothing of the believers' changed")

    def test_a_heathen_who_dislikes_water_never_swims(self):
        camp = self._camp()
        r = camp.villager(3, dislikes=(0x25, 5, 6))
        texts = {t for t, _ in self._looks(camp, r, 300)}
        self.assertFalse(texts & {TEXT_SWIM, TEXT_POOLS, TEXT_FALLS})

    def test_the_lab_plays_the_believers_sounds_and_effects(self):
        camp = self._camp()
        r = camp.villager(3)
        for text, steps in self.picks(camp, r, 400, want=TEXT_LAB):
            if text == TEXT_LAB:
                types = [s[0] for s in steps]
                self.assertIn(SOUND_STEP, types)
                self.assertIn(EFFECT_STEP, types)
                self.assertNotIn(PAYOFF_STEP, types)
                break
        else:
            self.fail("no lab visit")

    def test_the_highest_skill_is_preferred_and_a_tie_goes_to_the_earlier_skill(self):
        for skills, favored in (((10, 0, 0, 80, 0, 0), {TEXT_LAB}),
                                ((50, 0, 0, 50, 0, 0), {TEXT_NONI, TEXT_CROPS, TEXT_FISH})):
            with self.subTest(skills=skills):
                camp = self._camp()
                r = camp.villager(3, skills=tuple(float(x) for x in skills))
                texts = [t for t, _ in self._looks(camp, r, 300) if t in AWAY_FIRST]
                share = sum(t in favored for t in texts) / max(1, len(texts))
                self.assertGreater(share, 0.6, (skills, share))
                self.assertLess(share, 1.0, "never forced: about 1 in 7 something else")

    def test_a_stay_lasts_as_long_as_the_believers(self):
        """The owner, 2026-12-05: Heathens use the believers' durations: one swim in the lake (0x45BF80), four
        soaks in the pools (0x45C000)."""
        camp = self._camp()
        r = camp.villager(3)
        rounds: dict[str, set[int]] = {TEXT_SWIM: set(), TEXT_POOLS: set()}
        seen = {TEXT_SWIM: 0, TEXT_POOLS: 0}
        for text, steps in self.picks(camp, r, 1200, untrained=True):
            if text in rounds:
                rounds[text].add(sum(s[0] == SWIM_STEP for s in steps))
                seen[text] += 1
            if min(seen.values()) >= 4:
                break
        self.assertEqual(rounds, {TEXT_SWIM: {1}, TEXT_POOLS: {4}})

    def test_no_look_says_waiting_but_the_real_waits(self):
        text = SOURCE.read_text(encoding="utf-8")
        labels = re.findall(r'vvfp_trf?\("vvfp\.heathen_life/[^"]+", "([^"]+)"', text)
        self.assertEqual([x for x in labels if x.startswith("Waiting")], [], "only the stock Waiting for someone (0x45CFD0), for a patient")
        self.assertIn("Looking at the love shack", labels)


AGING_MODULE = 0x0F000000                               # "VVFP Heathen Aging.dll" loaded, for the embrace tests
TABLE, PROOF, MUD_HUT_AREA, STORY_LISTEN = 0x0D, 0x58, 0x86, 0x27
TOTEM_AREAS = {3: 0x31, 4: 0x32, 7: 0x35, 11: 0x34, 12: 0x49}
LOOK_ONLY_NEVER = (SKILL_CHECK_STEP, PAYOFF_STEP, 0x12, 0x13)  # no skill check, payoff, carry or drop


@unittest.skipIf(_skip(), _skip() or "")
class OwnerRules1205(_Base):
    """The owner's rules of 2026-12-05: builders practice at huts, the mud hut and totems; researchers at the research
    table, the lab and the lab chalkboard; Parenting at the Love Shack, with a story to a Heathen child, or an
    embrace by Heathen Aging's conception rule; the totems' own actions go on once a totem is down; the pools' pool
    party; solved puzzles' Heathens and role 18 live the normal Heathen Life.  Every look only walks, poses and
    talks: no skill check, payoff, carry or drop, and nothing of the believers' changes."""

    def _camp(self, puzzles=OPEN_ALL, options: str = OUT_FREE) -> Camp:
        camp = Camp(options=options)
        for puzzle in puzzles:
            camp.solve(puzzle)
        return camp

    def _look_only(self, text: str, steps: list) -> None:
        types = [s[0] for s in steps]
        for kind in LOOK_ONLY_NEVER:
            self.assertNotIn(kind, types, text)

    def _first(self, steps: list) -> tuple[int, int]:
        return self.walks(steps)[0][1:]

    def test_builders_practice_at_huts_the_mud_hut_and_standing_totems(self):
        camp = self._camp()
        camp.build(3, 22, 0x10)
        camp.build(4, 23, 0x11)
        r = camp.villager(3, skills=(0, 0, 0, 0, 80.0, 0))
        before = camp.snapshot([(r, STRIDE)])
        seen: dict[str, list] = {}
        for text, steps in self.picks(camp, r, 600):
            if text in BUILD_TEXTS:
                self._look_only(text, steps)
                self.assertEqual(said(steps), [text, BACK])
                seen.setdefault(text, []).append(self._first(steps))
            if len(seen) == 3 and min(map(len, seen.values())) >= 3:
                break
        self.assertEqual(set(seen), BUILD_TEXTS)
        for x, y in seen[TEXT_HUT]:
            self.assertIn((y // 8 - 1200 // 8) // 8, (3, 4), "a built hut's own area")
        for x, y in seen[TEXT_FIX_MUD_HUT]:
            self.assertTrue(_inside(self.areas[MUD_HUT_AREA], x, y), "the mud hut, area 0x86")
        standing = [TOTEM_AREAS[p] for p in TOTEM_AREAS if p not in OPEN_ALL]
        for x, y in seen[TEXT_FIX_TOTEM]:
            self.assertTrue(any(_inside(self.areas[a], x, y) for a in standing), "only a totem still standing")
        self.assertEqual(camp.snapshot([(r, STRIDE)]), before, "nothing of the believers' changed")

    def test_researchers_use_the_table_the_lab_and_the_chalkboard(self):
        camp = self._camp()
        r = camp.villager(3, skills=(0, 0, 0, 80.0, 0, 0))
        places = set()
        for text, steps in self.picks(camp, r, 500):
            if text != TEXT_LAB:
                continue
            self._look_only(text, steps)
            x, y = self._first(steps)
            for area in (TABLE, LAB, PROOF):
                if _inside(self.areas[area], x, y):
                    places.add(area)
            if len(places) == 3:
                break
        self.assertEqual(places, {TABLE, LAB, PROOF})

    def test_without_the_knowing_totem_no_research_place(self):
        camp = self._camp(tuple(p for p in OPEN_ALL if p != 4))
        r = camp.villager(3, skills=(0, 0, 0, 80.0, 0, 0))
        for text, steps in self.picks(camp, r, 200):
            if text == TEXT_LAB:
                x, y = self._first(steps)
                self.assertFalse(any(_inside(self.areas[a], x, y) for a in (TABLE, LAB, PROOF)))

    def test_parenting_at_the_love_shack_and_a_story_for_a_heathen_child(self):
        camp = self._camp()
        camp.build(4, 23, 0x11)
        r = camp.villager(3, skills=(0, 80.0, 0, 0, 0, 0))
        child = camp.villager(5, age=200)
        camp.put32(child + BEHAVIOUR, 0x9C)
        believer_child = camp.villager(6, heathen=False, age=200)
        camp.put32(believer_child + BEHAVIOUR, 0x9C)
        story = love = None
        for text, steps in self.picks(camp, r, 600):
            if text == TEXT_LOVE:
                love = steps
            elif talk(text) == ("T18E", "V5") and story is None:
                story = steps
                self.assertEqual(camp.cstring(child + DOING), TEXT_LISTEN, "Listening to a story (0x4572E0)")
                self.assertIn(child, camp.stopped)
                x, y = self.walks(camp.steps(child))[0][1:]
                self.assertTrue(_inside(self.areas[STORY_LISTEN], x, y), "beside the teller, area 0x27")
            if love and story:
                break
        self.assertIsNotNone(love, "the Love Shack practises Parenting")
        self.assertIsNotNone(story, "a story to the Heathen child, named")
        self._look_only("story", story)
        self.assertNotIn(believer_child, camp.stopped, "never a believer child")

    def _aging(self, camp: Camp, answer: list[int]) -> list[tuple[int, int]]:
        """'VVFP Heathen Aging.dll' loaded with its VvfpHeathenAgingMayEmbrace answering `answer[0]`."""
        asked: list[tuple[int, int]] = []
        may = camp.alloc(16)
        camp.write(may, b"\xC3")
        camp.stub(may, lambda p: (asked.append((p.arg(0), p.arg(1))) or answer[0], 8))
        camp.api_handlers["GetModuleHandleA"] = lambda p: (
            0x400000 if p.arg(0) == 0 else AGING_MODULE if p.cstring(p.arg(0)) == "VVFP Heathen Aging.dll" else 0, 4)
        camp.api_handlers["GetProcAddress"] = lambda p: (
            may if p.arg(0) == AGING_MODULE and p.cstring(p.arg(1)) == "VvfpHeathenAgingMayEmbrace" else 0, 8)
        return asked

    def test_an_embrace_follows_heathen_agings_rule(self):
        camp = self._camp()
        camp.build(4, 23, 0x11)                             # the Love Shack: Parenting picks out of camp too
        asked = self._aging(camp, [1])
        r = camp.villager(3, skills=(0, 80.0, 0, 0, 0, 0))
        woman = camp.villager(4, sex=1)
        camp.put32(woman + BEHAVIOUR, 0x9C)
        before = camp.snapshot([(r, STRIDE), (woman, STRIDE)])
        seen = self.picks(camp, r, 800, want=TEXT_EMBRACE + " V4")   # stops at it: the embrace still lasts
        text, steps = seen[-1]
        self.assertEqual(text, TEXT_EMBRACE + " V4", "Embracing, the partner named")
        self.assertFalse([t for t, _ in seen[:-1] if t.startswith(TEXT_EMBRACE)])
        self._look_only(text, steps)
        self.assertIn((3, 4), asked, "Heathen Aging's rule was asked for this pair")
        self.assertEqual(camp.cstring(woman + DOING), TEXT_WAITING, "Waiting for someone (0x45CFD0)")
        self.assertIn(woman, camp.stopped)
        self.assertEqual(camp.export("VvfpHeathenLifeEmbracing", 3), 4)
        self.assertEqual(camp.export("VvfpHeathenLifeEmbracing", 4), 3)
        self.assertEqual(camp.u32(woman + PREGNANT), 0, "an embrace never conceives")
        self.assertEqual(camp.snapshot([(r, STRIDE), (woman, STRIDE)]), before, "nothing of the believers' changed")
        camp.clock += 60000
        self.assertEqual(camp.export("VvfpHeathenLifeEmbracing", 3), 0xFFFFFFFF, "it ends after a minute")

    def test_no_second_embrace_while_the_first_lasts(self):
        # (Codex, PR #937: a seeker still embracing never starts a second embrace with another partner)
        camp = self._camp()
        camp.build(4, 23, 0x11)
        self._aging(camp, [1])
        r = camp.villager(3, skills=(0, 80.0, 0, 0, 0, 0))
        for slot in (4, 6):
            camp.put32(camp.villager(slot, sex=1) + BEHAVIOUR, 0x9C)
        for _ in range(800):                                 # one pick at a time: stop while the embrace lasts
            if self.picks(camp, r, 1)[0][0].startswith(TEXT_EMBRACE):
                break
        else:
            self.fail("no embrace")
        partner = camp.export("VvfpHeathenLifeEmbracing", 3)
        self.assertIn(partner, (4, 6))
        for _ in range(300):
            text, _ = self.picks(camp, r, 1)[0]
            camp.clock -= PICK_GAP_MS                        # the clock held: the first embrace still lasts
            self.assertFalse(text.startswith(TEXT_EMBRACE), "a second embrace while the first lasts")
        self.assertEqual(camp.export("VvfpHeathenLifeEmbracing", 3), partner)
        self.assertEqual(camp.export("VvfpHeathenLifeEmbracing", partner), 3)

    def test_a_story_or_an_embrace_out_needs_room_for_both_under_away_max(self):
        # (Codex, PR #937: a story and an embrace out of camp send TWO Heathens out; with away_max=1 neither starts,
        # while the Love Shack, one Heathen out, still does)
        camp = self._camp(options="show_percent=100\nout_percent=100\naway_max=1\nsame_action_max=64\n")
        camp.build(4, 23, 0x11)
        self._aging(camp, [1])
        r = camp.villager(3, skills=(0, 80.0, 0, 0, 0, 0))
        woman = camp.villager(4, sex=1)
        camp.put32(woman + BEHAVIOUR, 0x9C)
        child = camp.villager(5, age=200)
        camp.put32(child + BEHAVIOUR, 0x9C)
        texts = [t for t, _ in self.picks(camp, r, 800)]
        self.assertIn(TEXT_LOVE, texts, "one Heathen out still goes")
        self.assertFalse([t for t in texts if t.startswith(TEXT_EMBRACE)], "an embrace out would make two out")
        self.assertFalse([t for t in texts if t.startswith("T18E")], "a story would make two out")
        self.assertNotIn(child, camp.stopped)
        self.assertNotIn(woman, camp.stopped)

    def test_no_embrace_when_the_rule_says_no_the_same_sex_or_without_heathen_aging(self):
        for case in ("no", "same sex", "not loaded"):
            with self.subTest(case=case):
                camp = self._camp()
                camp.build(4, 23, 0x11)
                asked = self._aging(camp, [0 if case == "no" else 1]) if case != "not loaded" else []
                r = camp.villager(3, skills=(0, 80.0, 0, 0, 0, 0))
                other = camp.villager(4, sex=0 if case == "same sex" else 1)
                camp.put32(other + BEHAVIOUR, 0x9C)
                texts = [t for t, _ in self.picks(camp, r, 300)]
                self.assertFalse([t for t in texts if t.startswith(TEXT_EMBRACE)])
                if case == "same sex":
                    self.assertEqual(asked, [], "a pair of one sex is never asked")
                if case == "no":
                    self.assertIn((3, 4), asked)

    def test_the_totems_actions_go_on_once_the_totem_is_down(self):
        """At 27% of each action's stock share of the tribe (28 camp Heathens: health chanting 2, bathing 2,
        devouring noni 3; guarding is no Heathen's duty once a totem is solved): about 4.8% of an adult's picks for
        the two below (bathing says the believers' own "Bathing")."""
        camp = self._camp(OPEN_ALL + (PAIN_TOTEM, 3))
        r = camp.villager(3)
        before = camp.snapshot([(r, STRIDE)])
        texts = []
        for text, steps in self.picks(camp, r, 1200):
            texts.append(text)
            if text in TOTEM_TEXTS:
                self._look_only(text, steps)
                self.assertEqual(said(steps), [text, BACK])
        self.assertEqual(set(texts) & TOTEM_TEXTS, TOTEM_TEXTS)
        share = sum(t in TOTEM_TEXTS for t in texts) / len(texts)
        self.assertGreater(share, 0.025, share)
        self.assertLess(share, 0.075, share)
        self.assertFalse(set(texts) & GUARD_TEXTS, "no guard duty once a totem is solved")
        self.assertEqual(camp.snapshot([(r, STRIDE)]), before, "no noni taken, nothing of the believers' changed")

    def test_no_totem_action_while_the_totems_stand_or_for_a_retired_elder(self):
        camp = self._camp(())
        r = camp.villager(3)
        self.assertFalse({t for t, _ in self.picks(camp, r, 400)} & TOTEM_TEXTS)
        camp = self._camp(OPEN_ALL + (PAIN_TOTEM, 3))
        elder = camp.villager(4, age=1000)
        self.assertFalse({t for t, _ in self.picks(camp, elder, 400)} & TOTEM_TEXTS)

    def test_a_pool_party_when_four_other_heathens_are_in_the_pools(self):
        camp = self._camp()
        soakers = [camp.villager(4 + k) for k in range(4)]
        for h in soakers:
            self.assertEqual(self.picks(camp, h, 400, want=TEXT_POOLS, untrained=True)[-1][0], TEXT_POOLS)
        r = camp.villager(3)
        for text, steps in self.picks(camp, r, 400, untrained=True):
            self.assertNotEqual(text, TEXT_POOLS, "with four in the pools a fifth joins the party")
            if text == TEXT_POOL_PARTY:
                break
        else:
            self.fail("no pool party")
        self.assertEqual(said(steps), [TEXT_POOL_PARTY, BACK])
        self.assertEqual(sum(s[0] == SWIM_STEP for s in steps), 5, "five soaks (0x45C070)")
        self._look_only(text, steps)

    def test_a_pool_party_starts_under_the_default_same_action_cap(self):
        # (Codex, PR #937: with the default same_action_max the soakers stop at the cap, so the party is decided
        # before the cap -- the Heathen who finds the pools full of soakers makes it a party)
        camp = self._camp(options="show_percent=100\nout_percent=100\n")
        got = []
        for k in range(6):
            h = camp.villager(3 + k)
            text = ""
            for _ in range(600):                               # one pick at a time: a soaker stays on its soak
                text, steps = self.picks(camp, h, 1, untrained=True)[0]
                if text in (TEXT_POOLS, TEXT_POOL_PARTY):
                    break
            got.append(text)
            if text == TEXT_POOL_PARTY:
                self.assertEqual(said(steps), [TEXT_POOL_PARTY, BACK])
                self._look_only(text, steps)
                break
        self.assertEqual(got[-1], TEXT_POOL_PARTY, got)
        self.assertGreaterEqual(len(got), 3, "at least two soaking first")
        self.assertEqual(set(got[:-1]), {TEXT_POOLS}, got)

    def test_a_child_never_soaks_or_bathes(self):
        camp = self._camp()
        camp.teacher = 1
        child = camp.villager(3, age=200)
        texts = {t for t, _ in self.picks(camp, child, 200)}
        self.assertFalse(texts & {TEXT_POOLS, TEXT_POOL_PARTY, "T20F"})

    def test_role_18_and_a_solved_puzzles_heathen_live_the_heathen_life(self):
        camp = self._camp()
        r = camp.villager(3, role=18)
        self.assertTrue({t for t, _ in self.picks(camp, r, 60)} - {""}, "role 18 (0x469F20) is ordinary")
        camp = self._camp()
        p = camp.villager(4, role=12)                       # the puzzle 1 Heathen
        self.assertEqual({t for t, _ in self.picks(camp, p, 60)}, {""}, "vanilla until the puzzle is solved")
        camp.solve(1)
        self.assertTrue({t for t, _ in self.picks(camp, p, 60)} - {""}, "its replacement then lives the Heathen Life")


TEXT_BATH, TEXT_WASH, BATH_AREA, BATH_AREA_RED = "T20F", "T34D", 0x37, 0x7D
HOP_STEP, POSE_10_STEP, POSE_11_STEP, POSE_26_STEP = 0x0E, 0x27, 0x28, 0x26
OUT_DEFAULT_CAP = "show_percent=100\nout_percent=100\naway_max=64\n"   # same_action_max left at its default
SWIM_SECONDS = 21                  # the swim step's seconds: its last word, +0x54 (0x4746D0's [esp+0x60])
EXE_BASE = 0x400000


def _stock_bytes(va: int, size: int) -> bytes:
    import pefile
    pe = pefile.PE(str(stock_path(5)), fast_load=True)
    return pe.get_data(va - EXE_BASE, size)


def _call_targets(code: bytes, va: int) -> list[int]:
    """The targets of the E8 rel32 calls in `code` (straight-line code with no other E8 byte inside an operand)."""
    out = []
    k = code.find(b"\xE8")
    while k >= 0 and k + 5 <= len(code):
        out.append((va + k + 5 + struct.unpack("<i", code[k + 1:k + 5])[0]) & 0xFFFFFFFF)
        k = code.find(b"\xE8", k + 5)
    return out


@unittest.skipIf(_skip(), _skip() or "")
class HotSprings(_Base):
    """The owner, 2026-12-05: "i want heathens to do soaking in the pools too! and other hot spring related actions";
    "heathens" are the tribe, never converts; the believers' labels, durations and gates.  Every believers' action at
    the pools (walk areas 0x7C and 0x37): Soaking in the pools (0x45C000), Enjoying a pool party (0x45C070) and
    Bathing (0x455CA0).  The soak's payoff 0x474EF0(0x16) only counts for the player's Pool Party achievement, so it
    is never queued for a Heathen."""

    def _camp(self, puzzles=OPEN_ALL, options: str = OUT_FREE) -> Camp:
        camp = Camp(options=options)
        for puzzle in puzzles:
            camp.solve(puzzle)
        return camp

    def _look(self, camp: Camp, record: int, text: str, count: int = 800) -> list:
        for got, steps in self.picks(camp, record, count, want=text, untrained=True):
            if got == text:
                return steps
        self.fail(f"no {text}")

    def test_the_soak_payoff_only_counts_for_the_pool_party_achievement(self):
        """Read from the stock executable: the soak queues 0x474EF0(0x16); the work dispatcher 0x46CE60's case 0x16
        (its jump table 0x46DEB0, from 0x0B) counts the villagers in behaviours 2 and 3 (0x4717A0) and, at 25 or more,
        adds 1 to achievement 0x3D (0x413450 on 0x4DB358) -- nothing else."""
        self.assertEqual(_stock_bytes(0x45C03D, 2), b"\x6A\x16")
        self.assertEqual(_call_targets(_stock_bytes(0x45C041, 5), 0x45C041), [0x474EF0])
        entry = struct.unpack("<I", _stock_bytes(0x46DEB0 + 4 * (0x16 - 0x0B), 4))[0]
        self.assertEqual(entry, 0x46D80A)
        block = _stock_bytes(0x46D80A, 0x46D85E - 0x46D80A)         # to its ret 4 at 0x46D85B
        self.assertEqual(_call_targets(block, 0x46D80A), [0x4717A0, 0x4717A0, 0x413450])
        self.assertIn(b"\x6A\x02", block)
        self.assertIn(b"\x6A\x03", block)
        self.assertIn(b"\x83\xF8\x19", block, "25 or more in the pools")
        self.assertIn(b"\x6A\x01\x6A\x3D\xB9" + struct.pack("<I", 0x4DB358), block, "achievement 0x3D, +1")
        self.assertTrue(block.endswith(b"\xC2\x04\x00"), "and back: no health, Faith, skill or store")

    def test_soaking_is_four_walks_and_soaks_with_no_payoff(self):
        """0x45C000: four times a walk in area 0x7C (distance 0x64) and a soak of rand(10) + 10."""
        camp = self._camp()
        r = camp.villager(3)
        before = camp.snapshot([(r, STRIDE)])
        for _ in range(3):
            steps = self._look(camp, r, TEXT_POOLS)
            self.assertEqual(said(steps), [TEXT_POOLS, BACK])
            types = [s[0] for s in steps]
            self.assertNotIn(PAYOFF_STEP, types)
            self.assertNotIn(SKILL_CHECK_STEP, types)
            soaks = [s for s in steps if s[0] == SWIM_STEP]
            self.assertEqual(len(soaks), 4)
            for s in soaks:
                self.assertIn(s[SWIM_SECONDS], range(10, 20), "rand(10) + 10 seconds")
            walks = self.walks(steps)
            self.assertEqual(len(walks), 5, "four in the pools, then back to the camp")
            for distance, x, y in walks[:4]:
                self.assertEqual(distance, 0x64)
                self.assertTrue(_inside(self.areas[POOLS], x, y), (x, y))
        self.assertEqual(camp.snapshot([(r, STRIDE)]), before, "nothing of the believers' changed")

    def test_a_pool_party_is_the_believers_script(self):
        """0x45C070: a walk to area 0x7C at distance 300, then five times a walk in it and a soak of rand(8) + 8, on
        70% hops of 10, 20 and 24 and on 70% the sound 0x73; its sound stopped; no payoff.  With the default
        same_action_max (Normal), so the same-action cap on soaking never keeps the fifth Heathen out."""
        camp = self._camp(options=OUT_DEFAULT_CAP)
        for k in range(4):
            self._look(camp, camp.villager(4 + k), TEXT_POOLS)
        r = camp.villager(3)
        steps = self._look(camp, r, TEXT_POOL_PARTY)
        self.assertEqual(said(steps), [TEXT_POOL_PARTY, BACK])
        types = [s[0] for s in steps]
        self.assertNotIn(PAYOFF_STEP, types)
        soaks = [s for s in steps if s[0] == SWIM_STEP]
        self.assertEqual(len(soaks), 5)
        for s in soaks:
            self.assertIn(s[SWIM_SECONDS], range(8, 16), "rand(8) + 8 seconds")
        walks = self.walks(steps)
        self.assertEqual(len(walks), 7, "the way in, five in the pools, then back to the camp")
        self.assertEqual(walks[0][0], 300)
        for distance, x, y in walks[:6]:
            self.assertTrue(_inside(self.areas[POOLS], x, y), (x, y))
        self.assertEqual(types.count(HOP_STEP) % 3, 0, "hops come in threes")
        self.assertLessEqual(types.count(SOUND_STEP), 5)

    def _bath_areas(self, steps: list) -> frozenset:
        """The walk areas (by the real lcmap.dat cell) of a bath's walks, the walk back to the camp left out."""
        return frozenset(_cell_area(x, y) for _, x, y in self.walks(steps)[:-1])

    def _red(self, camp: Camp, record: int) -> None:
        """A red mask (+0x1CEE): the Heathens' own bath (a totem action, 0x455960) then goes to area 0x7D, so it is
        told apart from the leisure bath (0x455CA0, always area 0x37) by where it walks, not by its text 0x20F."""
        camp.write(record + RED, b"\x01")

    def _water_picks(self, likes=(1, 2, 3), dislikes=(4, 5, 6), count: int = 1500) -> dict:
        """One Heathen's picks with the Rainbow Totem down and four others soaking (so a pool party can start):
        how many leisure baths (area 0x37), totem baths (0x7D: a red mask), soaks, parties and washes."""
        camp = self._camp(options=OUT_DEFAULT_CAP)
        for k in range(4):
            self._look(camp, camp.villager(4 + k), TEXT_POOLS)
        r = camp.villager(3, likes=likes, dislikes=dislikes)
        self._red(camp, r)
        got = {"bath": 0, "totem bath": 0, "soak": 0, "party": 0, "wash": 0, "other": 0}
        for text, steps in self.picks(camp, r, count, untrained=True):
            if text == TEXT_BATH:
                where = self._bath_areas(steps)
                self.assertIn(where, {frozenset({BATH_AREA}), frozenset({BATH_AREA_RED})}, where)
                got["bath" if where == frozenset({BATH_AREA}) else "totem bath"] += 1
            else:
                got[{TEXT_POOLS: "soak", TEXT_POOL_PARTY: "party", TEXT_WASH: "wash"}.get(text, "other")] += 1
        return got

    def test_a_heathen_who_dislikes_water_never_bathes_soaks_or_parties(self):
        """The owner, 2026-12-06: "Meh if they dislike water they dont have to bathe. Keep in mind likes and
        dislikes": a Heathen who dislikes water (0x25) never bathes (the leisure bath nor the Heathens' own totem
        bath), soaks or joins a pool party; washing in the stream stays."""
        got = self._water_picks(dislikes=(0x25, 5, 6))
        self.assertEqual((got["bath"], got["totem bath"], got["soak"], got["party"]), (0, 0, 0, 0), got)
        self.assertGreater(got["wash"], 0, got)
        neutral = self._water_picks()
        self.assertGreater(neutral["bath"], 0, neutral)
        self.assertGreater(neutral["totem bath"], 0, neutral)
        self.assertGreater(neutral["soak"] + neutral["party"], 0, neutral)

    def test_a_heathen_who_likes_water_bathes_and_soaks_more_often(self):
        """The stock game never asks the likes list for water (0x25), so this companion's own modest boost: each
        water option (the pools, the leisure bath) counts twice in the pick -- about twice as many."""
        liked = self._water_picks(likes=(0x25, 2, 3))
        neutral = self._water_picks()
        water = lambda got: got["bath"] + got["soak"] + got["party"]
        self.assertGreater(water(neutral), 10, neutral)
        self.assertGreater(water(liked), 1.4 * water(neutral), (liked, neutral))

    def test_a_red_masked_heathens_own_bath_is_in_area_0x7d(self):
        """0x455986..0x45599D: the Heathens' own bath walks in area 0x37 + 0x46 = 0x7D with a red mask, else 0x37;
        the leisure bath is always in 0x37."""
        for red in (True, False):
            with self.subTest(red=red):
                camp = self._camp()
                r = camp.villager(3)
                if red:
                    self._red(camp, r)
                seen = {self._bath_areas(steps) for text, steps in self.picks(camp, r, 900, untrained=True)
                        if text == TEXT_BATH}
                if red:
                    self.assertEqual(seen, {frozenset({BATH_AREA}), frozenset({BATH_AREA_RED})}, seen)
                else:
                    self.assertEqual(seen, {frozenset({BATH_AREA})}, seen)

    def test_after_the_last_heathen_a_red_mask_bathes_in_the_blue_cells(self):
        """The owner, 2026-12-07: once The Last Heathen (25) is solved, red and orange Heathens behave like blue
        ones: the Heathens' own bath walks in the blue cells 0x37, and the red mask is still worn."""
        camp = self._camp()
        camp.solve(25)
        r = camp.villager(3)
        self._red(camp, r)
        seen = {self._bath_areas(steps) for text, steps in self.picks(camp, r, 900, untrained=True)
                if text == TEXT_BATH}
        self.assertEqual(seen, {frozenset({BATH_AREA})}, seen)
        self.assertEqual(camp.read(r + RED, 1), b"\x01", "the mask is never changed")

    def test_bathing_before_and_after_the_rainbow_totem(self):
        """The owner, 2026-12-06: "Heathens can bathe both before and after the totem".  Bathing and washing in the
        stream are the believers' ONE leisure choice (0x46A610's case 4, 0x46A740), one option at the normal weight:
        bathing 75 in 100 with the totem down, 25 before it.  Only leisure baths are counted (a red mask sends the
        Heathens' own totem bath to 0x7D).  Soaking and the pool party still wait for the totem."""
        for down, low, high in ((True, 0.6, 0.9), (False, 0.1, 0.4)):
            with self.subTest(totem_down=down):
                camp = self._camp(OPEN_ALL if down else tuple(p for p in OPEN_ALL if p != 12))
                r = camp.villager(3)
                self._red(camp, r)
                baths = washes = 0
                texts = set()
                for text, steps in self.picks(camp, r, 1500, untrained=True):
                    texts.add(text)
                    washes += text == TEXT_WASH
                    baths += text == TEXT_BATH and self._bath_areas(steps) == frozenset({BATH_AREA})
                self.assertGreater(baths, 0, "bathing is open")
                self.assertGreater(washes, 0)
                share = baths / (baths + washes)
                self.assertTrue(low < share < high, (down, baths, washes))
                if not down:
                    self.assertFalse(texts & {TEXT_POOLS, TEXT_POOL_PARTY}, "no soak before the totem")

    def test_washing_and_bathing_are_one_leisure_option(self):
        """In the leisure pick, washing and bathing together are one option, as one case of the believers' chooser:
        never two options (which would make the pair twice as likely as any other leisure).  Against Relaxing and
        Watching the clouds (two single options): one option is about half of the two together, two would be about
        all of them."""
        camp = self._camp()
        r = camp.villager(3)
        self._red(camp, r)
        pair = singles = 0
        for text, steps in self.picks(camp, r, 1500, untrained=True):
            pair += text == TEXT_WASH or (text == TEXT_BATH and self._bath_areas(steps) == frozenset({BATH_AREA}))
            singles += text in ("T4DF", "T4C1")
        self.assertGreater(singles, 20, singles)
        self.assertLess(pair / singles, 0.8, (pair, singles))
        self.assertGreater(pair / singles, 0.25, (pair, singles))

    def test_bathing_is_the_believers_script_in_the_bathing_cells(self):
        """0x455CA0: every walk in area 0x37, then back; its last pose 0x11 (0x474B50, type 0x28) or 0x26 (type 0x26),
        never pose 0x10 there."""
        camp = self._camp()
        r = camp.villager(3)
        lasts = set()
        for _ in range(12):
            steps = self._look(camp, r, TEXT_BATH)
            self.assertEqual(said(steps), [TEXT_BATH, BACK])
            walks = self.walks(steps)
            for distance, x, y in walks[:-1]:
                self.assertTrue(_inside(self.areas[BATH_AREA], x, y), (x, y))
            self.assertGreaterEqual(len(walks), 6)
            poses = [s[0] for s in steps if s[0] in (POSE_10_STEP, POSE_11_STEP, POSE_26_STEP)]
            lasts.add(poses[-1])
            self.assertNotIn(PAYOFF_STEP, [s[0] for s in steps])
        self.assertEqual(lasts, {POSE_11_STEP, POSE_26_STEP})

    def test_the_hot_springs_source_cites_the_stock_steps(self):
        text = SOURCE.read_text(encoding="utf-8")
        self.assertIn("#define G_POSE_11 0x474B50u", text)
        self.assertIn("#define A_BATH_RED 0x7D", text)
        self.assertNotIn("0x455880 (behaviour 0x4B)", text, "0x455880 is Getting out of the rain, not Bathing")


TEXT_DANCE, TEXT_RELAX = "T4BB", "T4DF"
DISLIKE_DANCE, DISLIKE_TALK, DISLIKE_RELAX = 0x28, 0x38, 2


@unittest.skipIf(_skip(), _skip() or "")
class ShowDislikes(_Base):
    """The owner, 2026-12-06: Heathens skip dancing, chatting and relaxing when they dislike them, like stock
    believers.  The adult chooser 0x46A8BC asks only the chooser's own dislikes (+0x1F68, 0x464F90): Dancing
    (0x4575D0) never on 0x28, the talk (0x4598A0) never on 0x38, Relaxing (0x459790) never on 2.  The exe asks for
    0x38 nowhere else, so a partner who dislikes talking still listens.  No likes boost: stock has none."""

    def _counts(self, dislikes=(4, 5, 6), partner_dislikes=(4, 5, 6), count: int = 1200) -> dict:
        camp = Camp(options=FREE)                           # half out (Dancing, Relaxing), half at the camp (a chat)
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        for k in range(12):                               # each partner listens once (see the seven texts test)
            camp.put32(camp.villager(4 + k, dislikes=partner_dislikes) + BEHAVIOUR, 0x9C)
        r = camp.villager(3, dislikes=dislikes)
        got = {"dance": 0, "relax": 0, "chat": 0}
        for text, _ in self.picks(camp, r, count, untrained=True):
            if text == TEXT_DANCE:
                got["dance"] += 1
            elif text == TEXT_RELAX:
                got["relax"] += 1
            elif talk(text):
                got["chat"] += 1
        return got

    def test_the_stock_chooser_gates(self):
        for at, push in ((0x46A936, b"\x6A\x28"), (0x46A96E, b"\x6A\x38"), (0x46A9D6, b"\x6A\x02")):
            with self.subTest(at=hex(at)):
                self.assertEqual(_stock_bytes(at, 2), push)
                self.assertEqual(_stock_bytes(at + 2, 6)[:2], b"\x8D\x88", "lea ecx, [eax + 0x1F68]: the dislikes")
                self.assertEqual(_stock_bytes(at + 2, 6)[2:], (0x1F68).to_bytes(4, "little"))

    def test_a_heathen_who_likes_or_minds_nothing_dances_relaxes_and_chats(self):
        got = self._counts()
        self.assertGreater(got["dance"], 0, got)
        self.assertGreater(got["relax"], 0, got)
        self.assertGreater(got["chat"], 0, got)

    def test_a_heathen_who_dislikes_dancing_never_dances(self):
        got = self._counts(dislikes=(DISLIKE_DANCE, 5, 6))
        self.assertEqual(got["dance"], 0, got)
        self.assertGreater(got["relax"] + got["chat"], 0, got)

    def test_a_heathen_who_dislikes_relaxing_never_relaxes(self):
        got = self._counts(dislikes=(DISLIKE_RELAX, 5, 6))
        self.assertEqual(got["relax"], 0, got)
        self.assertGreater(got["dance"] + got["chat"], 0, got)

    def test_a_heathen_who_dislikes_talking_never_starts_a_chat(self):
        got = self._counts(dislikes=(DISLIKE_TALK, 5, 6))
        self.assertEqual(got["chat"], 0, got)
        self.assertGreater(got["dance"] + got["relax"], 0, got)

    def test_a_partner_who_dislikes_talking_still_listens(self):
        """Stock never asks the talk's partner (0x46A976 is the exe's only check of 0x38)."""
        self.assertGreater(self._counts(partner_dislikes=(DISLIKE_TALK, 5, 6))["chat"], 0)


DROP, DROP_SITE, DROP_SITE_STOCK = 0x443BF0, 0x443D1A, bytes.fromhex("83BEFC1C00000C752A")
ORANGE, RED, CURE_MARK = 0x1CED, 0x1CEE, 0x1C54
WAITS, CURES, TALKS = 6, 0x26, 0x27


@unittest.skipIf(_skip(), _skip() or "")
class DropCure(_Base):
    """The owner, 2026-12-04: "oh and believers cure sickness from heathens before speaking to them", then "manual
    drop only for curing sick heathens"; the coordinator: "the drop cure matches stock. A drop cures only the sick
    colors that stock cures for believers; nothing extra"; "Puzzle heathens = vanilla game".  The game's own drop
    handler 0x443BF0 runs a believer dropped on a Heathen (the target lookup 0x470450 and the action setter 0x465580
    stood in for: the setter records which action each villager is given)."""

    def camp(self, **kw) -> Camp:
        camp = Camp(**kw)
        camp.actions = []
        camp.target = 0
        camp.stub(0x470450, lambda p: (camp.target, 16))
        camp.scene = camp.alloc(0x100)
        return camp

    def drop(self, camp: Camp, believer: int, heathen: int) -> list[tuple[int, int]]:
        camp.actions = []
        camp.target = heathen
        # (again each drop: drag_cure stands in for the same setter)
        camp.stub(0x465580, lambda p: (camp.actions.append((p.reg("ecx"), p.arg(0))), (0, 8))[1])
        self.assertEqual(camp.call(DROP, [believer], ecx=camp.scene) & 0xFF, 1, "the drop is handled")
        return camp.actions

    def heathen(self, camp: Camp, index: int, *, sick: bool, kind: str = "blue", role: int = 0) -> int:
        record = camp.villager(index, role=role)
        camp.write(record + SICK, b"\x01" if sick else b"\x00")
        camp.write(record + ORANGE, b"\x01" if kind == "orange" else b"\x00")
        camp.write(record + RED, b"\x01" if kind == "red" else b"\x00")
        return record

    def test_a_drop_on_a_sick_heathen_cures_first_and_the_next_drop_talks(self):
        camp = self.camp()
        self.assertEqual(camp.read(DROP_SITE, 1), b"\xE9")
        believer = camp.villager(1, heathen=False, skills=(0, 0, 80, 0, 0, 0), dislikes=(7, 8, 9))
        for role in (0, 5, 11):
            with self.subTest(role=role):
                heathen = self.heathen(camp, 2, sick=True, role=role)
                self.assertEqual(self.drop(camp, believer, heathen), [(heathen, WAITS), (believer, CURES)],
                                 "the believers' own drop cure (0x443DB6): the Heathen waits, the believer cures")
                self.assertEqual(camp.u32(believer + CURE_MARK), 9)
                cured = camp.u32(PEOPLE_CURED)
                camp.drag_cure(believer, heathen)
                self.assertFalse(camp.sick(heathen), "the game's own cure 0x468C10 cures the Heathen")
                self.assertEqual(camp.u32(PEOPLE_CURED), cured, "a Heathen's cure never counts")
                self.assertEqual(self.drop(camp, believer, heathen), [(heathen, WAITS), (believer, TALKS)],
                                 "now well: the stock talk")

    def test_a_well_heathen_is_talked_to_as_in_the_stock_game(self):
        camp = self.camp()
        believer, heathen = camp.villager(1, heathen=False), self.heathen(camp, 2, sick=False)
        self.assertEqual(self.drop(camp, believer, heathen), [(heathen, WAITS), (believer, TALKS)])

    def test_every_other_heathen_is_as_the_stock_game(self):
        """Masked Heathens (orange, red: nothing extra, the stock drop does nothing), the Heathen Doctor (12: his own
        stock cure), the Chief, the Masters and the Mommy (13..17), sick or well: exactly what the stock
        drop handler does with them (the companion installed without the row: its site holds the stock bytes)."""
        cases = [(kind, role, sick) for kind in ("blue", "orange", "red") for role in (0, 12, 13, 14, 15, 16, 17)
                 for sick in (False, True)]
        for kind, role, sick in cases:
            if kind == "blue" and role == 0 and sick:
                continue                                   # the one this rule changes (above)
            with self.subTest(kind=kind, role=role, sick=sick):
                stock = self.camp(row=False)
                self.assertEqual(stock.read(DROP_SITE, 9), DROP_SITE_STOCK)
                sb, sh = stock.villager(1, heathen=False), self.heathen(stock, 2, sick=sick, kind=kind, role=role)
                want = [(sh - stock.record(0) if a == sh else -1, act) for a, act in self.drop(stock, sb, sh)]
                camp = self.camp()
                b, h = camp.villager(1, heathen=False), self.heathen(camp, 2, sick=sick, kind=kind, role=role)
                got = [(h - camp.record(0) if a == h else -1, act) for a, act in self.drop(camp, b, h)]
                self.assertEqual(got, want)

    def test_without_the_row_a_sick_heathen_is_talked_to(self):
        camp = self.camp(row=False)
        believer, heathen = camp.villager(1, heathen=False), self.heathen(camp, 2, sick=True)
        self.assertEqual(self.drop(camp, believer, heathen), [(heathen, WAITS), (believer, TALKS)])

    def test_no_believer_cures_a_heathen_unasked(self):
        """The healer's patient finder 0x470B40 takes believers only (`cmp byte [esi+0x1CEC], 0; jne` at
        0x470B7F); nothing of ours is written there."""
        camp = self.camp()
        stock = stock_path(5).read_bytes()
        self.assertEqual(camp.read(0x470B76, 0x12), stock[Camp._file_offset(stock, 0x470B76):][:0x12])
        self.assertEqual(camp.read(0x470B7F, 9), bytes.fromhex("80BEEC1C0000007523"))

    def test_other_bytes_at_the_drop_site_install_nothing(self):
        camp = Camp(spoil=(DROP_SITE + 6,))
        self.assertEqual(camp.installed, 0)
        self.assertEqual(camp.read(PICK_SITE, 8), bytes.fromhex("389AEC1C0000740D"), "all or none")

    def test_every_population_mode(self):
        big = with_requirements(5, ["vv5_population_256"])
        for mode in ("stock", "collection_progression", "immediate_fixed"):
            for rows, slots in (((), STOCK_SLOTS), (big, BIG_SLOTS)):
                with self.subTest(mode=mode, slots=slots):
                    camp = self.camp(exe=render(5, rows, mode))
                    self.assertEqual(camp.installed, 1)
                    believer = camp.villager(0, heathen=False)
                    heathen = self.heathen(camp, slots - 1, sick=True)
                    self.assertEqual(self.drop(camp, believer, heathen), [(heathen, WAITS), (believer, CURES)])

    def test_after_the_last_heathen_a_masked_heathen_is_dropped_on_as_a_blue_one(self):
        """The owner, 2026-12-07: once The Last Heathen (25) is solved, red and orange Heathens behave like blue
        ones: a drop cures a sick one first and talks to a well one, exactly as for blue; the mask stays."""
        for kind in ("orange", "red"):
            with self.subTest(kind=kind):
                camp = self.camp()
                camp.solve(25)
                believer = camp.villager(1, heathen=False, skills=(0, 0, 80, 0, 0, 0))
                heathen = self.heathen(camp, 2, sick=True, kind=kind)
                self.assertEqual(self.drop(camp, believer, heathen), [(heathen, WAITS), (believer, CURES)])
                camp.write(heathen + SICK, b"\x00")
                self.assertEqual(self.drop(camp, believer, heathen), [(heathen, WAITS), (believer, TALKS)])
                self.assertEqual(camp.read(heathen + (ORANGE if kind == "orange" else RED), 1), b"\x01")


MEET_SITE, MEET_STOCK = 0x46E32C, bytes.fromhex("8A81ED1C000084C07510")
MEET_ORANGE, MEET_RED_TEST, MEET_NONE = 0x46E346, 0x46E336, 0x46E3E0
RAIN_SITE, RAIN_STOCK = 0x46EA31, bytes.fromhex("3899ED1C00007409")
RAIN_SHELTER, RAIN_ORANGE = 0x46EA42, 0x46EA39


@unittest.skipIf(_skip(), _skip() or "")
class MasksAfterTheLastHeathen(_Base):
    """The owner, 2026-12-07: "the replacements for puzzle and chief heathens = same masks as the real ones, behavior
    = like blue heathens", then "same for any red and orange heathens. both these rules only take effect after The
    Last Heathen is complete".  The meeting 0x46E2E0's mask test (0x46E32C) and the rain's shelter test (0x46EA31)
    run from their sites to where they lead (each target stood in for); the masks are never written."""

    def _where(self, camp: Camp, site: int, targets: dict[int, str], record: int) -> str:
        went: list[str] = []
        for va, name in targets.items():
            camp.stub(va, lambda p, name=name: (went.append(name), (0, 0))[1])
        camp.call(site, [], ecx=record, regs={"ebx": 0})
        return went[0]

    def _meet(self, camp: Camp, record: int) -> str:
        return self._where(camp, MEET_SITE, {MEET_ORANGE: "chase", MEET_RED_TEST: "red test", MEET_NONE: "none"},
                           record)

    def _rain(self, camp: Camp, record: int) -> str:
        return self._where(camp, RAIN_SITE, {RAIN_SHELTER: "shelter", RAIN_ORANGE: "orange"}, record)

    def _masked(self, camp: Camp, kind: str) -> int:
        r = camp.villager(2)
        camp.write(r + ORANGE, b"\x01" if kind == "orange" else b"\x00")
        camp.write(r + RED, b"\x01" if kind == "red" else b"\x00")
        return r

    def test_the_sites_hold_our_branches_and_other_bytes_install_nothing(self):
        camp = Camp()
        self.assertEqual((camp.read(MEET_SITE, 1), camp.read(RAIN_SITE, 1)), (b"\xE9", b"\xE9"))
        for site in (MEET_SITE + 2, RAIN_SITE + 2):
            with self.subTest(site=hex(site)):
                spoiled = Camp(spoil=(site,))
                self.assertEqual(spoiled.installed, 0)
                self.assertEqual(spoiled.read(PICK_SITE, 8), bytes.fromhex("389AEC1C0000740D"), "all or none")

    def test_before_the_last_heathen_every_mask_is_as_stock(self):
        for kind in ("blue", "orange", "red"):
            with self.subTest(kind=kind):
                stock, camp = Camp(row=False), Camp()
                self.assertEqual((stock.read(MEET_SITE, 10), stock.read(RAIN_SITE, 8)), (MEET_STOCK, RAIN_STOCK))
                for puzzle in range(32):
                    if puzzle != 25:
                        camp.solve(puzzle)                 # every other puzzle solved: still stock
                self.assertEqual(self._meet(camp, self._masked(camp, kind)),
                                 self._meet(stock, self._masked(stock, kind)))
                self.assertEqual(self._rain(camp, self._masked(camp, kind)),
                                 self._rain(stock, self._masked(stock, kind)))
                self.assertEqual(self._meet(camp, self._masked(camp, kind)),
                                 {"blue": "red test", "orange": "chase", "red": "red test"}[kind])
                self.assertEqual(self._rain(camp, self._masked(camp, kind)),
                                 "orange" if kind == "orange" else "shelter")

    def test_after_the_last_heathen_every_mask_meets_and_shelters_as_blue(self):
        for kind in ("blue", "orange", "red"):
            with self.subTest(kind=kind):
                camp = Camp()
                camp.solve(25)
                r = self._masked(camp, kind)
                self.assertEqual(self._meet(camp, r), "none", "no chase, no scare")
                self.assertEqual(self._rain(camp, r), "shelter")
                self.assertEqual((camp.read(r + ORANGE, 1), camp.read(r + RED, 1)),
                                 (b"\x01" if kind == "orange" else b"\x00", b"\x01" if kind == "red" else b"\x00"),
                                 "the mask is never changed")

    def test_a_believer_is_never_read_blue_by_us(self):
        camp = Camp()
        camp.solve(25)
        believer = camp.villager(2, heathen=False)
        self.assertEqual(self._meet(camp, believer), "red test", "only a Heathen's mask goes blue (as stock)")


# Each totem's own actions (THE TOTEMS' OWN ACTIONS GO ON): the puzzle that tears it down and its texts.  The
# Knowing Totem has none left: its Heathens only guarded (the owner, 2026-12-06: no guarding once solved).
HUNGRY_TOTEM, KNOWING_TOTEM = 3, 4
TOTEM_OWN = {PAIN_TOTEM: {TEXT_CHANT}, HUNGRY_TOTEM: {TEXT_DEVOUR}}
# Where the stock totem guards walk (0x462F40: areas 0x4D / 0x4E; 0x463010: 0x4F / 0x50).
GUARD_AREAS = (0x4D, 0x4E, 0x4F, 0x50)
PUZZLE_OF_ROLE = {12: 1, 13: 16, 14: 13, 15: 9, 16: 5, 17: 17}


@unittest.skipIf(_skip(), _skip() or "")
class TotemsAndPuzzleReplacements1206(_Base):
    """The owner's two Heathen Life rules: (a) "Heathens' totem actions continue at about 25-30% of their usual
    frequency after the totems are destroyed" -- and never at that rate while a totem stands, when its actions are
    the stock Heathen AI's; (b) "Puzzle replacements get Heathen Life after their puzzle is solved" -- and a puzzle
    Heathen whose own puzzle is unsolved stays the stock game's whatever else is solved."""

    def test_each_totems_actions_wait_for_that_totem_alone(self):
        for totem, own in TOTEM_OWN.items():
            with self.subTest(totem=totem):
                camp = Camp(options=OUT_FREE)
                camp.solve(totem)
                r = camp.villager(3)
                seen: set[str] = set()
                for text, steps in self.picks(camp, r, 2500):
                    if text not in TOTEM_TEXTS:
                        continue
                    self.assertIn(text, own, "only the actions of the totem that is down")
                    seen.add(text)
                    if seen == own:
                        break
                self.assertEqual(seen, own)

    def test_no_guard_duty_once_the_hungry_or_knowing_totem_is_solved(self):
        """The owner, 2026-12-06: "after a totem's puzzle is solved, heathens no longer need to guard the place
        associated with them or repair the totem or things like that".  With the Hungry (3), Knowing (4), Pain (11)
        and Rainbow (12) Totems solved: never "Guarding a totem / the noni / the lab" and no look that heads for the
        totem guards' areas (0x4D..0x50), while health chanting, devouring noni and the Heathens' own bath (a red mask
        sends it to area 0x7D) still come up."""
        camp = Camp(options=OUT_FREE)
        for puzzle in (HUNGRY_TOTEM, KNOWING_TOTEM, PAIN_TOTEM, 12):
            camp.solve(puzzle)
        r = camp.villager(3)
        camp.write(r + RED, b"\x01")
        seen: set[str] = set()
        for text, steps in self.picks(camp, r, 3000):
            self.assertNotIn(text, GUARD_TEXTS, "no guard duty once solved")
            walks = self.walks(steps)
            if walks:
                self.assertNotIn(_cell_area(*walks[0][1:]), GUARD_AREAS, (text, "a totem guard's round"))
            if text in TOTEM_TEXTS:
                seen.add(text)
            elif text == TEXT_BATH and walks and _cell_area(*walks[0][1:]) == 0x7D:
                seen.add("totem bath")
        self.assertEqual(seen, TOTEM_TEXTS | {"totem bath"}, "chanting, devouring noni and bathing go on")

    def test_no_totem_is_repaired_once_its_puzzle_is_solved(self):
        """"Repairing a totem" (Building practice, 0x341) only ever heads for a totem still standing: with every
        totem solved but the Blocking Totem (7) it goes there alone, and with all five solved it never comes up."""
        for solved in ((3, 4, 11, 12), (3, 4, 7, 11, 12)):
            with self.subTest(solved=solved):
                camp = Camp(options=OUT_FREE)
                for puzzle in solved:
                    camp.solve(puzzle)
                r = camp.villager(3, skills=(0, 0, 0, 0, 80.0, 0))
                fixes = []
                for text, steps in self.picks(camp, r, 800):
                    if text == TEXT_FIX_TOTEM:
                        fixes.append(self.walks(steps)[0][1:])
                standing = [TOTEM_AREAS[p] for p in TOTEM_AREAS if p not in solved]
                if standing:
                    self.assertTrue(fixes, "a standing totem is still repaired")
                for x, y in fixes:
                    self.assertTrue(any(_inside(self.areas[a], x, y) for a in standing), "only a totem still standing")

    def test_with_every_totem_standing_no_totem_action_whatever_else_is_open(self):
        camp = Camp(options=OUT_FREE)
        for puzzle in (2, 5, 10, 14):                       # every place but the totems' puzzles
            camp.solve(puzzle)
        r = camp.villager(3)
        texts = {t for t, _ in self.picks(camp, r, 1500)}
        self.assertFalse(texts & TOTEM_TEXTS, "while a totem stands its actions are the stock Heathen AI's")

    def test_a_downed_totems_action_runs_at_a_quarter_to_three_tenths_of_its_stock_share(self):
        """Health chanting was 2 of the stock camp's 28 Heathens (0x4249B0: role 4 x2): once the Pain Totem is down
        an adult chants on 27% of that share of their picks, 25-30% by the owner's rule."""
        camp = Camp(options=OUT_FREE)
        camp.solve(PAIN_TOTEM)
        r = camp.villager(3)
        picks = 3000
        chants = sum(t == TEXT_CHANT for t, _ in self.picks(camp, r, picks))
        rate = chants / picks / (2 / 28)
        self.assertGreaterEqual(rate, 0.20, rate)
        self.assertLessEqual(rate, 0.35, rate)

    def test_an_unsolved_puzzle_heathen_is_never_ordinary_whatever_else_is_solved(self):
        for role, own in PUZZLE_OF_ROLE.items():
            with self.subTest(role=role):
                camp = Camp(options=OUT_FREE)
                for puzzle in range(32):
                    if puzzle != own:
                        camp.solve(puzzle)
                camp.put32(FOOD, 0)
                camp.put32(MEDICINE, 3)
                r = camp.villager(3, role=role, health=25, skills=(30.0,) * 6, likes=(LEARNING, 2, 3))
                before = camp.read(r + SKILLS, 24)
                self.assertEqual({t for t, _ in self.picks(camp, r, 60, advance=False)}, {""})
                self.assertEqual(camp.stock_ai, [r] * 60, "every pick the stock Heathen AI's")
                for _ in range(400):
                    camp.write(r + SICK, b"\x01")
                    answer = camp.unit(r)
                    self.assertEqual(answer & (KEEP_SICK | HE_LIFE_DIES), 0, "the stock skip; never starves")
                self.assertEqual(camp.i32(r, HEALTH), 25, "no sick or hungry health loss")
                self.assertEqual(camp.read(r + SKILLS, 24), before, "no practice")

    def test_once_its_puzzle_is_solved_a_puzzle_roles_heathen_lives_the_whole_heathen_life(self):
        """A replacement left in the role (or the Master Farmer, who is never converted): looks, the believers'
        sickness kept, practice, and the deaths of an unprotected Heathen.  The owner, 2026-12-05 and 2026-12-06:
        once the role's own puzzle is solved every one of them, the Chief (13) included, lives by the normal Heathen
        rules."""
        for role, own in PUZZLE_OF_ROLE.items():
            with self.subTest(role=role):
                camp = Camp(options=OUT_FREE)
                for puzzle in OPEN_ALL + (own,):
                    camp.solve(puzzle)
                camp.put32(MEDICINE, 3)
                r = camp.villager(3, role=role, skills=(30.0,) * 6, likes=(LEARNING, 2, 3))
                self.assertTrue({t for t, _ in self.picks(camp, r, 60)} - {""}, "Heathen Life's looks")
                camp.write(r + SICK, b"\x01")
                self.assertEqual(camp.unit(r) & KEEP_SICK, KEEP_SICK, "a sickness is kept and healed as theirs")
                camp.write(r + SICK, b"\x00")
                before = camp.read(r + SKILLS, 24)
                for _ in range(200):
                    camp.unit(r)
                    camp.write(r + SICK, b"\x00")
                self.assertNotEqual(camp.read(r + SKILLS, 24), before, "role practice")
                camp.put32(FOOD, 0)
                camp.put32(r + HEALTH, 22)
                # Even a stray HE_LIFE_HELD for a real 13-16 (Heathen Aging sends it only for the Chief before his
                # own puzzle, who never reaches here) protects nobody once the role's own puzzle is solved.
                flags = HE_LIFE_UNIT | HE_LIFE_ROW | (HE_LIFE_HELD if 13 <= role <= 16 else 0)
                died = 0
                for _ in range(400):
                    camp.write(r + SICK, b"\x00")
                    died |= camp.unit(r, flags) & HE_LIFE_DIES
                    if died:
                        break
                self.assertEqual(died, HE_LIFE_DIES, "every later holder, the Chief too, starves as a normal Heathen")

    def test_a_solved_chief_retires_like_any_elder(self):
        """The owner, 2026-12-06: "after the solve and the chief's puzzle is done, they can be an ordinary heathen
        too, of any sex".  Past the game's elder age (1,000 at Medicine 1, 0x46F790) the Chief whose own puzzle (16)
        is solved has retired as any elder: leisure, no job's place or totem action.  A younger solved Chief still
        works and takes the totems' actions."""
        work = {TEXT_LAB} | set(PRACTICE.values())
        for kind, age in (("elder Chief", 1200), ("ordinary elder", 1200), ("younger Chief", 600)):
            with self.subTest(kind=kind):
                camp = Camp(options=OUT_FREE)
                for puzzle in OPEN_ALL + (16, PAIN_TOTEM, HUNGRY_TOTEM):
                    camp.solve(puzzle)
                r = camp.villager(3, age=age, role=0 if kind == "ordinary elder" else 13,
                                  skills=(0, 0, 0, 80.0, 0, 0))
                texts = {t for t, _ in self.picks(camp, r, 1200)}
                self.assertTrue(texts - {""}, ("Heathen Life's looks", texts))
                if age >= 1000:
                    self.assertFalse(texts & (work | TOTEM_TEXTS), ("retired: leisure only", texts))
                else:
                    self.assertTrue(texts & work, ("a job's place", texts))
                    self.assertTrue(texts & TOTEM_TEXTS, ("the totems' actions", texts))

    def test_the_chief_is_stock_until_his_own_puzzle_whatever_else_is_solved(self):
        """Each puzzle Heathen's own puzzle decides (the owner, 2026-12-06): the Chief (13) goes with puzzle 16 only.
        Every other puzzle solved but 16: still the stock game's -- no look, no health change, no death; 16 solved
        alone: the ordinary Heathen Life."""
        for solved in (tuple(p for p in range(32) if p != 16), (16,)):
            with self.subTest(solved=16 in solved):
                camp = Camp(options=OUT_FREE)
                for puzzle in solved:
                    camp.solve(puzzle)
                camp.put32(FOOD, 0)
                r = camp.villager(3, role=13, health=25)
                looks = {t for t, _ in self.picks(camp, r, 40, advance=False)} - {""}
                died = 0
                for _ in range(300):
                    camp.write(r + SICK, b"\x00")
                    died |= camp.unit(r) & HE_LIFE_DIES
                    if died:
                        break
                if 16 in solved:
                    self.assertTrue(looks, "the ordinary Heathen Life")
                    self.assertEqual(died, HE_LIFE_DIES, "an ordinary Heathen's death")
                else:
                    self.assertEqual(looks, set(), "the stock Heathen AI")
                    self.assertEqual((died, camp.i32(r, HEALTH)), (0, 25), "immune")


GATHER = "Gathering the tribe"
TRIBE_GATHERING, STORY_TOLD = 27, 28                    # parentage_export.c KIND_GATHERING, KIND_STORY
FAMILY_TIME, LEARNED = 29, 30                           # KIND_FAMILY, KIND_LEARNED
FAMILY = "Time with the family"
REST = "Resting at their family's place"
THEN[REST] = [REST]                                      # the rest's there-text (Labels)
MOURNED = 31                                            # parentage_export.c KIND_MOURNED
REST_SPOTS = ((1884, 1604), (1900, 1620), (1924, 1644), (1956, 1644), (1988, 1636), (2028, 1628), (2084, 1604),
              (2076, 1580))
FATHER_NAME, MOTHER_NAME = 0x1BC0, 0x1BD9
SKILL_NAMES = ("Farming", "Parenting", "Healing", "Research", "Building", "Devotion")
PARENTAGE_MODULE = 0x72000000
TEXT_STORY = "T18E"


class _Together(_Base):
    """The helpers of the tribe-together tests (section 6)."""

    def _camp(self) -> Camp:
        camp = Camp(options=FREE)
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        return camp

    def _at_camp(self, camp: Camp, index: int, **kw) -> int:
        r = camp.villager(index, **kw)
        camp.put32(r + BEHAVIOUR, 0x9C)                      # in their camp wander
        return r

    def _look_only(self, steps: list, what: str) -> None:
        types = [s[0] for s in steps]
        for kind in LOOK_ONLY_NEVER:
            self.assertNotIn(kind, types, what)

    def _idle(self, camp: Camp, records: list[int]) -> None:
        """Each record's look has ended and it is back in its camp wander: its own pick in the rain (the picker
        forgets its last outing, then gives the stock AI) with an empty queue."""
        camp.put32(WEATHER, 2)
        for r in records:
            camp.write(r, bytes(STEP * STEPS))
            camp.pick(r)
            camp.put32(r + BEHAVIOUR, 0x9C)
            camp.write(r + DOING, bytes(0x27))
        camp.put32(WEATHER, 0)


@unittest.skipIf(_skip(), _skip() or "")
class TribeTogether(_Together):
    """The owner, 2026-12-12 (docs/wip/heathen-tribe-plan.md gaps 5 and 9): retired elders tell stories at the camp,
    and the Chief now and then gathers the tribe at the camp for a dance, a story or a meal.  Look-only, Heathens
    only, the puzzle Chief never."""

    def test_a_retired_elder_tells_a_story_at_the_camp(self):
        camp = self._camp()
        elder = camp.villager(3, age=1400, skills=(50.0,) * 6)
        child = self._at_camp(camp, 5, age=200)
        adult = self._at_camp(camp, 6)
        believer = self._at_camp(camp, 7, heathen=False, age=200)
        before = camp.snapshot([(elder, STRIDE), (child, STRIDE), (adult, STRIDE)])
        for _ in range(600):
            self._idle(camp, [child, adult])
            text, steps = self.picks(camp, elder, 1)[0]
            if text.startswith(TEXT_STORY + " to "):
                break
        else:
            self.fail("no elder's story")
        self.assertEqual(text, TEXT_STORY + " to V5", "Telling a story to the first listener: a child first")
        self._look_only(steps, "the teller")
        self.assertFalse(self.walks(steps), "told where the elder stands: at the camp")
        self.assertEqual(camp.cstring(child + DOING), TEXT_LISTEN)
        listeners = [r for r in (child, adult) if camp.cstring(r + DOING) == TEXT_LISTEN]
        for r in listeners:
            self._look_only(camp.steps(r), "a listener")
            self.assertEqual(len(self.walks(camp.steps(r))), 1, "one walk up beside the elder")
        self.assertNotIn(believer, camp.stopped, "never a believer")
        self.assertEqual([camp.skill(elder, k) for k in range(6)], [50.0] * 6, "a retired elder practises nothing")
        self.assertEqual(camp.snapshot([(elder, STRIDE), (child, STRIDE), (adult, STRIDE)]), before)

    def test_a_younger_adult_never_takes_the_elders_story(self):
        camp = self._camp()
        r = camp.villager(3, age=600)
        child = self._at_camp(camp, 5, age=200)
        adult = self._at_camp(camp, 6)
        stories = 0
        for _ in range(1200):
            self._idle(camp, [child, adult])
            text, steps = self.picks(camp, r, 1)[0]
            if text.startswith(TEXT_STORY + " to "):
                stories += 1
                # a younger adult's story is the Parenting story at the story spot, or the talk: each walks there
                self.assertTrue(self.walks(steps), "only a retired elder tells a story where they stand")
        self.assertTrue(stories)

    def _gathering(self, camp: Camp, chief: int, guests: list[int], count: int = 300,
                   flags: int = HE_LIFE_UNIT | HE_LIFE_ROW) -> tuple[list, int]:
        """Picks of the Chief (one unit with `flags` before each) until a gathering; (its steps, picks taken)."""
        for n in range(count):
            camp.unit(chief, flags)
            camp.write(chief + SICK, b"\x00")
            camp.clock += PICK_GAP_MS
            camp.write(chief, bytes(STEP * STEPS))
            camp.write(chief + DOING, bytes(0x27))
            self._idle(camp, guests)
            camp.pick(chief)
            if camp.cstring(chief + DOING) == GATHER:
                return camp.steps(chief), n + 1
        return [], count

    def test_a_solved_chief_gathers_the_tribe_for_a_dance_a_story_or_a_meal(self):
        kinds = set()
        camp = self._camp()
        camp.solve(16)
        chief = camp.villager(3, role=13)
        guests = [self._at_camp(camp, i) for i in (4, 5, 6)]
        elder = self._at_camp(camp, 8, age=1400)
        believer = self._at_camp(camp, 9, heathen=False)
        before = camp.snapshot([(r, STRIDE) for r in [chief, elder] + guests])
        for _ in range(6):
            steps, taken = self._gathering(camp, chief, guests + [elder])
            self.assertTrue(steps, "a gathering within 300 units")
            if not kinds:
                self.assertGreaterEqual(taken, 60, "the first not before 60 units (6 hours) of the Chief's")
            self._look_only(steps, "the Chief")
            self.assertFalse(self.walks(steps), "the Chief calls where they stand")
            joined = {camp.cstring(r + DOING) for r in guests if camp.cstring(r + DOING)}
            self.assertTrue(joined, "guests joined")
            if joined <= {"T4BB with V3"}:
                kinds.add("dance")
            elif joined <= {"T4C4 with V3"}:
                kinds.add("meal")
            else:
                self.assertEqual(joined, {TEXT_LISTEN}, joined)
                self.assertEqual(camp.cstring(elder + DOING), "T18E", "the eldest retired elder tells it")
                kinds.add("story")
            for r in guests:
                if camp.cstring(r + DOING):
                    self._look_only(camp.steps(r), "a guest")
            self.assertNotIn(believer, camp.stopped, "never a believer")
            self.assertEqual(camp.snapshot([(r, STRIDE) for r in [chief, elder] + guests]), before)
            # the next gathering is again 60 units or more away
            steps, taken = self._gathering(camp, chief, guests + [elder], count=59)
            self.assertFalse(steps, "a second gathering too soon")
        self.assertGreaterEqual(len(kinds), 2, kinds)

    def test_the_chief_for_show_gathers_and_the_puzzle_chief_never(self):
        camp = self._camp()
        show = camp.villager(3)                               # held: the Chief for show (HE_LIFE_HELD)
        guests = [self._at_camp(camp, i) for i in (4, 5, 6)]
        steps, _ = self._gathering(camp, show, guests, flags=HE_LIFE_UNIT | HE_LIFE_ROW | HE_LIFE_HELD)
        self.assertTrue(steps, "the Chief for show gathers the tribe")
        camp = self._camp()                                   # puzzle 16 unsolved: the stock Chief
        real = camp.villager(3, role=13)
        guests = [self._at_camp(camp, i) for i in (4, 5, 6)]
        steps, _ = self._gathering(camp, real, guests)
        self.assertFalse(steps, "the puzzle Chief keeps the stock life")
        self.assertTrue(all(camp.u32(r + BEHAVIOUR) == 0x9C for r in guests), "nobody called")

    def test_an_ordinary_heathen_never_gathers_and_too_few_wait(self):
        camp = self._camp()
        r = camp.villager(3)
        guests = [self._at_camp(camp, i) for i in (4, 5, 6)]
        steps, _ = self._gathering(camp, r, guests)
        self.assertFalse(steps, "only the Chief gathers")
        camp = self._camp()
        camp.solve(16)
        chief = camp.villager(3, role=13)
        guests = [self._at_camp(camp, 4)]
        steps, _ = self._gathering(camp, chief, guests)
        self.assertFalse(steps, "one guest is not a gathering")

    def _log(self, camp: Camp) -> list[tuple[int, int, str]]:
        """"VVFP Parentage Export.dll" as the companion finds it, its WriteVillageWideRecord recorded:
        (game, kind, lines)."""
        records: list[tuple[int, int, str]] = []
        write = camp.alloc(16)
        camp.write(write, b"\xC3")
        camp.stub(write, lambda p: (records.append((p.arg(0), p.arg(1), p.cstring(p.arg(2)))), (1, 12))[1])
        camp.api_handlers["LoadLibraryExW"] = lambda p: (
            PARENTAGE_MODULE if p.wstring(p.arg(0)).endswith("\\VVFP Parentage Export.dll") else 0, 12)
        camp.api_handlers["GetProcAddress"] = lambda p: (
            write if p.arg(0) == PARENTAGE_MODULE and p.cstring(p.arg(1)) == "WriteVillageWideRecord" else 0, 8)
        return records

    def test_an_elders_story_is_logged(self):
        camp = self._camp()
        log = self._log(camp)
        elder = camp.villager(3, age=1400)
        child = self._at_camp(camp, 5, age=200)
        adult = self._at_camp(camp, 6)
        for _ in range(600):
            self._idle(camp, [child, adult])
            text, _steps = self.picks(camp, elder, 1)[0]
            if text.startswith(TEXT_STORY + " to "):
                break
        else:
            self.fail("no elder's story")
        listeners = ", ".join(f"V{i}" for i, r in ((5, child), (6, adult)) if camp.cstring(r + DOING) == TEXT_LISTEN)
        self.assertEqual(log, [(5, STORY_TOLD, "  Faction: Heathen\n  Told by: V3\n  Listened: " + listeners
                                + "\n  Changed by: Heathen Tribe Expansion and Evolution\n")])

    def test_each_gathering_is_logged_and_an_elders_story_keeps_to_the_cap(self):
        """One "Tribe gathering" record each: who led, the kind, who joined.  An elder who tells the gathering's
        story is one of the gathered (Codex, #1005): with 8 Heathens (a quarter is 2), the elder and one listener."""
        camp = self._camp()
        log = self._log(camp)
        camp.solve(16)
        chief = camp.villager(3, role=13)
        guests = [self._at_camp(camp, i) for i in (4, 5, 6, 7, 9, 10)]
        elder = self._at_camp(camp, 8, age=1400)
        kinds: set[str] = set()
        for _ in range(12):
            del log[:]
            steps, _ = self._gathering(camp, chief, guests + [elder])
            self.assertTrue(steps, "a gathering within 300 units")
            self.assertEqual(len(log), 1, log)
            game, kind, lines = log[0]
            self.assertEqual((game, kind), (5, TRIBE_GATHERING))
            fields = dict(line.split(": ", 1) for line in lines.strip("\n").split("\n"))
            self.assertEqual(fields["  Faction"], "Heathen")
            self.assertEqual(fields["  Led by"], "V3")
            self.assertEqual(fields["  Changed by"], "Heathen Tribe Expansion and Evolution")
            self.assertTrue(lines.endswith("  Changed by: Heathen Tribe Expansion and Evolution\n"))
            joined = fields["  Joined"].split(", ")
            self.assertEqual(sorted(joined), sorted(f"V{i}" for i, r in zip((4, 5, 6, 7, 9, 10), guests)
                                                    if camp.cstring(r + DOING)), "every guest, nobody else")
            kinds.add(fields["  Kind"])
            if "  Told by" in fields:
                self.assertEqual(fields["  Kind"], "Story")
                self.assertEqual(fields["  Told by"], "V8")
                self.assertEqual(len(joined), 1, "the elder and one listener: a quarter of 8")
            else:
                self.assertLessEqual(len(joined), 2, "a quarter of 8")
            if "Story" in kinds and len(kinds) >= 2:
                break
        self.assertIn("Story", kinds)
        self.assertLessEqual(kinds, {"Dance", "Story", "Meal"})


@unittest.skipIf(_skip(), _skip() or "")
class SharedMeals(_Together):
    """The owner, 2026-12-12 (plan gap 3A): shared meals "the game's way" -- of the believers' meal payoff 0x57
    (0x46CEF6) only the health: nothing at 100 health or with no food; else a point of health on 1 roll in 2.  Never
    any food (the owner, 2026-12-12: "Heathen meals = 0 food", "Everything heathens do never takes any resource"),
    never the Meals statistic, never more of the game's rand."""

    def _meals(self, camp: Camp, r: int, guests: list[int], count: int = 400) -> list[tuple[str, int, int]]:
        """(text, food taken, health gained) of each meal among `count` picks."""
        out = []
        self.meal_rand = set()                              # the game's rand drawn by each meal pick
        for _ in range(count):
            self._idle(camp, guests)
            food, health, rand = camp.u32(FOOD), camp.i32(r, HEALTH), camp.rand_calls
            text, _ = self.picks(camp, r, 1, advance=False)[0]
            if text == TEXT_EATING or text.startswith("T4C4 with "):
                out.append((text, food - camp.u32(FOOD), camp.i32(r, HEALTH) - health))
                self.meal_rand.add(camp.rand_calls - rand)
        return out

    def test_a_meal_never_takes_food_and_sometimes_heals(self):
        camp = self._camp()
        r = camp.villager(3, health=50)
        meals = self._meals(camp, r, [])
        self.assertTrue(meals)
        self.assertEqual({taken for _, taken, _ in meals}, {0}, "no food, ever")
        gains = [gain for _, _, gain in meals]
        self.assertEqual(set(gains) - {0, 1}, set())
        self.assertTrue(0 in gains and 1 in gains, "a point of health on about half the meals")
        eating = self.meal_rand
        full = self._camp()
        self._meals(full, full.villager(3, health=100), [])
        self.assertEqual(eating, self.meal_rand, "eating draws the game's rand no more than a meal that eats nothing")

    def test_no_food_taken_at_full_health_or_from_an_empty_store(self):
        for health, food in ((100, 4000), (50, 0)):
            with self.subTest(health=health, food=food):
                camp = self._camp()
                camp.put32(FOOD, food)
                r = camp.villager(3, health=health)
                meals = self._meals(camp, r, [])
                self.assertTrue(meals)
                self.assertEqual(camp.u32(FOOD), food)
                self.assertEqual(camp.i32(r, HEALTH), health)

    def test_a_shared_meal_takes_no_food_for_any_guest(self):
        camp = self._camp()
        r = camp.villager(3, health=100)                      # full: the host takes nothing
        guests = [self._at_camp(camp, i, health=50) for i in (4, 5)]
        believer = self._at_camp(camp, 7, heathen=False)
        shared = [m for m in self._meals(camp, r, guests) if m[0].startswith("T4C4 with ")]
        self.assertTrue(shared, "a shared meal")
        text, taken, _ = shared[0]
        self.assertIn(text, ("T4C4 with V4", "T4C4 with V5"))
        self.assertEqual(taken, 0, "no food for any guest")
        self.assertEqual(camp.u32(FOOD), 4000)
        self.assertNotIn(believer, camp.stopped, "never a believer")


class _Kin(_Together):
    """Heathen Aging's couples, Parentage Export's log and the records' parent fields, as the family tests need them."""

    def _family(self, camp: Camp, couples: dict[int, int]) -> list[tuple[int, int, str]]:
        """Heathen Aging's couples (record index -> partner's) and Parentage Export's WriteVillageWideRecord, as the
        companion finds them; the records written: (game, kind, lines)."""
        records: list[tuple[int, int, str]] = []
        couple, write = camp.alloc(16), camp.alloc(16)
        camp.write(couple, b"\xC3")
        camp.write(write, b"\xC3")
        camp.stub(couple, lambda p: (couples.get(p.arg(0), -1) & 0xFFFFFFFF, 4))
        camp.stub(write, lambda p: (records.append((p.arg(0), p.arg(1), p.cstring(p.arg(2)))), (1, 12))[1])
        camp.api_handlers["GetModuleHandleA"] = lambda p: (
            0x400000 if p.arg(0) == 0 else AGING_MODULE if p.cstring(p.arg(0)) == "VVFP Heathen Aging.dll" else 0, 4)
        camp.api_handlers["LoadLibraryExW"] = lambda p: (
            PARENTAGE_MODULE if p.wstring(p.arg(0)).endswith("\\VVFP Parentage Export.dll") else 0, 12)
        exports = {(AGING_MODULE, "VvfpHeathenAgingCoupleOf"): couple,
                   (PARENTAGE_MODULE, "WriteVillageWideRecord"): write}
        camp.api_handlers["GetProcAddress"] = lambda p: (exports.get((p.arg(0), p.cstring(p.arg(1))), 0), 8)
        return records

    @staticmethod
    def _child_of(camp: Camp, child: int, parent_index: int, mother: bool = False) -> None:
        camp.write(child + (MOTHER_NAME if mother else FATHER_NAME), f"V{parent_index}".encode() + b"\0")


@unittest.skipIf(_skip(), _skip() or "")
class Families(_Kin):
    """The owner, 2026-12-12 (docs/wip/heathen-tribe-plan.md gaps 1 and 2): family time at the camp, and a child going
    along with a parent to a job and slowly learning that skill.  Look-only but for the child's own skill, Heathens
    only, logged."""

    def test_family_time_brings_the_partner_and_the_children_only(self):
        camp = self._camp()
        log = self._family(camp, {3: 4, 4: 3})
        parent = camp.villager(3)
        partner = self._at_camp(camp, 4, sex=1)
        son = self._at_camp(camp, 5, age=200)
        daughter = self._at_camp(camp, 6, age=200)
        other = self._at_camp(camp, 7, age=200)
        baby = self._at_camp(camp, 8, age=20)
        grown = self._at_camp(camp, 9, age=600)
        believer = self._at_camp(camp, 10, heathen=False, age=200)
        for r in (son, baby, grown, believer):
            self._child_of(camp, r, 3)
        self._child_of(camp, daughter, 4, mother=True)
        everyone = [partner, son, daughter, other, baby, grown, believer]
        before = camp.snapshot([(r, STRIDE) for r in [parent] + everyone])
        for _ in range(600):
            self._idle(camp, everyone[:-1])
            text, steps = self.picks(camp, parent, 1)[0]
            if text == FAMILY:
                break
        else:
            self.fail("no family time")
        self._look_only(steps, "the parent")
        self.assertFalse(self.walks(steps), "where the parent stands: at the camp")
        for r in (partner, son, daughter):
            self.assertEqual(camp.cstring(r + DOING), FAMILY)
            self._look_only(camp.steps(r), "family")
            self.assertEqual(len(self.walks(camp.steps(r))), 1, "one walk up to the parent")
        for r in (other, baby, grown):
            self.assertNotEqual(camp.cstring(r + DOING), FAMILY, "not this family, a nursed baby, or grown")
        self.assertNotIn(believer, camp.stopped, "never a believer")
        self.assertEqual(camp.snapshot([(r, STRIDE) for r in [parent] + everyone]), before)
        self.assertEqual(log, [(5, FAMILY_TIME, "  Faction: Heathen\n  With: V3\n  Joined: V4, V5, V6\n"
                                "  Changed by: Heathen Tribe Expansion and Evolution\n")])

    def test_nobody_at_the_camp_is_no_family_time(self):
        camp = self._camp()
        self._family(camp, {})
        parent = camp.villager(3)
        son = camp.villager(5, age=200)                       # not in the camp wander: away
        self._child_of(camp, son, 3)
        texts = [t for t, _ in self.picks(camp, parent, 300)]
        self.assertNotIn(FAMILY, texts)

    def test_a_child_goes_along_to_a_parents_job_and_slowly_learns_it(self):
        camp = Camp(options=OUT_FREE)
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        log = self._family(camp, {})
        parent = camp.villager(3, skills=(80.0, 0, 0, 0, 0, 0))
        child = self._at_camp(camp, 5, age=200)
        stranger = self._at_camp(camp, 6, age=200)
        believer = self._at_camp(camp, 7, heathen=False, age=200)
        self._child_of(camp, child, 3)
        self._child_of(camp, believer, 3)
        lessons = grown = 0
        for _ in range(3000):
            self._idle(camp, [child, stranger])
            del log[:]
            camp.write(child + SKILLS, bytes(24))
            text, steps = self.picks(camp, parent, 1)[0]
            if not camp.cstring(child + DOING).startswith("Learning from V3"):
                self.assertFalse([k for _g, k, _l in log if k == LEARNED], "no lesson record without a lesson")
                continue
            lessons += 1
            self.assertTrue(self.walks(steps), "the parent went out to a job's place")
            walks = self.walks(camp.steps(child))
            self.assertEqual(len(walks), 2, "there and back to the camp")
            self._look_only(camp.steps(child), "the child")
            self.assertEqual(len(log), 1, log)
            game, kind, lines = log[0]
            fields = dict(line.split(": ", 1) for line in lines.strip("\n").split("\n"))
            self.assertEqual((game, kind, fields["  Child"], fields["  Parent"]), (5, LEARNED, "V5", "V3"))
            skill = SKILL_NAMES.index(fields["  Skill"])
            camp.unit(child)                                  # the lesson's practice, on 1 unit in 3
            camp.write(child + SICK, b"\x00")
            self.assertEqual([camp.skill(child, k) for k in range(6) if k != skill], [0.0] * 5,
                             "only the skill watched")
            if camp.skill(child, skill) > 0:
                grown += 1
            if grown and lessons >= 3:
                break
        self.assertTrue(lessons, "a lesson within 3000 picks")
        self.assertTrue(grown, "the skill grows at some lessons (1 in 3)")
        self.assertNotEqual(camp.cstring(stranger + DOING)[:8], "Learning", "only the parent's own child")
        self.assertNotIn(believer, camp.stopped, "never a believer")

    def test_an_outing_that_practices_nothing_teaches_nothing(self):
        """A practice planned by one job, then an unrelated outing before the next life unit: no lesson on the
        outing (Codex, PR #1011)."""
        camp = Camp(options=OUT_FREE)
        for puzzle in OPEN_ALL:
            camp.solve(puzzle)
        self._family(camp, {})
        parent = camp.villager(3, skills=(80.0, 0, 0, 0, 0, 0))
        child = self._at_camp(camp, 5, age=200)
        self._child_of(camp, child, 3)
        practices = {TEXT_NONI, TEXT_CROPS, TEXT_FISH, TEXT_STATUE, TEXT_LAB, TEXT_LOVE}
        unrelated = {TEXT_POOLS, TEXT_CLOTHING, "T189"}            # a soak, the Clothing Hut, a swim
        planned = checked = 0
        for _ in range(3000):                                     # picks only: no life unit between them
            self._idle(camp, [child])
            text, _steps = self.picks(camp, parent, 1, advance=False)[0]
            planned = planned or text in practices
            if planned and text in unrelated:
                checked += 1
                self.assertFalse(camp.cstring(child + DOING).startswith("Learning from V3"),
                                 f"no lesson on {text} after an earlier practice")
            if checked >= 20:
                break
        self.assertTrue(checked, "an unrelated outing after a practice, with no unit between")


@unittest.skipIf(_skip(), _skip() or "")
class MourningAndResting(_Kin):
    """The owner, 2026-12-12 (docs/wip/heathen-tribe-plan.md gaps 6 and 4A): a dead Heathen's adult family mourns them
    once at the Shrine over the next game day; each family rests at its own place at the camp."""

    def test_the_adult_family_mourns_once_at_the_shrine(self):
        camp = self._camp()
        log = self._family(camp, {})
        dead = camp.villager(3)
        partner = camp.villager(4, sex=1)
        son = camp.villager(5)
        little = camp.villager(6, age=200)
        stranger = camp.villager(7)
        mother = camp.villager(8, age=1200)
        for r in (son, little):
            self._child_of(camp, r, 3)
        self._child_of(camp, dead, 8, mother=True)
        camp.export("VvfpHeathenLifeDied", dead, 4)
        for r, name in ((partner, "V4"), (son, "V5"), (mother, "V8")):
            del log[:]
            seen = self.picks(camp, r, 200, want="Mourning V3")
            text, steps = seen[-1]
            self.assertEqual(text, "Mourning V3", name)
            self.assertTrue(any(2176 <= x <= 2271 and 1576 <= y <= 1599 for _d, x, y in self.walks(steps)),
                            "to the Shrine's ground in front of the mud hut")
            self._look_only(steps, name)
            self.assertEqual(log, [(5, MOURNED, f"  Faction: Heathen\n  Mourner: {name}\n  For: V3\n"
                                    "  Changed by: Heathen Tribe Expansion and Evolution\n")])
            texts = [t for t, _ in self.picks(camp, r, 200)]
            self.assertNotIn("Mourning V3", texts, "once")
        for r in (little, stranger):
            texts = [t for t, _ in self.picks(camp, r, 200)]
            self.assertNotIn("Mourning V3", texts, "never a child (the age rules) or a stranger")

    def test_mourning_ends_with_the_next_game_day(self):
        camp = self._camp()
        self._family(camp, {})
        dead = camp.villager(3)
        partner = camp.villager(4, sex=1)
        camp.export("VvfpHeathenLifeDied", dead, 4)
        for _ in range(240):
            camp.unit(partner)
            camp.write(partner + SICK, b"\x00")
        texts = [t for t, _ in self.picks(camp, partner, 300)]
        self.assertNotIn("Mourning V3", texts)

    def test_heathen_aging_tells_of_a_death_before_the_partner_is_forgotten(self):
        source = (ROOT / "native" / "vvfp_heathen_aging" / "vvfp_heathen_aging.c").read_text(encoding="utf-8")
        body = source[source.index("static int gone(unsigned char *record, int how, int cause) {"):]
        self.assertLess(body.index("tell_life_died(record);"), body.index("forget_partner(rec_index(record));"))
        self.assertIn("if (how == HA_DIED || how == HA_TAKEN_DIED) {", body[:body.index("forget_partner(")])

    def test_chats_and_time_out_keep_their_rates_with_resting(self):
        # the owner, 2026-12-12: resting "now and then" must leave the chats and the time out as they were: the rest is
        # offered by a count (one camp pick in REST_EVERY), never a roll, so the picks' random draws are unchanged
        source = (ROOT / "native" / "vvfp_heathen_life" / "vvfp_heathen_life.c").read_text(encoding="utf-8")
        self.assertIn("if (rest_turn(index) && !prefers(record, R_DISLIKES, DISLIKE_RELAX)) {", source)
        camp = self._camp()
        r = camp.villager(3)
        texts = [t for t, _ in self.picks(camp, r, 1200)]
        out = sum(t in AWAY_FIRST for t in texts) / len(texts)
        self.assertGreater(out, 0.10, "time out still happens")
        self.assertLess(texts.count(REST) / len(texts), 0.125)

    def test_a_family_rests_at_its_own_place(self):
        camp = self._camp()
        log = self._family(camp, {3: 4, 4: 3})
        a = camp.villager(3)
        b = camp.villager(4, sex=1)
        texts = [t for t, _ in self.picks(camp, a, 600)]
        # the owner, 2026-12-12, "Anyone, now and then": alone too, but well under the other leisure choices
        self.assertIn(REST, texts, "an adult alone rests at the family's place now and then")
        self.assertLess(texts.count(REST), len(texts) / 8, "now and then only")
        log.clear()
        spots = {}
        for r in (a, b):
            self._idle(camp, [a, b])                        # the other partner at the camp
            seen = self.picks(camp, r, 600, want=REST)
            text, steps = seen[-1]
            self.assertEqual(text, REST)
            self._look_only(steps, "resting")
            walks = self.walks(steps)
            spots[r] = walks[0][1:]
        self.assertEqual(spots[a], spots[b], "one place for the couple")
        x, y = spots[a]
        self.assertTrue(any(abs(x - sx) <= 24 and abs(y - sy) <= 24 for sx, sy in REST_SPOTS), spots[a])
        for _game, _kind, lines in log:
            self.assertIn("\n  Joined: ", lines, "only a rest someone joined is logged")
        child = self._at_camp(camp, 5, age=200)
        self._child_of(camp, child, 3)
        for _ in range(600):
            self._idle(camp, [child])
            text, _steps = self.picks(camp, a, 1)[0]
            if text == REST and camp.cstring(child + DOING) == REST:
                break
        else:
            self.fail("the child never came to rest")
        game, kind, lines = log[-1]
        self.assertEqual((game, kind), (5, FAMILY_TIME))
        self.assertTrue(lines.startswith("  Faction: Heathen\n  With: V3\n  Joined: "), lines)
        self.assertIn("V5", lines.split("Joined: ")[1].split("\n")[0])
        self.assertTrue(lines.endswith("  Where: their family's resting place\n"
                                       "  Changed by: Heathen Tribe Expansion and Evolution\n"), lines)


if __name__ == "__main__":
    unittest.main()
