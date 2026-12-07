"""No Racing or Jumping Contest (The Tree of Life, New Believers; the owner, 2026-12-07: "default off patches to disable
Racing! and Jumping Contest! when two children are dropped on each other", "the no racing and jumping contest must be
one patch!" and "that one is off in owners defaults").

* The rows: one per game that has the two games, the same name, companion only, off in Default Patches and in Owner's
  Defaults; the third word's bit 27; registered, bundled and documented.  A New Home, The Lost Children and The Secret
  City carry neither "Racing!" nor "Jumping contest" (read from the stock executables).
* EMULATED, on the executable the patcher renders for the row, in each of the three public modes and with 256
  Villagers (Experimental): a child dropped on a child through the game's own villager drop (VV4 0x440C60, VV5
  0x443BF0).  Stood in for: the dropped villager's point, the villager lookup under the drop (it answers the target),
  the step clear, the game's rand (its answer is the test's), the action setter and the village contest starter (they
  record what they are given).
  - Off (the companion not started): the stock game -- rand(3) 0 both Racing!, 1 both Jumping contest, 2 the village's
    children's Jumping contest; both children's steps cleared first.
  - On: no contest of any kind, no step cleared, no behaviour set, the game's rand not drawn, both records untouched
    (free), the routine returning as for a child dropped on a 14-17 year old (VV5: 0, the caller's ground drop), its
    stack and saved registers intact.  A sick child is still sent for healing and other ages keep their stock result.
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
    from story_emulator import STACK_TOP
    from test_companion_installs_all_or_none import HAVE_EMULATOR, Machine, render, stock_path, with_requirements
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

NAME = "No Racing or Jumping Contest"
DLL_NAME = "VVFP No Racing.dll"
DLL = ROOT / "assets" / "no_racing" / DLL_NAME
GAMES = (4, 5)
MODES = ("stock", "collection_progression", "immediate_fixed")
AGE, HEALTH, SICK, PREGNANT, HEATHEN = 0x1B8C, 0x1C40, 0x1C48, 0x1C4C, 0x1CEC
RECORD_SIZE = 0x3000


def row_id(game: int) -> str:
    return f"vv{game}_no_racing_or_jumping_contest"


# game: the drop routine, its site and stock bytes, the stand-ins, and the stock results
GAME = {
    4: dict(drop=0x440C60, site=0x440D20, stock="8BCFE8397F0200", point=0x45ED00, lookup=0x466940,
            clear=0x468C60, rand=0x4036D0, action=0x45DEC0, contest=0x4671A0, contest_pop=20,
            racing=0xBF, jumping=0x43, heal=(4, 0x21), returns=None),
    5: dict(drop=0x443BF0, site=0x443E18, stock="8BCFE821F60200", point=0x466350, lookup=0x470450,
            clear=0x473440, rand=0x403660, action=0x465580, contest=0x470C60, contest_pop=24,
            racing=0x83, jumping=0x49, heal=(6, 0x26), returns=1),
}
SAVED = {"ebx": 0xB0B0B0B0, "esi": 0x51515151, "edi": 0xD1D1D1D1, "ebp": 0xB9B9B9B9}


class Island(Machine):
    def __init__(self, exe: bytes, game: int):
        super().__init__(exe, DLL)
        self.g = GAME[game]
        self.handler = self.alloc(0x100)
        self.target = 0
        self.rand_answer = 0
        self.rand_calls: list[int] = []
        self.cleared: list[int] = []
        self.actions: list[tuple[int, int]] = []
        self.contests: list[int] = []
        self.stub(self.g["point"], self._point)
        self.stub(self.g["lookup"], lambda p: (p.target, 16))
        self.stub(self.g["clear"], lambda p: (p.cleared.append(p.reg("ecx")) or 0, 0))
        self.stub(self.g["rand"], lambda p: (p.rand_calls.append(p.arg(0)) or p.rand_answer, 0))
        self.stub(self.g["action"], lambda p: (p.actions.append((p.reg("ecx"), p.arg(0))) or 0, 8))
        self.stub(self.g["contest"], lambda p: (p.contests.append(p.arg(0)) or 0, self.g["contest_pop"]))

    def _point(self, p):
        out = p.arg(0)
        p.put32(out, 1000)
        p.put32(out + 4, 900)
        return out, 4

    def villager(self, age: int, *, sick: bool = False) -> int:
        record = self.alloc(RECORD_SIZE)
        self.put32(record + AGE, age)
        self.put32(record + HEALTH, 100)
        self.write(record + SICK, b"\x01" if sick else b"\x00")
        return record

    def drop(self, dropped: int, target: int) -> int:
        self.target = target
        for what in (self.rand_calls, self.cleared, self.actions, self.contests):
            what.clear()
        result = self.call(self.g["drop"], [dropped], ecx=self.handler, regs=SAVED)
        assert self.reg("esp") == STACK_TOP - 0x1000, "the routine's own ret 4"
        for name, value in SAVED.items():
            assert self.reg(name) == value, f"{name} restored"
        return result & 0xFF


def _skip() -> str | None:
    if not HAVE_EMULATOR:
        return "unicorn/pefile not installed"
    if not all(stock_path(game).is_file() for game in GAMES):
        return "stock executable not present (inputs/)"
    if not DLL.is_file():
        return f"{DLL} missing"
    return None


class TheRows(unittest.TestCase):
    def test_the_rows(self):
        public = {p.id: p for p in patcher.load_public_fun_patches()}
        for game in GAMES:
            with self.subTest(game=game):
                row = json.loads((ROOT / "data" / f"{row_id(game)}_feature.json").read_text(encoding="utf-8"))
                self.assertEqual((row["id"], row["name"], row["game_id"], row["dependencies"], row["patches"]),
                                 (row_id(game), NAME, f"vv{game}", [], []))
                self.assertEqual([c["destination"] for c in row["companion_files"]], [DLL_NAME])
                self.assertEqual([(d["va"], d["stock_bytes"]) for d in row["runtime_detours"]],
                                 [(f"0x{GAME[game]['site']:X}", GAME[game]["stock"])])
                for bold in ("**In The Tree of Life and New Believers only: A New Home, The Lost Children and The "
                             "Secret City have no Racing! or Jumping Contest!.**",
                             "**Off by default and in Owner's Defaults.**",
                             "**Needs no other patch; works the same with every other patch and in every population "
                             "mode.**"):
                    self.assertIn(bold, row["description"])
                self.assertIn(row_id(game), public)
        # One row per game, and only in the games that have the two.
        self.assertEqual(sorted(i for i in public if i.endswith("_no_racing_or_jumping_contest")),
                         [row_id(game) for game in GAMES])

    def test_only_the_tree_of_life_and_new_believers_have_the_two(self):
        names = {1: "Virtual Villagers - A New Home.exe", 2: "Virtual Villagers - The Lost Children.exe",
                 3: "Virtual Villagers - The Secret City.exe", 4: "Virtual Villagers - The Tree of Life.exe",
                 5: "Virtual Villagers - New Believers.exe"}
        for game, name in names.items():
            path = ROOT / "inputs" / f"vv{game}-stock-copy" / name
            if not path.is_file():
                continue
            data = path.read_bytes()
            with self.subTest(game=game):
                has = b"Racing!\x00" in data and b"Jumping contest" in data
                self.assertEqual(has, game in GAMES)

    def test_off_by_default_and_in_owners_defaults(self):
        from vv_fun_patcher_gui import default_fun_patch_selection, owners_default_fun_patch_selection
        for game in GAMES:
            with self.subTest(game=game):
                self.assertEqual((default_fun_patch_selection(row_id(game)),
                                  owners_default_fun_patch_selection(row_id(game))), (False, False))

    def test_the_third_word_starts_it_and_appends_only(self):
        header = (ROOT / "native" / "shared" / "startup_companions_3.h").read_text(encoding="utf-8")
        names = [line.strip().strip('",') for line in header.split("VVFP_STARTUP_COMPANIONS_3[] = {")[1]
                 .split("};")[0].splitlines() if line.strip().startswith('"')]
        self.assertEqual(names, list(patcher.STARTUP_LOADER_COMPANIONS_3))
        self.assertEqual(names.index(DLL_NAME), 27)

    def test_registered_bundled_documented(self):
        release = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        log = (ROOT / "docs" / "transparency-log.md").read_text(encoding="utf-8")
        how_to = (ROOT / "How to Use.txt").read_text(encoding="utf-8")
        guide = json.loads((ROOT / "data" / "how_to_use.json").read_text(encoding="utf-8"))
        whats_new = readme.split("## What's new in v1.35.103")[1].split("## What's new in v1.35.102")[0]
        self.assertIn("**No Racing or Jumping Contest**", whats_new)
        self.assertIn(f'"assets/no_racing/{DLL_NAME}"', release)
        self.assertIn("NO RACING OR JUMPING CONTEST (THE TREE OF LIFE, NEW BELIEVERS)", how_to)
        for game in GAMES:
            row = json.loads((ROOT / "data" / f"{row_id(game)}_feature.json").read_text(encoding="utf-8"))
            with self.subTest(game=game):
                self.assertIn(f'"data/{row_id(game)}_feature.json"', release)
                self.assertIn(f"- Patch ID: `{row_id(game)}`", readme)
                self.assertIn(row["description"], readme)
                self.assertIn(f"#### {NAME} (`{row_id(game)}`)", log)
                self.assertEqual(len([e for e in guide["patches"] if row_id(game) in e.get("ids", [])]), 1)

    def test_the_dll_exports_imports_and_shows_no_text(self):
        try:
            import pefile
        except ImportError:
            self.skipTest("pefile is not installed")
        pe = pefile.PE(str(DLL))
        names = sorted(e.name.decode() for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name)
        self.assertEqual(names, ["VvfpNoRacingInstalled", "VvfpStartup"])
        imports = {i.name.decode() for e in pe.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name}
        self.assertEqual(imports & {"LoadLibraryA", "LoadLibraryW", "OutputDebugStringA", "OutputDebugStringW",
                                    "MessageBoxA", "MessageBoxW", "CreateFileA", "DeleteFileW", "MoveFileW",
                                    "RegSetValueExW", "Sleep", "CreateThread"}, set())
        source = (ROOT / "native" / "vvfp_no_racing" / "vvfp_no_racing.c").read_text(encoding="utf-8")
        self.assertNotIn("OutputDebugString", source)


@unittest.skipIf(_skip(), _skip() or "")
class Drops(unittest.TestCase):
    maxDiff = None

    def island(self, game: int, mode: str = "collection_progression", *, big: bool = False,
               start: bool = True) -> Island:
        rows = [row_id(game)] + ([f"vv{game}_population_256"] if big else [])
        v = Island(render(game, with_requirements(game, rows), mode), game)
        self.assertEqual(v.read(GAME[game]["site"], 7).hex().upper(), GAME[game]["stock"],
                         "the row writes no executable byte")
        if start:
            v.export("VvfpStartup", game, 0)
            self.assertEqual(v.export("VvfpNoRacingInstalled"), 1)
        return v

    def test_off_is_the_stock_game(self):
        for game in GAMES:
            g = GAME[game]
            v = self.island(game, start=False)
            a, b = v.villager(200), v.villager(150)
            expected = {0: ([(a, g["racing"]), (b, g["racing"])], []),
                        1: ([(a, g["jumping"]), (b, g["jumping"])], []),
                        2: ([], [g["jumping"]])}
            for answer, (actions, contests) in expected.items():
                with self.subTest(game=game, rand=answer):
                    v.rand_answer = answer
                    result = v.drop(a, b)
                    self.assertEqual(v.rand_calls, [3])
                    self.assertEqual(v.cleared, [a, b])
                    self.assertEqual(v.actions, actions)
                    self.assertEqual(v.contests, contests)
                    if g["returns"] is not None:
                        self.assertEqual(result, g["returns"])

    def test_on_no_contest_starts_and_both_children_are_free(self):
        for game in GAMES:
            for mode in MODES:
                for big in (False, True):
                    if big and mode == "stock":
                        continue
                    with self.subTest(game=game, mode=mode, big=big):
                        v = self.island(game, mode, big=big)
                        for ages in ((200, 150), (0, 279), (279, 0), (100, 100)):
                            a, b = v.villager(ages[0]), v.villager(ages[1])
                            before = (v.read(a, RECORD_SIZE), v.read(b, RECORD_SIZE))
                            for answer in (0, 1, 2):
                                v.rand_answer = answer
                                result = v.drop(a, b)
                                self.assertEqual((v.rand_calls, v.cleared, v.actions, v.contests), ([], [], [], []))
                                self.assertEqual((v.read(a, RECORD_SIZE), v.read(b, RECORD_SIZE)), before,
                                                 "neither child is touched")
                                if game == 5:
                                    self.assertEqual(result, 0, "not handled: the caller's ground drop")

    def test_on_a_child_on_a_teen_is_unchanged_and_the_same_exit(self):
        for game in GAMES:
            off, on = self.island(game, start=False), self.island(game)
            results = []
            for v in (off, on):
                a, b = v.villager(200), v.villager(300)
                results.append((v.drop(a, b), v.cleared, v.actions, v.contests, v.rand_calls))
            with self.subTest(game=game):
                self.assertEqual(results[0], results[1])
                self.assertEqual(results[0][1:], ([], [], [], []))

    def test_on_a_sick_child_is_still_sent_for_healing(self):
        for game in GAMES:
            heal_target, heal_dropped = GAME[game]["heal"]
            for v in (self.island(game, start=False), self.island(game)):
                a, b = v.villager(200), v.villager(150, sick=True)
                with self.subTest(game=game, started=bool(v.export("VvfpNoRacingInstalled"))):
                    v.drop(a, b)
                    self.assertEqual(v.actions, [(b, heal_target), (a, heal_dropped)])
                    self.assertEqual(v.contests, [])

    def test_on_adults_are_unchanged(self):
        for game in GAMES:
            outcomes = []
            for v in (self.island(game, start=False), self.island(game)):
                a, b = v.villager(400), v.villager(400)
                v.drop(a, b)
                outcomes.append((len(v.cleared), [what for _, what in v.actions], v.contests))
            with self.subTest(game=game):
                self.assertEqual(outcomes[0], outcomes[1])


if __name__ == "__main__":
    unittest.main()
