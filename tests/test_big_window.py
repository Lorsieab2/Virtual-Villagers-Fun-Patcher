"""Big Game Window (A New Home, The Lost Children, The Secret City, The Tree of Life; the owner, 2026-12-05: "I want
that for all games!!" and, with the AI 4K Filter off, "Always big"): "VVFP Big Window.dll".

* The rows vv1..vv4_big_window: on by default, in Owner's Defaults and Select All; say in bold that they need Fix
  Vanilla Bugs (and what happens without it), and how they meet the AI 4K Filter; ship the one DLL pinned, started from
  the third word (bit 26: after Window Restore, bit 20, which starts the full screen mouse fix, and after the 4K
  filter, bit 24).  New Believers has no row: its own window is already 1024x768.
* Each game's stock executable (when present): its one SDL_CreateWindow call, which the DLL checks; a stock-mode build
  with the row ships the DLL and the third word's bit 26, and a build without it again leaves no trace of it (the
  unpatch round trip).
* The DLL: its exports, its imports, one import entry written, no file read or written, no debug output.
* The harness native/vvfp_big_window/big_window_harness.c (with the games' SDL2.dll, when present): with the full
  screen mouse fix, the window opens at 1024x768 (or what the screen's work area holds), the minimum size stays the
  picture's, the game reads the mouse exactly where SDL's own events put it, and full screen comes back to that size;
  without the mouse fix, in New Believers, and when the AI 4K Filter has the SDL_CreateWindow entry, nothing installs.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_fun_patcher as patcher  # noqa: E402
from test_sharp_picture import CL, SDK, SDK_VERSION, VS_TOOLS, _calls_of, sdl2_dll, stock  # noqa: E402

DLL_NAME = "VVFP Big Window.dll"
DLL = ROOT / "assets" / "big_window" / DLL_NAME
TEST_DLL = ROOT / "tests" / "test_dlls" / "VVFP Big Window.test.dll"
MOUSE_TEST_DLL = ROOT / "tests" / "test_dlls" / "VVFP Fullscreen Mouse.test.dll"
NATIVE = ROOT / "native" / "vvfp_big_window"
SOURCE = NATIVE / "vvfp_big_window.c"
HARNESS = NATIVE / "big_window_harness.c"
GAMES = (1, 2, 3, 4)
# The window setup's one SDL_CreateWindow call (docs/4k-filter-design.md section 13).
CREATE_WINDOW_CALL = {1: 0x40846A, 2: 0x4086FA, 3: 0x408D2A, 4: 0x408592, 5: 0x408572}


def row_path(game: int) -> Path:
    return ROOT / "data" / f"vv{game}_big_window_feature.json"


class TheRow(unittest.TestCase):
    def test_the_row_in_four_games(self) -> None:
        sha = hashlib.sha256(DLL.read_bytes()).hexdigest().upper()
        first = json.loads(row_path(1).read_text(encoding="utf-8"))
        for game in GAMES:
            with self.subTest(game=game):
                row = json.loads(row_path(game).read_text(encoding="utf-8"))
                self.assertEqual(row["id"], f"vv{game}_big_window")
                self.assertEqual(row["game_id"], f"vv{game}")
                self.assertEqual(row["name"], "Big Game Window")
                self.assertEqual(row["dependencies"], [])
                self.assertEqual(row["description"], first["description"])
                for bold in ("**Needs Fix Vanilla Bugs**", "**without it the window keeps its normal size.**",
                             "**With Sharp Full Screen Picture (AI 4K Filter), the filter sizes the window itself**",
                             "**On a screen too small for it, the window opens at the biggest size that fits.**"):
                    self.assertIn(bold, row["description"])
                self.assertIn("1024x768", row["description"])
                self.assertEqual(row["companion_files"], [{"source": f"assets/big_window/{DLL_NAME}",
                                                           "destination": DLL_NAME, "sha256": sha}])
                self.assertEqual(row["patches"], [])
                self.assertIn(f"its one call, 0x{CREATE_WINDOW_CALL[game]:X}", " ".join(row["behavior_changes"]))
        # the generator writes these four files and no other: New Believers' window is already 1024x768
        self.assertEqual(sorted(p.name for p in (ROOT / "data").glob("vv*_big_window_feature.json")),
                         [row_path(game).name for game in GAMES])
        self.assertEqual(patcher.BIG_WINDOW_GAMES, GAMES)
        ids = {p.id for p in patcher.load_public_fun_patches() if p.id.endswith("_big_window")}
        self.assertEqual(ids, {f"vv{game}_big_window" for game in GAMES})
        release = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        for game in GAMES:
            self.assertIn(f'"data/vv{game}_big_window_feature.json",', release)
        self.assertIn(f'"assets/big_window/{DLL_NAME}",', release)

    def test_the_guide_and_the_readme(self) -> None:
        import vv_how_to_use
        lines = {game: vv_how_to_use.guide_lines()[vv_how_to_use.patch_key(f"vv{game}_big_window")]
                 for game in GAMES}
        for game in GAMES:
            self.assertEqual(lines[game], lines[1])
        self.assertIn("Keep Fix Vanilla Bugs on with it", " ".join(lines[1]))
        self.assertIn("On by default and in Owner's Defaults.", " ".join(lines[1]))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        section = readme[readme.index("## What's new in v1.35.103"):readme.index("## What's new in v1.35.102")]
        self.assertIn("**Big Game Window**", section)

    def test_on_by_default_in_owners_defaults_and_select_all(self) -> None:
        """The owner (2026-12-05): "Always big" -- Default Patches, Owner's Defaults and Select All all tick it."""
        import vv_fun_patcher_gui as gui
        for game in GAMES:
            patch_id = f"vv{game}_big_window"
            with self.subTest(patch_id):
                self.assertTrue(gui.default_fun_patch_selection(patch_id))
                self.assertTrue(gui.owners_default_fun_patch_selection(patch_id))
                self.assertTrue(gui.select_all_fun_patch_selection(patch_id))
                self.assertNotIn(gui.MANUALLY_ON, gui.row_description(
                    next(p for p in patcher.load_public_fun_patches() if p.id == patch_id)))

    def test_third_word_bit_26_after_window_restore_and_the_4k_filter(self) -> None:
        names = patcher.STARTUP_LOADER_COMPANIONS_3
        self.assertEqual(names.index(DLL_NAME), 26)
        # started after the companion that starts the mouse fix, and after the AI 4K Filter
        self.assertLess(names.index("VVFP Window Restore.dll"), names.index(DLL_NAME))
        self.assertLess(names.index("VVFP Sharp Picture.dll"), names.index(DLL_NAME))
        header = (ROOT / "native" / "shared" / "startup_companions_3.h").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'^\s+"(VVFP [^"]+\.dll)",', header, re.M), list(names))


class TheDll(unittest.TestCase):
    def test_exports_and_imports(self) -> None:
        pe = pefile.PE(str(DLL))
        self.assertEqual({s.name.decode() for s in pe.DIRECTORY_ENTRY_EXPORT.symbols if s.name},
                         {"VvfpStartup", "VvfpBigWindowInstalled"})
        self.assertLessEqual({e.dll.decode().upper() for e in pe.DIRECTORY_ENTRY_IMPORT},
                             {"KERNEL32.DLL", "USER32.DLL"})
        if TEST_DLL.is_file():
            test = pefile.PE(str(TEST_DLL))
            self.assertEqual({s.name.decode() for s in test.DIRECTORY_ENTRY_EXPORT.symbols if s.name},
                             {"VvfpStartup", "VvfpBigWindowInstalled", "VvfpBigWindowTestUseModule"})

    def test_the_source(self) -> None:
        text = SOURCE.read_text(encoding="utf-8")
        for never in ("WriteProcessMemory", "VirtualAlloc", "CreateFile", "WriteFile", "OutputDebugString", "printf",
                      "MessageBox", "SetWindowsHookEx", "LoadLibrary", "SetProcessDpiAwareness",
                      "SetProcessDPIAware"):
            self.assertNotIn(never, text)
        self.assertEqual(text.count("VirtualProtect("), 2)   # one entry: made writable, then put back
        self.assertIn('bw_import(module, "SDL_CreateWindow")', text)
        self.assertIn('GetModuleHandleA("VVFP Fullscreen Mouse.dll")', text)
        self.assertIn('"VvfpFullscreenMouseInstalled"', text)
        self.assertIn("#define BW_WINDOW_W 1024", text)
        self.assertIn("#define BW_WINDOW_H 768", text)
        for game, call in CREATE_WINDOW_CALL.items():
            self.assertIn(f"{{0x{call:X}, ", text, game)


class EveryGamesStockExecutable(unittest.TestCase):
    def test_the_one_create_window_call(self) -> None:
        present = [game for game in (*GAMES, 5) if stock(game).is_file()]
        if not present:
            self.skipTest("the stock executables are not present")
        for game in present:
            with self.subTest(game=game):
                pe = pefile.PE(str(stock(game)), fast_load=False)
                self.assertEqual(_calls_of(pe, "SDL_CreateWindow"), [CREATE_WINDOW_CALL[game]])


@unittest.skipUnless(all(stock(game).is_file() for game in GAMES), "the stock executables are not present")
class BuildAndUnpatch(unittest.TestCase):
    """A stock-mode build of each game with its row ships the companion and bit 26 of the third word; a build of the
    same folder again without the row (overwrite) leaves exactly what a build without it has."""

    @staticmethod
    def _files(folder: Path) -> dict[str, bytes]:
        return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*")
                if p.is_file() and p.name not in ("VVFP Patch Log.json", "VVFP Transparency Log.txt")
                and not p.name.endswith((".patch-log.json", ".transparency.json"))}

    def test_every_game(self) -> None:
        sha = hashlib.sha256(DLL.read_bytes()).hexdigest().upper()
        bit = 1 << patcher.STARTUP_LOADER_COMPANIONS_3.index(DLL_NAME)
        for game in GAMES:
            with self.subTest(game=game), tempfile.TemporaryDirectory(prefix="vvfp_bw_build_") as work:
                base = Path(work)
                (base / "game").mkdir()
                source = base / "game" / stock(game).name
                shutil.copy2(stock(game), source)

                def build(root: Path, ids: list[str], overwrite: bool = False) -> Path:
                    output, _ = patcher.apply_patch(source, patch_mode="stock", overwrite=overwrite,
                                                    fun_patch_ids=ids, output_root=root)
                    return output.parent

                folder = build(base / "out", [f"vv{game}_big_window"])
                files = self._files(folder)
                files_folder = "Virtual Villagers Fun Patcher Files"
                self.assertEqual(hashlib.sha256(files[f"{files_folder}/{DLL_NAME}"]).hexdigest().upper(), sha)
                word = int(files[f"{files_folder}/{patcher.MORE_COMPANIONS_CHOICE_FILE}"].decode("ascii"))
                self.assertEqual(word, bit)
                self.assertEqual(source.read_bytes(), stock(game).read_bytes())   # the source is never written

                again = build(base / "out", [], overwrite=True)
                self.assertEqual(again, folder)
                fresh = build(base / "fresh", [])
                self.assertEqual(self._files(again), self._files(fresh))
                self.assertFalse(any(DLL_NAME in name for name in self._files(again)))


@unittest.skipUnless(CL.is_file(), "the 32-bit MSVC toolchain is not installed")
@unittest.skipUnless(sdl2_dll() is not None, "the games' SDL2.dll (2.0.3) is not on this machine")
@unittest.skipUnless(TEST_DLL.is_file() and MOUSE_TEST_DLL.is_file(), "the test builds are not present")
class RealSdl(unittest.TestCase):
    """The game's own executable, the games' SDL2.dll, the full screen mouse fix, a private desktop."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="vvfp_bw_")
        out = Path(cls.tmp.name)
        cls.exe = out / "big_window_harness.exe"
        build = subprocess.run(
            [str(CL), "/nologo", f"/Fo{out}\\", "/O2", "/MT", "/W4", "/D_CRT_SECURE_NO_WARNINGS",
             "/I", str(VS_TOOLS / "include"), "/I", str(SDK / "Include" / SDK_VERSION / "um"),
             "/I", str(SDK / "Include" / SDK_VERSION / "shared"), "/I", str(SDK / "Include" / SDK_VERSION / "ucrt"),
             str(HARNESS), "/link", "/BASE:0x30000000", "/DYNAMICBASE:NO",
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
        # the mouse fix's test build under the shipped name, as the companion looks for it
        (out / "mouse").mkdir()
        cls.mouse = out / "mouse" / "VVFP Fullscreen Mouse.dll"
        shutil.copy2(MOUSE_TEST_DLL, cls.mouse)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def run_harness(self, game: int, mouse: bool, mode: str) -> str:
        args = [str(self.exe), str(self.sdl), str(stock(game)), str(game), str(self.dll),
                str(self.mouse) if mouse else "none", mode]
        result = subprocess.run(args, capture_output=True, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("\nFAIL ", "\n" + result.stdout)
        return result.stdout

    def present(self, games):
        return [game for game in games if stock(game).is_file()]

    def test_big_with_the_mouse_fix(self) -> None:
        for game in self.present(GAMES):
            with self.subTest(game=game):
                out = self.run_harness(game, True, "big")
                self.assertIn("ok installed with the stock SDL 2.0.3 and game and the mouse fix", out)
                self.assertRegex(out, r"ok the window opens at \d+x\d+ \(New Believers' size")
                self.assertIn("ok the minimum size is still the picture's (800x600)", out)
                self.assertRegex(out, r"ok the game reads the picture's pixel under the pointer, exactly")
                self.assertRegex(out, r"ok back from full screen: the window is \d+x\d+ again")

    def test_nothing_without_the_mouse_fix(self) -> None:
        for game in self.present(GAMES):
            with self.subTest(game=game):
                out = self.run_harness(game, False, "big")
                self.assertIn("ok without the full screen mouse fix (Fix Vanilla Bugs): nothing installed", out)
                self.assertIn("ok the window opens at 800x600 (the game's own size)", out)

    def test_nothing_in_new_believers(self) -> None:
        for game in self.present((5,)):
            out = self.run_harness(game, True, "big")
            self.assertIn("ok New Believers: nothing installed (its window is already 1024x768)", out)

    def test_nothing_when_the_4k_filter_has_the_entry(self) -> None:
        for game in self.present(GAMES):
            with self.subTest(game=game):
                out = self.run_harness(game, True, "taken")
                self.assertIn("ok nothing installed when the game's SDL_CreateWindow entry is already someone else's",
                              out)
                self.assertIn("ok the window opens at 800x600 (the game's own size)", out)


if __name__ == "__main__":
    unittest.main()
