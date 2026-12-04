"""A Custom Island Event's Faith loss (effect 38 with an amount of -35..-1, cie-v6-binary.md 48).

The owner (2026-12-04): "i want some events to raise and lower heathen and believer faith too, with the potential
to convent either. (not chief or puzzle heathens or protected people)".  A loss writes the Faith field itself, never
through the game's SetFaith 0x467F90 or FAITH_ADD 0x468020, so nobody changes sides: a believer stops at 1, a Heathen
at -67 (CG_FAITH_FLOOR_HEATHEN).  A conversion is its own effect (39 join, 40 apostasy).  A loss is harmful: never a
protected villager, never the chief, the Retired Chief or the puzzles' Heathens (roles 12-17).  A rise still goes
through FAITH_ADD as before.  The test build of the Story DLL runs in the emulator beside New Believers' rendered
executable (tests/test_story_cie_graph_runtime_v6.py's run).
"""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_cie_graph as cg  # noqa: E402
from test_story_custom_island_event import HAVE_EMULATOR, emulated, have_stock  # noqa: E402

if HAVE_EMULATOR:
    from test_story_cie_graph_runtime_v6 import V6

FAITH, HEATHEN, ROLE = 0x1CF0, 0x1CEC, 0x1CFC
SET_FAITH, FAITH_ADD, FACTION_SETTER = 0x467F90, 0x468020, 0x466880
FAITH_EFFECT = 38


@emulated
class FaithLoss(unittest.TestCase):
    def run_effect(self, amount: int, *, faith: int, heathen: bool, pregnant: bool = False,
                   role: int = 0) -> tuple[int, list[str], int]:
        """(Faith after, the game routines called, refused)."""
        if not have_stock("vv5"):
            self.skipTest("no New Believers")
        r = V6("vv5", [(0, "f", 30, "Eve", 0, pregnant)])
        p = r.p
        record = r.v.record(0)
        p.write(record + HEATHEN, b"\1" if heathen else b"\0")
        p.put32(record + FAITH, faith & 0xFFFFFFFF)
        p.put32(record + ROLE, role)
        called: list[str] = []
        p.stub(SET_FAITH, lambda q: (called.append("set_faith"), (0, 8))[1])
        p.stub(FAITH_ADD, lambda q: (called.append("faith_add"), (0, 8))[1])
        p.stub(FACTION_SETTER, lambda q: (called.append("setter"), (0, 4))[1])
        from unicorn import UC_HOOK_CODE
        for va in (SET_FAITH, FAITH_ADD, FACTION_SETTER):
            p.mu.hook_add(UC_HOOK_CODE, p._on_code, begin=va, end=va)
        refused = p.export("VvfpStoryProbeFaithEffect", record, FAITH_EFFECT, amount & 0xFFFFFFFF)
        after = struct.unpack("<i", bytes(p.read(record + FAITH, 4)))[0]
        return after, called, refused

    def test_a_believer_loses_faith_by_a_plain_write(self):
        self.assertEqual(self.run_effect(-10, faith=50, heathen=False), (40, [], 0))

    def test_a_believer_never_falls_below_one(self):
        self.assertEqual(self.run_effect(-35, faith=5, heathen=False), (1, [], 0))

    def test_a_believer_at_one_stays(self):
        self.assertEqual(self.run_effect(-10, faith=1, heathen=False), (1, [], 0))

    def test_a_heathen_loses_faith_and_stays_a_heathen(self):
        self.assertEqual(self.run_effect(-10, faith=-20, heathen=True), (-30, [], 0))

    def test_a_heathen_stops_at_the_floor(self):
        self.assertEqual(self.run_effect(-35, faith=-60, heathen=True), (-67, [], 0))

    def test_a_rise_still_goes_through_the_games_own_routine(self):
        after, called, refused = self.run_effect(10, faith=-20, heathen=True)
        self.assertEqual((called, refused), (["faith_add"], 0))

    def test_a_protected_villager_never_loses_faith(self):
        after, called, refused = self.run_effect(-10, faith=50, heathen=False, pregnant=True)
        self.assertEqual((after, called), (50, []))
        self.assertEqual(refused, 1)

    def test_the_chief_and_the_puzzle_heathens_never_lose_faith(self):
        for role in range(12, 18):
            with self.subTest(role=role):
                after, called, refused = self.run_effect(-10, faith=-40, heathen=True, role=role)
                self.assertEqual((after, called, refused), (-40, [], 1))

    def test_a_loss_is_harmful_to_the_procedural_guard(self):
        if not have_stock("vv5"):
            self.skipTest("no New Believers")
        r = V6("vv5", [(0, "m", 30, "Adam", 0, False)])
        at = r.p.alloc(32)
        for amount, harmful in ((-10, 1), (-1, 1), (10, 0)):
            r.p.write(at, bytes([FAITH_EFFECT, 0, 0, 0]) + struct.pack("<i", amount) + bytes(12))
            self.assertEqual(r.p.export("VvfpStoryProbeProceduralHarmful", at), harmful, amount)


@emulated
class FaithAfterAConversion(unittest.TestCase):
    """Codex on #912: a Faith change after a conversion in the same segment is predicted (and told) from the side and
    the Faith the conversion leaves -- apostasy sets Faith to -10 through SetFaith, so a believer at 1 on a role the
    row lets a Heathen keep (heathens allowed) who leaves and then loses 10 ends at -20 (the loss made is the amount
    predicted, cg_told_amount).  On a believers' role the new Heathen takes vanilla's list only: no loss."""

    ROW = "vv5_heathen_tribe_evolution"       # folds "Heathens can be selected in Island Events"

    def run_graph(self, effects: list, *, faith: int, heathens: str = "never", heathen: bool = False,
                  alias: bool = False) -> tuple[int, int, str]:
        """A villager at `faith` (a Heathen with `heathen`) takes `effects` on one page; `alias` adds "chosen", an
        alias of subject: (Faith after, the side, the words shown)."""
        if not have_stock("vv5"):
            self.skipTest("no New Believers")
        from test_story_cie_graph_runtime_v6 import compiled
        g = {"format": "vvfp-cie-graph", "version": 6, "title": "Faith Test", "games": [5],
             "roles": {"subject": {"kind": "villager", "min_age": 18, "heathens": heathens},
                       **({"chosen": {"kind": "alias", "of": ["subject"]}} if alias else {})},
             "start": "p", "nodes": {"p": {"text": "(Name) thinks it over.", "effects": effects}}}
        r = V6("vv5", [(0, "m", 30, "Adam", 0, False)])
        p = r.p
        record = r.v.record(0)
        p.export("VvfpStoryProbeHeathenAging", 1, 0, 0)
        text = f"vv5\n{self.ROW}\n"
        buf = p.alloc(len(text) + 1)
        p.write(buf, text.encode("ascii") + b"\0")
        p.export("VvfpStoryProbeInstalledPatches", 5, buf)
        p.put32(record + ROLE, 0)
        p.write(record + HEATHEN, b"\1" if heathen else b"\0")
        p.put32(record + FAITH, faith & 0xFFFFFFFF)
        # The game's setter sets the Faith (0x467F90), the faction setter the side (0x466880); FAITH_ADD (0x468020)
        # adds through the setter's rules: -100..100, a Heathen above 0 joins, a convert below 5 is raised to 55.
        p.stub(SET_FAITH, lambda q: (q.put32(q.reg("ecx") + FAITH, q.arg(0)), (0, 8))[1])
        p.stub(FACTION_SETTER, lambda q: (q.write(q.reg("ecx") + HEATHEN, bytes([q.arg(0) & 0xFF])), (0, 4))[1])

        def faith_add(q):
            at = q.reg("ecx")
            old = struct.unpack("<i", bytes(q.read(at + FAITH, 4)))[0]
            new = max(-100, min(100, old + struct.unpack("<i", struct.pack("<I", q.arg(0)))[0]))
            if q.read(at + HEATHEN, 1)[0] and new > 0:
                q.write(at + HEATHEN, b"\0")
                new = 55 if new < 5 else new
            q.put32(at + FAITH, new & 0xFFFFFFFF)
            return 0, 4
        p.stub(FAITH_ADD, faith_add)
        from unicorn import UC_HOOK_CODE
        for va in (SET_FAITH, FACTION_SETTER, FAITH_ADD):
            p.mu.hook_add(UC_HOOK_CODE, p._on_code, begin=va, end=va)
        r.rolls([0] * 40)
        self.assertIsNone(r.queue6(compiled(g)))
        shown = r.walk_through()
        words = " ".join(s[1] for s in shown)
        after = struct.unpack("<i", bytes(p.read(record + FAITH, 4)))[0]
        return after, p.read(record + HEATHEN, 1)[0], words

    LEAVE_THEN_LOSE = [{"do": "apostasy", "role": "subject"}, {"do": "faith", "role": "subject", "amount": -10}]

    def test_apostasy_then_a_loss_on_a_row_role(self):
        after, side, words = self.run_graph(self.LEAVE_THEN_LOSE, faith=1, heathens="allowed")
        self.assertEqual((after, side), (-20, 1), words)

    def test_apostasy_then_a_loss_on_a_believers_role(self):
        after, side, words = self.run_graph(self.LEAVE_THEN_LOSE, faith=1)
        self.assertEqual((after, side), (-10, 1), words)

    def test_a_loss_through_an_alias_of_a_heathens_only_role(self):
        # Codex on #912: the prediction reads the resolved role's row bits (the alias's own spec has none), as the
        # run-time guard does -- a Heathen at -20 cast through `chosen` loses 10.
        after, side, words = self.run_graph([{"do": "faith", "role": "chosen", "amount": -10}],
                                            faith=-20, heathens="only", heathen=True, alias=True)
        self.assertEqual((after, side), (-30, 1), words)

    def test_a_rise_that_converts_below_five_then_a_loss(self):
        # Codex on #912: a Heathen at -5 rises by 6 -- the setter makes the convert 55, not 1 -- then loses 10: 45.
        after, side, words = self.run_graph([{"do": "faith", "role": "subject", "amount": 6},
                                             {"do": "faith", "role": "subject", "amount": -10}],
                                            faith=-5, heathens="only", heathen=True)
        self.assertEqual((after, side), (45, 0), words)

    def test_join_then_a_loss(self):
        # join's SetFaith(20): a believer at 20 then, so a loss of 10 leaves 10.
        after, side, words = self.run_graph([{"do": "join", "role": "subject"},
                                             {"do": "faith", "role": "subject", "amount": -10}],
                                            faith=-30, heathens="only", heathen=True)
        self.assertEqual((after, side), (10, 0), words)


class FaithLossCompiler(unittest.TestCase):
    """The compiler's side: the JSON do-words faith, join and apostasy (cie-v6-binary.md 48)."""

    @staticmethod
    def graph(effects: list, heathens: str = "only") -> dict:
        return {"format": "vvfp-cie-graph", "version": 6, "title": "Faith", "games": [5],
                "roles": {"subject": {"kind": "villager", "min_age": 18, "heathens": heathens}},
                "start": "p", "nodes": {"p": {"text": "(Name) thinks it over.", "effects": effects}}}

    def round_trip(self, effects: list, heathens: str = "only") -> list:
        g, problems = cg.validate(self.graph(effects, heathens))
        self.assertEqual(problems, [])
        return cg.decompile_graph(cg.compile_graph(g))["nodes"]["p"]["effects"]

    def test_faith_rises_and_losses_round_trip(self):
        for amount in (1, 10, 35, -1, -10, -35):
            with self.subTest(amount=amount):
                eff = [{"do": "faith", "role": "subject", "amount": amount}]
                self.assertEqual(self.round_trip(eff), eff)

    def test_join_and_apostasy_round_trip(self):
        self.assertEqual(self.round_trip([{"do": "join", "role": "subject"}]), [{"do": "join", "role": "subject"}])
        self.assertEqual(self.round_trip([{"do": "apostasy", "role": "subject"}], "never"),
                         [{"do": "apostasy", "role": "subject"}])

    def test_a_faith_amount_out_of_range_is_refused(self):
        for amount in (0, 36, -36):
            with self.subTest(amount=amount):
                _, problems = cg.validate(self.graph([{"do": "faith", "role": "subject", "amount": amount}]))
                self.assertTrue(any("faith amount" in p for p in problems), problems)

    def test_a_bad_faith_amount_is_a_problem_never_a_crash(self):
        # Codex on #912: missing, "10", None or a float -- reported, and the later checks never trip over it.
        for heathens in ("never", "only"):
            for eff in ({"do": "faith", "role": "subject"},
                        {"do": "faith", "role": "subject", "amount": "10"},
                        {"do": "faith", "role": "subject", "amount": None},
                        {"do": "faith", "role": "subject", "amount": 1.5},
                        {"do": "faith", "role": "subject", "amount": -2.0}):
                with self.subTest(heathens=heathens, eff=eff):
                    _, problems = cg.validate(self.graph([eff], heathens))
                    self.assertTrue(any("faith amount" in p for p in problems), problems)

    def test_no_wrong_kind_of_value_crashes_the_validator(self):
        # Codex on #912, "fixed in one go": a field of the wrong kind on any effect is a problem, never an exception.
        keys = ("amount", "min", "max", "target", "partner", "with", "size", "age", "babies", "status", "item")
        for do in sorted(cg.EFFECT_CODES):
            for key in keys:
                for bad in (None, "10", 1.5, []):
                    with self.subTest(do=do, key=key, bad=bad):
                        g = self.graph([{"do": do, "role": "subject", key: bad}], "never")
                        g["roles"]["friend"] = {"kind": "villager", "min_age": 18}
                        _, problems = cg.validate(g)        # never raises
                        self.assertIsInstance(problems, list)

    def test_conversions_only_where_they_can_happen(self):
        _, problems = cg.validate(self.graph([{"do": "apostasy", "role": "subject"}], "only"))
        self.assertTrue(any("apostasy never happens to a Heathen" in p for p in problems), problems)
        _, problems = cg.validate(self.graph([{"do": "join", "role": "subject"}], "never"))
        self.assertTrue(any("join only happens to a Heathen" in p for p in problems), problems)

    def test_join_through_an_alias_follows_its_members(self):
        # Codex on #912: an alias of a Heathens-only villager may take join; an alias of a villager who is never a
        # Heathen may not.  (An alias of an alias is refused by the compiler on its own.)
        for heathens, ok in (("only", True), ("never", False)):
            with self.subTest(heathens=heathens):
                g = self.graph([{"do": "join", "role": "chosen"}], heathens)
                g["roles"]["chosen"] = {"kind": "alias", "of": ["subject"]}
                n, problems = cg.validate(g)
                if ok:
                    self.assertEqual(problems, [])
                    self.assertEqual(cg.decompile_graph(cg.compile_graph(n))["nodes"]["p"]["effects"],
                                     [{"do": "join", "role": "chosen"}])
                else:
                    self.assertTrue(any("join only happens to a Heathen" in p for p in problems), problems)

    def test_join_on_a_heathen_ok_role_and_its_alias(self):
        # Codex on #912: a "heathen_ok" role (33c, cast among the Heathens) may take join, directly and through an
        # alias; so may every "heathens" mode but never.
        for target in ("subject", "chosen"):
            with self.subTest(target=target):
                g = self.graph([{"do": "join", "role": target}], "never")
                g["roles"]["subject"] = {"kind": "villager", "min_age": 18, "heathen_ok": True}
                g["roles"]["chosen"] = {"kind": "alias", "of": ["subject"]}
                n, problems = cg.validate(g)
                self.assertEqual(problems, [])
                cg.compile_graph(n)
        for mode in ("allowed", "only", "kin"):
            with self.subTest(mode=mode):
                g = self.graph([{"do": "join", "role": "subject"}], mode)
                self.assertFalse([p for p in cg.validate(g)[1] if "join only happens" in p])
        # "believers_only": false (any faith) may be a Heathen too; true (the default) never.
        for any_faith, ok in ((False, True), (True, False)):
            with self.subTest(believers_only=any_faith):
                g = self.graph([{"do": "join", "role": "subject"}], "never")
                g["roles"]["subject"] = {"kind": "villager", "min_age": 18, "believers_only": any_faith}
                refused = [p for p in cg.validate(g)[1] if "join only happens" in p]
                self.assertEqual(not refused, ok, refused)

    def test_a_heathen_ok_role_keeps_vanillas_list(self):
        # 33c: the engine's loader refuses a Faith loss (or anything off vanilla's list) on a heathen_ok role, so
        # the compiler does too; a Faith rise is fine.
        for eff, ok in (({"do": "faith", "role": "subject", "amount": 10}, True),
                        ({"do": "faith", "role": "subject", "amount": -10}, False),
                        ({"do": "apostasy", "role": "subject"}, False)):
            with self.subTest(eff=eff):
                g = self.graph([eff], "never")
                g["roles"]["subject"] = {"kind": "villager", "min_age": 18, "heathen_ok": True}
                problems = cg.validate(g)[1]
                self.assertEqual(not any("heathen_ok" in p for p in problems), ok, problems)

    def test_a_loss_is_harmful_and_a_rise_is_not(self):
        self.assertTrue(cg._harmful({"do": "faith", "role": "subject", "amount": -5}, [5]))
        self.assertFalse(cg._harmful({"do": "faith", "role": "subject", "amount": 5}, [5]))

    def test_the_auto_lines(self):
        self.assertEqual(cg.AUTO_LINES["faith-"], "<R>'s Faith falls by <N>.")


if __name__ == "__main__":
    unittest.main()
