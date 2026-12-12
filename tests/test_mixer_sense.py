"""The mixer's combinations make sense (the owner, 2026-12-11: "just make the combos make sense";
docs/wip/fix-mixer-events-plan.md, rules R1-R8; src/vv_living_sense.py, data/living_events/sense_rules.json).

  * every Living Event Engine variant passes the rules, and every premise keeps variants;
  * one planted bad combination per rule is caught (R1 cast, R2 button, R3 ending, R4 severity and death,
    R5 frame, R6 order, R7 too few buttons);
  * an elder's death: only on the five end-of-life premises, a villager of 55 or older cast, behind one support or
    give-them-space button of a variant, and only as that button's rare ending;
  * the talk line on a premise that is not a disagreement (R8), the "disagree" sentence only on one that is;
  * the static versions' frame and reorder rules on small hand-made graphs.
"""
from __future__ import annotations

import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_living_mixer as mx  # noqa: E402
import vv_living_sense as ls  # noqa: E402

BANK = mx.Bank()
SENSE = mx.sense(BANK)
LE = mx.generate(BANK, mc=False)
ELDER_END = {"le_art_03", "le_art_09", "le_emo_10", "le_res_05", "le_res_09"}
R = "le_role_"


def endings(v: mx.Variant) -> list[list[str]]:
    return [[x for slot in trio for x in (slot if isinstance(slot, tuple) else (slot,)) if x]
            for trio in v.plan["shown"]]


def check(v: mx.Variant, **change) -> list[str]:
    p = dict(roles=v.plan["roles"], pers=v.plan["personalities_all"], buttons=[i for _k, i in v.plan["choices"]],
             ends=endings(v), frame="dispute" if SENSE.dispute(v.seed) else "talk")
    p.update(change)
    return SENSE.check(v.seed, p["roles"][0], p["roles"][1], p["pers"], p["buttons"], p["ends"], p["frame"])


def first(seed: str) -> mx.Variant:
    return next(v for v in LE if v.seed == seed)


class EveryVariant(unittest.TestCase):
    def test_all_pass(self) -> None:
        bad = {f"{v.manifest_id}/{v.k}": check(v) for v in LE if check(v)}
        self.assertEqual(bad, {})

    def test_every_premise_keeps_variants(self) -> None:
        per = Counter(v.seed for v in LE)
        self.assertEqual({s["id"] for s in BANK.seeds} - set(per), set())
        self.assertTrue(all(n >= 5 for n in per.values()), per.most_common()[-5:])

    def test_three_buttons_each_with_good_and_adverse(self) -> None:
        for v in LE:
            self.assertGreaterEqual(len(v.plan["choices"]), 3, v.manifest_id)
            for ends in endings(v):
                groups = {BANK.arc[x]["group"] for x in ends}
                self.assertIn("good", groups)
                self.assertTrue(groups & {"mixed", "bad"})


class Planted(unittest.TestCase):
    """One bad combination per rule, each caught."""

    def test_r1_cast(self) -> None:
        v = first("le_fam_01")       # a child and their parent
        self.assertTrue(any(p.startswith("R1") for p in check(v, roles=[R + "cook", R + "visiting_isolan"])))

    def test_r1_relation_written(self) -> None:
        v = first("le_fam_02")       # two siblings
        self.assertEqual(v.graph["roles"]["second"].get("relation"), {"sibling_of": "first"})

    def test_r2_button(self) -> None:
        v = first("le_res_09")       # an incurable condition: no magic, no animals
        buttons = [i for _k, i in v.plan["choices"]]
        self.assertTrue(any(p.startswith("R2") for p in check(v, buttons=["le_app_act_06"] + buttons[1:])))

    def test_r3_ending(self) -> None:
        v = first("le_res_09")
        ends = endings(v)
        ends[0] = ends[0] + ["le_arc_rare_06"]       # a lost object returned, in a premise with nothing lost
        self.assertTrue(any(p.startswith("R3") for p in check(v, ends=ends)))

    def test_r4_death_on_two_buttons(self) -> None:
        v = next(v for v in LE if v.seed in ELDER_END and any("le_arc_rare_02" in e for e in endings(v)))
        ends = [e + ["le_arc_rare_02"] for e in endings(v)]
        self.assertTrue(any("R4 death" in p for p in check(v, ends=ends)))

    def test_r4_death_elsewhere(self) -> None:
        v = first("le_odd_04")       # a goat eats a ribbon
        ends = endings(v)
        ends[0] = ends[0] + ["le_arc_rare_02"]
        self.assertTrue(any("R3/R4" in p for p in check(v, ends=ends)))

    def test_r5_frame(self) -> None:
        self.assertTrue(any(p.startswith("R5") for p in check(first("le_res_09"), frame="dispute")))
        self.assertTrue(any(p.startswith("R5") for p in check(first("le_odd_04"), frame="talk")))

    def test_r7_too_few(self) -> None:
        v = first("le_odd_04")
        two = [i for _k, i in v.plan["choices"][:2]]
        self.assertTrue(any(p.startswith("R7") for p in check(v, buttons=two, ends=endings(v)[:2])))


class ElderDeath(unittest.TestCase):
    def test_only_where_the_owner_allowed(self) -> None:
        for v in LE:
            per_button = [any(BANK.arc[x]["group"] == "rare" and SENSE.harm(x) == "death" for x in e)
                          for e in endings(v)]
            if not any(per_button):
                continue
            self.assertIn(v.seed, ELDER_END)
            self.assertEqual(sum(per_button), 1, v.manifest_id)
            i = per_button.index(True)
            self.assertTrue(SENSE.button_classes(v.plan["choices"][i][1]) & {"support", "withdraw"})
            self.assertEqual(v.plan["outcomes"][i][2], "le_arc_rare_02")       # the rare ending, never good/adverse
            ages = [v.graph["roles"][r].get("min_age", 0) for r in ("first", "second")]
            self.assertGreaterEqual(max(ages), 55)

    def test_no_death_or_vanish_on_light_premises(self) -> None:
        for v in LE:
            if SENSE.severity(v.seed) == "light":
                self.assertFalse(any(SENSE.harm(x) in ("death", "vanish", "injury") for e in endings(v) for x in e))


class Frame(unittest.TestCase):
    def test_talk_line_and_dispute_sentence(self) -> None:
        for v in LE:
            text = v.graph["nodes"]["setup"]["text"]
            if SENSE.dispute(v.seed):
                self.assertIn(mx.FRAME_TAIL, text)
            else:
                self.assertNotIn("disagree", text)
                self.assertIn(", talks it over with (second), ", text)


class Static(unittest.TestCase):
    def graph(self, text: str, labels: list[str], harm: bool = False) -> dict:
        nodes = {"p": {"type": "question", "text": text,
                       "choices": [{"label": lb, "next": "e"} for lb in labels]},
                 "e": {"type": "end", "text": "Done.", "effects": [{"do": "kill", "role": "a"}] if harm else []}}
        return {"start": "p", "nodes": nodes, "roles": {}}

    def test_r5_needs_a_dispute(self) -> None:
        self.assertTrue(ls.static_frame_fits("(A) and (b) gather shells.", self.graph("", [])))
        self.assertEqual(ls.static_frame_fits("(A) and (b) argue over the shells.", self.graph("", [])), "")

    def test_r5_never_in_an_emergency(self) -> None:
        self.assertTrue(ls.static_frame_fits("(A) and (b) argue as the storm rolls in.", self.graph("", [])))
        self.assertTrue(ls.static_frame_fits("(A) and (b) argue near the undertow.", self.graph("", [])))

    def test_r5_never_with_harm(self) -> None:
        self.assertTrue(ls.static_frame_fits("(A) and (b) argue.", self.graph("", [], harm=True)))

    def test_r6_order(self) -> None:
        self.assertTrue(ls.order_free(self.graph("Well?", ["Fish", "Rest", "Sing"]), "p"))
        self.assertFalse(ls.order_free(self.graph("Well?", ["Fish", "Rest", "Do both"]), "p"))
        self.assertFalse(ls.order_free(self.graph("Well?", ["Fish", "Instead, rest"]), "p"))
        self.assertFalse(ls.order_free(self.graph("Pick the first option or not.", ["Fish", "Rest"]), "p"))


if __name__ == "__main__":
    unittest.main()
