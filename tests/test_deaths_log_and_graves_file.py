"""The Deaths and Unaccounted Villagers logs and the Cause of Death files, on
real files.

Two 32-bit native harnesses drive the real DLLs against files on disk under a
throwaway save folder named after the harness:

* native/parentage_export/death_log_harness.c -- the shipped "VVFP Parentage
  Export.dll" (WriteVillageRecord): in all five games' record geometry, a
  "Death <n>" record in ONE format (name, age at death in the game's own
  units, cause, grave, epitaph, head, body, likes, dislikes), "Disappeared"
  and "Epitaph changed" unnumbered in the Deaths log, "Unaccounted <n>" in
  its own log; both logs created at a village's save (only when "VVFP Cause
  of Death.dll" ships), a record before the first save held and filed under
  the village, a record outside the game's table or a kind out of range
  refused, 256 Death records per file, and Start Over deleting that
  village's logs and no other's.
* native/vvfp_cause_of_death/cause_files_harness.c -- the TEST build of
  "VVFP Cause of Death.dll": the per-slot graves file's exact bytes (the
  player's own epitaph included), written atomically, read back by a new
  session, deaths before the slot is known kept, slots never mixed, an
  unreadable file set aside and a locked one left alone, Start Over
  forgetting the slot before the reset deletes the file; and the village
  roster's reconciliation at each save (nothing at the first save, one
  record per unreported departure or arrival, nothing for a reload's packing
  of the records, for reported departures and arrivals, or for another
  village's roster; a record freed by a reported burial or removal and then
  filled by a newcomer nobody reported -- of the same sex, or the buried
  villager's own bytes written back -- is one record, while a reported
  birth into it, a body kept or revived, and the reload after burials are
  nothing).

The harnesses need the 32-bit MSVC toolchain, so they run where it is
installed and are skipped elsewhere. The static checks run everywhere.
"""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CL = Path(
    r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC"
    r"\14.52.37025\bin\Hostx64\x86\cl.exe"
)
PARENTAGE = ROOT / "native" / "parentage_export" / "parentage_export.c"
RESET = ROOT / "native" / "shared" / "save_reset.c"
TEST_DLL = ROOT / "tests" / "test_dlls" / "VVFP Cause of Death.test.dll"


def run(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts" / script)],
        capture_output=True, text=True, timeout=600,
    )


class DeathsLogSource(unittest.TestCase):
    def test_deaths_have_their_own_folder_stem_and_marker(self):
        source = PARENTAGE.read_text(encoding="utf-8")
        # "Deaths and Disappearances" (the owner, 2026-10-09), named in native/shared/save_layout.h with
        # the folder's older name: an older build's "Deaths" is written where it is while only it
        # exists, and nothing is ever moved.
        self.assertIn("vv_layout_dir_rel_w(root, VV_DEATHS_LOGS_OLD, VV_DEATHS_LOGS_DIR)", source)
        self.assertIn("return family == LOG_DEATHS ? deaths_folder()", source)
        self.assertNotIn("vv_layout_move", source)
        layout = (ROOT / "native" / "shared" / "save_layout.h").read_text(encoding="utf-8")
        self.assertIn('#define VV_DEATHS_LOGS_DIR VV_LOGS_DIR L"\\\\Deaths and Disappearances"', layout)
        self.assertIn('#define VV_DEATHS_LOGS_OLD VV_LOGS_DIR L"\\\\Deaths"', layout)
        for n in range(1, 6):
            self.assertIn(f'L"Virtual Villagers {n} Deaths Log"', source)
        self.assertIn('return family == LOG_DEATHS ? "Death "', source)
        self.assertIn(': family == LOG_UNACCOUNTED ? "Unaccounted "', source)
        self.assertIn(': family == LOG_EVENTS ? "Island event " : "Conception ";', source)
        self.assertIn('#define UNACCOUNTED_FOLDER L"Virtual Villagers Fun Patcher Logs\\\\Unaccounted Villagers"', source)
        self.assertIn("return emit_record(game_id, kind, check ? records : NULL, text);", source)

    def test_start_over_sweeps_the_logs_and_the_companion_files(self):
        source = RESET.read_text(encoding="utf-8")
        # The Deaths logs' folder by its new name and, while an older build's has not moved, its old one.
        self.assertIn('L"Virtual Villagers Fun Patcher Logs\\\\Deaths and Disappearances"', source)
        self.assertIn('L"Virtual Villagers Fun Patcher Logs\\\\Deaths"', source)
        self.assertIn('L"Virtual Villagers Fun Patcher Logs\\\\Unaccounted Villagers"', source)
        self.assertIn('L"Virtual Villagers Fun Patcher Logs\\\\Island Events"', source)
        # ...and the same four logs in the slot's own folder (native/shared/log_slot.h).
        # ...and those four again in the save's own folder (native/shared/per_save.h): passes 12 to 15.
        self.assertIn("for (pass = 0; pass < 16; ++pass) {", source)
        self.assertIn("const int own_pass = pass >= 12;", source)
        self.assertIn("(own_pass ? own_subfolder_w(sub_w, slot_sub) : legacy_subfolder_w(sub_w, slot_sub))", source)
        self.assertIn('L"Births and Conceptions", L"Deaths and Disappearances", L"Unaccounted Villagers", L"Island Events"', source)
        # Each kind in its own folder (native/shared/data_subfolder.h), and
        # the loose name an older build wrote: both are the village's.
        for n in (1, 2):
            self.assertRegex(source, r'DATA_FORMAT\(VV_DATA_SUB_GRAVES, "Virtual Villagers %d Graves"\), '
                                     r'CAUSE_OF_DEATH_FORMAT\("%d"\)' % (n, n))
        # The roster by its new name, "Villagers at Last Save", and an older build's "Village Roster".
        for n in range(1, 6):
            self.assertRegex(source, r'DATA_FORMAT\(VV_DATA_SUB_UNACCOUNTED, "Virtual Villagers %d Villagers at Last Save"\),'
                                     r'\s+DATA_FORMAT\(VV_DATA_SUB_UNACCOUNTED, "Virtual Villagers %d Village Roster"\),'
                                     r'\s+ROSTER_FORMAT\("%d"\)' % (n, n, n))
        # The grave backfill's file (cod_backfill.inc) goes with the Deaths log.
        for n in range(1, 6):
            self.assertRegex(source, r'ROSTER_FORMAT\("%d"\), GRAVES_LOGGED_FORMAT\("%d"\)' % (n, n))
        self.assertIn('"%s\\\\Virtual Villagers Fun Patcher Data\\\\Deaths\\\\Virtual Villagers " n " Graves Logged - Save %d.dat"', source)
        self.assertIn('" Graves - Save %d.dat"', source)
        self.assertIn('" Village Roster - Save %d.dat"', source)

    def test_the_folders_are_spelled_out(self):
        for path in (PARENTAGE, RESET, ROOT / "native" / "vvfp_cause_of_death" / "vvfp_cause_of_death.c"):
            self.assertNotRegex(path.read_text(encoding="utf-8"), r'"VVFP Logs\\\\Deaths')


@unittest.skipUnless(CL.is_file(), "the 32-bit MSVC toolchain is not installed")
class Harnesses(unittest.TestCase):
    def test_the_deaths_log_harness_passes_against_the_shipped_dll(self):
        result = run("build_death_log_harness.ps1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("== 0 failure(s) ==", result.stdout)
        # 212, and 4 for an older build's "Deaths" beside "Deaths and Disappearances" (the owner,
        # 2026-10-09: old and new names alike): numbered after the highest in either folder; and 20 for
        # "Lost before birth" (4 in each game); and 2 for two deaths in a row with both folders there (the
        # owner's A New Home: four records all "Death 15"); and 12 for one folder of logs per save slot
        # (native/shared/log_slot.h: Save 2's own folder in each game, numbering on across folders, the
        # shared folders untouched, Death 8 from the slot folder's own highest); and 20 for every like and
        # dislike in the Death, Arrived and Birth records (4 in each game; v1.35.68); and 20 for "Name changed"
        # (4 in each game: a name changed in play is recorded, never hidden -- the owner, 2026-10-11); and 5
        # for a pending custom title printed for nobody (1 in each game; v1.35.70); and 30 for twins with
        # one fingerprint told apart by the looks their titles keep (6 in each game:
        # native/shared/custom_title_shown.h, the Story companion's rule); and 8 for one folder per save
        # (native/shared/per_save.h: a titles file in the save's own folder read, 1 in each game; an older
        # layout's slot folder that holds a log still appended to, numbered on, and no new folder made: 3);
        # and 19 for the parents a villager who disappears or passes away keeps in the record (the owner,
        # 2026-10-20: "make room for their parents in all 5 games"): 4 in each of The Lost Children to New
        # Believers, 3 in A New Home, whose come only from its Show Parents companion; and 8 for the carrier
        # of a delivery found by the pregnancy, whatever their sex (the owner, 2026-11-15): a look-alike not
        # carrying is never the mother, and a male carrier's litter is read (2 in each of The Lost Children to
        # New Believers); and 11 in New Believers for the Heathens (the owner, 2026-11-22: the logs record the
        # Heathens too, each record marked "Faction: Heathen", "Isolan" with Guardians of Isola's words): a Death,
        # Disappeared, Arrived, Birth and Conception record marked, the Unaccounted record's own line never a
        # second, "Left the tribe" never marked, Isolan and Heathen again, a believer never; and 41 for the skin
        # tone (the owner, 2026-12-03: "record skin tone in all logs"): the stand-in Skin Tones companion loaded,
        # then 8 in each game (Copper and Default/Base Game named, no tone no line, a copy never named, a Birth's
        # child, a Conception's mother and father); and 17 more from the self-review of #916: 3 in each game (a
        # Birth with no count of babies still names the tone, WriteParentageBirthAfterwards exported, a Birth
        # recorded afterwards names none) and 2 in New Believers (a Couple formed record, each Heathen's tone);
        # and 32 in each game for the change records (the owner, 2026-12-06: "everything is important and must be
        # logged"): Title earned, Couple ended, Faith changed, Grave removed (the Deaths log), VillagerChangesBegin
        # / End's Age, Skills, Health and Job changed records, and WriteVillageWideRecord's Village changed and
        # Time warp, each held until the save; and 7 in each game for the Daily changes (kind 26, the owner,
        # 2026-12-06): written, the period and looks, each skill in the game's own word, refused with no changes,
        # never in the Deaths log, and VillagerChangesLogged's villager once and nothing after; and 3 in each
        # game for the Twins and triplets skin tone line (the owner, 2026-12-08): a twin's outcome, a
        # triplet's outcome, and none for a single baby; and 4 in each game for the Heathen tribe's records (the
        # owner, 2026-12-12): a Tribe gathering, a Story told, a Family time, a Learned from a parent and a Mourned
        # accepted, each with its heading and lines.
        self.assertEqual(len(re.findall(r"^  ok ", result.stdout, re.M)), 429 + 5 * 32 + 5 * 7 + 5 * 3 + 5 * 10,
                         result.stdout)
        self.assertEqual(result.stdout.count("  ok   VillagerChangesEnd: four records (age, skills, health, job)"), 5)
        self.assertEqual(result.stdout.count("  ok   Grave removed: in the Deaths log, unnumbered"), 5)
        self.assertEqual(result.stdout.count("  ok   a male carrier: Born as: Twin"), 4)
        self.assertEqual(result.stdout.count("  ok   ...with the parents the game kept on the record, their heads "
                                             "and bodies"), 4)
        self.assertEqual(result.stdout.count("  ok   ...a parent the game never recorded is left out, never made up"), 4)
        self.assertEqual(result.stdout.count("  ok   a villager with no recorded parents (a founder) gets no Parents "
                                             "block"), 5)
        self.assertIn("  ok   ...and A New Home without its Show Parents companion names none", result.stdout)
        self.assertEqual(result.stdout.count("  ok   a titles file in the save's own folder is read"), 5)
        self.assertIn("  ok   appended to the older slot folder's log as Death 3", result.stdout)
        self.assertIn("  ok   ...and nothing written in the save's own folder", result.stdout)
        self.assertIn("  ok   A PENDING CUSTOM TITLE IS PRINTED FOR NOBODY", result.stdout)
        self.assertEqual(result.stdout.count(
            "  ok   TWINS WITH ONE FINGERPRINT AND DIFFERENT LOOKS EACH SHOW THEIR OWN BOUND TITLE"), 5)
        self.assertEqual(result.stdout.count(
            "  ok   THE RECORD AT THE ENTRY'S INDEX HOLDING THE OTHER TWIN (A STALE FILE) SHOWS NONE"), 5)
        self.assertIn("  ok   another village gets its own Deaths log, in its own slot's folder", result.stdout)
        self.assertIn("  ok   ...numbered on from the game's highest Death in any folder", result.stdout)
        self.assertIn("  ok   numbered Death 6 and Death 7 after the older folder's Death 5, never Death 6 twice", result.stdout)
        self.assertIn("  ok   written in Save 1's own Deaths and Disappearances as Death 6, after the shared folders' Death 5",
                      result.stdout)
        self.assertIn("  ok   the older folder's log is untouched", result.stdout)

    @unittest.skipUnless(TEST_DLL.is_file(), "test builds are not in the release source archive (tests/test_dlls)")
    def test_the_graves_file_harness_passes_against_the_test_build(self):
        result = run("build_cause_files_harness.ps1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASSED: 0 failure(s)", result.stdout)
        # 58, and 4 for the roster's older name in its folder (native/shared/save_layout.h): used under
        # that name, loose or in its folder, never moved or renamed; and 11 for section 11, the Custom
        # Island Event's "Dies" (v1.35.68: "Died in a custom island event"); and 6 for one folder per save
        # (native/shared/per_save.h): the bad file set up in the save's own folder (1), and a graves file
        # still in the older layout's Graves\ read and written there, Start Over clearing both places (5); and 10
        # for section 12, A New Home's Golden Child: his grave marked at the burial (flag 2, version 3), "Golden
        # Child" as its Job line with Children's Graves Say Apprentice, a child's epitaph, read back by a new session;
        # and 5 for VvfpCauseKilledBy (v1.35.97): the export, the 'VCW1' file with the author's words, the Death
        # record in those words, the words dropped once used, Start Over deleting the file; and 3 for the V28
        # exports (cie-v6-binary.md 22): VvfpCauseDiedUnrecovered and VvfpCauseBabyLost exported, the death with no
        # body (always "Unknown causes", no grave) and the baby lost; and 7 for long words (2026-11-17): version 2
        # written whole twice, a version 1 words file written and still read, version 2 read by a new session with
        # all 2,000 characters in the Death record, used up twice.
        self.assertEqual(len(re.findall(r"^  ok ", result.stdout, re.M)), 62 + 11 + 6 + 10 + 5 + 3 + 7,
                         result.stdout)
        self.assertIn("  ok   the body's Death record says the author's words", result.stdout)
        self.assertIn("  ok   his grave's Job line: Golden Child", result.stdout)
        self.assertIn("  ok   version 3: the child's grave flags 0, epitaph 12; the Golden Child's flag 2, epitaph 13",
                      result.stdout)
        self.assertIn("  ok   a new grave is written there too, nothing in the save's own folder", result.stdout)
        self.assertIn("  ok   Start Over deletes the graves file in the older layout's Graves\\ and in the save's own",
                      result.stdout)
        self.assertIn("  ok   the save read and wrote it under its older name, never renaming it: nobody unaccounted",
                      result.stdout)
        self.assertIn("  ok   the save used the roster where an older build left it (loose, by its older name), never moving it",
                      result.stdout)


if __name__ == "__main__":
    unittest.main()
