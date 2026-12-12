"""The HD shadow renderer (A New Home; the owner's HD renderer spec of 2026-12-11, Phases 2-3):
native/vvfp_sharp_picture/hd_*.h, inside "VVFP Sharp Picture.dll".

* The unit harness native/vvfp_sharp_picture/hd_unit_harness.c: the surface registry (pointer reuse, pinned frees,
  the LRU budget, font variants), source texels at K = 1, 2 and 4, the game's blends against the GPU's (the Ex
  blitter, the blended rectangle and line, the tint, the colored font), the span table, the Ex blitter's scaled
  geometry, SDL_UpperBlit's clip and the game's clips, and the diagonal line.
* The hooked entries (H1-H5, H8): the bytes hd_render.h expects are A New Home's stock bytes, whole instructions
  (when the stock executable is present).
* No debug code ships: the shipped DLL has none of the debug and test build's strings; the test DLL has them.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native" / "vvfp_sharp_picture"
HARNESS = NATIVE / "hd_unit_harness.c"
RENDER = NATIVE / "hd_render.h"
DLL = ROOT / "assets" / "sharp_picture" / "VVFP Sharp Picture.dll"
TEST_DLL = ROOT / "tests" / "test_dlls" / "VVFP Sharp Picture.test.dll"
STOCK_VV1 = ROOT / "research" / "stock-executables" / "Virtual Villagers - A New Home.exe"
VS_TOOLS = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025")
if not VS_TOOLS.is_dir():
    VS_TOOLS = max(VS_TOOLS.parent.glob("14.*"), key=lambda p: tuple(int(n) for n in p.name.split(".")),
                   default=VS_TOOLS)
CL = VS_TOOLS / "bin" / "Hostx64" / "x86" / "cl.exe"
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")
SDK_VERSION = "10.0.26100.0"
DEBUG_STRINGS = ("HD Debug.txt", "VVFP_HD_SHOTS", "VVFP_TEST_DOCUMENTS", "HDDiffEvery", "HD renderer started",
                 "HD Trace.txt", "VVFP_HD_TRACE", "VVFP_HD_TILE")


@unittest.skipUnless(CL.is_file(), "the 32-bit MSVC toolchain is not installed")
class UnitHarness(unittest.TestCase):
    def test_the_harness(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vvfp_hd_") as tmp:
            out = Path(tmp)
            exe = out / "hd_unit_harness.exe"
            build = subprocess.run(
                [str(CL), "/nologo", f"/Fo{out}\\", "/O2", "/W4", "/WX", "/I", str(VS_TOOLS / "include"),
                 "/I", str(SDK / "Include" / SDK_VERSION / "ucrt"), str(HARNESS), "/link",
                 f"/LIBPATH:{VS_TOOLS / 'lib' / 'x86'}", f"/LIBPATH:{SDK / 'Lib' / SDK_VERSION / 'um' / 'x86'}",
                 f"/LIBPATH:{SDK / 'Lib' / SDK_VERSION / 'ucrt' / 'x86'}", f"/OUT:{exe}"],
                capture_output=True, text=True, cwd=out, timeout=600)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=600)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn("ALL PASSED", run.stdout)
        self.assertNotIn("FAIL", run.stdout)
        worst = dict(re.findall(r"^MAX (\w+) (\d+)$", run.stdout, re.M))
        # "within rounding": the GPU's blends at most 2 levels from the game's; the colored font exactly
        self.assertLessEqual(int(worst["ex"]), 2)
        self.assertLessEqual(int(worst["rect"]), 2)
        self.assertLessEqual(int(worst["tint"]), 2)
        self.assertEqual(int(worst["font_tint"]), 0)


class HookedEntries(unittest.TestCase):
    @staticmethod
    def sites() -> list[tuple[int, bytes]]:
        text = RENDER.read_text(encoding="utf-8")
        block = text[text.index("HD_VV1[HD_SITES] = {"):]
        block = block[:block.index("};")]
        found = []
        for va, length, data in re.findall(r"\{(0x[0-9A-Fa-f]+), (\d+), \{([^}]*)\}\}", block):
            raw = bytes(int(b, 16) for b in data.split(","))
            assert len(raw) == int(length)
            found.append((int(va, 16), raw))
        return found

    def test_six_sites(self) -> None:
        self.assertEqual([va for va, _ in self.sites()],
                         [0x40A530, 0x403D70, 0x408C60, 0x403240, 0x403460, 0x402510])

    @unittest.skipUnless(STOCK_VV1.is_file(), "the stock executable is not present")
    def test_the_stock_bytes(self) -> None:
        pe = pefile.PE(str(STOCK_VV1))
        base = pe.OPTIONAL_HEADER.ImageBase
        for va, raw in self.sites():
            with self.subTest(va=hex(va)):
                self.assertEqual(pe.get_data(va - base, len(raw)), raw)


@unittest.skipUnless(DLL.is_file(), "the shipped DLL is not built")
class NoDebugShips(unittest.TestCase):
    def test_strings(self) -> None:
        shipped = DLL.read_bytes()
        for text in DEBUG_STRINGS:
            with self.subTest(text=text):
                self.assertNotIn(text.encode("ascii"), shipped)
                self.assertNotIn(text.encode("utf-16-le"), shipped)
        if TEST_DLL.is_file():
            test = TEST_DLL.read_bytes()
            self.assertTrue(any(t.encode("ascii") in test or t.encode("utf-16-le") in test for t in DEBUG_STRINGS))

    def test_the_log_ships(self) -> None:
        # The owner's "log the choice": the shipped DLL writes HD Graphics Log.txt (start, art not loaded, budget).
        self.assertIn(b"HD Graphics Log.txt", DLL.read_bytes())

    def test_the_test_exports_only_in_the_test_build(self) -> None:
        names = {s.name.decode() for s in pefile.PE(str(DLL)).DIRECTORY_ENTRY_EXPORT.symbols if s.name}
        self.assertIn("VvfpHdOffscreen", names)
        self.assertNotIn("VvfpSharpPictureTestHd", names)


class PatcherPaths(unittest.TestCase):
    """The shared path helper (native/shared/patcher_files.h) refuses an empty leaf: a folder asked for that way was
    never found, so the HD art was never opened (every HD frame drew the original art, smoothed; seams between the
    dialogs' tiles).  The renderer's files are asked for by their own leaf."""

    def test_no_empty_leaf(self) -> None:
        for source in sorted(NATIVE.glob("*.[ch]")):
            text = source.read_text(encoding="utf-8", errors="replace")
            with self.subTest(source=source.name):
                self.assertNotRegex(text, r'vvfp_(patcher|game)_file_path_w\([^;]*,\s*""\s*\)')

    def test_the_art_folder_is_its_own_leaf(self) -> None:
        art = (NATIVE / "hd_art.h").read_text(encoding="utf-8")
        self.assertIn('wsprintfA(sub, "HD Art\\\\%dx", k);', art)
        self.assertIn("vvfp_patcher_file_path_w(hd_art_dir, MAX_PATH, sub)", art)


class TooBigForTheCard(unittest.TestCase):
    """A picture wider or taller than a tile -- the card's largest texture (D3DCAPS9, read when the device is made),
    at most 8,192 -- is drawn from tiles cut on its cells' and glyphs' edges (the cut itself: the unit harness's
    tiles_* checks).  One that cannot be cut keeps its original art, and the HD Graphics Log says so once."""

    ART = NATIVE / "hd_art.h"

    def test_the_tile_size_comes_from_the_device_capped(self) -> None:
        self.assertIn("hd_max_tex = caps.MaxTextureWidth < caps.MaxTextureHeight", RENDER.read_text(encoding="utf-8"))
        self.assertIn("#define HD_TILE_CAP 8192", (NATIVE / "hd_math.h").read_text(encoding="utf-8"))
        art = self.ART.read_text(encoding="utf-8")
        self.assertIn("tile_max = (int)(hd_max_tex < HD_TILE_CAP ? hd_max_tex : HD_TILE_CAP)", art)

    def test_cuts_avoid_cells_and_glyphs_with_their_gutters(self) -> None:
        art = self.ART.read_text(encoding="utf-8")
        boxes = art[art.index("static int hd_art_boxes("):art.index("static hd_art_tiles *hd_art_plan_tiles(")]
        self.assertIn("int stride = (axis ? e->ch : e->cw) * k + 2 * g;", boxes)
        self.assertIn("(*lo)[i] = t0 - g;", boxes)
        self.assertIn("(*hi)[i] = t0 + len * k + g;", boxes)

    def test_a_picture_that_cannot_be_cut_is_refused_and_logged_once(self) -> None:
        art = self.ART.read_text(encoding="utf-8")
        start = art.index("static int hd_art_upload(")
        body = art[start:art.index("wsprintfW(wpath", start)]
        self.assertIn("tiles = hd_art_plan_tiles(e, s->name, hd_scale, tile_max);", body)
        self.assertIn("if (tiles == NULL) e->state = -1;", body)   # once: the entry is off for the session

    def test_each_tile_is_its_own_texture_and_counted(self) -> None:
        art = self.ART.read_text(encoding="utf-8")
        self.assertIn("else bytes += (unsigned int)(w * h * 4);", art)
        self.assertIn("s->tiles = tiles;", art)
        release = RENDER.read_text(encoding="utf-8")
        self.assertIn("hd_art_tiles_free(s->tiles);", release)

    def test_the_draw_picks_the_tile_holding_the_piece(self) -> None:
        art = self.ART.read_text(encoding="utf-8")
        draw = art[art.index("static void hd_art_draw("):]
        self.assertIn("hd_tile_of(tl->cx, tl->nx, (ox))", draw)
        self.assertIn("hd_set_source(ps, tl->tex[cur], tw, th, filter);", draw)

    def test_the_messages_ship(self) -> None:
        shipped = DLL.read_bytes()
        self.assertIn(b"cannot be cut into tiles", shipped)
        self.assertIn(b"is drawn from %d x %d tiles", shipped)


if __name__ == "__main__":
    unittest.main()
