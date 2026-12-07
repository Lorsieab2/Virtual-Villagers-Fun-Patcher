"""The Tree of Life and New Believers, Fix Vanilla Bugs, "VVFP Healer Walks.dll": a healer sent to heal a patient
whose spot plus 10 pixels down is blocked walks to the nearest point beside it the game's router can reach, and
heals; a reachable spot is used exactly as before (native/vvfp_healer_walks/vvfp_healer_walks.c).

Runs each stock exe in unicorn on the game's real map (research/, never committed: the tests skip without it) with
the companion's TEST build mapped and its site written where VvfpStartup writes it.  The work dispatcher itself
(VV4 0x4639B0, VV5 0x46C540) is called with the Healing job; the patient is the only sick villager.

  * stock: the walk is given up at once (VV5 logs "cannot get from", 0x469502), the queue is empty and the patient
    stays sick -- the loop seen in the owner's New Believers village (2026-12-07, 996, 1334);
  * with the companion: the healer walks beside the patient and heals;
  * a reachable spot gives the same frames, position and outcome as stock: the router's rand draws are put back
    (the harness's rand here steps the game's own C runtime seed, GameSeed).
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
EXES = {4: STOCK / "Virtual Villagers - The Tree of Life.exe", 5: STOCK / "Virtual Villagers - New Believers.exe"}
SITES = {4: (0x464289, bytes.fromhex("E8C24D0000")), 5: (0x46CDA1, bytes.fromhex("E8FA770000"))}
SCRATCH = 0x0D000000
PTD = 0x0E000000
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


def run_vv5(fixed, patient, start=(1411, 1175)):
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
    ex = _install(v, 5, 0x60000000) if fixed else None
    gave_up = []
    v.uc.hook_add(UC_HOOK_CODE, lambda *a: gave_up.append(v.frame), begin=0x469502, end=0x469502)
    assert v.call(fe.DISPATCH, healer, 2) & 0xFF
    for _ in range(FRAMES):
        v.step_frame()
        if v.r8(p + fe.SICK) == 0 or v.step_type() == 0:
            break
    feet = v.feet()
    return dict(sick=v.r8(p + fe.SICK), frames=v.frame, gave_up=bool(gave_up), queue=v.step_type(),
                at=(feet[0] + 20, feet[1] + 55), stats=_stats(v, ex))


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
    assert v.call(0x4639B0, healer, 2) & 0xFF
    for _ in range(FRAMES):
        v.step_frame()
        if v.uc.mem_read(p + f4.SICK, 1)[0] == 0 or v.queue_type() == 0:
            break
    return dict(sick=v.uc.mem_read(p + f4.SICK, 1)[0], frames=v.frame, queue=v.queue_type(), at=v.pos(),
                stats=_stats(v, ex))


# A patient just above blocked ground (the spot 10 pixels below is blocked), and one whose spot below is free.
BLOCKED = {4: (1180, 1150), 5: (1472, 908)}
FREE = {4: (1116, 1250), 5: (1380, 1165)}
RUN = {4: run_vv4, 5: run_vv5}


@pytest.mark.parametrize("game", [4, 5])
def test_stock_healer_gives_up_and_the_patient_stays_sick(game):
    stock = RUN[game](False, BLOCKED[game])
    assert stock["sick"] == 1
    assert stock["queue"] == 0
    assert stock["frames"] < 20                       # given up when the walk starts, not on the way
    if game == 5:
        assert stock["gave_up"]                       # "cannot get from ... (isBlocking=true)"


@pytest.mark.parametrize("game", [4, 5])
def test_the_healer_walks_beside_the_patient_and_heals(game):
    fixed = RUN[game](True, BLOCKED[game])
    assert fixed["sick"] == 0
    assert fixed["stats"] == (1, 0, 1, 0)             # calls, stock, moved, unreachable
    assert math.dist(fixed["at"], BLOCKED[game]) < 40
    if game == 5:
        assert not fixed["gave_up"]


@pytest.mark.parametrize("game", [4, 5])
def test_a_reachable_spot_is_used_exactly_as_before(game):
    stock = RUN[game](False, FREE[game])
    fixed = RUN[game](True, FREE[game])
    assert stock["sick"] == 0
    assert fixed["stats"] == (1, 1, 0, 0)
    for key in ("sick", "frames", "queue", "at"):
        assert fixed[key] == stock[key], key


@pytest.mark.parametrize("game", [4, 5])
def test_the_site_is_the_stock_exes_call_of_the_walk(game):
    if not EXES[game].is_file():
        pytest.skip("needs the stock exe (research/, not committed)")
    pe = pefile.PE(str(EXES[game]), fast_load=True)
    va, stock = SITES[game]
    assert pe.get_data(va - pe.OPTIONAL_HEADER.ImageBase, 5) == stock
    walk = {4: 0x469050, 5: 0x4745A0}[game]
    assert va + 5 + struct.unpack("<i", stock[1:])[0] == walk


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
        if p.game_id in ("vv4", "vv5"):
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
    for header in (ROOT / "native" / "shared").glob("startup_companions*.h"):
        assert "VVFP Healer Walks.dll" not in header.read_text(encoding="utf-8")
