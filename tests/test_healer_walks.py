"""A New Home, The Lost Children, The Tree of Life and New Believers, Fix Vanilla Bugs, "VVFP Healer Walks.dll": a
healer sent to a patient whose spot just below is blocked walks to the nearest point beside the patient it can reach,
and heals; a reachable spot is used exactly as before (native/vvfp_healer_walks/vvfp_healer_walks.c).

Runs each stock exe in unicorn on the game's real map (research/, never committed: the tests skip without it) with
the companion's TEST build mapped and its site written where VvfpStartup writes it.  The Tree of Life and New
Believers: the work dispatcher itself (0x4639B0, 0x46C540) is called with the Healing job.  A New Home and The Lost
Children: the healer job's own code (0x44793C..0x447986, 0x4604E8..0x460532) runs with the healer at index 0 and the
patient at index 2.  The patient is the only sick villager.

  * stock: the walk is given up (VV5 logs "cannot get from", 0x469502; VV1 after fifteen sidesteps, 0x43DFEE; VV2
    when its router refuses the goal, 0x45EA49 / 0x45EC22) and the patient stays sick -- the loop seen in the
    owner's New Believers village (2026-12-07, 996, 1334);
  * with the companion: the healer walks beside the patient and heals;
  * a reachable spot gives the same frames, position and outcome as stock (VV4/VV5: the router's rand draws are put
    back; the harness's rand here steps the game's own C runtime seed, GameSeed).
"""
import hashlib
import math
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("unicorn")
pytest.importorskip("pefile")

import pefile  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TEST_DLL = ROOT / "tests" / "test_dlls" / "VVFP Healer Walks.test.dll"
SHIPPED = ROOT / "assets" / "healer_walks" / "VVFP Healer Walks.dll"
STOCK = ROOT / "research" / "stock-executables"
EXES = {1: STOCK / "Virtual Villagers - A New Home.exe", 2: STOCK / "Virtual Villagers - The Lost Children.exe",
        4: STOCK / "Virtual Villagers - The Tree of Life.exe", 5: STOCK / "Virtual Villagers - New Believers.exe"}
SITES = {1: (0x447979, bytes.fromhex("E87220FFFF")), 2: (0x460525, bytes.fromhex("E84696FEFF")),
         4: (0x464289, bytes.fromhex("E8C24D0000")), 5: (0x46CDA1, bytes.fromhex("E8FA770000"))}
WALKS = {1: 0x4399F0, 2: 0x449B70, 4: 0x469050, 5: 0x4745A0}
SCRATCH = 0x0D000000
PTD = 0x0E000000
ROUTER_SIZE = 0xFB0            # the router object reachable_goal.h copies and puts back
MAX_ASKS = 4                   # RG_MAX_ASKS: router questions about open ring points

FRAMES = 3000

if not TEST_DLL.is_file():
    pytest.skip("test builds are not in the release source archive (tests/test_dlls)", allow_module_level=True)

from keep_carried_native import map_dll  # noqa: E402


def _install(v, game, base):
    v.uc.mem_map(SCRATCH, 0x1000)
    ex = map_dll(v, TEST_DLL, base)
    n = v.call(ex["VvfpHealerWalksProbeSite"], 0, game, SCRATCH, SCRATCH + 0x10)
    va = struct.unpack("<I", bytes(v.uc.mem_read(SCRATCH, 4)))[0]
    assert (n, va) == (5, SITES[game][0])
    written = bytes(v.uc.mem_read(SCRATCH + 0x10, 5))
    assert bytes(v.uc.mem_read(va, 5)) == SITES[game][1]
    assert written[0] == 0xE8 and written != SITES[game][1]
    v.uc.mem_write(va, written)
    return ex


class GameSeed:
    """The harness's rand, drawn from the game's own C runtime seed ([_getptd() + 0x14], the LCG the game's rand
    0x47CFD8 / 0x471CF8 steps), so a companion that puts that seed back puts the harness's rand back too."""

    def __init__(self, v, getptd, *, serve=False):
        self.v = v
        if serve:
            # The Tree of Life's harness sets up no C runtime thread data: _getptd is answered with a page of our
            # own, so the companion's own call of it (and the rand here) find the seed there.
            v.uc.mem_map(PTD, 0x1000)

            def answer(uc, address, size, user):
                esp = uc.reg_read(UC_X86_REG_ESP)
                uc.reg_write(UC_X86_REG_EAX, PTD)
                uc.reg_write(UC_X86_REG_EIP, struct.unpack("<I", bytes(uc.mem_read(esp, 4)))[0])
                uc.reg_write(UC_X86_REG_ESP, esp + 4)
            v.uc.hook_add(UC_HOOK_CODE, answer, begin=getptd, end=getptd)
            self.at = PTD + 0x14
        else:
            self.at = v.call(getptd, 0) + 0x14
        v.uc.mem_write(self.at, struct.pack("<I", 1))

    def randrange(self, n):
        state = (struct.unpack("<I", bytes(self.v.uc.mem_read(self.at, 4)))[0] * 0x343FD + 0x269EC3) & 0xFFFFFFFF
        self.v.uc.mem_write(self.at, struct.pack("<I", state))
        return ((state >> 16) & 0x7FFF) % n


def _stats(v, ex):
    return struct.unpack("<4i", bytes(v.uc.mem_read(ex["VvfpHealerWalksStats"], 16))) if ex else None


class Dispatch:
    """What the dispatch itself does, up to the game's own walk adder: the router calls the companion makes, and
    whether the healer's router object reaches the walk adder as it was before the dispatch."""

    def __init__(self, v, record, router, router_off, walk):
        self.calls = 0
        self.router_kept = None
        self.before = bytes(v.uc.mem_read(record + router_off, ROUTER_SIZE))
        self.done = False

        def on_router(*_):
            if not self.done:
                self.calls += 1

        def on_walk(uc, *_):
            if not self.done:
                self.done = True
                self.router_kept = bytes(uc.mem_read(record + router_off, ROUTER_SIZE)) == self.before
        self.hooks = [v.uc.hook_add(UC_HOOK_CODE, on_router, begin=router, end=router),
                      v.uc.hook_add(UC_HOOK_CODE, on_walk, begin=walk, end=walk)]


def _wall_vv5(v, centre, radius):
    """A two-cell wall of blocked walk map cells (bit 0 of the cell, 0x718EE8, 320 x 320 cells of 8 pixels: the test
    0x4781E0 reads [map + (y * 320 + x) * 4] & 1) on a square `radius` pixels round `centre`: the ground inside stays
    open, but nobody outside can reach any point in it (a patient fenced in; a solid block would only make the game
    put the patient's spot outside it)."""
    cx, cy = centre[0] // 8, centre[1] // 8
    r = radius // 8 + 1
    for y in range(cy - r, cy + r + 1):
        for x in range(cx - r, cx + r + 1):
            if max(abs(x - cx), abs(y - cy)) >= r - 1:
                at = 0x718EE8 + (y * 320 + x) * 4
                v.w32(at, v.r32(at) | 1)


def run_vv5(fixed, patient, start=(1411, 1175), wall=False):
    import farmers_emulation_vv5 as fe
    if not fe.available():
        pytest.skip("needs New Believers' stock exe and map data (research/, not committed)")
    v = fe.Village(seed=1)
    v.rng = GameSeed(v, 0x4817B5)
    healer = v.villager(age=600, skills={"healing": 90}, preference=2)
    v.w32(healer + fe.X, start[0])
    v.w32(healer + fe.Y, start[1])
    v.call(fe.MAKE_VILLAGER, fe.VILLAGERS, 1, 0, 5, 0, 600)
    p = fe.V0 + 0x2F44
    v.w32(p + fe.X, patient[0] - 20)        # the spot (0x466350) is the record's X + 20, Y + 55
    v.w32(p + fe.Y, patient[1] - 55)
    v.w8(p + fe.SICK, 1)
    v.w32(p + fe.HEALTH, 90)
    v.call(fe.CLEAR_QUEUE, p)
    if wall:
        _wall_vv5(v, (patient[0], patient[1] + 10), 150)
    ex = _install(v, 5, 0x60000000) if fixed else None
    gave_up = []
    v.uc.hook_add(UC_HOOK_CODE, lambda *a: gave_up.append(v.frame), begin=0x469502, end=0x469502)
    dispatch = Dispatch(v, healer, 0x47B640, 0x1F74, 0x4745A0)
    assert v.call(fe.DISPATCH, healer, 2) & 0xFF
    for _ in range(FRAMES):
        v.step_frame()
        if v.r8(p + fe.SICK) == 0 or v.step_type() == 0:
            break
    feet = v.feet()
    return dict(sick=v.r8(p + fe.SICK), frames=v.frame, gave_up=bool(gave_up), queue=v.step_type(),
                at=(feet[0] + 20, feet[1] + 55), stats=_stats(v, ex), router_calls=dispatch.calls,
                router_kept=dispatch.router_kept)


def run_vv4(fixed, patient, start=(1300, 1300)):
    import farmers_emulation_vv4 as f4
    if not (f4.STOCK.is_file() and f4.CMAP.is_file()):
        pytest.skip("needs The Tree of Life's stock exe and map data (research/, not committed)")
    v = f4.Village(seed=1)
    v.rng = GameSeed(v, 0x476715, serve=True)
    healer = v.villager(at=start, skills={"healing": 90}, preference=2)
    p = v.villager(at=patient, index=1)
    v.uc.mem_write(p + f4.SICK, b"\x01")
    ex = _install(v, 4, 0x20000000) if fixed else None
    dispatch = Dispatch(v, healer, 0x4706B0, 0x1E78, 0x469050)
    assert v.call(0x4639B0, healer, 2) & 0xFF
    for _ in range(FRAMES):
        v.step_frame()
        if v.uc.mem_read(p + f4.SICK, 1)[0] == 0 or v.queue_type() == 0:
            break
    return dict(sick=v.uc.mem_read(p + f4.SICK, 1)[0], frames=v.frame, queue=v.queue_type(), at=v.pos(),
                stats=_stats(v, ex), router_calls=dispatch.calls, router_kept=dispatch.router_kept)


def _segments(uc, teb=0x0E100000, gdt=0x0E200000):
    """A GDT with a flat data segment and one for fs (as farmers_emulation_vv5 sets up): the companion's exception
    frames read fs:[0], and A New Home's and The Lost Children's harnesses set up none."""
    from unicorn.x86_const import UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_FS, UC_X86_REG_GDTR, UC_X86_REG_SS

    def entry(b, limit, access, flags):
        return struct.pack("<Q", (limit & 0xFFFF) | ((b & 0xFFFFFF) << 16) | (access << 40)
                           | (((limit >> 16) & 0xF) << 48) | (flags << 52) | (((b >> 24) & 0xFF) << 56))
    uc.mem_map(teb, 0x1000)
    uc.mem_map(gdt, 0x1000)
    uc.mem_write(teb, struct.pack("<I", 0xFFFFFFFF))
    uc.mem_write(teb + 0x18, struct.pack("<I", teb))
    uc.mem_write(gdt + 8 * 3, entry(teb, 0xFFFF, 0xF3, 0x4))
    uc.mem_write(gdt + 8 * 4, entry(0, 0xFFFFF, 0x93, 0xC))
    uc.reg_write(UC_X86_REG_GDTR, (0, gdt, 0x100, 0))
    uc.reg_write(UC_X86_REG_FS, (3 << 3) | 3)
    for reg in (UC_X86_REG_SS, UC_X86_REG_DS, UC_X86_REG_ES):
        uc.reg_write(reg, 4 << 3)


# A New Home / The Lost Children: the healer job's fragment (patient index in edi, healer index in ebp, the manager
# in esi), the give-up sites, the healing step's patient search's return (eax: the patient found, or -1).
CELL_GAMES = {1: dict(module="farmers_emulation_vv1", fragment=(0x44793C, 0x447986), give_up=(0x43DFEE,),
                      found=0x43CEE5, stack=0x30080000),
              2: dict(module="farmers_emulation_vv2", fragment=(0x4604E8, 0x460532), give_up=(0x45EA49, 0x45EC22),
                      found=0x44DA15, stack=0x30180000)}


def run_cells(game, fixed, patient, healer):
    import importlib
    from unicorn.x86_const import UC_X86_REG_EBP, UC_X86_REG_ECX, UC_X86_REG_EDI, UC_X86_REG_ESI
    g = CELL_GAMES[game]
    fe = importlib.import_module(g["module"])
    if not fe.STOCK.is_file() or (game == 2 and not fe.GROWN.is_file()):
        pytest.skip("needs the stock exe and its game data (research/, not committed)")
    v = fe.Village(seed=1) if game == 1 else fe.Village(seed=1, state=fe.grown_state())
    v.villager(feet=healer, skills={"healing": 50})
    p = v.rec(2)
    v.uc.mem_write(p, bytes(v.uc.mem_read(v.rec(0), fe.REC)))
    v.w32(p + fe.X, patient[0] - 20)                    # feet: the record's +20, +65
    v.w32(p + fe.Y, patient[1] - 65)
    v.w32(p + fe.SICK, 1)
    ex = None
    if fixed:
        _segments(v.uc)
        ex = _install(v, game, 0x60000000)
    seen = {"give_up": None, "found": None}

    def mark(key, value):
        if seen[key] is None:
            seen[key] = value
    for site in g["give_up"]:
        v.uc.hook_add(UC_HOOK_CODE, lambda *a: mark("give_up", v.frame), begin=site, end=site)
    v.uc.hook_add(UC_HOOK_CODE, lambda uc, *a: mark("found", uc.reg_read(UC_X86_REG_EAX)),
                  begin=g["found"], end=g["found"])
    uc = v.uc
    uc.reg_write(UC_X86_REG_ESP, g["stack"])
    for reg, value in ((UC_X86_REG_ESI, fe.MGR), (UC_X86_REG_ECX, fe.MGR), (UC_X86_REG_EDI, 2), (UC_X86_REG_EBP, 0)):
        uc.reg_write(reg, value)
    uc.emu_start(g["fragment"][0], g["fragment"][1], count=5_000_000)
    for _ in range(FRAMES):
        v.step_frame()
        if seen["give_up"] is not None or seen["found"] is not None:
            break
    return dict(sick=v.r32(p + fe.SICK), frames=v.frame, gave_up=seen["give_up"] is not None, found=seen["found"],
                at=v.feet(), stats=_stats(v, ex))


def run_vv1(fixed, case):
    return run_cells(1, fixed, *case)


def run_vv2(fixed, case):
    return run_cells(2, fixed, *case)


def _vv4(fixed, patient):
    return run_vv4(fixed, patient)


def _vv5(fixed, patient):
    return run_vv5(fixed, patient)


# A patient just above blocked ground (the spot just below is blocked), and one whose spot below is free.  A New Home
# and The Lost Children: (the patient's feet, the healer's feet); the healer comes from the side (from straight above
# it would walk into the patient), from the patient's own row on the blocked spot (the row below is the rock).
BLOCKED = {1: ((375, 539), (435, 539)), 2: ((245, 1239), (305, 1239)), 4: (1180, 1150), 5: (1472, 908)}
FREE = {1: ((375, 511), (435, 516)), 2: ((245, 1211), (305, 1216)), 4: (1116, 1250), 5: (1380, 1165)}
RUN = {1: run_vv1, 2: run_vv2, 4: _vv4, 5: _vv5}
GAMES = [1, 2, 4, 5]


@pytest.mark.parametrize("game", GAMES)
def test_stock_healer_gives_up_and_the_patient_stays_sick(game):
    stock = RUN[game](False, BLOCKED[game])
    assert stock["sick"] == 1
    if game in (4, 5):
        assert stock["queue"] == 0
        assert stock["frames"] < 20                   # given up when the walk starts, not on the way
    if game != 4:
        assert stock["gave_up"]                       # VV5 "cannot get from ... (isBlocking=true)"; VV1/VV2 the clear


@pytest.mark.parametrize("game", GAMES)
def test_the_healer_walks_beside_the_patient_and_heals(game):
    fixed = RUN[game](True, BLOCKED[game])
    patient = BLOCKED[game][0] if game in (1, 2) else BLOCKED[game]
    assert fixed["sick"] == 0
    assert fixed["stats"] == (1, 0, 1, 0)             # calls, stock, moved, unreachable
    assert math.dist(fixed["at"], patient) < 40
    if game != 4:
        assert not fixed["gave_up"]
    if game in (1, 2):
        assert fixed["found"] == 2                    # the healing step found the patient in its box


@pytest.mark.parametrize("game", GAMES)
def test_a_reachable_spot_is_used_exactly_as_before(game):
    stock = RUN[game](False, FREE[game])
    fixed = RUN[game](True, FREE[game])
    assert stock["sick"] == 0
    assert fixed["stats"] == (1, 1, 0, 0)
    for key in ("sick", "frames", "at") + (("queue",) if game in (4, 5) else ("found", "gave_up")):
        assert fixed[key] == stock[key], key


@pytest.mark.parametrize("game", GAMES)
def test_the_site_is_the_stock_exes_call_of_the_walk(game):
    if not EXES[game].is_file():
        pytest.skip("needs the stock exe (research/, not committed)")
    pe = pefile.PE(str(EXES[game]), fast_load=True)
    va, stock = SITES[game]
    assert pe.get_data(va - pe.OPTIONAL_HEADER.ImageBase, 5) == stock
    assert va + 5 + struct.unpack("<i", stock[1:])[0] == WALKS[game]


def test_the_shipped_build_has_no_probe():
    pe = pefile.PE(str(SHIPPED))
    names = {s.name.decode() for s in pe.DIRECTORY_ENTRY_EXPORT.symbols if s.name}
    assert names == {"VvfpStartup", "VvfpHealerWalksInstalled"}
    imports = {e.dll.decode().upper() for e in pe.DIRECTORY_ENTRY_IMPORT}
    assert imports <= {"KERNEL32.DLL"}


def test_rows_release_and_start():
    sys.path.insert(0, str(ROOT / "src"))
    import vv_fun_patcher as vfp
    digest = hashlib.sha256(SHIPPED.read_bytes()).hexdigest().upper()
    for p in vfp.load_fun_patches():
        if not p.id.endswith("_fix_vanilla_bugs"):
            continue
        ours = [c for c in p.raw.get("companion_files", []) if c["destination"] == "VVFP Healer Walks.dll"]
        if p.game_id in ("vv1", "vv2", "vv4", "vv5"):
            assert ours == [{"source": "assets/healer_walks/VVFP Healer Walks.dll",
                             "destination": "VVFP Healer Walks.dll", "sha256": digest}], p.id
            assert '("VVFP Healer Walks.dll")' in p.raw["description"]
            site = "0x%X" % SITES[int(p.game_id[2])][0]
            assert any(d["va"] == site for d in p.raw["runtime_detours"]), p.id
        else:
            assert ours == [], p.id
    release = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
    assert '"assets/healer_walks/VVFP Healer Walks.dll",' in release
    assert "VVFP Healer Walks.dll" in vfp.STARTUP_LOADER_ON_DEMAND
    restore = (ROOT / "native" / "vvfp_window_restore" / "vvfp_window_restore.c").read_text(encoding="utf-8")
    assert 'vvfp_load_patcher_dll("VVFP Healer Walks.dll")' in restore
    assert "if (game != 3) {\n        wr_start_healer_walks(game, shipped);" in restore
    for header in (ROOT / "native" / "shared").glob("startup_companions*.h"):
        assert "VVFP Healer Walks.dll" not in header.read_text(encoding="utf-8")


def test_walled_in_gives_up_as_before_at_a_bounded_cost():
    """No point within reach: New Believers with the patient fenced in by blocked cells and the healer outside, The Tree
    of Life with the healer standing on blocked ground.  Ring points on blocked cells are skipped by the map's own
    cell test; the router is asked about the stock point and at most MAX_ASKS open ring points (each "no" for open
    ground is a full search of the island), finds none, keeps the stock point, and the walk gives up exactly as the
    game's own does; the router object it wrote is put back before the walk adder runs."""
    cases = {5: (dict(patient=(1380, 1165), start=(1700, 1175), wall=True), run_vv5),
             4: (dict(patient=(1116, 1250), start=(1180, 1160)), run_vv4)}
    for game, (kw, run) in cases.items():
        stock = run(False, **kw)
        fixed = run(True, **kw)
        assert stock["sick"] == 1, game
        assert fixed["stats"] == (1, 0, 0, 1), game
        assert stock["router_calls"] == 0, game          # stock asks only when the walk starts
        assert fixed["router_calls"] == 1 + MAX_ASKS, game
        assert fixed["router_kept"] is True, game
        for key in ("sick", "frames", "queue", "at") + (("gave_up",) if game == 5 else ()):
            assert fixed[key] == stock[key], (game, key)


@pytest.mark.parametrize("game", [4, 5])
def test_a_routable_spot_asks_the_router_once_and_puts_its_object_back(game):
    fixed = RUN[game](True, FREE[game])
    assert fixed["router_calls"] == 1
    assert fixed["router_kept"] is True