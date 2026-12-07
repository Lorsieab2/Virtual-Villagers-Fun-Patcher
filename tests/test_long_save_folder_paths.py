"""Every companion that keeps a file per save writes it under a long save folder (the owner, 2026-12-07: "why is my
shrine to the ancestors suddenly empty???").

THE CAUSE.  The companions built "<Documents>\\LDW\\<exe base>\\Virtual Villagers Fun Patcher\\Save <S>\\Data\\<folder>\\
<file>" after a guess at its length: `lstrlen(docs) + lstrlen(exe base) + 160 >= MAX_PATH - 27` refused it.  The owner's
Documents is OneDrive's (33 characters with a five-letter user name) and the 256 Villagers build's executable
is "Virtual Villagers - New Believers - Modded 256" (46): 33 + 46 + 160 = 239 >= 233, so New Believers' Shrine to the
Ancestors ("VVFP Heathen Mausoleum.dll"), Heathen Aging and Heathen Life never wrote their files -- although the real
path is about 175 characters.  Every Heathen grave was gone at the next load.  The path is now built and measured
(native/shared/save_data_path.h).

Each companion below is driven, emulated, through the scenario its own test file uses to write its file, with exactly
the owner's Documents folder and the 256 build's executable under the owner's Downloads folder; the file must land at
the real path.  The source check keeps the guess from coming back in any companion.
"""
from __future__ import annotations

import re
import struct
import sys
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

USERS = "C:\\Users\\"                       # joined at run time: no user's folder is written into the repo
OWNER_DOCS = USERS + "Mabel" + "\\OneDrive\\Documents"     # 33 characters, a five-letter user name
DOWNLOADS = USERS + "Mabel" + "\\Downloads\\VV5 Preview 2026-12-06 Heathen Rules v3\\"
BASES = {
    3: "Virtual Villagers - The Secret City - Modded 256",
    4: "Virtual Villagers - The Tree of Life - Modded 256",
    5: "Virtual Villagers - New Believers - Modded 256",
}

try:
    import story_emulator
    import test_vv5_heathen_mausoleum as mausoleum
    import test_vv5_heathen_aging as aging
    import test_vv5_heathen_evolution as evolution
    import test_vv5_heathen_life as life
    import test_vv3_both_factions as both_factions
    import test_vv3_fruit_tree_timing as fruit_timing
    import test_vv4_yellow_fruit_trees_limited as yellow_fruit
    HAVE = True
except ImportError:  # pragma: no cover - environment dependent
    HAVE = False


def _skip(module_name: str) -> str | None:
    if not HAVE:
        return "the emulated companions' tests could not be imported"
    module = globals()[module_name]
    skip = getattr(module, "_skip", None)
    reason = skip() if callable(skip) else None
    if reason:
        return reason
    if module_name in ("fruit_timing", "yellow_fruit", "both_factions") and not getattr(module, "HAVE_EMULATOR",
                                                                                         True):
        return "unicorn/pefile not installed"
    return None


def exe_path(game: int) -> bytes:
    base = BASES[game]
    return (DOWNLOADS + base + "\\" + base + ".exe").encode("latin-1")


def data_folder(game: int, slot: int, docs: str = OWNER_DOCS) -> str:
    return f"{docs}\\LDW\\{BASES[game]}\\Virtual Villagers Fun Patcher\\Save {slot}\\Data\\"


def owner_machine(game: int, docs: str = OWNER_DOCS) -> ExitStack:
    """The owner's Documents and the 256 build's executable, for every emulated companion made inside."""
    stack = ExitStack()

    def module_name(p):
        path = exe_path(game)
        size = p.arg(2)
        path = path[: size - 1]
        p.write(p.arg(1), path + b"\0")
        return len(path), 12

    def documents(self, p):
        p.write(p.arg(1), docs.encode("latin-1") + b"\0")
        return 1, 16

    stack.enter_context(mock.patch.object(story_emulator.Process, "_api_GetModuleFileNameA", module_name))
    for module, cls, name in (("mausoleum", "Village", "_documents"), ("aging", "Village", "_documents"),
                              ("life", "Camp", "_documents"), ("both_factions", "Files", "_SHGetSpecialFolderPathA")):
        stack.enter_context(mock.patch.object(getattr(globals()[module], cls), name, documents))
    return stack


@unittest.skipIf(not HAVE, "the emulated companions' tests could not be imported")
class TheOwnersPathFits(unittest.TestCase):
    def test_the_old_guess_refused_it_and_the_real_path_is_far_shorter(self):
        docs, base = len(OWNER_DOCS), len(BASES[5])
        self.assertGreaterEqual(docs + base + 160, 260 - len(".unreadable-4294967295-999") - 1 + 1,
                                "the guess that refused the owner's path")
        real = data_folder(5, 1) + "Heathen Mausoleum\\Heathen Mausoleum - Save 1.dat"
        self.assertLess(len(real) + len(".unreadable-4294967295-999") + 1, 260)


@unittest.skipIf(_skip("mausoleum") if HAVE else True, (_skip("mausoleum") if HAVE else None) or "")
class ShrineToTheAncestors(unittest.TestCase):
    def test_the_graves_are_written_and_come_back_after_a_load(self):
        with owner_machine(5):
            v = mausoleum.Village()
            burier = v.villager(0, heathen=False)
            for i, name in ((1, "Palanke Salongo"), (2, "Yakani Peponi")):
                v.dead(i, heathen=True, name=name, age=1299 + i)
                v.bury(v.record(i), burier)
            self.assertEqual(v.save(1), 1)
            path = data_folder(5, 1) + "Heathen Mausoleum\\Heathen Mausoleum - Save 1.dat"
            self.assertIn(path, v.files, list(v.files))
            self.assertEqual(struct.unpack_from("<5I", v.files[path]), (0x314D4856, 1, 5, 2, 1))
            v.new_village()
            self.assertEqual(v.count(), 0)
            v.load(1)
            self.assertEqual(v.names(), ["Palanke Salongo", "Yakani Peponi"], "the graves after a reload")

    def test_a_path_that_really_is_too_long_is_refused_never_cut(self):
        docs = "C:\\" + "D" * 180
        with owner_machine(5, docs):
            v = mausoleum.Village()
            burier = v.villager(0, heathen=False)
            v.dead(1, heathen=True, name="Alpha")
            v.bury(v.record(1), burier)
            self.assertEqual(v.save(1), 1, "the game's own save goes on")
            self.assertEqual(v.files, {}, "no file, and never one at a shortened path")


@unittest.skipIf(_skip("evolution") if HAVE else True, (_skip("evolution") if HAVE else None) or "")
class HeathenAging(unittest.TestCase):
    def test_the_couples_and_the_tribe_files_are_written(self):
        with owner_machine(5):
            v = evolution.Evo256()
            man, woman = evolution._couple(v)
            self.assertEqual((v.couple_of(1), v.couple_of(2)), (2, 1))
            v.look(1)
            couples = data_folder(5, 1) + "Heathen Couples\\Heathen Couples - Save 1.dat"
            self.assertIn(couples, v.files, list(v.files))
            self.assertEqual(struct.unpack_from("<5I", v.files[couples]), (0x31434856, 1, 5, 1, 1))
            tribe = data_folder(5, 1) + "Heathen Tribe\\Heathen Tribe - Save 1.dat"
            self.assertIn(tribe, v.files, list(v.files))


@unittest.skipIf(_skip("life") if HAVE else True, (_skip("life") if HAVE else None) or "")
class HeathenLife(unittest.TestCase):
    def test_the_training_file_is_written(self):
        with owner_machine(5):
            camp = life.Camp(options=life.FREE)
            camp.save_slot(2)
            records = [camp.villager(i, age=400 + i, role=0) for i in range(12)]
            for r in records:
                camp.clock += 2000
                camp.unit(r)
            camp.clock += 2000
            camp.unit(records[0])
            path = data_folder(5, 2) + "Heathen Training\\Heathen Training - Save 2.dat"
            self.assertIn(path, camp.disk, list(camp.disk))
            self.assertEqual(struct.unpack_from("<5I", camp.disk[path])[:3], (0x31534856, 1, 5))


@unittest.skipIf(_skip("both_factions") if HAVE else True, (_skip("both_factions") if HAVE else None) or "")
class SecretCityBothFactions(unittest.TestCase):
    def test_the_second_faction_file_is_written(self):
        with owner_machine(3):
            g = both_factions.bought("immediate_fixed", first=both_factions.NATURE, first_levels=1,
                                     second_levels=1, expanded=True)
            game = g.new_game_object()
            g.save(game, 2)
            path = (data_folder(3, 2) + "Factions\\Virtual Villagers 3 Second Faction - Save 2.dat").lower()
            self.assertIn(path, g.files.files, list(g.files.files))


@unittest.skipIf(_skip("fruit_timing") if HAVE else True, (_skip("fruit_timing") if HAVE else None) or "")
class SecretCityFruitTrees(unittest.TestCase):
    def test_both_schedules_write_their_file(self):
        for companion in fruit_timing.DLLS:
            with self.subTest(companion=companion), owner_machine(3):
                v = fruit_timing.Village(companion, "immediate_fixed", True)
                for at, x in ((0, 0x500), (2500, 0x600)):
                    v.now = at
                    v.plant(x, kind=len(v.fruit()))
                v.run(10000)
                v.save()
                path = (data_folder(3, 1) + "Fruit Trees\\Virtual Villagers 3 Fruit Tree Timers - Save 1.dat").lower()
                self.assertIn(path, v.files.files, list(v.files.files))


@unittest.skipIf(_skip("yellow_fruit") if HAVE else True, (_skip("yellow_fruit") if HAVE else None) or "")
class TreeOfLifeYellowFruit(unittest.TestCase):
    def test_the_yellow_fruit_file_is_written(self):
        with owner_machine(4):
            t = yellow_fruit.Tree()
            t.villager()
            t.v.run_trip(yellow_fruit.fe.FRUIT)
            t.save()
            path = (data_folder(4, 1) + "Fruit Trees\\Virtual Villagers 4 Yellow Fruit Tree - Save 1.dat").lower()
            self.assertIn(path, t.files.files, list(t.files.files))


LONG_USER_DOCS = USERS + "A" * 40 + "\\OneDrive\\Documents"     # a 40-character Windows user name


@unittest.skipIf(not HAVE, "the emulated companions' tests could not be imported")
class AFortyCharacterUserName(unittest.TestCase):
    """The same companions under a 40-character Windows user name's OneDrive Documents: a save folder of 119
    characters, over every old guess's limit, with every real path still well inside MAX_PATH."""

    def test_the_shrine_graves(self):
        if _skip("mausoleum"):
            self.skipTest(_skip("mausoleum"))
        with owner_machine(5, LONG_USER_DOCS):
            v = mausoleum.Village()
            burier = v.villager(0, heathen=False)
            v.dead(1, heathen=True, name="Palanke Salongo", age=1300)
            v.bury(v.record(1), burier)
            self.assertEqual(v.save(1), 1)
            path = data_folder(5, 1, LONG_USER_DOCS) + "Heathen Mausoleum\\Heathen Mausoleum - Save 1.dat"
            self.assertIn(path, v.files, list(v.files))

    def test_the_heathen_tribe_and_training(self):
        if _skip("evolution") or _skip("life"):
            self.skipTest(_skip("evolution") or _skip("life"))
        with owner_machine(5, LONG_USER_DOCS):
            v = evolution.Evo256()
            evolution._couple(v)
            v.look(1)
            self.assertIn(data_folder(5, 1, LONG_USER_DOCS) + "Heathen Tribe\\Heathen Tribe - Save 1.dat", v.files)
        with owner_machine(5, LONG_USER_DOCS):
            camp = life.Camp(options=life.FREE)
            camp.save_slot(2)
            records = [camp.villager(i, age=400 + i, role=0) for i in range(12)]
            for r in records:
                camp.clock += 2000
                camp.unit(r)
            camp.clock += 2000
            camp.unit(records[0])
            self.assertIn(data_folder(5, 2, LONG_USER_DOCS) + "Heathen Training\\Heathen Training - Save 2.dat",
                          camp.disk)

    def test_the_secret_city_and_tree_of_life_files(self):
        if _skip("both_factions") or _skip("yellow_fruit"):
            self.skipTest(_skip("both_factions") or _skip("yellow_fruit"))
        with owner_machine(3, LONG_USER_DOCS):
            g = both_factions.bought("immediate_fixed", first=both_factions.NATURE, first_levels=1,
                                     second_levels=1, expanded=True)
            game = g.new_game_object()
            g.save(game, 2)
            path = data_folder(3, 2, LONG_USER_DOCS) + "Factions\\Virtual Villagers 3 Second Faction - Save 2.dat"
            self.assertIn(path.lower(), g.files.files)
        with owner_machine(4, LONG_USER_DOCS):
            t = yellow_fruit.Tree()
            t.villager()
            t.v.run_trip(yellow_fruit.fe.FRUIT)
            t.save()
            path = data_folder(4, 1, LONG_USER_DOCS) + "Fruit Trees\\Virtual Villagers 4 Yellow Fruit Tree - Save 1.dat"
            self.assertIn(path.lower(), t.files.files)


MAX_PATH = 260
TMP = len(".tmp")
ASIDE = len(".unreadable-4294967295-999") + 1                     # sidecar_io.h / data_subfolder.h, with the NUL
STATS_ASIDE = len(".previous-village-18446744073709551615-999.dat") + 1   # statistics_export.c move_aside, with the NUL


def _site(name, source, measured, gone, old_ok, real):
    """One path check: its file, a snippet of the measured check that must be there, the old guess that must be gone,
    and as functions of the save folder's length F (Documents + "\\LDW\\" + exe base): whether the OLD check accepted
    it, and whether the real longest path (with what the writer appends) fits MAX_PATH."""
    return name, source, measured, gone, old_ok, real


def _fits(tail: str, after: int = 0):
    """The real path fits: the folder, `tail`, `after` more characters (".tmp", a set-aside name) and the NUL."""
    return lambda f: f + len(tail) + after + 1 <= MAX_PATH


B = len(BASES[5])
PAID = "\\Virtual Villagers Fun Patcher Data\\Paid Purchases\\Virtual Villagers 5 Story Purchases - Save 1.dat"
APPROVAL = "\\Virtual Villagers Fun Patcher Data\\Cross-Check\\Virtual Villagers 5 Repair Approved - Save 1.dat"
MISSING = "\\Virtual Villagers Fun Patcher Data\\Last Names\\Virtual Villagers 5 Missing Last Names - Save 1.dat"
SEX_LOG = "\\Virtual Villagers Fun Patcher Data\\Sex Changes\\Sex Changes - Save 1.txt"
GAME_LOG = "\\ldwLog 4294967295.txt"
WORDS = "\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Like and Dislike Words\\Virtual Villagers 1 Log Words.dat"
LIBRARY = "\\Virtual Villagers Fun Patcher\\Custom Island Events\\*.cieg"
ELDERS = "\\Virtual Villagers Fun Patcher Data\\Village Elders\\Village Elders - Save 1.dat"
BIRTHS = "\\Virtual Villagers Fun Patcher Logs\\Save 1\\Births and Conceptions\\" \
         "Virtual Villagers 5 Births and Conceptions Log 4096.txt"
STATS_LOG = "\\Virtual Villagers Fun Patcher Logs\\Save 1\\Village Statistics\\Village Statistics v2 - Save 1.txt"
OWN_STATS_LOG = "\\Virtual Villagers Fun Patcher\\Save 1\\Logs\\Village Statistics\\Village Statistics v2 - Save 1.txt"
TOTEMS = "\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Elder Totems\\ElderTotems.dat"
DEATHS_LOG = "\\Virtual Villagers Fun Patcher\\Save 1\\Logs\\Deaths and Disappearances\\" \
             "Virtual Villagers 5 Deaths Log 1.txt"
GRAVE_MASKS = "\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Grave Masks\\Grave Masks - Save 1.dat"

SITES = [
    _site("Story / Origins purchases (paid_purchases.h)", "native/shared/paid_purchases.h",
          'vv_path_format_a(out, VV_TMP_RESERVE, "%s\\\\" VV_PAID_FOLDER', "+ 160 >= MAX_PATH",
          lambda f: f + 160 < MAX_PATH, _fits(PAID, TMP)),
    _site("Repair approval (crosscheck_bridge.h)", "native/shared/crosscheck_bridge.h",
          "if (!vv_path_format_w(path, 0, L\"%ls\\\\Virtual Villagers Fun Patcher Data\\\\Log Checks", "+ 120 > MAX_PATH",
          lambda f: f + 120 <= MAX_PATH, _fits(APPROVAL)),
    _site("Missing last names answer (crosscheck_bridge.h)", "native/shared/crosscheck_bridge.h",
          "|| !vv_path_format_w(path, VV_TMP_RESERVE, request", "+ 60 > MAX_PATH",
          lambda f: f + 120 <= MAX_PATH, _fits(MISSING, TMP)),
    _site("A New Home's Sex Changes log (vv1_parentage.c)", "native/vv1_parentage/vv1_parentage.c",
          "if (!vv_path_format_a(path, VV_DATA_RESERVE, \"%s\\\\LDW\\\\%s\\\\\" VV_DATA_FOLDER \"\\\\Sex Changes",
          "+ 96 > MAX_PATH", lambda f: f - 5 + 96 <= MAX_PATH - ASIDE, _fits(SEX_LOG, ASIDE - 1)),
    _site("The game's own log (vvfp_game_log.c)", "native/vvfp_game_log/vvfp_game_log.c",
          'sizeof(L"\\\\ldwLog 4294967295.txt")', "wlen(base) + 40 >= MAX_PATH",
          lambda f: f - 5 + 40 < MAX_PATH, _fits(GAME_LOG)),
    _site("Like and Dislike Words (log_words.h)", "native/shared/log_words.h",
          "return vv_save_folder(folder, VV_LOG_WORDS_SAVE_TAIL)", "vv_save_folder(folder, 160)",
          lambda f: f + 160 < MAX_PATH, _fits(WORDS)),
    _site("Custom Island Events library (story_graph.inc)", "native/vvfp_story_upgrades/story_graph.inc",
          'Custom Island Events\\\\*.cieg") - 1)', "vv_save_folder(out, 160)",
          lambda f: f + 160 < MAX_PATH, _fits(LIBRARY)),
    _site("Village Elders (village_elders.c)", "native/statistics_export/village_elders.c",
          'name, VV_PS_STATS_ASIDE_RESERVE)', 'L"Village Elders", name, 64)',
          lambda f: f + len(ELDERS) + 64 < MAX_PATH, _fits(ELDERS, STATS_ASIDE - 1)),
    _site("Births and Conceptions log (parentage_export.c)", "native/parentage_export/parentage_export.c",
          "vv_save_subfolder_w(folder, sub, log_file_tail(g->log_name))", "vv_save_subfolder_w(folder, sub, 64)",
          lambda f: f + len(BIRTHS) - len("\\Virtual Villagers 5 Births and Conceptions Log 4096.txt") + 64 < MAX_PATH,
          _fits(BIRTHS)),
    _site("Start Over: the save's own Village Statistics log (save_reset.c)", "native/shared/save_reset.c",
          "!vv_save_folder_w(root, (int)wcslen(slot_sub) + 1)) {", "+ 1 + 64 + 16",
          lambda f: f + len(OWN_STATS_LOG) - len("\\Village Statistics v2 - Save 1.txt") + 80 < MAX_PATH,
          _fits(OWN_STATS_LOG)),
    _site("Start Over: the older layout's Village Statistics log (save_reset.c)", "native/shared/save_reset.c",
          "if (!vv_save_folder_w(root, (int)wcslen(sub) + 1)) {", "(int)wcslen(sub) + 1 + 64)",
          lambda f: f + len(STATS_LOG) - len("\\Village Statistics v2 - Save 1.txt") + 64 < MAX_PATH,
          _fits(STATS_LOG)),
    _site("The Lost Children's Elder Totems (vvfp_vv2_totems.c)", "native/vvfp_vv2_totems/vvfp_vv2_totems.c",
          'sizeof(".another-village-4294967295-999"))', "#define VV_PS_RESERVE_TOTEMS 40",
          lambda f: f + len(TOTEMS) + 40 < MAX_PATH, _fits(TOTEMS, len(".another-village-4294967295-999"))),
    _site("Grave Masks: the Deaths logs it reads (vvfp_grave_masks.c)", "native/vvfp_grave_masks/vvfp_grave_masks.c",
          'sizeof("\\\\Virtual Villagers 5 Deaths Log 4294967295.txt")', "base_path(base, 160)",
          lambda f: f + 3 + 160 < MAX_PATH, _fits(DEATHS_LOG)),
    _site("Grave Masks: its own file (vvfp_grave_masks.c)", "native/vvfp_grave_masks/vvfp_grave_masks.c",
          'vv_save_data_path(slot, "Grave Masks", "Grave Masks - Save %d.dat", GM_RESERVE', "120 + GM_RESERVE",
          lambda f: f + 3 + 120 + ASIDE < MAX_PATH, _fits(GRAVE_MASKS, ASIDE - 1)),
]


class EveryPathCheckMeasuresTheRealPath(unittest.TestCase):
    """Each path check that used a fixed slack now measures the real path (the measured check is in its source, the
    guess is gone).  For each, save folders the old guess refused although their real longest path (with what the
    writer appends) fits MAX_PATH are shown to exist, and the 40-character user name's folder is a legal one."""

    def test_each_check(self):
        forty = len(LONG_USER_DOCS) + len("\\LDW\\") + B
        self.assertEqual(forty, 119)
        for name, source, measured, gone, old_ok, real in SITES:
            with self.subTest(name):
                text = (ROOT / source).read_text(encoding="utf-8")
                self.assertIn(measured, text, "the measured check")
                self.assertNotIn(gone, text, "the old guess")
                refused = [f for f in range(20, MAX_PATH) if real(f) and not old_ok(f)]
                self.assertTrue(refused, "the old guess refused legal paths")
                self.assertTrue(real(forty), "a 40-character user name with the 256 build is legal")


class NoCompanionGuessesThePathLength(unittest.TestCase):
    """The per-save file companions build their path through save_data_path.h, which measures it."""

    GUESS = re.compile(r"lstrlenA\(docs\)\s*\+\s*lstrlenA\(base\)\s*\+\s*\d+")

    def test_no_fixed_slack_guess_in_native(self):
        found = []
        for path in sorted((ROOT / "native").rglob("*")):
            if path.suffix.lower() not in (".c", ".h", ".inc") or "harness" in path.name:
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if self.GUESS.search(line):
                    found.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
        self.assertEqual(found, [])

    def test_the_heathen_companions_use_the_measured_path(self):
        for rel, call in (("native/vvfp_heathen_mausoleum/vvfp_heathen_mausoleum.c", "vv_save_data_path("),
                          ("native/vvfp_heathen_aging/vvfp_heathen_aging.c", "vv_save_data_path("),
                          ("native/vvfp_heathen_life/vvfp_heathen_life.c", "vv_save_data_path("),
                          ("native/vvfp_vv3_both_factions/vvfp_vv3_both_factions.c", "vv_save_data_path("),
                          ("native/vvfp_vv4_fruit_supply/vvfp_vv4_fruit_supply.c", "vv_save_data_path("),
                          ("native/shared/vv3_fruit_timers.h", "vv_save_data_path(")):
            with self.subTest(rel):
                self.assertIn(call, (ROOT / rel).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
