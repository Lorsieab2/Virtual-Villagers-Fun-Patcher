"""New Believers' "Polish the Tribute Statue" (the owner, 2026-12-07: "once the tribute statue is finished people with
building skill can polish the statue for practice").

EMULATED, on the executable the patcher renders for the row, in each of the three public modes and with 256 Villagers
(Experimental):

* "VVFP Statue Polishing.dll" is started as VVFP More Companions.dll starts it (VvfpStartup(5, ...));
* the job dispatcher 0x46C540's Building case runs from its pick (0x46CAE2) to its end, in the dispatcher's own frame
  (the option list at [esp+0x58], edi the count, ebx 0, ebp 1, the saved registers and the return above), through the
  game's own option starts (the jump table 0x46CE2C) and epilogues; stood in for: the game's rand 0x403660 (recorded,
  answering the index the test chooses), the puzzle test 0x43AE80, the preference test 0x464F90 and the behavior
  setter 0x465580 (recorded).
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_fun_patcher as patcher  # noqa: E402

try:
    from story_emulator import RETURN
    from test_companion_installs_all_or_none import HAVE_EMULATOR, Machine, render, stock_path, with_requirements
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

ROW = "vv5_polish_finished_statue"
NAME = "Polish the Tribute Statue"
DLL_NAME = "VVFP Statue Polishing.dll"
DLL = ROOT / "assets" / "statue_polishing" / DLL_NAME
FEATURE = ROOT / "data" / f"{ROW}_feature.json"
MODES = ("stock", "collection_progression", "immediate_fixed")

SITES = {0x46CAE2: bytes.fromhex("57E8786BF9FF"),
         0x46CAF2: bytes.fromhex("83F80B0F87FC020000"),
         0x46CDF7: bytes.fromhex("5F5B5E32C0")}
PICK = 0x46CAE2
RECORD, FACTION, AGE, DISLIKES = 0x1B88, 0x1CEC, 0x1B8C, 0x1F68
POLISHING, ROCKS, WOOD = 0x9D, 0x0F, 0x1E
BUILDING = 4   # the dispatcher's skill argument [esp+0xA8] for the Building case


class Dispatcher(Machine):
    """The rendered game and the companion; the Building case's pick in the dispatcher's own frame."""

    def __init__(self, exe: bytes):
        super().__init__(exe, DLL)
        self.villager = self.alloc(0x1C00)
        self.record = self.alloc(0x2000)
        self.put32(self.villager + RECORD, self.record)
        self.solved = True
        self.dislikes: set[int] = set()
        self.pick = 0
        self.rands: list[int] = []
        self.set: list[tuple[int, int, int]] = []
        self.stub(0x403660, lambda p: (self.rands.append(p.arg(0)), (min(self.pick, p.arg(0) - 1), 0))[1])
        self.stub(0x43AE80, lambda p: (int(self.solved and p.arg(0) == 14), 4))
        self.stub(0x464F90, lambda p: (int(p.reg("ecx") == self.record + DISLIKES and p.arg(0) in self.dislikes), 4))
        self.stub(0x465580, lambda p: (self.set.append((p.reg("ecx"), p.arg(0), p.read(p.arg(1), 1)[0])), (0, 8))[1])

    def villager_is(self, *, age: int = 400, heathen: bool = False) -> None:
        self.put32(self.record + AGE, age)
        self.write(self.record + FACTION, b"\x01" if heathen else b"\0")

    def building(self, options: list[int], pick: int = 0) -> tuple[int, list[int]]:
        """The case's list, then its pick (rand answering `pick`): (al, the list as the pick saw it)."""
        self.pick, self.rands, self.set = pick, [], []
        esp = self.stack_frame()
        for i in range(15):
            self.put32(esp + 0x58 + 4 * i, options[i] if i < len(options) else 0)
        self.put32(esp + 0xA4, RETURN)
        self.put32(esp + 0xA8, BUILDING)
        self.set_reg("esp", esp)
        for name, value in (("esi", self.villager), ("edi", len(options)), ("ebx", 0), ("ebp", 1)):
            self.set_reg(name, value)
        self.run(PICK, RETURN)
        seen = [self.u32(esp + 0x58 + 4 * i) for i in range(15)]
        return self.reg("eax") & 0xFF, seen[:self.rands[0]] if self.rands else seen[:len(options)]

    def stack_frame(self) -> int:
        if not hasattr(self, "_frame"):
            self._frame = self.alloc(0x2000) + 0x1000
        return self._frame


def _skip() -> str | None:
    if not HAVE_EMULATOR:
        return "unicorn/pefile not installed"
    if not stock_path(5).is_file():
        return "stock executable not present (inputs/)"
    if not DLL.is_file():
        return f"{DLL} missing"
    return None


class TheRow(unittest.TestCase):
    def test_the_row(self):
        row = json.loads(FEATURE.read_text(encoding="utf-8"))
        self.assertEqual((row["id"], row["name"], row["game_id"]), (ROW, NAME, "vv5"))
        self.assertEqual((row["dependencies"], row["patches"]), ([], []))
        self.assertIn("Once the Tribute Statue is finished, villagers practicing Building may go and polish it",
                      row["description"])
        for bold in ("**Only once the statue is finished, and only for villagers old enough to practice Building**",
                     "**With \"Heathen Tribe Expansion and Evolution\" on, Heathens who practice Building visit the "
                     "finished statue too**",
                     "**Needs no other patch; works the same with every other patch and in every population mode.**",
                     "**Not yet seen in a running game**"):
            self.assertIn(bold, row["description"])
        self.assertEqual([c["destination"] for c in row["companion_files"]], [DLL_NAME])
        self.assertEqual([(int(d["va"], 16), bytes.fromhex(d["stock_bytes"])) for d in row["runtime_detours"]],
                         list(SITES.items()))
        self.assertIn(ROW, {p.id for p in patcher.load_public_fun_patches()})
        # bit 28 of the append-only third word
        self.assertEqual(patcher.STARTUP_LOADER_COMPANIONS_3.index(DLL_NAME), 28)
        header = (ROOT / "native" / "shared" / "startup_companions_3.h").read_text(encoding="utf-8")
        self.assertIn(f'"{DLL_NAME}"', header)

    def test_defaults(self):
        """On in Default Patches and in Owner's Defaults (the owner's own request)."""
        from vv_fun_patcher_gui import default_fun_patch_selection, owners_default_fun_patch_selection
        self.assertEqual((default_fun_patch_selection(ROW), owners_default_fun_patch_selection(ROW)), (True, True))

    def test_registered_bundled_documented(self):
        release = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        guide = json.loads((ROOT / "data" / "how_to_use.json").read_text(encoding="utf-8"))
        how = (ROOT / "How to Use.txt").read_text(encoding="utf-8")
        log = (ROOT / "docs" / "transparency-log.md").read_text(encoding="utf-8")
        row = json.loads(FEATURE.read_text(encoding="utf-8"))
        for path in (f"assets/statue_polishing/{DLL_NAME}", f"data/{ROW}_feature.json"):
            self.assertIn(f'"{path}"', release)
        self.assertIn(f"- Patch ID: `{ROW}`", readme)
        self.assertIn(row["description"], readme)
        whats_new = readme.split("## What's new in v1.35.103")[1].split("\n## ")[0]
        self.assertIn(f"- **{NAME}** (New Believers, new;", whats_new)
        self.assertEqual(len([e for e in guide["patches"] if ROW in e.get("ids", [])]), 1)
        self.assertIn(NAME.upper() + " (NEW BELIEVERS)", how)
        self.assertIn(f"#### {NAME} (`{ROW}`)", log)

    def test_the_dll_exports_imports_and_shows_no_text(self):
        try:
            import pefile
        except ImportError:
            self.skipTest("pefile is not installed")
        pe = pefile.PE(str(DLL))
        names = sorted(e.name.decode() for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name)
        self.assertEqual(names, ["VvfpStartup", "VvfpStatuePolishingCount", "VvfpStatuePolishingInstalled"])
        imports = {i.name.decode() for e in pe.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name}
        self.assertEqual(imports & {"LoadLibraryA", "LoadLibraryW", "OutputDebugStringA", "OutputDebugStringW",
                                    "MessageBoxA", "MessageBoxW", "CreateFileA", "DeleteFileW",
                                    "MoveFileW", "RegSetValueExW", "Sleep", "CreateThread"}, set())
        source = (ROOT / "native" / "vvfp_statue_polishing" / "vvfp_statue_polishing.c").read_text(encoding="utf-8")
        self.assertNotIn("OutputDebugString", source)

    def test_the_stock_sites(self):
        if not stock_path(5).is_file():
            self.skipTest("stock executable not present (inputs/)")
        exe = stock_path(5).read_bytes()
        at = lambda va, n: exe[va - 0x400000:va - 0x400000 + n]  # noqa: E731 -- .text is mapped 1:1 in this exe
        for va, stock in SITES.items():
            self.assertEqual(at(va, len(stock)), stock, hex(va))
        # cmp edi, ebx / je 0x46CDF7 before; mov eax, [esp+eax*4+0x5C] / add eax, -1 / add esp, 4 / ... / jmp table.
        self.assertEqual(at(0x46CADA, 8), bytes.fromhex("3BFB0F8415030000"))
        self.assertEqual(at(0x46CAE8, 10), bytes.fromhex("8B44845C83C0FF83C404"))
        self.assertEqual(at(0x46CAFB, 7), bytes.fromhex("FF24852CCE4600"))
        # option 6's start, which option 13's copies: lea edx, [esp+0x1D] / push edx / mov [esp+0x21], bl / push 0x87.
        self.assertEqual(at(0x46CBC2, 14), bytes.fromhex("8D54241D52885C24216887000000"))
        # the drop's own polishing: push 0x9D (0x4796EB) after the statue's solved test 0x43AE80(14).
        self.assertEqual(at(0x4796D2, 2), bytes.fromhex("6A0E"))
        self.assertEqual(at(0x4796EB, 5), bytes.fromhex("689D000000"))


@unittest.skipIf(_skip(), _skip() or "")
class Polishing(unittest.TestCase):
    maxDiff = None

    def dispatcher(self, mode="collection_progression", *, big=False, start=True, rows=None) -> Dispatcher:
        rows = [ROW] + (["vv5_population_256"] if big else []) if rows is None else rows
        v = Dispatcher(render(5, with_requirements(5, rows), mode))
        if start:
            v.export("VvfpStartup", 5, 0)
            self.assertEqual(v.export("VvfpStatuePolishingInstalled"), 1)
        v.villager_is()
        return v

    def test_a_finished_statue_adds_polishing_as_one_more_choice(self):
        cases = [(mode, False) for mode in MODES] + [("immediate_fixed", True)]
        for mode, big in cases:
            with self.subTest(mode=mode, big=big):
                v = self.dispatcher(mode, big=big)
                al, seen = v.building([1, 7], pick=2)
                self.assertEqual(v.rands, [3], "the game's rand, once, over one more option")
                self.assertEqual(seen, [1, 7, 13])
                self.assertEqual(al, 1)
                self.assertEqual(v.set, [(v.record, POLISHING, 0)])
                self.assertEqual(v.export("VvfpStatuePolishingCount", 1), 1)

    def test_the_other_choices_are_the_stock_ones(self):
        v = self.dispatcher()
        al, seen = v.building([1, 12], pick=0)
        self.assertEqual((al, seen, v.set), (1, [1, 12, 13], [(v.record, 0x10, 0)]))
        al, seen = v.building([1, 12], pick=1)
        self.assertEqual((al, v.set), (1, [(v.record, 0xE8, 0)]))
        self.assertEqual(v.export("VvfpStatuePolishingCount", 1), 0)

    def test_only_once_the_statue_is_finished(self):
        v = self.dispatcher()
        v.solved = False
        al, seen = v.building([1, 2], pick=1)
        self.assertEqual((v.rands, seen), ([2], [1, 2]))
        self.assertEqual(v.set, [(v.record, 0x10, 1)], "option 2: the stock start, its parameter 1")

    def test_never_a_child_or_a_heathen(self):
        for age, heathen in ((279, False), (0, False), (400, True)):
            with self.subTest(age=age, heathen=heathen):
                v = self.dispatcher()
                v.villager_is(age=age, heathen=heathen)
                v.building([1], pick=0)
                self.assertEqual(v.rands, [1])
        v = self.dispatcher()
        v.villager_is(age=280)
        v.building([1], pick=0)
        self.assertEqual(v.rands, [2], "280: the believers' first adult age")

    def test_a_full_list_gets_nothing_more(self):
        v = self.dispatcher()
        v.building([1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 1, 2, 3, 4], pick=0)
        self.assertEqual(v.rands, [15])
        v.building([1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 1, 2, 3, 4, 6], pick=0)
        self.assertEqual(v.rands, [15], "15 options: no room")

    @staticmethod
    def empty(v: Dispatcher, skill: int = BUILDING) -> int:
        """An empty Building list from the stock test 0x46CADA (je 0x46CDF7): al at the dispatcher's return."""
        v.pick, v.rands, v.set = 0, [], []
        esp = v.stack_frame()
        v.put32(esp + 0xA4, RETURN)
        v.put32(esp + 0xA8, skill)
        v.set_reg("esp", esp)
        for name, value in (("esi", v.villager), ("edi", 0), ("ebx", 0), ("ebp", 1)):
            v.set_reg(name, value)
        v.run(0x46CADA, RETURN)
        return v.reg("eax") & 0xFF

    def test_an_empty_list_polishes_once_the_statue_is_finished(self):
        """Nothing left to build: polishing instead of doing nothing (the review, 2026-12-07)."""
        for mode in MODES:
            with self.subTest(mode=mode):
                v = self.dispatcher(mode)
                self.assertEqual(self.empty(v), 1)
                self.assertEqual((v.rands, v.set), ([], [(v.record, POLISHING, 0)]), "the game's rand untouched")
                self.assertEqual(v.export("VvfpStatuePolishingCount", 2), 1)

    def test_an_empty_list_is_still_nothing_otherwise(self):
        cases = {"unfinished statue": dict(solved=False), "child": dict(age=279), "Heathen": dict(heathen=True),
                 "another skill": dict(skill=3)}
        for name, case in cases.items():
            with self.subTest(case=name):
                v = self.dispatcher()
                v.solved = case.get("solved", True)
                v.villager_is(age=case.get("age", 400), heathen=case.get("heathen", False))
                self.assertEqual(self.empty(v, case.get("skill", BUILDING)), 0)
                self.assertEqual((v.rands, v.set), ([], []))
                self.assertEqual(v.export("VvfpStatuePolishingCount", 2), 0)

    def test_an_empty_list_is_nothing_when_unticked(self):
        v = Dispatcher(render(5, with_requirements(5, ["vv5_story_cheat_upgrades"]), "collection_progression"))
        v.villager_is()
        self.assertEqual((self.empty(v), v.set), (0, []))

    def test_a_rocks_hater_polishes_far_less_often(self):
        v = self.dispatcher()
        v.dislikes = {ROCKS}
        kept = 0
        for _ in range(1000):
            v.building([1], pick=0)
            kept += v.rands[0] == 2
        self.assertTrue(100 <= kept <= 230, kept)      # 16 in 100
        v.dislikes = {WOOD}
        v.building([1], pick=0)
        self.assertEqual(v.rands, [2], "other dislikes: the game's own (the script's practice step) only")

    def test_untouched_when_unticked(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                exe = render(5, with_requirements(5, ["vv5_story_cheat_upgrades"]), mode)
                for va, stock in SITES.items():
                    self.assertEqual(exe[va - 0x400000:va - 0x400000 + len(stock)], stock)
                v = Dispatcher(exe)
                v.villager_is()
                al, seen = v.building([1, 7], pick=1)
                self.assertEqual((v.rands, seen), ([2], [1, 7]))

    def test_the_install_is_refused_on_other_bytes_at_any_site(self):
        for va, stock in SITES.items():
            with self.subTest(site=hex(va)):
                exe = bytearray(render(5, with_requirements(5, [ROW]), "collection_progression"))
                exe[va - 0x400000 + len(stock) - 1] ^= 0x01
                v = Dispatcher(bytes(exe))
                v.export("VvfpStartup", 5, 0)
                self.assertEqual(v.export("VvfpStatuePolishingInstalled"), 0)
                for other, other_stock in SITES.items():
                    if other != va:
                        self.assertEqual(v.read(other, len(other_stock)), other_stock, "none written")

    def test_another_game_installs_nothing(self):
        v = self.dispatcher(start=False)
        for game in (1, 2, 3, 4):
            v.export("VvfpStartup", game, 0)
        self.assertEqual(v.export("VvfpStatuePolishingInstalled"), 0)
        for va, stock in SITES.items():
            self.assertEqual(v.read(va, len(stock)), stock)


if __name__ == "__main__":
    unittest.main()
