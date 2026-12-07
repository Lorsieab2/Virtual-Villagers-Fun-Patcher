"""New Believers: Heathen Tribe Expansion and Evolution's nursing, Rascals, mask caps and purple masters ("VVFP Heathen
Aging.dll", native/vvfp_heathen_aging/heathen_tribe.inc; the owner, 2026-11-27/28).

EMULATED on the stock New Believers executable, as tests/test_vv5_heathen_evolution.py (whose Evo village this uses):

* NURSING -- the Heathen AI's carrier test 0x46EAB8 run as the game reaches it (esi the AI object, the AI's own frame
  on the stack): a carrier of a baby this companion conceived gets the believers' mothers' routine 0x46A1D0 (stood
  in for) and the AI returns; a puzzle Heathen carrier, or a mother the routine passes over, the stock carry 0x46EAC6;
  nobody carrying 0x46EACD.
* RASCALS -- the Details panel's child title test 0x4430C6 run as the game reaches it: an orange or red Heathen child
  is titled "Rascal" (0x4430CE), any other "Child" (0x4430E3).
* MASK CAPS -- at most 10 orange / 10 red Heathens (more in a big tribe: its floor), and the village's 1 or 2 Rascals
  of each colour among the children, kept in the tribe file; an existing mask is never changed.  The FLOORS (the
  owner, 2026-12-06): the stock camp's 7 orange and 3 red of 28, scaled to the tribe, at least 1 each -- a color
  under its floor is the next arrival's or newborn's.
* PURPLE MASTERS -- the first blue camp Heathen to master each skill wears the purple mask through the Origins mask
  store (never an orange or red one: the owner, 2026-12-06), one a skill, the next one after a death."""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from story_emulator import RETURN, STACK_TOP  # noqa: E402
from test_vv5_heathen_aging import AGE, FACTION, NAME, ORANGE, PRESENT, RED, ROLE, SKILLS, _identity, _skip  # noqa: E402
from test_vv5_heathen_evolution import FOOD, GROW, GROW_HIT, Evo, _couple, _tribe_file, first_output  # noqa: E402
from test_vv5_mud_hut_graves_logged import guardians  # noqa: E402

NURSE_SITE, NURSE_CARRY, NURSE_ROLE = 0x46EAB8, 0x46EAC6, 0x46EACD
MOTHERS = 0x46A1D0
RASCAL_SITE, RASCAL_TITLE, CHILD_TITLE = 0x4430C6, 0x4430CE, 0x4430E3
STORE = 0x0B600000
TRIBE_FILE = "Heathen Tribe - Save 1.dat"


class Looks(Evo):
    """An Evo with the mothers' routine, the carry and the Origins mask store stood in for."""

    def before_start(self) -> None:
        super().before_start()
        self.mothers: list[int] = []
        self.mothers_answer = 1
        self.carried: list[tuple[int, int]] = []
        self.kept: list[tuple[int, int]] = []
        self.store_on = False
        self.stub(MOTHERS, lambda p: (self.mothers.append(p.reg("ecx")), (self.mothers_answer, 0))[1])
        self.stub(0x466420, lambda p: (self.carried.append((p.reg("ecx"), p.arg(0) & 0xFFFFFFFF)), (0, 4))[1])
        keep = self.alloc(0x10)
        self.stub(keep, lambda p: (self.kept.append((p.arg(0), p.arg(1))), (1, 8))[1])
        self.keep_export = keep
        self.masks_logged: list[tuple[int, int, int]] = []        # VvfpCauseHeathenMask(game, index, skill, worn)
        told = self.alloc(0x10)
        self.cod_exports["VvfpCauseHeathenMask"] = told
        self.stub(told, lambda p: (self.masks_logged.append((p.arg(1), p.arg(2), p.arg(3))), (0, 16))[1])

    def _module(self, p):
        name = p.cstring(p.arg(0)) if p.arg(0) else ""
        if self.store_on and name in ("VVFP Origins Icons.dll", "VVFP Heathens Keep Masks.dll"):
            return STORE, 4
        return super()._module(p)

    def _proc(self, p):
        if p.arg(0) == STORE:
            return (self.keep_export if p.cstring(p.arg(1)) == "VvfpMaskKeep" else 0), 8
        return super()._proc(p)

    def heathen_ai_carrier_test(self, record: int, until: int) -> None:
        """0x46EAB8 as the Heathen AI reaches it: esi the AI object (its +0x1B88 the record), ebx 0, the frame
        `sub esp, 0x20; push ebx; push esi` above the return address."""
        ai = self.alloc(0x1C00)
        self.put32(ai + 0x1B88, record)
        esp = STACK_TOP - 0x2000
        self.write(esp, bytes(0x28))
        self.put32(esp + 0x28, RETURN)
        self.set_reg("esp", esp)
        self.set_reg("esi", ai)
        self.set_reg("ebx", 0)
        self.run(NURSE_SITE, until)
        self.last_ai = ai

    def child_title(self, record: int, until: int) -> None:
        self.set_reg("esp", STACK_TOP - 0x2000)
        self.set_reg("eax", record)
        self.set_reg("ebx", 0)
        self.run(RASCAL_SITE, until)


def _mother(v: Looks) -> tuple[int, int]:
    """A Heathen couple's woman, expecting a baby this companion conceived (an embrace that met): food in the store and
    the births' wait running out on the clock's second unit (the first pairs them)."""
    v.put32(FOOD, 1000)
    _tribe_file(v, birth_wait=2)
    man, woman = _couple(v)
    v.seed(first_output(*GROW_HIT, (2, 1)))
    v.credit(man, 1)
    v.spots[man] = v.spots[woman] = (1, 1)
    v.look(1)
    assert v.conceived, "the embrace conceived"
    return man, woman


@unittest.skipIf(_skip(), _skip() or "")
class Nursing(unittest.TestCase):
    def test_a_heathen_mother_nurses_with_the_believers_mothers_routine(self):
        v = Looks(options=GROW)
        _man, woman = _mother(v)
        v.heathen_ai_carrier_test(woman, RETURN)
        self.assertEqual(v.mothers, [v.last_ai], "0x46A1D0 on the AI object")
        self.assertEqual(v.carried, [(woman, 3)], "she holds the baby (carry 3), as the stock Heathen carry")

    def test_a_mother_the_routine_passes_over_gets_the_stock_carry(self):
        v = Looks(options=GROW)
        _man, woman = _mother(v)
        v.mothers_answer = 0                          # the routine's 20% "nothing": the stock Heathen AI goes on
        v.heathen_ai_carrier_test(woman, NURSE_CARRY)

    def test_a_puzzle_heathen_and_another_pregnancy_keep_the_stock_carry(self):
        v = Looks()
        mommy = v.villager(5, heathen=True, sex=1, role=17, name="Mommy")
        v.put32(mommy + 0x1C4C, 400)
        v.heathen_ai_carrier_test(mommy, NURSE_CARRY)
        stranger = v.villager(6, heathen=True, sex=1, name="Turned")
        v.put32(stranger + 0x1C4C, 400)              # a pregnancy from before she turned Heathen
        v.heathen_ai_carrier_test(stranger, NURSE_CARRY)
        self.assertEqual(v.mothers, [])

    def test_nobody_carrying_goes_to_the_camp_role(self):
        v = Looks()
        h = v.villager(5, heathen=True, sex=1, name="Lani")
        v.heathen_ai_carrier_test(h, NURSE_ROLE)
        self.assertEqual((v.mothers, v.carried), ([], []))

    def test_the_baby_is_born_forty_units_after_the_conception(self):
        v = Looks(options=GROW)
        _man, woman = _mother(v)
        at = v.i32(woman, 0x1C4C)
        v.put32(woman + AGE, at + 41)
        v.rand_answers.extend([0, 0, 1])
        v.life_tick()
        self.assertEqual(len(v.created), 0, "still nursing at 40 units")
        v.put32(woman + AGE, at + 42)
        v.rand_answers.extend([0, 0, 1])
        v.life_tick()
        self.assertEqual(len(v.created), 1, "born a two-year-old child, as believers' babies")
        self.assertEqual(v.created[0][1][4], 40)


@unittest.skipIf(_skip(), _skip() or "")
class Rascals(unittest.TestCase):
    def test_orange_or_red_heathen_children_are_rascals(self):
        v = Looks()
        for i, (orange, red, until) in enumerate(((1, 0, RASCAL_TITLE), (0, 1, RASCAL_TITLE), (0, 0, CHILD_TITLE))):
            with self.subTest(orange=orange, red=red):
                kid = v.villager(10 + i, heathen=True, age=100, orange=orange, red=red, name=f"Kid{i}")
                v.child_title(kid, until)


def _tribe_words(v: Looks) -> list[int]:
    path = next(k for k in v.files if k.endswith(TRIBE_FILE))
    data = v.files[path]
    assert struct.unpack_from("<5I", data, 0)[:4] == (0x31544856, 3, 5, 12)   # version 3: the first Devotee last
    return list(struct.unpack_from("<12I", data, 20))


@unittest.skipIf(_skip(), _skip() or "")
class MaskCaps(unittest.TestCase):
    def test_the_rascal_caps_are_drawn_once_and_kept_in_the_tribe_file(self):
        v = Looks()
        v.villager(0, heathen=True)
        for _ in range(3):
            v.look(0)
        words = _tribe_words(v)
        self.assertIn(words[0], (1, 2))
        self.assertIn(words[1], (1, 2))
        self.assertEqual(words[2:8], [0] * 6)
        self.assertEqual(words[11], 0, "no Devotion master yet")

    def test_a_newborn_is_blue_once_the_rascals_are_at_the_cap(self):
        v = Looks(options=GROW)
        _man, woman = _mother(v)
        for i in range(2):                            # two orange children already: at any cap (1 or 2)
            v.villager(20 + i, heathen=True, age=100, orange=1, name=f"Rascal{i}")
        v.villager(22, heathen=True, age=100, red=1, name="Red")   # (the red floor met)
        at = v.i32(woman, 0x1C4C)
        v.put32(woman + AGE, at + 42)
        v.seed(first_output((100, 0)))                # the roll asks for orange
        v.rand_answers.extend([0, 0, 1])
        v.life_tick()
        self.assertEqual(tuple(v.created[0][1][5:7]), (0, 0), "blue: the orange Rascals are at the cap")
        self.assertEqual([v.read(v.record(20 + i) + ORANGE, 1) for i in range(2)], [b"\x01"] * 2,
                         "an existing child's mask is never changed")

    def test_never_more_than_ten_orange_heathens(self):
        v = self._tribe(11, 10, 1)
        self.assertEqual(self._arrive(v, 0), (0, 0), "an orange roll, but ten orange already: blue")

    # THE STOCK RATIO (the owner, 2026-12-06: "there must always be some red and orange heathens in the heathen
    # tribe"; "stick to the ratio of heathens for big heathen tribes"): the stock camp 0x4249B0 has 7 orange and 3
    # red of 28.  Each color's floor is round(stock x N / 28), at least 1; its cap max(10, floor).
    STOCK_CAMP, STOCK_ORANGE, STOCK_RED = 28, 7, 3

    def _tribe(self, size: int, orange: int, red: int, options: str = "") -> Looks:
        """`size` Heathen children (no pairing roll), the first `orange` orange and the next `red` red."""
        v = Looks(arrivals="10", options="group_max=1\n" + options)
        for i in range(size):
            v.villager(i, heathen=True, age=100, orange=int(i < orange), red=int(orange <= i < orange + red),
                       name=f"H{i}")
        return v

    def _arrive(self, v: Looks, roll: int) -> tuple[int, int]:
        """One adult arrives (the group cut to 1, a role with its own skill) on the mix roll `roll`: its mask."""
        v.look(0)
        before = len(v.created)
        v.seed(first_output((4800, 0), (3, lambda r: True), (2, lambda r: True), (6, lambda r: r != 0),
                            (100, roll)))
        v.credit(v.record(0), 1)
        self.assertEqual(len(v.created), before + 1)
        return tuple(v.created[-1][1][5:7])

    def test_the_stock_numbers_are_the_stock_camps(self):
        from test_vv5_heathen_life import _stock_bytes   # (the stock executable's own bytes)
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
        pushes, made = [], []
        for ins in md.disasm(_stock_bytes(0x424AC0, 0x424F73 - 0x424AC0), 0x424AC0):
            if ins.mnemonic == "push":
                pushes.append(ins.op_str)
            elif ins.mnemonic == "call":
                if ins.op_str == "0x46fd20":           # the creator: (.., age, orange, red, role, faith)
                    made.append(list(reversed(pushes[-9:])))
                pushes = []
        self.assertEqual(len(made), self.STOCK_CAMP)
        self.assertEqual(sum(a[5] != "0" for a in made), self.STOCK_ORANGE)
        self.assertEqual(sum(a[6] != "0" for a in made), self.STOCK_RED)
        header = (ROOT / "native" / "shared" / "heathen_evo.h").read_text(encoding="utf-8")
        for name, value in (("HE_STOCK_CAMP", 28), ("HE_STOCK_ORANGE", 7), ("HE_STOCK_RED", 3)):
            self.assertRegex(header, rf"#define {name} {value}\b")

    def test_a_color_under_its_floor_is_the_next_arrivals(self):
        # (size, orange, red) -> the mask of an arrival whose own roll says blue (99)
        for size, orange, red, mask in (
                (28, 6, 3, (1, 0)), (28, 7, 2, (0, 1)), (28, 7, 3, (0, 0)),          # the stock camp: 7 and 3
                (100, 24, 11, (1, 0)), (100, 25, 10, (0, 1)), (100, 25, 11, (0, 0)),  # 100: 25 and round(10.7) 11
                (5, 0, 1, (1, 0)), (5, 1, 0, (0, 1)), (5, 1, 1, (0, 0))):            # small: at least 1 each
            with self.subTest(size=size, orange=orange, red=red):
                v = self._tribe(size, orange, red)
                masks = [(v.read(v.record(i) + ORANGE, 1), v.read(v.record(i) + RED, 1)) for i in range(size)]
                self.assertEqual(self._arrive(v, 99), mask)
                self.assertEqual([(v.read(v.record(i) + ORANGE, 1), v.read(v.record(i) + RED, 1))
                                  for i in range(size)], masks, "no mask is ever changed")

    def test_the_floor_with_the_mask_percentages_at_zero(self):
        v = self._tribe(5, 0, 1, "mask_orange_percent=0\nmask_red_percent=0\n")
        self.assertEqual(self._arrive(v, 0), (1, 0), "short of orange: orange, whatever the mix")
        v = self._tribe(5, 1, 1, "mask_orange_percent=0\nmask_red_percent=0\n")
        self.assertEqual(self._arrive(v, 0), (0, 0), "both floors met: the mix (all blue)")

    def test_a_big_tribes_cap_is_its_floor(self):
        v = self._tribe(100, 24, 11)
        self.assertEqual(self._arrive(v, 0), (1, 0), "100 Heathens: more than ten orange")
        v = self._tribe(100, 25, 11)
        self.assertEqual(self._arrive(v, 0), (0, 0), "an orange roll at the cap of 25: blue")
        v = self._tribe(100, 25, 11)
        self.assertEqual(self._arrive(v, 12), (0, 0), "a red roll at the cap of 11: blue")
        v = self._tribe(28, 7, 3)
        self.assertEqual(self._arrive(v, 0), (1, 0), "28 Heathens: the cap is still ten")

    def test_a_newborn_fills_a_shortage_within_the_rascal_caps(self):
        v = Looks(options=GROW)
        _man, woman = _mother(v)                      # two Heathens, both blue: short of orange and red
        at = v.i32(woman, 0x1C4C)
        v.put32(woman + AGE, at + 42)
        v.seed(first_output((100, 99)))               # the roll says blue
        v.rand_answers.extend([0, 0, 1])
        v.life_tick()
        self.assertEqual(tuple(v.created[0][1][5:7]), (1, 0), "short of orange: an orange newborn")
        # Short of orange (2 of a floor of 7) with both orange Heathens children at the Rascal cap: not orange.
        v = Looks(options=GROW)
        _man, woman = _mother(v)
        for i in range(26):
            v.villager(20 + i, heathen=True, age=100, orange=int(i < 2), red=int(2 <= i < 5), name=f"K{i}")
        at = v.i32(woman, 0x1C4C)
        v.put32(woman + AGE, at + 42)
        v.seed(first_output((100, 99)))
        v.rand_answers.extend([0, 0, 1])
        v.life_tick()
        self.assertEqual(tuple(v.created[0][1][5:7]), (0, 0), "the Rascal cap holds: blue")


@unittest.skipIf(_skip(), _skip() or "")
class PurpleMasters(unittest.TestCase):
    def _master(self, v: Looks, index: int, skill: int, *, role: int = 0, name: str = "") -> int:
        r = v.villager(index, heathen=True, role=role, name=name or f"M{index}")
        v.write(r + SKILLS + 4 * skill, struct.pack("<f", 100.0))
        return r

    def test_the_first_master_of_each_skill_wears_the_purple_mask(self):
        v = Looks()
        v.store_on = True
        farmer = self._master(v, 1, 0)
        second = self._master(v, 2, 0)
        builder = self._master(v, 3, 4)
        v.look(1)
        self.assertEqual(sorted(v.kept), sorted([(farmer, 4), (builder, 4)]), "one a skill: Farming and Building")
        self.assertEqual(sorted(v.masks_logged), [(1, 0, 1), (3, 4, 1)], "each taking a \"Mask changed\" record")
        self.assertNotIn((second, 4), v.kept)
        v.look(1)                                     # (the file written at most once a second)
        words = _tribe_words(v)
        self.assertNotEqual(words[2], 0, "Farming's master kept in the tribe file")
        self.assertNotEqual(words[6], 0, "Building's")

    def test_only_a_blue_master_turns_purple(self):
        """The owner, 2026-12-06: "only blue mastered heathens can change masks into purple, not orange or red
        ones".  An orange or a red master is passed over for the next blue master of the skill; with none, nobody."""
        v = Looks()
        v.store_on = True
        orange = self._master(v, 1, 0)
        v.write(orange + ORANGE, b"\x01")
        red = self._master(v, 2, 0)
        v.write(red + RED, b"\x01")
        blue = self._master(v, 3, 0)
        lone = self._master(v, 4, 4)                  # Building's only master: red
        v.write(lone + RED, b"\x01")
        v.look(1)
        self.assertEqual(v.kept, [(blue, 4)], "the blue master of Farming, past the orange and the red")
        self.assertEqual(v.masks_logged, [(3, 0, 1)])
        self.assertEqual((v.read(orange + ORANGE, 1), v.read(red + RED, 1), v.read(lone + RED, 1)),
                         (b"\x01", b"\x01", b"\x01"), "their own masks kept")
        v.look(1)
        self.assertEqual(_tribe_words(v)[6], 0, "Building: nobody")

    def test_the_next_master_takes_it_after_a_death(self):
        v = Looks()
        v.store_on = True
        first = self._master(v, 1, 2)
        second = self._master(v, 2, 2)
        v.look(1)
        self.assertEqual(v.kept, [(first, 4)])
        self.assertEqual(v.export("VvfpHeathenAgingEventGone", 5, 1, 0, 5), 2, "an island event's death")
        self.assertIn((first, 1), v.kept, "the dead master's stored mask back to blue")
        v.look(2)
        self.assertIn((second, 4), v.kept)
        self.assertEqual(v.masks_logged, [(1, 2, 1), (1, 2, 0), (2, 2, 1)],
                         "taken, given up at the death (before it), taken by the next master: each logged")

    def test_a_master_who_takes_a_puzzle_role_or_loses_the_mastery_frees_the_skill(self):
        """Codex, PR #896: a purple master promoted to the Chief or a puzzle Master (pass_role, retire_elders) no
        longer holds the skill's place; the new role keeps its own mask; the next master takes the purple."""
        v = Looks()
        v.store_on = True
        first = self._master(v, 1, 2)
        second = self._master(v, 2, 2)
        v.look(1)
        self.assertEqual(v.kept, [(first, 4)])
        v.put32(first + ROLE, 13)                     # made the Chief
        v.look(2)
        self.assertNotIn((first, 1), v.kept, "the new role's mask is not overwritten with blue")
        self.assertIn((second, 4), v.kept, "the next master of the skill takes the purple")
        self.assertEqual(v.masks_logged, [(1, 2, 1), (1, 2, 0), (2, 2, 1)])
        # An ordinary master whose mastery is gone goes back to blue and frees the place.
        v = Looks()
        v.store_on = True
        first = self._master(v, 1, 4)
        v.look(1)
        v.write(first + SKILLS + 4 * 4, struct.pack("<f", 90.0))
        v.look(2)
        self.assertIn((first, 1), v.kept, "back to the blue mask")
        self.assertEqual(v.masks_logged, [(1, 4, 1), (1, 4, 0)])
        v.look(3)
        self.assertEqual(_tribe_words(v)[6], 0, "Building's place freed in the tribe file")

    def test_never_a_puzzle_heathen_and_nothing_without_the_mask_store(self):
        v = Looks()
        v.store_on = True
        self._master(v, 1, 3, role=14)                # the Heathen Scientist keeps his own mask
        v.look(1)
        self.assertEqual(v.kept, [])
        v = Looks()
        self._master(v, 1, 3)
        v.look(1)
        self.assertEqual(v.kept, [], "without Origins Icons and Heathens Keep Masks: no purple")
        self.assertEqual(v.masks_logged, [], "and nothing logged")
        v.look(1)
        self.assertEqual(_tribe_words(v)[5], 0, "and nobody written down")


DEVOTION = 5


@unittest.skipIf(_skip(), _skip() or "")
class DevoteeTitles(unittest.TestCase):
    """The owner, 2026-12-05: the purple Devotion master is titled "Esteemed Isolan Devotee" (the first one ever) or
    "Isolan Master Devotee" (anyone later in that place) with the Guardians of Isola Rewrite, and "Heathen Master
    Devotee" without it -- through Story Upgrades' Custom Titles, as the later puzzle holders' titles; taken off
    when the place is given up living (a conversion, the mastery lost), the first one kept in the tribe file."""

    def _village(self, *, isolan: bool) -> Looks:
        v = Looks(story=True)
        v.store_on = True
        if isolan:
            guardians(v)
        return v

    def _devotee(self, v: Looks, index: int, *, name: str = "") -> int:
        r = v.villager(index, heathen=True, name=name or f"D{index}")
        v.write(r + SKILLS + 4 * DEVOTION, struct.pack("<f", 100.0))
        return r

    def test_the_first_is_esteemed_and_the_next_a_master_with_guardians_of_isola(self):
        v = self._village(isolan=True)
        first = self._devotee(v, 1)
        self._devotee(v, 2)
        v.look(1)
        self.assertEqual(v.titles, [(1, "Esteemed Isolan Devotee")])
        v.look(1)
        self.assertEqual(_tribe_words(v)[11], _identity(v, first), "the first one ever, in the tribe file")
        self.assertEqual(v.export("VvfpHeathenAgingEventGone", 5, 1, 0, 5), 2, "an island event's death")
        v.look(2)
        self.assertEqual(v.titles, [(1, "Esteemed Isolan Devotee"), (2, "Isolan Master Devotee")],
                         "the next in that place: a Master Devotee")
        v.look(2)
        self.assertEqual(_tribe_words(v)[11], _identity(v, first), "still the first one")

    def test_without_guardians_of_isola_the_first_is_esteemed_and_the_next_a_heathen_master(self):
        # The owner, 2026-12-05: "yes use Esteemed Heathen Devotee for the first one".
        v = self._village(isolan=False)
        first = self._devotee(v, 1)
        self._devotee(v, 2)
        v.look(1)
        v.look(1)
        self.assertEqual(_tribe_words(v)[11], _identity(v, first), "the first one ever, in the tribe file")
        v.export("VvfpHeathenAgingEventGone", 5, 1, 0, 5)
        v.look(2)
        self.assertEqual(v.titles, [(1, "Esteemed Heathen Devotee"), (2, "Heathen Master Devotee")])

    def test_a_devotee_who_converts_loses_the_title(self):
        v = self._village(isolan=True)
        first = self._devotee(v, 1)
        self._devotee(v, 2)
        v.look(1)
        v.write(first + FACTION, b"\x00")             # preached to: a believer
        v.look(2)
        self.assertEqual(v.titles, [(1, "Esteemed Isolan Devotee"), (1, ""), (2, "Isolan Master Devotee")])

    def test_the_mastery_lost_takes_the_title_off_but_a_new_role_keeps_its_own(self):
        v = self._village(isolan=True)
        first = self._devotee(v, 1)
        v.look(1)
        v.write(first + SKILLS + 4 * DEVOTION, struct.pack("<f", 90.0))
        v.look(1)
        self.assertEqual(v.titles, [(1, "Esteemed Isolan Devotee"), (1, "")])
        v = self._village(isolan=True)
        first = self._devotee(v, 1)
        v.look(1)
        v.put32(first + ROLE, 13)                     # made the Chief: the Chief's title is set by that path
        v.look(1)
        self.assertEqual(v.titles, [(1, "Esteemed Isolan Devotee")], "never taken off over the new role's")

    def test_the_first_devotee_renamed_is_still_the_first(self):
        # Codex (#936): the first Devotee's identity follows a rename, so losing and regaining the mastery
        # afterwards still gives the first one's title.
        v = self._village(isolan=True)
        first = self._devotee(v, 1)
        v.look(1)
        v.write(first + NAME, b"Pua Akikai\0")        # a last name given: a new identity
        v.look(1)
        v.look(1)
        self.assertEqual(_tribe_words(v)[11], _identity(v, first), "word 11 follows the rename")
        v.write(first + SKILLS + 4 * DEVOTION, struct.pack("<f", 90.0))
        v.look(1)
        v.write(first + SKILLS + 4 * DEVOTION, struct.pack("<f", 100.0))
        v.look(1)
        self.assertEqual(v.titles[-1], (1, "Esteemed Isolan Devotee"), "the first one again, not a later one")

    def test_the_rename_planner_rekeys_the_first_devotee(self):
        import tempfile

        import vv_last_names as ln
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / TRIBE_FILE
            words = [1, 2, 0, 0, 0, 0, 0, 0xA1, 5, 6, 0, 0xA1]
            path.write_bytes(struct.pack("<5I", 0x31544856, 3, 5, 12, 1) + struct.pack("<12I", *words))
            plan = ln.Plan({})
            ln._plan_u32_file(plan, path, b"VHT1", {1: 4, 2: 4, 3: 4}, 5, 20, 0, {0xA1: 0xC1}, "Heathen Tribe", {})
            after = struct.unpack_from("<12I", plan.changes[0].updated, 20)
            self.assertEqual((after[7], after[11]), (0xC1, 0xC1), "the Devotion master and the first Devotee")

    def test_a_devotion_master_from_before_the_titles_is_the_first(self):
        v = self._village(isolan=True)
        first = self._devotee(v, 1)
        _tribe_file(v, masters=(0, 0, 0, 0, 0, _identity(v, first)))   # version 2: the master, no title yet
        v.look(1)
        self.assertEqual(v.titles, [(1, "Esteemed Isolan Devotee")], "titled once, as the first")
        v.look(1)
        self.assertEqual(v.titles, [(1, "Esteemed Isolan Devotee")], "once")
        self.assertEqual(_tribe_words(v)[11], _identity(v, first), "written back as version 3")


def _clock_index(v: Looks) -> int:
    """The village's clock: the first living record (its age credit moves the clock)."""
    return next(i for i in range(v.slots) if v.read(v.record(i) + PRESENT, 1) != b"\0")


@unittest.skipIf(_skip(), _skip() or "")
class Generations(unittest.TestCase):
    def test_a_heathen_born_in_the_camp_grows_up_and_pairs_but_never_with_a_parent_or_sibling(self):
        v = Looks(options=GROW)
        man, woman = _mother(v)
        at = v.i32(woman, 0x1C4C)
        v.put32(woman + AGE, at + 42)
        v.rand_answers.extend([0, 0, 1])
        v.life_tick()
        (child_index, _args), = v.created
        child = v.record(child_index)
        self.assertEqual(v.read(child + PRESENT, 1), b"\x01")
        v.put32(child + AGE, 600)                     # grown up
        v.put32(child + 0x1C3C, 600)
        v.put32(child + 0x1B90, 1)                    # a daughter
        for _ in range(6):
            v.credit(v.record(_clock_index(v)), 1)
        self.assertEqual(v.couple_of(child_index), -1, "never paired with her father (her parents are a couple)")
        stranger = v.villager(30, heathen=True, sex=0, name="Rua")
        for _ in range(6):
            v.credit(v.record(_clock_index(v)), 1)
            if v.couple_of(child_index) >= 0:
                break
        self.assertEqual(v.couple_of(child_index), 30, "she pairs with someone who is not kin: a new generation")
        self.assertEqual(stranger, v.record(30))


if __name__ == "__main__":
    unittest.main()
