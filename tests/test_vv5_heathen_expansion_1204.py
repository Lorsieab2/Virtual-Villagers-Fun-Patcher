"""Heathen Tribe Expansion and Evolution: the owner's rules of 2026-12-04 that are not the looks themselves
(those are tests/test_vv5_heathen_life.py), and the row's unpatch round trip.

  * Unpatch round trip (a bug found along the way, 2026-12-04): a build with the row writes "VVFP Heathen Tribe
    Births.txt", "VVFP Heathen Arrivals.txt" and "VVFP Heathen Options.txt" beside its companions; a re-patch of the
    same folder without the row must leave exactly what a build that never had it leaves.
  * Rule 8 (src/vv5_heathen_top_up.py): Repair Saves OFFERS -- never automatically -- 5 to 10 Heathens when the
    tribe is 20 or more below its size; the request file is the one "VVFP Heathen Aging.dll" reads
    (native/shared/heathen_evo.h HE_TOPUP_*).
  * Rule 9 ("heathens should age at the same rate as believers"): the game's age credit 0x46FE90 computes one
    amount for every record before its Heathen test at 0x470077, and the Age and Nursing Timer Speed companion's
    splice 0x46FFA3 is before that test, so a Heathen's units are the believers' units (the behaviour itself:
    tests/test_vv5_heathen_aging.py and tests/test_vv5_time_warp_ages_heathens.py).
  * Rules 11-12 ("heathens can play sounds associated with their actions too", "and particles"): the looks queue
    the believers' own sound (type 0x1B, 0x475160) and effect (type 0x16, 0x474F50) steps with the believers'
    numbers, so the step runner plays them by its own volume and distance rule.
"""
from __future__ import annotations

import hashlib
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import patcher_files  # noqa: E402
import vv5_heathen_top_up as top  # noqa: E402
import vv_fun_patcher as patcher  # noqa: E402

ROW = "vv5_heathen_tribe_evolution"
STOCK_EXE = ROOT / "inputs" / "vv5-stock-copy" / "Virtual Villagers - New Believers.exe"
LIFE_C = ROOT / "native" / "vvfp_heathen_life" / "vvfp_heathen_life.c"
TRIBE_INC = ROOT / "native" / "vvfp_heathen_aging" / "heathen_tribe.inc"
EVO_H = ROOT / "native" / "shared" / "heathen_evo.h"
SETTINGS = (patcher.HEATHEN_BIRTHS_FILE, patcher.HEATHEN_ARRIVALS_FILE, patcher.HEATHEN_OPTIONS_FILE)


def _files(folder: Path) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*")
            # the two reports describe each build (its folder and time): not compared
            if p.is_file() and p.name not in ("VVFP Patch Log.json", "VVFP Transparency Log.txt")
            and not p.name.endswith((".patch-log.json", ".transparency.json"))}


class OwnedSettingFiles(unittest.TestCase):
    def test_the_rows_setting_files_are_the_patchers_own(self):
        import json
        import types
        game_id = json.loads((ROOT / "data" / f"{ROW}_feature.json").read_text(encoding="utf-8"))["game_id"]
        build = types.SimpleNamespace(id=game_id)        # the function reads only the build's id
        with tempfile.TemporaryDirectory() as work:
            owned = patcher._patcher_owned_companion_keys(build, Path(work))
        for name in SETTINGS:
            self.assertIn(patcher_files.installed_relative_path(name).as_posix().casefold(), owned, name)


@unittest.skipUnless(STOCK_EXE.is_file(), "the stock executable is not present (inputs/)")
class BuildAndUnpatch(unittest.TestCase):
    def test_a_re_patch_without_the_row_is_a_build_that_never_had_it(self):
        with tempfile.TemporaryDirectory(prefix="vvfp_he_build_") as work:
            base = Path(work)
            (base / "game").mkdir()
            source = base / "game" / STOCK_EXE.name
            shutil.copy2(STOCK_EXE, source)

            def build(root: Path, ids: list[str], overwrite: bool = False) -> Path:
                output, _ = patcher.apply_patch(source, patch_mode="stock", overwrite=overwrite,
                                                fun_patch_ids=ids, output_root=root)
                return output.parent

            folder = build(base / "out", [ROW])
            files = _files(folder)
            for name in SETTINGS:
                self.assertTrue(any(key.endswith("/" + name) or key == name for key in files), name)
            self.assertEqual(source.read_bytes(), STOCK_EXE.read_bytes(), "the stock source is never written")
            again = build(base / "out", [], overwrite=True)
            self.assertEqual(again, folder)
            fresh = build(base / "fresh", [])
            self.assertEqual(_files(again), _files(fresh))
            for name in (*SETTINGS, "VVFP Heathen Aging.dll", "VVFP Heathen Life.dll", "VVFP Heathen Mausoleum.dll",
                         "VVFP Heathen Tribe Evolution.txt"):
                self.assertFalse(any(name in key for key in _files(again)), name)


class _Processes:
    def __init__(self, running: bool = False):
        self.running = running

    def find(self, exe):
        return [1] if self.running else []


class TopUp(unittest.TestCase):
    def test_the_file_layout_matches_the_companions(self):
        text = EVO_H.read_text(encoding="utf-8")
        self.assertIn("#define HE_TOPUP_MAGIC 0x31554856u", text)
        self.assertIn('#define HE_TOPUP_FILE "Heathen Top-up - Save %d.dat"', text)
        self.assertIn(f"#define HE_TOPUP_MIN {top.LEAST}", text)
        self.assertIn(f"#define HE_TOPUP_MAX {top.MOST}", text)
        self.assertIn(f"#define HE_TOPUP_BELOW {top.BELOW}", text)
        self.assertIn(f'#define HE_TRIBE_FOLDER "{top.FOLDER}"', text)
        data = top.payload(3, 7)
        self.assertEqual(struct.unpack("<6I", data), (0x31554856, 1, 5, 1, 3, 7))
        self.assertEqual(top.request_path(Path("X"), 3).as_posix(),
                         "X/Virtual Villagers Fun Patcher/Save 3/Data/Heathen Tribe/Heathen Top-up - Save 3.dat")

    def test_offered_only_twenty_or_more_below_and_five_to_ten(self):
        self.assertFalse(top.Survey(tribe=30, tribe_max=49).offered)
        self.assertTrue(top.Survey(tribe=30, tribe_max=50).offered)
        self.assertFalse(top.Survey(tribe=0, tribe_max=0).offered, "the tribe size off: never offered")
        self.assertEqual(top.Survey(tribe=0, tribe_max=50).most(), 10)
        self.assertEqual(top.Survey(tribe=30, tribe_max=50).most(), 10)

    def test_the_request_is_written_only_when_asked_and_the_game_is_closed(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / "Virtual Villagers - New Believers"
            folder.mkdir()
            found = top.Survey(tribe=10, tribe_max=40)
            path = top.request(folder, 2, 6, found, processes=_Processes())
            self.assertEqual(path.read_bytes(), top.payload(2, 6))
            self.assertEqual(list(path.parent.iterdir()), [path], "no temporary file left")
            path.unlink()
            with self.assertRaises(top.TopUpError):
                top.request(folder, 2, 6, found, processes=_Processes(running=True))
            with self.assertRaises(top.TopUpError):
                top.request(folder, 2, 11, found, processes=_Processes())
            with self.assertRaises(top.TopUpError):
                top.request(folder, 2, 5, top.Survey(tribe=30, tribe_max=40), processes=_Processes())
            self.assertFalse(path.exists())

    def test_the_tribe_counts_every_baby_on_the_way_as_the_companion_does(self):
        """Codex (#914): a Heathen expecting twins or triplets adds her litter, as the DLL's tribe_count does
        (R_LITTER, record +0x1C50 = the name +0xB4); an unset litter counts 1."""
        self.assertEqual(top.LITTER, 0xB4)
        self.assertIn("(i32(r, R_LITTER) > 0 ? i32(r, R_LITTER) : 1)",
                      (ROOT / "native" / "vvfp_heathen_aging" / "vvfp_heathen_aging.c").read_text(encoding="utf-8"))
        stride, base = 0x200, 0x40
        data = bytearray(base + 5 * stride)
        names = [base + k * stride for k in range(5)]
        # (Heathen, expecting, litter): a believer, a Heathen, twins, triplets, an unset litter
        for name, (heathen, expecting, litter) in zip(names, ((0, 1, 2), (1, 0, 0), (1, 1, 2), (1, 1, 3), (1, 1, 0))):
            data[name + top.FACTION] = heathen
            struct.pack_into("<i", data, name + top.PREGNANCY, expecting)
            struct.pack_into("<i", data, name + top.LITTER, litter)
        entries = top.ln._entries
        top.ln._entries = lambda game, blob: iter(names)
        try:
            self.assertEqual(top.tribe_count(bytes(data)), 4 + 2 + 3 + 1)
        finally:
            top.ln._entries = entries

    def test_the_rows_tribe_size_is_read_from_the_options_beside_the_game(self):
        with tempfile.TemporaryDirectory() as work:
            game = Path(work)
            self.assertEqual(top.row_settings(game), (False, 0, 20), "the row not installed: no offer")
            flag = game / patcher_files.installed_relative_path(top.FLAG)
            flag.parent.mkdir(parents=True, exist_ok=True)
            flag.write_text("", encoding="ascii")
            self.assertEqual(top.row_settings(game), (True, 0, 20))
            options = game / patcher_files.installed_relative_path(top.OPTIONS)
            options.write_text("# options\nshow_percent=25\ntribe_max=60\n", encoding="ascii")
            self.assertEqual(top.row_settings(game), (True, 60, 20))
            # he_option's rules: the first line wins, kept within the bounds, spaces around '=' allowed
            options.write_text("tribe_max = 300\ntribe_max=40\nroom_kept=5\n", encoding="ascii")
            self.assertEqual(top.row_settings(game), (True, 256, 10))
            options.write_text("tribe_max=-4\nroom_kept=x\n", encoding="ascii")
            self.assertEqual(top.row_settings(game), (True, 0, 20))

    def test_the_offer_uses_the_tribe_size_the_companion_keeps(self):
        """Codex (#914): VvfpStartup keeps tribe_max at least HE_TRIBE_MIN and never into the room kept for
        believers (slots less room_kept); the survey uses the same size, so a tribe at that size is not offered."""
        startup = (ROOT / "native" / "vvfp_heathen_aging" / "vvfp_heathen_aging.c").read_text(encoding="utf-8")
        self.assertIn("g_tribe_max = (int)g_slots - g_room > HE_TRIBE_MIN ? (int)g_slots - g_room : HE_TRIBE_MIN;",
                      startup)
        evo = EVO_H.read_text(encoding="utf-8")
        for name, value in (("HE_ROOM_MIN", top.ROOM_MIN), ("HE_ROOM_MAX", top.ROOM_MAX),
                            ("HE_ROOM_DEFAULT", top.ROOM_DEFAULT), ("HE_TRIBE_MIN", top.TRIBE_MIN)):
            self.assertRegex(evo, rf"#define {name} {value}\b")
        self.assertEqual(top.effective_tribe_max(246, 20, 150), 130)
        self.assertEqual(top.effective_tribe_max(246, 20, 256), 236)
        self.assertEqual(top.effective_tribe_max(5, 20, 150), 10)
        self.assertEqual(top.effective_tribe_max(60, 20, 150), 60)
        self.assertEqual(top.effective_tribe_max(0, 20, 150), 0)
        self.assertFalse(top.Survey(tribe=130, tribe_max=top.effective_tribe_max(246, 20, 150)).offered)
        self.assertTrue(top.Survey(tribe=110, tribe_max=top.effective_tribe_max(246, 20, 150)).offered)

    def test_the_offer_needs_record_room_and_a_tribe_the_companion_acts_on(self):
        """heathens_fit(): an arrival needs records free beyond room_kept; keep_topup(): a request is dropped while
        no Heathen is alive and The Last Heathen (project 25, registered with 1 at 0x437171) is unsolved."""
        self.assertFalse(top.Survey(tribe=10, tribe_max=60, spare=4).offered, "fewer than 5 records free")
        self.assertEqual(top.Survey(tribe=10, tribe_max=60, spare=7).most(), 7)
        self.assertEqual(top.Survey(tribe=10, tribe_max=60, spare=30).most(), 10)
        self.assertFalse(top.Survey(tribe=0, tribe_max=60, dormant=True).offered)
        inc = TRIBE_INC.read_text(encoding="utf-8")
        # (and none after The Last Heathen while "Stop new Heathens arriving after The Last Heathen" is ticked)
        self.assertIn("if ((!puzzle_done(LAST_HEATHEN) && living_heathens() <= 0) || arrivals_stopped()) {", inc)
        aging = (ROOT / "native" / "vvfp_heathen_aging" / "vvfp_heathen_aging.c").read_text(encoding="utf-8")
        self.assertIn("int spare = free_records() - g_room;", aging)
        self.assertIn("#define LAST_HEATHEN 25 ", aging)
        data = bytearray(0x20000)
        name = 0x18000
        entries = top.ln._entries
        top.ln._entries = lambda game, blob: [name]
        try:
            self.assertTrue(top.dormant(bytes(data)), "a believer only, The Last Heathen unsolved")
            struct.pack_into("<i", data, top.PROJECTS + 8 * top.LAST_HEATHEN, 1)
            self.assertFalse(top.dormant(bytes(data)), "solved: the companion adds them")
            struct.pack_into("<i", data, top.PROJECTS + 8 * top.LAST_HEATHEN, 0)
            data[name + top.FACTION] = 1
            self.assertFalse(top.dormant(bytes(data)), "a Heathen alive")
        finally:
            top.ln._entries = entries

    def test_the_spare_records_count_every_loaded_record(self):
        class Checker:
            @staticmethod
            def villager_offsets(game, data, hints):
                return list(range(120))
        load = top.tools.load_checker
        top.tools.load_checker = lambda: Checker
        try:
            self.assertEqual(top.spare(b"", 150, 20), 10)
            self.assertEqual(top.spare(b"", 256, 20), 116)
            self.assertEqual(top.spare(b"", 130, 20), 0)
        finally:
            top.tools.load_checker = load

    @unittest.skipUnless(STOCK_EXE.is_file(), "the stock executable is not present (inputs/)")
    def test_the_slot_count_is_read_from_the_executable_as_the_companions_read_it(self):
        self.assertEqual(top.slot_count(STOCK_EXE), 150)
        with tempfile.TemporaryDirectory() as work:
            self.assertEqual(top.slot_count(Path(work) / "missing.exe"), 150)
            pe = bytearray(STOCK_EXE.read_bytes())
            import pefile
            info = pefile.PE(data=bytes(pe), fast_load=True)
            manager, slots = info.get_offset_from_rva(0x94051), info.get_offset_from_rva(0x1F1E6)
            struct.pack_into("<I", pe, manager, 0x800000)
            struct.pack_into("<I", pe, slots, 256)
            fake = Path(work) / "pop256.exe"
            fake.write_bytes(bytes(pe))
            self.assertEqual(top.slot_count(fake), 256)
            struct.pack_into("<I", pe, slots, 150)
            fake.write_bytes(bytes(pe))
            self.assertEqual(top.slot_count(fake), 150, "both immediates must say 256")

    def test_the_companion_reads_it_once_and_never_before_the_last_heathen_with_none_alive(self):
        text = TRIBE_INC.read_text(encoding="utf-8")
        body = text[text.index("static void keep_topup(void)"):]
        body = body[:body.index("\n}\n")]
        self.assertLess(body.index("DeleteFileA"), body.index("arrive_group"), "deleted before any arrival")
        self.assertIn("!puzzle_done(LAST_HEATHEN) && living_heathens() <= 0", body)
        self.assertIn("g_tribe_max <= 0", body)

    def test_the_gui_offers_it_unticked(self):
        gui = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        self.assertIn("top_up_var = tk.BooleanVar(value=False)", gui)


class SameAgingRate(unittest.TestCase):
    def test_the_age_speed_splice_is_before_the_heathen_test(self):
        # the age credit 0x46FE90: the seconds at 0x46FFA3 (Age and Nursing Timer Speed's splice), the Heathen
        # test at 0x470077 -- one amount, computed before the test, for believers and Heathens alike
        self.assertLess(0x46FFA3, 0x470077)
        aging = (ROOT / "native" / "vvfp_heathen_aging" / "vvfp_heathen_aging.c").read_text(encoding="utf-8")
        self.assertIn("0x470077", aging)


class SoundsAndParticles(unittest.TestCase):
    def _look(self, name: str) -> str:
        text = LIFE_C.read_text(encoding="utf-8")
        start = text.index(f"static {'int' if name == 'look_statue' else 'void'} {name}(")
        return text[start:text.index("\n}\n", start)]

    def test_the_lab_has_the_believers_sounds_and_sparkles(self):
        lab = self._look("look_lab")
        for call in ("sound(record, 1, 1.0f)", "sound(record, 0x69, 0.5f)", "effect(record, 7, -10, -20)",
                     "effect(record, 5, -40, -20)", "effect(record, 7, -30, -30)"):
            self.assertIn(call, lab)

    def test_the_water_and_meal_looks_use_the_believers_steps(self):
        self.assertIn("swim(record, rnd(10) + 15, rnd(100) < 10)", self._look("look_swim"))
        self.assertIn("sound_end(record)", self._look("look_meal"))
        self.assertRegex(self._look("look_leisure"), r"animate\(record, 0x59\)")

    def test_sounds_go_through_the_games_own_step(self):
        text = LIFE_C.read_text(encoding="utf-8")
        self.assertIn("#define G_ANIM 0x475160u", text)
        self.assertIn("#define G_EFFECT 0x474F50u", text)
        self.assertFalse(re.search(r"PlaySound|waveOut|DirectSound", text), "no sound of our own")

    def test_the_shipped_dll_is_the_built_one(self):
        dll = ROOT / "assets" / "heathen_life" / "VVFP Heathen Life.dll"
        record = (ROOT / "data" / "vv5_heathen_tribe_evolution_feature.json").read_text(encoding="utf-8")
        self.assertIn(hashlib.sha256(dll.read_bytes()).hexdigest().upper(), record.upper())


if __name__ == "__main__":
    unittest.main()
