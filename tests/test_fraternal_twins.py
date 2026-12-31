"""Fraternal Twins and Triplets (all five games; the owner, 2026-12-30: "50% chance for twins/triplet births to be
fraternal instead of identical ... default on in owner's defaults only").

EMULATED, on the executable the patcher renders for the row: "VVFP Fraternal Twins.dll" is started as VVFP More
Companions.dll starts it, and each game's own copy routine runs from its first instruction to the naming of the baby,
called as the delivery calls it (the twin's and the triplet's return addresses) and as the other copies are.  The game's
rand is answered by the test, so each chance is counted exactly.  Stood in for: rand, and the calls that ready a new
villager's movement, health and timers.

NOT verified here: a birth in a running game.
"""
from __future__ import annotations

import collections
import hashlib
import importlib.util
import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_fun_patcher as patcher  # noqa: E402

try:
    from story_emulator import STACK_TOP
    from test_companion_installs_all_or_none import HAVE_EMULATOR, Machine, render, stock_path
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False
    Machine = object

_spec = importlib.util.spec_from_file_location("build_fraternal", ROOT / "scripts" / "build_fraternal_twins_features.py")
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

GAMES = (1, 2, 3, 4, 5)
STRIDE = {1: 0x3D8, 2: 0xE48C, 3: 0x1F8C, 4: 0x2E3C, 5: 0x2F44}
BASE = {1: 0, 2: 0, 3: 0x14, 4: 0x44, 5: 0x48}                 # the records in the villager table
ACTIVE = {1: 0x28, 2: 0x30, 3: 0xF10, 4: 0x1CC4, 5: 0x1CD4}
AGE = {1: 0x348, 2: 0x530, 3: 0xDC4, 4: 0x1B8C, 5: 0x1B8C}
# The routine the delivery calls, thiscall(table; first baby): VV1/VV2 the index, VV3-VV5 its record.
ENTRY = {1: 0x43C840, 2: 0x44CEC0, 3: 0x45F1D0, 4: 0x466310, 5: 0x46FD70}
NAMING = {1: 0x43CA23, 2: 0x44D0B5, 3: 0x4567D4, 4: 0x45DAA1, 5: 0x4688F4}     # the call that names the baby
READY = {1: (), 2: (), 3: (0x458C40,), 4: (0x461950,), 5: (0x469DB0,)}
HEALTH = {5: 0x467F90}
NURSERY = {3: 0x4625D0, 4: 0x46AEB0, 5: 0x475860}              # a newborn's timers, from the game's clock
FATHER, MOTHER = 12, 20                                        # heads
FRATERNAL, IDENTICAL = 49, 50                                  # rand(100) at the edge of the even chance


class Village(Machine):
    """A village with one baby just born, and the game's own copy of it."""

    def __init__(self, game: int, exe: bytes | None = None, install: bool = True):
        super().__init__(exe or render(game, (build.row_id(game),), "stock"), build.DLL)
        self.game, self.t = game, build.tables()[game]
        self.table = self.alloc(BASE[game] + 12 * STRIDE[game])
        self.answers, self.bounds = [], []
        self.default = 0
        self.stub(self.t["rand"], self._rand)
        for va in READY[game]:
            self.stub(va, lambda p: (0, {3: 4}.get(p.game, 0)))
        if game in HEALTH:
            self.stub(HEALTH[game], lambda p: (0, 8))
        if game in NURSERY:
            self.stub(NURSERY[game], lambda p: (0, 4))
        self.modules: dict[str, dict[str, int]] = {}
        self.api_handlers["GetModuleHandleA"] = self._module
        self.api_handlers["GetProcAddress"] = self._proc
        if install:
            self.export("VvfpStartup", game, 0)
        self.first_baby()

    def _module(self, p):
        name = p.cstring(p.arg(0))
        return (0x7E000000 + list(self.modules).index(name) if name in self.modules else 0), 4

    def _proc(self, p):
        return list(self.modules.values())[p.arg(0) - 0x7E000000].get(p.cstring(p.arg(1)), 0), 8

    def _rand(self, p):
        bound = p.arg(0)
        self.bounds.append(bound)
        value = self.answers.pop(0) if self.answers else self.default
        return (value if value < bound else 0), 0

    def rec(self, index: int) -> int:
        return self.table + BASE[self.game] + index * STRIDE[self.game]

    def field(self, index: int, name: str) -> int:
        return struct.unpack("<i", self.read(self.rec(index) + self.t[name], 4))[0]

    def words(self, index: int, name: str) -> list[int]:
        n = self.t["places"]
        return list(struct.unpack(f"<{n}i", self.read(self.rec(index) + self.t[name], 4 * n)))

    def look(self, index: int) -> tuple:
        return (*(self.field(index, k) for k in ("sex", "head", "body")), self.words(index, "likes"),
                self.words(index, "dislikes"))

    def first_baby(self, family: int = 7) -> None:
        """Records 0..2 hold a girl (the first baby is record 2), the rest are free."""
        t = self.t
        for i in range(3):
            self.write(self.rec(i) + ACTIVE[self.game], b"\x01")
        r = self.rec(2)
        self.put32(r + AGE[self.game], 40)
        self.put32(r + t["sex"], t["boy"] + 1)
        self.put32(r + t["head"], 16)
        self.put32(r + t["body"], 9)
        for name, words in (("likes", (5, 8)), ("dislikes", (3,))):
            row = [*words] + [-1] * (t["places"] - len(words))
            self.write(r + t[name], struct.pack(f"<{len(row)}i", *row))
        if t["parents"]:
            self.write(r + t["parents"], struct.pack("<4i", FATHER, 2, MOTHER, 4))
        if self.game == 1:
            self.put32(r + 0x36C, family)

    def copy(self, ret: int, source: int = 2, saved=(0, 0)) -> int:
        """The game's copy of `source`, called to return to `ret`; run up to the baby's naming."""
        free = next(i for i in range(12) if self.read(self.rec(i) + ACTIVE[self.game], 1) == b"\x00")
        esp = STACK_TOP - 0x4000
        self.put32(esp, ret)
        self.put32(esp + 4, source if self.game <= 2 else self.rec(source))
        self.set_reg("esp", esp)
        self.set_reg("ecx", self.table)
        self.set_reg("edi", saved[0])
        self.set_reg("esi", saved[1])
        self.bounds = []
        self.run(ENTRY[self.game], NAMING[self.game])
        return free


def _skip():
    ok = HAVE_EMULATOR and all(stock_path(g).is_file() for g in GAMES)
    return unittest.skipUnless(ok, "unicorn/pefile or the stock games are missing")


def two_rolls(game: int) -> list[int]:
    """The answers of the copy routine itself before the site (position, and a voice that wraps never)."""
    return [0, 0]


@_skip()
class Births(unittest.TestCase):
    def test_an_identical_birth_is_the_games_copy(self):
        for game in GAMES:
            with self.subTest(game=game):
                v = Village(game)
                v.answers = two_rolls(game) + [IDENTICAL]
                twin = v.copy(v.t["twin"])
                self.assertEqual(v.look(twin), v.look(2))
                self.assertEqual(v.bounds[2:], [100])
                third = v.copy(v.t["triplet"])
                self.assertEqual(v.look(third), v.look(2))
                self.assertEqual(v.bounds[2:], [])                     # no second roll for one birth

    def test_a_fraternal_birth_gives_each_its_own(self):
        for game in GAMES:
            with self.subTest(game=game):
                v = Village(game)
                looks = {1: [4]}.get(game, [50, 2])                     # any head; or not 5 in 100, one above
                v.answers = two_rolls(game) + [FRATERNAL, 49, *looks, 7]
                v.default = 99                                          # no likes, no dislikes
                twin = v.copy(v.t["twin"])
                sex, head, body, likes, dislikes = v.look(twin)
                self.assertEqual(sex, v.t["boy"])
                self.assertEqual(head, 4 if game == 1 else (FATHER + MOTHER) // 2 + 1)
                self.assertEqual(body, 7)
                self.assertEqual((set(likes), set(dislikes)), ({-1}, {-1}))
                if game > 2:                                            # the earlier two write the age after the name
                    self.assertEqual(v.read(v.rec(twin) + AGE[game], 4), v.read(v.rec(2) + AGE[game], 4))
                if v.t["parents"]:
                    self.assertEqual(v.read(v.rec(twin) + v.t["parents"], 16), v.read(v.rec(2) + v.t["parents"], 16))
                v.answers = two_rolls(game) + [49, 50, *({1: [15]}.get(game, [50, 0])), 11]
                third = v.copy(v.t["triplet"])                          # 49: its own too
                sex, head, body, _, _ = v.look(third)
                self.assertEqual(sex, v.t["boy"] + 1)
                self.assertEqual(head, 15 if game == 1 else (FATHER + MOTHER) // 2 - 1)
                self.assertEqual(body, 11)
                self.assertEqual(v.look(2)[:3], (v.t["boy"] + 1, 16, 9))     # the first baby is as she was

    def test_the_chances_are_even(self):
        for game in GAMES:
            v = Village(game)
            births, sexes = collections.Counter(), collections.Counter()
            for answer in range(100):
                for i in range(3, 12):
                    v.write(v.rec(i) + ACTIVE[game], b"\x00")
                v.default = 99
                v.answers = two_rolls(game) + [answer]
                v.copy(v.t["twin"])
                births[len(v.bounds) > 3] += 1
                v.write(v.rec(3) + ACTIVE[game], b"\x00")
                v.answers = two_rolls(game) + [0, answer]
                sexes[v.field(v.copy(v.t["twin"]), "sex")] += 1
            with self.subTest(game=game):
                self.assertEqual(births, {True: 50, False: 50})
                self.assertEqual(sexes, {v.t["boy"]: 50, v.t["boy"] + 1: 50})

    def test_two_of_three_alike(self):
        """The third baby of a fraternal birth: rand(100) below 50 its own, below 75 the second's copy, else the
        first's double (the owner, 2026-12-31)."""
        for game in GAMES:
            v = Village(game)
            v.default = 99
            v.answers = two_rolls(game) + [FRATERNAL, 0]                # a boy; the first is a girl
            second = v.copy(v.t["twin"])
            self.assertNotEqual(v.look(second), v.look(2))
            kinds = collections.Counter()
            for answer in range(100):
                v.write(v.rec(4) + ACTIVE[game], b"\x00")
                v.answers = two_rolls(game) + [answer, 99, *([1] if game == 1 else [50, 0]), 3]
                third = v.copy(v.t["triplet"], source=second)
                kinds[{str(v.look(2)): "first", str(v.look(second)): "second"}.get(str(v.look(third)), "own")] += 1
                self.assertEqual(len(v.bounds) > 3, answer < 50)
            with self.subTest(game=game):
                self.assertEqual(kinds, {"own": 50, "second": 25, "first": 25})

    def test_heads_stay_in_the_game(self):
        for game in GAMES[1:]:
            for father, mother in ((0, 1), (29, 29), (0, 0)):
                for r3 in range(3):
                    v = Village(game)
                    v.write(v.rec(2) + v.t["parents"], struct.pack("<4i", father, 1, mother, 1))
                    v.default = 99
                    v.answers = two_rolls(game) + [0, 0, 50, r3, 0]
                    with self.subTest(game=game, father=father, mother=mother, r3=r3):
                        self.assertEqual(v.field(v.copy(v.t["twin"]), "head"),
                                         max(0, min(29, (father + mother) // 2 + r3 - 1)))
            v = Village(game)                                           # 5 in 100, and a baby with no known parent
            v.default = 99
            v.answers = two_rolls(game) + [0, 0, 4, 23, 0]
            self.assertEqual(v.field(v.copy(v.t["twin"]), "head"), 23)
            v.write(v.rec(2) + v.t["parents"], bytes(16))
            v.answers = two_rolls(game) + [0, 0, 90, 22, 0]
            v.write(v.rec(3) + ACTIVE[game], b"\x00")
            self.assertEqual(v.field(v.copy(v.t["twin"]), "head"), 22)

    def test_a_new_homes_boys_never_get_the_golden_childs_looks(self):
        v = Village(1)
        v.default = 99
        for sex, bound in ((0, 19), (99, 20)):
            v.write(v.rec(3) + ACTIVE[1], b"\x00")
            v.answers = [0, 0, 0, sex, bound - 1, bound - 1]
            twin = v.copy(v.t["twin"])
            self.assertEqual((v.field(twin, "head"), v.field(twin, "body")), (bound - 1, bound - 1))
            self.assertEqual(v.bounds[4:6], [bound, bound])

    def test_the_golden_childs_family_keeps_its_look(self):
        v = Village(1)
        v.first_baby(family=0xC7)
        v.answers = [0, 0, FRATERNAL]
        twin = v.copy(v.t["twin"])
        self.assertEqual(v.look(twin), v.look(2))

    def test_bodies_reach_what_the_creator_gives(self):
        for game, stock in ((1, 19), (2, 30), (3, 29), (4, 29), (5, 29)):
            v = Village(game)
            v.default = 99
            v.answers = two_rolls(game) + [0, 0, *({1: [0]}.get(game, [50, 1]))]
            v.copy(v.t["twin"])
            at = 5 if game == 1 else 6
            with self.subTest(game=game):
                self.assertEqual(v.bounds[at], stock)
            if game in (4, 5):                                          # Fix Vanilla Bugs: 30, read as the game runs
                v.write(v.t["body_bound"] + 1, b"\x1E")
                v.write(v.rec(3) + ACTIVE[game], b"\x00")
                v.answers = two_rolls(game) + [0, 0, 50, 1]
                v.copy(v.t["twin"])
                self.assertEqual(v.bounds[at], 30)

    def test_likes_and_dislikes_are_a_first_babys(self):
        """Never the same word twice, never in both lists; at most two each; the later games' own routines."""
        import random
        source = random.Random(5)
        for game in GAMES:
            v = Village(game)
            v.stub(v.t["rand"], lambda p: (source.randrange(p.arg(0)), 0))
            seen = collections.Counter()
            for _ in range(300):
                v.write(v.rec(3) + ACTIVE[game], b"\x00")
                # Always fraternal: the triplet's call keeps the birth's answer, given once below.
                baby = v.copy(v.t["triplet"] if seen else v.t["twin"])
                if v.look(baby) == v.look(2):
                    continue                                            # identical, or the first's double
                likes = [w for w in v.words(baby, "likes") if w >= 0]
                dislikes = [w for w in v.words(baby, "dislikes") if w >= 0]
                self.assertEqual(len(set(likes) | set(dislikes)), len(likes) + len(dislikes), (game, likes, dislikes))
                self.assertLessEqual(max(len(likes), len(dislikes)), 2)
                seen[len(likes)] += 1
            with self.subTest(game=game):
                self.assertGreater(sum(seen.values()), 100)
                self.assertGreater(len(seen), 1)


@_skip()
class NotBirths(unittest.TestCase):
    def test_every_other_copy_is_exact(self):
        """The Silver Mirror (0x4217FE), a Custom Island Event's copy (another module's return address)."""
        for game in GAMES:
            for ret in (0x4217FE, 0x10001234):
                v = Village(game)
                copy = v.copy(ret)
                with self.subTest(game=game, ret=hex(ret)):
                    self.assertEqual(v.look(copy), v.look(2))
                    self.assertEqual(v.bounds[2:], [])

    def test_the_crystal_and_the_amber_vial(self):
        v = Village(3)
        delivery = ENTRY[3]
        try:
            ENTRY[3] = 0x45F2D0
            for ret in (0x417840, 0x417852, 0x419238, v.t["twin"], v.t["triplet"]):
                v.write(v.rec(3) + ACTIVE[3], b"\x00")
                copy = v.copy(ret)
                self.assertEqual(v.look(copy), v.look(2))
                self.assertEqual(v.bounds[2:], [])
        finally:
            ENTRY[3] = delivery

    def test_the_deliverys_calls(self):
        """The two return addresses of each game are the delivery's only two calls of that routine, but for the
        Silver Mirror's."""
        for game in GAMES:
            image = Machine(render(game, (), "stock"), build.DLL)
            t = build.tables()[game]
            text = image.read(0x401000, 0x7A000)
            calls = {0x401000 + i + 5 for i in range(len(text) - 5) if text[i] == 0xE8
                     and 0x401000 + i + 5 + struct.unpack_from("<i", text, i + 1)[0] == ENTRY[game]}
            self.assertEqual(calls, {t["twin"], t["triplet"]} | ({0x4217FE} if game == 2 else set()))


@_skip()
class Others(unittest.TestCase):
    def test_genetics_gives_the_head_in_a_new_home(self):
        v = Village(1)
        asked = []
        hook = v.alloc(0x10)
        v.write(hook, b"\xC3")
        v.stub(hook, lambda p: (asked.append((p.arg(0), p.arg(1), p.arg(2), p.arg(3))), (13, 16))[1])
        v.modules["VVFP VV1 Genetics.dll"] = {"VvfpGeneticsHead": hook}
        tick = v.alloc(0x10)
        v.put32(tick + 4, v.table)
        v.default = 99
        v.answers = [0, 0, 0, 99, 6, 3]
        twin = v.copy(v.t["twin"], saved=(1 * STRIDE[1], tick))
        self.assertEqual(v.field(twin, "head"), 13)
        self.assertEqual(asked, [(v.rec(1), 1, 2, 6)])

    def test_custom_likes_are_told(self):
        for game in GAMES:
            v = Village(game)
            told = []
            hook = v.alloc(0x10)
            v.write(hook, b"\xC3")
            v.stub(hook, lambda p: (told.append(p.arg(0)), (0, 4))[1])
            v.modules["VVFP Custom Likes.dll"] = {"VvfpCustomLikesPicked": hook}
            v.default = 99
            v.answers = two_rolls(game) + [IDENTICAL]
            v.copy(v.t["twin"])
            self.assertEqual(told, [])
            v.answers = two_rolls(game) + [FRATERNAL]
            v.write(v.rec(3) + ACTIVE[game], b"\x00")
            twin = v.copy(v.t["twin"])
            with self.subTest(game=game):
                self.assertEqual(told, [v.rec(twin)])


class Rows(unittest.TestCase):
    def test_the_rows(self):
        import vv_fun_patcher_gui as gui
        public = {p.id: p for p in patcher.load_public_fun_patches()}
        for game in GAMES:
            row = public[build.row_id(game)]
            self.assertEqual(row.name, build.NAME)
            saved = json.loads((ROOT / "data" / f"{row.id}_feature.json").read_text(encoding="utf-8"))
            self.assertEqual(saved, build.row(game, hashlib.sha256(build.DLL.read_bytes()).hexdigest().upper()))
            self.assertIn(row.id, gui.DEFAULT_OFF_FUN_PATCH_IDS)
            self.assertNotIn(row.id, gui.OWNERS_DEFAULT_OFF_FUN_PATCH_IDS)
        self.assertEqual(patcher.STARTUP_LOADER_COMPANIONS_4.index(build.DLL_NAME), 3)


if __name__ == "__main__":
    unittest.main()
