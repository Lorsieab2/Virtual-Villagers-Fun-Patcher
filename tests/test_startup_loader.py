"""Every patcher companion is loaded and armed when the game opens.

The owner: "All patcher add-ons must start as soon as the game is opened, as
early as possible" -- for every game, build, population mode and patch
combination.  The games catch up the time that passed while they were closed
when a village loads (and after a Time Warp), and most births, deaths,
burials, disappearances and island events happen in that batch; a companion
armed later than that never saw them live.  Measured before this change: The
Secret City installed Cause of Death and Story / Cheat Upgrades only when a
villager was first drawn or the Origins menu opened -- after the catch-up --
and every other game installed its runtime companions from the first frame,
the village constructor or the slot load: before the catch-up, but not at
game open.

Now every published build that ships a companion DLL also ships
"VVFP Startup.dll" and an appended `.vvfpst` section whose stub replaces the
C runtime's `call WinMain` (src/vv_fun_patcher.py, _apply_startup_loader).

Every test here EMULATES the executable the patcher publishes (render plus
the published-build finalizers) from that very call to the first instruction
of WinMain, with the shipped companion DLLs mapped from their own files as
the stub and the companions load them (tests/startup_emulation.py).  Nothing
of the game has run at that point, so whatever is armed when WinMain is
entered is armed before the title screen, the slot menu, every load and the
load-time catch-up, which only WinMain's own loop ever reaches.

Pinned, for every game x population mode x selection (each public patch
that ships a DLL, alone with its prerequisites; every public patch; every
public patch with 256 Villagers (Experimental)):

* WinMain is entered with the C runtime's stack, arguments and registers;
* every shipped DLL is loaded, each by its full path in the game folder --
  but a DLL another companion loads only when it needs it
  (vfp.STARTUP_LOADER_ON_DEMAND), which is in the folder and never started;
* every runtime detour each selected row declares (`runtime_detours`) is
  written before WinMain -- and, the mutation, none is when the loader is
  left out (the old late install points);
* nothing of the game's own writable data is read or written and no game
  routine runs; every byte a companion writes was read (verified) first;
* a missing companion never stops the others or the game;
* the Origins companion's quit hook (native/shared/crosscheck_bridge.h) is
  in place too, in every build that ships it -- and nowhere else -- and its
  stub, run inside the shipped DLL as the game's shutdown reaches it, hands
  the game back every register, the stack and the flags its next jump
  reads, having run the five instructions it displaced.
"""
from __future__ import annotations

import re
import struct
import sys
import unittest
from functools import lru_cache
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_fun_patcher as vfp  # noqa: E402
from startup_emulation import StartupMachine  # noqa: E402

STOCK_DIR = ROOT / "research" / "stock-executables"
GAMES = ("vv1", "vv2", "vv3", "vv4", "vv5")
MODES = ("stock", "collection_progression", "immediate_fixed")
POPULATION_256 = {"vv3_population_256", "vv4_population_256", "vv5_population_256"}


# The quit hook's site in each game's application shutdown, the bytes it
# displaces, and the save manager's current-slot field (crosscheck_bridge.h
# VVFP_XC_QUIT / VVFP_XC_SLOT_FIELD; tests/test_repair_at_quit.py proves them
# from the stock executables).
# The age compares "VVFP Head Look.dll" splices when the game's Origins row ships it (tests/test_head_look.py).
HEAD_LOOK_SITES = {
    "vv5": (0x4722A2, 0x466DC1, 0x466FE6),
    "vv4": (0x467E89, 0x45F6C4, 0x45F8B6),
    "vv3": (0x46086D, 0x4608AE, 0x456A15, 0x456DCB),
    "vv2": (0x445694, 0x445A77, 0x4469BA, 0x4481D9, 0x448210, 0x4482DC, 0x448390, 0x448481, 0x44851C, 0x44868A,
            0x44872B, 0x44887E, 0x448969, 0x448A23, 0x448AD1, 0x448BF4, 0x448CFA, 0x448DB4, 0x448F1C, 0x448FC6,
            # the village's age loads before `cmp ecx, ebx` (v1.35.86: every pose follows the look)
            0x446B22, 0x446BCC, 0x446C8F, 0x446D00, 0x44702E, 0x447181, 0x447213, 0x4472CB, 0x447370,
            0x44759D, 0x447635, 0x4476EC, 0x44777A),
}
QUIT_SITES = {
    "vv1": (0x41B25B, "8B4E0C85C9", 0xABE4),
    "vv2": (0x423C5B, "8B4E0C85C9", 0x30378),
    "vv3": (0x427331, "8B4E083BCF", 0x12F24),
    "vv4": (0x41E4F1, "8B4E083BCF", 0x17114),
    "vv5": (0x4239A1, "8B4E083BCF", 0x17D80),
}


@lru_cache(maxsize=None)
def build_of(game: str):
    return next(b for b in vfp.load_builds() if b.id == game)


def stock_path(game: str) -> Path:
    return STOCK_DIR / build_of(game).input_name


STOCK_PRESENT = all(stock_path(g).is_file() for g in GAMES)
STOCK_ABSENT = "the stock executables are not in this checkout (research/stock-executables)"


@lru_cache(maxsize=None)
def catalog() -> dict:
    return {p.id: p for p in vfp.load_fun_patches()}


def public_ids(game: str) -> list[str]:
    out = []
    for p in vfp.load_fun_patches():
        r = p.raw
        if p.game_id == game and not r.get("catalog_hidden") and r.get("catalog_enabled", True) \
                and r.get("enabled", True) and p.id not in vfp.ALTERNATIVE_FUN_PATCH_IDS:
            out.append(p.id)
    return out


def closure(feature_id: str, into: list[str] | None = None, seen: set | None = None) -> list[str]:
    """`feature_id` and everything it requires, prerequisites first -- and the
    rows it needs on to do anything (Island Events installs nothing without
    the log writer Write Births and Conceptions Log ships; its description
    says so in bold, and OnlyWhatItNeedsOn below checks it stays quiet)."""
    into = [] if into is None else into
    seen = set() if seen is None else seen
    if feature_id in seen:                 # two rows may each need the other on
        return into
    seen.add(feature_id)
    raw = catalog()[feature_id].raw
    needs = [n["id"] for n in raw.get("needs_on") or [] if n["id"] in catalog()]
    for dependency in list(raw.get("dependencies") or []) + needs:
        closure(dependency, into, seen)
    if feature_id not in into:
        into.append(feature_id)
    return into


def ships_dll(feature_id: str) -> bool:
    return any(str(item.get("destination", "")).lower().endswith(".dll")
               for item in catalog()[feature_id].raw.get("companion_files", []))


def selections(game: str) -> dict[str, list[str]]:
    """Every selection that changes which companions are installed: each
    public DLL row alone (with its prerequisites), everything, and
    everything with 256 Villagers (Experimental)."""
    ids = public_ids(game)
    out = {f"only {i}": closure(i) for i in ids if ships_dll(i)}
    out["every public patch"] = [i for i in ids if i not in POPULATION_256]
    if any(i in POPULATION_256 for i in ids):
        out["every public patch + 256"] = ids
    return out


# The window's numbers every build here is published with: each 0.1x-10x slider moved off 1x (at 1x its third-word
# companion installs nothing, native/shared/slider_scale.h) and Hungrier Villagers at a multiplier whose 2 x N is not
# whole food, which only "VVFP Meal Scale.dll" carries (vfp.meal_in_bytes).
SLIDERS_MOVED_TO = 2
# Adjustable Max Divine Energy's number in these builds: moved off the normal game's 1,000, so its companion writes its
# sites (at 1,000 without "Max Divine Energy Continues to Increase" it writes none).
MAX_DIVINE_ENERGY_MOVED_TO = 5000
MEAL_MULTIPLIER = 0.3


@lru_cache(maxsize=None)
def published(game: str, mode: str, selection: tuple[str, ...], loader: bool = True):
    """The executable as the patcher publishes it, and the files beside it.
    loader=False: everything but the startup loader -- the old builds."""
    build = build_of(game)
    data, applied = vfp.render_patched_bytes(stock_path(game), build, mode, list(selection))
    features = vfp._attach_automatic_companions(game, vfp._selected_fun_patches(build, list(selection)))
    if loader:
        vfp._finalize_published_bytes(data, build, features, applied, meal_multiplier=MEAL_MULTIPLIER)
    elif game not in vfp.NAME_CRASH_IMMUNITY_EXEMPT_BUILD_IDS:
        vfp._require_name_crash_immunity(data, build.input_name, applied)
    shipped = {}
    for feature in features:
        for item in feature.raw.get("companion_files", []):
            if str(item["destination"]).lower().endswith(".dll"):
                if not loader and item["destination"] == vfp.STARTUP_LOADER_DLL:
                    continue
                shipped[item["destination"]] = ROOT / item["source"]
    return bytes(data), shipped, tuple(f.id for f in features)


@lru_cache(maxsize=None)
def folder_files(game: str, selection: tuple[str, ...]) -> dict[str, bytes]:
    """The files other than DLLs the patcher puts in the game folder when it publishes this selection: the
    companions' other files (pictures in Images), and what the patcher writes beside them -- the third word in
    "VVFP More Companions.txt", each slider's number, Hungrier Villagers' and Village Solidarity's ... -- by its own
    writers, with the sliders at SLIDERS_MOVED_TO and meals at MEAL_MULTIPLIER: path in the game folder -> bytes."""
    import tempfile
    features = vfp._attach_automatic_companions(game, vfp._selected_fun_patches(build_of(game), list(selection)))
    out_files = {}
    for feature in features:
        for item in feature.raw.get("companion_files", []):
            if not str(item["destination"]).lower().endswith(".dll") and (ROOT / item["source"]).is_file():
                out_files[str(vfp._safe_companion_destination(item["destination"]))] = (ROOT / item["source"]).read_bytes()
    saved = {slider.key: vfp.runtime_slider_multiplier(slider.key) for slider in vfp.RUNTIME_SLIDERS}
    saved_max_energy = vfp.max_divine_energy()
    try:
        for slider in vfp.RUNTIME_SLIDERS:
            vfp.set_runtime_slider_multiplier(slider.key, SLIDERS_MOVED_TO)
        vfp.set_max_divine_energy(MAX_DIVINE_ENERGY_MOVED_TO)
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            vfp._write_unicode_font_choice(out, features)
            vfp._write_louder_flutes_choice(out, features)
            vfp._write_island_frequency_choice(out, features)
            vfp._write_runtime_slider_choices(out, features)
            vfp._write_max_divine_energy_choice(out, features)
            vfp._write_village_solidarity_choice(out, features)
            vfp._write_meal_scale_choice(out, features, MEAL_MULTIPLIER)
            vfp._write_more_companions_choice(out, features)
            # The installed patches' list the patcher writes at every patch ("Virtual Villagers Fun Patcher
            # Files\VVFP Installed Patches.txt"): Story / Cheat Upgrades arms the New Believers stock-event sites of
            # "Heathens can be selected in Island Events..." only when the row is on it (story_heathen_stock.inc
            # hv_stock_install), as the real game does.
            vfp._write_installed_patches(out, build_of(game), features, ())
            out_files.update({str(p.relative_to(out)): p.read_bytes() for p in out.rglob("*") if p.is_file()})
            return out_files
    finally:
        for key, value in saved.items():
            vfp.set_runtime_slider_multiplier(key, value)
        vfp.set_max_divine_energy(saved_max_energy)


def started(shipped) -> set[str]:
    """The shipped DLLs the loader starts from the companion bits: all but those another companion
    loads by itself when it needs them (vfp.STARTUP_LOADER_ON_DEMAND), and the save root companion,
    which has no bit: VVFP Startup.dll starts it only when its choice file is beside it
    (native/vvfp_startup/vvfp_startup.c, SAVE_FOLDER_CHOICE; see save_folder_started)."""
    return {n for n in shipped if n not in vfp.STARTUP_LOADER_ON_DEMAND and n != vfp.SAVE_FOLDER_DLL}


def save_folder_started(folder) -> bool:
    """Whether the loader starts "VVFP Save Folder.dll": shipped, with "VVFP Save Folder.txt" beside it
    (the player chose a folder, or Documents, for this copy).  A build is published without the file
    unless a folder was chosen for it (vfp.set_save_folder_choice), so by default it is not started."""
    names = {str(n).casefold() for n in folder}
    return (vfp.SAVE_FOLDER_DLL.casefold() in names
            and vfp.SAVE_FOLDER_CHOICE_FILE.casefold() in names)


# On-demand companions that their loader starts at game start, from its own VvfpStartup, so they are
# in the process by the time WinMain is entered: A New Home's Golden Child fix is loaded and started
# by VVFP Speed Change Timers.dll (native/vvfp_speed_timers/vvfp_speed_timers.c, start_vv1).
STARTED_BY_A_COMPANION = {"VVFP VV1 Golden Child Safe.dll": "VVFP Speed Change Timers.dll",
                          "VVFP Fullscreen Mouse.dll": "VVFP Window Restore.dll",
                          "VVFP Exact Pickups.dll": "VVFP Window Restore.dll",
                          "VVFP Healer Walks.dll": "VVFP Window Restore.dll"}


def loaded_at_winmain(shipped) -> set[str]:
    """The shipped DLLs in the process when WinMain is entered: those the loader starts, and those
    a started companion loads and starts itself at game start (never one whose loader is missing),
    and the save root companion when its choice file is there (save_folder_started).
    The third word's companions are started by VVFP More Companions.dll from the number the patcher
    writes into "VVFP More Companions.txt" at publish (folder_files): only when it is there."""
    third = {*vfp.STARTUP_LOADER_COMPANIONS_3, *vfp.STARTUP_LOADER_COMPANIONS_4}      # and the fourth, its second line
    first = started(shipped) - third
    if vfp.MORE_COMPANIONS_DLL in first:
        first |= started(shipped) & third
    return (first | {name for name, loader in STARTED_BY_A_COMPANION.items()
                     if name in shipped and loader in first}
            | ({vfp.SAVE_FOLDER_DLL} if save_folder_started(shipped) else set()))


# Declared sites in the game's writable data (StaticGameData): The Tree of Life's island-event table slot 19
# (Yellow Fruit Trees are No Longer Unlimited) and its sprite table's ten pier-hole rows (Pier Holes).
PIER_HOLE_ROWS = tuple(0x4C1248 + 0x30 * i for i in range(10))
STATIC_DECLARED_DATA = frozenset({("vv4", 0x4CCA74)} | {("vv4", va) for va in PIER_HOLE_ROWS})
# A New Home's and The Lost Children's string tables, [start, end): rows {id, text, ...} (VVFP Text Fixes.dll's
# GAMES: 0x275 rows of 0x14 bytes, 0x36C rows of 12), and the one instruction of the game that names them -- the
# lookup's `mov edx, table` (VV1 0x433880, VV2 0x4415A0), which only reads them.
STATIC_STRING_TABLES = {"vv1": (0x487208, 0x487208 + 0x275 * 0x14), "vv2": (0x496300, 0x496300 + 0x36C * 12)}
STRING_TABLE_READERS = {"vv1": {0x433891}, "vv2": {0x4415B1}}


# Rows whose companion arms its sites only when the player has chosen a language (VVFP Translations.dll
# reads Translation.txt at start and, without one, returns at once and writes nothing).
ARMED_ONLY_WITH_A_LANGUAGE = frozenset(f"vv{n}_translations" for n in range(1, 6))


def declared_detours(feature_ids) -> list[tuple[int, bytes, str]]:
    out = []
    features = set(feature_ids)
    for feature_id in feature_ids:
        # Story / Cheat Upgrades cost Tech Points keeps every Origins price:
        # with it the companion checks its price sites but writes none.
        charged = f"{feature_id}_cost_tech_points" in features
        for detour in catalog()[feature_id].raw.get("runtime_detours", []) or []:
            routine = detour.get("routine", "")
            if charged and routine.startswith(("the Origins price table", "an Origins charge",
                                                 "an Origins prompt that shows the price")):
                continue
            out.append((int(str(detour["va"]), 0), bytes.fromhex(detour["stock_bytes"]),
                        f"{feature_id} {routine[:60]}"))
    return out


def run(game: str, mode: str, selection, loader: bool = True, drop=(), swap=None):
    """swap: shipped file name -> another file loaded in its place (a companion's TEST build)."""
    exe, shipped, features = published(game, mode, tuple(selection), loader)
    shipped = {k: (swap or {}).get(k, v) for k, v in shipped.items() if k not in drop}
    machine = StartupMachine(exe, build_of(game).input_name, shipped,
                             game_files=folder_files(game, tuple(selection)))
    call_va, winmain = vfp.STARTUP_LOADER_WINMAIN_CALL[game]
    before = {va: machine.code(va, len(stock)) for va, stock, _ in declared_detours(features)}
    result = machine.run_to_winmain(call_va, winmain)
    return machine, result, features, before, shipped


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class StartupLoaderPlacement(unittest.TestCase):

    def test_the_call_sites_are_the_c_runtimes_call_of_winmain(self):
        # VV1-VV3 (MSVC 7.1 CRT): push nShowCmd; push lpCmdLine; push esi(0);
        # push esi(0); call edi (GetModuleHandleA(NULL)); push eax; call WinMain.
        # VV4-VV5 (MSVC 8 CRT): push ecx; push eax; push 0; push 0x400000; call.
        prefixes = {
            "vv1": "50FF759856 56FFD750", "vv2": "50FF759856 56FFD750", "vv3": "50FF759856 56FFD750",
            "vv4": "51506A006800004000", "vv5": "51506A006800004000",
        }
        for game in GAMES:
            with self.subTest(game=game):
                call_va, winmain = vfp.STARTUP_LOADER_WINMAIN_CALL[game]
                pe = pefile.PE(str(stock_path(game)), fast_load=True)
                data = stock_path(game).read_bytes()
                at = pe.get_offset_from_rva(call_va - 0x400000)
                self.assertEqual(data[at:at + 5], b"\xE8" + struct.pack("<i", winmain - (call_va + 5)))
                prefix = bytes.fromhex(prefixes[game].replace(" ", ""))
                self.assertEqual(data[at - len(prefix):at], prefix)
                # The only call of WinMain in the executable.
                calls = [m.start() for m in re.finditer(b"\xE8", data)
                         if m.start() + 5 <= len(data)
                         and struct.unpack_from("<i", data, m.start() + 1)[0]
                         == winmain - (0x400000 + pe.get_rva_from_offset(m.start()) + 5)]
                self.assertEqual(calls, [at])

    def test_a_build_without_a_companion_dll_is_left_alone(self):
        for game in GAMES:
            selection = [i for i in public_ids(game) if not ships_dll(i) and not catalog()[i].raw.get("dependencies")
                         and i not in POPULATION_256][:3]
            with self.subTest(game=game, selection=selection):
                features = vfp._attach_automatic_companions(game, vfp._selected_fun_patches(build_of(game), selection))
                if any(ships_dll(f.id) or f.raw.get("_start_over_reset_carrier") for f in features):
                    continue
                exe, shipped, _ = published(game, "collection_progression", tuple(selection))
                self.assertNotIn(b".vvfpst", [s.Name.rstrip(b"\0") for s in pefile.PE(data=exe, fast_load=True).sections])
                self.assertNotIn(vfp.STARTUP_LOADER_DLL, shipped)

    def test_the_stub_is_the_template_at_its_own_address(self):
        for game in GAMES:
            with self.subTest(game=game):
                exe, shipped, _ = published(game, "collection_progression",
                                            tuple(i for i in public_ids(game) if i not in POPULATION_256))
                self.assertIn(vfp.STARTUP_LOADER_DLL, shipped)
                # Shipped with every loader build, started by its choice file, not by a bit.
                self.assertIn(vfp.SAVE_FOLDER_DLL, shipped)
                pe = pefile.PE(data=exe)
                section = pe.sections[-1]
                self.assertEqual(section.Name.rstrip(b"\0"), vfp.STARTUP_LOADER_SECTION)
                self.assertEqual(section.Characteristics, 0x60000020)          # R-X, never writable
                self.assertEqual(pe.OPTIONAL_HEADER.CheckSum, pe.generate_checksum())
                va = 0x400000 + section.VirtualAddress
                call_va, winmain = vfp.STARTUP_LOADER_WINMAIN_CALL[game]
                slots = {i.name: i.address for e in pe.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name}
                features = vfp._attach_automatic_companions(game, vfp._selected_fun_patches(
                    build_of(game), [i for i in public_ids(game) if i not in POPULATION_256]))
                mask = vfp._startup_loader_mask(game, features)
                mask_2 = vfp._startup_loader_mask_2(features)
                mask_3 = vfp._startup_loader_mask_3(features)
                mask_4 = vfp._startup_loader_mask_4(features)
                # all but the loader, in the four words; bit 30 is the tech-point setting, not a companion
                self.assertEqual(bin(mask & ~vfp.STARTUP_LOADER_STORY_CHARGES).count("1") + bin(mask_2).count("1")
                                 + bin(mask_3).count("1") + bin(mask_4).count("1"), len(started(shipped)) - 1)
                # Check logs automatically is on by default: bit 31 rides with the companion bits.
                block = vfp._startup_loader_block(va, int(game[2]), mask | vfp.STARTUP_LOADER_CHECK_LOGS,
                                                  slots[b"GetModuleHandleA"], slots[b"GetProcAddress"],
                                                  winmain, mask_2)
                self.assertEqual(pe.get_data(section.VirtualAddress, len(block)), block)
                code_offset = vfp._startup_loader_layout(mask_2 != 0)[1]
                self.assertEqual(pe.get_data(call_va - 0x400000, 5),
                                 b"\xE8" + struct.pack("<i", va + code_offset - (call_va + 5)))

    def test_the_save_folder_companion_has_no_bit_and_its_choice_file_starts_it(self):
        # The owner's "Full coverage" decision (docs/wip/custom-save-folder-plan.md): the choice file drives the
        # save root companion.  It has no companion bit in any word; the loader starts it, before every other
        # companion, only when "VVFP Save Folder.txt" is beside it.
        for words in (vfp.STARTUP_LOADER_COMPANIONS, vfp.STARTUP_LOADER_COMPANIONS_2,
                      vfp.STARTUP_LOADER_COMPANIONS_3, vfp.STARTUP_LOADER_COMPANIONS_4):
            self.assertNotIn(vfp.SAVE_FOLDER_DLL, words)
        loader = (ROOT / "native" / "vvfp_startup" / "vvfp_startup.c").read_text(encoding="utf-8")
        self.assertIn(f'SAVE_FOLDER[] = "{vfp.SAVE_FOLDER_DLL}"', loader)
        self.assertIn(f'SAVE_FOLDER_CHOICE[] = "{vfp.SAVE_FOLDER_CHOICE_FILE}"', loader)
        self.assertIn("if (vvfp_patcher_file_exists(SAVE_FOLDER_CHOICE)) {", loader)
        shipped = {vfp.SAVE_FOLDER_DLL: "", "VVFP Startup.dll": ""}
        self.assertNotIn(vfp.SAVE_FOLDER_DLL, started(shipped))
        self.assertNotIn(vfp.SAVE_FOLDER_DLL, loaded_at_winmain(shipped))
        self.assertIn(vfp.SAVE_FOLDER_DLL, loaded_at_winmain(dict(shipped, **{vfp.SAVE_FOLDER_CHOICE_FILE: ""})))

    def test_the_check_logs_setting_is_bit_31_and_on_by_default(self):
        self.assertEqual(vfp.STARTUP_LOADER_CHECK_LOGS, 0x80000000)
        header = (ROOT / "native" / "shared" / "startup_companions.h").read_text(encoding="utf-8")
        self.assertIn("#define VVFP_STARTUP_CHECK_LOGS 0x80000000u", header)
        selection = tuple(i for i in public_ids("vv2") if i not in POPULATION_256)
        build = build_of("vv2")
        features = vfp._attach_automatic_companions("vv2", vfp._selected_fun_patches(build, list(selection)))
        mask = vfp._startup_loader_mask("vv2", features)
        mask_2 = vfp._startup_loader_mask_2(features)   # Fix Vanilla Bugs' VVFP Appearance Rolls.dll
        self.assertEqual(mask & vfp.STARTUP_LOADER_CHECK_LOGS, 0)
        for setting in (False, True):
            with self.subTest(check_logs=setting):
                data, applied = vfp.render_patched_bytes(stock_path("vv2"), build, "collection_progression",
                                                         list(selection))
                vfp._finalize_published_bytes(data, build, features, applied, check_logs_automatically=setting)
                pe = pefile.PE(data=bytes(data))
                section = pe.sections[-1]
                va = 0x400000 + section.VirtualAddress
                slots = {i.name: i.address for e in pe.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name}
                block = vfp._startup_loader_block(
                    va, 2, mask | (vfp.STARTUP_LOADER_CHECK_LOGS if setting else 0),
                    slots[b"GetModuleHandleA"], slots[b"GetProcAddress"],
                    vfp.STARTUP_LOADER_WINMAIN_CALL["vv2"][1], mask_2)
                self.assertEqual(pe.get_data(section.VirtualAddress, len(block)), block)
                pushed = b"\x68" + struct.pack("<I", mask | (vfp.STARTUP_LOADER_CHECK_LOGS if setting else 0))
                self.assertIn(pushed, block)
                record = next(r for r in applied if r.get("owner") == "automatic:startup_loader" and r.get("virtual_address"))
                self.assertTrue(record["purpose"].endswith(
                    "; Check logs automatically: " + ("on" if setting else "off")))
        # Not asked either way: a published build carries bit 31 (on by default).
        data, applied = vfp.render_patched_bytes(stock_path("vv2"), build, "collection_progression",
                                                 list(selection))
        vfp._finalize_published_bytes(data, build, features, applied)
        self.assertIn(b"\x68" + struct.pack("<I", mask | vfp.STARTUP_LOADER_CHECK_LOGS), bytes(data))
        # The public entry points carry it, on unless turned off.
        import inspect
        for function in (vfp.dry_run, vfp.dry_run_all, vfp.apply_patch, vfp.apply_all,
                         vfp._finalize_published_bytes, vfp._apply_startup_loader):
            parameter = inspect.signature(function).parameters["check_logs_automatically"]
            self.assertIs(parameter.default, True)
        for function in (vfp.dry_run, vfp.dry_run_all, vfp.apply_patch, vfp.apply_all):
            parameter = inspect.signature(function).parameters["check_logs_automatically"]
            self.assertEqual(parameter.kind, inspect.Parameter.KEYWORD_ONLY)
        parser = vfp._parser()
        for command in ("dry-run", "apply", "dry-run-all", "apply-all"):
            base = ([command, "x.exe"] if command in ("dry-run", "apply")
                    else [command] + [arg for game in GAMES for arg in (f"--{game}", "x")])
            args = parser.parse_args(base)
            self.assertIs(args.check_logs_automatically, True)
            args = parser.parse_args(base + ["--check-logs-automatically"])
            self.assertIs(args.check_logs_automatically, True)
            args = parser.parse_args(base + ["--no-check-logs-automatically"])
            self.assertIs(args.check_logs_automatically, False)

    def test_every_companion_dll_is_one_the_loader_knows(self):
        source = (ROOT / "native" / "vvfp_startup" / "vvfp_startup.c").read_text(encoding="utf-8")
        source += (ROOT / "native" / "shared" / "startup_companions.h").read_text(encoding="utf-8")
        source += (ROOT / "native" / "shared" / "startup_companions_2.h").read_text(encoding="utf-8")
        source += (ROOT / "native" / "shared" / "startup_companions_3.h").read_text(encoding="utf-8")
        source += (ROOT / "native" / "shared" / "startup_companions_4.h").read_text(encoding="utf-8")
        named = set(re.findall(r'"(VVFP [^"]+\.dll)"', source))
        shipped = {str(item["destination"]) for p in vfp.load_fun_patches()
                   for item in p.raw.get("companion_files", [])
                   if str(item.get("destination", "")).lower().endswith(".dll")}
        on_demand = set(vfp.STARTUP_LOADER_ON_DEMAND)
        self.assertEqual(shipped - named - on_demand, set())
        # An on-demand DLL is never a startup companion, and every row that
        # ships one ships the companion that loads it.
        self.assertEqual(on_demand & set(vfp.STARTUP_LOADER_COMPANIONS), set())
        loaders = {"VVFP Number Names.dll": {"VVFP Parentage Export.dll", "VVFP VV1 Parentage.dll"},
                   "VVFP VV1 Golden Child Safe.dll": {"VVFP Speed Change Timers.dll"},
                   "VVFP Fullscreen Mouse.dll": {"VVFP Window Restore.dll"},
                   "VVFP Exact Pickups.dll": {"VVFP Window Restore.dll"},
                   "VVFP Healer Walks.dll": {"VVFP Window Restore.dll"}}
        self.assertEqual(set(loaders), on_demand)
        for p in vfp.load_fun_patches():
            dlls = {str(item["destination"]) for item in p.raw.get("companion_files", [])}
            for name in dlls & on_demand:
                with self.subTest(row=p.id, dll=name):
                    self.assertTrue(dlls & loaders[name], f"{p.id} ships {name} without its loader")

    def test_the_loader_and_the_patcher_number_the_companions_alike(self):
        header = (ROOT / "native" / "shared" / "startup_companions.h").read_text(encoding="utf-8")
        body = header[header.index("VVFP_STARTUP_COMPANIONS[] = {"):]
        body = body[:body.index("};")]
        self.assertEqual(tuple(re.findall(r'"([^"]+)"', body)), vfp.STARTUP_LOADER_COMPANIONS)
        source = (ROOT / "native" / "vvfp_startup" / "vvfp_startup.c").read_text(encoding="utf-8")
        origins = source[source.index("ORIGINS[VVFP_STARTUP_GAMES + 1] = {"):]
        origins = re.findall(r'"([^"]+)"', origins[:origins.index("};")])
        self.assertEqual(origins, [vfp.STARTUP_LOADER_ORIGINS[g] for g in GAMES])
        self.assertLess(len(vfp.STARTUP_LOADER_COMPANIONS), 31)   # bits 1-30; bit 31 is the setting
        # The second word (the first is full): its own list, in the same order, bits 0-31.
        header_2 = (ROOT / "native" / "shared" / "startup_companions_2.h").read_text(encoding="utf-8")
        body_2 = header_2[header_2.index("VVFP_STARTUP_COMPANIONS_2[] = {"):]
        body_2 = body_2[:body_2.index("};")]
        self.assertEqual(tuple(re.findall(r'"([^"]+)"', body_2)), vfp.STARTUP_LOADER_COMPANIONS_2)
        self.assertLessEqual(len(vfp.STARTUP_LOADER_COMPANIONS_2), 32)
        self.assertEqual(set(vfp.STARTUP_LOADER_COMPANIONS) & set(vfp.STARTUP_LOADER_COMPANIONS_2), set())
        self.assertIn("#include \"../shared/startup_companions_2.h\"", source)
        self.assertIn(b"VvfpStartupEx", vfp._pe_export_names((ROOT / "assets" / "startup" / "VVFP Startup.dll")
                                                              .read_bytes()))

    def test_the_second_word_changes_the_stub_only_when_it_is_used(self):
        """Without a second-word companion the stub is byte for byte the one before the second word (it
        calls VvfpStartup(game, shipped)); with one it calls VvfpStartupEx(game, shipped, shipped2)."""
        game = "vv1"
        call_va, winmain = vfp.STARTUP_LOADER_WINMAIN_CALL[game]
        # (Last Names brings Origins, which ships VVFP Head Look.dll: bit 3 of the second word.)
        for selection, word_2, companion in (
                (tuple(closure("vv1_storytelling")), 0, None),
                (tuple(closure("vv1_genetics")), 1 << 0, "VVFP VV1 Genetics.dll"),
                (tuple(closure("vv1_last_names")), 1 << 3, "VVFP Head Look.dll")):
            with self.subTest(selection=selection):
                exe, shipped, ids = published(game, "collection_progression", selection)
                pe = pefile.PE(data=exe)
                section = pe.sections[-1]
                body = pe.get_data(section.VirtualAddress, section.Misc_VirtualSize)
                features = vfp._attach_automatic_companions(game, vfp._selected_fun_patches(build_of(game),
                                                                                             list(selection)))
                self.assertEqual(vfp._startup_loader_mask_2(features), word_2)
                code_offset = vfp._startup_loader_layout(bool(word_2))[1]
                self.assertEqual(code_offset == vfp.STARTUP_LOADER_CODE_OFFSET, not word_2)
                self.assertEqual(b"VvfpStartupEx\0" in body, bool(word_2))
                if word_2:
                    self.assertIn(b"\x68" + struct.pack("<I", word_2), body[code_offset:])
                    self.assertIn(companion, shipped)
                va = 0x400000 + section.VirtualAddress
                self.assertEqual(pe.get_data(call_va - 0x400000, 5),
                                 b"\xE8" + struct.pack("<i", va + code_offset - (call_va + 5)))

    def test_genetics_is_started_from_the_second_word(self):
        machine, result, features, before, shipped = run("vv1", "collection_progression", closure("vv1_genetics"))
        self.assertEqual(result["return_address"], vfp.STARTUP_LOADER_WINMAIN_CALL["vv1"][0] + 5)
        self.assertIn("vvfp vv1 genetics.dll", {m.name.lower() for m in machine.modules.values()})
        self.assertEqual(machine.code(0x43C647, 1), b"\xE9", "the head store is hooked when WinMain is entered")

    def test_every_origins_companion_exports_vvfpstartup(self):
        for game in GAMES:
            item = next(i for i in catalog()[f"{game}_enable_origins_exclusive_features"].raw.get(
                "companion_files", []) if i["destination"].endswith(".dll") and "Origins" in i["destination"]) \
                if game != "vv5" else None
            path = ROOT / item["source"] if item else ROOT / "data" / "candidates" / "VVFP VV5 Task9 Origins Icons.dll"
            with self.subTest(game=game):
                self.assertIn(b"VvfpStartup", vfp._pe_export_names(path.read_bytes()))
        self.assertIn(b"VvfpStartup", vfp._pe_export_names((ROOT / "assets" / "startup" / "VVFP Startup.dll").read_bytes()))


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class EveryCompanionArmsBeforeWinMain(unittest.TestCase):

    def check(self, game, mode, name, selection):
        machine, result, features, before, shipped = run(game, mode, selection)
        self.assertEqual(result["esp_at_winmain"], result["esp_before_call"] - 4)
        self.assertEqual(result["return_address"], vfp.STARTUP_LOADER_WINMAIN_CALL[game][0] + 5)
        self.assertEqual(result["arguments"], result["expected_arguments"])
        self.assertEqual(result["registers_at_winmain"], result["registers_before"])
        loads = [c for c in machine.calls if c[0].startswith("LoadLibrary")]
        self.assertTrue(all(full for _, _, full in loads), f"a load not by its full path: {loads}")
        # Every load is wide, by its full path in the patcher's folder; the
        # ANSI API (which turns characters outside the code page into '?')
        # is never used to find a companion.
        self.assertEqual([c for c in loads if c[0] != "LoadLibraryExW"], [])
        self.assertTrue(machine.load_flags)
        self.assertEqual(set(machine.load_flags), {(0, 8)})     # no file handle; altered search path
        self.assertNotIn("GetModuleFileNameA", [c[0] for c in machine.calls])
        self.assertEqual({m.name.lower() for m in machine.modules.values()},
                         {n.lower() for n in loaded_at_winmain(shipped)})
        armed = 0
        for va, stock, what in declared_detours(features):
            if what.split(" ", 1)[0] in ARMED_ONLY_WITH_A_LANGUAGE:
                # Translations write nothing until a language is chosen (no Translation.txt here): its
                # sites must still be the game's own bytes when WinMain is entered.
                self.assertEqual(machine.code(va, len(stock)), stock,
                                 f"{what}: 0x{va:X} written with no language chosen")
                continue
            if before[va] != stock:
                # Another selected row owns these bytes in the executable and
                # the companion composes with them (e.g. A New Home's 400-food
                # gate under Builder Action Fixes): its own text says how.
                continue
            armed += 1
            self.assertNotEqual(machine.code(va, len(stock)), stock,
                                f"{what}: 0x{va:X} not armed when WinMain is entered")
        if any(what.split(" ", 1)[0] not in ARMED_ONLY_WITH_A_LANGUAGE for _, _, what in declared_detours(features)):
            self.assertGreater(armed, 0)
        audit = machine.audit(stock_path(game).read_bytes(), vfp.STARTUP_LOADER_WINMAIN_CALL[game][1])
        call_va = vfp.STARTUP_LOADER_WINMAIN_CALL[game][0]
        audit["game_code_run"] = [a for a in audit["game_code_run"] if a[1] != f"{call_va:#x}"]
        # A selected row's own declared site in the game's writable data that holds the same bytes from the file
        # until the game reads it (StaticGameData proves each one) is verified and written like any code site
        # (unverified_writes still catches a write nothing read first): The Tree of Life's island-event table
        # slot 19 (0x4CCA74), empty in the stock game, which Yellow Fruit Trees are No Longer Unlimited fills with
        # its event object, and its sprite table's ten pier-hole rows (Fix Vanilla Bugs' Pier Holes).
        declared_data = {va + i for va, stock, _ in declared_detours(features) for i in range(len(stock))
                         if (game, va) in STATIC_DECLARED_DATA}
        # A New Home's and The Lost Children's string tables (STATIC_STRING_TABLES): VVFP Text Fixes.dll reads
        # their rows and points a row at its fixed text; StaticGameData proves the game never writes them.
        # Every other access to the game's data stays forbidden.
        lo, hi = STATIC_STRING_TABLES.get(game, (0, 0))
        audit["game_data"] = [a for a in audit["game_data"] if int(a[1], 16) not in declared_data
                              and not (lo <= int(a[1], 16) < hi and a[3] == "VVFP Text Fixes.dll")]
        for key in ("game_data", "game_code_run", "unverified_writes", "writable_data"):
            self.assertEqual(audit[key], [], f"{key}: {audit[key][:5]}")
        # The quit hook: in place with the Origins companion, never without.
        site, stock, slot_field = QUIT_SITES[game]
        if vfp.STARTUP_LOADER_ORIGINS[game] not in shipped:
            self.assertEqual(machine.code(site, 5), bytes.fromhex(stock), "no Origins companion: no quit hook")
            return
        self.assertEqual(machine.code(site, 1), b"\xE9", "the quit hook is in place when WinMain is entered")
        quit_run = machine.run_quit_hook(site, slot_field, 3)
        self.assertEqual(quit_run["eip"], site + 5)
        self.assertEqual(quit_run["esp_after"], quit_run["esp_before"])
        expected = dict(quit_run["registers_before"])
        from unicorn.x86_const import UC_X86_REG_ECX
        expected[UC_X86_REG_ECX] = 0x0BAD000C if game in ("vv1", "vv2") else 0x0BAD0008
        self.assertEqual(quit_run["registers_after"], expected)
        self.assertEqual(quit_run["zf"], 0, "the flags are the displaced test's / compare's own")

    def test_every_build_and_selection(self):
        for game in GAMES:
            for mode in MODES:
                for name, selection in selections(game).items():
                    with self.subTest(game=game, mode=mode, selection=name):
                        self.check(game, mode, name, selection)


def code_naming(exe: Path, lo: int, hi: int) -> list[tuple[int, str, str]]:
    """Every instruction of the executable's code that names an address in [lo, hi) as a 32-bit operand (an
    immediate or a displacement): (address, mnemonic, operands)."""
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    pe = pefile.PE(str(exe))
    image = pe.get_memory_mapped_image(ImageBase=0x400000)
    out = []
    for s in pe.sections:
        if not s.Characteristics & 0x20000000:
            continue
        code = image[s.VirtualAddress:s.VirtualAddress + s.Misc_VirtualSize]
        for k in range(len(code) - 3):
            value = struct.unpack_from("<I", code, k)[0]
            if not lo <= value < hi:
                continue
            for back in range(1, 8):
                ins = next(md.disasm(code[k - back:k - back + 16], 0x400000 + s.VirtualAddress + k - back), None)
                if ins is not None and ins.size >= back + 4 and hex(value) in ins.op_str:
                    out.append((ins.address, ins.mnemonic, ins.op_str))
                    break
    return out


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class StaticGameData(unittest.TestCase):
    """The game data a companion reads before WinMain (EveryCompanionArmsBeforeWinMain allows only these) holds
    the bytes the loader maps from the file: the C runtime and the game write none of them before WinMain, so the
    install-time guard checks see what the game will see.

    * A New Home's and The Lost Children's string tables (VVFP Text Fixes.dll; VVFP Translations.dll with a
      language): initialised in the file, every row a text pointer into the image, and named by one instruction
      of the game -- the lookup's `mov reg, table`, which only reads it.  Nothing else of the game names them.
    * The Tree of Life's declared data sites: each holds its declared stock bytes in the file.  The pier-hole rows
      are entries of the sprite table 0x4C07C8, filled from the file and first written by the game's registry on a
      sprite's first use (after WinMain); island-event slot 19 (0x4CCA74) is the one slot the game's table set-up
      never writes (no instruction names it)."""

    def test_the_string_tables_are_only_read(self):
        for game, (lo, hi) in STATIC_STRING_TABLES.items():
            with self.subTest(game=game):
                pe = pefile.PE(str(stock_path(game)))
                image = pe.get_memory_mapped_image(ImageBase=0x400000)
                section = next(s for s in pe.sections
                               if s.VirtualAddress <= lo - 0x400000 < s.VirtualAddress + s.Misc_VirtualSize)
                self.assertTrue(section.Characteristics & 0x80000000)              # writable data
                self.assertLessEqual(hi - 0x400000, section.VirtualAddress + section.SizeOfRawData)   # from the file
                stride = (hi - lo) // {"vv1": 0x275, "vv2": 0x36C}[game]
                for row in range(lo, hi, stride):
                    text = struct.unpack_from("<I", image, row - 0x400000 + 4)[0]
                    self.assertTrue(0x400000 <= text < 0x400000 + len(image), f"row {row:#x}")
                    self.assertIn(b"\0", image[text - 0x400000:text - 0x400000 + 4096])
                naming = code_naming(stock_path(game), lo, hi)
                self.assertEqual({address for address, _, _ in naming}, STRING_TABLE_READERS[game], naming)
                for _, mnemonic, operands in naming:
                    self.assertEqual(mnemonic, "mov")
                    self.assertNotIn("[", operands)                                 # loads the address only

    def test_the_declared_data_sites_hold_the_files_bytes(self):
        pier_holes = sorted(int(str(d["va"]), 0) for f in catalog().values() if f.game_id == "vv4"
                            for d in f.raw.get("runtime_detours", []) or []
                            if str(d.get("installed_by", "")).startswith("VVFP VV4 Pier Holes.dll"))
        self.assertEqual(tuple(pier_holes), PIER_HOLE_ROWS)
        pe = pefile.PE(str(stock_path("vv4")))
        image = pe.get_memory_mapped_image(ImageBase=0x400000)
        declared = {int(str(d["va"]), 0): bytes.fromhex(d["stock_bytes"]) for f in catalog().values()
                    if f.game_id == "vv4" for d in f.raw.get("runtime_detours", []) or []}
        for game, va in sorted(STATIC_DECLARED_DATA):
            with self.subTest(va=hex(va)):
                stock = declared[va]
                self.assertEqual(image[va - 0x400000:va - 0x400000 + len(stock)], stock)
        self.assertEqual(code_naming(stock_path("vv4"), 0x4CCA74, 0x4CCA78), [])


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class OnlyWhatItNeedsOn(unittest.TestCase):
    """Island Events chosen without Write Births and Conceptions Log, whose DLL
    writes its records: the game still reaches WinMain, and the island event
    code is left exactly stock -- nothing is hooked that could write nothing."""

    def test_island_events_alone_leaves_the_game_stock(self):
        for game in GAMES:
            with self.subTest(game=game):
                machine, result, features, before, _ = run(game, "stock", [f"{game}_island_events"])
                self.assertEqual(result["return_address"], vfp.STARTUP_LOADER_WINMAIN_CALL[game][0] + 5)
                detours = declared_detours(features)
                self.assertTrue(detours)
                for va, stock, what in detours:
                    self.assertEqual(machine.code(va, len(stock)), stock, what)


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class TheLateInstallIsNotEnough(unittest.TestCase):
    """The mutation: the same builds without the startup loader -- the
    companions left to their old late install points -- reach WinMain with
    every runtime detour still stock, so the check above would fail."""

    def test_without_the_loader_nothing_is_armed_at_winmain(self):
        for game in GAMES:
            selection = [i for i in public_ids(game) if i not in POPULATION_256]
            with self.subTest(game=game):
                machine, result, features, before, _ = run(game, "collection_progression", selection, loader=False)
                detours = declared_detours(features)
                self.assertTrue(detours)
                self.assertEqual(machine.modules, {})
                for va, stock, what in detours:
                    if before[va] == stock:
                        self.assertEqual(machine.code(va, len(stock)), stock, what)


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class AMissingCompanionNeverStopsTheGame(unittest.TestCase):

    def test_each_companion_missing_in_turn(self):
        for game in GAMES:
            selection = tuple(i for i in public_ids(game) if i not in POPULATION_256)
            _, shipped, _ = published(game, "collection_progression", selection)
            for missing in sorted(shipped):
                with self.subTest(game=game, missing=missing):
                    machine, result, features, _, present = run(game, "collection_progression", selection,
                                                                 drop=(missing,))
                    self.assertEqual(result["registers_at_winmain"], result["registers_before"])
                    loaded = {m.name for m in machine.modules.values()}
                    if missing == vfp.STARTUP_LOADER_DLL:
                        self.assertEqual(loaded, set())
                    else:
                        self.assertEqual(loaded, loaded_at_winmain(present))


STALE = {
    "VVFP Fix Huts.dll": "assets/fix_huts/VVFP Fix Huts.dll",
    "VVFP Work First.dll": "assets/work_first/VVFP Work First.dll",
    "VVFP Cause of Death.dll": "assets/cause_of_death/VVFP Cause of Death.dll",
    "VVFP Story Upgrades.dll": "assets/story_upgrades/VVFP Story Upgrades.dll",
    "VVFP Improved Pathfinding.dll": "assets/pathfinding/VVFP Improved Pathfinding.dll",
    "VVFP Lesson Cap.dll": "assets/lesson_cap/VVFP Lesson Cap.dll",
    "VVFP Healers Study.dll": "assets/healers_study/VVFP Healers Study.dll",
    "VVFP Last Names.dll": "assets/last_names/VVFP Last Names.dll",
    "VVFP Island Events.dll": "assets/island_events/VVFP Island Events.dll",
    "VVFP Storytelling.dll": "assets/storytelling/VVFP Storytelling.dll",
    "VVFP Game Log.dll": "assets/game_log/VVFP Game Log.dll",
}
ORIGINS_SOURCE = {
    "vv1": "assets/origins/VVFP VV1 Origins Icons.dll",
    "vv2": "assets/origins/VVFP VV2 Origins Icons.dll",
    "vv3": "data/candidates/VVFP VV3 Safe Upgrades.dll",
    "vv4": "assets/origins/VVFP VV4 Origins Icons.dll",
    "vv5": "data/candidates/VVFP VV5 Task9 Origins Icons.dll",
}


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class OnlyThisBuildsCompanions(unittest.TestCase):
    """Codex (#537): a patcher DLL in the folder that this build does not ship
    -- copied along with the game folder, or left by another build -- is
    never loaded: not by VVFP Startup.dll, and not by the Origins companion's
    install bridges, which are handed the same bits.  So it can never install
    a patch nobody selected."""

    def run_with_stale(self, game, selection, stale):
        exe, shipped, features = published(game, "collection_progression", tuple(selection))
        folder = dict(shipped, **{name: ROOT / source for name, source in stale.items()})
        machine = StartupMachine(exe, build_of(game).input_name, folder, game_files=folder_files(game, tuple(selection)))
        call_va, winmain = vfp.STARTUP_LOADER_WINMAIN_CALL[game]
        machine.run_to_winmain(call_va, winmain)
        return machine, shipped

    def test_without_origins_no_stale_dll_is_loaded(self):
        for game in ("vv1", "vv3"):
            with self.subTest(game=game):
                stale = dict(STALE, **{vfp.STARTUP_LOADER_ORIGINS[game]: ORIGINS_SOURCE[game]})
                machine, shipped = self.run_with_stale(game, (f"{game}_write_village_statistics",), stale)
                self.assertEqual({m.name for m in machine.modules.values()}, loaded_at_winmain(shipped))
                self.assertNotIn("VirtualProtect", [c[0] for c in machine.calls])

    def test_with_origins_its_bridges_load_only_this_builds_companions(self):
        # The reviewer's case: Origins shipped, Cause of Death, Story and the
        # rest left in the folder by another build.  Before the bits reached
        # the bridges, VV1 made 227 and VV4 171 VirtualProtect calls for them.
        for game in GAMES:
            with self.subTest(game=game):
                selection = (f"{game}_enable_origins_exclusive_features", f"{game}_write_village_statistics")
                stale = {n: s for n, s in STALE.items()}
                machine, shipped = self.run_with_stale(game, selection, stale)
                self.assertEqual({m.name for m in machine.modules.values()}, loaded_at_winmain(shipped))
                # The only code written is the Origins companion's own: its quit
                # hook's five bytes (made writable, then restored) and its stub's
                # page, and the island-event timer keeper's sites (bought island
                # events keep the game's own timer, native/shared/island_timer_keep.h),
                # each made writable and restored.
                from test_bought_events_keep_natural_timer import KEEPER_SITES
                pages = [c[1] for c in machine.calls if c[0] == "VirtualAlloc"]
                protected = [c[1] for c in machine.calls if c[0] == "VirtualProtect"]
                self.assertEqual(len(pages), 1)
                keeper = [va for va in KEEPER_SITES[game] for _ in range(2)]
                # ...and Change Appearance's head look, which the Origins row ships (VVFP Head Look.dll):
                # the game's age compares, each made writable and restored.
                head_look = [va for va in HEAD_LOOK_SITES.get(game, ()) for _ in range(2)]
                self.assertEqual(sorted(protected),
                                 sorted([QUIT_SITES[game][0], QUIT_SITES[game][0], 0x60000000] + keeper
                                        + head_look))


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class PublicationRemovesUnselectedCompanions(unittest.TestCase):
    """Codex (#537): the output folder starts as a copy of the chosen game
    folder, so a patcher companion already in it stayed in the build and
    switched its patch on.  Publication now removes every file the patcher
    ships for this game that the selection does not ship -- only those."""

    def seed(self, folder: Path, game: str) -> dict[str, bytes]:
        """Every companion file of the game's catalog, plus the loader, plus
        files of the player's own."""
        seeded = {}
        for feature in vfp._load_fun_patch_records():
            if feature.raw.get("game_id") != game:
                continue
            for item in feature.raw.get("companion_files", []):
                source, temp = vfp._vv4_generated_companion_path(item)
                try:
                    if not source.is_file():
                        continue
                    target = folder / vfp._safe_companion_destination(item["destination"])
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if item.get("preimage_sha256"):
                        continue          # a replaced game file: leave the game's own
                    target.write_bytes(source.read_bytes())
                    seeded[target.relative_to(folder).as_posix()] = target.read_bytes()
                finally:
                    if temp is not None:
                        temp.cleanup()
        loader = folder / vfp._safe_companion_destination(vfp.STARTUP_LOADER_DLL)
        loader.parent.mkdir(parents=True, exist_ok=True)
        loader.write_bytes((ROOT / vfp.STARTUP_LOADER_COMPANION["source"]).read_bytes())
        seeded[loader.relative_to(folder).as_posix()] = loader.read_bytes()
        (folder / "my notes.txt").write_text("the player's own file", encoding="utf-8")
        (folder / "Images").mkdir(exist_ok=True)
        (folder / "Images" / "my_art.png").write_bytes(b"the player's own art")
        return seeded

    def publish(self, game: str, selection: list[str]):
        import shutil
        import tempfile
        import json
        build = build_of(game)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name) / build.title
        folder.mkdir()
        shutil.copy2(stock_path(game), folder / build.input_name)
        seeded = self.seed(folder, game)
        before = {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}
        output, log_path = vfp.apply_patch(folder / build.input_name, "collection_progression",
                                           fun_patch_ids=selection)
        log = json.loads(log_path.read_text(encoding="utf-8"))
        after = {p.relative_to(output.parent).as_posix(): p for p in output.parent.rglob("*") if p.is_file()}
        return seeded, before, after, log, folder

    def test_only_the_selected_companions_remain(self):
        for game, selection in (("vv1", ["vv1_write_village_statistics"]),
                                ("vv3", ["vv3_enable_origins_exclusive_features", "vv3_cause_of_death",
                                         "vv3_write_parentage_log"])):
            with self.subTest(game=game):
                seeded, before, after, log, source_folder = self.publish(game, selection)
                features = vfp._attach_automatic_companions(
                    game, vfp._selected_fun_patches(build_of(game), selection))
                shipped = {vfp._safe_companion_destination(i["destination"]).as_posix()
                           for f in features for i in f.raw.get("companion_files", [])}
                for relative in seeded:
                    with self.subTest(file=relative):
                        self.assertEqual(relative in after, relative in shipped)
                removed = {r["path"] for r in log["removed_unselected_companions"]}
                self.assertEqual(removed, {r for r in seeded if r not in shipped})
                # Nothing else changed: the player's file, the art that is not
                # the patcher's, and the source folder itself.
                self.assertEqual(after["my notes.txt"].read_text(encoding="utf-8"), "the player's own file")
                self.assertEqual(after["Images/my_art.png"].read_bytes(), b"the player's own art")
                self.assertEqual({p.relative_to(source_folder).as_posix(): p.read_bytes()
                                  for p in source_folder.rglob("*") if p.is_file()}, before)

    def test_the_mutation_without_the_cleanup_keeps_the_stale_companions(self):
        original = vfp._remove_unselected_companions
        vfp._remove_unselected_companions = lambda *a, **k: []
        self.addCleanup(setattr, vfp, "_remove_unselected_companions", original)
        seeded, _, after, _, _ = self.publish("vv1", ["vv1_write_village_statistics"])
        fix_huts = f"{FILES}/VVFP Fix Huts.dll"
        self.assertIn(fix_huts, seeded)
        self.assertIn(fix_huts, after)


TOOLCHAIN = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025")
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")


class AFaultingCompanionNeverStopsTheGame(unittest.TestCase):
    """A companion whose VvfpStartup faults is abandoned and every other
    companion still starts: run for real (32-bit, on this machine) with the
    shipped VVFP Startup.dll, a companion that writes to address 0 and one
    that records it was started."""

    FAULTING = r'''
#include <windows.h>
#pragma comment(linker, "/EXPORT:VvfpStartup=_VvfpStartup@8")
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    (void)game; (void)shipped;
    *(volatile int *)0 = 1;
}
'''
    RECORDING = r'''
#include <windows.h>
#pragma comment(linker, "/EXPORT:VvfpStartup=_VvfpStartup@8")
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    wchar_t path[1024];
    DWORD n = GetModuleFileNameW(NULL, path, 1024);
    HANDLE f;
    while (n > 0 && path[n - 1] != L'\\') { --n; }
    lstrcpyW(path + n, L"started.txt");
    f = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
    if (f != INVALID_HANDLE_VALUE) {
        char text[32];
        DWORD w;
        wsprintfA(text, "%d %u", game, shipped);
        WriteFile(f, text, lstrlenA(text), &w, NULL);
        CloseHandle(f);
    }
}
'''
    HOST = r'''
#include <windows.h>
#include <stdio.h>
typedef void (__stdcall *startup_fn)(int, unsigned int);
int main(void) {
    wchar_t path[1024];
    DWORD n = GetModuleFileNameW(NULL, path, 1024);
    HMODULE m;
    startup_fn startup;
    while (n > 0 && path[n - 1] != L'\\') { --n; }
    lstrcpyW(path + n, L"Virtual Villagers Fun Patcher Files\\VVFP Startup.dll");
    m = LoadLibraryW(path);
    startup = m ? (startup_fn)GetProcAddress(m, "VvfpStartup") : NULL;
    if (!startup) { puts("no loader"); return 2; }
    startup(3, 0x1u | 0x10u);     /* the Origins companion and Save Reset (bit 4) */
    puts("survived");
    return 0;
}
'''

    # The control: the same companion called directly, with no handler,
    # takes the process down -- so the fault is real.
    DIRECT = r'''
#include <windows.h>
typedef void (__stdcall *startup_fn)(int, unsigned int);
int main(void) {
    wchar_t path[1024];
    DWORD n = GetModuleFileNameW(NULL, path, 1024);
    HMODULE m;
    while (n > 0 && path[n - 1] != L'\\') { --n; }
    lstrcpyW(path + n, L"Virtual Villagers Fun Patcher Files\\VVFP Origins Icons.dll");
    m = LoadLibraryW(path);
    ((startup_fn)GetProcAddress(m, "VvfpStartup"))(3, 1);
    return 0;
}
'''

    def compile(self, folder: Path, source: str, out: str, dll: bool) -> None:
        import subprocess
        c = folder / (out + ".c")
        c.write_text(source, encoding="utf-8")
        version = "10.0.26100.0"
        args = [str(TOOLCHAIN / "bin" / "Hostx64" / "x86" / "cl.exe"), "/nologo", "/O2", "/MT",
                "/I", str(TOOLCHAIN / "include"), "/I", str(SDK / "Include" / version / "um"),
                "/I", str(SDK / "Include" / version / "shared"), "/I", str(SDK / "Include" / version / "ucrt")]
        if dll:
            args.append("/LD")
        args += [str(c), "/link", f"/OUT:{folder / out}",
                 f"/LIBPATH:{TOOLCHAIN / 'lib' / 'x86'}", f"/LIBPATH:{SDK / 'Lib' / version / 'um' / 'x86'}",
                 f"/LIBPATH:{SDK / 'Lib' / version / 'ucrt' / 'x86'}", "kernel32.lib", "user32.lib"]
        result = subprocess.run(args, cwd=folder, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless((TOOLCHAIN / "bin" / "Hostx64" / "x86" / "cl.exe").exists(), "MSVC is not installed")
    def test_a_fault_in_one_companion_skips_only_that_one(self):
        import shutil
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            files = folder / FILES
            files.mkdir()
            self.compile(files, self.FAULTING, "VVFP Origins Icons.dll", True)
            self.compile(files, self.RECORDING, "VVFP Save Reset.dll", True)
            self.compile(folder, self.HOST, "host.exe", False)
            self.compile(folder, self.DIRECT, "direct.exe", False)
            control = subprocess.run([str(folder / "direct.exe")], capture_output=True, text=True, timeout=60)
            self.assertNotEqual(control.returncode, 0)
            shutil.copy2(ROOT / vfp.STARTUP_LOADER_COMPANION["source"], files / vfp.STARTUP_LOADER_DLL)
            result = subprocess.run([str(folder / "host.exe")], capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("survived", result.stdout)
            self.assertEqual((folder / "started.txt").read_text(encoding="ascii"), "3 17")


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class DeepInstallFolders(unittest.TestCase):
    """Codex (#537): the stub checks the FOLDER plus what it appends, not the
    executable's whole path.  It appends "Virtual Villagers Fun Patcher
    Files\\VVFP Startup.dll" to the executable's folder in a buffer of
    STARTUP_LOADER_PATH_WCHARS (twice MAX_PATH): a folder that leaves room for
    it (with its NUL) starts every companion, one character more starts none
    -- and in both cases the game itself starts, with WinMain entered exactly
    as the C runtime called it."""

    def test_the_deepest_folder_that_fits_and_one_past_it(self):
        game = "vv3"
        selection = tuple(i for i in public_ids(game) if i not in POPULATION_256)
        exe, shipped, _ = published(game, "collection_progression", selection)
        name = build_of(game).input_name
        tail = len(vfp.STARTUP_LOADER_TAIL) // 2          # WCHARs, with the NUL
        deepest = vfp.STARTUP_LOADER_PATH_WCHARS - tail
        self.assertLess(deepest + len(name), vfp.STARTUP_LOADER_PATH_WCHARS)   # the exe's path fits
        for length, starts in ((deepest, True), (deepest + 1, False)):
            folder = "C:\\" + "d" * (length - 4) + "\\"
            self.assertEqual(len(folder), length)
            with self.subTest(folder_length=length):
                machine = StartupMachine(exe, name, shipped, game_dir=folder, game_files=folder_files(game, selection))
                call_va, winmain = vfp.STARTUP_LOADER_WINMAIN_CALL[game]
                result = machine.run_to_winmain(call_va, winmain)
                self.assertEqual(result["registers_at_winmain"], result["registers_before"])
                self.assertEqual(result["esp_at_winmain"], result["esp_before_call"] - 4)
                self.assertEqual({m.name for m in machine.modules.values()} == loaded_at_winmain(shipped), starts)
                if not starts:
                    self.assertEqual(machine.modules, {})

    def test_an_executable_path_the_buffer_cannot_hold_starts_the_game(self):
        game = "vv5"
        selection = tuple(i for i in public_ids(game) if i not in POPULATION_256)
        exe, shipped, _ = published(game, "collection_progression", selection)
        name = build_of(game).input_name
        folder = "C:\\" + "d" * (vfp.STARTUP_LOADER_PATH_WCHARS - len(name) - 4) + "\\"
        self.assertEqual(len(folder + name), vfp.STARTUP_LOADER_PATH_WCHARS)   # cut short
        machine = StartupMachine(exe, name, shipped, game_dir=folder)
        call_va, winmain = vfp.STARTUP_LOADER_WINMAIN_CALL[game]
        result = machine.run_to_winmain(call_va, winmain)
        self.assertEqual(result["registers_at_winmain"], result["registers_before"])
        self.assertEqual(machine.modules, {})


# A game folder whose name the ANSI code page cannot spell: accented Latin
# and Japanese, as an owner might install to.
UNICODE_FOLDER = "C:\\Jeux vidéo\\村人たち\\Virtual Villagers\\"
FILES = vfp.patcher_files.PATCHER_FILES_FOLDER


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class AUnicodeGameFolder(unittest.TestCase):
    """Every add-on of every build starts in a game folder with characters
    outside the ANSI code page: the stub and every companion find their
    files with the wide API, by full path in the patcher's folder."""

    def test_every_build_starts_every_companion(self):
        for game in GAMES:
            for name, selection in selections(game).items():
                if not name.startswith("every"):
                    continue
                with self.subTest(game=game, selection=name):
                    exe, shipped, features = published(game, "collection_progression", tuple(selection))
                    machine = StartupMachine(exe, build_of(game).input_name, shipped, game_dir=UNICODE_FOLDER,
                                             game_files=folder_files(game, tuple(selection)))
                    call_va, winmain = vfp.STARTUP_LOADER_WINMAIN_CALL[game]
                    before = {va: machine.code(va, len(stock)) for va, stock, _ in declared_detours(features)}
                    result = machine.run_to_winmain(call_va, winmain)
                    self.assertEqual(result["registers_at_winmain"], result["registers_before"])
                    self.assertEqual({m.name for m in machine.modules.values()}, loaded_at_winmain(shipped))
                    for module in machine.modules.values():
                        self.assertEqual(module.path, UNICODE_FOLDER + FILES + "\\" + module.name)
                    for va, stock, what in declared_detours(features):
                        if what.split(" ", 1)[0] in ARMED_ONLY_WITH_A_LANGUAGE:
                            self.assertEqual(machine.code(va, len(stock)), stock, what)   # no language chosen
                        elif before[va] == stock:
                            self.assertNotEqual(machine.code(va, len(stock)), stock, what)

    def test_the_ansi_path_would_load_nothing_there(self):
        """The control: the same folder as the ANSI API renders it ('?' for
        what the code page cannot spell) is not the folder the files are in,
        so a loader built on it would start nothing."""
        self.assertIn("?", UNICODE_FOLDER.encode("cp1252", errors="replace").decode("cp1252"))
        game = "vv1"
        selection = tuple(i for i in public_ids(game) if i not in POPULATION_256)
        exe, shipped, _ = published(game, "collection_progression", selection)
        machine = StartupMachine(exe, build_of(game).input_name, shipped, game_dir=UNICODE_FOLDER)
        ansi = UNICODE_FOLDER.encode("cp1252", errors="replace").decode("cp1252")
        machine.files_dir = ansi + FILES + "\\"          # where an ANSI loader would look
        machine.run_to_winmain(*vfp.STARTUP_LOADER_WINMAIN_CALL[game])
        self.assertEqual(machine.modules, {})


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class TheExecutableNeverSearchesForACompanion(unittest.TestCase):
    """Code the patcher writes into the executables names companions with
    `push "VVFP ... .dll"; call [LoadLibraryA]` -- the DLL search order. Every
    published build routes each of those calls to GetModuleHandleA, which
    only finds a module VVFP Startup.dll already loaded from the patcher's
    folder; and every companion such a call names is one the loader starts
    in that build."""

    def sites(self, exe: bytes, api: bytes) -> list[str]:
        pe = pefile.PE(data=exe)
        slot = next(i.address for e in pe.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name == api)
        call = b"\xFF\x15" + struct.pack("<I", slot)
        names = []
        for m in re.finditer(re.escape(call), exe):
            at = m.start()
            if exe[at - 5] != 0x68:
                continue
            va = struct.unpack_from("<I", exe, at - 4)[0]
            try:
                off = pe.get_offset_from_rva(va - 0x400000)
            except Exception:
                continue
            text = exe[off:exe.find(b"\0", off)]
            if text.startswith(b"VVFP "):
                names.append(text.decode("ascii"))
        return names

    def test_every_build(self):
        for game in GAMES:
            for mode in MODES:
                for name, selection in selections(game).items():
                    with self.subTest(game=game, mode=mode, selection=name):
                        exe, shipped, features = published(game, mode, tuple(selection))
                        self.assertEqual(self.sites(exe, b"LoadLibraryA"), [])
                        attached = vfp._attach_automatic_companions(
                            game, vfp._selected_fun_patches(build_of(game), list(selection)))
                        mask = vfp._startup_loader_mask(game, attached)
                        started = {vfp.STARTUP_LOADER_ORIGINS[game]} if mask & 1 else set()
                        started |= {n for i, n in enumerate(vfp.STARTUP_LOADER_COMPANIONS) if mask & (1 << (i + 1))}
                        # A companion the build ships is started before the
                        # game runs; one it does not ship (an optional partner,
                        # e.g. Work First beside Fix Huts) is simply not found,
                        # exactly as when the old LoadLibraryA found no file.
                        for named in self.sites(exe, b"GetModuleHandleA"):
                            if named in shipped:
                                self.assertIn(named, started)

    def test_the_render_alone_still_searches(self):
        """The control: before publication the stubs are LoadLibraryA calls,
        so the check above would fail without the routing."""
        game = "vv5"
        selection = [i for i in public_ids(game) if i not in POPULATION_256]
        data, _ = vfp.render_patched_bytes(stock_path(game), build_of(game), "collection_progression", selection)
        self.assertTrue(self.sites(bytes(data), b"LoadLibraryA"))



class AFaultingBridgeNeverStopsTheOthers(AFaultingCompanionNeverStopsTheGame):
    """Codex (#537): one Origins companion runs many installs in its
    VvfpStartup.  A fault in one of them (here Builders Fix Huts When Idle,
    in the middle of A New Home's list) must not leave the installs after it
    -- Story / Cheat Upgrades and Cause of Death -- unarmed.  Run for real
    (32-bit) with the SHIPPED VVFP Startup.dll and the SHIPPED A New Home
    Origins companion; the three companions are stand-ins: Fix Huts faults in
    its install, Story and Cause of Death record that they were installed."""

    test_a_fault_in_one_companion_skips_only_that_one = None   # the parent's own case runs there

    FIX_HUTS = r"""
#include <windows.h>
#pragma comment(linker, "/EXPORT:VvfpFixHutsInstall=_VvfpFixHutsInstall@4")
int __stdcall VvfpFixHutsInstall(int game) {
    (void)game;
    return *(volatile int *)0;
}
"""
    RECORDER = r"""
#include <windows.h>
static void note(const wchar_t *what) {
    wchar_t path[1024];
    DWORD n = GetModuleFileNameW(NULL, path, 1024);
    HANDLE f;
    DWORD w;
    while (n > 0 && path[n - 1] != L'\\') { --n; }
    lstrcpyW(path + n, what);
    f = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
    if (f != INVALID_HANDLE_VALUE) { WriteFile(f, "1", 1, &w, NULL); CloseHandle(f); }
}
"""
    STORY = RECORDER + r"""
#pragma comment(linker, "/EXPORT:VvfpStoryInstall=_VvfpStoryInstall@4")
#pragma comment(linker, "/EXPORT:VvfpStoryArm=_VvfpStoryArm@4")
#pragma comment(linker, "/EXPORT:VvfpStoryActive=_VvfpStoryActive@4")
#pragma comment(linker, "/EXPORT:VvfpStoryPickIslandEvent=_VvfpStoryPickIslandEvent@8")
#pragma comment(linker, "/EXPORT:VvfpStoryCustomIslandEvent=_VvfpStoryCustomIslandEvent@8")
#pragma comment(linker, "/EXPORT:VvfpStoryAttachHost=_VvfpStoryAttachHost@8")
int __stdcall VvfpStoryInstall(int g) { (void)g; return 1; }
int __stdcall VvfpStoryArm(int g) { (void)g; note(L"story armed.txt"); return 1; }
int __stdcall VvfpStoryActive(int g) { (void)g; return 1; }
int __stdcall VvfpStoryPickIslandEvent(int g, HWND w) { (void)g; (void)w; return 0; }
int __stdcall VvfpStoryCustomIslandEvent(int g, HWND w) { (void)g; (void)w; return 0; }
int __stdcall VvfpStoryAttachHost(int g, const void *h) { (void)g; (void)h; return 1; }
"""
    CAUSE = RECORDER + r"""
#pragma comment(linker, "/EXPORT:VvfpCauseInstall=_VvfpCauseInstall@8")
#pragma comment(linker, "/EXPORT:VvfpCauseTick=_VvfpCauseTick@4")
int __stdcall VvfpCauseInstall(int g, const void *h) { (void)g; (void)h; note(L"cause installed.txt"); return 1; }
void __stdcall VvfpCauseTick(int g) { (void)g; }
"""
    HOST1 = r"""
#include <windows.h>
#include <stdio.h>
typedef void (__stdcall *startup_fn)(int, unsigned int);
int main(int argc, char **argv) {
    wchar_t path[1024];
    DWORD n = GetModuleFileNameW(NULL, path, 1024);
    HMODULE m;
    startup_fn startup;
    unsigned int shipped = (unsigned int)strtoul(argv[1], NULL, 0);
    (void)argc;
    while (n > 0 && path[n - 1] != L'\\') { --n; }
    lstrcpyW(path + n, L"Virtual Villagers Fun Patcher Files\\VVFP Startup.dll");
    m = LoadLibraryW(path);
    startup = m ? (startup_fn)GetProcAddress(m, "VvfpStartup") : NULL;
    if (!startup) { puts("no loader"); return 2; }
    startup(1, shipped);
    puts("survived");
    return 0;
}
"""

    @unittest.skipUnless((TOOLCHAIN / "bin" / "Hostx64" / "x86" / "cl.exe").exists(), "MSVC is not installed")
    def test_a_fault_in_one_bridge_skips_only_that_one(self):
        import shutil
        import subprocess
        import tempfile
        index = {name: i for i, name in enumerate(vfp.STARTUP_LOADER_COMPANIONS)}
        bit = lambda name: 1 << (index[name] + 1)   # noqa: E731
        shipped = 1 | bit("VVFP Fix Huts.dll") | bit("VVFP Story Upgrades.dll") | bit("VVFP Cause of Death.dll")
        with tempfile.TemporaryDirectory() as temp:
            build = Path(temp) / "build"
            build.mkdir()
            self.compile(build, self.FIX_HUTS, "VVFP Fix Huts.dll", True)
            self.compile(build, self.STORY, "VVFP Story Upgrades.dll", True)
            self.compile(build, self.CAUSE, "VVFP Cause of Death.dll", True)
            self.compile(build, self.HOST1, "host.exe", False)
            # The game folder's name is outside the ANSI code page: the
            # shipped loader and the shipped Origins companion's bridges
            # still find every companion (wide API, full path).
            folder = Path(temp) / "Jeux vidéo 村人たち"
            files = folder / FILES
            files.mkdir(parents=True)
            shutil.copy2(build / "host.exe", folder / "host.exe")
            for name in ("VVFP Fix Huts.dll", "VVFP Story Upgrades.dll", "VVFP Cause of Death.dll"):
                shutil.copy2(build / name, files / name)
            shutil.copy2(ROOT / vfp.STARTUP_LOADER_COMPANION["source"], files / vfp.STARTUP_LOADER_DLL)
            shutil.copy2(ROOT / "assets" / "origins" / "VVFP VV1 Origins Icons.dll",
                         files / "VVFP VV1 Origins Icons.dll")
            result = subprocess.run([str(folder / "host.exe"), hex(shipped)], capture_output=True,
                                    text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("survived", result.stdout)
            # The installs after the faulting one still ran.
            self.assertTrue((folder / "story armed.txt").is_file())
            self.assertTrue((folder / "cause installed.txt").is_file())
            # Control: Fix Huts really is reached and really faults -- with
            # its bit off nothing faults, and the others are armed the same.
            for f in ("story armed.txt", "cause installed.txt"):
                (folder / f).unlink()
            result = subprocess.run([str(folder / "host.exe"), hex(shipped & ~bit("VVFP Fix Huts.dll"))],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0)
            self.assertTrue((folder / "cause installed.txt").is_file())


if __name__ == "__main__":
    unittest.main()
