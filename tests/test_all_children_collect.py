"""All Children Collect a Dropped-On Item (all five games; "VVFP All Children Collect.dll").

The owner (2026-12-07): "new default off patch except in owners defaults: dropping one child on a mushroom or
collectible makes all of them run over and collect it. even if it disappears, all the children will run over and
collect that item exactly once."  "dropping a child on another item makes all the children grab it instantly."  "the
running over and collecting it part is cosmetic but they already have it. incase they get interrupted it still counts
when dropped".  The owner (2026-12-11): "the item itself should visually still be able to be picked up by children
as normal (stock game)".

EMULATED, on the executable the patcher renders for each game's row, with the companion started as VVFP More
Companions.dll starts it (VvfpStartup(game, ...)).  Each drop goes through the game's own call site the companion
takes over (the drop handler's call of the mushroom / collectible job, or of the item dispatcher).  What RUNS is the
game's own code -- the item dispatcher and the manager's hit test, pickup and award in the later games, the job-step
dispatcher and its award callbacks and the queue push in the first two -- and the companion's.  Stood in for (and
recording what they are given): the routines that start or stop a child's work (the job, the action, the walk, the
queue's start and clear), the game's food, tech, tip and statistics adders the awards call, and the delivery area's
map (one point of the area, known to the test).  So the test sees:

* N children credited exactly once each at the drop (the award's own food / tech calls and Mushrooms Found, or the
  collection count), the dropped child included; adults, Heathens, a nursing mother and a child in the hand never;
* each other child with empty hands gets the game's own pick job and a walk to the item in front of it; a child
  carrying something keeps its job (credited only);
* the dropped-on item stays on the island until the dropped child's own (stock) pick takes it; another item, of the
  same kind and next to it, stays -- also when a cosmetic child "picks" (the pickup removes nothing for it) and
  delivers (the award credits nothing for it); the dropped child's own delivery pays nothing more;
* another drop on the item while it is there is the game's own drop and pick, and pays a child it credited nothing
  more (also with the Duplication Cheat); the next item credits every child again;
* an interrupted run keeps its credit (no later award can add or take one);
* without the companion the same drop is the stock one; with a call site not stock, nothing at all is installed.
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
    from test_companion_installs_all_or_none import HAVE_EMULATOR, Machine, render, stock_path, with_requirements
    from story_emulator import STACK_TOP
    from story_custom_fixtures import Village
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

DLL_NAME = "VVFP All Children Collect.dll"
DLL = ROOT / "assets" / "all_children_collect" / DLL_NAME
STAY_DLL = ROOT / "assets" / "collectibles_stay_collected" / "VVFP Collectibles Stay Collected.dll"
SECOND_BASE = 0x60000000                 # where the second companion is loaded
ROW = "vv{}_all_children_collect"
MODES = ("stock", "collection_progression", "immediate_fixed")
POINT = (517, 611)                       # the test's one point of the delivery area


def _rows_exist() -> bool:
    import vv_fun_patcher as vfp
    return any(p.id == ROW.format(5) for p in vfp.load_fun_patches())


def _with_item_rows(game: int) -> list[str]:
    """The row with Fix Vanilla Bugs, Picked Up Collectibles Stay Collected and the VV1 Mushroom/Collectible
    Duplication Cheat (where the game has it): the other rows that touch the same pickups."""
    import vv_fun_patcher as vfp
    have = {p.id for p in vfp.load_fun_patches()}
    rows = [ROW.format(game)] + [f"vv{game}_{name}" for name in
                                 ("fix_vanilla_bugs", "collectibles_stay_collected", "everyone_collects_like_vv1")]
    return [r for r in rows if r in have]


def exe_for(game: int, mode: str = "stock", rows: bool = True) -> bytes:
    if rows and _rows_exist():
        return render(game, with_requirements(game, [ROW.format(game)]), mode)
    return stock_path(game).read_bytes()


def load_beside(m, path: Path) -> dict[str, int]:
    """Load a second companion into the machine, as the game holds both; its exports.  It finds the first one by name
    (GetModuleHandleA, GetProcAddress)."""
    import pefile
    pe = pefile.PE(str(path))
    pe.relocate_image(SECOND_BASE)
    image = pe.get_memory_mapped_image()
    size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF
    m.mu.mem_map(SECOND_BASE, size)
    m.write(SECOND_BASE, image[:size])
    stubs = {name: at for at, name in m.api_names.items()}
    old_base = pefile.PE(str(path), fast_load=True).OPTIONAL_HEADER.ImageBase
    for entry in pefile.PE(str(path)).DIRECTORY_ENTRY_IMPORT:
        for imp in entry.imports:
            name = imp.name.decode()
            if name not in stubs:
                at = max(m.api_names) + 16
                m.write(at, b"\xC3")
                m.api_names[at] = name
                stubs[name] = at
            m.put32(imp.address - old_base + SECOND_BASE, stubs[name])
    m.api_handlers["GetModuleHandleA"] = lambda p: (
        p.dll_base if p.arg(0) and p.cstring(p.arg(0)) == DLL_NAME else 0, 4)
    m.api_handlers["GetProcAddress"] = lambda p: (
        p.exports.get(p.cstring(p.arg(1)), 0) if p.arg(0) == p.dll_base else 0, 8)
    return {s.name.decode(): SECOND_BASE + s.address for s in pe.DIRECTORY_ENTRY_EXPORT.symbols if s.name}


# ---- The Secret City, The Tree of Life, New Believers --------------------------------------------------------------
LATER = {
    # site, dispatcher return, registry, manager, vtable, ids (mushroom, golden, collectible), lists
    3: dict(site=0x46991A, registry=0x58EDB8, manager=0x58F428, vtable=0x482938, lists=0x67,
            position=0x455EF0, clear=(0x460F70, 4), act=0x455570, walk=0x4611B0, start=(0x461BF0, 4),
            point=(0x4202F0, 8), area_at=0x4205B0, carried=0xF20, held=0xF12, nursing=0xE8C, action=0xF24,
            x=0xEE0, y=0xEE4, slots=2, mushroom=0x64, golden=0x66, collectible=0x40, mushroom_area=0x0E,
            collectible_area=0x19, food=(0x4263F0, 4), found=0x5824B4, tech=(0x427130, 4),
            count=lambda mgr, item: mgr + 0x10 + 4 * item),
    4: dict(site=0x441024, registry=0x4CC0A0, manager=0x4CC838, vtable=0x48C4D8, lists=0x79,
            position=0x45ED00, clear=(0x468C60, 0), act=0x45DEC0, walk=0x469050, start=(0x46A030, 0),
            point=(0x46C660, 0xC), area_at=0x46C3F0, carried=0x1CDC, held=0x1CC5, nursing=0x1C4C, action=0x1CE0,
            x=0x1C94, y=0x1C98, slots=2, mushroom=0x76, golden=0x78, collectible=0x50, mushroom_area=0x08,
            collectible_area=None, food=(0x41D920, 4), found=0x4D6DF4, tech=(0x41E300, 4), count=None),
    5: dict(site=0x4441C9, registry=0x4DB790, manager=0x4DBFC8, vtable=0x4974F8, lists=0x83,
            position=0x466350, clear=(0x473440, 0), act=0x465580, walk=0x4745A0, start=(0x473590, 0),
            point=(0x477B90, 0x10), area_at=0x477840, carried=0x1D0C, held=0x1CD5, nursing=0x1C4C, action=0x1D10,
            x=0x1C98, y=0x1C9C, slots=0x3E, mushroom=0x80, golden=0x82, collectible=0x55, mushroom_area=0x05,
            collectible_area=0x0D, food=(0x41EB40, 4), found=0x51D36C, tech=(0x4237B0, 4),
            count=lambda mgr, item: mgr + 0x630 + 4 * item),
}
ACTION = {3: {"mushroom": 0x2F, "collectible": 0x30}, 4: {"mushroom": 0x1E, "collectible": 0x1F},
          5: {"mushroom": 0x23, "collectible": 0x24}}


class Later:
    """One of the three later games: the rendered executable, the companion (or not), a village and the stand-ins."""

    def __init__(self, test: unittest.TestCase, game: int, *, companion: bool = True, mode: str = "stock",
                 exe: bytes | None = None):
        self.game = game
        self.G = G = LATER[game]
        self.m = m = Machine(exe if exe is not None else exe_for(game, mode), DLL)
        self.v = Village(m, f"vv{game}")
        self.calls: list[tuple] = []
        m.put32(G["manager"], G["vtable"])
        for slot in range(G["slots"]):
            m.write(G["manager"] + 4 + 0x1C * slot, bytes(0x1C))

        def record(name, pop, nargs, ret=0):
            def fn(p):
                self.calls.append((name, p.reg("ecx")) + tuple(p.arg(i) for i in range(nargs)))
                return ret, pop
            return fn

        clear, clear_pop = G["clear"]
        m.stub(clear, record("clear", clear_pop, 0))

        def act(p):
            self.calls.append(("act", p.reg("ecx"), p.arg(0), p.u32(p.arg(1))))
            p.put32(p.reg("ecx") + G["action"], p.arg(0))
            return 0, 8
        m.stub(G["act"], act)
        m.stub(G["walk"], record("walk", 0x10, 4))
        start, start_pop = G["start"]
        m.stub(start, record("start", start_pop, 0))
        point, point_pop = G["point"]

        def a_point(p):
            self.calls.append(("point", p.reg("ecx"), p.arg(1)))
            p.write(p.arg(0), struct.pack("<ii", *POINT))
            return 0, point_pop
        m.stub(point, a_point)

        def area_at(p):
            here = (p.arg(0), p.arg(1)) == POINT
            return (self.area if here else 0x7F), 8
        m.stub(G["area_at"], area_at)
        self.area = 0
        food, food_pop = G["food"]
        m.stub(food, record("food", food_pop, 1))
        tech, tech_pop = G["tech"]
        m.stub(tech, record("tech", tech_pop, 1))
        self._stub_awards()
        if companion:
            m.export("VvfpStartup", game, 0)
            test.assertEqual(m.export("VvfpAllChildrenCollectInstalled"), 1)

    def _stub_awards(self) -> None:
        """The game's statistics, tips and set checks inside the award: answered, recorded."""
        m, game = self.m, self.game

        def quiet(name, pop, ret=0):
            def fn(p):
                self.calls.append((name,))
                return ret, pop
            return fn
        # the reservation's clock (the hit test stamps the slot it takes): the timer getter and its clock
        getter, clock = {3: (0x428B60, 0x403330), 4: (0x41FE70, 0x403750), 5: (0x425950, 0x4036E0)}[game]
        m.stub(getter, lambda p: (0x0C000000, 0))
        m.stub(clock, lambda p: (1234, 0))
        if game == 5:
            m.stub(0x413450, quiet("stat", 8))
            m.stub(0x44E730, quiet("tip", 0xC))
            m.stub(0x44E840, quiet("tip?", 4))
            m.stub(0x424F80, quiet("pool", 4))
        if game == 4:
            m.stub(0x412F90, quiet("stat", 8))
            m.stub(0x42DD60, quiet("quest", 0, 0))
        if game == 3:
            m.stub(0x412CD0, quiet("stat", 4))
            m.stub(0x42DE40, quiet("set", 4))

    # ---- the island --------------------------------------------------------------------------------------------
    def item(self, slot: int, item: int, x: int, y: int) -> None:
        self.m.write(self.G["manager"] + 4 + 0x1C * slot,
                     struct.pack("<B3xiiiiii", 1, item, 5000, x, y, -1, 0))

    def active(self) -> list[int]:
        G = self.G
        return [self.m.read(G["manager"] + 4 + 0x1C * s, 1)[0] for s in range(G["slots"])]

    def listen(self, item: int) -> None:
        """The manager listens for `item` (the game registers it for every id it holds)."""
        at = self.G["registry"] + 0x10 * item
        self.m.put32(at, self.G["manager"])
        self.m.put32(at + 0xC, 1)

    def kid(self, i: int, at: tuple[int, int], years: float = 6, **kw) -> int:
        G = self.G
        r = self.v.put(i, sex="m" if i % 2 else "f", years=years, name=f"Kid{i}")
        self.m.put32(r + G["carried"], kw.get("carrying", -1))
        self.m.put32(r + G["x"], at[0])
        self.m.put32(r + G["y"], at[1])
        if kw.get("held"):
            self.m.write(r + G["held"], b"\1")
        if kw.get("nursing"):
            self.m.put32(r + G["nursing"], 1)
        if kw.get("heathen"):
            self.m.write(r + 0x1CEC, b"\1")
        return r

    def feet(self, r: int) -> tuple[int, int]:
        out = self.m.alloc(8)
        self.m.call(self.G["position"], [out], ecx=r)
        return struct.unpack("<ii", self.m.read(out, 8))

    # ---- what the game does with a child and an item -----------------------------------------------------------
    def drop(self, r: int) -> int:
        m, G = self.m, self.G
        esp = STACK_TOP - 0x3000 - 4
        m.put32(esp, r)
        m.set_reg("ecx", G["registry"])
        m.set_reg("esp", esp)
        m.run(G["site"], G["site"] + 5)
        assert m.reg("esp") == esp + 4, "the call pops what the dispatcher pops"
        return m.reg("eax") & 0xFF

    def entry(self, n: int) -> int:
        return self.m.u32(self.G["vtable"] + 4 * n)

    def pickup(self, r: int, item: int) -> int:
        """The item listeners' call when the child's carry step puts `item` in its hands (vf0)."""
        return self.m.call(self.entry(0), [r, item], ecx=self.G["manager"]) & 0xFF

    def release(self, r: int, item: int) -> None:
        """The item listeners' call when the child lets go of `item`: delivered, dropped or stopped (vf1)."""
        self.m.call(self.entry(1), [r, item], ecx=self.G["manager"])

    def take(self) -> list[tuple]:
        out, self.calls = self.calls, []
        return out


def _named(calls: list[tuple], name: str) -> list[tuple]:
    return [c for c in calls if c[0] == name]


@unittest.skipUnless(HAVE_EMULATOR, "pefile/unicorn not installed")
class LaterGames(unittest.TestCase):
    def setUp(self) -> None:
        if not DLL.is_file():
            self.skipTest("companion not built")
        for game in LATER:
            if not stock_path(game).is_file():
                self.skipTest("stock executables not present")

    def island(self, game: int, kind: str, n: int, **kw) -> tuple[Later, list[int], int]:
        """n children on an island with two items of one kind 10 pixels apart (slot 0 the one dropped on) and one
        of another kind; child 0 stands on slot 0's item."""
        lab = Later(self, game, **kw)
        G = lab.G
        item = G["mushroom"] if kind == "mushroom" else G["collectible"]
        lab.area = G["mushroom_area"] if kind == "mushroom" else (G["collectible_area"] or 0)
        kids = [lab.kid(i, (300 + 40 * i, 400)) for i in range(n)]
        x, y = lab.feet(kids[0])
        lab.item(0, item, x - 3, y - 4)
        lab.item(1, item, x + 7, y - 4)
        if G["slots"] > 2:
            lab.item(2, G["golden"], 1500, 900)
        lab.listen(item)
        lab.take()
        return lab, kids, item

    def credits(self, lab: Later, kind: str, item: int) -> int:
        calls = lab.take()
        G = lab.G
        if kind == "mushroom":
            return len(_named(calls, "food"))
        return len(_named(calls, "tech"))

    def test_every_child_is_credited_once_and_the_others_run_over(self) -> None:
        for game in LATER:
            for kind in ("mushroom", "collectible"):
                for n in (1, 2, 8):
                    with self.subTest(game=game, kind=kind, n=n):
                        lab, kids, item = self.island(game, kind, n)
                        G = lab.G
                        found = lab.m.u32(G["found"])
                        before = lab.m.u32(G["count"](G["manager"], item)) if G["count"] and kind != "mushroom" \
                            else None
                        self.assertEqual(lab.drop(kids[0]), 1)
                        calls = lab.take()
                        acts = _named(calls, "act")
                        self.assertEqual([c[1] for c in acts], kids, "the dropped child, then every other")
                        self.assertEqual({(c[2], c[3]) for c in acts}, {(ACTION[game][kind], item)})
                        walks = _named(calls, "walk")
                        self.assertEqual([w[1] for w in walks], kids[1:])
                        x, y = struct.unpack("<ii", lab.m.read(G["manager"] + 4 + 0xC, 8))
                        for w in walks:
                            self.assertLessEqual(abs(w[2] - x), 12)
                            self.assertLessEqual(abs(w[3] - y), 5)
                            self.assertEqual(w[4:], (100, 1), "at the walk's speed, in front of the job")
                        self.assertEqual([s[1] for s in _named(calls, "start")], kids[1:])
                        if kind == "mushroom":
                            self.assertEqual([c[2] for c in _named(calls, "food")], [6] * n)
                            self.assertEqual(lab.m.u32(G["found"]) - found, n, "Mushrooms Found")
                        else:
                            # the first is a new find (no tech points); every later one is a repeat, paid in tech
                            self.assertEqual(len(_named(calls, "tech")), n - 1)
                            if before is not None:
                                self.assertEqual(lab.m.u32(G["count"](G["manager"], item)) - before, n)
                        self.assertEqual(lab.active()[:2], [1, 1], "the item stays until the dropped child picks it")
                        if G["slots"] > 2:
                            self.assertEqual(lab.active()[2], 1)

    def test_the_dropped_childs_own_pick_takes_the_item_and_no_delivery_pays_again(self) -> None:
        for game in LATER:
            for kind in ("mushroom", "collectible"):
                with self.subTest(game=game, kind=kind):
                    lab, kids, item = self.island(game, kind, 4)
                    lab.drop(kids[0])
                    lab.take()
                    found = lab.m.u32(lab.G["found"])
                    for r in kids[1:]:                              # the runs arrive first: they take nothing
                        self.assertEqual(lab.pickup(r, item), 1, "the child carries its picture")
                        self.assertEqual(lab.active()[:2], [1, 1], "the item is still there")
                    self.assertEqual(lab.pickup(kids[0], item), 1, "the game's own pickup")
                    self.assertEqual(lab.active()[:2], [0, 1], "the dropped child took the item it was dropped on")
                    lab.m.put32(kids[0] + lab.G["x"], POINT[0] - (20 if game != 5 else 0))
                    for r in kids:
                        lab.release(r, item)
                    self.assertEqual(self.credits(lab, kind, item), 0)
                    self.assertEqual(lab.m.u32(lab.G["found"]), found)

    def test_another_drop_on_the_item_is_the_games_own_and_pays_nothing_more(self) -> None:
        for game in LATER:
            with self.subTest(game=game):
                lab, kids, item = self.island(game, "mushroom", 3)
                G = lab.G
                lab.drop(kids[0])
                self.assertEqual(self.credits(lab, "mushroom", item), 3)
                # Child 0 is taken away before it picks; the game's reservation runs out.
                lab.m.put32(G["manager"] + 4 + 0x14, 0xFFFFFFFF)
                lab.m.put32(kids[1] + G["x"], lab.m.u32(kids[0] + G["x"]))
                lab.m.put32(kids[1] + G["y"], lab.m.u32(kids[0] + G["y"]))
                self.assertEqual(lab.drop(kids[1]), 1, "the item is still there to drop on")
                calls = lab.take()
                self.assertEqual([c[1] for c in _named(calls, "act")], [kids[1]], "only the dropped child")
                self.assertEqual(_named(calls, "food") + _named(calls, "walk"), [], "nobody is paid again")
                self.assertEqual(lab.pickup(kids[1], item), 1)
                self.assertEqual(lab.active()[:2], [0, 1], "its own pick takes the item")
                lab.m.put32(kids[1] + G["x"], POINT[0] - (20 if game != 5 else 0))
                lab.m.put32(kids[1] + G["y"], POINT[1] - (55 if game != 5 else 0))
                lab.release(kids[1], item)
                self.assertEqual(self.credits(lab, "mushroom", item), 0, "credited once, at the first drop")
                # The next item: every child is credited again.
                lab.m.put32(kids[2] + G["x"], lab.m.u32(kids[0] + G["x"]) + 10)
                lab.m.put32(kids[2] + G["y"], lab.m.u32(kids[0] + G["y"]))
                self.assertEqual(lab.drop(kids[2]), 1)
                self.assertEqual(self.credits(lab, "mushroom", item), 3)
                self.assertEqual(lab.active()[:2], [0, 1])

    def test_a_credited_child_taking_another_item_is_paid_for_it(self) -> None:
        for game in LATER:
            with self.subTest(game=game):
                lab, kids, item = self.island(game, "mushroom", 3)
                G = lab.G
                lab.drop(kids[0])
                self.assertEqual(self.credits(lab, "mushroom", item), 3)
                lab.m.write(G["manager"] + 4, b"\0")                # the item dropped on goes some other way
                self.assertEqual(lab.pickup(kids[0], item), 1)
                self.assertEqual(lab.active()[:2], [0, 0], "the stock pickup took the neighbor instead")
                lab.m.put32(kids[0] + G["x"], POINT[0] - (20 if game != 5 else 0))
                lab.m.put32(kids[0] + G["y"], POINT[1] - (55 if game != 5 else 0))
                lab.m.put32(kids[0] + lab.v.L["age"], 0x118)
                lab.release(kids[0], item)
                self.assertEqual(self.credits(lab, "mushroom", item), 1, "another item: the game's own load")

    def test_with_the_duplication_cheat_more_drops_pay_nothing_more(self) -> None:
        if not _rows_exist():
            self.skipTest("rows not present")
        for game in LATER:
            with self.subTest(game=game):
                exe = render(game, with_requirements(game, _with_item_rows(game)), "stock")
                lab, kids, item = self.island(game, "mushroom", 3, exe=exe)
                G = lab.G
                lab.item(1, item, 3000, 3000)                       # the neighbor far away: only the one item
                lab.drop(kids[0])
                self.assertEqual(self.credits(lab, "mushroom", item), 3)
                lab.m.put32(kids[1] + G["x"], lab.m.u32(kids[0] + G["x"]))
                lab.m.put32(kids[1] + G["y"], lab.m.u32(kids[0] + G["y"]))
                self.assertEqual(lab.drop(kids[1]), 1, "the cheat lets a second child be dropped on it")
                self.assertEqual(self.credits(lab, "mushroom", item), 0)
                for r in kids[:2]:
                    self.assertEqual(lab.pickup(r, item), 1)
                    lab.release(r, item)
                self.assertEqual(self.credits(lab, "mushroom", item), 0, "still once each")
                self.assertEqual(lab.active()[:2], [0, 1], "only the item dropped on is taken")

    def test_an_interrupted_run_keeps_its_credit_and_a_later_load_is_the_games_own(self) -> None:
        for game in LATER:
            with self.subTest(game=game):
                lab, kids, item = self.island(game, "mushroom", 3)
                lab.area = lab.G["mushroom_area"]
                lab.drop(kids[0])
                self.assertEqual(self.credits(lab, "mushroom", item), 3)
                # child 1 is picked up on the way (it never picked): no release, no change.  Child 2 picks, then is
                # dropped elsewhere: its release is the cosmetic one and credits nothing.
                self.assertEqual(lab.pickup(kids[2], item), 1)
                lab.release(kids[2], item)
                self.assertEqual(self.credits(lab, "mushroom", item), 0)
                # Its next load (a mushroom of the same kind, picked up some other way and delivered at the store)
                # is the game's own again.
                self.assertEqual(lab.pickup(kids[2], item), 1)
                self.assertEqual(lab.active()[:2], [1, 0], "the game's own pickup took the other one (the nearer)")
                G = lab.G
                lab.m.put32(kids[2] + G["x"], POINT[0] - (20 if game != 5 else 0))
                lab.m.put32(kids[2] + G["y"], POINT[1] - (55 if game != 5 else 0))
                lab.m.put32(kids[2] + G["age"] if "age" in G else kids[2] + lab.v.L["age"], 0x118)
                lab.release(kids[2], item)
                self.assertEqual(self.credits(lab, "mushroom", item), 1)

    def test_who_is_credited(self) -> None:
        for game in LATER:
            with self.subTest(game=game):
                lab = Later(self, game)
                G = lab.G
                lab.area = G["mushroom_area"]
                kids = [lab.kid(i, (300 + 40 * i, 400)) for i in range(3)]
                adult = lab.kid(3, (500, 400), years=30)
                nursing = lab.kid(4, (540, 400), nursing=True)
                held = lab.kid(5, (580, 400), held=True)
                carrying = lab.kid(6, (620, 400), carrying=7)
                others = [adult, nursing, held]
                if game == 5:
                    others.append(lab.kid(7, (660, 400), heathen=True))
                x, y = lab.feet(kids[0])
                lab.item(0, G["mushroom"], x, y)
                lab.listen(G["mushroom"])
                lab.take()
                lab.drop(kids[0])
                calls = lab.take()
                self.assertEqual(len(_named(calls, "food")), 4, "three children and the one carrying")
                walkers = [w[1] for w in _named(calls, "walk")]
                self.assertEqual(walkers, kids[1:], "the one carrying keeps its job")
                for r in others + [carrying]:
                    self.assertNotIn(r, [a[1] for a in _named(calls, "act")])

    def test_an_adult_dropped_on_an_item_changes_nothing(self) -> None:
        for game in LATER:
            with self.subTest(game=game):
                lab, kids, item = self.island(game, "mushroom", 3)
                adult = lab.kid(9, (900, 400), years=30)
                x, y = lab.feet(adult)
                lab.item(0, item, x, y)
                lab.drop(adult)
                calls = lab.take()
                self.assertEqual(_named(calls, "food") + _named(calls, "walk"), [])
                self.assertEqual(lab.active()[0], 1, "the game's own (its builder refuses an adult)")

    def test_without_the_companion_the_drop_is_the_stock_one(self) -> None:
        for game in LATER:
            with self.subTest(game=game):
                lab, kids, item = self.island(game, "mushroom", 4, companion=False)
                self.assertEqual(lab.drop(kids[0]), 1)
                calls = lab.take()
                self.assertEqual([c[1] for c in _named(calls, "act")], kids[:1])
                self.assertEqual(_named(calls, "food") + _named(calls, "walk"), [])
                self.assertEqual(lab.active()[:2], [1, 1], "the stock drop takes nothing yet (its pick does)")
                self.assertEqual(lab.entry(0), {3: 0x42D5E0, 4: 0x4139A0, 5: 0x413DC0}[game])

    def test_a_changed_byte_installs_nothing(self) -> None:
        for game in LATER:
            with self.subTest(game=game):
                exe = bytearray(exe_for(game))
                site = LATER[game]["site"] - 0x400000
                exe[site + 1] ^= 0x01
                lab = Later(self, game, companion=False, exe=bytes(exe))
                lab.m.export("VvfpStartup", game, 0)
                self.assertEqual(lab.m.export("VvfpAllChildrenCollectInstalled"), 0)
                self.assertEqual(lab.entry(1), {3: 0x42DEB0, 4: 0x414410, 5: 0x4146B0}[game])

    def test_in_every_mode(self) -> None:
        for game in LATER:
            for mode in MODES:
                with self.subTest(game=game, mode=mode):
                    lab, kids, item = self.island(game, "mushroom", 3, mode=mode)
                    lab.drop(kids[0])
                    self.assertEqual(self.credits(lab, "mushroom", item), 3)

    def test_with_the_other_item_rows(self) -> None:
        if not _rows_exist():
            self.skipTest("rows not present")
        for game in LATER:
            with self.subTest(game=game):
                exe = render(game, with_requirements(game, _with_item_rows(game)), "stock")
                lab, kids, item = self.island(game, "mushroom", 3, exe=exe)
                self.assertEqual(lab.drop(kids[0]), 1)
                self.assertEqual(self.credits(lab, "mushroom", item), 3)
                # Stay Collected pays wherever a load is put down: a cosmetic load still pays nothing.
                for r in kids:
                    self.assertEqual(lab.pickup(r, item), 1)
                    lab.release(r, item)
                self.assertEqual(self.credits(lab, "mushroom", item), 0)
                self.assertEqual(lab.active()[:2], [0, 1], "nothing else is taken off the island")


# ---- A New Home and The Lost Children -----------------------------------------------------------------------------
OLD = {
    1: dict(stride=0x3D8, queue=0x44, entries=29, carried=0x3C, empty=0x13, held=0x2A, baby=0x358,
            sites={"mushroom": (0x4251CC, 0x444500)}, dispatch=0x43A230, push=0x4399F0, start=(0x43DEF0, 4),
            food=(0x41D140, 4), tip=(0x41C960, 8), found=0x9E30),
    2: dict(stride=0xE48C, queue=0x4C, entries=49, carried=0x44, empty=0x1A, held=None, baby=0x540,
            sites={"mushroom": (0x430CC9, 0x45BCA0), "collectible": (0x430D0A, 0x45BF10)}, dispatch=0x461B10,
            push=0x449B70,
            start=(0x44FBB0, 4), food=(0x4262B0, 4), tip=(0x4257A0, 8), found=0x2E50C),
}
MUSHROOM_AT = (700, 200)


def _vv1_job(kind: int) -> list[tuple]:
    """A New Home's mushroom job 0x444500, step by step (callback 42 the pick, 0x20 + kind the award: 0x22
    the golden mushroom's)."""
    return [(0xC, 0, 0, 0, 0, 0x13), (8, 0, 0, 1, 0, 1), (0x12, 0, 0, 0, 0, 0x14), (0xE, 0, 0, 0, 0, 0x2A),
            (0xC, 0, 0, 0, 0, 0xD + kind), (0x13, 0, 0, 0, 0, 0), (3, 1206, 1134, 0, 0, 100),
            (0x12, 0, 0, 0, 0, 0xC), (8, 0, 0, 2, 0, 1), (0x13, 0, 0, 0, 0, 0), (0xD, 0, 0, 0, 0, 0),
            (0xE, 0, 0, 0, 0, 0x20 + kind)]


def _vv2_job(kind: int) -> list[tuple]:
    """The Lost Children's mushroom (0x45BCA0) or collectible (0x45BF10) job, step by step."""
    mushroom = kind >= 0x30
    pick, award = (0x3E, 39 if kind == 0x30 else 40) if mushroom else (0x3F, 41)
    return [(0xF, 0, 0, 0, 0, 0x1A), (0xB, 0, 0, 1, 0, 1), (0x15, 0, 0, 0, 0, 0x16), (0x11, 0, 0, 0, 0, pick),
            (0xF, 0, 0, 0, 0, kind + 0x1E), (0x16, 0, 0, 0, 0, 0), (3, 0x424, 0x3DE, 0, 0, 100),
            (0x15, 0, 0, 0, 0, 0xC), (0xB, 0, 0, 2, 0, 0), (0x16, 0, 0, 0, 0, 0), (0x11, 0, 0, 0, 0, award),
            (0x10, 0, 0, 0, 0, 0)]


class Old:
    """A New Home or The Lost Children: the rendered executable, the companion (or not), a village, the item."""

    def __init__(self, test: unittest.TestCase, game: int, kind: int, *, companion: bool = True,
                 exe: bytes | None = None):
        self.game, self.kind = game, kind
        self.O = O = OLD[game]
        self.m = m = Machine(exe if exe is not None else exe_for(game), DLL)
        self.v = Village(m, f"vv{game}")
        self.calls: list[tuple] = []
        world = self.v.world

        def record(name, pop, nargs):
            def fn(p):
                self.calls.append((name, p.reg("ecx")) + tuple(p.arg(i) for i in range(nargs)))
                return 0, pop
            return fn

        def job(p):
            slot = p.arg(0)
            self.calls.append(("job", slot))
            steps = _vv1_job(kind) if game == 1 else _vv2_job(kind)
            q = self.record(slot) + O["queue"]
            m.write(q, bytes(24 * O["entries"]))
            for n, step in enumerate(steps):
                m.write(q + 24 * n, struct.pack("<6i", *step))
            m.put32(self.record(slot) + O["carried"], O["empty"])
            return 0, 4
        for _kind, (_site, routine) in O["sites"].items():
            m.stub(routine, job)
        start, start_pop = O["start"]
        m.stub(start, record("start", start_pop, 1))
        food, food_pop = O["food"]
        m.stub(food, record("food", food_pop, 1))
        tip, tip_pop = O["tip"]
        m.stub(tip, record("tip", tip_pop, 2))
        if game == 1:
            self.draw = m.alloc(0x100)
            m.put32(self.v.array + 0x3E024, self.draw)
            m.stub(0x416380, record("map", 0, 0))
            m.write(world + 0xACA4, struct.pack("<iiii", MUSHROOM_AT[0], MUSHROOM_AT[1], 5000, kind))
        else:
            self.item = m.alloc(0x40)
            self.map = m.alloc(0x40)
            m.write(self.item, b"\1")
            m.write(self.item + 4, struct.pack("<ii", *MUSHROOM_AT))
            m.write(self.item + 0x24, struct.pack("<iiII", 900, kind, world, self.map))
            m.put32(self.v.array + 0xE574F4, self.item)
            m.stub(0x418660, record("map", 0, 0))
            m.stub(0x426290, record("tech", 4, 1))
            m.stub(0x426120, lambda p: (0, 4))
        if companion:
            m.export("VvfpStartup", game, 0)
            test.assertEqual(m.export("VvfpAllChildrenCollectInstalled"), 1)

    def record(self, i: int) -> int:
        return self.v.record(i)

    def kid(self, i: int, years: float = 6, **kw) -> int:
        O = self.O
        r = self.v.put(i, sex="m" if i % 2 else "f", years=years, name=f"Kid{i}")
        self.m.put32(r + O["carried"], kw.get("carrying", O["empty"]))
        if kw.get("baby"):
            self.m.put32(r + O["baby"], 1)
        return r

    def queue(self, i: int) -> list[tuple]:
        q = self.record(i) + self.O["queue"]
        out = []
        for n in range(self.O["entries"]):
            e = struct.unpack("<6i", self.m.read(q + 24 * n, 24))
            if e[0]:
                out.append(e)
        return out

    def drop(self, slot: int, what: str = "mushroom") -> None:
        m, O = self.m, self.O
        site, _routine = O["sites"][what]
        if O["held"] is not None:
            m.write(self.record(slot) + O["held"], b"\1")            # still in the hand during the job (VV1)
        esp = STACK_TOP - 0x3000 - 4
        m.put32(esp, slot)
        m.set_reg("ecx", self.v.array)
        m.set_reg("esp", esp)
        m.run(site, site + 5)
        assert m.reg("esp") == esp + 4
        if O["held"] is not None:
            m.write(self.record(slot) + O["held"], b"\0")

    def found(self) -> int:
        return self.m.u32(self.v.world + self.O["found"])

    def take(self) -> list[tuple]:
        out, self.calls = self.calls, []
        return out


def _has_pick(game: int, queue: list[tuple]) -> bool:
    if game == 1:
        return any(e[0] == 0xE and e[5] == 42 for e in queue)
    return any(e[0] == 0x11 and e[5] in (0x3E, 0x3F) for e in queue)


def _has_award(game: int, queue: list[tuple]) -> bool:
    if game == 1:
        return any(e[0] == 0xE and e[5] in (0x20, 0x21, 0x22) for e in queue)
    return any(e[0] == 0x11 and e[5] in (39, 40, 41) for e in queue)


def _has_pick_or_award(game: int, queue: list[tuple]) -> bool:
    return _has_pick(game, queue) or _has_award(game, queue)


@unittest.skipUnless(HAVE_EMULATOR, "pefile/unicorn not installed")
class FirstGames(unittest.TestCase):
    def setUp(self) -> None:
        if not DLL.is_file():
            self.skipTest("companion not built")
        for game in OLD:
            if not stock_path(game).is_file():
                self.skipTest("stock executables not present")

    CASES = ((1, 0, "mushroom", 8), (1, 1, "mushroom", 45), (2, 0x30, "mushroom", 6), (2, 0x31, "mushroom", 35),
             (2, 5, "collectible", None))

    def test_every_child_is_credited_once_and_the_others_run_over(self) -> None:
        for game, kind, what, food in self.CASES:
            for n in (1, 2, 8):
                with self.subTest(game=game, kind=kind, n=n):
                    lab = Old(self, game, kind)
                    for i in range(n):
                        lab.kid(i)
                    found = lab.found()
                    lab.drop(0, what)
                    calls = lab.take()
                    self.assertEqual([c[1] for c in _named(calls, "job")], list(range(n)))
                    if food is not None:
                        self.assertEqual([c[2] for c in _named(calls, "food")], [food] * n)
                        self.assertEqual(lab.found() - found, n, "Mushrooms Found")
                    else:
                        world = lab.v.world
                        self.assertEqual(lab.m.read(world + kind + 0x1E + 0x2E702, 1), b"\1", "the piece is found")
                        self.assertEqual([c[2] for c in _named(calls, "tech")], [250] * (n - 1),
                                         "every later one a repeat, paid in tech points")
                    self.assertTrue(_has_pick(game, lab.queue(0)), "the dropped child still picks the item")
                    self.assertFalse(_has_award(game, lab.queue(0)), "its delivery pays nothing more")
                    for i in range(1, n):
                        self.assertFalse(_has_pick_or_award(game, lab.queue(i)), "a run: no pick, no award")
                    for i in range(n):
                        self.assertEqual(lab.m.u32(lab.record(i) + lab.O["carried"]), lab.O["empty"],
                                         "the carried field is the job's own after the award")
                    for i in range(1, n):
                        head = lab.queue(i)[0]
                        tx, ty = (MUSHROOM_AT[0] + 25, MUSHROOM_AT[1] + 30) if game == 1 else \
                            (MUSHROOM_AT[0] + 20, MUSHROOM_AT[1] + 10)
                        self.assertEqual(head[0], 3, "a walk in front")
                        self.assertLessEqual(abs(head[1] - tx), 12)
                        self.assertLessEqual(abs(head[2] - ty), 5)
                        self.assertEqual(head[5], 100)
                    self.assertEqual([c[2] for c in _named(calls, "start")], list(range(1, n)))
                    self.assertEqual(_named(calls, "map"), [], "the item stays until the dropped child picks it")
                    if game == 1:
                        self.assertEqual(lab.m.u32(lab.v.world + 0xACAC), 5000)
                    else:
                        self.assertEqual(lab.m.read(lab.item, 1), b"\1")

    def test_another_drop_on_the_item_pays_nothing_more_and_the_next_item_pays_again(self) -> None:
        for game, kind, what, food in self.CASES:
            with self.subTest(game=game, kind=kind):
                lab = Old(self, game, kind)
                for i in range(3):
                    lab.kid(i)
                lab.drop(0, what)
                lab.take()
                # Child 1 (credited) is dropped on the same item: the game's own job, its award out.
                lab.drop(1, what)
                calls = lab.take()
                self.assertEqual([c[1] for c in _named(calls, "job")], [1])
                self.assertEqual(_named(calls, "food") + _named(calls, "tech") + _named(calls, "walk"), [])
                self.assertTrue(_has_pick(game, lab.queue(1)))
                self.assertFalse(_has_award(game, lab.queue(1)))
                # A child that was not there at the first drop is the game's own, award and all.
                lab.kid(3)
                lab.drop(3, what)
                calls = lab.take()
                self.assertEqual([c[1] for c in _named(calls, "job")], [3])
                self.assertEqual(_named(calls, "food") + _named(calls, "tech"), [])
                self.assertTrue(_has_pick(game, lab.queue(3)) and _has_award(game, lab.queue(3)))
                # The next item (a new end time): every child is credited again.
                if game == 1:
                    lab.m.put32(lab.v.world + 0xACAC, 6000)
                else:
                    lab.m.put32(lab.item + 0x24, 1900)
                lab.drop(0, what)
                calls = lab.take()
                self.assertEqual(len(_named(calls, "job")), 4)
                if food is not None:
                    self.assertEqual([c[2] for c in _named(calls, "food")], [food] * 4)

    def test_a_new_home_the_dropped_childs_own_pick_takes_the_mushroom(self) -> None:
        for kind in (0, 1):
            with self.subTest(kind=kind):
                lab = Old(self, 1, kind)
                for i in range(3):
                    lab.kid(i)
                lab.drop(0)
                lab.take()
                self.assertEqual(lab.m.u32(lab.v.world + 0xACAC), 5000)
                lab.m.call(OLD[1]["dispatch"], [0, 42], ecx=lab.v.array)     # its pick step's callback
                self.assertEqual(lab.m.u32(lab.v.world + 0xACAC), 1, "taken when the child picks it")
                self.assertEqual(len(_named(lab.take(), "map")), 1)

    def _new_home_with_stay_collected(self, kind: int) -> Old:
        """A New Home with both companions loaded and started, in the game's order, and the golden mushroom's row."""
        rows = [ROW.format(1), "vv1_collectibles_stay_collected", "vv1_super_secret_golden_mushroom"]
        lab = Old(self, 1, kind, companion=False, exe=render(1, with_requirements(1, rows), "stock"))
        stay = load_beside(lab.m, STAY_DLL)
        lab.m.call(stay["VvfpStartup"], [1, 0])
        self.assertEqual(lab.m.call(stay["VvfpCollectiblesStayCollectedInstalled"]), 1)
        lab.m.export("VvfpStartup", 1, 0)
        self.assertEqual(lab.m.export("VvfpAllChildrenCollectInstalled"), 1)
        return lab

    def _pick(self, lab: Old, slot: int) -> list[int]:
        """The child's own pick step runs; the food it pays."""
        lab.m.call(OLD[1]["dispatch"], [slot, 42], ecx=lab.v.array)
        return [c[2] for c in _named(lab.take(), "food")]

    @unittest.skipUnless(STAY_DLL.is_file(), "companion not built")
    def test_a_new_home_with_stay_collected_running_pays_each_child_once(self) -> None:
        """Issue #1058: with both rows the drop paid the child, and its own pick paid it again."""
        for kind, food in ((0, 8), (1, 45), (2, 100)):
            with self.subTest(kind=kind):
                lab = self._new_home_with_stay_collected(kind)
                for i in range(3):
                    lab.kid(i)
                found = lab.found()
                lab.drop(0)
                self.assertEqual([c[2] for c in _named(lab.take(), "food")], [food] * 3)
                self.assertFalse(_has_award(1, lab.queue(0)))
                self.assertEqual(self._pick(lab, 0), [], "paid at the drop, so its pick pays nothing")
                self.assertEqual(lab.m.u32(lab.v.world + 0xACAC), 1, "the pick still takes the mushroom")
                self.assertEqual(lab.found() - found, 3, "Mushrooms Found")

    @unittest.skipUnless(STAY_DLL.is_file(), "companion not built")
    def test_a_new_home_with_stay_collected_the_events_own_trip_is_paid(self) -> None:
        """The game's own job, called as "Picking a mushroom" calls it, after a paid trip cut short."""
        lab = self._new_home_with_stay_collected(1)
        lab.kid(0)
        lab.drop(0)
        lab.take()
        x, y = struct.unpack("<ii", lab.m.read(lab.v.world + 0xACA4, 8))
        lab.m.write(lab.v.world + 0xACA4, struct.pack("<iiii", x, y, 9000, 1))
        del lab.m.stubs[0x444500]                                    # the game's own code from here
        text = lab.m.alloc(0x20)
        lab.m.stub(0x433970, lambda p: (text, 4))                    # the action's text
        lab.m.stub(0x402F10, lambda p: (0, 0))                       # the random number in the walk back
        lab.m.call(0x444500, [0], ecx=lab.v.array)
        self.assertEqual([c[0] for c in lab.take()], ["start"], "the job itself pays nothing")
        self.assertTrue(_has_pick(1, lab.queue(0)))
        self.assertFalse(_has_award(1, lab.queue(0)))
        self.assertEqual(self._pick(lab, 0), [45])

    @unittest.skipUnless(STAY_DLL.is_file(), "companion not built")
    def test_a_new_home_with_stay_collected_an_unpaid_child_is_still_paid_at_its_pick(self) -> None:
        lab = self._new_home_with_stay_collected(1)
        for i in range(2):
            lab.kid(i)
        lab.drop(0)
        lab.take()
        lab.kid(2)                                                   # it could not pick at the first drop
        lab.drop(2)
        self.assertEqual(_named(lab.take(), "food"), [])
        self.assertEqual(self._pick(lab, 2), [45], "paid once, at its own pick")
        self.assertEqual(self._pick(lab, 0), [], "the first child stays paid once")
        lab.m.write(lab.v.world + 0xACA4, struct.pack("<iiii", 300, 900, 7000, 0))   # the next mushroom
        self.assertEqual(self._pick(lab, 0), [8], "another mushroom, not from a drop: the row's own payment")

    def test_a_new_home_the_golden_mushroom_pays_its_own_award_once(self) -> None:
        rows = [ROW.format(1), "vv1_super_secret_golden_mushroom"]
        lab = Old(self, 1, 2, exe=render(1, with_requirements(1, rows), "stock"))
        for i in range(3):
            lab.kid(i)
        lab.drop(0)
        self.assertEqual([c[2] for c in _named(lab.take(), "food")], [100] * 3)
        self.assertTrue(_has_pick(1, lab.queue(0)))
        self.assertFalse(_has_award(1, lab.queue(0)), "its delivery pays nothing more")

    # Rows that put a jump at the job-step dispatcher's entry: credit goes through them.
    DISPATCHER_ROWS = {1: ["vv1_school_lessons_grant_skill"],
                       2: ["vv2_teaching_children_grants_skill", "vv2_hospital_recovery_heals"]}

    def test_with_the_other_item_rows_and_the_dispatcher_rows(self) -> None:
        if not _rows_exist():
            self.skipTest("rows not present")
        for game, kind, what, food in self.CASES:
            with self.subTest(game=game, kind=kind):
                rows = _with_item_rows(game) + self.DISPATCHER_ROWS[game]
                exe = render(game, with_requirements(game, rows), "stock")
                self.assertEqual(exe[OLD[game]["dispatch"] - 0x400000], 0xE9, "the dispatcher's entry jump is there")
                lab = Old(self, game, kind, exe=exe)
                for i in range(3):
                    lab.kid(i)
                lab.drop(0, what)
                calls = lab.take()
                self.assertEqual([c[1] for c in _named(calls, "job")], [0, 1, 2])
                if food is not None:
                    self.assertEqual([c[2] for c in _named(calls, "food")], [food] * 3)
                self.assertEqual(_named(calls, "map"), [], "the item stays until the dropped child picks it")

    def test_who_is_credited(self) -> None:
        for game, kind, what, food in self.CASES[:1] + self.CASES[2:3]:
            with self.subTest(game=game):
                lab = Old(self, game, kind)
                for i in range(3):
                    lab.kid(i)
                lab.kid(3, years=30)                                 # an adult
                lab.kid(4, baby=True)                                # holding a baby
                lab.kid(5, carrying=lab.O["empty"] + 1)              # carrying something
                lab.drop(0, what)
                calls = lab.take()
                self.assertEqual(len(_named(calls, "food")), 4, "three children and the one carrying")
                self.assertEqual([c[1] for c in _named(calls, "job")], [0, 1, 2], "the one carrying keeps its job")

    def test_no_item_up_is_the_games_own(self) -> None:
        for game, kind, what, food in self.CASES[:1] + self.CASES[2:3]:
            with self.subTest(game=game):
                lab = Old(self, game, kind)
                for i in range(3):
                    lab.kid(i)
                if game == 1:
                    lab.m.put32(lab.v.world + 0xACAC, 1)             # taken; the update has not cleared it yet
                else:
                    lab.m.write(lab.item, b"\0")
                lab.drop(0, what)
                calls = lab.take()
                self.assertEqual([c[1] for c in _named(calls, "job")], [0])
                self.assertEqual(_named(calls, "food") + _named(calls, "map"), [])
                self.assertTrue(_has_pick_or_award(game, lab.queue(0)), "the stock job, untouched")

    def test_without_the_companion_the_drop_is_the_stock_one(self) -> None:
        for game, kind, what, food in self.CASES[:1] + self.CASES[2:3]:
            with self.subTest(game=game):
                lab = Old(self, game, kind, companion=False)
                for i in range(3):
                    lab.kid(i)
                lab.drop(0, what)
                calls = lab.take()
                self.assertEqual([c[1] for c in _named(calls, "job")], [0])
                self.assertEqual(_named(calls, "food") + _named(calls, "map"), [])
                self.assertTrue(_has_pick_or_award(game, lab.queue(0)))

    def test_a_changed_byte_installs_nothing(self) -> None:
        for game in OLD:
            with self.subTest(game=game):
                exe = bytearray(exe_for(game))
                site = next(iter(OLD[game]["sites"].values()))[0] - 0x400000
                exe[site + 1] ^= 0x01
                lab = Old(self, game, 0x30 if game == 2 else 0, companion=False, exe=bytes(exe))
                lab.m.export("VvfpStartup", game, 0)
                self.assertEqual(lab.m.export("VvfpAllChildrenCollectInstalled"), 0)

    def test_a_changed_routine_byte_installs_nothing(self) -> None:
        for game in OLD:
            for at in (0, 6):
                with self.subTest(game=game, at=at):
                    exe = bytearray(exe_for(game))
                    exe[OLD[game]["dispatch"] - 0x400000 + at] ^= 0x01
                    lab = Old(self, game, 0x30 if game == 2 else 0, companion=False, exe=bytes(exe))
                    lab.m.export("VvfpStartup", game, 0)
                    self.assertEqual(lab.m.export("VvfpAllChildrenCollectInstalled"), 0)



# ---- A New Home's two companions together, without the game --------------------------------------------------------
def _stand_in_game(pieces: list[tuple[int, bytes]]) -> bytes:
    """A small 32-bit program at the game's base holding only `pieces` (address, bytes): the stock bytes the two
    companions check and write.  No game file is needed, so this runs in CI."""
    base, size = 0x400000, 0x60000
    code = bytearray(size)
    for va, data in pieces:
        code[va - base - 0x1000:va - base - 0x1000 + len(data)] = data
    header = bytearray(0x200)
    header[0:2] = b"MZ"
    struct.pack_into("<I", header, 0x3C, 0x40)
    struct.pack_into("<4sHHIIIHH", header, 0x40, b"PE\0\0", 0x14C, 1, 0, 0, 0, 0xE0, 0x102)
    struct.pack_into("<HBBIIIIIIIII", header, 0x58, 0x10B, 14, 0, size, 0, 0, 0x1000, 0x1000, 0x1000, base, 0x1000,
                     0x200)
    struct.pack_into("<HHHHHHIIIIHH", header, 0x58 + 40, 6, 0, 0, 0, 6, 0, 0, size + 0x1000, 0x200, 0, 2, 0)
    struct.pack_into("<IIIIII", header, 0x58 + 72, 0x100000, 0x1000, 0x100000, 0x1000, 0, 16)
    struct.pack_into("<8sIIIIIIHHI", header, 0x58 + 0xE0, b".text", size, 0x1000, size, 0x200, 0, 0, 0, 0, 0xE0000020)
    return bytes(header) + bytes(code)


@unittest.skipUnless(HAVE_EMULATOR and DLL.is_file() and STAY_DLL.is_file(), "emulator or companions missing")
class NewHomeCompanionsTogether(unittest.TestCase):
    """Issue #1058, on the companions' real code; the game's routines they call are stood in for."""

    def setUp(self) -> None:
        import re
        text = (ROOT / "native" / "vvfp_all_children_collect" / "pins.inc").read_text(encoding="utf-8")
        table = text[text.index("AC_PINS_1"):]
        table = table[:table.index("};")]
        pins = [(int(va, 16), bytes(int(b, 16) for b in re.findall(r"0x([0-9A-Fa-f]{1,2})\b", row)))
                for va, row in re.findall(r"\{\s*0x([0-9A-Fa-f]+)u?\s*,\s*\{([^}]*)\}", table)]
        self.assertTrue(pins)
        self.m = m = Machine(_stand_in_game(pins + [
            (0x43A24B, bytes.fromhex("8B8610E00300C780ACAC0000010000008B8E24E00300E81AC1FDFF5F5D5B5EC20800")),
            (0x444670, bytes.fromhex("E87B53FFFF")),
            (0x4251CC, b"\xE8" + struct.pack("<i", 0x444500 - 0x4251D1))]), DLL)
        self.villagers, self.world = m.alloc(0x40000), m.alloc(0x10000)
        m.put32(self.villagers + 0x3E010, self.world)
        self.paid: list[tuple[int, int]] = []

        def award(p):
            self.paid.append((p.arg(0), p.arg(1)))
            return 0, 8

        def job(p):
            q = self.villagers + p.arg(0) * 0x3D8 + 0x44
            m.write(q, bytes(24 * 29))
            for n, step in enumerate(_vv1_job(m.u32(self.world + 0xACB0))):
                m.write(q + 24 * n, struct.pack("<6i", *step))
            return 0, 4
        m.stub(0x43A230, award)
        m.stub(0x444500, job)
        m.stub(0x4399F0, lambda p: (0, 0x1C))
        m.stub(0x43DEF0, lambda p: (0, 4))
        stay = load_beside(m, STAY_DLL)
        m.call(stay["VvfpStartup"], [1, 0])
        self.assertEqual(m.call(stay["VvfpCollectiblesStayCollectedInstalled"]), 1)

    def start_all_children(self) -> None:
        self.m.export("VvfpStartup", 1, 0)
        self.assertEqual(self.m.export("VvfpAllChildrenCollectInstalled"), 1)

    def mushroom(self, kind: int, x: int = 700, y: int = 200, when: int = 5000) -> None:
        self.m.write(self.world + 0xACA4, struct.pack("<iiii", x, y, when, kind))

    def kid(self, i: int) -> None:
        r = self.villagers + i * 0x3D8
        self.m.write(r + 0x28, b"\1")
        self.m.put32(r + 0x344, 100)
        self.m.put32(r + 0x348, 100)
        self.m.put32(r + 0x3C, 0x13)

    def drop(self, slot: int) -> list[tuple[int, int]]:
        esp = STACK_TOP - 0x3004
        self.m.put32(esp, slot)
        self.m.set_reg("ecx", self.villagers)
        self.m.set_reg("esp", esp)
        self.m.run(0x4251CC, 0x4251D1)
        self.assertEqual(self.m.reg("esp"), esp + 4)
        return self.take()

    def pick(self, slot: int) -> list[tuple[int, int]]:
        """The pick step's end: the mushroom marked taken, then the dispatcher's own way out (0x43A266)."""
        self.m.put32(self.world + 0xACAC, 1)
        esp, back = STACK_TOP - 0x3100, 0x450000
        self.m.write(esp, struct.pack("<7I", 0x11, 0x22, 0x33, 0x44, back, slot, 42))
        self.m.set_reg("esi", self.villagers)
        self.m.set_reg("esp", esp)
        self.m.run(0x43A266, back)
        self.assertEqual(self.m.reg("esp"), esp + 28, "the stack as the stock way out leaves it")
        self.assertEqual([self.m.reg(r) for r in ("edi", "ebp", "ebx", "esi")], [0x11, 0x22, 0x33, 0x44])
        return self.take()

    def take(self) -> list[tuple[int, int]]:
        out, self.paid = self.paid, []
        return out

    def test_each_child_is_paid_once_with_the_mushrooms_own_award(self) -> None:
        self.start_all_children()
        for kind in (0, 1, 2):
            with self.subTest(kind=kind):
                self.mushroom(kind, when=5000 + kind)
                for i in range(3):
                    self.kid(i)
                self.assertEqual(self.drop(0), [(i, 0x20 + kind) for i in range(3)])
                q = [struct.unpack("<6i", self.m.read(self.villagers + 0x44 + 24 * n, 24)) for n in range(29)]
                self.assertTrue(_has_pick(1, q))
                self.assertFalse(_has_award(1, q), "the delivery pays nothing more")
                self.assertEqual(self.pick(0), [], "nor does the pick")

    def test_a_child_not_paid_at_the_drop_and_another_mushroom_are_paid_at_the_pick(self) -> None:
        self.start_all_children()
        self.mushroom(1)
        self.kid(0)
        self.drop(0)
        self.kid(2)
        self.assertEqual(self.drop(2), [])
        self.assertEqual(self.pick(2), [(2, 0x21)])
        self.assertEqual(self.pick(0), [])
        self.mushroom(0, 300, 900, 7000)
        self.assertEqual(self.pick(0), [(0, 0x20)])

    def test_a_pick_no_drop_sent_the_child_on_is_paid(self) -> None:
        """A Custom Island Event's "Picking a mushroom" runs the job itself: an old credit never holds its pay back."""
        self.start_all_children()
        self.mushroom(1)
        self.kid(0)
        self.assertEqual(self.drop(0), [(0, 0x21)])
        self.assertEqual(self.drop(0), [], "dropped again on the same mushroom")
        self.assertEqual(self.pick(0), [])
        self.mushroom(1, when=9000)                                  # the same kind at the same place, later
        self.assertEqual(self.pick(0), [(0, 0x21)])

    def new_trip(self, slot: int) -> None:
        """The job's end-of-trip call (0x444670), which every trip's job runs, with its seven arguments."""
        esp = STACK_TOP - 0x3200
        self.m.write(esp, struct.pack("<7I", slot, 0xE, 0, 0, 0, 0, 0x21))
        self.m.set_reg("ecx", self.villagers)
        self.m.set_reg("esp", esp)
        self.m.run(0x444670, 0x444675)
        self.assertEqual(self.m.reg("esp"), esp + 28, "its arguments dropped")

    def test_a_trip_cut_short_leaves_no_mark_for_a_later_one(self) -> None:
        """Codex on #1059: a child paid at its drop and taken off before its pick, then sent by the event to a later
        mushroom of the same kind at the same place, is paid for that one."""
        self.start_all_children()
        self.mushroom(1)
        self.kid(0)
        self.assertEqual(self.drop(0), [(0, 0x21)])
        self.mushroom(1, when=9000)
        self.new_trip(0)
        self.assertEqual(self.pick(0), [(0, 0x21)])

    def test_without_all_children_collect_the_pick_pays_as_before(self) -> None:
        for loaded in (True, False):                                 # loaded but not started, and not there at all
            with self.subTest(loaded=loaded):
                if not loaded:
                    self.m.api_handlers["GetModuleHandleA"] = lambda p: (0, 4)
                self.mushroom(1)
                self.assertEqual(self.pick(0), [(0, 0x21)])


if __name__ == "__main__":
    unittest.main()
