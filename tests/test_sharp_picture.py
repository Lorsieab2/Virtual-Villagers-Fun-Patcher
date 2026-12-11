"""Sharp Full Screen Picture (AI 4K Filter) (all five games; the owner, 2026-11-26/27, and 2026-12-03: "in all games"):
"VVFP Sharp Picture.dll".

* The rows vv1..vv5_sharp_picture: off by default (Owner's Defaults ticks them, the AI 4K Filter at Strength 50), say
  to use them with Fix Vanilla Bugs, ship the one DLL pinned, started from the third word (bit 24; bit 23 is #898's
  Statue Honoring); their Settings window: black bars (default) or stretch, and the game's Strength.
* "Sharp Picture.ini" (the picture kit's text): Style=, Stretch= and Strength= (0-100 in steps of 5; missing or bad:
  50); the Picture tab, the command line, Default Patches and Owner's Defaults; the release script's defaults check.
* Each game's stock executable (when present): the frame routine calls SDL_UpdateTexture, SDL_RenderClear,
  SDL_RenderCopy and SDL_RenderPresent through its imports, in that order, as the DLL checks; the window is made by
  one SDL_CreateWindow call; a stock-mode build with the row ships the DLL, the third word's bit 24 and the settings
  file, and a build without it again leaves no trace of it (the unpatch round trip).
* The DLL: its exports, its imports (no Direct3D import and no DLL loaded: it uses the d3d9.dll SDL's renderer
  loaded), nothing written but its import entries, the shaders compiled in, no file but its settings file read.
* The harness native/vvfp_sharp_picture/sharp_picture_harness.c (with the games' SDL2.dll, when present): the game's
  own frame routine draws through the companion; the picture equals the CPU reference of the filter in a window and a
  screen-wide window, in bars and stretch; a click on a bar is dropped; a changed frame routine installs nothing.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_fun_patcher as patcher  # noqa: E402

DLL_NAME = "VVFP Sharp Picture.dll"
DLL = ROOT / "assets" / "sharp_picture" / DLL_NAME
TEST_DLL = ROOT / "tests" / "test_dlls" / "VVFP Sharp Picture.test.dll"
NATIVE = ROOT / "native" / "vvfp_sharp_picture"
SOURCE = NATIVE / "vvfp_sharp_picture.c"
HARNESS = NATIVE / "sharp_picture_harness.c"
FILTERS = ROOT / "native" / "vvfp_4k_filter" / "vv4k_filters.c"
GAMES = (1, 2, 3, 4, 5)
TITLES = {1: "A New Home", 2: "The Lost Children", 3: "The Secret City", 4: "The Tree of Life", 5: "New Believers"}
# Each game's frame routine, its picture and its window setup's SDL_CreateWindow call (docs/4k-filter-design.md 2, 13).
FRAME = {1: 0x403830, 2: 0x403AC0, 3: 0x4040E0, 4: 0x4046F0, 5: 0x404680}
PICTURE = {1: (800, 600), 2: (800, 600), 3: (800, 600), 4: (800, 600), 5: (1024, 768)}
CREATE_WINDOW_CALL = {1: 0x40846A, 2: 0x4086FA, 3: 0x408D2A, 4: 0x408592, 5: 0x408572}
STOCK_FOLDER = ROOT / "research" / "stock-executables"


def row_path(game: int) -> Path:
    return ROOT / "data" / f"vv{game}_sharp_picture_feature.json"


def stock(game: int) -> Path:
    return STOCK_FOLDER / f"Virtual Villagers - {TITLES[game]}.exe"


ROW = row_path(5)
STOCK = stock(5)
SDL_SHA256 = "D197286029C12F95C519BB7F7E41D07C20CA134E66FD7E2B59015ED11551FABD"
VS_TOOLS = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025")
if not VS_TOOLS.is_dir():                     # another MSVC: the newest installed one
    VS_TOOLS = max(VS_TOOLS.parent.glob("14.*"), key=lambda p: tuple(int(n) for n in p.name.split(".")),
                   default=VS_TOOLS)
CL = VS_TOOLS / "bin" / "Hostx64" / "x86" / "cl.exe"
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")
SDK_VERSION = "10.0.26100.0"


def sdl2_dll() -> Path | None:
    candidates = [Path(os.environ["VVFP_SDL2_DLL"])] if os.environ.get("VVFP_SDL2_DLL") else []
    candidates += sorted((ROOT / "inputs").glob("vv*-stock-copy/SDL2.dll"))
    for path in candidates:
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest().upper() == SDL_SHA256:
            return path
    return None


class TheRow(unittest.TestCase):
    def test_the_row_in_every_game(self) -> None:
        sha = hashlib.sha256(DLL.read_bytes()).hexdigest().upper()
        vv5 = json.loads(ROW.read_text(encoding="utf-8"))
        for game in GAMES:
            with self.subTest(game=game):
                row = json.loads(row_path(game).read_text(encoding="utf-8"))
                self.assertEqual(row["id"], f"vv{game}_sharp_picture")
                self.assertEqual(row["game_id"], f"vv{game}")
                self.assertEqual(row["name"], "Sharp Full Screen Picture (AI 4K Filter)")
                self.assertEqual(row["dependencies"], [])
                self.assertIn("**Use it with Fix Vanilla Bugs**", row["description"])
                self.assertEqual(row["description"], vv5["description"])   # exactly VV5's row
                self.assertEqual(row["companion_files"], [{"source": f"assets/sharp_picture/{DLL_NAME}",
                                                           "destination": DLL_NAME, "sha256": sha}])
                self.assertEqual(row["patches"], [])
                self.assertIn(f"The frame routine 0x{FRAME[game]:X} hands SDL its "
                              f"{PICTURE[game][0]}x{PICTURE[game][1]} picture", " ".join(row["behavior_changes"]))
        # the generator writes these five files and no other
        self.assertEqual(sorted(p.name for p in (ROOT / "data").glob("vv*_sharp_picture_feature.json")),
                         [row_path(game).name for game in GAMES])
        ids = {p.id for p in patcher.load_public_fun_patches() if p.id.endswith("_sharp_picture")}
        self.assertEqual(ids, {f"vv{game}_sharp_picture" for game in GAMES})
        release = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        for game in GAMES:
            self.assertIn(f'"data/vv{game}_sharp_picture_feature.json",', release)

    def test_the_guide_covers_every_game(self) -> None:
        import vv_how_to_use
        lines = {game: vv_how_to_use.guide_lines()[vv_how_to_use.patch_key(f"vv{game}_sharp_picture")]
                 for game in GAMES}
        for game in GAMES:
            self.assertEqual(lines[game], lines[5])
        self.assertIn("Off by default; Owner's Defaults turns it on at Strength 50.", " ".join(lines[5]))
        self.assertIn("Strength", " ".join(vv_how_to_use.guide("picture_styles").lines))

    def test_off_by_default_on_in_owners_defaults_in_every_game(self) -> None:
        """The owner (2026-11-27: "off by default"; 2026-12-09: "turn it on at 50% strength in owners defaults"):
        every game's row off in Default Patches and ON in Owner's Defaults; Select All ticks it; Big Game Window stays
        on in both."""
        import vv_fun_patcher_gui as gui
        for game in GAMES:
            patch_id = f"vv{game}_sharp_picture"
            with self.subTest(patch_id):
                self.assertIn(patch_id, gui.SHARP_PICTURE_IDS)
                self.assertFalse(gui.default_fun_patch_selection(patch_id))
                self.assertTrue(gui.owners_default_fun_patch_selection(patch_id))
                self.assertTrue(gui.select_all_fun_patch_selection(patch_id))
        for game in (1, 2, 3, 4):
            big = f"vv{game}_big_window"
            with self.subTest(big):
                self.assertTrue(gui.default_fun_patch_selection(big))
                self.assertTrue(gui.owners_default_fun_patch_selection(big))

    def test_third_word_bit_24_and_off_by_default(self) -> None:
        self.assertEqual(patcher.STARTUP_LOADER_COMPANIONS_3.index(DLL_NAME), 24)
        header = (ROOT / "native" / "shared" / "startup_companions_3.h").read_text(encoding="utf-8")
        names = re.findall(r'^\s+"(VVFP [^"]+\.dll)",', header, re.M)
        self.assertEqual(names.index(DLL_NAME), 24)
        import vv_fun_patcher_gui as gui
        for game in GAMES:
            patch_id = f"vv{game}_sharp_picture"
            self.assertIn(patch_id, gui.DEFAULT_OFF_FUN_PATCH_IDS)
            # Owner's Defaults ticks it (the owner, 2026-12-09); Select All ticks it too.
            self.assertNotIn(patch_id, gui.OWNERS_DEFAULT_OFF_FUN_PATCH_IDS)
            self.assertNotIn(patch_id, gui.SELECT_ALL_OFF_FUN_PATCH_IDS)
        self.assertIn(f'"assets/sharp_picture/{DLL_NAME}",', (ROOT / "scripts" / "build_release.py").read_text(
            encoding="utf-8"))


class TheSettings(unittest.TestCase):
    """Black bars or stretch (the owner, 2026-11-27): the row's Settings window, the file beside the companion."""

    def tearDown(self) -> None:
        patcher.set_sharp_picture_fit("bars")
        patcher.set_sharp_picture_style(patcher.SHARP_PICTURE_STYLE_DEFAULT)
        patcher.set_sharp_picture_strength(patcher.SHARP_PICTURE_STRENGTH_DEFAULT)

    def test_the_settings_window(self) -> None:
        import vv_fun_patcher_gui as gui
        self.assertEqual(gui.PATCH_SETTINGS_ROWS["sharp_picture"], ("_fill_sharp_picture_settings",
                                                                     ("sharp_picture_fit", "picture_styles")))
        self.assertTrue(callable(getattr(gui.App, "_fill_sharp_picture_settings")))
        rows = json.loads((ROOT / "data" / "translations" / "patcher_strings.json").read_text(encoding="utf-8"))
        english = {r["stem"]: r["english"] for r in rows["strings"]}
        games = {r["stem"]: r["games"] for r in rows["strings"]}
        for name, text in zip(("intro", "bars", "stretch"), gui.SHARP_PICTURE_SETTINGS_TEXTS):
            self.assertEqual(english[f"vvfp.gui/sharp_picture.{name}"], text)
            self.assertEqual(games[f"vvfp.gui/sharp_picture.{name}"], [f"vv{game}" for game in GAMES])
        import vv_how_to_use
        self.assertIn("Black bars (the default)", " ".join(vv_how_to_use.guide("sharp_picture_fit").lines))

    def test_the_choice_and_the_file(self) -> None:
        self.assertEqual(patcher.SHARP_PICTURE_FIT_DEFAULT, "bars")
        self.assertEqual(patcher.sharp_picture_fit(), "bars")
        with self.assertRaises(patcher.PatcherError):
            patcher.set_sharp_picture_fit("zoom")
        rows = {p.id: p for p in patcher.load_public_fun_patches() if p.id.endswith("_sharp_picture")}
        cases = [(fit, style, strength, game) for fit in ("bars", "stretch") for style in ("ai-4k", "pixel-sharp")
                 for strength in (0, 50, 100) for game in GAMES]
        for fit, style, strength, game in cases:
            row = rows[f"vv{game}_sharp_picture"]
            with self.subTest(fit=fit, style=style, strength=strength, game=game), \
                    tempfile.TemporaryDirectory() as folder:
                patcher.set_sharp_picture_fit(fit)
                patcher.set_sharp_picture_style(style, f"vv{game}")
                patcher.set_sharp_picture_strength(strength, f"vv{game}")
                patcher._write_sharp_picture_choice(Path(folder), [row])
                written = list(Path(folder).rglob("*.ini"))
                self.assertEqual([p.name for p in written], ["Sharp Picture.ini"])
                self.assertEqual(written[0].read_bytes(), (
                    "; Written by the patcher for Sharp Full Screen Picture (the Picture tab).\r\n[Sharp Picture]\r\n"
                    f"Style={style}\r\nStretch={1 if fit == 'stretch' else 0}\r\nStrength={strength}\r\n"
                ).encode("ascii"))
                self.assertEqual(written[0].parent.name, "Virtual Villagers Fun Patcher Files")
                # the old settings file is never written
                self.assertEqual(list(Path(folder).rglob(patcher.SHARP_PICTURE_FILE)), [])
        with tempfile.TemporaryDirectory() as folder:   # a build without the row writes nothing
            patcher._write_sharp_picture_choice(Path(folder), [])
            self.assertEqual(list(Path(folder).rglob("*")), [])
        owned = (ROOT / "src" / "patcher_files.py").read_text(encoding="utf-8")
        self.assertIn(patcher.SHARP_PICTURE_FILE, owned)       # an older build's file is still dropped by a re-patch
        self.assertIn(patcher.SHARP_PICTURE_INI, owned)
        args = patcher._parser().parse_args(["dry-run", "x.exe", "--sharp-picture-fit", "stretch"])
        self.assertEqual(args.sharp_picture_fit, "stretch")
        # the companion reads Stretch=1 (anything else is bars) and the kit's sp_read_style
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('sp_stretch = GetPrivateProfileIntW(L"Sharp Picture", L"Stretch", 0, ini) == 1;', source)
        self.assertIn("sp_style = sp_read_style(ini);", source)


class TheStrength(unittest.TestCase):
    """The AI 4K Filter's Strength (the owner, 2026-12-09): 0-100 in steps of 5, 50 the default; a missing or bad
    value reads as 50; on the Picture tab and in the Settings window per game; the command line; Owner's Defaults."""

    def tearDown(self) -> None:
        patcher.set_sharp_picture_strength(patcher.SHARP_PICTURE_STRENGTH_DEFAULT)

    def test_the_range_and_the_default(self) -> None:
        self.assertEqual(patcher.SHARP_PICTURE_STRENGTHS, tuple(range(0, 101, 5)))
        self.assertEqual(patcher.SHARP_PICTURE_STRENGTH_DEFAULT, 50)
        for game in patcher.SHARP_PICTURE_GAMES:
            self.assertEqual(patcher.sharp_picture_strength(game), 50)
        for bad in (-5, 3, 101, 105, "50", 50.0, True, None):
            with self.subTest(bad=bad), self.assertRaises(patcher.PatcherError):
                patcher.set_sharp_picture_strength(bad)
        with self.assertRaises(patcher.PatcherError):
            patcher.set_sharp_picture_strength(50, "vv9")
        patcher.set_sharp_picture_strength(35, "vv2")
        self.assertEqual([patcher.sharp_picture_strength(g) for g in patcher.SHARP_PICTURE_GAMES],
                         [50, 35, 50, 50, 50])

    def test_a_missing_or_invalid_strength_reads_as_50(self) -> None:
        import vv_fun_patcher_gui as gui
        read = patcher.sharp_picture_strength_or_default
        for good, value in ((0, 0), (5, 5), (100, 100), ("75", 75), (" 20 ", 20)):
            self.assertEqual(read(good), value)
        for bad in (None, "", "abc", "-5", "33", "101", "1000", "５０", 3, 105, -10, 50.0, True, [], {}):
            with self.subTest(bad=bad):
                self.assertEqual(read(bad), 50)
        # the saved settings: missing, not a table, or a bad value per game -> 50
        self.assertEqual(gui.saved_picture_strengths({}), {f"vv{g}": 50 for g in GAMES})
        self.assertEqual(gui.saved_picture_strengths({"picture_strengths": "x"}), {f"vv{g}": 50 for g in GAMES})
        self.assertEqual(gui.saved_picture_strengths({"picture_strengths": {"vv1": 15, "vv2": "x", "vv3": 7,
                                                                            "vv4": 100, "vv5": None}}),
                         {"vv1": 15, "vv2": 50, "vv3": 50, "vv4": 100, "vv5": 50})

    def test_the_command_line(self) -> None:
        args = patcher._parser().parse_args(["dry-run", "x.exe", "--sharp-picture-strength", "25"])
        self.assertEqual(args.sharp_picture_strength, 25)
        for bad in ("7", "110", "-5", "x"):
            with self.subTest(bad=bad), self.assertRaises(SystemExit), \
                    contextlib.redirect_stderr(io.StringIO()):
                patcher._parser().parse_args(["dry-run", "x.exe", "--sharp-picture-strength", bad])
        self.assertIsNone(patcher._parser().parse_args(["dry-run", "x.exe"]).sharp_picture_strength)
        main = (ROOT / "src" / "vv_fun_patcher.py").read_text(encoding="utf-8")
        self.assertIn("set_sharp_picture_strength(args.sharp_picture_strength)", main)

    def test_the_words(self) -> None:
        import vv_fun_patcher_gui as gui
        self.assertEqual(gui.SHARP_PICTURE_STRENGTH_LABEL,
                         "Strength: lower keeps the original pixel art; higher is smoother (more AI look)")
        # the Picture tab offers the AI 4K Filter and Pixel-Sharp only (Upscaled Art cancelled, the owner, 2026-12-09)
        self.assertEqual([s[0] for s in gui.PICTURE_STYLES], ["ai-4k", "pixel-sharp"])
        self.assertEqual(patcher.SHARP_PICTURE_STYLES, ("ai-4k", "pixel-sharp"))
        gui_text = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        self.assertNotIn("Upscaled Art", gui_text.replace("Upscaled Art is not", ""))

    def test_defaults_and_owners_defaults_set_strength_50(self) -> None:
        """Default Patches: the row off, every game's Strength 50 (for when it is ticked); Owner's Defaults: the row
        on, the AI 4K Filter at Strength 50 in every game (the owner, 2026-12-09)."""
        import vv_fun_patcher_gui as gui

        class Var:
            def __init__(self, value):
                self.value = value

            def set(self, value):
                self.value = value

            def get(self):
                return self.value

        source = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        for method in ("_default_fun_patches", "_owners_default_fun_patches"):
            body = source[source.index(f"def {method}("):]
            body = body[:body.index("\n    def ")]
            with self.subTest(method):
                self.assertIn('self.sharp_picture_fit_var.set("bars")', body)
                self.assertIn("App._set_picture_styles(self, {})", body)
                self.assertIn("App._set_picture_strengths(self, {})", body)
        for game in GAMES:
            self.assertFalse(gui.default_fun_patch_selection(f"vv{game}_sharp_picture"))
            self.assertTrue(gui.owners_default_fun_patch_selection(f"vv{game}_sharp_picture"))
        # what those two calls leave: the AI 4K Filter at Strength 50 in every game
        fake = types.SimpleNamespace(picture_style_vars={f"vv{g}": Var("pixel-sharp") for g in GAMES},
                                     picture_strength_vars={f"vv{g}": Var(5) for g in GAMES})
        gui.App._set_picture_styles(fake, {})
        gui.App._set_picture_strengths(fake, {})
        self.assertEqual(gui.App._picture_styles(fake), {f"vv{g}": "ai-4k" for g in GAMES})
        self.assertEqual(gui.App._picture_strengths(fake), {f"vv{g}": 50 for g in GAMES})
        # and the patch then writes Strength=50 for each game
        gui.App._picture_strengths_changed(fake)
        self.assertEqual([patcher.sharp_picture_strength(f"vv{g}") for g in GAMES], [50] * 5)
        fake.picture_strength_vars["vv3"].set(80)
        gui.App._picture_strengths_changed(fake)
        self.assertEqual(patcher.sharp_picture_strength("vv3"), 80)
        self.assertIn(b"Strength=80\r\n", patcher.sharp_picture_ini_text("vv3"))


class TheReleaseChecksTheDefaults(unittest.TestCase):
    """scripts/build_release.py refuses to package a patcher whose Owner's Defaults does not tick Sharp Full Screen
    Picture (AI 4K Filter) at ai-4k / Strength 50, or whose Default Patches ticks it (the owner, 2026-12-09)."""

    def test_the_release_step(self) -> None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("vvfp_build_release_check", ROOT / "scripts" / "build_release.py")
        release = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(release)
        release._assert_picture_defaults()          # passes on this tree
        main = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        main = main[main.index("def main() -> int:"):]
        self.assertLess(main.index("_assert_picture_defaults()"), main.index("archive.write("))
        # and it notices a wrong selection
        import vv_fun_patcher_gui as gui
        original = gui.owners_default_fun_patch_selection
        gui.owners_default_fun_patch_selection = lambda patch_id: False if patch_id == "vv3_sharp_picture" \
            else original(patch_id)
        try:
            with self.assertRaisesRegex(RuntimeError, "vv3_sharp_picture is not ticked by Owner's Defaults"):
                release._assert_picture_defaults()
        finally:
            gui.owners_default_fun_patch_selection = original


class KitV5Parity(unittest.TestCase):
    """The AI 4K Filter's Strength is drawn by the picture kit (v5 or later: the Fish & Plant Tycoon Fix Patcher's
    native/common/sharp_picture.h/.hlsl and src/picture_kit/styles.py); VV writes and reads it by the kit's rule."""

    def test_the_kit_draws_the_strength(self) -> None:
        import picture_kit
        from picture_kit import styles
        self.assertGreaterEqual(int(str(picture_kit.KIT_VERSION).split(".")[0]), 5)   # (8.0-pre: "8.0-pre")
        # the kit's rule and VV's are the same
        self.assertEqual((styles.STRENGTH_MIN, styles.STRENGTH_MAX, styles.STRENGTH_STEP, styles.STRENGTH_DEFAULT),
                         (0, 100, 5, 50))
        import vv_fun_patcher_gui as gui
        self.assertEqual(styles.STRENGTH_LABEL, gui.SHARP_PICTURE_STRENGTH_LABEL)
        for value in (None, "", "abc", "33", "101", 3, 105, True, 0, 5, 50, 100, "75"):
            self.assertEqual(styles.strength_or_default(value), patcher.sharp_picture_strength_or_default(value))
        # the ini the kit writes is the one VV writes
        for strength in (0, 50, 100):
            patcher.set_sharp_picture_strength(strength, "vv1")
            self.assertEqual(patcher.sharp_picture_ini_text("vv1"), styles.ini_text("ai-4k", False, strength))
        patcher.set_sharp_picture_strength(50)
        # the DLL side: the kit's sp_read_style reads Strength= (missing or bad: 50) and the shader mixes it
        header = (ROOT / "native" / "common" / "sharp_picture.h").read_text(encoding="utf-8")
        self.assertIn("sp_strength = sp_read_strength(ini);", header)
        self.assertIn('L"Strength"', header)
        hlsl = (ROOT / "native" / "common" / "sharp_picture.hlsl").read_text(encoding="utf-8")
        self.assertIn("strength", hlsl)
        # the shipped DLL was built from it: the Strength key is in the DLL
        self.assertIn("Strength".encode("utf-16-le"), DLL.read_bytes())


class TheDll(unittest.TestCase):
    def test_exports_and_imports(self) -> None:
        pe = pefile.PE(str(DLL))
        self.assertEqual({s.name.decode() for s in pe.DIRECTORY_ENTRY_EXPORT.symbols if s.name},
                         {"VvfpStartup", "VvfpSharpPictureInstalled", "VvfpSharpPictureRect"})
        self.assertLessEqual({e.dll.decode().upper() for e in pe.DIRECTORY_ENTRY_IMPORT},
                             {"KERNEL32.DLL", "USER32.DLL", "GDI32.DLL"})
        if TEST_DLL.is_file():
            test = pefile.PE(str(TEST_DLL))
            self.assertEqual({s.name.decode() for s in test.DIRECTORY_ENTRY_EXPORT.symbols if s.name},
                             {"VvfpStartup", "VvfpSharpPictureInstalled", "VvfpSharpPictureRect",
                              "VvfpSharpPictureTestPicture", "VvfpSharpPictureTestUseModule",
                              "VvfpSharpPictureTestHd", "VvfpSharpPictureTestLoaded"})

    def test_the_source(self) -> None:
        text = SOURCE.read_text(encoding="utf-8")
        for never in ("WriteProcessMemory", "VirtualAlloc", "WriteFile", "OutputDebugString", "printf",
                      "MessageBox", "SetWindowsHookEx", "LoadLibrary"):
            self.assertNotIn(never, text)
        self.assertEqual(text.count("VirtualProtect("), 2)
        self.assertEqual(text.count("sp_set("), 6)   # the definition and five entries
        self.assertIn('"SDL_CreateWindow"', text)
        # the drawing is the picture kit's, included unchanged
        self.assertIn('#include "../common/sharp_picture.h"', text)
        # Upscaled Art is not started (the owner, 2026-12-09: "cancel them")
        self.assertNotIn("sp_start_upscaled_art(", text)
        self.assertNotIn("upscaled_art.h", text)
        kit = (ROOT / "native" / "common" / "sharp_picture.h").read_text(encoding="utf-8")
        self.assertIn('GetModuleHandleW(L"d3d9.dll")', kit)
        self.assertIn("D3DCREATE_FPU_PRESERVE", kit)
        # the shaders: the kit's one source, compiled by the build (fxc) into the headers the kit includes
        hlsl = (ROOT / "native" / "common" / "sharp_picture.hlsl").read_text(encoding="utf-8")
        build = (ROOT / "scripts" / "build_vvfp_sharp_picture.ps1").read_text(encoding="utf-8")
        for entry in ("ed_step1", "ed_step2", "fit_rows", "fit_columns", "pixel_sharp", "vs_quad"):
            self.assertIn(f"{entry}(", hlsl)
            self.assertIn(f'#include "sharp_picture_{entry}.h"', kit)
            self.assertIn(f'"{entry}"', build)


class HdArt(unittest.TestCase):
    """HD Art (vv_hd.h, the LDW Ultimate HD Remaster's approach 2 on the picture kit v8): OFF by default; its hooks
    are where the stock games have the bytes it checks; the patcher's HD skin data."""

    HD = NATIVE / "vv_hd.h"

    def test_off_by_default(self) -> None:
        for game in ("vv1", "vv5"):
            self.assertIsNone(patcher.sharp_picture_hd(game))
            self.assertNotIn(b"HD=", patcher.sharp_picture_ini_text(game))
        try:
            patcher.set_sharp_picture_hd(True, 70, "vv4")
            self.assertTrue(patcher.sharp_picture_ini_text("vv4").endswith(b"HD=1\r\nHDMix=70\r\n"))
            self.assertNotIn(b"HD=", patcher.sharp_picture_ini_text("vv3"))
            with self.assertRaises(patcher.PatcherError):
                patcher.set_sharp_picture_hd(True, 101)
        finally:
            patcher.set_sharp_picture_hd(False)
        header = self.HD.read_text(encoding="utf-8")
        self.assertIn('GetPrivateProfileIntW(L"Sharp Picture", L"HD", 0, ini) == 1', header)
        self.assertIn('#include "../common/upscaled_art.h"', header)
        self.assertIn("hd_start(game, module, sdl);", SOURCE.read_text(encoding="utf-8"))

    def test_compressed_art_and_the_settings_window(self) -> None:
        import vv_fun_patcher_gui as gui
        self.assertFalse(patcher.sharp_picture_hd_compressed())
        try:
            patcher.set_sharp_picture_hd_compressed(True)
            self.assertNotIn(b"HDCompressed", patcher.sharp_picture_ini_text("vv1"))   # only with HD on
            patcher.set_sharp_picture_hd(True, 100, "vv1")
            self.assertTrue(patcher.sharp_picture_ini_text("vv1").endswith(
                f"HD=1\r\nHDMix=100\r\n{patcher.SHARP_PICTURE_HD_COMPRESSED_KEY}=1\r\n".encode("ascii")))
        finally:
            patcher.set_sharp_picture_hd(False)
            patcher.set_sharp_picture_hd_compressed(False)
        args = patcher._parser().parse_args(["dry-run", "x.exe", "--sharp-picture-hd-mix", "60",
                                             "--sharp-picture-hd-compressed"])
        self.assertEqual((args.sharp_picture_hd_mix, args.sharp_picture_hd_compressed), (60, True))
        self.assertEqual(gui.SHARP_PICTURE_HD_COMPRESSED_LABEL, "Compressed art (for weak computers)")
        source = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        # the owner, 2026-12-10: HD off in Default Patches, on (lossless) in Owner's Defaults; compressed off in both
        for method, call in (("_default_fun_patches", "App._set_sharp_picture_hd_defaults(self)"),
                             ("_owners_default_fun_patches", "App._set_sharp_picture_hd_defaults(self, owners=True)")):
            body = source[source.index(f"def {method}("):]
            self.assertIn(call, body[:body.index("\n    def ")])

        class Var:
            def __init__(self, value):
                self.value = value

            def set(self, value):
                self.value = value

            def get(self):
                return self.value

        for owners in (False, True):
            app = types.SimpleNamespace(sharp_picture_hd_var=Var(not owners), sharp_picture_hd_mix_var=Var(30),
                                        sharp_picture_hd_compressed_var=Var(True))
            gui.App._set_sharp_picture_hd_defaults(app, owners=owners)
            self.assertEqual(gui.App._sharp_picture_hd(app), (owners, 100, False))
        # the kit reads the same key
        self.assertEqual(patcher.SHARP_PICTURE_HD_COMPRESSED_KEY, "HDCompressed")
        self.assertIn('L"HDCompressed"', self.HD.read_text(encoding="utf-8"))

    def test_hooks_go_in_all_or_none_and_fills_follow(self) -> None:
        header = self.HD.read_text(encoding="utf-8")
        self.assertIn('#include "../shared/install_sites.h"', header)
        self.assertIn("vvfp_install_sites(sites, 2)", header)
        self.assertNotIn("PAGE_EXECUTE_READWRITE", header)
        self.assertIn('sp_import(module, "SDL_FillRect")', header)
        self.assertIn("ua_filled(", header)

    def test_hook_sites_match_the_stock_games(self) -> None:
        header = self.HD.read_text(encoding="utf-8")
        rows = re.findall(r"\{(0x[0-9A-F]+), (0x[0-9A-F]+), (\d+), (\d+), \{([^}]*)\},\s*\{([^}]*)\}\}", header)
        self.assertEqual(len(rows), 5)
        for game, (load, ex, n1, n2, b1, b2) in zip(GAMES, rows):
            exe = stock(game)
            if not exe.is_file():
                self.skipTest("the stock executables are not on this machine")
            with self.subTest(game=game):
                pe = pefile.PE(str(exe), fast_load=True)
                for va, n, text in ((int(load, 16), int(n1), b1), (int(ex, 16), int(n2), b2)):
                    want = bytes(int(v, 16) for v in text.split(","))
                    self.assertEqual(len(want), n)
                    self.assertEqual(pe.get_data(va - pe.OPTIONAL_HEADER.ImageBase, n), want, hex(va))

    def test_4x_art_block_check_and_fix_plain(self) -> None:
        # the shipped patcher has Pillow only: the plain check moves the same blocks the same way
        import random
        import vv_hd_art
        w, h, k = 5, 6, vv_hd_art.K
        src = bytearray([40, 40, 40, 255] * (w * h))
        src[(0 * w + 4) * 4 + 3] = 0

        def big(buf):
            out = bytearray()
            for y in range(h * k):
                for x in range(w * k):
                    i = ((y // k) * w + x // k) * 4
                    out += buf[i:i + 4]
            return bytes(out)

        good = big(src)
        fixed, off, after = vv_hd_art.check_and_fix_plain(w, h, bytes(src), good)
        self.assertEqual((off, after), (0.0, 0.0))
        self.assertIs(fixed, good)
        bad = bytearray(good)
        for y in range(4, 8):
            for x in range(4, 8):
                bad[(y * w * k + x) * 4:(y * w * k + x) * 4 + 3] = b"\xfa\xfa\xfa"
        fixed, off, after = vv_hd_art.check_and_fix_plain(w, h, bytes(src), bytes(bad))
        self.assertAlmostEqual(off, 1 / 30)
        self.assertEqual(after, 0.0)
        self.assertEqual(fixed[:4 * 4], bytes(bad[:4 * 4]))         # other blocks untouched
        self.assertEqual(vv_hd_art.check_and_fix_plain(w, h, bytes(src), good[:-4])[:2], (None, 1.0))
        with tempfile.TemporaryDirectory() as tmp:          # the skin tone copies are never upscaled
            images = Path(tmp) / "Images"
            images.mkdir()
            for name in ("male_heads.png", "vvfp_skin_03_male_heads.png", "MapX0Y0.jpg", "notes.txt"):
                (images / name).write_bytes(b"x")
            self.assertEqual(set(vv_hd_art.pictures_of(Path(tmp))), {"images/male_heads.png", "images/mapx0y0.jpg"})
        try:
            import numpy as np
        except ImportError:
            return
        rng = random.Random(7)
        for _ in range(20):                                     # numpy and plain agree byte for byte
            w, h = rng.randint(1, 6), rng.randint(1, 6)
            s = bytes(rng.choice((0, 128, 255)) if i % 4 == 3 else rng.randrange(256) for i in range(w * h * 4))
            a = bytes(rng.choice((0, 64, 255)) if i % 4 == 3 else rng.randrange(256) for i in range(w * h * 64))
            want = vv_hd_art.check_and_fix(np.frombuffer(s, np.uint8).reshape(h, w, 4),
                                           np.frombuffer(a, np.uint8).reshape(h * k, w * k, 4))
            got = vv_hd_art.check_and_fix_plain(w, h, s, a)
            self.assertEqual(got[1:], want[1:])
            self.assertEqual(got[0], want[0].tobytes())

    def test_4x_art_block_check_and_fix(self) -> None:
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy is not installed (the plain check is tested above)")
        import vv_hd_art
        src = np.zeros((6, 5, 4), dtype=np.uint8)
        src[..., :3] = 40
        src[..., 3] = 255
        src[0, 4, 3] = 0
        good = np.repeat(np.repeat(src, 4, axis=0), 4, axis=1)
        fixed, off, after = vv_hd_art.check_and_fix(src, good)
        self.assertEqual((off, after), (0.0, 0.0))
        self.assertIs(fixed, good)
        bad = good.copy()
        bad[4:8, 4:8, :3] = 250                            # one block far off its pixel
        fixed, off, after = vv_hd_art.check_and_fix(src, bad)
        self.assertAlmostEqual(off, 1 / 30)
        self.assertEqual(after, 0.0)
        self.assertTrue((fixed[:4, :4] == bad[:4, :4]).all())   # other blocks untouched
        wrong, off, _after = vv_hd_art.check_and_fix(src, good[:20])
        self.assertIsNone(wrong)
        self.assertEqual(off, 1.0)

    def test_skin_data_mask_and_tables(self) -> None:
        import vv_skin_tone_art as art
        spec = {"name": "test_bodies.png", "kind": "bodies", "cell": (2, 2), "front": None, "sex": None, "first": 0}
        skin_rgb = (205, 150, 120, 255)
        px = [skin_rgb, (10, 10, 10, 255), (0, 0, 0, 0), skin_rgb] * 2
        sheet = (4, 2, px)
        with tempfile.TemporaryDirectory() as tmp:
            edits = Path(tmp) / "edits"
            (edits / "test_bodies").mkdir(parents=True)
            layer = [(255, 255, 255, 255) if p == skin_rgb else (0, 0, 0, 0) for p in px]
            art.write_rgba(edits / "test_bodies" / "mask.png", 4, 2, layer)
            share, tables = art.hd_skin_data(1, spec, sheet, [edits], tones=[1, 2])
        self.assertEqual(share, [255 if p == skin_rgb else 0 for p in px])
        self.assertEqual(set(tables), {1, 2})
        for tone in (1, 2):
            rows = [r for cell in tables[tone].values() for r in cell]
            self.assertTrue(rows)
            self.assertTrue(all(tuple(r[:3]) == skin_rgb[:3] for r in rows))
        self.assertNotEqual(tables[1], tables[2])
        # the LUTs: 256 entries a row, one row per cell, each exact pair reproduced at its luminance
        luts = art.hd_luts(spec, sheet, tables)
        self.assertEqual(len(luts[1]), (4 // 2) * (2 // 2))
        for tone in (1, 2):
            for index, row in enumerate(luts[tone]):
                self.assertEqual(len(row), 256)
                cell = tables[tone].get(f"{index % 2},{index // 2}", [])
                for p in cell:
                    self.assertEqual(row[art.luminance(*p[:3])], tuple(p[3:6]))
        self.assertEqual(art.lut_row([]), [(v, v, v) for v in range(256)])
        row = art.lut_row([((0, 0, 0), (10, 20, 30)), ((255, 255, 255), (110, 120, 130))])
        self.assertEqual((row[0], row[255], row[128]), ((10, 20, 30), (110, 120, 130), (60, 70, 80)))
        same = art.lut_row([((100, 100, 100), (0, 0, 0)), ((100, 100, 100), (10, 10, 10))])
        self.assertEqual(same[100], (5, 5, 5))
        self.assertEqual(same[0], (5, 5, 5))   # the ends held flat
        with tempfile.TemporaryDirectory() as tmp:
            images, out = Path(tmp) / "Images", Path(tmp) / "Upscaled Art"
            images.mkdir()
            art.write_rgba(images / "carrying.png", 4, 2, px)
            spec_c = art.spec_named(1, "carrying.png")
            (Path(tmp) / "edits" / "carrying").mkdir(parents=True)
            art.write_rgba(Path(tmp) / "edits" / "carrying" / "mask.png", 4, 2, layer)
            names = art.write_hd_skin_data(1, images, out, [Path(tmp) / "edits"], tones=[3])
            # the kit's contract: beside <sheet>'s 4x art (listing key "images/carrying.png", file key + ".png"),
            # <sheet> = that file's name without ".png"
            from picture_kit import upscaled_art
            art_file = upscaled_art.key("images/carrying.png") + ".png"
            folder, sheet = art_file.rsplit("/", 1)[0], art_file.rsplit("/", 1)[1][:-len(".png")]
            self.assertEqual(art.hd_mask_name("Carrying.png"), f"hd_mask_{sheet}.png")
            self.assertEqual(sorted(names), [f"{folder}/hd_cells_{sheet}.txt", f"{folder}/hd_lut_03_{sheet}.png",
                                             f"{folder}/hd_mask_{sheet}.png"])
            self.assertTrue(all((out / n).is_file() for n in names))
            self.assertEqual((out / folder / f"hd_cells_{sheet}.txt").read_text(),
                             f"{spec_c['cell'][0]} {spec_c['cell'][1]}")
            w, h, _ = art.read_rgba(out / folder / f"hd_lut_03_{sheet}.png")
            self.assertEqual((w, h), (256, 1))
            w, h, mask = art.read_rgba(out / folder / f"hd_mask_{sheet}.png")
            self.assertEqual((w, h), (4, 2))
            self.assertTrue(all(p[0] == p[1] == p[2] == p[3] for p in mask))


def _frame_calls_imports(pe: pefile.PE, frame: int, names: list[str]) -> bool:
    """The DLL's check (vvfp_sharp_picture.c sp_frame_calls), in Python: within the frame routine's first 0x48 bytes,
    calls of thunks `jmp [slot]` of the named imports, in this order."""
    image = pe.get_memory_mapped_image()
    base = pe.OPTIONAL_HEADER.ImageBase
    slots = {imp.name.decode(): imp.address for entry in pe.DIRECTORY_ENTRY_IMPORT
             if entry.dll.decode().casefold() == "sdl2.dll" for imp in entry.imports if imp.name}
    wanted = [slots.get(name) for name in names]
    code = image[frame - base:frame - base + 0x48 + 5]
    found, i = 0, 0
    while i < 0x48 and found < len(wanted):
        if code[i] == 0xE8:
            thunk = (frame + i + 5 + int.from_bytes(code[i + 1:i + 5], "little", signed=True)) & 0xFFFFFFFF
            at = thunk - base
            if image[at:at + 2] == b"\xff\x25" and int.from_bytes(image[at + 2:at + 6], "little") == wanted[found]:
                found += 1
                i += 5
                continue
        i += 1
    return found == len(wanted)


def _calls_of(pe: pefile.PE, name: str) -> list[int]:
    """Every `call thunk` of SDL2.dll's `name` in the executable's code."""
    image = pe.get_memory_mapped_image()
    base = pe.OPTIONAL_HEADER.ImageBase
    slot = next(imp.address for entry in pe.DIRECTORY_ENTRY_IMPORT if entry.dll.decode().casefold() == "sdl2.dll"
                for imp in entry.imports if imp.name and imp.name.decode() == name)
    text = next(s for s in pe.sections if s.Name.startswith(b".text"))
    start, end = text.VirtualAddress, text.VirtualAddress + text.Misc_VirtualSize
    thunks = {base + o for o in range(start, end - 6)
              if image[o:o + 2] == b"\xff\x25" and int.from_bytes(image[o + 2:o + 6], "little") == slot}
    return [base + o for o in range(start, end - 5) if image[o] == 0xE8
            and (base + o + 5 + int.from_bytes(image[o + 1:o + 5], "little", signed=True)) & 0xFFFFFFFF in thunks]


FRAME_IMPORTS = ["SDL_UpdateTexture", "SDL_RenderClear", "SDL_RenderCopy", "SDL_RenderPresent"]


class EveryGamesStockExecutable(unittest.TestCase):
    """docs/4k-filter-design.md section 13: the five games draw through the same frame routine at their own addresses."""

    def test_the_frame_routine_and_the_window(self) -> None:
        present = [game for game in GAMES if stock(game).is_file()]
        if not present:
            self.skipTest("the stock executables are not present")
        for game in present:
            with self.subTest(game=game):
                pe = pefile.PE(str(stock(game)), fast_load=False)
                self.assertTrue(_frame_calls_imports(pe, FRAME[game], FRAME_IMPORTS))
                # one call site of each frame import in the frame routine (the setup's one clear and present aside)
                self.assertEqual(_calls_of(pe, "SDL_UpdateTexture"), [FRAME[game] + 0x15])
                self.assertEqual(_calls_of(pe, "SDL_RenderCopy"), [FRAME[game] + 0x2F])
                self.assertEqual(_calls_of(pe, "SDL_CreateWindow"), [CREATE_WINDOW_CALL[game]])
                # one changed byte in the first call's target (the harness's "refused"): the check refuses
                image = bytearray(pe.get_memory_mapped_image())
                image[FRAME[game] - pe.OPTIONAL_HEADER.ImageBase + 0x16] ^= 0x01
                pe.set_bytes_at_rva(FRAME[game] - pe.OPTIONAL_HEADER.ImageBase + 0x16,
                                    bytes([image[FRAME[game] - pe.OPTIONAL_HEADER.ImageBase + 0x16]]))
                self.assertFalse(_frame_calls_imports(pe, FRAME[game], FRAME_IMPORTS))


@unittest.skipUnless(all(stock(game).is_file() for game in GAMES), "the stock executables are not present")
class BuildAndUnpatch(unittest.TestCase):
    """A stock-mode build of each game with its row ships the companion, bit 24 of the third word and the settings
    file; a build of the same folder again without the row (overwrite) leaves exactly what a build without it has --
    "VVFP Sharp Picture.txt" included (it is one of the setting files the patcher owns, _patcher_owned_companion_keys;
    before this test it was left behind)."""

    @staticmethod
    def _files(folder: Path) -> dict[str, bytes]:
        return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*")
                # the two reports describe each build (its folder and time): not compared
                if p.is_file() and p.name not in ("VVFP Patch Log.json", "VVFP Transparency Log.txt")
                and not p.name.endswith((".patch-log.json", ".transparency.json"))}

    def test_every_game(self) -> None:
        sha = hashlib.sha256(DLL.read_bytes()).hexdigest().upper()
        bit = 1 << patcher.STARTUP_LOADER_COMPANIONS_3.index(DLL_NAME)
        for game in GAMES:
            with self.subTest(game=game), tempfile.TemporaryDirectory(prefix="vvfp_sp_build_") as work:
                base = Path(work)
                (base / "game").mkdir()
                source = base / "game" / stock(game).name
                shutil.copy2(stock(game), source)

                def build(root: Path, ids: list[str], overwrite: bool = False) -> Path:
                    output, _ = patcher.apply_patch(source, patch_mode="stock", overwrite=overwrite,
                                                    fun_patch_ids=ids, output_root=root)
                    return output.parent

                folder = build(base / "out", [f"vv{game}_sharp_picture"])
                files = self._files(folder)
                files_folder = "Virtual Villagers Fun Patcher Files"
                self.assertEqual(hashlib.sha256(files[f"{files_folder}/{DLL_NAME}"]).hexdigest().upper(), sha)
                self.assertEqual(files[f"{files_folder}/{patcher.SHARP_PICTURE_INI}"],
                                 b"; Written by the patcher for Sharp Full Screen Picture (the Picture tab).\r\n"
                                 b"[Sharp Picture]\r\nStyle=ai-4k\r\nStretch=0\r\nStrength=50\r\n")
                self.assertNotIn(f"{files_folder}/{patcher.SHARP_PICTURE_FILE}", files)
                word = int(files[f"{files_folder}/{patcher.MORE_COMPANIONS_CHOICE_FILE}"].decode("ascii"))
                self.assertEqual(word, bit)
                # the stock source is never written
                self.assertEqual(source.read_bytes(), stock(game).read_bytes())

                again = build(base / "out", [], overwrite=True)
                self.assertEqual(again, folder)
                fresh = build(base / "fresh", [])
                self.assertEqual(self._files(again), self._files(fresh))
                self.assertFalse(any(DLL_NAME in name or patcher.SHARP_PICTURE_FILE in name
                                     or patcher.SHARP_PICTURE_INI in name for name in self._files(again)))


@unittest.skipUnless(CL.is_file(), "the 32-bit MSVC toolchain is not installed")
@unittest.skipUnless(sdl2_dll() is not None, "the games' SDL2.dll (2.0.3) is not on this machine")
@unittest.skipUnless(TEST_DLL.is_file() and STOCK.is_file(), "the test build or the stock executable is not present")
class RealSdlAndDirect3D(unittest.TestCase):
    """The game's own frame routine, the games' SDL2.dll and Direct3D (a hidden window)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="vvfp_sp_")
        out = Path(cls.tmp.name)
        cls.exe = out / "sharp_picture_harness.exe"
        build = subprocess.run(
            [str(CL), "/nologo", f"/Fo{out}\\", "/O2", "/MT", "/W4", "/D_CRT_SECURE_NO_WARNINGS",
             "/I", str(VS_TOOLS / "include"), "/I", str(SDK / "Include" / SDK_VERSION / "um"),
             "/I", str(SDK / "Include" / SDK_VERSION / "shared"), "/I", str(SDK / "Include" / SDK_VERSION / "ucrt"),
             str(HARNESS), str(FILTERS), "/link", "/BASE:0x30000000", "/DYNAMICBASE:NO",
             f"/LIBPATH:{VS_TOOLS / 'lib' / 'x86'}", f"/LIBPATH:{SDK / 'Lib' / SDK_VERSION / 'um' / 'x86'}",
             f"/LIBPATH:{SDK / 'Lib' / SDK_VERSION / 'ucrt' / 'x86'}",
             f"/OUT:{cls.exe}", "user32.lib", "gdi32.lib", "shell32.lib", "ole32.lib"],
            capture_output=True, text=True, cwd=out, timeout=600)
        if build.returncode != 0:
            raise AssertionError(build.stdout + build.stderr)
        cls.sdl = out / "sdl"
        cls.sdl.mkdir()
        shutil.copy2(sdl2_dll(), cls.sdl / "SDL2.dll")
        cls.dll = out / TEST_DLL.name
        shutil.copy2(TEST_DLL, cls.dll)
        # A New Believers frame from the game's own art in this repository (1024x768), and an 800x600 frame of A New
        # Home's own map pictures for the four older games; ARGB8888 little-endian.
        from PIL import Image
        vv5 = Image.open(ROOT / "assets" / "candidates" / "vv5_full_mastery" / "provenance" / "VV5Mockup.jpg")
        images = ROOT / "data" / "vv1_visual_mods" / "base" / "Images"
        a, b = (Image.open(images / name).convert("RGB") for name in ("MapX1Y2.jpg", "MapX2Y1.jpg"))
        older = Image.new("RGB", (1024, 1024))
        for (x, y), tile in (((0, 0), a), ((512, 0), b), ((0, 512), b), ((512, 512), a)):
            older.paste(tile, (x, y))
        cls.frames = {}
        for name, image in (("vv5", vv5), ("older", older.crop((0, 0, 800, 600)))):
            red, green, blue = image.convert("RGB").split()
            cls.frames[name] = out / f"frame.{name}.argb"
            cls.frames[name].write_bytes(Image.merge("RGBA", (blue, green, red, Image.new("L", image.size, 255)))
                                         .tobytes())

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def run_harness(self, game: int, *mode: str) -> str:
        frame = self.frames["vv5" if game == 5 else "older"]
        args = [str(self.exe), str(self.sdl), str(stock(game)), str(game), str(self.dll), str(frame),
                str(Path(self.tmp.name) / f"vv{game}"), *mode]
        result = subprocess.run(args, capture_output=True, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("\nFAIL ", "\n" + result.stdout)
        return result.stdout

    def games(self):
        for game in GAMES:
            if stock(game).is_file():
                yield game

    @staticmethod
    def expect(strength: int) -> str:
        """The Strength the kit draws with (the harness's CPU reference mixes Pixel-Sharp in the same way)."""
        return f"expect={strength}"

    def test_bars(self) -> None:
        for game in self.games():
            with self.subTest(game=game):
                # no "Sharp Picture.ini": the AI 4K Filter with black bars at Strength 50
                out = self.run_harness(game, "fixed", self.expect(50))
                self.assertIn("ok installed with the stock SDL 2.0.3 and game", out)
                self.assertRegex(out, r"ok the window opens at 1024x768 times the Windows scaling")
                self.assertRegex(out, r"ok window: the picture is the filter's \(largest difference [0-8]/255")
                self.assertRegex(out, r"ok screen: the picture is the filter's \(largest difference [0-8]/255")
                self.assertIn("ok window: a click on the picture reaches the game", out)

    def test_stretch(self) -> None:
        for game in self.games():
            with self.subTest(game=game):
                out = self.run_harness(game, "fixed", "stretch", self.expect(50))
                self.assertIn("ok window: the picture fills the window (stretch)", out)
                self.assertRegex(out, r"ok screen: the picture is the filter's \(largest difference [0-8]/255")

    def test_pixel_sharp(self) -> None:
        for game in self.games():
            with self.subTest(game=game):
                out = self.run_harness(game, "fixed", "pixel-sharp")
                self.assertRegex(out, r"ok window: the picture is the Pixel-Sharp style's \(largest difference [0-8]/255")

    def test_the_strength(self) -> None:
        """Strength 0, 35 and 100 are drawn as lerp(Pixel-Sharp, AI 4K Filter, Strength / 100); a bad or missing
        Strength= reads as 50 (picture kit v5)."""
        for game in (1, 5):
            for written, drawn in (("0", 0), ("35", 35), ("100", 100), ("abc", 50), ("33", 50), ("", 50)):
                with self.subTest(game=game, strength=written):
                    out = self.run_harness(game, "fixed", f"strength={written}", f"expect={drawn}")
                    self.assertRegex(out, r"ok window: the picture is the filter's \(largest difference [0-8]/255")

    def test_a_changed_frame_routine_installs_nothing(self) -> None:
        for game in self.games():
            with self.subTest(game=game):
                out = self.run_harness(game, "refused")
                self.assertIn("ok nothing installed when the frame routine is not the stock one", out)


if __name__ == "__main__":
    unittest.main()
