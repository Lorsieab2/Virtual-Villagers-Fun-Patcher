"""New Believers: Heathen Tribe Expansion and Evolution, workstream W-A ("VVFP Heathen Aging.dll" with the row's flag
"VVFP Heathen Tribe Evolution.txt"; docs/heathen-tribe-expansion-design.md and the owner's decisions of 2026-11-26 in
docs/heathen-tribe-expansion-decisions.md; the shared names in native/shared/heathen_evo.h).

EMULATED on the stock New Believers executable, as tests/test_vv5_heathen_aging.py (whose Village this extends): the
game's own age credit, life tick, believer count 0x4713F0 and room-check bytes run; the game routines the Heathen
path calls are stood in for.  The companion's own numbers (its xorshift, never the game's rand) are steered by
writing its seed: the seed is found in the DLL's data, and `first_output` searches for a first output whose
successive outputs meet each roll a test needs (the xorshift is inverted to give that first output).

What each test proves: the slider rates (exact roll boundaries for 0.1x, 1x, 10x and the tribe's W), arrivals before
and after The Last Heathen, groups and couples with children, couples and the kin test, litters, the mask mix of
arrivals and newborns, roles (for show and real), the record cap in all three population modes and the 256 build,
the Life bridge, the log calls (the Conception-record fix, Couple formed, Took the role, Arrived words), the couples
file, and the refusals."""
from __future__ import annotations

import random
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from test_vv5_heathen_aging import (  # noqa: E402
    AGE, BODY, DLL, FACTION, FATHER_BODY, FATHER_HEAD, FATHER_NAME, HEAD, HEALTH, LIKES, LITTER, MOTHER_BODY, MOTHER_HEAD,
    MOTHER_NAME, NAME, ORANGE, PREGNANT, PRESENT, PROCESSED, RED, ROLE, SAVE_MANAGER_WORD, SEX, SKILLS, SLOT_FIELD,
    STRIDE, TRIBE, TWINS, Village, _due_to_die, _identity, _skip,
)

EVO = "VVFP Heathen Tribe Evolution.txt"
BIRTHS_FILE, ARRIVALS_FILE, OPTIONS_FILE = ("VVFP Heathen Tribe Births.txt", "VVFP Heathen Arrivals.txt",
                                            "VVFP Heathen Options.txt")
SICK = 0x1C48
LIFE, STORY = 0x0B400000, 0x0B500000
M32 = 0xFFFFFFFF
BELIEVERS, COLLECTION, DEMAND = 0x4713F0, 0x414690, 0x4944C0
EMBRACE_TEXTS, EMBRACE_TEXT, EMBRACE_BEHAVIOUR, EMBRACE_POSITION = 0x450D40, 0x4506D0, 0x465580, 0x466350
JOB_SKILL = 0x1C74
CAP_BONUS, CAP_BASE, DETOUR = 0x472C04, 0x472C49, 0x494500


# ---- the companion's own numbers ------------------------------------------------------------------------------
def xs(x: int) -> int:
    x ^= (x << 13) & M32
    x ^= x >> 17
    x ^= (x << 5) & M32
    return x


def _inv_shl(y: int, s: int) -> int:
    r = y
    for _ in range(32):
        r = (y ^ (r << s)) & M32
    return r


def _inv_shr(y: int, s: int) -> int:
    r = y
    for _ in range(32):
        r = y ^ (r >> s)
    return r


def unxs(x: int) -> int:
    """The seed whose next output is x."""
    return _inv_shl(_inv_shr(_inv_shl(x, 5), 17), 13)


def first_output(*rolls: tuple[int, object]) -> int:
    """A first output whose successive outputs meet each (modulus, wanted) -- wanted an int, or a predicate."""
    rng = random.Random(20261126)
    modulus0, wanted0 = rolls[0]
    for k in range(5_000_000):
        if callable(wanted0):
            x = rng.getrandbits(32) or 1
        else:                                            # every output that meets an exact first roll, in turn
            x = wanted0 + modulus0 * (k + 1 + rng.randrange(1000))
            if x > M32:
                break
        y, ok = x, True
        for modulus, wanted in rolls:
            r = y % modulus
            if not (wanted(r) if callable(wanted) else r == wanted):
                ok = False
                break
            y = xs(y)
        if ok:
            return x
    raise AssertionError("no seed found")


def _seed_va() -> int:
    import pefile
    pe = pefile.PE(str(DLL))
    found = []
    for s in pe.sections:
        if s.Characteristics & 0x80000000:                      # writable: the initial seed 0x6D2B79F5
            data = s.get_data()
            at = data.find(struct.pack("<I", 0x6D2B79F5))
            while at >= 0:
                found.append(pe.OPTIONAL_HEADER.ImageBase + s.VirtualAddress + at)
                at = data.find(struct.pack("<I", 0x6D2B79F5), at + 1)
    assert len(found) == 1, found
    return found[0]


class Evo(Village):
    """A village with the expansion's row (and its slider and options files) and the export stand-ins."""

    def __init__(self, extra: tuple[str, ...] = (), *, births: str | None = None, arrivals: str | None = None,
                 options: str | None = None, collections: tuple[int, ...] = (), flags: tuple[str, ...] | None = None,
                 life: bool = False, story: bool = False, slot: int = 1, **kw):
        self.settings: dict[str, bytes] = {}
        for name, text in ((BIRTHS_FILE, births), (ARRIVALS_FILE, arrivals), (OPTIONS_FILE, options)):
            if text is not None:
                self.settings[name] = text.encode()
        self.collections = set(collections)
        self.life_on, self.story_on = life, story
        self.life_answer = 0
        self.life_exports: dict[str, int] = {}            # Heathen Life's optional exports (stand-ins)
        # The embraces' game calls (heathen_tribe.inc): each record's spot, the behaviours given, the look steps.
        self.spots: dict[int, tuple[int, int]] = {}
        self.behaviours: list[tuple[int, int]] = []
        self.steps: list[tuple[str, int, tuple]] = []
        self.litter_answer = 1
        self.life_calls: list[tuple[int, int]] = []
        self.conceptions: list[tuple[int, int, int]] = []     # (mother, father, litter at the call)
        self.couples_logged: list[tuple[int, int]] = []
        self.roles_logged: list[tuple[int, int]] = []
        self.titles: list[tuple[int, str]] = []
        super().__init__(flags if flags is not None else (EVO,) + tuple(extra), **kw)
        if slot:
            self.save_manager = self.alloc(SLOT_FIELD + 0x10)
            self.put32(SAVE_MANAGER_WORD, self.save_manager)
            self.put32(self.save_manager + SLOT_FIELD, slot)

    def before_start(self) -> None:
        self.api_handlers["CreateFileW"] = self._create_file_w
        self.api_handlers["GetCurrentProcessId"] = lambda p: (0x1234, 0)
        self.stub(COLLECTION, lambda p: (int(p.arg(0) in self.collections), 4))
        stubs = self.alloc(0x70)
        self.retired_logged: list[tuple[int, int]] = []
        self.cod_exports["VvfpCauseHeathenRetired"] = stubs + 0x50
        self.stub(stubs + 0x50, lambda p: (self.retired_logged.append((p.arg(1), p.arg(2))), (0, 12))[1])
        self.changes_logged: list[tuple[int, int, int, str]] = []   # WriteVillageRecord: (kind, record, check, lines)
        self.parentage_exports["WriteVillageRecord"] = stubs + 0x60
        self.stub(stubs + 0x60, lambda p: (self.changes_logged.append(
            (p.arg(1), p.arg(2), p.arg(3), p.cstring(p.arg(4)))), (1, 28))[1])
        self.parentage_exports["WriteParentageRecordWithFather"] = stubs
        self.parentage_exports["WriteParentageHeathenCouple"] = stubs + 0x10
        self.cod_exports["VvfpCauseHeathenRole"] = stubs + 0x20
        self.life_export = stubs + 0x30
        self.title_export = stubs + 0x40
        self.stub(stubs, self._conception)
        self.stub(stubs + 0x10, lambda p: (self.couples_logged.append((p.arg(2), p.arg(3))), (1, 16))[1])
        self.stub(stubs + 0x20, lambda p: (self.roles_logged.append((p.arg(1), p.arg(2))), (0, 12))[1])
        self.stub(stubs + 0x30, self._life)
        self.stub(stubs + 0x40, lambda p: (self.titles.append((p.arg(1), p.cstring(p.arg(2)) if p.arg(2) else "")),
                                           (1, 12))[1])
        words = self.alloc(0x20)
        self.write(words, b"Embracing\0")
        self.stub(EMBRACE_TEXTS, lambda p: (0x0BA00000, 0))
        self.stub(EMBRACE_TEXT, lambda p: (words, 4))
        self.stub(EMBRACE_BEHAVIOUR, lambda p: (self.behaviours.append((p.reg("ecx"), p.arg(0))), (0, 8))[1])
        self.stub(EMBRACE_POSITION, self._spot)
        for name, va, pops in (("walk", 0x4745A0, 0x10), ("gesture", 0x474450, 8), ("wait", 0x4747E0, 4),
                               ("start", 0x473590, 0)):
            self.stub(va, lambda p, name=name, pops=pops: (
                self.steps.append((name, p.reg("ecx"), tuple(p.arg(i) for i in range(pops // 4)))), (0, pops))[1])

        conceive = self._conceive

        def conceive_with_litter(p):              # the game's routine sets the litter by Medicine: as asked here
            answer = conceive(p)
            p.put32(p.reg("ecx") + LITTER, self.litter_answer)
            return answer
        self.stub(0x465E00, conceive_with_litter)

    def _spot(self, p):
        record = p.reg("ecx")
        x, y = self.spots.get(record, (100, 100))
        p.put32(p.arg(0), x & M32)
        p.put32(p.arg(0) + 4, y & M32)
        return p.arg(0), 4

    def _conception(self, p):
        mother = p.arg(2)
        self.conceptions.append((mother, p.arg(3), self.i32(mother, LITTER)))
        return 1, 16

    def _life(self, p):
        self.life_calls.append((p.arg(0), p.arg(1)))
        return self.life_answer, 8

    def _create_file_w(self, p):
        name = p.wstring(p.arg(0))
        for leaf, data in self.settings.items():
            if name.endswith(leaf):
                self.files[name] = data
                handle = 0x900 + 4 * len(self.handles)
                self.handles[handle] = [name, 0]
                return handle, 28
        self.last_error = 2
        return 0xFFFFFFFF, 28

    def _module(self, p):
        name = p.arg(0)
        if name and self.life_on and p.cstring(name) == "VVFP Heathen Life.dll":
            return LIFE, 4
        if name and self.story_on and p.cstring(name) == "VVFP Story Upgrades.dll":
            return STORY, 4
        return super()._module(p)

    def _proc(self, p):
        if p.arg(0) == LIFE:
            name = p.cstring(p.arg(1))
            return (self.life_export if name == "VvfpHeathenLifeUnit" else self.life_exports.get(name, 0)), 8
        if p.arg(0) == STORY:
            return (self.title_export if p.cstring(p.arg(1)) == "VvfpStorySetCustomTitle" else 0), 8
        return super()._proc(p)

    # ---- helpers ----------------------------------------------------------------------------------------
    def seed(self, first: int) -> None:
        self.put32(SEED_VA, unxs(first))

    def couple_of(self, index: int) -> int:
        return struct.unpack("<i", struct.pack("<I", self.export("VvfpHeathenAgingCoupleOf", index)))[0]

    def look(self, index: int = 0) -> None:
        """One age credit (no units): the throttled look -- the files, the couples, the arrivals' clock."""
        self.credit(self.record(index), 0)

    def known_entries(self) -> list[tuple[int, int]]:
        path = next(k for k in self.files if k.endswith("Heathen Aging - Save 1.dat"))
        data = self.files[path]
        count = struct.unpack_from("<I", data, 12)[0]
        return [struct.unpack_from("<II", data, 20 + 8 * k) for k in range(count)]


class Evo256(Evo):
    """The "256 Villagers (Experimental)" build's table: the manager at 0x800000 with 256 records, as the two
    immediates vv5_villager_table.h reads say (the believer count stood in for: the stock one walks 150)."""
    manager, slots = 0x800000, 256

    def edit_exe(self, exe: bytearray) -> None:
        import pefile
        pe = pefile.PE(data=bytes(exe))
        at = pe.get_offset_from_rva(0x94051)
        exe[at:at + 4] = struct.pack("<I", 0x800000)
        at = pe.get_offset_from_rva(0x1F1E6)
        exe[at:at + 4] = struct.pack("<I", 256)

    def before_start(self) -> None:
        self.mu.mem_map(0x800000, (0x48 + 256 * STRIDE + 0x1000 + 0xFFF) & ~0xFFF)
        super().before_start()
        self.stub(BELIEVERS, lambda p: (self.believers(), 0))

    def believers(self) -> int:
        n = 0
        for i in range(256):
            r = self.record(i)
            if self.read(r + PRESENT, 1) != b"\0" and self.read(r + FACTION, 1) == b"\0" and self.i32(r, HEALTH) > 0:
                n += 1 + (self.i32(r, LITTER) if self.i32(r, PREGNANT) else 0)
        return n


SEED_VA = _seed_va() if _skip() is None else 0


def _detour(v: Evo, base: int, *, fixed_bonus: int | None = None) -> None:
    """The population rows' room check in this emulated image (data/builds.json, data/vv5_population_256_feature.json):
    0x472C49 `jmp 0x494500`; there `add esi, base; call 0x4944C0` (total demand, stood in for); Immediate Fixed's
    `mov esi, bonus` at 0x472C04."""
    v.write(CAP_BASE, b"\xE9" + struct.pack("<i", DETOUR - (CAP_BASE + 5)) + b"\x90\x90")
    v.write(DETOUR, b"\x81\xC6" + struct.pack("<i", base) + b"\xE8" + struct.pack("<i", DEMAND - (DETOUR + 11)))
    if fixed_bonus is not None:
        v.write(CAP_BONUS, b"\xBE" + struct.pack("<i", fixed_bonus) + b"\x90" * 5)

    def demand(p):
        n = 0
        for i in range(v.slots):
            r = v.record(i)
            if v.read(r + PRESENT, 1) != b"\0":
                n += 1 + (v.i32(r, LITTER) if v.i32(r, PREGNANT) else 0)
        return n, 0
    v.stub(DEMAND, demand)


def _clock(v: Evo, units: int = 1) -> None:
    """The village's clock moves `units` (a look first, so the clock record is known): at most one new couple."""
    first = next(i for i in range(v.slots) if v.read(v.record(i) + PRESENT, 1) != b"\0")
    v.look(first)
    v.credit(v.record(first), units)


def _couple(v: Evo, man_i: int = 1, woman_i: int = 2, **kw) -> tuple[int, int]:
    man = v.villager(man_i, heathen=True, sex=0, name=kw.pop("man_name", "Kalo"))
    woman = v.villager(woman_i, heathen=True, sex=1, name=kw.pop("woman_name", "Mele"))
    _clock(v)                                          # the clock moves: they pair
    return man, woman


def _preset(v: Evo, pairs: list[tuple[int, int]]) -> None:
    """The slot's couples file, as a save that already had these couples."""
    path = ("C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Heathen Couples\\"
            "Heathen Couples - Save 1.dat")
    v.files[path] = struct.pack("<5I", 0x31434856, 1, 5, len(pairs), 1) + b"".join(
        struct.pack("<4I", _identity(v, v.record(a)), _identity(v, v.record(b)), 600, 0) for a, b in pairs)


def _floors_met(v: Evo) -> None:
    """One orange and one red Heathen child: a small tribe's floors met (the owner, 2026-12-06: always some orange
    and red), so the mix alone decides a new mask."""
    v.villager(40, heathen=True, age=100, orange=1, name="Orange")
    v.villager(41, heathen=True, age=100, red=1, name="Red")


def _force_arrival(v: Evo, *rolls, tenths: int = 100, clock: int = 0) -> list[int]:
    """One arrival roll that succeeds, then `rolls`: the records it made."""
    v.look(clock)                                       # the clock record is known from this look on
    before = len(v.created)
    v.seed(first_output((4800, lambda r: r < tenths), *rolls))
    v.credit(v.record(clock), 1)                        # one unit on the clock: one roll
    return [i for i, _ in v.created[before:]]


# A group is 3-5 (the owner, 2026-12-05: "new heathens can spawn in groups of 3-5"): HE_GROUP_MIN + rand 3.  One
# alone comes only with the group size option at 1 (ONE): the size drawn, cut to 1, then the adult's sex and role.
ONE = "group_max=1\n"
SINGLE = ((3, lambda r: True), (2, lambda r: True), (6, lambda r: r != 0))

# "heathen tribe growth off = no conceptions" (the owner, 2026-11-28): the conceptions' tests run with a tribe size
# (50).  The births' timer (the owner, 2026-12-06: "make it like 4-8 hours") is set by the
# tribe file to run out on the next unit of the clock: that unit's arrival roll (a x c x F in 1,200,000), then how
# many conceptions are due (1 + rand 2: 0 one, 1 two).
GROW = "tribe_max=50\n"
GROW_HIT = ((2, 0),)
FOOD = 0x51D34C
TRIBE_FILE = ("C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Heathen Tribe\\"
              "Heathen Tribe - Save 1.dat")


def _tribe_file(v: Evo, *, birth_wait: int = 0, arrive_wait: int = 0, due: int = 0, caps: tuple[int, int] = (1, 1),
                masters: tuple[int, ...] = (0,) * 6, version: int = 2) -> None:
    """The slot's tribe file (heathen_evo.h section 5) as a save that already had it: version 2 with the timers."""
    words = list(caps) + list(masters) + ([birth_wait, arrive_wait, due] if version == 2 else [])
    v.files[TRIBE_FILE] = struct.pack("<5I", 0x31544856, version, 5, len(words), 1) + struct.pack(
        f"<{len(words)}I", *words)


def _tribe_words(v: Evo) -> list[int]:
    data = v.files[TRIBE_FILE]
    return list(struct.unpack_from(f"<{struct.unpack_from('<I', data, 12)[0]}I", data, 20))


class Grow(Evo):
    """An Evo with the tribe size on (a test's own options first: the companion reads a key's first line), food in
    the store (a famine stops the births' timer), and the births' wait running out on the clock's next unit."""

    def __init__(self, *args, options: str | None = None, birth_wait: int = 1, **kw):
        super().__init__(*args, options=(options or "") + GROW, **kw)
        self.put32(FOOD, 1000)
        _tribe_file(self, birth_wait=birth_wait)
FOUR_AS_A_COUPLE = ((3, 1), (2, 0))
FIVE_STRANGERS = ((3, 2), (2, 1))


@unittest.skipIf(_skip(), _skip() or "")
class Installs(unittest.TestCase):
    def test_the_rows_flag_alone_installs_and_folds_the_three_rows(self):
        v = Evo()
        self.assertEqual(v.installed, 1)
        self.assertEqual(v.export("VvfpHeathenAgingEvolution"), 1)
        camp = v.villager(1, heathen=True)
        v.credit(camp, 3)
        self.assertEqual(v.i32(camp, AGE), 603, "every Heathen ages (Heathen Tribe Ages)")
        v.villager(9, heathen=True, name="Other")
        self.assertEqual(v.export("VvfpHeathenAgingEventGone", 5, 1, 0, 5), 2,
                         "island events carry Heathens, and every Heathen leaves a skeleton")
        self.assertEqual(v.read(camp + PRESENT, 1), b"\x01")

    def test_old_flags_still_install_without_the_expansion(self):
        v = Evo(flags=(TRIBE,))
        self.assertEqual((v.installed, v.export("VvfpHeathenAgingEvolution")), (1, 0))
        self.assertEqual(v.couple_of(1), -1)

    def test_stock_bytes_refused_all_or_none(self):
        class Altered(Evo):
            def edit_exe(self, exe):
                import pefile
                at = pefile.PE(data=bytes(exe)).get_offset_from_rva(0x72CB7)
                exe[at] = 0x90
        v = Altered()
        self.assertEqual(v.installed, 0, "a site not holding the stock bytes: nothing installed")
        camp = v.villager(1, heathen=True)
        v.credit(camp, 3)
        self.assertEqual(v.i32(camp, AGE), 600)
        self.assertEqual(v.read(0x470077, 2), b"\x38\x9E", "the other site left as it was")


@unittest.skipIf(_skip(), _skip() or "")
class Embraces(unittest.TestCase):
    """The owner, 2026-11-27/28: Heathen couples (and a Heathen titled Parent with any eligible Heathen) walk together
    and embrace as believers do, and conceive through the embrace.  The owner, 2026-12-06: "make it like 4-8 hours.
    something visibly obvious but not explosive" -- the births' timer: a wait of 40-80 units (4-8 hours on Normal) at 1x, then 1 or 2
    conceptions, then the next wait."""

    def _start(self, births: str | None, roll=None, **kw) -> tuple[Evo, int, int]:
        v = Grow(births=births, **kw)
        # a couple already (the couples file), with no unit on the clock yet; the timer runs out on the next unit
        man = v.villager(1, heathen=True, sex=0, name="Kalo")
        woman = v.villager(2, heathen=True, sex=1, name="Mele")
        _preset(v, [(1, 2)])
        v.look(1)
        v.seed(first_output(*GROW_HIT, (2, 1)))           # one conception due; she seeks him
        v.behaviours.clear()
        v.steps.clear()
        v.rand_calls.clear()
        v.credit(man, 1)                                  # one unit on the clock (the man: record 1, the first)
        return v, man, woman

    def test_the_wait_is_4_to_8_hours_scaled_by_the_births_slider(self):
        # The wait is drawn when none is running: 40 + rand(41) units at 1x, x 10 / t (2x: half as long).
        for births, tenths in (("0.1", 1), ("1", 10), (None, 10), ("0.5", 5), ("2", 20), ("10", 100)):
            for draw, base in ((0, 40), (40, 80)):
                with self.subTest(births=births, base=base):
                    v = Grow(births=births, birth_wait=0)
                    man = v.villager(1, heathen=True, sex=0, name="Kalo")
                    v.villager(2, heathen=True, sex=1, name="Mele")
                    _preset(v, [(1, 2)])
                    v.seed(first_output((41, draw)))
                    v.look(1)                             # the first wait is drawn
                    wait = (base * 100 + tenths * 5) // (tenths * 10)
                    v.seed(first_output((2, 0), (2, 1)))
                    v.credit(man, wait - 1)
                    v.look(1)
                    self.assertEqual((v.conceived, v.behaviours), ([], []), "the wait has not run out")
                    v.seed(first_output((2, 0), (2, 1)))
                    v.credit(man, 1)
                    self.assertTrue(v.conceived or v.behaviours, f"{wait} units: due")
                    self.assertEqual(v.rand_calls, [], "the game's rand is never drawn for the timer")

    def test_the_seeker_walks_to_the_partner_with_the_believers_embrace_look(self):
        v, man, woman = self._start(None, lambda r: r < 1000)
        self.assertEqual(v.cstring(woman + 0x1D14), "Embracing")
        walks = [s for s in v.steps if s[0] == "walk"]
        self.assertEqual([(who,) + args for _n, who, args in walks], [(woman, 100, 110, 300, 0)],
                         "0x46CCF9: to the partner's spot +10 down, distance 300")
        self.assertIn(("gesture", woman, (1, 0)), v.steps, "0x45D03F: gesture 1 of animation 0")
        self.assertIn(("start", woman, ()), v.steps)
        self.assertEqual(v.conceived, [], "no conception before they meet")

    def test_they_meet_conceive_and_embrace_where_they_stand_without_the_love_shack(self):
        v, man, woman = self._start(None, lambda r: r < 1000)
        v.spots[man] = v.spots[woman] = (400, 400)
        v.steps.clear()
        v.look(1)
        carrier, args = v.conceived[0]
        self.assertEqual((carrier, v.cstring(args[3]), args[6]), (woman, "Kalo", 1), "forced, the man the father")
        self.assertEqual(v.u32(TWINS), 0, "the statistics' twins put back")
        self.assertEqual(v.conceptions, [(woman, man, 1)], "the Conception record, the litter already set")
        self.assertIn(("gesture", man, (1, 0)), v.steps)
        self.assertIn(("gesture", woman, (1, 0)), v.steps)
        self.assertEqual([b for _r, b in v.behaviours if b == 7], [], "no Love Shack yet")

    def test_with_the_love_shack_both_go_inside(self):
        v, man, woman = self._start(None, lambda r: r < 1000)
        v.solve(23)
        v.spots[man] = v.spots[woman] = (400, 400)
        v.behaviours.clear()
        v.look(1)
        self.assertEqual(sorted(v.behaviours), sorted([(man, 7), (woman, 7)]), "0x468B50: behaviour 7 for both")
        self.assertEqual(len(v.conceived), 1)

    def test_an_embrace_that_never_meets_is_given_up_and_its_conception_stays_due(self):
        v, man, woman = self._start(None, lambda r: r < 1000)
        v.spots[man], v.spots[woman] = (100, 100), (900, 900)
        for _ in range(5):
            v.credit(man, 1)
        self.assertEqual(v.conceived, [])
        self.assertGreater(len([b for _r, b in v.behaviours if b == 6]), 1, "given up after 3 units, then again")
        v.spots[woman] = (100, 100)
        v.look(1)
        self.assertEqual(len(v.conceived), 1, "the one due conception, made when they meet -- never two")
        for _ in range(3):
            v.look(1)
        self.assertEqual(len(v.conceived), 1)

    def test_the_load_time_catch_up_conceives_at_once(self):
        v = Grow(birth_wait=25)
        man, woman = _couple(v)                           # one unit: 24 left
        v.behaviours.clear()
        v.credit(man, 30)                                 # one look of 30 units: the catch-up
        self.assertEqual(len(v.conceived), 1)
        self.assertEqual(v.behaviours, [], "no walk in the catch-up")

    def test_an_embrace_under_way_stays_due_in_the_tribe_file(self):
        # Codex, PR #929: the walk has begun (nothing due in memory), but the file keeps the conception as due, so a
        # quit or a village switch before they meet never loses it.
        v, man, woman = self._start(None, lambda r: r < 1000)
        v.spots[man], v.spots[woman] = (100, 100), (900, 900)
        for _ in range(3):
            v.look(1)
        self.assertEqual(v.conceived, [])
        self.assertEqual(_tribe_words(v)[10], 1, "the conception under way is still owed in the file")
        v.spots[woman] = (100, 100)
        for _ in range(3):
            v.look(1)
        self.assertEqual(len(v.conceived), 1)
        self.assertEqual(_tribe_words(v)[10], 0, "made: nothing owed any more")

    def test_the_catch_up_dates_a_conception_when_it_fell_due(self):
        # "Catch up is the most important thing": the conception is dated at the unit its wait ran out, so the baby
        # is born when the same time played would bring it.
        # Codex, PR #929: dated from her age at the catch-up's END, whether the game has credited her own units yet
        # or not -- never from her age before it (the baby would come during the catch-up).
        for she_first in (False, True):
            with self.subTest(she_first=she_first):
                v = Grow(birth_wait=5)
                man, woman = _couple(v)                   # one unit: 4 left
                v.put32(woman + AGE, 600)
                v.put32(woman + 0x1C3C, 600)              # her processed age: the catch-up not yet run for her
                if she_first:
                    v.credit(woman, 30)                   # her own 30 units credited before the clock's
                v.credit(man, 30)                         # due at the 4th unit of 30: 26 units before its end
                self.assertEqual(len(v.conceived), 1)
                self.assertEqual(v.u32(woman + 0x1C4C), 600 + 30 - 26, "at her age when it fell due")
                self.assertGreater(v.u32(woman + 0x1C4C), 600, "never before the catch-up began")

    def test_two_due_a_couple_and_a_parent_each_conceive(self):
        v = Grow()
        for k, (sex, name) in enumerate(((0, "Kalo"), (1, "Mele"), (0, "Ioane"), (1, "Lani")), start=1):
            v.villager(k, heathen=True, sex=sex, name=name)
        _preset(v, [(1, 2), (3, 4)])
        v.look(1)
        v.seed(first_output((2, 1)))   # two due
        v.credit(v.record(1), 30)
        self.assertEqual(len(v.conceived), 2, "two conceptions, by two couples")
        self.assertEqual(_tribe_words(v)[10], 0, "none left due")

    def test_with_no_pair_the_due_conception_waits_until_one_exists(self):
        v = Grow()
        man = v.villager(1, heathen=True, sex=0, name="Kalo")
        woman = v.villager(2, heathen=True, sex=1, name="Mele", age=200)      # a child yet
        v.look(1)
        v.seed(first_output(*GROW_HIT))
        v.credit(man, 1)
        self.assertEqual(v.conceived, [])
        v.credit(man, 30)
        self.assertEqual(v.conceived, [], "still nobody: the conception waits (the timer with it)")
        v.put32(woman + AGE, 400)
        _clock(v)                                         # she is grown: they pair
        v.credit(man, 30)
        self.assertEqual(len(v.conceived), 1, "the due conception, once a pair exists")

    def test_a_famine_stops_the_timer(self):
        v = Grow(birth_wait=10)
        man, woman = _couple(v)
        v.put32(FOOD, 0)
        v.credit(man, 200)
        self.assertEqual(v.conceived, [], "no conception while the village starves; the wait stands still")
        v.put32(FOOD, 50)
        v.credit(man, 30)
        self.assertEqual(len(v.conceived), 1, "the food is back: the wait goes on and runs out")

    def test_the_timer_is_kept_in_the_tribe_file(self):
        v = Grow(birth_wait=150)
        man, _woman = _couple(v)
        v.credit(man, 40)
        for _ in range(3):
            v.look(1)
        words = _tribe_words(v)
        self.assertEqual(len(words), 12, "version 3: twelve words (the first Devotee's last)")
        self.assertEqual(struct.unpack_from("<I", v.files[TRIBE_FILE], 4)[0], 3)
        self.assertEqual((words[8], words[10]), (150 - 1 - 40, 0), "the wait left, nothing due")

    def test_a_version_1_tribe_file_is_read_and_its_timers_drawn(self):
        v = Grow()
        _tribe_file(v, caps=(2, 1), version=1)
        man = v.villager(1, heathen=True, sex=0, name="Kalo")
        v.seed(first_output((41, 0)))
        for _ in range(3):
            v.look(1)
        words = _tribe_words(v)
        self.assertEqual((len(words), words[:2], words[8]), (12, [2, 1], 40), "the caps kept; a wait of 40 drawn")

    def test_an_embrace_shown_by_heathen_life_is_preferred_and_never_adds_a_conception(self):
        """The owner, 2026-12-05: "parent heathens can autonomously embrace ~20% of the time following the heathen
        conception rule".  Heathen Life's look-only embraces (VvfpHeathenLifeEmbracing) choose WHICH pair when the
        timer is due; they never make a conception of their own."""
        v = Grow(life=True)
        for k, (sex, name) in enumerate(((0, "Kalo"), (1, "Mele"), (0, "Ioane"), (1, "Lani")), start=1):
            v.villager(k, heathen=True, sex=sex, name=name)
        _preset(v, [(1, 2), (3, 4)])
        embracing = {3: 4, 4: 3}                          # Ioane and Lani embrace now
        stub = v.alloc(0x10)
        v.stub(stub, lambda p: (embracing.get(p.arg(0), M32), 4))
        v.life_exports = {"VvfpHeathenLifeEmbracing": stub}
        v.look(1)
        for _ in range(10):                               # no timer due: embracing all along, no conception
            v.look(1)
        self.assertEqual(v.conceived, [])
        v.seed(first_output(*GROW_HIT))
        v.credit(v.record(1), 30)                         # one due, in the catch-up
        self.assertEqual([c for c, _ in v.conceived], [v.record(4)], "the embracing couple's, not the other")

    def test_may_embrace_is_the_conception_rules_pair(self):
        """VvfpHeathenAgingMayEmbrace (heathen_evo.h section 3), which Heathen Life asks before showing an embrace:
        pick_pair's own rule -- a couple of a woman and a man, or a Heathen titled Parent with a free Heathen of the
        other sex, not kin, the woman able to conceive.  It only answers: no conception, nothing written."""
        v = Evo()
        man, woman = _couple(v)
        other = v.villager(3, heathen=True, sex=0, name="Ioane")
        may = lambda a, b: v.export("VvfpHeathenAgingMayEmbrace", a, b)
        self.assertEqual((may(1, 2), may(2, 1)), (1, 1), "the couple")
        self.assertEqual(may(2, 3), 0, "not her partner, and neither is titled Parent")
        v.put32(other + JOB_SKILL, M32)                                   # no ticked job
        for k, value in enumerate((0.0, 60.0, 0.0, 0.0, 0.0, 0.0)):        # Ioane: Parent (Parenting 60)
            v.write(other + SKILLS + 4 * k, struct.pack("<f", value))
        self.assertEqual((may(2, 3), may(3, 2)), (1, 1), "a titled Parent with any free woman not his kin")
        self.assertEqual((may(1, 3), may(1, 1), may(1, 400), may(-1, 2)), (0, 0, 0, 0), "two men, one, out of range")
        v.put32(woman + PREGNANT, 5)
        self.assertEqual((may(1, 2), may(3, 2)), (0, 0), "never a woman already expecting")
        self.assertEqual(v.conceived, [])

    def test_the_baby_skill_is_0x467d20s(self):
        v, man, woman = self._start(None, lambda r: r < 1000)
        for k, value in enumerate((10.0, 60.0, 5.0, 0.0, 0.0, 0.0)):     # her best: Parenting
            v.write(woman + SKILLS + 4 * k, struct.pack("<f", value))
        for k, value in enumerate((0.0, 0.0, 0.0, 70.0, 0.0, 0.0)):      # his: Research
            v.write(man + SKILLS + 4 * k, struct.pack("<f", value))
        v.spots[man] = v.spots[woman] = (1, 1)
        v.seed(first_output((50, 7), (3, 2)))
        v.look(1)
        _carrier, args = v.conceived[0]
        self.assertEqual((args[1], args[2]), (1, 7), "her best skill (1 in 50 his), value rand(3) + 5")

    def test_births_go_on_after_the_last_heathen(self):
        v, man, woman = self._start(None, lambda r: r < 1000)
        v.solve(25)
        v.spots[man] = v.spots[woman] = (1, 1)
        v.look(1)
        self.assertEqual(len(v.conceived), 1, "decision 2: births continue after The Last Heathen")
        at = v.i32(woman, PREGNANT)
        v.put32(woman + AGE, at + 42)
        v.seed(first_output((100, 50)))
        v.rand_answers.extend([0, 0, 1])
        v.life_tick()
        self.assertEqual(len(v.created), 1, "and the baby is born")

    def test_off_still_conceives(self):
        """The owner, 2026-12-11: "i would like to see actual babies and conceptions made by heathens!!!!! please!!!!!
        it's independent of the population growth rules" (in place of 2026-11-28's "heathen tribe growth off = no
        conceptions"): with the tribe size off a couple still conceives -- here in a catch-up, at once."""
        v = self._off()
        v.credit(v.record(1), 600)                        # a long catch-up: every due wait, conceived at once
        self.assertGreaterEqual(len(v.conceived), 1)

    def test_off_still_keeps_the_room_for_believers(self):
        """Off, the only limit is the room kept for believers: a table with no more free than that conceives none."""
        for free, conceived in ((20, 0), (21, 1)):
            with self.subTest(free=free):
                v = self._off(free=free)
                v.credit(v.record(1), 600)
                self.assertEqual(len(v.conceived), conceived)

    def test_off_the_change_control_never_scales_the_births(self):
        """Off, "How often the tribe changes" is grayed out in Settings: a kept 10x never shortens the births' wait
        (40 + rand(41) units at 1x of the births slider)."""
        for options, draw, wait in ((None, 0, 40), ("change_tenths=100\n", 0, 40), ("change_tenths=100\n", 40, 80)):
            with self.subTest(options=options, draw=draw):
                v = Evo(options=options)
                v.put32(FOOD, 1000)
                _tribe_file(v, birth_wait=0)
                v.villager(1, heathen=True, sex=0, name="Kalo")
                v.villager(2, heathen=True, sex=1, name="Mele")
                _preset(v, [(1, 2)])
                v.seed(first_output((41, draw)))
                v.look(1)                                 # the first wait is drawn
                v.seed(first_output((2, 0), (2, 1)))
                v.credit(v.record(1), wait - 1)
                v.look(1)
                self.assertEqual((v.conceived, v.behaviours), ([], []), "not before the wait runs out")
                v.seed(first_output((2, 0), (2, 1)))
                v.credit(v.record(1), 1)
                self.assertTrue(v.conceived or v.behaviours, f"{wait} units: due")

    @staticmethod
    def _off(free: int = 0) -> Evo:
        """Tribe size off (no options), food in the store, a couple (the couples file; the man the clock's first
        record), the births' wait running out on the clock's next unit; `free`: believers fill the table but that
        many records (room_kept's default keeps 20)."""
        v = Evo()
        v.put32(FOOD, 1000)
        _tribe_file(v, birth_wait=1)
        v.villager(1, heathen=True, sex=0, name="Kalo")
        v.villager(2, heathen=True, sex=1, name="Mele")
        if free:
            for i in range(3, v.slots - free + 1):     # record 0 and the last free - 1 stay free
                v.villager(i, heathen=False, name=f"B{i}")
        _preset(v, [(1, 2)])
        v.look(1)
        return v

    def test_no_partner_no_conception_and_never_the_old_roll(self):
        v = Grow()
        woman = v.villager(2, heathen=True, sex=1, name="Mele")
        v.look(2)
        v.seed(first_output(*GROW_HIT))
        v.credit(woman, 1)
        v.put32(woman + AGE, v.i32(woman, AGE) + 1)
        v.life_tick()
        self.assertEqual((v.conceived, v.behaviours), ([], []))

    def test_a_heathen_titled_parent_embraces_an_eligible_heathen_who_is_not_their_partner(self):
        v = Grow()
        parent = v.villager(1, heathen=True, sex=0, name="Tama")
        v.put32(parent + JOB_SKILL, M32)                                  # no job ticked
        for k, value in enumerate((10.0, 40.0, 0.0, 0.0, 0.0, 0.0)):     # the title says Parent
            v.write(parent + SKILLS + 4 * k, struct.pack("<f", value))
        other = v.villager(2, heathen=True, sex=1, name="Lani")
        kin = v.villager(3, heathen=True, sex=1, name="Sina")
        v.write(kin + FATHER_NAME, b"Tama\0")                            # his daughter: kin
        v.put32(kin + FATHER_HEAD, v.i32(parent, HEAD))
        v.put32(kin + FATHER_BODY, v.i32(parent, BODY))
        v.villager(4, heathen=True, sex=0, name="Ioane")
        v.villager(5, heathen=True, sex=0, name="Rua")
        _preset(v, [(2, 4), (3, 5)])                      # both women in couples: "any eligible" candidate
        v.look(1)
        # the rolls: arrival, conception, each couple's seeker (two), then the pick -- the first pair, his
        v.seed(first_output(*GROW_HIT, (2, 1), (2, 1), (3, 0)))
        v.credit(parent, 1)
        self.assertEqual(v.behaviours[0], (other, 6), "the one eligible candidate waits; never his kin")
        self.assertEqual(v.cstring(parent + 0x1D14), "Embracing")

    def test_a_parent_title_needs_parenting_highest_and_20(self):
        # 0x4755C0: a skill wins when above the best so far cut to a whole number (25.5 after 25.9: the best is 25)
        for skills, job, embraces in (((10.0, 19.0, 0, 0, 0, 0), -1, False), ((30.0, 25.0, 0, 0, 0, 0), -1, False),
                                      ((25.9, 25.0, 0, 0, 0, 0), -1, False), ((25.9, 25.5, 0, 0, 0, 0), -1, True),
                                      ((10.0, 40.0, 0, 0, 0, 0), 0, False), ((40.0, 30.0, 0, 0, 0, 0), 1, True)):
            with self.subTest(skills=skills, job=job):
                v = Grow(flags=(EVO,))
                parent = v.villager(1, heathen=True, sex=0, name="Tama")
                v.put32(parent + JOB_SKILL, job & M32)                    # the ticked job's skill wins
                for k, value in enumerate(skills):
                    v.write(parent + SKILLS + 4 * k, struct.pack("<f", float(value)))
                v.villager(2, heathen=True, sex=1, name="Lani")
                v.villager(4, heathen=True, sex=0, name="Ioane")
                _preset(v, [(2, 4)])
                v.look(1)
                v.seed(first_output(*GROW_HIT, (2, 1), (2, 0)))
                v.credit(parent, 1)
                self.assertEqual(v.cstring(parent + 0x1D14) == "Embracing", embraces)

    def test_a_puzzle_heathen_embraces_only_once_the_puzzle_is_solved(self):
        for solved in (False, True):
            with self.subTest(solved=solved):
                v = Grow()
                if solved:
                    v.solve(16)
                man = v.villager(1, heathen=True, sex=0, name="Chief", role=13)
                woman = v.villager(2, heathen=True, sex=1, name="Mele")
                _preset(v, [(2, 1)])
                v.look(1)
                v.seed(first_output(*GROW_HIT, (2, 1)))
                v.credit(man, 1)
                self.assertEqual(bool(v.behaviours), solved)

    def test_a_sick_or_held_heathen_is_never_asked(self):
        for offset in (SICK, 0x1CD6):
            with self.subTest(offset=hex(offset)):
                v = Grow(birth_wait=2)
                man, woman = _couple(v)
                v.write(man + offset, b"\x01")
                v.seed(first_output(*GROW_HIT, (2, 1)))
                v.credit(man, 1)
                self.assertEqual(v.behaviours, [])


DAY = 24 * 10                                            # units: 10 an hour on Normal (0x46FE90)


@unittest.skipIf(_skip(), _skip() or "")
class CatchUpBirths(unittest.TestCase):
    """The owner, 2026-12-05: "Catch up is the most important thing".  A long time away runs every due wait in turn:
    1, 3 and 10 days away bring what the same time played would (a wait of 4-8 hours, then 1 or 2 conceptions), each
    woman once while she carries, never past the tribe size."""

    def _village(self, couples: int, tribe_max: int = 100) -> Evo:
        v = Grow(options=f"tribe_max={tribe_max}\n", birth_wait=0)
        for k in range(couples):
            v.villager(1 + 2 * k, heathen=True, sex=0, name=f"Ka{k}")
            v.villager(2 + 2 * k, heathen=True, sex=1, name=f"Me{k}")
        _preset(v, [(1 + 2 * k, 2 + 2 * k) for k in range(couples)])
        v.look(1)                                         # the first wait is drawn
        return v

    def test_one_three_and_ten_days_away(self):
        # 1 day: at least one wait (at most 200 units) runs out, at most 4 waits of 60 with 2 each; 3 days: 3..24;
        # 10 days: at least 12 waits -- every one of the 30 women who may, by then.
        for days, low, high in ((1, 1, 8), (3, 3, 24), (10, 12, 30)):
            for seed in (1, 2, 3):
                with self.subTest(days=days, seed=seed):
                    v = self._village(30)
                    v.seed(first_output((7, seed)))
                    v.credit(v.record(1), days * DAY)
                    self.assertGreaterEqual(len(v.conceived), low)
                    self.assertLessEqual(len(v.conceived), high)
                    self.assertEqual(v.behaviours, [], "all at once: the catch-up")

    def test_never_past_the_tribe_size(self):
        v = self._village(30, tribe_max=62)
        v.litter_answer = 1
        v.credit(v.record(1), 10 * DAY)
        self.assertEqual(len(v.conceived), 2, "60 in the camp, a size of 62: two babies on the way, then it waits")

    def test_the_same_days_played_unit_by_unit(self):
        v = self._village(30)
        for _ in range(DAY):
            v.credit(v.record(1), 1)
        started = len([b for _r, b in v.behaviours if b == 6])
        self.assertGreaterEqual(started, 1, "a day played: as the catch-up's day (1..8)")
        self.assertLessEqual(started, 8)
        self.assertEqual(len(v.conceived), started, "each embrace met (one spot) and conceived")


@unittest.skipIf(_skip(), _skip() or "")
class Litters(unittest.TestCase):
    """The believers' own litter (the owner: "medicine tech applies"): the game's conception 0x465E00 sets it by
    Medicine (single below Medicine 3; 5.25% twins, 1.75% triplets at 3); the companion keeps it, as many as fit."""

    def _litter(self, game_litter: int, **kw) -> tuple[Evo, int, int]:
        v, man, woman = Embraces._start(self, None, lambda r: r < 1000, **kw)
        v.litter_answer = game_litter
        v.spots[man] = v.spots[woman] = (1, 1)
        v.look(1)
        return v, man, woman

    def test_the_games_litter_is_kept(self):
        for litter in (1, 2, 3):
            with self.subTest(litter=litter):
                v, _man, woman = self._litter(litter)
                self.assertEqual(v.i32(woman, LITTER), litter)
                self.assertEqual(v.conceptions[0][2], litter)

    def test_the_tribe_size_trims_a_litter_to_what_fits(self):
        v2, man, woman = Embraces._start(self, None, lambda r: r < 1000, options="tribe_max=10\n")
        for i in range(10, 17):
            v2.villager(i, heathen=True, age=100, name=f"Kid{i}")
        v2.litter_answer = 3
        v2.spots[man] = v2.spots[woman] = (1, 1)
        v2.look(1)
        self.assertEqual(v2.i32(woman, LITTER), 1, "9 in the camp, a limit of 10: one baby")

    def test_triplets_are_born_with_their_own_masks(self):
        """Decision 7: each newborn 85% blue, 10% orange, 5% red -- its own, not a parent's, within the Rascal caps."""
        v, man, woman = self._litter(3)
        v.write(woman + RED, b"\x01")                     # a red mother: no matter
        at = v.i32(woman, PREGNANT)
        v.put32(woman + AGE, at + 42)
        v.seed(first_output((100, 5), (100, 12), (100, 50)))  # orange below 10, red 10-14, blue 15+
        v.rand_answers.extend([0, 0, 1] * 3)
        v.life_tick()
        self.assertEqual(len(v.created), 3)
        masks = [(args[5], args[6]) for _, args in v.created]
        self.assertEqual(masks, [(1, 0), (0, 1), (0, 0)], "orange, red, blue")
        for index, _ in v.created:
            baby = v.record(index)
            self.assertEqual((v.cstring(baby + FATHER_NAME), v.cstring(baby + MOTHER_NAME)), ("Kalo", "Mele"))


@unittest.skipIf(_skip(), _skip() or "")
class Couples(unittest.TestCase):
    """Decision 15: a woman and a man pair for life; kin never pair; the couple ends at a death or a conversion."""

    def test_a_pair_forms_is_logged_and_kept_in_the_file(self):
        v = Evo()
        man, woman = _couple(v)
        self.assertEqual((v.couple_of(1), v.couple_of(2)), (2, 1))
        self.assertEqual(v.couples_logged, [(woman, man)], "a Couple formed record")
        v.look(1)
        path = next(k for k in v.files if k.endswith("\\Data\\Heathen Couples\\Heathen Couples - Save 1.dat"))
        data = v.files[path]
        self.assertEqual(struct.unpack_from("<5I", data), (0x31434856, 1, 5, 1, 1))
        self.assertEqual(struct.unpack_from("<2I", data, 20), (_identity(v, woman), _identity(v, man)))
        self.assertEqual(struct.unpack_from("<I", data, 32)[0], 0, "active")

    def test_the_couple_is_read_back_from_the_file(self):
        v = Evo()
        for i, name in ((1, "Aa"), (2, "Bb"), (3, "Cc")):
            v.villager(i, heathen=True, sex=0, name=name)
        woman = v.villager(5, heathen=True, sex=1, name="Mele")
        path = ("C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Heathen Couples\\"
                "Heathen Couples - Save 1.dat")
        v.files[path] = struct.pack("<5I", 0x31434856, 1, 5, 1, 1) + struct.pack(
            "<4I", _identity(v, woman), _identity(v, v.record(3)), 600, 0)
        v.look(1)                                       # no clock unit: no new couple, only the file's
        self.assertEqual(v.couple_of(5), 3, "the couple in the file")

    def test_kin_never_pair(self):
        def parents(r, father, mother):
            v.write(r + FATHER_NAME, father.encode() + b"\0")
            v.write(r + MOTHER_NAME, mother.encode() + b"\0")
            for off, value in ((FATHER_HEAD, 3), (FATHER_BODY, 4), (MOTHER_HEAD, 5), (MOTHER_BODY, 6)):
                v.put32(r + off, value)
        for case in ("full siblings", "half siblings by the father", "half siblings by the mother", "parent",
                     "siblings with the parents in opposite fields", "half siblings across the fields",
                     "unrelated", "same names, other parents"):
            with self.subTest(case=case):
                v = Evo()
                man = v.villager(1, heathen=True, sex=0, name="Kalo")
                woman = v.villager(2, heathen=True, sex=1, name="Mele")
                if case == "full siblings":
                    parents(man, "Dad", "Mum")
                    parents(woman, "Dad", "Mum")
                elif case == "half siblings by the father":
                    parents(man, "Dad", "Mum")
                    parents(woman, "Dad", "Other")
                elif case == "half siblings by the mother":
                    parents(man, "Dad", "Mum")
                    parents(woman, "Other", "Mum")
                elif case == "parent":
                    parents(woman, "Kalo", "Mum")
                    v.put32(woman + FATHER_HEAD, v.i32(man, HEAD))
                    v.put32(woman + FATHER_BODY, v.i32(man, BODY))
                elif case in ("siblings with the parents in opposite fields", "half siblings across the fields"):
                    # Codex, #883: a same-sex couple's children -- whichever partner carried is the Mother
                    parents(man, "Dad", "Mum")
                    parents(woman, "Mum", "Dad" if case.startswith("siblings") else "Other")
                    v.put32(woman + FATHER_HEAD, 5)          # the man's Mother, in her Father field
                    v.put32(woman + FATHER_BODY, 6)
                    v.put32(woman + MOTHER_HEAD, 3)
                    v.put32(woman + MOTHER_BODY, 4)
                elif case == "same names, other parents":
                    parents(man, "Dad", "Mum")
                    parents(woman, "Dad", "Mum")
                    v.put32(woman + FATHER_HEAD, 9)          # another Dad
                    v.put32(woman + MOTHER_HEAD, 9)          # another Mum
                _clock(v)
                pairs = case in ("unrelated", "same names, other parents")
                self.assertEqual(v.couple_of(2), 1 if pairs else -1)

    # KIN BEYOND THE RECORDS (the owner, 2026-12-06: Heathen kin from the logs too): (A) the parents file, (B) the
    # slot's Births and Conceptions logs, a Birth's child tied to a living Heathen only when exactly one matches its
    # name, sex, head, body, likes and dislikes; its parents kept as the log names them (name, head, body).
    LOG = ("C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher Logs\\Save 1\\Births and Conceptions\\"
           "Virtual Villagers 5 Births and Conceptions Log 1.txt")
    PARENTS = ("C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Heathen Parents\\"
               "Heathen Parents - Save 1.dat")

    def _words(self, v: Evo) -> None:
        """Parentage Export's likes / dislikes words (VillagePreferenceListText) stood in for: "L<a>,<b>,<c>"."""
        stub = v.alloc(0x10)

        def words(p):
            a, b, c = struct.unpack("<3I", p.read(p.arg(1) + LIKES + (12 if p.arg(2) else 0), 12))
            p.write(p.arg(3), f"{'D' if p.arg(2) else 'L'}{a},{b},{c}\0".encode())
            return 1, 20
        v.stub(stub, words)
        v.parentage_exports["VillagePreferenceListText"] = stub

    def _birth(self, v: Evo, child: int, mother: tuple, father: tuple) -> str:
        sex = "Female" if v.i32(child, SEX) == 1 else "Male"
        a, b, c = struct.unpack("<3I", v.read(child + LIKES, 12))
        d, e, f = struct.unpack("<3I", v.read(child + LIKES + 12, 12))
        return (f"Birth 1\n  Child: {v.cstring(child + NAME)}\n    Sex: {sex}\n    Head: {v.i32(child, HEAD)}\n"
                f"    Body: {v.i32(child, BODY)}\n    Likes: L{a},{b},{c}\n    Dislikes: D{d},{e},{f}\n"
                f"  Mother: {mother[0]}\n    Head: {mother[1]}\n    Body: {mother[2]}\n"
                f"  Father: {father[0]}\n    Head: {father[1]}\n    Body: {father[2]}\n  Born as: Single birth\n\n")

    def _pair_with_log(self, records, text: str | bytes | None, words: bool = True) -> Evo:
        v = Evo()
        man = v.villager(1, heathen=True, sex=0, name="Kalo")
        woman = v.villager(2, heathen=True, sex=1, name="Mele")
        if words:
            self._words(v)
        if text is not None:
            body = text(v, man, woman) if callable(text) else text
            v.files[self.LOG] = (b"Village: Isola (Save 1)\n\n"
                                 + (body.encode() if isinstance(body, str) else body))
        for extra in records:
            extra(v)
        _clock(v)
        return v

    def test_a_log_only_parent_is_kin(self):
        v = self._pair_with_log((), lambda v, man, woman: self._birth(
            v, woman, ("Ana", 7, 8), ("Kalo", v.i32(man, HEAD), v.i32(man, BODY))))
        self.assertEqual(v.couple_of(2), -1, "the log says Kalo is Mele's father")
        self.assertEqual(v.read(v.record(2) + FATHER_NAME, 1), b"\x00", "no record changed")

    def test_log_only_half_siblings_through_a_dead_parent_are_kin(self):
        v = self._pair_with_log((), lambda v, man, woman: (
            self._birth(v, man, ("Ana", 7, 8), ("Tane", 1, 2)) + self._birth(v, woman, ("Ana", 7, 8), ("Rua", 3, 4))))
        self.assertEqual(v.couple_of(2), -1, "both Ana's: half siblings, Ana long dead")

    def test_an_ambiguous_child_is_skipped(self):
        def twin(v):
            other = v.villager(3, heathen=True, sex=1, name="Mele", age=100)   # a child: she pairs with nobody
            v.write(other + LIKES, v.read(v.record(2) + LIKES, 24))   # the same name, sex, look, likes, dislikes
        v = self._pair_with_log((twin,), lambda v, man, woman: self._birth(
            v, woman, ("Ana", 7, 8), ("Kalo", v.i32(man, HEAD), v.i32(man, BODY))))
        self.assertNotEqual(v.couple_of(1), -1, "two living Meles match: the record ties to neither")

    def test_a_same_name_unrelated_pair_is_not_kin(self):
        # A Birth of another Kalo's daughter Mele (another look): neither matches, so nothing is tied.
        v = self._pair_with_log((), lambda v, man, woman: self._birth(
            v, woman, ("Ana", 7, 8), ("Kalo", v.i32(man, HEAD) + 1, v.i32(man, BODY))))
        self.assertEqual(v.couple_of(2), 1, "a different Kalo: not her father")
        v = self._pair_with_log((), lambda v, man, woman: self._birth(
            v, man, ("Ana", 7, 8), ("Tane", 1, 2)).replace("Head: 5\n    Body", "Head: 6\n    Body", 1)
            + self._birth(v, woman, ("Ana", 7, 8), ("Rua", 3, 4)))
        self.assertEqual(v.couple_of(2), 1, "a Kalo of another look is not tied: no shared Ana")

    def test_a_broken_or_missing_log_falls_back_to_the_records(self):
        for case, text, words in (("garbage", bytes(range(256)) * 40, True), ("no log", None, True),
                                  ("no Parentage Export", "Birth 1\n  Child: Mele\n\n", False)):
            with self.subTest(case=case):
                v = self._pair_with_log((), text, words)
                self.assertEqual(v.couple_of(2), 1, "the records alone: unrelated, they pair")

    def test_the_parents_file_is_kin_too(self):
        for case in ("parent", "siblings through a dead parent"):
            with self.subTest(case=case):
                v = Evo()
                man = v.villager(1, heathen=True, sex=0, name="Kalo")
                woman = v.villager(2, heathen=True, sex=1, name="Mele")
                if case == "parent":
                    entries = [(_identity(v, woman), _identity(v, man), 0)]
                else:
                    entries = [(_identity(v, woman), 0xABCDEF, 0), (_identity(v, man), 0x123456, 0xABCDEF)]
                v.files[self.PARENTS] = struct.pack("<5I", 0x31504856, 1, 5, len(entries), 1) + b"".join(
                    struct.pack("<4I", *e, 0) for e in entries)
                _clock(v)
                self.assertEqual(v.couple_of(2), -1)

    def test_a_death_or_a_conversion_ends_the_couple_and_she_pairs_again(self):
        for how in ("death", "conversion"):
            with self.subTest(how=how):
                v = Evo()
                man, woman = _couple(v)
                other = v.villager(3, heathen=True, sex=0, name="Tane")
                if how == "death":
                    v.write(man + PRESENT, b"\x00")
                else:
                    v.write(man + FACTION, b"\x00")
                v.look(2)
                self.assertEqual(v.couple_of(2), -1, "the couple ended")
                _clock(v)
                self.assertEqual(v.couple_of(2), 3, "she pairs again, with the one left")
                _ = other

    def test_a_couple_ended_record_on_the_partner_left(self):
        """The owner (2026-12-06): everything is logged.  When a couple ends, a "Couple ended" record (kind 15) on the
        partner still a living Heathen names the other and why; a couple with no partner left in the table gets
        none (nothing is invented)."""
        for how, why in (("death", "Kalo died"), ("conversion", "Kalo became a believer"),
                         ("gone", "Kalo is no longer in the village")):
            with self.subTest(how=how):
                v = Evo()
                man, woman = _couple(v)
                v.look(1)
                if how == "death":
                    v.put32(man + HEALTH, 0)
                elif how == "conversion":
                    v.write(man + FACTION, b"\x00")
                else:
                    v.write(man + PRESENT, b"\x00")
                v.look(2)
                self.assertEqual(v.couple_of(2), -1)
                self.assertEqual(v.changes_logged, [(15, woman, 1, f"  Partner: Kalo -> none ({why})\n"
                                                     "  Changed by: Heathen Tribe Expansion and Evolution\n")])
                v.look(2)
                self.assertEqual(len(v.changes_logged), 1, "once")
        v = Evo()
        man, woman = _couple(v)
        v.look(1)
        v.put32(man + HEALTH, 0)
        v.put32(woman + HEALTH, 0)
        v.look(1)
        self.assertEqual(v.changes_logged, [(15, woman, 1, "  Partner: Kalo -> none (Kalo died)\n"
                                             "  Changed by: Heathen Tribe Expansion and Evolution\n")],
                         "both died: one record, on a partner still in the table")
        v = Evo()
        man, woman = _couple(v)
        v.look(1)
        v.write(man + PRESENT, b"\x00")
        v.write(woman + PRESENT, b"\x00")
        v.villager(3, heathen=True, sex=0, name="Tane")
        v.look(3)
        self.assertEqual(v.changes_logged, [], "neither partner in the table: nobody to write it on")
    def test_a_renamed_partner_stays_her_partner(self):
        v = Evo()
        man, woman = _couple(v)
        v.write(man + NAME, b"Kalo Akikai\0")             # a last name given
        v.look(1)
        v.look(1)
        self.assertEqual(v.couple_of(2), 1)

    def test_never_the_heathen_mommy_and_never_a_child(self):
        v = Evo()
        v.villager(1, heathen=True, sex=0, name="Kalo")
        v.villager(2, heathen=True, sex=1, name="Mommy", role=17)
        v.villager(3, heathen=True, sex=1, name="Girl", age=200)
        _clock(v, 5)
        self.assertEqual((v.couple_of(2), v.couple_of(3)), (-1, -1))

    def test_same_sex_couples_form(self):
        for sex in (0, 1):
            with self.subTest(sex=sex):
                v = Evo()
                v.villager(1, heathen=True, sex=sex, name="Aa")
                v.villager(2, heathen=True, sex=sex, name="Bb")
                _clock(v)
                self.assertEqual(v.couple_of(1), 2, "the owner: same sex yes")

    def test_pairing_is_gradual_one_couple_a_clock_step(self):
        v = Evo()
        for i in range(1, 7):
            v.villager(i, heathen=True, sex=i % 2, name=f"P{i}")
        v.look(1)
        v.look(1)
        self.assertEqual(sum(v.couple_of(i) >= 0 for i in range(1, 7)), 0, "no clock step: nobody pairs")
        _clock(v)
        self.assertEqual(sum(v.couple_of(i) >= 0 for i in range(1, 7)), 2, "one couple")
        _clock(v, 50)
        self.assertEqual(sum(v.couple_of(i) >= 0 for i in range(1, 7)), 4, "one more a look, however far it moved")
        self.assertEqual(len(v.couples_logged), 2)

    def test_a_same_sex_couple_has_a_baby_only_through_an_island_event(self):
        v = Grow()
        a = v.villager(1, heathen=True, sex=0, name="Aa")
        b = v.villager(2, heathen=True, sex=0, name="Bb")
        _clock(v)
        v.seed(first_output(*GROW_HIT))
        v.credit(a, 1)                                    # an embrace roll that comes up
        v.look(1)
        self.assertEqual((v.conceived, v.behaviours), ([], []), "no natural conception, no embrace")
        self.assertEqual(v.export("VvfpHeathenAgingEventPregnancy", 5, 1, 0xFFFFFFFF, 1, 0), 1,
                         "an event: any two, the partner the other parent")
        carrier, args = v.conceived[0]
        self.assertEqual((carrier, v.cstring(args[3])), (a, "Bb"))
        self.assertEqual(v.conceptions, [(a, b, 1)])


@unittest.skipIf(_skip(), _skip() or "")
class Arrivals(unittest.TestCase):
    """Decisions 4-5 and 7 with the owner's groups of 2026-12-05: with the tribe size off, 1 in 4,800 / t a unit of
    the village's clock (the timer is TribeSize's, below), a group of 3-5, masks 85/10/5."""

    def test_off_when_zero_or_missing(self):
        for arrivals in ("0", None):
            with self.subTest(arrivals=arrivals):
                v = Evo(arrivals=arrivals)
                v.villager(0, heathen=True)
                v.look(0)
                v.seed(first_output((4800, 0)))
                v.credit(v.record(0), 500)
                self.assertEqual(v.created, [])

    def test_the_roll_boundary_at_1x(self):
        for arrivals, roll, arrives in (("1", 9, True), ("1", 10, False), ("0.1", 0, True), ("0.1", 1, False),
                                        ("10", 99, True), ("10", 100, False)):
            with self.subTest(arrivals=arrivals, roll=roll):
                v = Evo(arrivals=arrivals, options=ONE)
                v.villager(0, heathen=True)
                v.look(0)
                v.seed(first_output((4800, roll), *SINGLE))
                v.rand_calls.clear()
                v.credit(v.record(0), 1)
                self.assertEqual(len(v.created), 1 if arrives else 0)
                self.assertEqual(v.rand_calls, [], "the game's rand is never drawn")

    def test_a_single_arrival_its_words_and_its_role(self):
        v = Evo(arrivals="10", options=ONE)
        v.villager(0, heathen=True)
        made = _force_arrival(v, *SINGLE)
        self.assertEqual(len(made), 1)
        _, args = v.created[0]
        self.assertIn(args[7], (1, 2, 4, 5, 6), "a role of the stock camp's ordinary Heathens")
        self.assertTrue(360 <= args[4] <= 800, "an adult of 18 to 40")
        self.assertTrue(-67 <= v.i32(v.record(made[0]), 0x1CF0) <= -38, "the camp's Faith")
        self.assertEqual(v.arrived, [(made[0], "Arrived at the Heathen camp")])

    def test_a_group_of_four_as_a_couple_with_two_children(self):
        v = Evo(arrivals="10")
        v.villager(0, heathen=True)
        made = _force_arrival(v, *FOUR_AS_A_COUPLE)
        self.assertEqual(len(made), 4)
        mother, father = v.record(made[0]), v.record(made[1])
        self.assertEqual((v.i32(mother, SEX), v.i32(father, SEX)), (1, 0))
        self.assertEqual((v.couple_of(made[0]), v.couple_of(made[1])), (made[1], made[0]))
        self.assertEqual(v.couples_logged, [(mother, father)])
        for index in made[2:]:
            child = v.record(index)
            self.assertTrue(40 <= v.i32(child, AGE) <= 240, "a child of 2 to 12")
            self.assertEqual(v.cstring(child + MOTHER_NAME), v.cstring(mother + NAME))
            self.assertEqual(v.cstring(child + FATHER_NAME), v.cstring(father + NAME))
            self.assertEqual((v.i32(child, MOTHER_HEAD), v.i32(child, FATHER_HEAD)),
                             (v.i32(mother, HEAD), v.i32(father, HEAD)))
        self.assertEqual(v.arrived, [(i, "Arrived at the Heathen camp with 3 others") for i in made])
        v.look(0)
        kept = v.known_entries()
        for index in made[2:]:
            self.assertIn((_identity(v, v.record(index)), 0), kept, "born a Heathen: never a former villager")

    def test_groups_of_three_to_five(self):
        for size_roll, couple_roll, size in ((0, 1, 3), (1, 1, 4), (2, 1, 5)):
            with self.subTest(size=size):
                v = Evo(arrivals="10")
                v.villager(0, heathen=True)
                made = _force_arrival(v, (3, size_roll), (2, couple_roll))
                self.assertEqual(len(made), size)
                self.assertEqual(v.arrived, [(i, f"Arrived at the Heathen camp with {size - 1} others") for i in made])
                self.assertEqual(v.couples_logged, [], "strangers")

    def test_a_group_of_five_as_a_couple_with_three_children(self):
        v = Evo(arrivals="10")
        v.villager(0, heathen=True)
        made = _force_arrival(v, (3, 2), (2, 0))
        self.assertEqual(len(made), 5)
        self.assertEqual(len(v.couples_logged), 1)
        for index in made[2:]:
            self.assertTrue(40 <= v.i32(v.record(index), AGE) <= 240, "a child of 2 to 12")

    def test_the_group_size_option(self):
        for option, size in (("# the owner's choice\ngroup_max = 1\n", 1), ("group_max=4\n", 4), ("group_max=9\n", 5)):
            with self.subTest(option=option):
                v = Evo(arrivals="10", options=option)
                v.villager(0, heathen=True)
                self.assertEqual(len(_force_arrival(v, (3, 2), (2, 1))), size, "cut to it; at most 5")

    def test_masks_85_blue_10_orange_5_red(self):
        for roll, mask in ((0, (1, 0)), (9, (1, 0)), (10, (0, 1)), (14, (0, 1)), (15, (0, 0)), (99, (0, 0))):
            with self.subTest(roll=roll):
                v = Evo(arrivals="10", options=ONE)
                v.villager(0, heathen=True)
                _floors_met(v)
                _force_arrival(v, *SINGLE, (100, roll))
                self.assertEqual(tuple(v.created[0][1][5:7]), mask)

    def test_the_mask_mix_option(self):
        v = Evo(arrivals="10", options=ONE + "mask_orange_percent=0\nmask_red_percent=0\n")
        v.villager(0, heathen=True)
        _floors_met(v)
        _force_arrival(v, *SINGLE, (100, 0))
        self.assertEqual(tuple(v.created[0][1][5:7]), (0, 0), "everyone blue")

    def test_before_the_last_heathen_never_from_nothing(self):
        v = Evo(arrivals="10", options=ONE)
        v.villager(0, heathen=False)                      # the clock: a believer; no Heathen alive
        self.assertEqual(_force_arrival(v, *SINGLE), [])

    def test_after_the_last_heathen_arrivals_come_with_nobody_there(self):
        # (with "Stop new Heathens arriving after The Last Heathen" unticked: Owner's Defaults)
        v = Evo(arrivals="10", options=ONE + "stop_after_last=0\n")
        v.solve(25)
        v.villager(0, heathen=False)
        self.assertEqual(len(_force_arrival(v, *SINGLE)), 1)

    def test_the_clock_is_one_roll_per_unit(self):
        v = Evo(arrivals="10", options=ONE)
        v.villager(0, heathen=True)
        v.look(0)
        # (tribe size Off: no conception roll between them)
        v.seed(first_output((4800, lambda r: r >= 100), (4800, lambda r: r >= 100), (4800, lambda r: r < 100),
                            *SINGLE))
        v.credit(v.record(0), 3)
        self.assertEqual(len(v.created), 1, "three units: three rolls, the third arrives")


def _fill(v: Evo, believers: int, heathens: int) -> None:
    for i in range(believers):
        v.villager(i, heathen=False, name=f"B{i}")
    for i in range(believers, believers + heathens):
        v.villager(i, heathen=True, name=f"H{i}", age=200)   # children: none pairs


@unittest.skipIf(_skip(), _skip() or "")
class RecordCap(unittest.TestCase):
    """Decision 18 as the owner changed it (2026-11-26: "they should grow normally"): Heathens grow in every
    population mode; the limit is the technical one -- "Room kept for believers" (the owner, 2026-11-28: 20 unless
    moved, at least 10) records kept free, so the believers' own are never blocked and the game never runs out."""

    def _arrive_five(self, v: Evo) -> int:
        return len(_force_arrival(v, *FIVE_STRANGERS))

    def test_every_mode_keeps_the_room_free_150(self):
        # spare = 150 - B - H - room, whatever the believers' cap
        for room, cases in (("room_kept=10\n", ((80, 40, 5), (80, 58, 2), (80, 60, 0), (20, 20, 5))),
                            (None, ((80, 40, 5), (80, 48, 2), (80, 50, 0), (20, 20, 5)))):
            for mode in ("stock", "stock+collections", "progression", "fixed"):
                for believers, heathens, made in cases:
                    with self.subTest(room=room, mode=mode, b=believers, h=heathens):
                        v = Evo(arrivals="10", options=room,
                                collections=(0x68, 0x50) if mode.endswith("collections") else ())
                        if mode == "progression":
                            _detour(v, 135)
                        elif mode == "fixed":
                            _detour(v, 90, fixed_bonus=60)
                        _fill(v, believers, heathens)
                        self.assertEqual(self._arrive_five(v), made)

    def test_the_room_is_never_under_ten(self):
        v = Evo(arrivals="10", options="room_kept=3\n")
        _fill(v, 80, 58)
        self.assertEqual(self._arrive_five(v), 2, "room_kept below 10 reads as 10")

    def test_the_256_build_in_all_three_modes(self):
        for mode in ("stock", "progression", "fixed"):
            for believers, heathens, made in ((100, 100, 5), (120, 114, 2), (120, 116, 0)):
                with self.subTest(mode=mode, b=believers, h=heathens):
                    v = Evo256(arrivals="10")
                    if mode == "progression":
                        _detour(v, 241)
                    elif mode == "fixed":
                        _detour(v, 90, fixed_bonus=166)
                    _fill(v, believers, heathens)
                    self.assertEqual(self._arrive_five(v), made)
                    self.assertTrue(all(i >= 150 for i, _ in v.created), "records past 150")

    def test_a_conception_waits_for_the_room(self):
        v = Grow()
        _fill(v, 80, 50)                                  # 132 with the couple: 18 free, under the 20 kept
        man, woman = _couple(v, 140, 141)
        self.assertEqual(v.couple_of(141), 140)
        v.seed(first_output(*GROW_HIT, (2, 1)))
        v.credit(v.record(0), 1)
        v.spots[man] = v.spots[woman] = (1, 1)
        v.look(0)
        self.assertEqual(v.conceived, [], "no conception into the room kept for believers")


@unittest.skipIf(_skip(), _skip() or "")
class TribeSize(unittest.TestCase):
    """The owner, 2026-11-28: "Heathen tribe size" (tribe_max), "How often the tribe changes" (change_tenths); and
    2026-12-05: "new heathens can spawn in groups of 3-5, every 6-8 hours" -- the arrivals' timer waits 60-80 units
    at 1x (10 an hour), then a group of 3-5 comes, cut to the places left; none at the limit; nobody is removed."""

    def _camp(self, options: str, heathens: int, *, arrivals: str = "10", arrive_wait: int = 1) -> Evo:
        """A camp whose arrivals' wait runs out on the clock's next unit (no food: the births' timer stands still)."""
        v = Evo(arrivals=arrivals, options=options)
        for i in range(heathens):
            v.villager(i, heathen=True, name=f"H{i}", age=600 if i < 2 else 100, sex=i % 2)
        _preset(v, [(1, 0)])                              # the two adults a couple already: no pairing roll
        _tribe_file(v, arrive_wait=arrive_wait)
        v.look(0)
        return v

    def _arrivals(self, options: str, heathens: int, *rolls, arrivals: str = "10") -> list[int]:
        v = self._camp(options, heathens, arrivals=arrivals)
        v.seed(first_output((21, lambda r: True), *rolls))  # the next wait drawn, then the group
        v.credit(v.record(0), 1)
        return v.created

    def test_the_wait_is_6_to_8_hours_scaled_by_the_arrivals_and_change_sliders(self):
        for arrivals, options, roll, wait in (("1", "", 0, 60), ("1", "", 20, 80), ("2", "", 0, 30),
                                              ("10", "", 20, 8), ("0.1", "", 0, 600),
                                              ("1", "change_tenths=20\n", 0, 30)):
            with self.subTest(arrivals=arrivals, options=options, roll=roll):
                v = self._camp("tribe_max=50\n" + options, 7, arrivals=arrivals, arrive_wait=0)
                v.seed(first_output((21, roll)))
                v.credit(v.record(0), 1)
                v.look(0)
                self.assertEqual(_tribe_words(v)[9], wait - 1, "drawn, then one unit gone; kept in the tribe file")
                self.assertEqual(v.created, [])

    def test_a_group_comes_when_the_wait_runs_out_and_not_before(self):
        v = self._camp("tribe_max=50\n", 7, arrive_wait=3)
        v.credit(v.record(0), 2)
        self.assertEqual(v.created, [], "two units of three")
        v.seed(first_output((21, lambda r: True), (3, 1), (2, 1)))
        v.credit(v.record(0), 1)
        self.assertEqual(len(v.created), 4, "the third unit: a group (of four here)")

    def test_off_no_arrivals_and_the_timer_stands_still(self):
        v = self._camp("tribe_max=50\n", 7, arrivals="0", arrive_wait=5)
        v.credit(v.record(0), 50)
        v.look(0)
        self.assertEqual((v.created, _tribe_words(v)[9]), ([], 5))

    def test_at_the_limit_nothing_and_nobody_leaves(self):
        self.assertEqual(self._arrivals("tribe_max=50\n", 50, (3, 2), (2, 1)), [], "at the limit: nothing")
        v = Evo(arrivals="10", options="tribe_max=10\n")
        for i in range(14):
            v.villager(i, heathen=True, name=f"H{i}")
        v.look(0)
        v.credit(v.record(0), 50)
        self.assertEqual([v.read(v.record(i) + PRESENT, 1) for i in range(14)], [b"\x01"] * 14,
                         "over the limit: nobody leaves")

    def test_a_group_never_passes_the_limit(self):
        made = self._arrivals("tribe_max=10\n", 8, (3, 2), (2, 1))
        self.assertEqual(len(made), 2, "a group of five trimmed to the two places left")

    def test_short_of_children_an_arrival_is_a_family(self):
        v = self._camp("tribe_max=50\n", 3)
        v.seed(first_output((21, lambda r: True), (3, 0)))
        v.credit(v.record(0), 1)
        self.assertEqual(len(v.created), 3, "a couple with their child (fewer than 5 children of 50)")
        self.assertEqual(len(v.couples_logged), 1)

    def test_the_limit_is_kept_within_the_table_and_at_least_ten(self):
        self.assertEqual(len(self._arrivals("tribe_max=4\n", 9, (3, 0), (2, 1))), 1, "4 reads as 10")

    def test_after_the_last_heathen_a_group_comes_to_an_empty_camp(self):
        v = Evo(arrivals="10", options="tribe_max=50\nstop_after_last=0\n")
        v.solve(25)
        v.villager(0, heathen=False)                      # the clock: a believer; no Heathen left
        _tribe_file(v, arrive_wait=1)
        v.look(0)
        v.seed(first_output((21, lambda r: True), (3, 2), (2, 1)))
        v.credit(v.record(0), 1)
        self.assertEqual(len(v.created), 5, "the camp starts again from nobody")

    def test_stop_after_the_last_heathen_no_arrivals_after_it(self):
        # The owner, 2026-12-05: "Stop new Heathens arriving after The Last Heathen" -- ON in Default Patches (and
        # when the key is missing), OFF in Owner's Defaults; arrivals only.
        for options in ("tribe_max=50\nstop_after_last=1\n", "tribe_max=50\n"):
            for camp in (0, 7):
                with self.subTest(options=options, camp=camp):
                    v = Evo(arrivals="10", options=options)
                    v.solve(25)
                    v.villager(0, heathen=False)                      # the clock: a believer
                    for i in range(1, camp + 1):
                        v.villager(i, heathen=True, name=f"H{i}", age=600, sex=i % 2)
                    _tribe_file(v, arrive_wait=1)
                    v.look(0)
                    v.credit(v.record(0), 200)
                    self.assertEqual(v.created, [], "no arrivals after The Last Heathen")
        v = Evo(arrivals="10", options="tribe_max=50\nstop_after_last=1\n")
        v.villager(0, heathen=True, sex=0, name="Kalo", age=600)
        v.villager(1, heathen=True, sex=1, name="Mele", age=600)
        _preset(v, [(0, 1)])
        _tribe_file(v, arrive_wait=1)
        v.look(0)
        v.seed(first_output((21, lambda r: True), (3, 2), (2, 1)))
        v.credit(v.record(0), 1)
        self.assertTrue(v.created, "before The Last Heathen the setting changes nothing")

    def test_before_the_last_heathen_never_to_an_empty_camp(self):
        v = Evo(arrivals="10", options="tribe_max=50\n")
        v.villager(0, heathen=False)
        _tribe_file(v, arrive_wait=1)
        v.look(0)
        v.credit(v.record(0), 200)
        self.assertEqual(v.created, [])


@unittest.skipIf(_skip(), _skip() or "")
class CatchUpArrivals(unittest.TestCase):
    """"Catch up is the most important thing": 1, 3 and 10 days away run every arrivals' wait in turn (a group of
    3-5 every 6-8 hours), never past the tribe size; a day played unit by unit brings as many."""

    def _camp(self, tribe_max: int = 100) -> Evo:
        v = Evo(arrivals="1", options=f"tribe_max={tribe_max}\n")
        v.villager(0, heathen=True, sex=0, name="Kalo", age=400)
        v.villager(1, heathen=True, sex=1, name="Mele", age=400)
        _preset(v, [(0, 1)])
        _tribe_file(v)
        v.look(0)
        return v

    def test_one_three_and_ten_days_away(self):
        # 1 day: 3 or 4 waits of 60-80 run out (groups of 3-5: 9..20); 3 days: 9..12 waits (27..60); 10 days: the
        # camp at its size of 100 (98 places).
        for days, low, high in ((1, 9, 20), (3, 27, 60), (10, 98, 98)):
            for seed in (1, 2, 3):
                with self.subTest(days=days, seed=seed):
                    v = self._camp()
                    v.seed(first_output((7, seed)))
                    v.credit(v.record(0), days * DAY)
                    self.assertGreaterEqual(len(v.created), low)
                    self.assertLessEqual(len(v.created), high)

    def test_never_past_the_tribe_size(self):
        v = self._camp(tribe_max=12)
        v.credit(v.record(0), 10 * DAY)
        self.assertEqual(len(v.created), 10, "a size of 12: ten places, then none")

    def test_a_day_played_unit_by_unit(self):
        v = self._camp()
        for _ in range(DAY):
            v.credit(v.record(0), 1)
        self.assertGreaterEqual(len(v.created), 9)
        self.assertLessEqual(len(v.created), 20)


@unittest.skipIf(_skip(), _skip() or "")
class Roles(unittest.TestCase):
    """Decision 6: the Chief and the Masters (13-16) go on in the camp once their puzzle is solved."""

    def _camp(self, v: Village, role: int) -> int:
        holder = v.villager(1, heathen=True, role=role, name="Holder", age=900)
        v.villager(3, heathen=True, role=2, name="Elder", age=700, orange=0, red=0)
        v.villager(4, heathen=True, role=1, name="Younger", age=500)
        v.villager(5, heathen=True, role=0, name="Child", age=100)
        v.villager(6, heathen=True, role=14, name="Scientist", age=990)
        return holder

    def test_for_show_before_the_last_heathen(self):
        for role, puzzle, skills, mask, title in (
                (13, 16, (100.0,) * 6, (0, 1), "Heathen Tribal Chief"),   # the owner, 2026-12-05
                (16, 5, (90.0, 0, 0, 0, 0, 0), (1, 0), "Heathen Master Farmer"),
                (14, 13, (0, 0, 0, 90.0, 0, 0), (1, 0), "Heathen Master Scientist"),
                (15, 9, (0, 0, 0, 0, 90.0, 0), (1, 0), "Heathen Master Builder")):
            with self.subTest(role=role):
                v = Evo(story=True)
                v.solve(puzzle)
                holder = self._camp(v, role)
                _due_to_die(v, holder)
                v.life_tick()
                heir = v.record(3)
                self.assertEqual(v.i32(heir, ROLE), 2, "the role for show: still an ordinary Heathen")
                self.assertEqual(struct.unpack("<6f", v.read(heir + SKILLS, 24)), skills)
                self.assertEqual((v.read(heir + ORANGE, 1)[0], v.read(heir + RED, 1)[0]), mask)
                self.assertEqual(v.titles, [(3, title)])
                self.assertEqual(v.roles_logged, [(3, role)], "a Took the role record")

    def test_the_role_for_show_goes_on_at_the_heirs_death(self):
        v = Evo(story=True)
        v.solve(16)
        holder = self._camp(v, 13)
        _due_to_die(v, holder)
        v.life_tick()
        _due_to_die(v, v.record(3))
        v.life_tick()
        self.assertEqual(v.roles_logged, [(3, 13), (4, 13)])

    def test_a_show_chief_who_converts_is_a_real_retired_chief(self):
        """The owner, 2026-11-26: "Real role when he converts" -- role 13 on the believer (the game's own "Retired
        Chief" title and Spreading the Word), the show title taken off; any sex.  A show Master who converts just
        stops being one, and their "Heathen Master ..." title is taken off too (Codex, #883)."""
        for role, puzzle, sex in ((13, 16, 1), (13, 16, 0), (15, 9, 1)):
            with self.subTest(role=role, sex=sex):
                v = Evo(story=True)
                v.solve(puzzle)
                holder = self._camp(v, role)
                v.put32(v.record(3) + SEX, sex)
                _due_to_die(v, holder)
                v.life_tick()
                heir = v.record(3)
                v.write(heir + FACTION, b"\x00")              # preached to: a believer
                v.look(4)
                if role == 13:
                    self.assertEqual(v.i32(heir, ROLE), 13, "a real Retired Chief")
                    self.assertEqual(v.titles[-1], (3, ""), "the show title taken off")
                else:
                    self.assertEqual(v.i32(heir, ROLE), 2, "an ordinary believer")
                    self.assertEqual(v.titles, [(3, "Heathen Master Builder"), (3, "")],
                                     "the show Master's title taken off")
                v.write(heir + FACTION, b"\x01")              # a Heathen again: no longer a show holder
                v.put32(heir + ROLE, 2)
                v.look(4)
                _due_to_die(v, heir)
                v.life_tick()
                self.assertEqual(v.roles_logged, [(3, role)], "nothing passes on")

    def test_a_show_master_who_retires_hands_on_the_title_too(self):
        """Codex, #883: the "Heathen Master ..." title goes with the role -- off the retiring elder, onto the heir."""
        v = Evo(story=True)
        v.solve(9)
        holder = self._camp(v, 15)
        _due_to_die(v, holder)
        v.life_tick()
        heir = v.record(3)
        self.assertEqual(v.titles, [(3, "Heathen Master Builder")])
        v.put32(heir + AGE, ELDER_AT_MEDICINE_1)            # the show Master is an elder now
        v.look(4)
        self.assertEqual(v.titles, [(3, "Heathen Master Builder"), (3, ""), (4, "Heathen Master Builder")])
        self.assertEqual(v.retired_logged, [(3, 15)])

    def test_the_real_role_after_the_last_heathen(self):
        v = Evo()
        v.solve(16)
        v.solve(25)
        holder = self._camp(v, 13)
        v.write(v.record(3) + ORANGE, b"\x01")
        _due_to_die(v, holder)
        v.life_tick()
        heir = v.record(3)
        self.assertEqual(v.i32(heir, ROLE), 13, "the real role: the Chief's own mask art")
        self.assertEqual((v.read(heir + ORANGE, 1)[0], v.read(heir + RED, 1)[0]), (0, 0))
        self.assertEqual(v.roles_logged, [(3, 13)])
        self.assertEqual(v.titles, [])

    def _store(self, v: Evo) -> list:
        """The Origins mask store stood in for ("VVFP Origins Icons.dll" with Heathens Keep Masks): what it keeps."""
        kept: list = []
        stub = v.alloc(0x10)
        v.stub(stub, lambda p: (kept.append((p.arg(0), p.arg(1))), (1, 8))[1])
        base, proc = v._module, v._proc

        def module(p, base=base):
            name = p.cstring(p.arg(0)) if p.arg(0) else ""
            return (0x0B600000, 4) if name in ("VVFP Origins Icons.dll", "VVFP Heathens Keep Masks.dll") else base(p)

        def find(p, proc=proc):
            if p.arg(0) == 0x0B600000:
                return (stub if p.cstring(p.arg(1)) == "VvfpMaskKeep" else 0), 8
            return proc(p)
        v.api_handlers["GetModuleHandleA"] = module
        v.api_handlers["GetProcAddress"] = find
        return kept

    def test_a_masters_purple_goes_only_to_a_blue_heir(self):
        """The owner, 2026-12-06: "only blue mastered heathens can change masks into purple, not orange or red
        ones".  The eldest blue Heathen takes a Master's place (its purple), past an older orange or red one; with
        nobody blue, the place stays empty.  The Chief's mask is not purple: an orange heir may take his."""
        for mask in (ORANGE, RED):
            with self.subTest(mask=mask):
                v = Evo()
                kept = self._store(v)
                v.solve(13)
                holder = self._camp(v, 14)
                v.write(v.record(3) + mask, b"\x01")   # the eldest: orange or red
                _due_to_die(v, holder)
                v.life_tick()
                self.assertEqual(kept, [(v.record(4), 4)], "the next eldest, blue, wears the purple")
                self.assertEqual(v.roles_logged, [(4, 14)])
                self.assertEqual(v.read(v.record(3) + mask, 1), b"\x01", "the elder's own mask kept")
        v = Evo()
        kept = self._store(v)
        v.solve(13)
        holder = self._camp(v, 14)
        v.write(v.record(3) + ORANGE, b"\x01")
        v.write(v.record(4) + RED, b"\x01")
        _due_to_die(v, holder)
        v.life_tick()
        self.assertEqual((kept, v.roles_logged), ([], []), "nobody blue: the place stays empty")
        v = Evo()
        kept = self._store(v)
        v.solve(16)
        holder = self._camp(v, 13)
        v.write(v.record(3) + ORANGE, b"\x01")
        _due_to_die(v, holder)
        v.life_tick()
        self.assertEqual(v.roles_logged, [(3, 13)], "the Chief's place: any Heathen")

    def test_for_show_masks_through_the_origins_store(self):
        """The owner: "for show masters = purple masks (no puzzles)"; the Chief's own mask art for show.  The game
        draws those only from the puzzle roles, so they go in the Origins store "Heathens Keep Their Masks When
        Converted" draws (4 purple, 5 the Chief's); the kind bytes stay 0.  A holder's death puts it back to blue."""
        for role, puzzle, mask in ((14, 13, 4), (13, 16, 5)):
            with self.subTest(role=role):
                v = Evo()
                kept = []
                stub = v.alloc(0x10)
                v.stub(stub, lambda p: (kept.append((p.arg(0), p.arg(1))), (1, 8))[1])
                base = v._module

                def module(p, base=base):
                    name = p.cstring(p.arg(0)) if p.arg(0) else ""
                    if name in ("VVFP Origins Icons.dll", "VVFP Heathens Keep Masks.dll"):
                        return 0x0B600000, 4
                    return base(p)
                proc = v._proc

                def find(p, proc=proc):
                    if p.arg(0) == 0x0B600000:
                        return (stub if p.cstring(p.arg(1)) == "VvfpMaskKeep" else 0), 8
                    return proc(p)
                v.api_handlers["GetModuleHandleA"] = module
                v.api_handlers["GetProcAddress"] = find
                v.solve(puzzle)
                holder = self._camp(v, role)
                _due_to_die(v, holder)
                v.life_tick()
                heir = v.record(3)
                self.assertEqual(kept, [(heir, mask)])
                self.assertEqual((v.read(heir + ORANGE, 1)[0], v.read(heir + RED, 1)[0]), (0, 0))
                _due_to_die(v, heir)
                v.life_tick()
                self.assertEqual(kept[1], (heir, 1), "its stored mask back to blue when it dies")

    def test_any_sex_holds_a_role(self):
        """The owner: every later holder "can be any sex" -- the eldest, man or woman; a puzzle Heathen lost before
        the puzzle is solved is replaced by one of the lost one's sex (the owner, 2026-12-05: "a new replacement of
        the same gender"), the Chief and Farmer too."""
        v = Evo(story=True)
        v.solve(16)
        holder = self._camp(v, 13)
        v.put32(v.record(3) + SEX, 1)                     # the eldest is a woman
        _due_to_die(v, holder)
        v.life_tick()
        self.assertEqual(v.roles_logged, [(3, 13)])
        for role in (13, 16):
            for sex in (0, 1):
                with self.subTest(role=role, sex=sex):
                    v = Evo()
                    holder = self._camp(v, role)
                    v.put32(holder + SEX, sex)
                    v.look(3)                             # seen
                    v.write(holder + PRESENT, b"\x00")    # lost anyway
                    v.look(3)
                    self.assertEqual((v.created[0][1][7], v.created[0][1][3]), (role, sex), "the lost one's sex")

    def test_a_regrown_camp_gets_a_real_chief_and_masters(self):
        v = Evo()
        for puzzle in (1, 5, 9, 13, 16, 17, 25):
            v.solve(puzzle)
        for i in range(1, 6):
            v.villager(i, heathen=True, role=1, name=f"A{i}", age=400 + 20 * i, sex=i % 2)
        v.villager(9, heathen=True, role=0, name="Kid", age=100)
        v.look(1)
        self.assertEqual(v.roles_logged, [], "5 adults: not yet")
        v.villager(6, heathen=True, role=2, name="Sixth", age=900, sex=1)
        for _ in range(5):
            v.look(1)
        self.assertEqual(v.roles_logged, [(6, 13), (5, 14), (4, 15), (3, 16)], "one a look, the eldest first")
        self.assertEqual([v.i32(v.record(i), ROLE) for i in (6, 5, 4, 3)], [13, 14, 15, 16], "the real roles")

    def test_while_the_puzzle_is_unsolved_the_stock_chief(self):
        v = Evo(story=True)
        holder = self._camp(v, 13)
        v.look(3)
        self.assertEqual(v.i32(holder, AGE), 1000, "kept at the stock camp's age")
        _due_to_die(v, holder)
        v.life_tick()
        self.assertEqual(v.i32(holder, HEALTH), 90, "immune: never dies of old age before the puzzle is solved")
        v.write(holder + PRESENT, b"\x00")                # lost anyway
        v.look(3)
        self.assertEqual(v.roles_logged, [])
        self.assertEqual(v.created[0][1][7], 13, "a new Chief by the stock camp's set-up")

    def test_not_without_the_expansion(self):
        v = Evo(flags=(TRIBE,), story=True)
        v.solve(16)
        holder = self._camp(v, 13)
        _due_to_die(v, holder)
        v.life_tick()
        self.assertEqual(v.roles_logged, [])


def _mommy_lost(v: Evo, mommy: int) -> None:
    """The Heathen Mommy (her puzzle unsolved, carrying her puzzle infant) seen by a look, then lost anyway: the next
    look makes her replacement (puzzle_guard.inc)."""
    v.put32(mommy + PREGNANT, 400)
    v.put32(mommy + LITTER, 1)
    v.look(3)
    v.write(mommy + PRESENT, b"\x00")
    v.look(3)


@unittest.skipIf(_skip(), _skip() or "")
class ConceptionLogFix(unittest.TestCase):
    """Every forced conception gets its Conception record (the game's hook at 0x465F34 skips forced ones)."""

    def test_the_tribe_rows_conception(self):
        v = Evo(flags=(TRIBE,))
        man = v.villager(1, heathen=True, sex=0, name="Kalo")
        woman = v.villager(2, heathen=True, sex=1, name="Mele")
        v.put32(woman + AGE, 601)
        v.rand_answers.extend([0, 0])
        v.life_tick()
        self.assertEqual(v.conceptions, [(woman, man, 1)])

    def test_the_heathen_mommys_infant(self):
        v = Evo(flags=(TRIBE,))
        other = v.villager(3, heathen=True, sex=1, name="Vaihi", age=400)
        r = v.villager(2, heathen=True, role=17, sex=1, name="Ahi", age=400)
        _mommy_lost(v, r)
        mommy = v.record(v.created[0][0])
        self.assertEqual(v.conceptions, [(mommy, other, 1)], "named, of either sex (the owner)")

    def test_an_island_events_pregnancy(self):
        v = Evo(flags=("VVFP Heathen Aging Events.txt",))
        man = v.villager(1, heathen=True, sex=0, name="Kalo")
        woman = v.villager(2, heathen=True, sex=1, name="Mele")
        self.assertEqual(v.export("VvfpHeathenAgingEventPregnancy", 5, 2, 1, 2, 0), 2)
        self.assertEqual(v.conceptions, [(woman, man, 2)])

    def test_the_mommys_other_parent_is_never_unknown(self):
        """No adult Heathen to name: her own infant's other parent; and nobody recorded: the eldest Heathen."""
        for recorded, expected in (("Old Partner", "Old Partner"), ("", "Little One")):
            with self.subTest(recorded=recorded):
                v = Evo(flags=(TRIBE,))
                v.villager(3, heathen=True, sex=1, name="Little One", age=100)
                r = v.villager(2, heathen=True, role=17, sex=1, name="Ahi", age=400)
                v.write(r + 0x1C10, recorded.encode() + b"\0")
                _mommy_lost(v, r)
                mommy = v.record(v.created[0][0])
                self.assertEqual(v.cstring(mommy + 0x1C10), expected, "her infant's other parent, by name")


@unittest.skipIf(_skip(), _skip() or "")
class LifeBridge(unittest.TestCase):
    """heathen_evo.h section 3: VvfpHeathenLifeUnit for every aging Heathen's unit, and the sick byte's question."""

    def test_a_unit_calls_life_and_an_idle_pass_asks_about_the_sick_byte(self):
        v = Evo(life=True)
        h = v.villager(1, heathen=True)
        v.look(1)                                         # the export found
        v.put32(h + AGE, 601)
        v.life_tick()
        self.assertIn((h, 0x101), v.life_calls, "HE_LIFE_UNIT | HE_LIFE_ROW")
        self.assertIn((h, 0x100), v.life_calls, "then idle (the tick's next pass)")

    def test_the_sick_byte_kept_only_when_life_says_so(self):
        for answer, sick in ((1, 1), (2, 0), (0, 0)):
            with self.subTest(answer=answer):
                v = Evo(life=True)
                h = v.villager(1, heathen=True)
                v.look(1)
                v.life_answer = answer
                v.write(h + SICK, b"\x01")
                v.life_tick()
                self.assertEqual(v.read(h + SICK, 1)[0], sick)

    def test_without_life_or_the_expansion_the_stock_skip(self):
        for flags in ((EVO,), (TRIBE,)):
            with self.subTest(flags=flags):
                v = Evo(flags=flags, life=flags == (TRIBE,))
                h = v.villager(1, heathen=True)
                v.look(1)
                v.life_answer = 1
                v.write(h + SICK, b"\x01")
                v.life_tick()
                self.assertEqual(v.read(h + SICK, 1)[0], 0)
                self.assertEqual(v.life_calls, [])

    def test_nobody_is_held_once_the_roles_own_puzzle_is_solved(self):
        """The owner, 2026-12-05: after a solve the replacements live by "the same rules as the normal heathens";
        2026-12-06: "after the solve and the chief's puzzle is done, they can be an ordinary heathen too, of any
        sex".  HE_LIFE_HELD (0x200) goes only with the Chief before his own puzzle (16) -- who is the stock game's
        then and never reaches Heathen Life at all -- so once a role's own puzzle is solved its holder, real or for
        show (pass_role), the Chief included, is never held."""
        for role, puzzle in ((13, 16), (14, 13), (15, 9), (16, 5)):
            held = 0
            with self.subTest(role=role, kind="real"):
                v = Evo(life=True)
                v.solve(puzzle)
                h = v.villager(1, heathen=True, role=role, age=600)
                v.look(1)
                v.put32(h + AGE, 601)
                v.life_tick()
                self.assertIn((h, 0x101 | held), v.life_calls)
            with self.subTest(role=role, kind="for show"):
                v = Evo(life=True)
                v.solve(puzzle)
                holder = v.villager(1, heathen=True, role=role, name="Holder", age=900)
                heir = v.villager(3, heathen=True, role=2, name="Heir", age=700)
                v.villager(4, heathen=True, role=1, name="Younger", age=500)
                _due_to_die(v, holder)
                v.life_tick()
                skills = struct.unpack("<6f", v.read(heir + SKILLS, 24))
                self.assertIn(100.0 if role == 13 else 90.0, skills, "the heir took the role for show (pass_role)")
                v.life_calls.clear()
                v.look(3)                                 # Heathen Life is reached from the periodic look (evo_pass)
                v.put32(heir + AGE, v.i32(heir, PROCESSED) + 1)
                v.life_tick()
                self.assertIn((heir, 0x101 | held), v.life_calls, "the heir for show")
        with self.subTest(role=13, kind="before his own puzzle"):
            v = Evo(life=True)
            for other in (1, 5, 9, 13, 17):                 # every other puzzle Heathen's puzzle solved
                v.solve(other)
            v.unsolve(16)
            h = v.villager(1, heathen=True, role=13, age=1000)
            v.look(1)
            v.put32(h + AGE, 1001)
            v.life_tick()
            self.assertEqual([c for c in v.life_calls if c[0] == h and c[1] & 0xFF == 1], [],
                             "immune: no Heathen Life unit at all (puzzle_guard.inc)")


FOOD = 0x51D34C
HE_LIFE_HANDLED, HE_LIFE_DIES, HE_LIFE_STARVED = 2, 4, 8


@unittest.skipIf(_skip(), _skip() or "")
class DeathsFromLife(unittest.TestCase):
    """The owner, 2026-12-04: "nonprotected heathens can die from events, starvation, disease like normal villagers."
    and, on replacing them in a famine, "Only after food is back".  Heathen Life's HE_LIFE_DIES (HE_LIFE_STARVED: of
    starvation) is a death by gone() with the game's cause; while the food store is 0 its replacement is owed, then
    made once there is food, its Arrived record saying the real cause."""

    def _village(self, food: int) -> tuple[Evo, int, int]:
        v = Evo(life=True)
        h = v.villager(1, heathen=True)
        other = v.villager(9, heathen=True, name="Other")   # another Heathen alive: never from nothing
        v.look(1)
        v.put32(FOOD, food)
        return v, h, other

    def test_starvation_in_a_famine_is_replaced_only_after_food_is_back(self):
        v, h, other = self._village(0)
        v.life_answer = HE_LIFE_HANDLED | HE_LIFE_DIES | HE_LIFE_STARVED
        v.put32(h + AGE, 601)
        v.life_tick()
        self.assertEqual(v.i32(h, HEALTH), 0, "died")
        self.assertEqual(v.created, [], "no replacement while the food store is 0")
        v.life_answer = HE_LIFE_HANDLED
        v.put32(other + AGE, 601)
        v.life_tick()
        self.assertEqual(v.created, [], "still none")
        self.assertEqual(v.u32(FOOD), 0, "the food store is never changed")
        v.put32(FOOD, 50)
        v.put32(other + AGE, 602)
        v.life_tick()
        self.assertEqual(len(v.created), 1)
        self.assertEqual(v.arrived[-1][1], "Replaced a Heathen who died of starvation")

    def test_a_death_of_disease_with_food_is_replaced_at_once(self):
        v, h, _other = self._village(400)
        v.life_answer = HE_LIFE_HANDLED | HE_LIFE_DIES
        v.put32(h + AGE, 601)
        v.life_tick()
        self.assertEqual(v.i32(h, HEALTH), 0)
        self.assertEqual(len(v.created), 1)
        self.assertEqual(v.arrived[-1][1], "Replaced a Heathen who died of disease")


@unittest.skipIf(_skip(), _skip() or "")
class DeathByAnotherPath(unittest.TestCase):
    """Approved 2026-12-04 as a bug fix: a stock island event's damage (AddHealth 0x4758F0, e.g. 0x416F49 or the
    group harm 0x470BF0) can take an ordinary Heathen to 0 health without gone(); the next look gives it gone()'s
    bookkeeping as an island event's loss (the replacement, the partner), leaving the health and the body as the
    game left them.  A save's old bodies are never taken for new deaths.  A puzzle Heathen whose puzzle is unsolved
    is replaced at once by the guard (the owner, 2026-12-05), its body losing the role."""

    def test_a_heathen_seen_alive_then_dead_is_replaced_as_an_event_loss(self):
        v = Evo()
        h = v.villager(1, heathen=True)
        v.villager(9, heathen=True, name="Other")
        v.look(1)                                         # seen alive
        v.put32(h + HEALTH, 0)                            # a stock event's AddHealth took the last point
        v.look(9)
        self.assertEqual(len(v.created), 1)
        self.assertEqual(v.arrived[-1][1], "Replaced a Heathen lost in an island event")
        self.assertEqual(v.read(h + PRESENT, 1), b"\x01", "the body is the game's")
        v.look(9)
        self.assertEqual(len(v.created), 1, "once")

    def test_an_event_death_tells_heathen_life_of_the_living_partner(self):
        """MOURNING (the owner, 2026-12-12): an island event's damage leaves the health at 0 before the next look;
        Heathen Life still hears of the death with the living partner, so the partner mourns (Codex, PR #1014)."""
        v = Evo(life=True)
        died: list[tuple[int, int]] = []
        stub = v.alloc(0x10)
        v.stub(stub, lambda p: (died.append((p.arg(0), struct.unpack("<i", struct.pack("<I", p.arg(1)))[0])),
                                (0, 8))[1])
        v.life_exports = {"VvfpHeathenLifeDied": stub}
        man, woman = _couple(v)
        v.villager(9, heathen=True, name="Other")
        self.assertEqual(v.couple_of(1), 2, "a couple")
        v.look(9)                                         # both seen alive
        v.put32(man + HEALTH, 0)                          # a stock event's AddHealth took the last point
        v.look(9)
        self.assertEqual(died, [(man, 2)], "told once, with the living partner's record")
        self.assertEqual(v.couple_of(2), -1, "then the partner is forgotten")

    def test_an_old_body_in_a_save_is_never_a_new_death(self):
        v = Evo()
        h = v.villager(1, heathen=True)
        v.villager(9, heathen=True, name="Other")
        v.put32(h + HEALTH, 0)                            # dead before the village was opened
        v.look(9)
        v.look(9)
        self.assertEqual(v.created, [])

    def test_a_puzzle_heathen_killed_anyway_is_replaced_by_the_guard(self):
        v = Evo()
        h = v.villager(1, heathen=True, role=12, age=400, sex=1)
        v.villager(9, heathen=True, name="Other")
        v.look(1)
        v.put32(h + HEALTH, 0)
        v.look(9)
        self.assertEqual([(a[7], a[3]) for _, a in v.created], [(12, 1)], "the same role, the same sex")
        self.assertEqual(v.arrived[-1][1], "Replaced a puzzle Heathen before the puzzle was solved")
        self.assertEqual(v.i32(h, ROLE), 0, "the body loses the role: the role finder finds the new one")
        self.assertEqual(v.read(h + PRESENT, 1), b"\x01", "the body is the game's")
        v.look(9)
        self.assertEqual(len(v.created), 1, "once")


class _Lost(Evo):
    """Evo with Cause of Death's VvfpCauseHeathenBabyLost stood in: (game, index, babies, what, pregnant then)."""

    def before_start(self):
        super().before_start()
        self.lost: list[tuple[int, int, int, str, int]] = []
        at = self.alloc(0x10)
        self.cod_exports["VvfpCauseHeathenBabyLost"] = at
        self.stub(at, lambda p: (self.lost.append(
            (p.arg(0), p.arg(1), p.arg(2), p.cstring(p.arg(3)), self.i32(self.record(p.arg(1)), PREGNANT))),
            (0, 16))[1])


DIED_WORDS = "the mother died while nursing; never born"
TAKEN_WORDS = "the mother disappeared while nursing; never born"


@unittest.skipIf(_skip(), _skip() or "")
class HeathenMotherLost(unittest.TestCase):
    """The owner, 2026-12-06: everything is logged; and (2026-10-09) "Nursing mothers who die will only produce a
    grave for the mother (nursing child just disappears)".  A Heathen mother lost while she carries a baby this
    companion conceived (and logged) gets the believers' own "Lost before birth" record, through Cause of Death's
    VvfpCauseHeathenBabyLost, in the believer path's words (cod_lost.inc lost_record), called while the pregnancy is
    still on her record.  A pregnancy this companion never conceived (never logged) gets none."""

    def _expecting(self, litter: int = 2) -> tuple[_Lost, int]:
        v = _Lost(extra=(EVENTS,))
        v.villager(1, heathen=True, sex=0, name="Kalo")
        woman = v.villager(4, heathen=True, sex=1, name="Mele")
        v.villager(9, heathen=True, name="Other")
        v.look(9)
        self.assertEqual(v.export("VvfpHeathenAgingEventPregnancy", 5, 4, 1, litter, 0), litter)
        self.assertNotEqual(v.i32(woman, PREGNANT), 0)
        return v, woman

    def test_an_island_events_death_or_disappearance_closes_her_conception(self):
        # (how 2: an island event's death whose body is not recovered -- taken like a disappearance, but "died")
        for how, words in ((0, DIED_WORDS), (1, TAKEN_WORDS), (2, DIED_WORDS)):
            for litter in (1, 2, 3):
                with self.subTest(how=how, litter=litter):
                    v, woman = self._expecting(litter)
                    pregnant = v.i32(woman, PREGNANT)
                    self.assertGreater(v.export("VvfpHeathenAgingEventGone", 5, 4, how, 0), 0)
                    self.assertEqual(v.lost, [(5, 4, litter, words, pregnant)])

    def test_a_death_with_no_body_is_taken_as_a_disappearance_is(self):
        """How 2 differs from 1 only in the words: no body, the record left for the event, the replacement owed."""
        for how in (1, 2):
            with self.subTest(how=how):
                v, woman = self._expecting(1)
                self.assertEqual(v.export("VvfpHeathenAgingEventGone", 5, 4, how, 0), 1, "taken: no body")
                self.assertEqual(v.read(woman + PRESENT, 1), b"\x00")
                self.assertEqual(v.created, [], "owed: never made in the record before the event logs it")

    def test_a_death_by_another_path_closes_it_too(self):
        v, woman = self._expecting(2)
        v.look(9)
        v.put32(woman + HEALTH, 0)                       # a stock event's damage: the body is the game's
        v.look(9)
        self.assertEqual([(i, b, w) for _g, i, b, w, _p in v.lost], [(4, 2, DIED_WORDS)])
        v.look(9)
        self.assertEqual(len(v.lost), 1, "once")

    def test_after_the_birth_or_with_a_pregnancy_we_never_conceived_nothing(self):
        v = _Lost(extra=(EVENTS,))
        woman = v.villager(4, heathen=True, sex=1, name="Mele")
        v.villager(9, heathen=True, name="Other")
        v.look(9)
        v.put32(woman + PREGNANT, 500)                   # never conceived here: no Conception was logged for it
        v.put32(woman + LITTER, 1)
        self.assertGreater(v.export("VvfpHeathenAgingEventGone", 5, 4, 0, 0), 0)
        self.assertEqual(v.lost, [])
        v, woman = self._expecting(1)
        v.put32(woman + PREGNANT, 0)                     # born (or cleared) before she was lost
        self.assertGreater(v.export("VvfpHeathenAgingEventGone", 5, 4, 0, 0), 0)
        self.assertEqual(v.lost, [])


class OfflineFiles(unittest.TestCase):
    def test_copy_slot_retags_the_couples_file(self):
        import vv_copy_slot
        made = struct.pack("<5I", 0x31434856, 1, 5, 1, 1) + struct.pack("<4I", 7, 8, 600, 0)
        moved = vv_copy_slot.transform_binary(made, 1, 3, {}, "Tribe", "Tribe")
        self.assertEqual(struct.unpack_from("<I", moved, 16)[0], 3)
        self.assertEqual(moved[:16] + moved[20:], made[:16] + made[20:])

    def test_the_rename_planner_rekeys_both_partners(self):
        import tempfile
        import inspect
        import vv_last_names as ln
        self.assertIn('b"VHC1", {1: 16}, game, 20, 0, title_map', inspect.getsource(ln.plan_renames))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "Heathen Couples - Save 1.dat"
            original = struct.pack("<5I", 0x31434856, 1, 5, 2, 1) + struct.pack(
                "<8I", 0xA1, 0xB1, 600, 0, 0xB2, 0xA1, 700, 0)
            path.write_bytes(original)
            plan = ln.Plan({})
            ln._plan_u32_file(plan, path, b"VHC1", {1: 16}, 5, 20, 0, {0xA1: 0xC1}, "Heathen Couples", {},
                              more_fields=(4,))
            after = plan.changes[0].updated
            self.assertEqual(struct.unpack_from("<8I", after, 20), (0xC1, 0xB1, 600, 0, 0xB2, 0xC1, 700, 0))


class TheHeader(unittest.TestCase):
    def test_the_shared_names(self):
        text = (ROOT / "native" / "shared" / "heathen_evo.h").read_text(encoding="utf-8")
        for name in (EVO, BIRTHS_FILE, ARRIVALS_FILE, OPTIONS_FILE, "VvfpHeathenLifeUnit", "VvfpHeathenAgingCoupleOf",
                     "VvfpHeathenMausoleumIsHeathenGrave", "VvfpHeathenMausoleumVillageReset",
                     "WriteParentageHeathenCouple", "VvfpCauseHeathenRole", "0x31434856u", "0x314D4856u"):
            self.assertIn(name, text)



def _couples_path(slot: int) -> str:
    return (f"C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save {slot}\\Data\\Heathen Couples\\"
            f"Heathen Couples - Save {slot}.dat")


class LockableEvo(Evo):
    """An Evo whose files in `locked` exist but cannot be opened (the game or another program holds them)."""

    def before_start(self) -> None:
        super().before_start()
        self.locked: set[str] = set()
        opener = self.api_handlers["CreateFileA"]

        def create(p):
            if p.cstring(p.arg(0)) in self.locked:
                self.last_error = 32                       # ERROR_SHARING_VIOLATION
                return 0xFFFFFFFF, 28
            return opener(p)
        self.api_handlers["CreateFileA"] = create


@unittest.skipIf(_skip(), _skip() or "")
class ChangeTribe(unittest.TestCase):
    """Codex, #883: a Change Tribe to a slot whose couples file is locked kept the last village's partner cache, so
    the new village's women could conceive with the old village's pairings.  Every per-village piece is forgotten at
    a slot change, and while the new slot's couples are unknown there is no couple, birth or arrival."""

    def test_a_locked_couples_file_in_the_new_slot_pauses_everything_and_nothing_of_the_old_village_is_used(self):
        v = LockableEvo(arrivals="10", options=GROW)
        man, woman = _couple(v, 1, 2)
        third = v.villager(3, heathen=True, sex=0, name="Ioane")
        self.assertEqual(v.couple_of(2), 1, "village A: Mele and Kalo")
        # Village B (slot 2): its own file pairs Mele with Ioane, and it is locked.
        v.files[_couples_path(2)] = struct.pack("<5I", 0x31434856, 1, 5, 1, 2) + struct.pack(
            "<4I", _identity(v, woman), _identity(v, third), 600, 0)
        # ...and its tribe file: the births' wait runs out on its next unit (the units of the locked time wait for it)
        v.files[TRIBE_FILE.replace("Save 1", "Save 2")] = struct.pack("<5I", 0x31544856, 2, 5, 11, 2) + struct.pack(
            "<11I", 1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0)
        v.put32(FOOD, 1000)
        v.locked.add(_couples_path(2))
        before = v.files[_couples_path(2)]
        v.put32(v.save_manager + SLOT_FIELD, 2)
        v.look(1)
        self.assertEqual(v.couple_of(2), -1, "A's pairing is gone from the cache")
        self.assertEqual(v.couple_of(1), -1)
        v.seed(first_output(*GROW_HIT, (2, 1)))
        v.credit(man, 1)
        v.look(1)
        self.assertEqual((v.conceived, v.behaviours), ([], []), "no embrace while B's couples are unknown")
        made = _force_arrival(v, *SINGLE, clock=1)
        self.assertEqual(made, [], "no arrival either")
        _clock(v, 3)
        self.assertEqual(v.couples_logged[1:], [], "and no new couple")
        self.assertEqual(v.files[_couples_path(2)], before, "the locked file is never replaced")
        # Unlocked: B's own couple is read (the gate retries on its throttle).
        v.locked.clear()
        for _ in range(40):
            v.look(1)
            if v.couple_of(2) >= 0:
                break
        self.assertEqual(v.couple_of(2), 3, "B's own pairing: Mele and Ioane")
        v.seed(first_output(*GROW_HIT, (2, 1)))
        v.credit(man, 1)
        v.look(1)
        self.assertEqual([v.cstring(args[3]) for _c, args in v.conceived], ["Ioane"], "the father is B's partner")


# ---- the owner, 2026-11-26: children grow up, elders retire and keep their pace, a reused record is no partner ---
ELDER_AT_MEDICINE_1 = 1000                              # 0x46F790: 160 x Medicine + 840
ROLE_FINDER = 0x470690
CHILD_WORDS = "Replaced a Heathen child who grew up"
OWED_CHILD = 0x20000


def _grow(v: Evo, index: int, *, orange: int = 0, parents: bool = False, role: int = 0) -> int:
    """A camp child one unit short of 280: the next life tick makes them an adult."""
    r = v.villager(index, heathen=True, age=280, orange=orange, parents=parents, role=role, name=f"Kid{index}")
    v.put32(r + PROCESSED, 279)
    return r


def _fill_records(v: Evo, keep_free: int) -> None:
    """Every record but `keep_free` (from the top) present, so only that many are free."""
    for i in range(v.slots - keep_free):
        if v.read(v.record(i) + PRESENT, 1) == b"\0":
            v.villager(i, heathen=False, age=400, name=f"B{i}")


@unittest.skipIf(_skip(), _skip() or "")
class GrowingUp(unittest.TestCase):
    """"if the heathen children age up immediately spawn replacements!!! especially the rascal!!!!!!!!!!" -- the
    Rascal is the camp's orange-masked child (the Details title 0x4430AE: younger than 280 and +0x1CED)."""

    def test_the_rascal_who_grows_up_is_replaced_by_a_new_rascal_at_once(self):
        v = Evo()
        v.villager(0, heathen=True, name="Elder")
        kid = _grow(v, 5, orange=1)
        v.life_tick()
        self.assertEqual(len(v.created), 1)
        index, args = v.created[0]
        lineage, skill, value, sex, age, orange, red, role, _faith = args
        self.assertEqual((skill, value, age, orange, red, role), (2, 0, 140, 1, 0, 0),
                         "the stock Rascal's set-up (0x424D23): Healing 0, age 140, orange, role 0")
        self.assertTrue(-67 <= v.i32(v.record(index), 0x1CF0) <= -38, "the stock camp's Faith")
        self.assertEqual(v.arrived, [(index, CHILD_WORDS)])
        self.assertEqual((v.i32(kid, AGE), v.read(kid + PRESENT, 1)), (280, b"\x01"), "the grown one stays")

    def test_a_blue_camp_child_gets_a_blue_child_in_the_same_role(self):
        v = Evo()
        v.villager(0, heathen=True)
        _grow(v, 5, role=0)
        v.life_tick()
        (_, args), = v.created
        self.assertIn(args[4], (120, 240), "a stock blue child's age")
        self.assertEqual((args[5], args[6], args[7]), (0, 0, 0))

    def test_a_couples_baby_is_the_tribes_growth_not_a_place(self):
        v = Evo()
        v.villager(0, heathen=True)
        _grow(v, 5, parents=True)
        v.life_tick()
        self.assertEqual(v.created, [])

    def test_no_room_owes_the_child_until_there_is(self):
        v = Evo(options="room_kept=10\n")
        v.villager(0, heathen=True)
        _grow(v, 5, orange=1)
        _fill_records(v, 10)                          # only the 10 kept free: none fits
        v.life_tick()
        self.assertEqual(v.created, [])
        v.look(0)
        self.assertTrue(any((who & 0x80000000) and (who & OWED_CHILD) for who, _kind in v.known_entries()),
                        "owed in the slot's file, marked a child")
        v.write(v.record(139) + PRESENT, b"\x00")     # room again (a believer of the filled ones gone)
        v.put32(v.record(0) + AGE, v.i32(v.record(0), AGE) + 1)
        v.life_tick()
        self.assertEqual([(args[4], args[5]) for _, args in v.created], [(140, 1)], "paid: a Rascal")

    def test_after_the_last_heathen_only_with_arrivals(self):
        # "Stop new Heathens arriving after The Last Heathen" (ticked: none; unticked: only with arrivals)
        for arrivals, stop, made in (("0", "0", 0), ("1", "0", 1), ("1", "1", 0)):
            with self.subTest(arrivals=arrivals, stop=stop):
                v = Evo(arrivals=arrivals, options=f"stop_after_last={stop}\n")
                v.solve(25)
                v.villager(0, heathen=True)
                _grow(v, 5, orange=1)
                v.life_tick()
                self.assertEqual(len(v.created), made)


@unittest.skipIf(_skip(), _skip() or "")
class PartnerReuse(unittest.TestCase):
    """Codex, #883: a partner who vanished in an island event, their record reused by the replacement in the same
    tick -- the newcomer is never taken for the partner."""

    def test_no_conception_with_the_newcomer_in_the_partners_record(self):
        v = Evo()
        v.villager(0, heathen=True, age=100, name="Child")   # record 0 taken (a child never pairs)
        man, woman = _couple(v, 1, 2)
        self.assertEqual(v.couple_of(2), 1)
        create = v._create

        def male_newcomer(p):                         # the replacement is a man, in the record the partner left
            answer = create(p)
            if answer[0] != 0xFFFFFFFF:
                v.put32(v.record(answer[0]) + SEX, 0)
            return answer
        v.stub(0x46FD20, male_newcomer)
        self.assertEqual(v.export("VvfpHeathenAgingEventGone", 5, 1, 1, 5), 1, "taken: the replacement is owed")
        v.put32(woman + AGE, v.i32(woman, AGE) + 1)
        v.life_tick()                                 # pays the owed replacement first, then her unit
        self.assertEqual([i for i, _ in v.created], [1], "the newcomer took the partner's record")
        self.assertEqual(v.conceived, [], "no conception with someone she never paired with")
        self.assertEqual(v.couple_of(2), -1)


def _role_holder(v: Evo, index: int, role: int, age: int = ELDER_AT_MEDICINE_1, **kw) -> int:
    return v.villager(index, heathen=True, age=age, role=role, name=f"R{index}", **kw)


@unittest.skipIf(_skip(), _skip() or "")
class Retirement(unittest.TestCase):
    """"above elderly age, heathens will "retire" and go to the encampment where younger ones will take their
    place"; "Puzzle roles too"; "the chief shouldn't retire"."""

    def test_a_camp_role_goes_to_the_eldest_younger_one(self):
        v = Evo()
        old = _role_holder(v, 3, 5)
        v.villager(4, heathen=True, age=500, name="Young")
        v.villager(6, heathen=True, age=700, name="Older")
        v.villager(7, heathen=True, age=999, name="Not yet")       # one short of an elder: the successor
        v.villager(8, heathen=True, age=1200, name="Elder")         # an elder never succeeds
        v.look(4)
        self.assertEqual(v.i32(old, ROLE), 0, "retired to the encampment (role 0: the camp wander)")
        self.assertEqual(v.i32(v.record(7), ROLE), 5)
        self.assertEqual((v.retired_logged, v.roles_logged), ([(3, 5)], [(7, 5)]))

    def test_with_nobody_younger_the_elder_keeps_the_place(self):
        v = Evo()
        old = _role_holder(v, 3, 5)
        v.villager(8, heathen=True, age=1200, name="Elder")
        v.villager(9, heathen=True, age=100, name="Child")
        v.look(3)
        self.assertEqual(v.i32(old, ROLE), 5)
        self.assertEqual((v.retired_logged, v.roles_logged), ([], []))

    def test_the_chief_never_retires_before_his_own_puzzle(self):
        v = Evo()
        for other in (1, 5, 9, 13, 17):                     # every other puzzle Heathen's own puzzle solved
            v.solve(other)
        v.unsolve(16)
        chief = _role_holder(v, 3, 13, age=1400)
        v.villager(4, heathen=True, age=500)
        v.look(4)
        self.assertEqual(v.i32(chief, ROLE), 13)
        self.assertEqual(v.retired_logged, [])

    def test_once_his_own_puzzle_is_solved_the_chief_retires_like_any_elder(self):
        """The owner, 2026-12-06: "after the solve and the chief's puzzle is done, they can be an ordinary heathen
        too, of any sex": an elder Chief (his own puzzle, 16, solved) retires to the encampment, his place going on
        in the camp (pass_role) to the eldest younger Heathen, logged as any retirement."""
        v = Evo()
        v.solve(16)
        chief = _role_holder(v, 3, 13, age=1400)
        heir = v.villager(4, heathen=True, age=500, name="Heir", sex=1)
        v.look(4)
        self.assertEqual(v.i32(chief, ROLE), 0, "retired to the encampment")
        self.assertEqual(v.retired_logged, [(3, 13)])
        self.assertIn(100.0, struct.unpack("<6f", v.read(heir + SKILLS, 24)), "the place goes on (pass_role)")

    def test_an_unsolved_puzzles_heathen_never_retires_and_stays_stock(self):
        """The owner, 2026-12-05: "puzzle heathens are immune to everything and behave as vanilla until their
        puzzles have been solved" -- no retirement, and kept at the stock camp's age (puzzle_guard.inc)."""
        stock_age = {12: 400, 14: 540, 15: 540, 16: 540, 17: 400}
        for role, age in stock_age.items():
            with self.subTest(role=role):
                v = Evo()
                old = _role_holder(v, 3, role)
                heir = v.villager(4, heathen=True, age=500, name="Heir", sex=1)
                worker = v.villager(5, heathen=True, age=500, role=6, name="Builder")
                v.look(4)
                self.assertEqual((v.i32(old, ROLE), v.i32(heir, ROLE), v.i32(worker, ROLE)), (role, 0, 6))
                self.assertEqual(v.call(ROLE_FINDER, [role], ecx=v.manager), old, "the puzzle finds its Heathen")
                self.assertEqual(v.i32(old, AGE), age, "the stock camp's age again")
                self.assertEqual((v.retired_logged, v.roles_logged), ([], []))

    def test_a_solved_puzzles_heathen_has_no_place_to_give_up(self):
        v = Evo()
        v.solve(1)                                     # the Heathen Doctor's puzzle (puzzle_of_role(12) = 1)
        old = _role_holder(v, 3, 12)
        v.villager(4, heathen=True, age=500)
        v.look(4)
        self.assertEqual(v.i32(old, ROLE), 12)


WALK_TEST, WALK_END, WALK = 0x4659C5, 0x465A0C, 0x0BC00000


@unittest.skipIf(_skip(), _skip() or "")
class ElderPace(unittest.TestCase):
    """"their speed must not be impacted at elderly age for balance reasons": the walk set-up 0x465980 gives an
    elder the slow pace 0x28 (40) at 0x465A06 -- never a Heathen with the row; a believer elder still slows."""

    def _pace(self, v: Evo, record: int) -> int:
        if not hasattr(v, "walk_mapped"):
            v.mu.mem_map(WALK, 0x1000)
            v.walk_mapped = True
        v.put32(WALK, 0x64)
        v.set_reg("esp", 0x0FF00000 - 0x3000)        # the emulator's stack (story_emulator STACK_TOP)
        v.set_reg("esi", record)
        v.set_reg("edi", WALK)
        v.run(WALK_TEST, WALK_END)
        return v.u32(WALK)

    def test_an_elder_heathen_keeps_their_pace_and_a_believer_elder_slows(self):
        v = Evo()
        self.assertEqual(v.read(WALK_TEST, 1), b"\xE9", "the site is spliced with the row")
        heathen = v.villager(3, heathen=True, age=1500)
        believer = v.villager(4, heathen=False, age=1500)
        young = v.villager(5, heathen=False, age=500)
        self.assertEqual(self._pace(v, heathen), 0x64, "an elder Heathen: their pace")
        self.assertEqual(self._pace(v, believer), 0x28, "a believer elder: the slow pace, as in the stock game")
        self.assertEqual(self._pace(v, young), 0x64)

    def test_without_the_row_nothing_is_spliced(self):
        v = Evo(flags=(TRIBE,))
        self.assertEqual(v.read(WALK_TEST, 11), bytes.fromhex("8D8E8C1B0000E8C09D0000"))



TOP_UP = ("C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Heathen Tribe\\"
          "Heathen Top-up - Save 1.dat")


@unittest.skipIf(_skip(), _skip() or "")
class TopUpAndSmallTribes(unittest.TestCase):
    """The owner, 2026-12-04: "if the heathen tribe is low, they should make more babies!" (the chance raised, never
    forced) and Repair Saves & Logs' offer to add 5 to 10 Heathens (src/vv5_heathen_top_up.py), read once here."""

    def _village(self, heathens: int, options: str = "tribe_max=50\n", request: int | None = 10,
                 slot_word: int = 1) -> Evo:
        v = Evo(arrivals="0", options=options)
        for i in range(heathens):
            v.villager(i, heathen=True, name=f"H{i}", age=600, sex=i % 2)
        if request is not None:
            v.files[TOP_UP] = struct.pack("<6I", 0x31554856, 1, 5, 1, slot_word, request)
        return v

    def test_the_request_brings_that_many_once_and_is_deleted(self):
        v = self._village(3, request=7)
        v.look(0)
        self.assertEqual(len(v.created), 7)
        self.assertNotIn(TOP_UP, v.files, "used once: deleted")
        self.assertEqual(len(v.arrived), 7, "each with its Arrived record")
        self.assertTrue(all(words.startswith("Arrived at the Heathen camp") for _, words in v.arrived))
        v.look(0)
        self.assertEqual(len(v.created), 7, "never twice")

    def test_never_past_the_tribe_size(self):
        v = self._village(45, request=10)
        v.look(0)
        self.assertEqual(len(v.created), 5, "45 of 50: five places left")

    def test_ignored_with_the_tribe_size_off_or_a_bad_file(self):
        for options, word, count in (("", 1, 10), ("tribe_max=50\n", 2, 10), ("tribe_max=50\n", 1, 11),
                                     ("tribe_max=50\n", 1, 4)):
            with self.subTest(options=options, slot=word, count=count):
                v = self._village(3, options=options, request=count, slot_word=word)
                v.look(0)
                self.assertEqual(v.created, [])

    def test_never_from_nothing_before_the_last_heathen(self):
        v = self._village(0, request=10)
        v.look(0)
        self.assertEqual(v.created, [])
        self.assertNotIn(TOP_UP, v.files, "read and used up even so: the offer is not repeated")

    def test_the_owners_timer_replaced_the_small_tribe_multiplier(self):
        # The owner, 2026-12-06: "make it like 4-8 hours" -- one rate for every tribe size
        # (the 2026-12-04 small-tribe multiplier of the old per-unit roll is gone with that roll).
        text = (ROOT / "native" / "vvfp_heathen_aging" / "heathen_tribe.inc").read_text(encoding="utf-8")
        self.assertNotIn("low_tribe_halves", text)
        self.assertNotIn("HE_CONCEIVE_UNITS", text)
        self.assertIn("draw_birth_wait", text)


CHIEF_AND_MASTERS = ((13, 16), (14, 13), (15, 9), (16, 5))      # (role, its puzzle): puzzle_of_role()


@unittest.skipIf(_skip(), _skip() or "")
class RecoveryFromTheChiefAndMasters(unittest.TestCase):
    """The owner, 2026-12-04: "and the heathen population can recover from just the masters and the chief.", "oh and
    heathen parents can embrace heathens and conceive children", "including the heathen mommy", then "Hey. Puzzle
    heathens = vanilla game. Don't alter their puzzles or curing behavior".  A tribe of only the Chief and the
    Masters grows back by arrivals (no minimum of ordinary Heathens); once their own puzzle is solved they embrace
    and conceive as any Heathen; before it they keep the stock life; the Heathen Mommy's unsolved puzzle is the
    infant she carries, so no new pregnancy ever replaces it."""

    def _tribe(self, v: Evo) -> list[int]:
        return [v.villager(k, heathen=True, role=role, sex=k % 2, name="Ka%d" % k)
                for k, (role, _puzzle) in enumerate(CHIEF_AND_MASTERS)]

    def test_a_tribe_of_only_the_chief_and_the_masters_grows_back_by_arrivals(self):
        v = Evo(arrivals="10", options=ONE)
        self._tribe(v)
        _preset(v, [(0, 1), (2, 3)])                      # paired already: no pairing roll comes first
        made = _force_arrival(v, *SINGLE)
        self.assertEqual(len(made), 1, "an arrival with no ordinary Heathen left")
        self.assertIn(v.created[0][1][7], (1, 2, 4, 5, 6), "an ordinary Heathen of the stock camp")

    def _embrace(self, solved: bool) -> Evo:
        v = Grow()
        chief = v.villager(1, heathen=True, sex=0, role=13, name="Kalo")
        master = v.villager(2, heathen=True, sex=1, role=14, name="Mele")
        if solved:
            v.solve(16)
            v.solve(13)
        _preset(v, [(1, 2)])
        v.look(1)
        v.seed(first_output((2, 0), (2, 1)))
        v.behaviours.clear()
        v.credit(chief, 1)
        v.spots[chief] = v.spots[master] = (400, 400)
        v.look(1)
        return v

    def test_once_their_puzzles_are_solved_the_chief_and_a_master_are_parents(self):
        v = self._embrace(solved=True)
        self.assertEqual(len(v.conceived), 1, "the game's own embrace and conception")
        self.assertEqual(len(v.conceptions), 1, "the Conception record (births are never logged)")

    def test_before_their_puzzles_are_solved_they_keep_the_stock_life(self):
        v = self._embrace(solved=False)
        self.assertEqual(v.conceived, [])
        self.assertEqual(v.behaviours, [], "no embrace walk")

    def test_the_heathen_mommys_puzzle_infant_is_never_replaced(self):
        v = Grow()
        man = v.villager(1, heathen=True, sex=0, name="Kalo")
        mommy = v.villager(2, heathen=True, sex=1, role=17, name="Mele")
        v.put32(mommy + PREGNANT, 1)                      # carrying her puzzle's infant
        v.put32(mommy + LITTER, 1)
        carried = v.read(mommy + PREGNANT, 4)
        _preset(v, [(1, 2)])
        v.look(1)
        v.seed(first_output((2, 0), (2, 1)))
        v.behaviours.clear()
        v.credit(man, 1)                                  # a conception roll that hits: nobody free to embrace
        v.spots[man] = v.spots[mommy] = (400, 400)
        v.look(1)
        self.assertEqual(v.conceived, [])
        self.assertEqual(v.behaviours, [], "no embrace walk")
        self.assertEqual(v.read(mommy + PREGNANT, 4), carried, "her pregnancy field is her puzzle's")

    def test_after_her_puzzle_the_heathen_mommy_conceives_like_any_heathen(self):
        # The owner, 2026-12-04, on the Mommy: "After her puzzle".
        v = Grow()
        man = v.villager(1, heathen=True, sex=0, name="Kalo")
        mommy = v.villager(2, heathen=True, sex=1, role=17, name="Mele")
        v.solve(17)
        _preset(v, [(1, 2)])
        v.look(1)
        v.seed(first_output((2, 0), (2, 1)))
        v.credit(man, 1)
        v.spots[man] = v.spots[mommy] = (400, 400)
        v.look(1)
        self.assertEqual([c for c, _ in v.conceived], [mommy])
        self.assertEqual(len(v.conceptions), 1)


PUZZLE_FILE = ("C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Heathen Tribe\\"
               "Heathen Puzzles - Save 1.dat")
MOMMY_SITE = 0x424F69                                    # the stock bytes B9 48 41 55 00 (mov ecx, 0x554148)
EVENTS = "VVFP Heathen Aging Events.txt"


def _puzzle_request(roles, *, slot: int = 1, version: int = 1) -> bytes:
    return struct.pack("<6I", 0x31504856, version, 5, 1, slot, sum(1 << role for role in roles))


@unittest.skipIf(_skip(), _skip() or "")
class PuzzleGuard(unittest.TestCase):
    """The owner, 2026-12-05: "puzzle heathens are immune to everything and behave as vanilla until their puzzles
    have been solved"; "the game should keep all puzzle heathens in their normal conditions if they detect any changes
    from normal spawning conditions (age change etc - only applies before the puzzle is complete)"; "if something
    happens to the puzzle heathens anyway a new replacement of the same gender immediately spawns"
    (native/vvfp_heathen_aging/puzzle_guard.inc)."""

    STOCK = {12: (400, 2, 70.0), 14: (540, 3, 90.0), 15: (540, 4, 90.0), 16: (540, 0, 90.0)}

    def test_a_drifted_puzzle_heathen_is_put_back_to_the_stock_set_up(self):
        for role, (age, skill, value) in self.STOCK.items():
            with self.subTest(role=role):
                v = Evo()
                h = v.villager(1, heathen=True, role=role, age=777, orange=1, red=1, sex=1)
                v.put32(h + PROCESSED, 700)
                v.put32(h + HEALTH, 40)
                v.write(h + SICK, b"\x01")
                v.write(h + SKILLS + 4 * skill, struct.pack("<f", 12.5))
                v.put32(h + PREGNANT, 650)
                v.put32(h + LITTER, 2)
                v.look(1)
                self.assertEqual((v.i32(h, AGE), v.i32(h, PROCESSED), v.i32(h, HEALTH)), (age, age, 90))
                self.assertEqual((v.read(h + SICK, 1)[0], v.read(h + ORANGE, 1)[0], v.read(h + RED, 1)[0]), (0, 0, 0))
                self.assertAlmostEqual(struct.unpack("<f", v.read(h + SKILLS + 4 * skill, 4))[0], value)
                self.assertEqual((v.i32(h, PREGNANT), v.i32(h, LITTER)), (0, 0), "no pregnancy but the Mommy's")
                self.assertEqual((v.i32(h, SEX), v.i32(h, 0x1CF0)), (1, -50), "the sex and the Faith never changed")
                self.assertEqual(v.created, [])

    def test_a_cleared_pregnancy_is_logged_lost_before_birth(self):
        # The owner, 2026-12-06 (everything is logged): a real pregnancy the guard clears closes its Conception with
        # Cause of Death's own "Lost before birth" record, called while the pregnancy is still on the record.
        class Logged(Evo):
            def before_start(self):
                super().before_start()
                self.lost: list[tuple[int, int, int, str, int]] = []
                at = self.alloc(0x10)
                self.cod_exports["VvfpCauseHeathenBabyLost"] = at
                self.stub(at, lambda p: (self.lost.append(
                    (p.arg(0), p.arg(1), p.arg(2), p.cstring(p.arg(3)), self.i32(self.record(p.arg(1)), PREGNANT))),
                    (0, 16))[1])
        for litter, babies in ((2, 2), (3, 3), (0, 1)):
            with self.subTest(litter=litter):
                v = Logged()
                h = v.villager(1, heathen=True, role=14, age=540, sex=1)
                v.put32(h + PREGNANT, 650)
                v.put32(h + LITTER, litter)
                v.look(1)
                self.assertEqual(v.lost, [(5, 1, babies,
                                           "the puzzle Heathen was put back to their stock state; never born", 650)])
                self.assertEqual(v.i32(h, PREGNANT), 0)
                v.look(1)
                self.assertEqual(len(v.lost), 1, "once")
        v = Logged()
        h = v.villager(1, heathen=True, role=15, age=540, sex=1)
        v.put32(h + LITTER, 2)                            # a stray babies count with no pregnancy: nothing was lost
        v.look(1)
        self.assertEqual((v.lost, v.i32(h, LITTER)), ([], 0))
        v = Logged()
        v.villager(2, heathen=True, role=17, age=400, sex=1, name="Ahi")
        v.villager(3, heathen=True, name="Kalo", sex=0, age=600)
        v.look(3)
        self.assertEqual(v.lost, [], "the Mommy's puzzle infant set-up is never a loss")

    def test_the_chief_gets_all_six_skills_back_and_the_mommy_her_infant(self):
        v = Evo()
        chief = v.villager(1, heathen=True, role=13, age=1200, sex=0)
        mommy = v.villager(2, heathen=True, role=17, age=500, sex=0, name="Ahi")
        v.villager(3, heathen=True, name="Kalo", sex=0, age=600)
        v.look(3)
        self.assertEqual(struct.unpack("<6f", v.read(chief + SKILLS, 24)), (100.0,) * 6)
        self.assertEqual(v.i32(chief, AGE), 1000)
        self.assertEqual(v.i32(mommy, AGE), 400)
        self.assertEqual([c for c, _ in v.conceived], [mommy], "her puzzle infant given again")
        self.assertEqual(v.i32(mommy, LITTER), 1)
        v.look(3)
        self.assertEqual(len(v.conceived), 1, "once")

    def test_once_the_puzzle_is_solved_nothing_is_put_back(self):
        v = Evo()
        v.solve(1)
        h = v.villager(1, heathen=True, role=12, age=777)
        v.put32(h + HEALTH, 40)
        v.look(1)
        self.assertEqual((v.i32(h, AGE), v.i32(h, HEALTH)), (777, 40))

    def test_island_events_never_take_or_pair_a_guarded_heathen(self):
        v = Evo(flags=(EVENTS,))
        man = v.villager(1, heathen=True, sex=0, name="Kalo")
        doctor = v.villager(2, heathen=True, role=12, sex=1, age=400, name="Doc")
        chief = v.villager(3, heathen=True, role=13, sex=0, age=1000, name="Chief")
        woman = v.villager(4, heathen=True, sex=1, name="Mele")
        self.assertEqual(v.export("VvfpHeathenAgingEventGone", 5, 2, 0, 5), 0)
        self.assertEqual(v.read(doctor + PRESENT, 1), b"\x01")
        self.assertEqual(v.export("VvfpHeathenAgingEventPregnancy", 5, 2, 1, 1, 0), 0, "a guarded mother")
        self.assertEqual(v.export("VvfpHeathenAgingEventPregnancy", 5, 4, 3, 1, 0), 0, "a guarded father")
        self.assertEqual(v.conceived, [])
        self.assertEqual(v.export("VvfpHeathenAgingEventPregnancy", 5, 4, 1, 1, 0), 1, "ordinary Heathens still can")
        _ = (man, chief, woman)

    def test_a_conversion_that_solves_the_puzzle_is_never_replaced(self):
        v = Evo()
        h = v.villager(1, heathen=True, role=12, age=400)
        v.villager(9, heathen=True, name="Other")
        v.look(9)
        v.write(h + FACTION, b"\x00")                     # the cure converts him...
        v.look(9)
        v.solve(1)                                        # ...and its solve is written
        for _ in range(20):
            v.look(9)
        self.assertEqual(v.created, [])

    def test_a_conversion_that_leaves_the_puzzle_unsolved_is_replaced_after_the_grace(self):
        v = Evo()
        h = v.villager(1, heathen=True, role=14, age=540, sex=1)
        v.villager(9, heathen=True, name="Other")
        v.look(9)
        v.write(h + FACTION, b"\x00")
        v.look(9)
        self.assertEqual(v.created, [], "not at once: its solve may still be on the way")
        for _ in range(20):
            v.look(9)
        self.assertEqual([(a[7], a[3]) for _, a in v.created], [(14, 1)])

    def test_never_from_nothing(self):
        v = Evo()
        v.villager(9, heathen=True, name="Other")
        for _ in range(3):
            v.look(9)
        self.assertEqual(v.created, [], "a role nobody held since the village was opened: the Repair's request")

    def test_the_repair_request_makes_each_missing_role_once(self):
        v = Evo()
        v.villager(9, heathen=True, name="Other")
        v.villager(1, heathen=True, role=14, age=540)     # held: not made
        v.solve(9)                                        # the Master Builder's puzzle solved: not made
        v.files[PUZZLE_FILE] = _puzzle_request((12, 13, 14, 15, 16, 17))
        v.look(9)
        self.assertEqual(sorted((a[7], a[3]) for _, a in v.created), [(12, -1), (13, 0), (16, 0)],
                         "the stock set-up's sex; the Mommy only with the restored Mommy puzzle")
        self.assertNotIn(PUZZLE_FILE, v.files, "used once: deleted")
        self.assertTrue(all(w == "Replaced a puzzle Heathen before the puzzle was solved" for _, w in v.arrived))
        v.look(9)
        self.assertEqual(len(v.created), 3)

    def test_the_mommy_is_made_with_the_restored_mommy_puzzle(self):
        class Restored(Evo):
            def edit_exe(self, exe):
                pe = __import__("pefile").PE(data=bytes(exe), fast_load=True)
                at = pe.get_offset_from_rva(MOMMY_SITE - 0x400000)
                exe[at:at + 5] = b"\xE9\0\0\0\0"            # the restoration's jump (any change from the stock bytes)
        v = Restored()
        v.villager(9, heathen=True, name="Other", sex=0, age=600)
        v.files[PUZZLE_FILE] = _puzzle_request((17,))
        v.look(9)
        self.assertEqual([a[7] for _, a in v.created], [17])
        self.assertEqual(len(v.conceived), 1, "with her puzzle infant")

    def test_the_grace_holds_when_the_clock_has_not_moved(self):
        # Codex (#935): an even tick count read twice must not end the grace at once.
        v = Evo()
        h = v.villager(1, heathen=True, role=14, age=540)
        v.villager(9, heathen=True, name="Other")
        v.look(9)
        v.api_handlers["GetTickCount"] = lambda p: (50000, 0)
        v.write(h + FACTION, b"\x00")
        for _ in range(5):
            v.look(9)
        self.assertEqual(v.created, [])

    def test_the_repair_takes_the_role_off_a_body_before_the_new_one(self):
        # Codex (#935): the stock role finder takes the first present Heathen with the role, a body too.
        v = Evo()
        body = v.villager(1, heathen=True, role=12, age=400)
        v.put32(body + HEALTH, 0)
        v.villager(9, heathen=True, name="Other")
        v.files[PUZZLE_FILE] = _puzzle_request((12,))
        v.look(9)
        new = v.record(v.created[0][0])
        self.assertEqual(v.i32(body, ROLE), 0)
        self.assertEqual(v.call(ROLE_FINDER, [12], ecx=v.manager), new)

    def test_a_request_waits_for_room_and_is_then_made(self):
        # Codex (#935): a full table keeps the request pending, the file kept, until there is room.
        v = Evo()
        for i in range(v.slots):
            v.villager(i, heathen=True, name=f"H{i}")
        v.files[PUZZLE_FILE] = _puzzle_request((12,))
        v.look(9)
        self.assertEqual(v.created, [])
        self.assertIn(PUZZLE_FILE, v.files, "kept while pending")
        v.write(v.record(40) + PRESENT, b"\x00")
        v.look(9)
        self.assertEqual([a[7] for _, a in v.created], [12])
        self.assertNotIn(PUZZLE_FILE, v.files)

    def test_a_kept_puzzle_heathen_is_never_the_village_clock(self):
        # Codex (#935): first in the table, it keeps the game's age through a Time Warp, so the clock would miss
        # the warp; the next living record is the clock, and the warp's units reach the tribe's timers.
        v = Evo()
        keeper = v.villager(0, heathen=True, role=14, age=540)
        a = v.villager(1, heathen=True, sex=0, name="Aa")
        b = v.villager(2, heathen=True, sex=1, name="Bb")
        v.look(1)
        v.look(1)
        self.assertEqual(v.couple_of(1), -1, "no clock step yet")
        for r in (keeper, a, b):
            v.put32(r + AGE, v.i32(r, AGE) + 30)       # a Time Warp writes every age at once
        v.look(1)
        self.assertEqual(v.i32(keeper, AGE), 540, "the puzzle Heathen kept at the game's age")
        self.assertEqual(v.couple_of(1), 2, "the warp moved the village's clock")

    def test_a_bad_or_other_slots_request_is_never_acted_on(self):
        for data in (_puzzle_request((12,), slot=2), _puzzle_request((12,), version=2),
                     _puzzle_request((12,))[:-1], struct.pack("<6I", 0x31504856, 1, 5, 1, 1, 1 << 3)):
            with self.subTest(data=data.hex()):
                v = Evo()
                v.villager(9, heathen=True, name="Other")
                v.files[PUZZLE_FILE] = data
                v.look(9)
                self.assertEqual(v.created, [])


KNOWN_FILE = ("C:\\Docs\\LDW\\Game\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Heathen Aging\\"
              "Heathen Aging - Save 1.dat")
OWED_SEX_KNOWN, OWED_FEMALE = 0x10000000, 0x20000000


def _known_file(v: Evo, entries: list[tuple[int, int]]) -> None:
    v.files[KNOWN_FILE] = (struct.pack("<5I", 0x31414856, 2, 5, len(entries), 1)
                           + b"".join(struct.pack("<II", who, kind) for who, kind in entries))


@unittest.skipIf(_skip(), _skip() or "")
class OwnersVanishedChief(unittest.TestCase):
    """The owner's 12-05 preview (main 179e4dcea, before the puzzle guard): "dude just disappeared".  Poi Kaikala,
    the Heathen Chief (a puzzle Heathen, once a villager), was aged by Repair Logs (1000 -> 1042), kept aging in
    play (1380), died of old age with his puzzle unsolved, and was replaced by a woman Chief ("Replaced an Isolan who
    died of old age").  The owner: "puzzle heathens should be protected from aging and dying of old age until their
    puzzles are complete"; a replacement before the solve is of the same sex."""

    def _poi(self, v: Evo, age: int) -> int:
        chief = v.villager(1, heathen=True, role=13, age=age, sex=0, name="Poi Kaikala")
        v.villager(2, heathen=True, sex=1, name="Mele", age=600)
        v.villager(3, heathen=True, sex=0, name="Kalo", age=600)
        _known_file(v, [(_identity(v, chief), 1)])        # once a villager (KIND_FORMER)
        return chief

    def test_the_chief_aged_by_repair_logs_and_in_play_is_put_back_and_never_dies_of_old_age(self):
        v = Evo()
        chief = self._poi(v, 1042)                        # as Repair Logs left him (Repairs Log 1, line 34)
        v.look(2)
        self.assertEqual(v.i32(chief, AGE), 1000, "the drifted age put back to the stock 1000")
        for _ in range(5):
            v.credit(chief, 50)                           # the age credit: never his
            v.look(2)
        self.assertEqual(v.i32(chief, AGE), 1000, "not aged in play")
        self.assertEqual(v.export("VvfpHeathenAgingAges", chief), 0, "nor by a Time Warp or a time skip")
        _due_to_die(v, chief, at=1380)                    # as the preview had him: past old age, the roll at 0
        v.life_tick()
        self.assertEqual(v.read(chief + PRESENT, 1), b"\x01", "never dies of old age before the solve")
        self.assertGreater(v.i32(chief, HEALTH), 0)
        self.assertEqual(v.created, [], "and nobody replaces him")
        v.look(2)
        self.assertEqual((v.i32(chief, AGE), v.i32(chief, SEX), v.i32(chief, ROLE)), (1000, 0, 13))

    def test_an_owed_puzzle_replacement_is_of_the_lost_ones_sex(self):
        for role, packed_sex, sex in ((13, 0, 0),                          # an older entry: the stock man
                                      (13, OWED_SEX_KNOWN | OWED_FEMALE, 1),
                                      (12, OWED_SEX_KNOWN, 0), (12, OWED_SEX_KNOWN | OWED_FEMALE, 1)):
            with self.subTest(role=role, sex=sex):
                v = Evo()
                kalo = v.villager(3, heathen=True, sex=0, name="Kalo", age=600)
                _known_file(v, [(0x80000000 | packed_sex | role, 4)])   # owed (KIND_OWED), no holder alive
                v.look(3)
                self.assertEqual([(a[7], a[3]) for _, a in v.created], [(role, sex)], "the same sex")
                _ = kalo


if __name__ == "__main__":
    unittest.main()
