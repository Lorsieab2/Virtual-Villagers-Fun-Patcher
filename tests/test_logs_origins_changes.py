"""Everything is logged (the owner, 2026-12-06: "everything is important and must be logged for everything in all vv
and vf games"; "retroactively fill old logs when you can too").

The record kinds "VVFP Parentage Export.dll" files for it (native/parentage_export/parentage_export.c, kinds 15-25),
one format in all five games: "Couple ended", "Title earned", "Grave removed", "Faith changed", and the Origins
changes VillagerChangesBegin / VillagerChangesEnd write ("Age changed", "Skills changed", "Likes and dislikes
changed", "Health changed", "Job changed"), and the village's own "Village changed" and "Time warp"
(WriteVillageWideRecord).  Their on-disk format is proved by native/parentage_export/death_log_harness.c
(tests/test_deaths_log_and_graves_file.py runs it); this file keeps the companions' header, the exporter and the
readers in step.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_reconcile  # noqa: E402

EXPORTER = ROOT / "native" / "parentage_export" / "parentage_export.c"
HEADER = ROOT / "native" / "shared" / "village_change_log.h"
DEF = ROOT / "native" / "parentage_export" / "parentage_export.def"

KINDS = {
    "COUPLE_ENDED": (15, "Couple ended"), "TITLE": (16, "Title earned"), "GRAVE_REMOVED": (17, "Grave removed"),
    "FAITH": (18, "Faith changed"), "AGE": (19, "Age changed"), "SKILLS": (20, "Skills changed"),
    "PREFERENCES": (21, "Likes and dislikes changed"), "HEALTH": (22, "Health changed"), "JOB": (23, "Job changed"),
    "VILLAGE": (24, "Village changed"), "TIME_WARP": (25, "Time warp"),
    "GATHERING": (27, "Tribe gathering"), "STORY": (28, "Story told"), "FAMILY": (29, "Family time"),
    "LEARNED": (30, "Learned from a parent"), "MOURNED": (31, "Mourned"),
}


class TheKindsAreOneList(unittest.TestCase):
    def test_the_exporter_and_the_companions_header_agree(self):
        source = EXPORTER.read_text(encoding="utf-8")
        header = HEADER.read_text(encoding="utf-8")
        for name, (number, heading) in KINDS.items():
            with self.subTest(kind=name):
                self.assertRegex(source, rf"\bKIND_{name} = {number}\b")
                self.assertRegex(header, rf"#define VV_KIND_{name} {number}\b")
                self.assertIn(f'case KIND_{name}: return "{heading}\\n";', source)
                # The header line reader never takes a record of the kind for a log's header.
                self.assertIn(f'strncmp(line, "{heading}", {len(heading)}) == 0', source)

    def test_the_new_exports_are_exported(self):
        exports = DEF.read_text(encoding="utf-8")
        for export, size in (("WriteVillageWideRecord", 12), ("VillagerChangesBegin", 4), ("VillagerChangesEnd", 8)):
            self.assertIn(f"{export}=_{export}@{size}", exports)

    def test_only_a_grave_removed_goes_to_the_deaths_log(self):
        source = EXPORTER.read_text(encoding="utf-8")
        family = source[source.index("static int log_family_of(int kind)"):]
        family = family[:family.index("\n}\n")]
        self.assertIn("kind == KIND_GRAVE_REMOVED", family)
        for name in KINDS:
            if name != "GRAVE_REMOVED":
                self.assertNotIn(f"KIND_{name}", family, name)

    def test_every_new_kind_waits_for_the_save(self):
        """The log never runs ahead of the save: each is held like Appearance changed (kind_waits_for_save)."""
        source = EXPORTER.read_text(encoding="utf-8")
        body = source[source.index("static int kind_waits_for_save(int kind)"):]
        body = body[:body.index("\n}\n")]
        self.assertIn("kind >= KIND_COUPLE_ENDED && kind <= KIND_TIME_WARP", body)
        self.assertIn("kind >= KIND_GATHERING && kind <= KIND_MOURNED", body)
        self.assertEqual(source.count("kind_waits_for_save("), 3, "defined once, asked by emit_record and flush_pending")

    def test_the_identity_lines_are_the_same_in_every_game(self):
        """No game gets less than another: the Age and Sex lines are written for every change kind, whatever the
        game (no GAME_ test guards them)."""
        source = EXPORTER.read_text(encoding="utf-8")
        at = source.index("if (detail >= 1 && kind_is_change(kind)) {")
        block = source[at:source.index("\n    }\n", at)]
        self.assertNotIn("GAME_VV", block)
        self.assertIn('"  Sex: %s\\n"', block)
        self.assertIn('"  Age: %d\\n"', block)


class TheReadersKnowThem(unittest.TestCase):
    def test_the_reconciliation_counts_each_heading_as_a_record(self):
        for _name, (_n, heading) in KINDS.items():
            self.assertTrue(vv_reconcile.RECORD_HEAD.match(heading), heading)

    def test_a_villagers_change_is_a_change_the_game_made(self):
        for heading in ("Age changed", "Skills changed", "Likes and dislikes changed", "Health changed",
                        "Job changed", "Faith changed"):
            self.assertTrue(vv_reconcile.CHANGE_RECORD.match(heading), heading)
        for heading in ("Village changed", "Time warp", "Title earned", "Couple ended", "Grave removed",
                        "Tribe gathering", "Story told", "Family time", "Learned from a parent", "Mourned"):
            self.assertIsNone(vv_reconcile.CHANGE_RECORD.match(heading), heading)

    def test_the_change_lines_are_read_as_changes(self):
        import tempfile
        import vv_log_tools as tools
        checker = tools.load_checker()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            births = folder / "Virtual Villagers Fun Patcher Logs" / "Births and Conceptions"
            births.mkdir(parents=True)
            (births / "Virtual Villagers 3 Births and Conceptions Log 1.txt").write_bytes(
                ("Village: Tribe (Save 1)\nAge changed\n  Name: Kiwi\n  Sex: Female\n  Age: 1400 -> 360\n"
                 "  Changed by: Grant Youth\n  Head: 7\n  Body: 3\n  Likes: (none)\n  Dislikes: (none)\n\n"
                 "Skills changed\n  Name: Kiwi\n  Age: 360\n  Sex: Female\n  Farming: 40 -> 100\n"
                 "  Changed by: Grant Full Mastery\n  Head: 7\n  Body: 3\n  Likes: (none)\n  Dislikes: (none)\n\n")
                .replace("\n", "\r\n").encode("latin-1"))
            if not any(p.name.startswith("Virtual Villagers 3 Births") for p in checker.log_files(folder)):
                self.skipTest("the checker does not list this layout")
            logs = vv_reconcile.read_logs(folder, 3, 1, None)
        self.assertIn(("Kiwi", "Age", "1400", "360"), logs.event_changes)
        self.assertIn(("Kiwi", "Farming", "40", "100"), logs.event_changes)
        self.assertFalse([c for c in logs.event_changes if c[1] == "Changed by"])


if __name__ == "__main__":
    unittest.main()
