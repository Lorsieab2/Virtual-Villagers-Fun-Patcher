"""Sharp Full Screen Picture (AI 4K Filter) (all five games; the owner, 2026-11-26/27, and 2026-12-03: "in all games"):
"VVFP Sharp Picture.dll".

* The rows vv1..vv5_sharp_picture: off by default (Owner's Defaults ticks them), say to use them with Fix Vanilla Bugs,
  ship the one DLL pinned, started from the third word (bit 24; bit 23 is #898's Statue Honoring); their Settings
  window: black bars (default) or stretch.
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

import hashlib
import json
import os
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
        self.assertIn("Off by default and in Owner's Defaults.", " ".join(lines[5]))

    def test_off_by_default_and_in_owners_defaults_in_every_game(self) -> None:
        """The owner (2026-11-27: "off by default"; 2026-12-08: "Turn the 4k filter off in defaults and in owners
        defaults for all games please. But keep the big windows patch"): every game's row off in Default Patches and
        in Owner's Defaults; Select All is unchanged (it still ticks it); Big Game Window stays on in both."""
        import vv_fun_patcher_gui as gui
        for game in GAMES:
            patch_id = f"vv{game}_sharp_picture"
            with self.subTest(patch_id):
                self.assertIn(patch_id, gui.SHARP_PICTURE_IDS)
                self.assertFalse(gui.default_fun_patch_selection(patch_id))
                self.assertFalse(gui.owners_default_fun_patch_selection(patch_id))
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
            # Owner's Defaults leaves it off too (the owner, 2026-12-08); Select All still ticks it.
            self.assertIn(patch_id, gui.OWNERS_DEFAULT_OFF_FUN_PATCH_IDS)
            self.assertNotIn(patch_id, gui.SELECT_ALL_OFF_FUN_PATCH_IDS)
        self.assertIn(f'"assets/sharp_picture/{DLL_NAME}",', (ROOT / "scripts" / "build_release.py").read_text(
            encoding="utf-8"))


class TheSettings(unittest.TestCase):
    """Black bars or stretch (the owner, 2026-11-27): the row's Settings window, the file beside the companion."""

    def tearDown(self) -> None:
        patcher.set_sharp_picture_fit("bars")

    def test_the_settings_window(self) -> None:
        import vv_fun_patcher_gui as gui
        self.assertEqual(gui.PATCH_SETTINGS_ROWS["sharp_picture"], ("_fill_sharp_picture_settings",
                                                                     ("sharp_picture_fit",)))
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
        for fit, game in [(fit, game) for fit in ("bars", "stretch") for game in GAMES]:
            row = rows[f"vv{game}_sharp_picture"]
            with self.subTest(fit=fit, game=game), tempfile.TemporaryDirectory() as folder:
                patcher.set_sharp_picture_fit(fit)
                patcher._write_sharp_picture_choice(Path(folder), [row])
                written = list(Path(folder).rglob(patcher.SHARP_PICTURE_FILE))
                self.assertEqual(len(written), 1)
                self.assertEqual(written[0].read_text(encoding="ascii"), fit + "\n")
                self.assertEqual(written[0].parent.name, "Virtual Villagers Fun Patcher Files")
        with tempfile.TemporaryDirectory() as folder:   # a build without the row writes nothing
            patcher._write_sharp_picture_choice(Path(folder), [])
            self.assertEqual(list(Path(folder).rglob("*")), [])
        self.assertIn(patcher.SHARP_PICTURE_FILE, (ROOT / "src" / "patcher_files.py").read_text(encoding="utf-8"))
        args = patcher._parser().parse_args(["dry-run", "x.exe", "--sharp-picture-fit", "stretch"])
        self.assertEqual(args.sharp_picture_fit, "stretch")
        # the companion reads "stretch", anything else is bars
        self.assertIn('g_stretch = strstr(text, "stretch") != NULL;', SOURCE.read_text(encoding="utf-8"))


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
                              "VvfpSharpPictureTestPicture", "VvfpSharpPictureTestUseModule"})

    def test_the_source(self) -> None:
        text = SOURCE.read_text(encoding="utf-8")
        for never in ("WriteProcessMemory", "VirtualAlloc", "WriteFile", "OutputDebugString", "printf",
                      "MessageBox", "SetWindowsHookEx"):
            self.assertNotIn(never, text)
        self.assertEqual(text.count("VirtualProtect("), 2)
        self.assertEqual(text.count("sp_set("), 6)   # the definition and five entries
        self.assertIn('"SDL_CreateWindow"', text)
        self.assertIn('GetModuleHandleW(L"d3d9.dll")', text)
        self.assertNotIn("LoadLibrary", text)
        self.assertNotIn("LoadLibrary", text)
        self.assertIn("D3DCREATE_FPU_PRESERVE", text)
        self.assertIn("#define SP_LATE_MS 20.0", text)
        # the shaders: one source for the build (fxc) and the research prototype's algorithm
        hlsl = (NATIVE / "sharp_picture.hlsl").read_text(encoding="utf-8")
        for entry in ("ed_step1", "ed_step2", "fit_rows", "fit_columns", "vs_quad"):
            self.assertIn(f"{entry}(", hlsl)
            self.assertIn(f'#include "sharp_picture_{entry}.h"', text)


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
                self.assertEqual(files[f"{files_folder}/{patcher.SHARP_PICTURE_FILE}"], b"bars\n")
                word = int(files[f"{files_folder}/{patcher.MORE_COMPANIONS_CHOICE_FILE}"].decode("ascii"))
                self.assertEqual(word, bit)
                # the stock source is never written
                self.assertEqual(source.read_bytes(), stock(game).read_bytes())

                again = build(base / "out", [], overwrite=True)
                self.assertEqual(again, folder)
                fresh = build(base / "fresh", [])
                self.assertEqual(self._files(again), self._files(fresh))
                self.assertFalse(any(DLL_NAME in name or patcher.SHARP_PICTURE_FILE in name
                                     for name in self._files(again)))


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

    def test_bars(self) -> None:
        for game in self.games():
            with self.subTest(game=game):
                out = self.run_harness(game, "fixed")
                self.assertIn("ok installed with the stock SDL 2.0.3 and game", out)
                self.assertRegex(out, r"ok the window opens at 1024x768 times the Windows scaling")
                self.assertRegex(out, r"ok window: the picture is the filter's \(largest difference [0-8]/255")
                self.assertRegex(out, r"ok screen: the picture is the filter's \(largest difference [0-8]/255")
                self.assertIn("ok window: a click on the picture reaches the game", out)

    def test_stretch(self) -> None:
        for game in self.games():
            with self.subTest(game=game):
                out = self.run_harness(game, "fixed", "stretch")
                self.assertIn("ok window: the picture fills the window (stretch)", out)
                self.assertRegex(out, r"ok screen: the picture is the filter's \(largest difference [0-8]/255")

    def test_a_changed_frame_routine_installs_nothing(self) -> None:
        for game in self.games():
            with self.subTest(game=game):
                out = self.run_harness(game, "refused")
                self.assertIn("ok nothing installed when the frame routine is not the stock one", out)


if __name__ == "__main__":
    unittest.main()
