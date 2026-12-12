"""Player Events (src/vv_player_events.py, docs/player-events-format.md): the plain-text format, its checks, the
compile into the collection's own files, the AI prompt, and the round trip of the built-in events.

Run alone: python -m pytest -p no:xdist tests/test_player_events.py"""
from __future__ import annotations

import json
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import vv_cie_graph as cie  # noqa: E402
import vv_event_content as content  # noqa: E402
import vv_player_events as pe  # noqa: E402

DOC = (ROOT / "docs" / "player-events-format.md").read_text(encoding="utf-8")


def doc_block(start: str) -> str:
    """The doc's code block that starts with `start`."""
    for block in re.findall(r"```\n(.*?)```", DOC, re.S):
        if block.startswith(start):
            return block
    raise AssertionError(f"no example starting {start!r} in the doc")


def one(text: str) -> pe.Item:
    items = pe.parse_text(text, "t.txt")
    assert len(items) == 1, [i.title for i in items]
    return items[0]


def compiled(text: str) -> pe.Compiled:
    it = one(text)
    assert not it.problems, [str(p) for p in it.problems]
    c, probs = pe.compile_item(it, "pl_test_001")
    assert c is not None, probs
    return c


SIMPLE = """\
Title: The Coconut That Would Not Open
Applies to: VV1, VV3
Themes: comedy
Event:
(Name) has been trying to open the same coconut since sunrise.
Choice 1: Lend a Hand
* Outcome A (weight 3): (Name) and (helper) crack it open together.
  Effect: FOOD GAIN (small)
* Outcome B: The coconut rolls into the sea.
  Effect: INJURY helper (minor)
Choice 2: Leave (Him/Her) to It
* Outcome A: (Name) invents a splitting wedge.
  Effect: SKILL + Building a little
"""


class SimpleEvents(unittest.TestCase):
    def test_the_owner_layout_builds_a_question_with_random_outcomes(self):
        c = compiled(SIMPLE)
        g = c.graph
        self.assertEqual(c.games, [1, 3])
        self.assertEqual(g["start"], "ask")
        ask = g["nodes"]["ask"]
        self.assertEqual(ask["type"], "question")
        self.assertEqual([ch["label"] for ch in ask["choices"]], ["Lend a Hand", "Leave (Him/Her) to It"])
        branch = g["nodes"]["c1"]
        self.assertEqual(branch["type"], "branch")
        self.assertEqual([ch["weight"] for ch in branch["children"]], [3, 1])
        self.assertEqual(ask["choices"][1]["next"], "c2o1")          # one outcome: no roll
        self.assertEqual(list(g["roles"]), ["subject", "helper"])
        self.assertEqual(g["nodes"]["c1o2"]["effects"][0]["do"], "health_change")
        self.assertEqual(g["nodes"]["c1o2"]["effects"][0]["role"], "helper")
        self.assertTrue(c.cieg.startswith(b"CIEG"))

    def test_the_new_layout_and_its_effect_table(self):
        text = ("NEW-001 — THE BASKET LEFT IN THE RAIN   [VV1, VV2]\n"
                "A basket of fruit sat in the rain.\n"
                "  [Choice] Tip It Out\n"
                "      (Random outcome 1 of 2)\n"
                "      The top layer is sound, and the villagers rescue a little food.\n"
                "      (Random outcome 2 of 2)\n"
                "      The bottom has gone sour.\n"
                "  [Choice] Hang It High\n"
                "      (Random outcome 1 of 2)\n"
                "      The net holds.\n"
                "      (Random outcome 2 of 2)\n"
                "      The net sags.\n"
                "NEW-001 | A1 | FOOD GAIN (small) | \"The top layer is sound, and the villagers rescue a little food.\"\n"
                "NEW-001 | A2 | FOOD LOSS (small) | \"The bottom has gone sour.\"\n")
        c = compiled(text)
        self.assertEqual(c.title, "The Basket Left in the Rain")
        self.assertEqual(c.games, [1, 2])
        fx = c.graph["nodes"]["c1o2"]["effects"]
        self.assertEqual(fx[0]["do"], "food")
        self.assertLess(fx[0]["per_game"]["1"][0], 0)

    def test_title_case_is_checked_for_titles_and_choices(self):
        it = one(SIMPLE.replace("Lend a Hand", "lend a hand").replace("Would Not Open", "would not open"))
        words = " ".join(p.text for p in it.problems)
        self.assertIn("title is not in Title Case", words)
        self.assertIn("choice is not in Title Case", words)
        self.assertIsNone(pe.title_case_problem("The Basket Left in the Rain"))
        self.assertIsNone(pe.title_case_problem("RESTORE IT CAREFULLY"))

    def test_carriers_are_born_female_adults_unless_any_birth_sex(self):
        text = SIMPLE.replace("Effect: SKILL + Building a little", "Effect: PREGNANT mother WITH father")
        c = compiled(text)
        e = c.graph["nodes"]["c2o1"]["effects"][0]
        self.assertEqual((e["do"], e["role"], e.get("partner")), ("pregnant", "mother", "father"))
        self.assertNotIn("any_birth_sex", e)
        self.assertGreaterEqual(c.graph["roles"]["mother"]["min_age"], 18)
        e2 = compiled(text.replace("WITH father", "WITH father (ANY BIRTH SEX)")).graph["nodes"]["c2o1"]["effects"][0]
        self.assertTrue(e2["any_birth_sex"])

    def test_a_deadly_event_is_tagged_for_the_casualty_limit(self):
        c = compiled(SIMPLE.replace("Effect: INJURY helper (minor)", "Effect: DEATH helper"))
        # The engine counts kill / vanish / ... itself (the casualty limit below 61); the content filters for deaths
        # are written in.
        self.assertIn("island_event_filter_f03", c.graph["patches"])

    def test_bad_lines_are_reported_with_their_line_and_the_rest_installs(self):
        text = SIMPLE.replace("Effect: FOOD GAIN (small)", "Effect: FOOD RAIN (small)") + "\n" + SIMPLE.replace(
            "The Coconut That Would Not Open", "The Second Coconut")
        items = pe.parse_text(text, "t.txt")
        self.assertEqual(len(items), 2)
        self.assertTrue(items[0].problems)
        self.assertEqual(items[0].problems[0].line, 8)
        self.assertFalse(items[1].problems)

    def test_guardians_of_isola_words_are_added_in_new_believers(self):
        text = SIMPLE.replace("Applies to: VV1, VV3", "Applies to: VV5").replace(
            "since sunrise.", "since sunrise, watched by two Heathens.")
        g = compiled(text).graph
        v = g["nodes"]["ask"]["variants"]
        self.assertTrue(any("Isolans" in x["text"] for x in v))

    def test_guardians_of_isola_believer_words(self):
        cases = {
            # The tribe as against the Isolans (the sentence names them): the tribe, its verb agreeing.
            "The believers gather while the Isolans watch.": "The tribe gathers while the Isolans watch.",
            "The believers are worried about the Heathens, and they talk.":
                "The tribe is worried about the Isolans, and they talk.",
            "All the believers have gone home; the Isolans stay.": "The whole tribe has gone home; the Isolans stay.",
            "The believers carry torches past the Isolan camp.": "The tribe carries torches past the Isolan camp.",
            "The believers quickly hurry from the Isolans.": "The tribe quickly hurry from the Isolans.",   # an adverb
            "The believers watched the Heathens.": "The tribe watched the Isolans.",
            "Our believers don't agree with the Isolans.": "The tribe doesn't agree with the Isolans.",
            "A believer smiles at an Isolan.": "A tribe member smiles at an Isolan.",
            "Two believers argue with a Heathen.": "Two tribe members argue with an Isolan.",
            # A person of faith (against a skeptic): the faithful, a villager of faith.
            "The believers gather.": "The faithful gather.",
            "Believers maintain it was a sign.": "The faithful maintain it was a sign.",
            "Some believers question it.": "Some of the faithful question it.",
            "A believer smiles.": "A villager of faith smiles.",
            "Two believers argue.": "Two villagers of faith argue.",
            "the new believers arrive": "the newcomers arrive",
            "New Believers is the game.": "New Believers is the game.",
        }
        for before, after in cases.items():
            self.assertEqual(pe._guardians(before), after, before)
        text = SIMPLE.replace("Applies to: VV1, VV3", "Applies to: VV5").replace(
            "since sunrise.", "since sunrise, watched by a believer.")
        v = compiled(text).graph["nodes"]["ask"]["variants"]
        self.assertTrue(any("a villager of faith" in x["text"] for x in v))
        self.assertIn("rather than \"believers\"", pe.ai_prompt())


class EveryEffectWord(unittest.TestCase):
    CASES = {
        "FOOD GAIN (huge)": "food", "TECH LOSS (normal)": "tech", "FOOD GAIN 200 TO 800": "food",
        "TECH AWARD (small)": "tech", "PAY AWARD": "pay_award", "SKILL - Research some": "skill",
        "MASTER Healing": "skill", "SKILL SET Healing 50": "skill", "LIKE + swimming": "preference",
        "DISLIKE - snakes": "preference", "LIKE + random": "preference", "INJURY fisher (serious)": "health_change",
        "ILLNESS fisher": "sick", "HEALTH fisher +10 TO +20": "health_change", "HEAL fisher": "health",
        "DEATH fisher CAUSE \"Lost at sea\"": "kill", "DISAPPEARS (fisher)": "vanish",
        "LOST FOREVER fisher": "die_unrecovered", "PREGNANCY LOSS mother": "baby_lost",
        "BIRTH THEN DEATH mother": "birth_then_die", "EARLY BIRTH mother": "deliver_early",
        "NEW VILLAGER (adult)": "new_villager", "DUPLICATE OF fisher": "new_villager", "CLONE OF fisher": "clone",
        "PREGNANT mother": "pregnant", "NURSING father WITH mother (ANY BIRTH SEX)": "nursing",
        "NEW LOOK (both) fisher": "appearance", "OLD LOOK fisher": "old_look", "SEX CHANGE fisher": "sex_change",
        "BODY SWAP fisher WITH cook": "body_swap", "LOSE NAME fisher": "lose_name", "CHANGE NAME fisher": "change_name",
        "CHANGE AGE fisher YOUNGER 5 YEARS": "change_age", "CHANGE AGE fisher TO elder": "change_age",
        "MOOD GOOD fisher": "mood", "CELEBRATE": "celebrate", "DAMAGE (small)": "damage",
        "BECOMES HEATHEN fisher": "status", "STORY MUTE fisher": "trait",
        "FAITH fisher +10": "faith", "FAITH fisher -10": "faith", "JOINS THE TRIBE fisher": "join",
        "LEAVES FOR THE ENCAMPMENT fisher": "apostasy",
        "ACTION fisher \"Dance\"": "action",
        "CURE fisher": "cure", "REPAIR": "repair", "YOUNG LOOK fisher": "young_look",
        "SKILL + BEST some": "skill", "EVERYONE: MOOD GOOD": "mood", "EVERY HEALER: SKILL + Healing some": "skill",
        "3 RANDOM VILLAGERS: ILLNESS": "sick", "NEW VILLAGER (adult woman)": "new_villager",
        "NEW BABY OF THE NEWCOMERS": "new_villager", "PREGNANT mother WITH father (TWINS)": "pregnant",
        "CHANGE AGE fisher OLDER 20 YEARS (NEVER PAST ELDER)": "change_age", "CLONE OF newcomer": "clone",
        "OTHER PRESENTATION fisher": "presentation",
        # The trader and Village Moments kinds (the owner's words, 2026-11-20); New Believers' goods and weather.
        "SUPPLY GAIN 3 noni": "supply", "SUPPLY LOSS 2 TO 5 collectible": "supply",
        "TRADE 150 food FOR 400 tech": "trade", "GROUP song": "group", "GROUP stories cook": "group",
        "GROUP WORK Farming": "group", "NEXT EVENT SOONER 2 TO 6 HOURS": "village",
        "NEXT EVENT LATER 12 HOURS": "village", "TECH LEVEL UP Medicine": "village", "TECH LEVEL DOWN": "village",
        "WEATHER rain": "village",
    }

    def test_the_new_kinds_carry_their_fields(self):
        def first(words):
            return pe.plain_effect(words).effects[0]
        self.assertEqual(first("EVERYONE: MOOD GOOD")["target"], {"all": True})
        self.assertNotIn("role", first("EVERYONE: MOOD GOOD"))
        self.assertEqual(first("EVERY HEALER: SKILL + Healing some")["target"], {"skill": "Healing"})
        self.assertEqual(first("3 RANDOM VILLAGERS: ILLNESS")["target"], {"random": 3})
        self.assertTrue(first("SKILL + BEST some")["best"])
        self.assertEqual(first("NEW VILLAGER (adult woman)")["sex"], "female")
        self.assertTrue(first("NEW BABY OF THE NEWCOMERS")["child_of_newest"])
        self.assertEqual(first("PREGNANT mother WITH father (TWINS OR TRIPLETS)")["babies"], "roll")
        self.assertEqual(first("CHANGE AGE fisher OLDER 20 YEARS (NEVER PAST ELDER)")["max_age"], 75)
        self.assertEqual(first("CLONE OF newcomer")["role"], "$newest")
        self.assertIsInstance(pe.plain_effect("EVERYONE: DEATH"), str)

    def test_every_plain_word_effect(self):
        for words, do in self.CASES.items():
            got = pe.plain_effect(words)
            self.assertNotIsInstance(got, str, (words, got))
            self.assertEqual(got.effects[0]["do"], do, words)

    def test_every_effect_kind_of_the_engine_has_plain_words(self):
        kinds = {do for do in self.CASES.values()}
        engine = set(cie.EFFECT_CODES) - {"skill_set"}
        self.assertEqual(engine - kinds, set())

    def test_the_effects_compile_in_a_new_believers_event(self):
        lines = [w for w in self.CASES if not w.startswith(("ACTION", "PAY AWARD"))]
        text = ("Title: Every Effect\nApplies to: VV5\nRole mother: nursing parent\n"
                "Role cook: adult\nRole father: adult\nEvent:\n(Name) wakes up.\nChoice 1: Go\n")
        for k, w in enumerate(lines):
            text += f"* Outcome {k}: Something happens.\n  Effect: {w}\n"
        text += "Choice 2: Stay\n* Outcome A: Nothing happens.\n"
        it = one(text)
        self.assertFalse(it.problems, [str(p) for p in it.problems])
        c, probs = pe.compile_item(it, "pl_every_001")
        self.assertIsNotNone(c, probs)


class VillageEffectWords(unittest.TestCase):
    """SUPPLY, TRADE, GROUP, NEXT EVENT, TECH LEVEL and WEATHER (the owner's approved words, 2026-11-20): each line
    compiles into the engine's own effect and decompiles to the same effect (text -> .cieg -> effect); food and tech are
    never SUPPLY, and sickness / cure for everyone stay EVERYONE: ILLNESS / EVERYONE: CURE."""

    LINES = {   # line -> the games of its event
        "SUPPLY GAIN 3 cloth": "VV4", "SUPPLY GAIN 200 TO 500 berries": "VV1",
        "SUPPLY LOSS 2 cutting tools": "VV4", "SUPPLY LOSS 10 TO 40 yellow fruit": "VV4",
        "SUPPLY GAIN 1 collectible": "VV2, VV3, VV4, VV5", "TRADE 150 food FOR 400 tech": "VV1, VV2, VV3, VV4, VV5",
        "TRADE 200 honey FOR 600 tech": "VV3", "GROUP song": "VV1, VV5", "GROUP stories elder": "VV2",
        "GROUP WORK Farming": "VV3", "NEXT EVENT SOONER 2 TO 6 HOURS": "VV1", "NEXT EVENT LATER 12 HOURS": "VV2",
        "TECH LEVEL UP Medicine": "VV5", "TECH LEVEL DOWN": "VV4", "WEATHER rain": "VV3, VV4, VV5",
        "WEATHER sun": "VV4, VV5",
    }

    def test_text_compiled_text(self):
        for line, games in self.LINES.items():
            with self.subTest(line=line):
                text = (f"Title: Village Words\nApplies to: {games}\nRole elder: elder\nEvent:\n(Name) looks around.\n"
                        f"Choice 1: Go\n* Outcome A: Something changes.\n  Effect: {line}\n"
                        "Choice 2: Stay\n* Outcome A: Nothing happens.\n")
                c = compiled(text)
                back = cie.decompile_graph(c.cieg)
                effects = [e for n in back["nodes"].values() for e in n.get("effects") or []]
                self.assertEqual(len(effects), 1, effects)
                want = [e for n in c.graph["nodes"].values() for e in n.get("effects") or []]
                self.assertEqual(effects, want)

    def test_the_words_carry_their_fields(self):
        def first(words):
            return pe.plain_effect(words).effects[0]
        self.assertEqual(first("SUPPLY LOSS 2 TO 5 soap"), {"do": "supply", "item": "soap", "min": -5, "max": -2})
        self.assertEqual(first("TRADE 150 food FOR 1 collectible"),
                         {"do": "trade", "give": "food", "give_amount": 150, "get": "collectible", "get_amount": 1})
        self.assertEqual(first("GROUP WORK healing"), {"do": "group", "kind": "work", "who": "all", "skill": "Healing"})
        self.assertEqual(first("GROUP dance"), {"do": "group", "kind": "dance", "who": "all"})
        self.assertEqual(first("NEXT EVENT SOONER 6 TO 2 HOURS"),
                         {"do": "village", "what": "event_timer", "min": -6, "max": -2})
        self.assertEqual(first("TECH LEVEL UP food mastery"),
                         {"do": "village", "what": "tech_level", "step": 1, "area": "Food Mastery"})
        self.assertEqual(first("WEATHER Fog"), {"do": "village", "what": "weather", "weather": "fog"})

    def test_what_the_words_refuse(self):
        for line in ("SUPPLY GAIN 5 food", "SUPPLY LOSS 3 tech", "SUPPLY GAIN 2 pebbles", "TRADE 5 food FOR 2 pebbles",
                     "GROUP sick", "GROUP cure", "GROUP effect"):
            with self.subTest(line=line):
                self.assertIsInstance(pe.plain_effect(line), str)
        self.assertIn("FOOD GAIN", pe.plain_effect("SUPPLY GAIN 5 food"))


class ChangeNameToAFixedName(unittest.TestCase):
    """Effect 33 with a fixed name (engine 00e56af2c): the string field; the engine's name rule."""

    def test_the_name_compiles_into_the_effect_string_and_back(self):
        c = compiled(SIMPLE.replace("Effect: SKILL + Building a little", "Effect: CHANGE NAME TO Lani"))
        e = c.graph["nodes"]["c2o1"]["effects"][0]
        self.assertEqual((e["do"], e["name"]), ("change_name", "Lani"))
        back = cie.decompile_graph(c.cieg)
        names = [x.get("name") for n in back["nodes"].values() for x in n.get("effects", [])
                 if x["do"] == "change_name"]
        self.assertEqual(names, ["Lani"])
        c2 = compiled(SIMPLE.replace("Effect: SKILL + Building a little",
                                     "Effect: CHANGE NAME helper TO Mary-Ann O'Neil"))
        e2 = c2.graph["nodes"]["c2o1"]["effects"][0]
        self.assertEqual((e2["role"], e2["name"]), ("helper", "Mary-Ann O'Neil"))
        rnd = compiled(SIMPLE.replace("Effect: SKILL + Building a little", "Effect: CHANGE NAME"))
        self.assertNotIn("name", rnd.graph["nodes"]["c2o1"]["effects"][0])

    def test_a_bad_name_is_a_line_numbered_problem(self):
        for bad in ("1Lani", "Lani!", "A" * 32, "La_ni"):
            it = one(SIMPLE.replace("Effect: SKILL + Building a little", f"Effect: CHANGE NAME TO {bad}"))
            self.assertTrue(any(p.line == 13 and "CHANGE NAME" in p.text for p in it.problems), (bad, it.problems))
        _g, probs = cie.normalize({"format": cie.FORMAT, "version": 6, "title": "T", "games": [1],
                                   "roles": {"subject": {"kind": "villager"}}, "start": "a",
                                   "nodes": {"a": {"text": "Hi.", "effects": [
                                       {"do": "change_name", "name": "Bad!"}]}}})
        self.assertTrue(any("change_name name" in p for p in probs))
        self.assertTrue(cie.CHANGE_NAME_RE.match("Dr. Lani"))
        self.assertFalse(cie.CHANGE_NAME_RE.match("Lani "))


class TwoClones(unittest.TestCase):
    """Up to two clones of a villager (the owner): "count" 1 or 2, effect 30's value a (engine 3a670e469)."""

    def effect(self, words: str) -> dict:
        c = compiled(SIMPLE.replace("Effect: SKILL + Building a little", f"Effect: {words}"))
        e = c.graph["nodes"]["c2o1"]["effects"][0]
        back = cie.decompile_graph(c.cieg)
        again = [x for n in back["nodes"].values() for x in n.get("effects", []) if x["do"] == "clone"]
        self.assertEqual(again[0].get("count"), e.get("count"))
        return e

    def test_one_or_two_clones(self):
        self.assertNotIn("count", self.effect("CLONE OF helper"))
        self.assertEqual(self.effect("CLONE OF helper (2)")["count"], 2)
        self.assertEqual(self.effect("TWO CLONES OF helper")["count"], 2)
        self.assertNotIn("count", self.effect("CLONE OF helper (1)"))

    def test_more_than_two_is_refused(self):
        self.assertIsInstance(pe.plain_effect("CLONE OF helper (3)"), str)


class VillageSolidarityTag(unittest.TestCase):
    """"Solidarity: raise|lower|neutral" under an outcome: the page's node tag (cie-v6-binary.md 44)."""

    TAGGED = SIMPLE.replace("  Effect: FOOD GAIN (small)\n", "  Effect: FOOD GAIN (small)\n  Solidarity: Raise\n") \
                   .replace("  Effect: INJURY helper (minor)\n", "  Effect: INJURY helper (minor)\n  Solidarity: lower\n")

    @staticmethod
    def node_flags(cieg: bytes) -> dict[str, int]:
        """Each node's flags byte (byte 3 of its record), read straight from the compiled file."""
        h = cie._HEADER6.unpack_from(cieg, 0)
        n_node, n_string, o_node, o_string = h[10], h[15], h[19], h[25]
        offs = [struct.unpack_from("<I", cieg, o_string + 4 * i)[0] for i in range(n_string)]
        base = o_string + 4 * n_string
        out = {}
        for i in range(n_node):
            rec = o_node + i * cie._NODE.size
            sid = struct.unpack_from("<H", cieg, rec + 4)[0]
            name = cieg[base + offs[sid]:cieg.index(b"\0", base + offs[sid])].decode("ascii")
            out[name] = cieg[rec + 3]
        return out

    def test_the_line_tags_the_outcome_page_and_compiles_to_the_flag_bits(self):
        c = compiled(self.TAGGED)
        nodes = c.graph["nodes"]
        self.assertEqual(nodes["c1o1"]["solidarity"], "raise")
        self.assertEqual(nodes["c1o2"]["solidarity"], "lower")
        self.assertNotIn("solidarity", nodes["c2o1"])
        flags = self.node_flags(c.cieg)
        # bits 2-3 (cie-v6-binary.md 44; vv_cie_graph NODE_SOLIDARITY_SHIFT 2, story_graph.inc CG_NODE_SOLIDARITY 12)
        self.assertEqual(flags["c1o1"], 4)          # raise: code 1 in bits 2-3
        self.assertEqual(flags["c1o2"], 8)          # lower: code 2
        self.assertEqual(flags["c2o1"], 0)
        back = cie.decompile_graph(c.cieg)
        self.assertEqual(back["nodes"]["c1o1"]["solidarity"], "raise")
        self.assertEqual(back["nodes"]["c1o2"]["solidarity"], "lower")
        self.assertNotIn("solidarity", back["nodes"]["c2o1"])
        neutral = compiled(SIMPLE.replace("* Outcome B: The coconut rolls into the sea.\n",
                                          "* Outcome B: The coconut rolls into the sea.\n  Solidarity: neutral\n"))
        self.assertEqual(self.node_flags(neutral.cieg)["c1o2"], 12)     # neutral: code 3 in bits 2-3

    def test_the_tag_round_trips_through_the_full_format(self):
        it = one(self.TAGGED)
        text = pe.full_text(it.graph, {})
        self.assertIn("  solidarity: raise\n", text)
        again = one(text)
        self.assertEqual([str(p) for p in again.problems], [])
        self.assertEqual(again.graph["nodes"]["c1o1"]["solidarity"], "raise")
        self.assertEqual(again.graph["nodes"]["c1o2"]["solidarity"], "lower")
        c, probs = pe.compile_item(again, "pl_test_001")
        self.assertIsNotNone(c, probs)
        self.assertEqual(self.node_flags(c.cieg), self.node_flags(compiled(self.TAGGED).cieg))

    def test_another_word_is_refused(self):
        it = one(SIMPLE.replace("  Effect: FOOD GAIN (small)\n", "  Effect: FOOD GAIN (small)\n  Solidarity: up\n"))
        self.assertTrue(any(p.line == 9 and "not raise, lower or neutral" in p.text for p in it.problems),
                        [str(p) for p in it.problems])

    def test_the_prompt_offers_the_line(self):
        text = pe.ai_prompt()
        self.assertIn('"Solidarity: raise", "Solidarity: lower" or "Solidarity: neutral" under an outcome', text)
        self.assertIn("unless the Village Solidarity patch is on", text)
        _g, probs = cie.normalize({"format": cie.FORMAT, "version": 6, "title": "T", "games": [1],
                                   "roles": {"subject": {"kind": "villager"}}, "start": "a",
                                   "nodes": {"a": {"text": "Hi.", "effects": [{"do": "clone", "count": 3}]}}})
        self.assertTrue(any("clone count is 1 or 2" in p for p in probs))

    def test_the_record_holds_the_count(self):
        g = {"format": cie.FORMAT, "version": 6, "title": "T", "games": [1], "roles": {"subject": {"kind": "villager"}},
             "start": "a", "nodes": {"a": {"text": "Hi.", "effects": [{"do": "clone", "count": 2}]}}}
        data = cie.compile_graph(cie.load(g))
        record = struct.pack("<BBBBii", cie.EFFECT_CODES["clone"], 0, 0, 0, 2, 0)
        self.assertIn(record, data)
        self.assertIn("TWO CLONES", pe.FORMAT_SECTION)


class LoseNameNeedsABump(unittest.TestCase):
    """The owner: a "?" name only comes from a bump on the head or something like it -- a soft warning, never an
    error."""

    def test_a_lose_name_page_without_a_cause_warns_but_installs(self):
        text = SIMPLE.replace("Effect: SKILL + Building a little", "Effect: LOSE NAME")
        it = one(text)
        self.assertFalse(it.problems)
        self.assertEqual(len(it.warnings), 1)
        self.assertEqual(it.warnings[0].line, 12)
        self.assertIn("Warning (not an error)", it.warnings[0].text)
        self.assertIsNotNone(pe.compile_item(it, "pl_t_001")[0])
        self.assertTrue(any("Warning" in p.text for p in pe.check_items([it])))
        bumped = one(text.replace("(Name) invents a splitting wedge.",
                                  "A falling coconut knocks (Name) on the head."))
        self.assertEqual(bumped.warnings, [])
        self.assertIn("bump on the head", pe.FORMAT_SECTION)
        self.assertIn("bump on the head", DOC)


class FormatSectionMatchesTheParser(unittest.TestCase):
    """The prompt's format section is what the parser reads: its example parses and compiles, and every effect it
    lists is a line the parser accepts."""

    def test_the_prompt_example_parses_and_compiles(self):
        fmt = pe.FORMAT_SECTION
        example = fmt[fmt.index("Title: The Coconut"):fmt.index("Names and pronouns")]
        compiled(example)

    def test_every_effect_the_prompt_lists_is_accepted(self):
        fmt = pe.FORMAT_SECTION
        section = fmt[fmt.index("Gameplay effects"):fmt.index("Optional lines")]
        samples = {"<skill>": "Healing", "<thing>": "swimming", "<who>": "fisher", "<n>": "5", "<name>": "Lani",
                   "<0-100>": "50", "<the game's own action words>": "Dance", "<m>": "9", "<good>": "noni",
                   "<kind>": "song", "<area>": "Medicine", "<weather>": "rain"}
        found = 0
        for phrase in pe.EFFECT_VOCABULARY:
            line = phrase
            for k, v in samples.items():
                line = line.replace(k, v)
            line = line.replace("a little|some|a lot|hugely", "a little").replace("[<who>|everyone]", "")
            line = re.sub(r"\[([^\]]*)\]", r"\1", line)
            line = re.sub(r"([A-Za-z0-9<>]+)(?:\|[A-Za-z0-9<>]+)+", r"\1", line)
            line = line.replace("<who>", "fisher").replace("(size)", "(small)").replace("...", "some").strip()
            got = pe.plain_effect(line)
            self.assertNotIsInstance(got, str, (phrase, line, got))
            head = phrase.split(" <")[0].split(" (")[0].split(" +")[0].split(" -")[0].split(" [")[0]
            head = re.sub(r" \d.*", "", head)
            self.assertIn(head.split("|")[0], section, phrase)
            found += 1
        self.assertGreater(found, 30)

    def test_every_craft_the_prompt_lists_parses_to_its_skills(self):
        # The prompt's crafts lines (style guide 8c) are read back word by word: each "words = Skill or Skill" group
        # must be what the parser gives for "SKILL + <craft> some".
        text = re.sub(r"\s+", " ", pe.ai_prompt())
        m = re.search(r"so <skill> may also be a craft: (.+?)\. Where two skills", text)
        self.assertIsNotNone(m, "the prompt lists the crafts")
        groups = 0
        for group in m.group(1).split("; "):
            words, skills = group.split(" = ")
            want = skills.split(" or ")
            for word in words.split(", "):
                with self.subTest(craft=word):
                    got = pe.plain_effect(f"SKILL + {word} some")
                    self.assertNotIsInstance(got, str, got)
                    self.assertEqual(got.effects[0]["skills"], want)
            groups += 1
        self.assertGreaterEqual(groups, 8)
        self.assertIn("Doubt is flavor only", text)
        self.assertIn("a doodle is not a sigil", text)
        self.assertIn("Only in VV4, which has cloth bolts, does it use up the village's real cloth bolts", text)
        self.assertIn("sails, awnings, patching roofs and huts, mending nets, bandaged repairs", text)

    def test_the_prompt_keeps_the_owner_sections_and_takes_the_players_parts(self):
        s = pe.Settings(count=3, favour=["sea"], rules={"no_deaths": True})
        text = pe.ai_prompt(5, s, "Themes: sea\nNo talking animals.\n# a note\n")
        for heading in ("1. Study My Events First", "2. Create an Interesting Story", "5. Respect My Content Rules",
                        "6. Respect Isola's World and Lore", "9. Output Format", "Final Instruction"):
            self.assertIn(heading, text)
        self.assertIn("Write Three Original Virtual Villagers Island Events", text)
        self.assertIn("distinct from the others", text)
        self.assertIn("THE PLAYER'S OWN RULES AND THEMES", text)
        self.assertIn("No talking animals.", text)
        self.assertNotIn("# a note", text)
        self.assertIn("- No deaths", text)
        self.assertIn(pe.TONE_NAME, text)
        self.assertIn("Title Case", text)
        self.assertNotIn("sentence case", text)
        one_event = pe.ai_prompt()
        self.assertIn("Write ONE Original", one_event)

    def test_the_shipped_prompt_is_the_default_prompt(self):
        shipped = (pe.PLAYER_FOLDER / pe.PROMPT_NAME).read_text(encoding="utf-8")
        self.assertEqual(shipped.replace("\r\n", "\n"), pe.ai_prompt())

    def test_the_style_guide_ships_byte_for_byte_and_the_prompt_follows_it(self):
        a = (pe.PLAYER_FOLDER / pe.STYLE_NAME).read_bytes()
        self.assertEqual(a, pe.STYLE_SOURCE.read_bytes())
        self.assertTrue(a.startswith(b"ISOLA ISLAND EVENT STYLE GUIDE"))
        self.assertIn(b"THE KEY TO THIS GUIDE", a)
        # The owner's updated master (2026-11-18): crafts, cloth, songs, lavastones, schools of thought, living culture.
        for heading in (b"8b. DEVOTION IN VV1-VV4", b"8c. CRAFTS COUNT AS THEIR MAIN SKILL",
                        b"8d. CLOTH IS A BUILDING AND REPAIR MATERIAL", b"8e. SONGS, CHANTS AND SPEECHES",
                        b"8f. LAVASTONES", b"8g. ISOLA'S SCHOOLS OF THOUGHT", b"10. ALWAYS",
                        b"Isola has a rich culture and living traditions of its own", b"APPENDIX A"):
            self.assertIn(heading, a)
        flat = re.sub(rb"\s+", b" ", a)
        self.assertIn(b"In VV4, which has cloth bolts, an event that uses cloth this way uses up real cloth bolts", flat)
        self.assertIn(b"potions, stews, remedies, poultices, salves, tonics and anything similar = Research or Healing",
                      flat)
        text = pe.ai_prompt()
        self.assertIn(f'follow my style guide, "{pe.STYLE_NAME}"', text)
        self.assertIn("does not apply to my own handwritten events", text)
        self.assertIn(f'THE KEY: my handwritten events ("{pe.TONE_NAME}") and my 20 example events '
                      f'("{pe.EXAMPLE_NAME}") are the key to my style guide', text)
        self.assertIn("Study both before you write", text)

    def test_the_owner_files_ship_byte_for_byte_and_the_prompt_names_them(self):
        for name in pe.OWNER_FILES:
            with self.subTest(name=name):
                self.assertEqual((pe.PLAYER_FOLDER / name).read_bytes(), pe.owner_source(name).read_bytes())
                self.assertIn(f'"{name}"', pe.ai_prompt())
        text = pe.ai_prompt()
        self.assertIn("balancing them", text)
        themes = pe.default_themes()
        self.assertIn("caves and exploring", themes)
        self.assertGreater(len(themes), 60)
        self.assertFalse([t for t in themes if "outcome showcase" in t])      # the drafts waiting for a GO left out
        self.assertTrue(pe.theme_hit(["sea"], ["dolphins and the sea"]))
        self.assertFalse(pe.theme_hit(["seaweed"], ["dolphins and the sea"]))

    def test_the_example_events_are_never_installed_as_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "Player Events"
            src = pe.ensure_game_folder(1, root)
            (src / pe.EXAMPLE_NAME).write_bytes((pe.PLAYER_FOLDER / pe.EXAMPLE_NAME).read_bytes())
            (src / "mine.txt").write_text(SIMPLE, encoding="utf-8")
            out, report = pe.compile_folder(1, src, pe.Settings())
            self.assertEqual(report.installed, ["mine.txt: The Coconut That Would Not Open"])
            self.assertEqual([n for n in out if n.endswith(".lst")], ["pl_mine.lst"])

    def test_the_tone_reference_ships_byte_for_byte(self):
        a = (pe.PLAYER_FOLDER / pe.TONE_NAME).read_bytes()
        self.assertEqual(a, pe.TONE_SOURCE.read_bytes())
        self.assertTrue(a.startswith(b"MORE ISLAND EVENTS") or len(a) > 10000)


class DocExamples(unittest.TestCase):
    def test_the_simple_example(self):
        compiled(doc_block("Title: The Coconut"))

    def test_the_full_example(self):
        c = compiled(doc_block("Title: The Great Beautification Project"))
        self.assertEqual(c.graph["nodes"]["ask"]["choices"][2]["if"], {"game": [3]})
        self.assertEqual(c.graph["nodes"]["r1"]["effects"][1]["role"], "builder1")

    def test_the_piece_example_is_one_whole_event(self):
        # The owner (2026-12-11): pieces are never mixed at random; a setup, its approaches and their outcomes are
        # one event.
        items = pe.parse_text(doc_block("Piece: reef_setup"), "p.txt")
        self.assertEqual([i.kind for i in items], ["event"])
        it = items[0]
        self.assertFalse([str(p) for p in it.problems])
        self.assertEqual(it.title, "The Glowing Reef")
        c, probs = pe.compile_item(it, "pl_reef")
        self.assertIsNotNone(c, probs)
        ask = c.graph["nodes"][c.graph["start"]]
        self.assertEqual([ch["label"] for ch in ask["choices"]], ["Ask an Elder", "Wait for It to Fade"])
        self.assertIn("glow faintly blue", ask["text"])
        self.assertIn("diver", c.graph["roles"])


class PiecesBecomeEvents(unittest.TestCase):
    """Codex on #1004: the conversion keeps each piece's games, merges a role's requirements and carries effect-only
    roles."""

    SETUP = "Piece: s\nKind: Setup\nFamily: f\nTitle: The Shore\nApplies to: {games}\nRole a: villager\nText: (A) waits.\n\n"

    @staticmethod
    def path(k: int, games: str = "VV1, VV2", extra: str = "", effect: str = "") -> str:
        return (f"Piece: a{k}\nKind: Approach\nFamily: f\nLabel: Try Way {k}\nApplies to: {games}\nText: (A) tries.\n\n"
                f"Piece: o{k}\nKind: Outcome\nAnswers: a{k}\nApplies to: {games}\n{extra}Text: It works.\n{effect}\n")

    def test_a_one_game_path_never_runs_in_another_game(self):
        text = self.SETUP.format(games="VV1, VV2") + self.path(1) + self.path(2) + self.path(3, "VV2")
        events = [i for i in pe.parse_text(text, "p.txt") if i.kind == "event"]
        self.assertEqual(sorted(tuple(e.graph["games"]) for e in events), [(1,), (2,)])
        for e in events:
            self.assertFalse([str(p) for p in e.problems])
            c, probs = pe.compile_item(e, "pl_" + e.meta["id"])
            self.assertIsNotNone(c, probs)
            labels = [ch["label"] for ch in c.graph["nodes"][c.graph["start"]]["choices"]]
            self.assertEqual("Try Way 3" in labels, e.graph["games"] == [2], labels)

    def test_a_roles_requirements_are_merged_and_a_conflict_is_refused(self):
        adult = self.SETUP.format(games="VV1") + self.path(1, "VV1", "Role a: adult\n") + self.path(2, "VV1")
        ev = next(i for i in pe.parse_text(adult, "p.txt") if i.kind == "event")
        self.assertFalse([str(p) for p in ev.problems])
        c, probs = pe.compile_item(ev, "pl_s")
        self.assertIsNotNone(c, probs)
        self.assertGreaterEqual(c.graph["roles"]["a"]["min_age"], 18)
        child = adult.replace("Role a: villager", "Role a: child")
        ev = next(i for i in pe.parse_text(child, "p.txt") if i.kind == "event")
        self.assertTrue(any("role a" in p.text and "no age fits" in p.text for p in ev.problems),
                        [str(p) for p in ev.problems])

    def test_a_role_only_an_effect_names_reaches_the_event(self):
        text = (self.SETUP.format(games="VV1") + self.path(1, "VV1", "Role helper: adult\n", "Effect: HEAL helper\n")
                + self.path(2, "VV1"))
        ev = next(i for i in pe.parse_text(text, "p.txt") if i.kind == "event")
        self.assertFalse([str(p) for p in ev.problems])
        c, probs = pe.compile_item(ev, "pl_s")
        self.assertIsNotNone(c, probs)
        self.assertIn("helper", c.graph["roles"])
        self.assertGreaterEqual(c.graph["roles"]["helper"].get("min_age", 0), 18)


class InstallAndRules(unittest.TestCase):
    def test_an_id_and_a_later_number_never_share_a_file(self):
        # Codex P2 (#774): in foo.txt the first event's Id pl_foo_002 is the second event's own number; both once
        # compiled as pl_foo_002, the second .cieg over the first, and the report said both were installed.
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            first = SIMPLE.replace("Applies to: VV1, VV3\n", "Applies to: VV1, VV3\nId: pl_foo_002\n")
            second = SIMPLE.replace("The Coconut That Would Not Open", "The Second Coconut")
            third = SIMPLE.replace("The Coconut That Would Not Open", "The Third Coconut").replace(
                "Applies to: VV1, VV3\n", "Applies to: VV1, VV3\nId: pl_foo_002\n")
            (folder / "foo.txt").write_text(first + "\n" + second + "\n" + third, encoding="utf-8")
            out, report = pe.compile_folder(1, folder, pe.Settings())
        self.assertEqual(pe.group_name("foo", set())[0], "pl_foo")
        ciegs = sorted(n for n in out if n.endswith(".cieg"))
        self.assertEqual(len(ciegs), 3, ciegs)
        self.assertEqual(len(report.installed), 3)
        rows = [line.split("\t") for line in out["pl_foo.lst"].decode().splitlines() if not line.startswith("#")]
        # each row its own short file (its file column, "p<n>.cieg"; the id stays the event's identity)
        self.assertEqual(sorted(f"{r[10]}.cieg" for r in rows), ciegs, "each row its own file")
        self.assertEqual(ciegs, ["p1.cieg", "p2.cieg", "p3.cieg"])
        self.assertEqual(len({r[0] for r in rows}), 3)
        self.assertIn("pl_foo_002", [r[0] for r in rows])
        self.assertEqual(sum("already used" in n for n in report.notes), 2, report.notes)

    def test_install_writes_only_its_own_files_and_reports_bad_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "Player Events"
            src = pe.ensure_game_folder(1, root)
            (src / "My Events.txt").write_text(SIMPLE + "\n" + SIMPLE.replace(
                "The Coconut That Would Not Open", "A Broken One").replace("Choice 2: Leave (Him/Her) to It\n", "")
                .replace("* Outcome A: (Name) invents a splitting wedge.\n  Effect: SKILL + Building a little\n", ""),
                encoding="utf-8")
            (src / "pieces.txt").write_text(doc_block("Piece: reef_setup"), encoding="utf-8")
            game = Path(tmp) / "Game"
            coll = game / pe.PATCHER_FILES / pe.COLLECTION_FOLDER
            coll.mkdir(parents=True)
            (coll / "v28.lst").write_text("# built in\nall_x\tX\t1\t1\t\t\t\t\t\t\t7\n", encoding="utf-8")
            (coll / "7.cieg").write_bytes(b"CIEG")
            # an earlier patch's player files, under this patcher's names and an older one's
            (coll / "pl_stale_001.cieg").write_bytes(b"old")
            (coll / "manifest-pl_old.txt").write_text("# an earlier patch's\n", encoding="utf-8")
            (coll / "p9.cieg").write_bytes(b"old")
            (coll / "pl_gone.lst").write_text("# an earlier patch's\n", encoding="utf-8")
            (coll / "pl_pieces.pcb").write_bytes(b"VPCB")                          # an older patcher's pieces
            report = pe.install(1, game, src, pe.Settings(), root)
            names = sorted(p.name for p in coll.iterdir())
            mine = pe.group_name("My Events", set())[0]
            self.assertTrue(mine.startswith("pl_my") and len(mine) == 9, mine)
            self.assertEqual(pe.group_name("My Events", set())[0], mine)          # the same every patch
            self.assertIn(f"{mine}.lst", names)
            self.assertIn("pl_pieces.lst", names)                                 # the pieces: one whole event
            self.assertFalse([n for n in names if n.endswith(".pcb")])
            self.assertEqual(names.count("v28.lst"), 1)                            # the collection's own, untouched
            self.assertEqual((coll / "v28.lst").read_text(encoding="utf-8")[:10], "# built in")
            self.assertFalse([n for n in names if "collection" in n])              # nothing copied any more
            self.assertIn("7.cieg", names)
            for stale in ("pl_stale_001.cieg", "manifest-pl_old.txt", "pl_gone.lst"):
                self.assertNotIn(stale, names)
            self.assertNotIn("p9.cieg", names)                                     # only this patch's p1.cieg
            self.assertIn("p1.cieg", names)
            self.assertTrue(all(len(n) <= 22 for n in names), names)
            self.assertEqual(len(report.installed), 2)
            self.assertTrue(any("A Broken One" in s or "line" in s for s in report.skipped))
            rows = [r for r in (coll / f"{mine}.lst").read_text(encoding="utf-8").splitlines()
                    if not r.startswith("#")]
            ident, title, games, weight = rows[0].split("\t")[:4]
            self.assertTrue((coll / f"{rows[0].split(chr(9))[10]}.cieg").is_file())
            self.assertLessEqual(len(ident), pe.VV1_ID_MAX)
            self.assertEqual((title, games, weight), ("The Coconut That Would Not Open", "1,3", "1"))
            shown = game / pe.PATCHER_FILES / pe.INSTALLED_FOLDER
            self.assertTrue((shown / pe.PROMPT_NAME).is_file())
            self.assertTrue((shown / pe.TONE_NAME).is_file())
            for name in pe.OWNER_FILES:
                self.assertEqual((shown / name).read_bytes(), pe.owner_source(name).read_bytes(), name)
            self.assertFalse([p for p in coll.iterdir() if "example" in p.name.lower()])
            # Favoured themes weigh three times; Only my themes leaves the others out; ticked rules are enforced.
            pe.install(1, game, src, pe.Settings(favour=["comedy"]), root)
            row = [r for r in (coll / f"{mine}.lst").read_text(encoding="utf-8").splitlines()
                   if not r.startswith("#")][0]
            self.assertEqual(row.split("\t")[3], "3")
            reef = ["pieces.txt: The Glowing Reef"]                                # its setup's Themes: sea, mystery
            r2 = pe.install(1, game, src, pe.Settings(favour=["sea"], only_my_themes=True), root)
            self.assertEqual(r2.installed, reef)
            r3 = pe.install(1, game, src, pe.Settings(rules={"no_losses": False, "no_lasting_changes": True}), root)
            self.assertEqual(len(r3.installed), 2)
            death = SIMPLE.replace("Effect: INJURY helper (minor)", "Effect: DEATH helper")
            (src / "My Events.txt").write_text(death, encoding="utf-8")
            r4 = pe.install(1, game, src, pe.Settings(rules={"no_deaths": True}), root)
            self.assertEqual(r4.installed, reef)
            self.assertTrue(any("No deaths" in s for s in r4.skipped))

    def test_long_file_names_get_short_groups_and_collisions_are_reported(self):
        taken: set[str] = set()
        a, note_a = pe.group_name("Stories of the Sea", taken)
        self.assertEqual((len(a), note_a), (pe.GROUP_NAME_MAX, ""))
        self.assertEqual(pe.group_name("short", set()), ("pl_short", ""))
        b, note_b = pe.group_name("Stories of the Sea", taken)        # a second file that meets the first
        self.assertNotEqual(a, b)
        self.assertEqual(len(b), pe.GROUP_NAME_MAX)
        self.assertIn("already taken", note_b)
        self.assertLessEqual(len(f"{b}.lst"), 22)

    def test_settings_and_rules_files_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            s = pe.Settings(count=4, favour=["sea"], only_my_themes=True, rules={"no_deaths": True})
            pe.save_settings(2, s, root)
            self.assertEqual(pe.load_settings(2, root).to_json(), s.to_json())
            pe.write_rules(2, "Themes: sea, storms\nNo sharks.", root)
            self.assertEqual(pe.rules_themes(pe.read_rules(2, root)), ["sea", "storms"])


class OwnerLayout(unittest.TestCase):
    """The owner's own layout (S001. Title [VV..] / WHO / EVENT TEXT / CHOICE / First popup / Ending / MIXER SEED),
    read from the shipped example file (reference only: it is never installed)."""

    @classmethod
    def setUpClass(cls):
        cls.items, cls.file_problems = pe.parse_file(pe.PLAYER_FOLDER / pe.EXAMPLE_NAME)

    def test_the_example_file_reads_as_events_and_never_mixer_pieces(self):
        events = [i for i in self.items if i.kind == "event"]
        self.assertEqual(len(events), 20)
        self.assertEqual(events[0].title, "The Spring That Talks Back")
        self.assertEqual([i for i in self.items if i.kind == "piece"], [])   # a MIXER SEED makes nothing (2026-12-11)
        self.assertFalse([str(p) for i in self.items for p in i.problems if "mixer seed" in p.text])
        done, total = pe.owner_coverage(self.items)
        self.assertGreaterEqual(done / total, 0.99, (done, total))

    def test_s001_compiles_with_its_popups_chances_and_effects(self):
        it = next(i for i in self.items if i.code == "S001")
        self.assertEqual(it.problems, [])
        c, probs = pe.compile_item(it, "pl_s001_001")
        self.assertIsNotNone(c, probs)
        g = c.graph
        lead = g["nodes"]["c1"]
        self.assertTrue(lead["text"].startswith("(Name) clears"))
        self.assertEqual([ch["weight"] for ch in lead["children"]], [50, 50])
        end = g["nodes"]["c1o1"]
        self.assertEqual(end["popup"], "new")                         # an ending is its own popup
        kinds = [(e["do"], e.get("skills"), e.get("like")) for e in end["effects"]]
        self.assertIn(("skill", ["Farming"], None), kinds)
        self.assertEqual(end["effects"][0]["min"], 20)
        b2 = [e for e in g["nodes"]["c2o2"]["effects"] if e["do"] == "preference"][0]
        self.assertTrue(b2.get("remove"))

    def test_the_phrase_table(self):
        import vv_owner_layout as owner
        cases = {
            "tech gain (small amount)": "tech", "food loss (normal)": "food",
            "gains 20 to 30 Farming; now likes farming": "skill",
            "skill + research (some, +10) for (young name)": "skill", "(name2) Building becomes MASTER (100)": "skill",
            "(name) gains 10 to 20 in (his/her) best skill": "skill", "every healer gains 10 healing": "skill",
            "injured (loses health)": "health_change", "permanent disability (health loss 30%)": "health_change",
            "(name)'s illness is cured": "cure", "all sick villagers are cured (stock island-event effect)": "cure",
            "three random villagers have an illness (need the healers)": "sick", "(name1) DIES (a grave)": "kill",
            "disappears (no grave)": "vanish", "NEW VILLAGER (an elder) arrives and stays": "new_villager",
            "NEW VILLAGERS (two adults) arrive and stay, with their baby": "new_villager",
            "DUPLICATE of (name), named (new name)": "new_villager", "CLONE of (name) (2), named (new name)": "clone",
            "body swap between (name) and (name2) (permanent)": "body_swap",
            "loses name (name becomes \"?\")": "lose_name", "changes name: (name)'s first name becomes Lani":
                "change_name", "changes age (20 years older; never past elder)": "change_age",
            "changes age (to 16, teen)": "change_age", "\"old\" head look": "old_look",
            "new look (the young head look)": "young_look", "new look for (name) (new clothes)": "appearance",
            "every villager is happier (stock island-event effect)": "mood",
            "the damaged huts are repaired (stock island-event effect)": "repair",
            "(any birth sex) (name) is pregnant with one baby, with (name2) as the other parent (magic)": "pregnant",
            "pregnant, with (name2) as the other parent (twins or triplets, if the game allows twins)": "pregnant",
            "(any birth sex) (name) becomes nursing the abandoned baby (single parent)": "nursing",
        }
        for phrase, do in cases.items():
            with self.subTest(phrase=phrase):
                effects, _roles, _notes = owner.owner_effects(phrase, [1, 2, 3, 4, 5])
                self.assertIn(do, [e["do"] for e in effects])
        effects, _r, _n = owner.owner_effects("changes age (20 years older; never past elder)", [1])
        self.assertEqual(effects[0]["max_age"], 75)
        effects, _r, _n = owner.owner_effects("CLONE of (name) (2), named (new name)", [1])
        self.assertEqual(effects[0]["count"], 2)
        for nothing in ("none", "joins the village", "body swap, then swapped back (no lasting change)"):
            self.assertEqual(owner.owner_effects(nothing, [1])[0], [])
        with self.assertRaises(owner.Unmapped):
            owner.owner_effects("each now likes the other's favourite job", [1])

    def test_crafts_count_as_their_main_skill(self):
        # Style guide 8b-8c (the owner, 2026-11-18), in the importer's plain words and the owner's own layout (the GO
        # files): a craft is its main skill, two skills are one of them at random, doubt and doodles are flavor.
        import vv_owner_layout as owner
        want = {
            "cooking": ["Farming"], "fishing": ["Farming"], "gathering": ["Farming"], "hunting": ["Farming"],
            "trapping": ["Farming"], "carving": ["Building"], "sculpture": ["Building"], "weaving": ["Building"],
            "pottery": ["Building"], "canoe-making": ["Building"], "jewelry": ["Building"],
            "craftmaking": ["Building"], "weaponsmithing": ["Building"], "bow-making": ["Building"],
            "archery": ["Farming", "Building"], "stargazing": ["Research"], "scroll-keeping": ["Research"],
            "writing": ["Research"], "alchemy": ["Research"], "mapping": ["Research"],
            "potions": ["Research", "Healing"], "potion": ["Research", "Healing"], "stews": ["Research", "Healing"],
            "remedies": ["Research", "Healing"], "poultices": ["Research", "Healing"], "salves": ["Research", "Healing"],
            "tonics": ["Research", "Healing"], "magic": ["Healing", "Devotion"], "spells": ["Healing", "Devotion"],
            "charms": ["Healing", "Devotion"], "blessings": ["Healing", "Devotion"], "sigil": ["Healing", "Devotion"],
            "herbalism": ["Healing"], "bonesetting": ["Healing"], "midwifery": ["Healing"],
            "teaching": ["Parenting"], "storytelling": ["Parenting"], "omens": ["Research", "Devotion"],
            "prayer": ["Devotion"], "ritual": ["Devotion"], "devotion": ["Devotion"], "healing": ["Healing"],
            "doubt": [], "doodle": [], "doodles": [],
        }
        for word, skills in want.items():
            with self.subTest(word=word):
                got = pe.plain_effect(f"SKILL + {word.title()} some")
                self.assertNotIsInstance(got, str, got)
                self.assertEqual([e.get("skills") for e in got.effects], [skills] if skills else [])
                if not skills:
                    self.assertIn("flavor only", got.note)
                effects, _r, _n = owner.owner_effects(f"gains 10 to 20 {word}", [1, 2, 3, 4, 5])
                self.assertEqual([e.get("skills") for e in effects], [skills] if skills else [])
        got = pe.plain_effect("MASTER Canoe-making FOR builder1")
        self.assertEqual(got.effects, [{"do": "skill", "role": "builder1", "skills": ["Building"], "set": 100}])
        got = pe.plain_effect("EVERYONE: SKILL + Potions a little")
        self.assertEqual(got.effects[0]["skills"], ["Research", "Healing"])
        self.assertEqual(owner.owner_effects("skill + weaving (some)", [4])[0][0]["skills"], ["Building"])
        with self.assertRaises(owner.Unmapped):
            owner.owner_effects("gains 10 juggling", [1])
        compiled(SIMPLE.replace("Effect: SKILL + Building a little", "Effect: SKILL + Magic a little"))

    def test_the_engine_forms_of_5ee2b3dc0(self):
        import vv_owner_layout as owner
        self.assertEqual(owner.normalize_text("(new name) and (New Name 2) smile; (name2.he/she) waves"),
                         "(made1) and (Made2) smile; (friend.he/she) waves")
        effects, _r, _n = owner.owner_effects("NEW LOOK for three random villagers (star-stone jewellery)", [1])
        self.assertEqual(effects[0], {"do": "appearance", "body": "random", "target": {"random": 3}})
        c = compiled(SIMPLE.replace("(Name) invents a splitting wedge.",
                                    "A double of (name) appears; (made1) says the wedge is (his/hers) now.").replace(
            "Effect: SKILL + Building a little", "Effect: DUPLICATE OF villager"))
        self.assertIn(b"(made1)", c.cieg)
        bad = one(SIMPLE.replace("Choice 1: Lend a Hand", "Choice 1: Lend (Made1) a Hand"))
        _c, probs = pe.compile_item(bad, "pl_t_001")
        self.assertTrue(probs)

    def test_an_unmapped_phrase_is_a_line_numbered_problem(self):
        text = (pe.PLAYER_FOLDER / pe.EXAMPLE_NAME).read_text(encoding="utf-8")
        start = text.index("S001.")
        end = text.index("MIXER SEED S001")
        block = text[start:end].replace("EFFECT: now dislikes swimming", "EFFECT: turns into a parrot", 1)
        it = one(block)
        self.assertTrue(any("phrase table" in p.text and "parrot" in p.text and p.line > 1 for p in it.problems))


class StyleWarnings(unittest.TestCase):
    def test_first_and_second_person_outside_quotes_warn(self):
        it = one(SIMPLE.replace("(Name) invents a splitting wedge.", "You invent a splitting wedge."))
        self.assertTrue(any("outside quoted speech" in w.text for w in it.warnings))
        quoted = one(SIMPLE.replace("(Name) invents a splitting wedge.", "\"You did it!\" says (name). Your villagers gain food."))
        self.assertFalse([w for w in quoted.warnings if "outside quoted speech" in w.text])
        self.assertIsNone(pe.person_problem("I said \"we\" in quotes. Your villagers gain 5 food."[2:]))

    def test_likes_that_do_nothing_warn(self):
        it = one(SIMPLE.replace("Effect: SKILL + Building a little", "Effect: LIKE + ants"))
        self.assertTrue(any("does nothing in VV1" in w.text for w in it.warnings))
        self.assertFalse(it.problems)

    def test_count_tokens_are_checked_and_shown(self):
        c = compiled(SIMPLE.replace("(Name) invents a splitting wedge.",
                                    "(Name) is expecting {#babies:a baby|twins|triplets}.").replace(
            "Effect: SKILL + Building a little", "Effect: PREGNANT (TWINS OR TRIPLETS)"))
        self.assertIn("{#babies:a baby|twins|triplets}", c.graph["nodes"]["c2o1"]["text"])
        self.assertIn(b"{#babies:", c.cieg)
        bad = one(SIMPLE.replace("Lend a Hand", "Lend a Hand"), )
        it = one(SIMPLE.replace("(Name) invents a splitting wedge.", "{#babies:a. baby}"))
        _c, probs = pe.compile_item(it, "pl_t_001")
        self.assertTrue(any("count" in p for p in probs))
        self.assertIsNotNone(bad)


class Preview(unittest.TestCase):
    def test_preview_shows_the_popups(self):
        text = pe.preview(one(SIMPLE), 1, seed=1)
        self.assertIn("[Popup 1]", text)
        self.assertIn("coconut", text)
        self.assertIn("Chosen:", text)


class LibraryExport(unittest.TestCase):
    def test_an_editor_event_saves_as_a_player_event(self):
        g = json.loads((ROOT / "data" / "cie_graphs" / "the_aspiring_adventurer.json").read_text(encoding="utf-8"))
        norm, _ = cie.normalize(g)
        text = pe.event_file_text(norm)
        it = one(text)
        self.assertFalse(it.problems, [str(p) for p in it.problems])
        want, probs = cie.validate(norm)
        got, probs2 = cie.validate({k: v for k, v in it.graph.items()})
        self.assertEqual(probs, probs2)
        self.assertEqual(cie.compile_graph(got), cie.compile_graph(want))

    def test_the_cooking_contest_template_is_the_collections_contest(self):
        # The owner (2026-12-11): players make their own events "structured more [like] The Aspiring Adventurer and
        # The Cooking Contest"; the Library's "New from The Cooking Contest" copies this file.
        g = json.loads((ROOT / "data" / "cie_graphs" / "the_cooking_contest.json").read_text(encoding="utf-8"))
        norm, notes = cie.normalize(g)
        self.assertEqual(notes, [])
        _got, probs = cie.validate(norm)
        self.assertEqual(probs, [])
        self.assertEqual(norm["title"], "The Cooking Contest")
        self.assertIn("H", norm["pools"])                         # the dishes
        self.assertFalse(any(k in n for n in g["nodes"].values() for k in ("src", "set", "src_pick", "text_only")))


class BuiltInEventsRoundTrip(unittest.TestCase):
    """The owner: "a player file can do anything the built-in events do". 50 built-in collection events across every
    source, written as FULL player events and read back, compile to the same bytes as the collection's own build."""

    def test_fifty_built_in_events_compile_identically(self):
        from collection_check import graph_for_engine
        events = []
        for p in sorted((ROOT / "data" / "event_collection").rglob("*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("format") == "vvfp-cie-graph" and isinstance(d.get("collection"), dict):
                events.append((p, d))
        by_source: dict[str, list] = {}
        for p, d in events:
            by_source.setdefault(d["collection"].get("source", "v28"), []).append((p, d))
        sample = []
        while len(sample) < 50 and any(by_source.values()):
            for src in sorted(by_source):
                if by_source[src] and len(sample) < 50:
                    lst = by_source[src]
                    sample.append(lst.pop(len(lst) // 2 if len(sample) % 2 else 0))
        self.assertEqual(len(sample), 50)
        self.assertGreaterEqual(len({d["collection"].get("source", "v28") for _p, d in sample}), 5)
        for p, d in sample:
            with self.subTest(event=p.name):
                src = d["collection"].get("source", "v28")
                gi = graph_for_engine(d)
                norm, probs = cie.validate(gi, scrolling=True, shared_pools=cie.SHARED_POOLS)
                self.assertEqual(probs, [])
                ident = d["collection"]["id"]
                tags = content.node_tags_for(src, ident, norm)
                extras = content.extras_for(src, ident, norm)
                want = cie.compile_graph(content.inject(norm, tags, extras)[0])
                meta = {"node_filters": tags, "speaks": extras["speaks"], "traits": extras["traits"],
                        "auto_filters": False, "auto_speakers": False,
                        "description": d["collection"].get("description", "")}
                items = pe.parse_text(pe.full_text(gi, meta), p.name)
                self.assertEqual(len(items), 1)
                self.assertEqual([str(x) for x in items[0].problems], [])
                c, cprobs = pe.compile_item(items[0], keep_collection=True)
                self.assertIsNotNone(c, cprobs)
                self.assertEqual(c.cieg, want)


if __name__ == "__main__":
    unittest.main()
