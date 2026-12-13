"""New Believers with Guardians of Isola Rewrite: every event text that says Heathen, convert or believer(s) switches
to its Guardians form at run time (docs/event-collection/guardians-wording.md; the owner, 2026-11-14 / 11-16 / 11-22:
"fix the Guardians of Isola event wordings too").

Pinned here:
  * every New Believers collection event (check j over every file): each such text has a Guardians form that differs;
  * the engine's own words (story_graph.inc): the automatic "becomes a Heathen" lines, the log's "became a Heathen",
    what a role and an event need ("a believer", "believers") switch with cg_guardians_on.
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import collection_check as cc  # noqa: E402
import vv_cie_graph as cg  # noqa: E402

NATIVE = ROOT / "native" / "vvfp_story_upgrades"


class CollectionTexts(unittest.TestCase):
    def test_every_new_believers_text_has_a_guardians_form(self):
        files = [p for p in (ROOT / "data" / "event_collection").rglob("*.json")
                 if p.name not in ("manifest.json", "shared_pools.json") and "content_tags" not in p.parts]
        bad, seen = [], 0
        for p in files:
            doc = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(doc, dict) or "nodes" not in doc or 5 not in (doc.get("games") or []):
                continue
            seen += 1
            rep = cc.Report(str(p))
            cc.check_guardians(doc, rep)
            bad += [f"{p.relative_to(ROOT).as_posix()}: {x}" for x in rep.problems]
        self.assertGreater(seen, 4000)
        self.assertEqual(bad, [])

    def test_no_guardians_text_says_mud_hut(self):
        # The owner (2026-12-04): "don't call the mud hut that in guardians of isola should be called the camp or
        # whatever" -- "preferred not the mud hut (guardians of isola only)".  Every text shown with the Rewrite on
        # (a title, page, choice, label or description variant, or a text with no variant) is free of it.
        g_if = {"patch": "guardians_of_isola"}

        def shown(doc):
            col = doc.get("collection") or {}
            titles = [v["title"] for v in doc.get("title_variants") or [] if v.get("if") == g_if]
            yield titles[0] if titles else doc.get("title", "")
            descs = [v["description"] for v in col.get("description_variants") or [] if v.get("if") == g_if]
            yield descs[0] if descs else col.get("description", "")
            for n in doc["nodes"].values():
                vs = [v.get("text", "") for v in n.get("variants") or [] if v.get("if") == g_if]
                yield vs[0] if vs else n.get("text", "")
                for c in n.get("choices") or []:
                    if c.get("if") != {"not": g_if}:
                        yield c.get("label", "")

        bad, seen = [], 0
        for p in (ROOT / "data" / "event_collection").rglob("*.json"):
            if p.name in ("manifest.json", "shared_pools.json") or "content_tags" in p.parts:
                continue
            doc = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(doc, dict) or "nodes" not in doc or 5 not in (doc.get("games") or []):
                continue
            seen += 1
            bad += [f"{p.name}: {t[:80]}" for t in shown(doc) if isinstance(t, str) and cc.CAMP_WORDS.search(t)]
        self.assertGreater(seen, 4000)
        self.assertEqual(bad, [])

    def test_check_j_catches_a_guardians_mud_hut(self):
        # Mutation: a Guardians title that says mud hut is an error of check j.
        p = next((ROOT / "data" / "event_collection" / "drafts_d" / "dr_he").glob("he02_*.json"))
        doc = json.loads(p.read_text(encoding="utf-8"))
        rep = cc.Report(str(p))
        cc.check_guardians(doc, rep)
        self.assertEqual(rep.problems, [])
        doc["title_variants"][0]["title"] = "Flowers on the Mud Hut"
        rep = cc.Report(str(p))
        cc.check_guardians(doc, rep)
        self.assertTrue(any("mud hut" in x.lower() for x in rep.problems), rep.problems)


class EngineWords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = (NATIVE / "story_graph.inc").read_text(encoding="utf-8")

    def test_automatic_lines(self):
        m = re.search(r'#define CG_GUARDIANS_BECOMES "([^"]+)"', self.graph)
        self.assertIsNotNone(m)
        # ... and the Heathens' own cast's lines (cie-v6-binary.md 44): "the Isolans' village", the engine's
        # CG_HV_ISOLAN
        table = self.graph[self.graph.index("CG_HV_ISOLAN[][2] = {"):]
        hv = dict(re.findall(r'\{ "(hv_[^"]+)", "([^"]+)" \}', table[:table.index("};")]))
        self.assertEqual({**{k: m.group(1) for k in ("status", "apostasy")}, **hv}, cg.GUARDIANS_AUTO_LINES)
        self.assertEqual({k: cg.AUTO_LINES[k] for k in cg.GUARDIANS_AUTO_LINES},
                         {k: v.replace("an Isolan", "a Heathen").replace("Isolans'", "Heathens'")
                          for k, v in cg.GUARDIANS_AUTO_LINES.items()})
        self.assertIn('lstrcmpA(key, "status") == 0 || lstrcmpA(key, "apostasy") == 0) && cg_guardians_on()',
                      self.graph)
        # both readers of the table go through it
        self.assertEqual(self.graph.count("cg_auto_guardians(key, "), 2)

    def test_log_line_and_needs(self):
        self.assertIn('cg_guardians_on() ? " became an Isolan." : " became a Heathen."', self.graph)
        self.assertIn('cg_guardians_on() ? ", a tribe member" : ", a believer"', self.graph)
        self.assertIn('return cg_guardians_on() ? "tribe members" : "believers";', self.graph)
        self.assertNotIn('game == 5 ? "believers"', self.graph)

    def test_custom_island_event_refusal(self):
        c5 = (NATIVE / "story_c5.inc").read_text(encoding="utf-8")
        body = c5[c5.index("static const char *c5_arm_refusal(void)"):]
        body = body[:body.index("\n}\n")]
        self.assertIn('cg_guardians_on()\n        ? "A question needs a living adult tribe member in the village to ask '
                      'it.', body)
        self.assertIn(': "A question needs a living adult believer in the village to ask it.', body)

class LeftTheTribeRecord(unittest.TestCase):
    """The owner (2026-11-22): the Deaths log's "Left the tribe: became a Heathen" is "...became an Isolan" with the
    patch (the companion: tests/test_cause_of_death.py); every reader takes both, and a record the patcher adds
    afterwards follows the logs' own words."""

    def test_the_companion_writes_it(self):
        cod = (ROOT / "native" / "vvfp_cause_of_death" / "cod_arrivals.inc").read_text(encoding="utf-8")
        self.assertIn('What happened: Left the tribe: became %s\\n', cod)
        self.assertIn('g_game == 5 && arrival_guardians_on() ? "an Isolan" : "a Heathen"', cod)

    def test_readers_take_both(self):
        import vv_genealogy as gen
        import vv_log_additions as la
        both = ("Left the tribe: became a Heathen", "Left the tribe: became an Isolan")
        self.assertEqual(la.LEFT_RECORDS, both)
        self.assertEqual(gen.LEFT_RECORDS, both)
        for mod in ("vv_log_additions", "vv_genealogy"):
            src = (ROOT / "src" / f"{mod}.py").read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"(\)|strip\(\)) == LEFT_FOR_THE_HEATHENS", src), mod)

    def test_an_added_record_says_what_the_logs_say(self):
        import vv_log_additions as la

        class Person:
            def value(self, label):
                return {"Name": "Ana", "Sex": "Female", "Head": "3", "Body": "4"}.get(label)
        isolan = la._left_record(Person(), la.LEFT_FOR_THE_ISOLANS)
        heathen = la._left_record(Person())
        self.assertIn("  What happened: Left the tribe: became an Isolan\n", isolan)
        self.assertIn("(became an Isolan with no record written", isolan)
        self.assertNotIn("Heathen", isolan)
        self.assertIn("  What happened: Left the tribe: became a Heathen\n", heathen)


if __name__ == "__main__":
    unittest.main()
