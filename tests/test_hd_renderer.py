"""The HD shadow renderer (the games in HD_MAPS; the owner's HD renderer spec of 2026-12-11, Phases 2-3):
native/vvfp_sharp_picture/hd_*.h, inside "VVFP Sharp Picture.dll".

* The unit harness native/vvfp_sharp_picture/hd_unit_harness.c: the surface registry (pointer reuse, pinned frees,
  the LRU budget, font variants), source texels at K = 1, 2 and 4, the game's blends against the GPU's (the Ex
  blitter, the blended rectangle and line, the tint, the colored font), the span table, the Ex blitter's scaled
  geometry, SDL_UpperBlit's clip and the game's clips, the diagonal line, and The Secret City's fading line (its
  pixels and alphas against the stock routine run in unicorn) and raw copy.
* The hooked entries (H1-H5, H8) of each game in HD_MAPS: the bytes hd_render.h expects are the game's stock bytes,
  whole instructions, and its SDL_CreateRGBSurface caller ranges hold those calls (when the stock executable is
  present); the patcher's HD games are HD_MAPS's, each with its 2x and 4x art.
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
GAME_TITLES = {1: "A New Home", 2: "The Lost Children", 3: "The Secret City", 4: "The Tree of Life", 5: "New Believers"}
VS_TOOLS = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025")
if not VS_TOOLS.is_dir():
    VS_TOOLS = max(VS_TOOLS.parent.glob("14.*"), key=lambda p: tuple(int(n) for n in p.name.split(".")),
                   default=VS_TOOLS)
CL = VS_TOOLS / "bin" / "Hostx64" / "x86" / "cl.exe"
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")
SDK_VERSION = "10.0.26100.0"
DEBUG_STRINGS = ("HD Debug.txt", "VVFP_HD_SHOTS", "VVFP_TEST_DOCUMENTS", "HDDiffEvery", "HD renderer started",
                 "HD Trace.txt", "VVFP_HD_TRACE", "VVFP_HD_TILE")


def _build_harness(test: unittest.TestCase, out: Path) -> Path:
    exe = out / "hd_unit_harness.exe"
    build = subprocess.run(
        [str(CL), "/nologo", f"/Fo{out}\\", "/O2", "/W4", "/WX", "/I", str(VS_TOOLS / "include"),
         "/I", str(SDK / "Include" / SDK_VERSION / "ucrt"), str(HARNESS), "/link",
         f"/LIBPATH:{VS_TOOLS / 'lib' / 'x86'}", f"/LIBPATH:{SDK / 'Lib' / SDK_VERSION / 'um' / 'x86'}",
         f"/LIBPATH:{SDK / 'Lib' / SDK_VERSION / 'ucrt' / 'x86'}", f"/OUT:{exe}"],
        capture_output=True, text=True, cwd=out, timeout=600)
    test.assertEqual(build.returncode, 0, build.stdout + build.stderr)
    return exe


@unittest.skipUnless(CL.is_file(), "the 32-bit MSVC toolchain is not installed")
class UnitHarness(unittest.TestCase):
    def test_a_vf_sized_sheet_installs_as_tile_files_the_dll_reads_one_at_a_time(self) -> None:
        """A synthetic 4x sheet the size of VF1's female_bodies (11,904 x 18,600: 16 x 25 cells of 185 x 185 with
        2-texel gutters) and a 14,024-wide font: the packager installs both as tile files cut on cell and glyph edges,
        and the DLL's own index reader (hd_index.h, in the 32-bit harness) finds whole grids of tiles of at most
        4,096 a side -- at most 64 MB decoded at a time, never the 885 MB sheet."""
        import hashlib
        import json
        import sys
        sys.path.insert(0, str(ROOT / "src"))
        import package_hd_art
        from PIL import Image
        with tempfile.TemporaryDirectory(prefix="vvfp_hd_") as tmp:
            out = Path(tmp)
            exe = _build_harness(self, out)
            art, game, dest = out / "art", out / "game", out / "dest"
            (game / "Images").mkdir(parents=True)
            art.mkdir()
            pictures = []
            sheet = Image.new("RGBA", (11904, 18600), (120, 80, 40, 255))
            for c in range(16):                        # each cell's own color, so a wrong crop would show
                sheet.paste((c * 15, 200, 25 * 4, 255), (c * 744, 0, c * 744 + 744, 744))
            sheet.save(art / "Images__female_bodies.png.png", compress_level=1)
            del sheet
            font = Image.new("RGBA", (14024, 104), (255, 255, 255, 0))
            font.save(art / "Images__wide_font.png.png", compress_level=1)
            # a wide strip the shape of VV5's 4x Top-Waterfall.png (42,600 x 1,540): 25 frames of 425 x 384
            Image.new("RGBA", (42600, 1540), (40, 90, 160, 255)).save(art / "Images__Top-Waterfall.png.png",
                                                                       compress_level=1)
            glyphs, x = [], 0
            for i in range(200):
                w = 5 + (i * 7) % 26
                if x + 2 + w * 4 + 2 > 14024:
                    break
                glyphs.append({"code": 32 + i, "logical": [x // 4, 0, x // 4 + w, 25],
                               "texels": [x + 2, 2, x + 2 + w * 4, 102], "advance": w + 1})
                x += w * 4 + 4
            for source, file, extra in (
                    ("Images/female_bodies.png", "Images__female_bodies.png.png",
                     {"kind": "grid", "logical_w": 2960, "logical_h": 4625, "texture_w": 11904, "texture_h": 18600,
                      "cell_w": 185, "cell_h": 185, "cols": 16, "rows": 25, "gutter": 2}),
                    ("Images/wide_font.png", "Images__wide_font.png.png",
                     {"kind": "glyphs", "logical_w": 3506, "logical_h": 26, "texture_w": 14024, "texture_h": 104,
                      "cell_w": 3506, "cell_h": 26, "cols": 1, "rows": 1, "gutter": 2, "glyphs": glyphs}),
                    ("Images/Top-Waterfall.png", "Images__Top-Waterfall.png.png",
                     {"kind": "grid", "logical_w": 10625, "logical_h": 384, "texture_w": 42600, "texture_h": 1540,
                      "cell_w": 425, "cell_h": 384, "cols": 25, "rows": 1, "gutter": 2})):
                original = b"original " + source.encode()
                (game / source).write_bytes(original)
                pictures.append(dict(extra, file=file, source=source, scale=4,
                                     source_sha256=hashlib.sha256(original).hexdigest(),
                                     png_sha256=package_hd_art._sha256(art / file)))
            (art / "listing.json").write_text(json.dumps({"format": package_hd_art.FORMAT, "version": 1,
                                                          "game": "vf1", "scale": 4, "pictures": pictures}))
            result = package_hd_art.install(art, game, dest)
            self.assertEqual((result["pictures"], result["damaged"]), (3, []))
            self.assertFalse((dest / "Images__female_bodies.png.png").exists())    # never the whole sheet
            self.assertFalse((dest / "Images__wide_font.png.png").exists())
            self.assertFalse((dest / "Images__Top-Waterfall.png.png").exists())
            with Image.open(dest / "Images__female_bodies.png.tile00_01.png") as tile:   # cell 5's color, at x 0
                self.assertEqual(tile.getpixel((0, 0)), (75, 200, 100, 255))
            run = subprocess.run([str(exe), str(dest)], capture_output=True, text=True, timeout=600)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn("TILED female_bodies.png 11904x18600 4 x 5", run.stdout)
        self.assertIn("TILED wide_font.png 14024x104 4 x 1", run.stdout)
        self.assertIn("TILED top-waterfall.png 42600x1540 13 x 1", run.stdout)   # 2 frames (3,408 texels) a tile
        self.assertLessEqual(int(re.search(r"^MAX tile_decode_bytes (\d+)$", run.stdout, re.M).group(1)), 64 << 20)

    def test_the_harness(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vvfp_hd_") as tmp:
            out = Path(tmp)
            exe = _build_harness(self, out)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=600)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn("ALL PASSED", run.stdout)
        self.assertNotIn("FAIL", run.stdout)
        worst = dict(re.findall(r"^MAX (\w+) (\d+)$", run.stdout, re.M))
        # the Ex blitter exactly (ps_ex, ps_box: eight layers stay the game's, where an exact blend gains 3 or more);
        # "within rounding": the other blends at most 2 levels from the game's; the colored font exactly
        self.assertEqual(int(worst["ex"]), 0)
        self.assertGreaterEqual(int(worst["ex_layers_before"]), 3)
        self.assertIn("PASS blend_ex_layers", run.stdout)
        self.assertLessEqual(int(worst["rect"]), 2)
        self.assertLessEqual(int(worst["tint"]), 2)
        self.assertEqual(int(worst["font_tint"]), 0)
        # the filter on the HD picture: Strength 0 no filter, 100 the filter alone (hd_fit_strength, hd_fit_single_pass)
        for name in ("fit_strength_0_is_no_filter", "fit_strength_100_is_the_filter_alone",
                     "fit_strength_between_is_its_share", "fit_pixel_sharp_below_target_is_the_fit",
                     "fit_single_pass_rules"):
            self.assertIn(f"PASS {name}", run.stdout)
        # a frame with far more scaled draws than a tiny span table: none left out (EveryScaledDrawGetsItsSpans)
        self.assertIn("PASS span_table_never_full", run.stdout)
        self._the_fading_lines_are_the_games(run.stdout)

    def _the_fading_lines_are_the_games(self, stdout: str) -> None:
        """The Secret City's fading line 0x403D20 (the rain), and The Tree of Life's 0x404280 and New Believers'
        0x404210 (the weather's streaks), each stock routine run in unicorn on an 800 x 600 screen of varied pixels,
        against the harness's pixels and alphas (hd_ramp_points) blended the game's way: every byte of the screen the
        same, for lines steep and shallow, up and down, fading up, down and flat."""
        for game, ramp in ((3, 0x403D20), (4, 0x404280), (5, 0x404210)):
            with self.subTest(game=game):
                self._the_fading_lines_are_the_game_s(stdout, game, ramp)

    def _the_fading_lines_are_the_game_s(self, stdout: str, game: int, RAMP: int) -> None:
        exe = STOCK_VV1.parent / f"Virtual Villagers - {GAME_TITLES[game]}.exe"
        try:
            from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc
            from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP, UC_X86_REG_ESP,
                                           UC_X86_REG_FPCW)
        except ImportError:
            self.skipTest("unicorn is not installed")
        if not exe.is_file():
            self.skipTest(f"the stock {GAME_TITLES[game]} is not present")
        import random
        import struct
        lines = {int(m[0]): (tuple(int(v) for v in m[1:5]), float(m[5]), float(m[6]))
                 for m in re.findall(r"^RAMPLINE (\d+) (-?\d+) (-?\d+) (-?\d+) (-?\d+) (\S+) (\S+)$", stdout, re.M)}
        points: dict[int, list[tuple[int, int, int]]] = {}
        for i, x, y, a in re.findall(r"^RAMP (\d+) (-?\d+) (-?\d+) (-?\d+)$", stdout, re.M):
            points.setdefault(int(i), []).append((int(x), int(y), int(a)))
        self.assertGreaterEqual(len(lines), 9)
        pe = pefile.PE(str(exe))
        base = pe.OPTIONAL_HEADER.ImageBase
        image = pe.get_memory_mapped_image()
        size = (len(image) + 0xFFF) & ~0xFFF

        def thunk(name: bytes) -> int:   # the game's `jmp [slot]` for an SDL import
            slot = next(imp.address for entry in pe.DIRECTORY_ENTRY_IMPORT for imp in entry.imports if imp.name == name)
            at = image.find(b"\xff\x25" + slot.to_bytes(4, "little"))
            self.assertGreater(at, 0)
            return base + at

        MAP_RGB, MAP_RGBA, LOCK, UNLOCK = (thunk(n) for n in (b"SDL_MapRGB", b"SDL_MapRGBA", b"SDL_LockSurface",
                                                               b"SDL_UnlockSurface"))
        if game == 3:
            self.assertEqual((MAP_RGB, MAP_RGBA, LOCK, UNLOCK), (0x46E724, 0x46E712, 0x46E718, 0x46E70C))
        GFX, SURF, FMT, PIXELS, STACK, DONE = 0x10000000, 0x10001000, 0x10002000, 0x11000000, 0x12000000, 0x13000000
        W, H, PITCH = 800, 600, 3200
        colors = (0x7F7F7F, 0x5A1EC8)
        rng = random.Random(1234)
        start = rng.randbytes(W * H * 4)
        for color in colors:
            for i, ((x1, y1, x2, y2), frm, to) in sorted(lines.items()):
                with self.subTest(color=hex(color), line=i):
                    uc = Uc(UC_ARCH_X86, UC_MODE_32)
                    uc.mem_map(base, size)
                    uc.mem_write(base, image)
                    for page in (GFX, PIXELS, STACK, DONE):
                        uc.mem_map(page, 0x200000)
                    uc.mem_write(GFX + 0x30, struct.pack("<I", SURF))
                    uc.mem_write(GFX + 0x60, struct.pack("<4i", 0, 0, W - 1, H - 1))
                    uc.mem_write(SURF + 4, struct.pack("<I", FMT))
                    uc.mem_write(SURF + 0x10, struct.pack("<iI", PITCH, PIXELS))
                    uc.mem_write(PIXELS, start)

                    def stub(u, address, _size, _data):
                        if address not in (MAP_RGB, MAP_RGBA, LOCK, UNLOCK):
                            return
                        esp = u.reg_read(UC_X86_REG_ESP)
                        ret, _fmt, r, g, b = struct.unpack("<5I", u.mem_read(esp, 20))
                        value = {MAP_RGB: (r & 255) << 16 | (g & 255) << 8 | (b & 255),
                                 MAP_RGBA: (r & 255) << 16 | (g & 255) << 8 | (b & 255)}.get(address, 0)
                        u.reg_write(UC_X86_REG_EAX, value)
                        u.reg_write(UC_X86_REG_ESP, esp + 4)
                        u.reg_write(UC_X86_REG_EIP, ret)
                    uc.hook_add(UC_HOOK_CODE, stub, begin=min(MAP_RGB, MAP_RGBA, LOCK, UNLOCK),
                                end=max(MAP_RGB, MAP_RGBA, LOCK, UNLOCK))
                    esp = STACK + 0x100000
                    args = struct.pack("<I4iIff", DONE, x1, y1, x2, y2, color, frm, to)
                    uc.mem_write(esp, args)
                    uc.reg_write(UC_X86_REG_ESP, esp)
                    uc.reg_write(UC_X86_REG_ECX, GFX)
                    uc.reg_write(UC_X86_REG_FPCW, 0x027F)   # the C runtime's 53-bit precision
                    uc.emu_start(RAMP, DONE, count=5_000_000)
                    got = bytes(uc.mem_read(PIXELS, W * H * 4))
                    want = bytearray(start)
                    channel = (color & 255, color >> 8 & 255, color >> 16 & 255)   # R, G, B: bytes 2, 1, 0
                    for x, y, a in points[i]:
                        at = y * PITCH + x * 4
                        for byte, c in ((2, channel[0]), (1, channel[1]), (0, channel[2])):
                            d = want[at + byte]
                            want[at + byte] = (((a * c) >> 8) + (((255 - a) * d) >> 8)) & 255
                    self.assertEqual(got, bytes(want))


class TheExBlendIsTheGames(unittest.TestCase):
    """The Tree of Life's and New Believers' Ex blitter (0x404CB0, 0x404C40) at scale 1 with a draw alpha below 1, run
    in unicorn on ARGB8888 surfaces: every pixel of the rectangle is (A' * s + (255 - A') * d + 127) >> 8 with A' =
    (af * a + 127) >> 8 and af = ftol(alpha * 255.0 + 0.5) (hd_ref_ex; alpha 0 pixels too), the target's alpha byte
    untouched.  Drawn again and again over the same pixels (New Believers' light rays: 7 Ex layers a frame), the game's
    picture loses about 1/256 a layer; the GPU's old exact blend (SRCALPHA, alpha a * af / 255) gains 3 levels or more
    over eight layers, and the blend ps_ex draws (hd_gpu_ex, checked against hd_ref_ex for every value by the unit
    harness) stays the game's."""

    EX = {4: 0x404CB0, 5: 0x404C40}

    def _run(self, game: int, target: bytes, src: bytes, w: int, h: int, alpha: float) -> bytes:
        import struct
        from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_FPCW
        pe, base, image = self.pes[game]
        thunks = self.thunks[game]
        GFX, TSURF, SSURF, FMT, TPIX, SPIX, STACK, DONE = (0x10000000, 0x10001000, 0x10002000, 0x10003000,
                                                            0x11000000, 0x11800000, 0x12000000, 0x13000000)
        uc = Uc(UC_ARCH_X86, UC_MODE_32)
        uc.mem_map(base, (len(image) + 0xFFF) & ~0xFFF)
        uc.mem_write(base, image)
        for page in (GFX, TPIX, SPIX, STACK, DONE):
            uc.mem_map(page, 0x200000)
        # SDL_PixelFormat ARGB8888: masks at +0x0C..+0x18, shifts at +0x20..+0x23
        uc.mem_write(FMT, struct.pack("<IIBBH4I4B4B", 0x16362004, 0, 32, 4, 0, 0xFF0000, 0xFF00, 0xFF, 0xFF000000,
                                      0, 0, 0, 0, 16, 8, 0, 24))
        uc.mem_write(GFX + 8, struct.pack("<ii", w, h))
        uc.mem_write(GFX + 0x30, struct.pack("<I", TSURF))
        for surf, pix in ((TSURF, TPIX), (SSURF, SPIX)):   # SDL_Surface: format, w, h, pitch, pixels
            uc.mem_write(surf, struct.pack("<IIiiiI", 0, FMT, w, h, w * 4, pix))
        uc.mem_write(TPIX, target)
        uc.mem_write(SPIX, src)

        def stub(u, address, _size, _data):   # the SDL imports (lock, unlock): return 0
            if address in thunks:
                esp = u.reg_read(UC_X86_REG_ESP)
                u.reg_write(UC_X86_REG_EAX, 0)
                u.reg_write(UC_X86_REG_ESP, esp + 4)
                u.reg_write(UC_X86_REG_EIP, struct.unpack("<I", u.mem_read(esp, 4))[0])
        uc.hook_add(UC_HOOK_CODE, stub, begin=min(thunks), end=max(thunks) + 6)
        esp = STACK + 0x100000
        uc.mem_write(esp, struct.pack("<II6iffI", DONE, SSURF, 0, 0, 0, 0, w, h, alpha, 1.0, 0))
        uc.reg_write(UC_X86_REG_ESP, esp)
        uc.reg_write(UC_X86_REG_ECX, GFX)
        uc.reg_write(UC_X86_REG_FPCW, 0x027F)   # the C runtime's 53-bit precision
        uc.emu_start(self.EX[game], DONE, count=20_000_000)
        return bytes(uc.mem_read(TPIX, w * h * 4))

    def setUp(self) -> None:
        try:
            import unicorn  # noqa: F401
        except ImportError:
            self.skipTest("unicorn is not installed")
        self.pes, self.thunks = {}, {}
        for game in self.EX:
            exe = STOCK_VV1.parent / f"Virtual Villagers - {GAME_TITLES[game]}.exe"
            if not exe.is_file():
                self.skipTest(f"the stock {GAME_TITLES[game]} is not present")
            pe = pefile.PE(str(exe))
            base, image = pe.OPTIONAL_HEADER.ImageBase, pe.get_memory_mapped_image()
            self.pes[game] = (pe, base, image)
            self.thunks[game] = {base + at for entry in pe.DIRECTORY_ENTRY_IMPORT for imp in entry.imports
                                 if (at := image.find(b"\xff\x25" + imp.address.to_bytes(4, "little"))) > 0}

    @staticmethod
    def _ref(s: int, a: int, d: int, af: int) -> int:   # hd_ref_ex
        ap = (af * a + 127) >> 8
        return ((ap * s + (255 - ap) * d + 127) & 0xFFFF) >> 8

    @staticmethod
    def _gpu_before(s: int, a: int, d: int, af: int) -> int:   # SRCALPHA / INVSRCALPHA, alpha a * af / 255
        ag = a * af / 255.0
        return min(255, max(0, int((s * ag + d * (255 - ag)) / 255.0 + 0.5)))

    @staticmethod
    def _gpu_now(s: int, a: int, d: int, af: int) -> int:   # hd_gpu_ex in float32 (the blender's precision)
        import struct
        f = lambda v: struct.unpack("<f", struct.pack("<f", v))[0]   # noqa: E731
        ap = (af * a + 127) >> 8
        c = f(max(f(ap * s - 0.5), 0.0))
        al = f(f(f(ap + 1) / 256.0) + f(1.0 / 131072.0))
        v = f(f(f(c / 65280.0) + f(f(d / 255.0) * f(1.0 - al))) * 255.0)
        return min(255, max(0, int(v + 0.5)))

    def test_one_draw_is_hd_ref_ex(self) -> None:
        import random
        import struct
        rng = random.Random(1212)
        w = h = 32
        target = rng.randbytes(w * h * 4)
        src = bytearray(rng.randbytes(w * h * 4))
        for i in range(0, len(src), 4 * 5):
            src[i + 3] = 0   # transparent pixels change the target too
        for game in self.EX:
            for alpha in (0.05, 0.25, 0.5, 0.6, 0.9, 0.999):
                with self.subTest(game=game, alpha=alpha):
                    af = int(struct.unpack("<f", struct.pack("<f", alpha))[0] * 255.0 + 0.5)
                    got = self._run(game, target, bytes(src), w, h, alpha)
                    want = bytearray(target)
                    for p in range(0, len(want), 4):
                        for b in range(3):
                            want[p + b] = self._ref(src[p + b], src[p + 3], target[p + b], af)
                    self.assertEqual(got, bytes(want))

    def test_layers_stay_the_games(self) -> None:
        """A white ray (alpha 0 to 255 across it) drawn eight times at alpha 0.6 over a field of every gray."""
        import struct
        w, h, layers, alpha = 64, 8, 8, 0.6
        af = int(struct.unpack("<f", struct.pack("<f", alpha))[0] * 255.0 + 0.5)
        src = b"".join(struct.pack("<4B", 255, 255, 255, (x * 255) // (w - 1)) for _ in range(h) for x in range(w))
        field = bytes(v for y in range(h) for x in range(w) for v in (32 * y + x // 8, 32 * y + x // 8, 32 * y, 255))
        for game in self.EX:
            with self.subTest(game=game):
                game_px, before, now = field, bytearray(field), bytearray(field)
                for _ in range(layers):
                    game_px = self._run(game, game_px, src, w, h, alpha)
                    for p in range(0, len(field), 4):
                        a = src[p + 3]
                        for b in range(3):
                            before[p + b] = self._gpu_before(src[p + b], a, before[p + b], af)
                            now[p + b] = self._gpu_now(src[p + b], a, now[p + b], af)
                self.assertEqual(bytes(now), game_px)
                gap = max(before[i] - game_px[i] for i in range(len(field)) if i % 4 != 3)
                self.assertGreaterEqual(gap, 3)
                diffs = [before[i] - game_px[i] for i in range(len(field)) if i % 4 != 3]
                self.assertGreater(sum(diffs) / len(diffs), 1.0)   # brighter on the whole, not noise


class HookedEntries(unittest.TestCase):
    """Each game in HD_MAPS: its six entries (H1-H5, H8, in that order; The Secret City then H11, H12) and the two
    SDL_CreateRGBSurface caller ranges; the bytes are the game's stock bytes, and the ranges hold the screen's maker and
    the loader.  The Tree of Life and New Believers then have H11-H15, New Believers H16 too."""

    @staticmethod
    def sites(game: int) -> list[tuple[int, bytes]]:
        text = RENDER.read_text(encoding="utf-8")
        block = text[text.index(f"HD_VV{game}[HD_SITES] = {{"):]
        block = block[:block.index("};")]
        found = []
        for va, length, data in re.findall(r"\{(0x[0-9A-Fa-f]+), (\d+), \{([^}]*)\}\}", block):
            raw = bytes(int(b, 16) for b in data.split(","))
            assert len(raw) == int(length)
            found.append((int(va, 16), raw))
        return found

    @staticmethod
    def maps() -> list[tuple[int, list[int]]]:
        text = RENDER.read_text(encoding="utf-8")
        block = text[text.index("HD_MAPS[] = {"):]
        block = block[:block.index("};")]
        return [(int(game), [int(v.rstrip("u"), 16) for v in values.split(", ")])
                for game, values in re.findall(r"\{HD_VV(\d), ((?:0x[0-9A-F]+u(?:, )?){4})\}", block)]

    def test_the_games_in_order(self) -> None:
        import sys
        sys.path.insert(0, str(ROOT / "src"))
        import vv_fun_patcher
        games = [game for game, _ in self.maps()]
        self.assertEqual(games, list(range(1, len(games) + 1)))      # hd_start indexes HD_MAPS by game - 1
        self.assertEqual(vv_fun_patcher.SHARP_PICTURE_HD_GAMES, tuple(f"vv{g}" for g in games))
        for game in games:
            for k in (2, 4):
                with self.subTest(game=game, k=k):
                    self.assertTrue((ROOT / "assets" / "hd_art" / f"vv{game}" / f"{k}x" / "listing.json").is_file())

    def test_six_sites(self) -> None:
        self.assertEqual([va for va, _ in self.sites(1)],
                         [0x40A530, 0x403D70, 0x408C60, 0x403240, 0x403460, 0x402510])
        self.assertEqual([va for va, _ in self.sites(2)],
                         [0x40A730, 0x404000, 0x408E60, 0x4034D0, 0x4036F0, 0x4027A0])
        # The Secret City: the six, then H11 the fading line (the rain) and H12 the raw copy (the Flash intro)
        self.assertEqual([va for va, _ in self.sites(3)],
                         [0x40B3D0, 0x404620, 0x4095D0, 0x403730, 0x403950, 0x4027E0, 0x403D20, 0x403610])
        for game, _ in self.maps():
            with self.subTest(game=game):
                self.assertIn(len(self.sites(game)), (6, 8, 11, 12))
                # the six are A New Home's own instructions in its first three (The Tree of Life and New Believers
                # were built by a newer compiler: the same routines, other bytes)
                if game <= 3:
                    self.assertEqual([raw for _, raw in self.sites(game)[:6]], [raw for _, raw in self.sites(1)])
        # The Tree of Life and New Believers: the six, H11 the graded line, H12 the raw copy, H13-H15 the Focus
        # Window (the blank sprite, the screen grab, the mask alpha copy) and, New Believers only, H16 the triangle
        self.assertEqual([va for va, _ in self.sites(4)],
                         [0x40B050, 0x404CB0, 0x408F60, 0x403BC0, 0x403E50, 0x4029C0, 0x404280, 0x403AA0, 0x40B2A0,
                          0x404640, 0x40B3C0])
        self.assertEqual([va for va, _ in self.sites(5)],
                         [0x40B550, 0x404C40, 0x408F40, 0x403B50, 0x403DE0, 0x402950, 0x404210, 0x403A30, 0x40B7A0,
                          0x4045D0, 0x40B8B0, 0x409350])

    def test_the_stock_bytes(self) -> None:
        for game, (screen_lo, screen_hi, loader_lo, loader_hi) in self.maps():
            exe = STOCK_VV1.parent / f"Virtual Villagers - {GAME_TITLES[game]}.exe"
            if not exe.is_file():
                continue
            pe = pefile.PE(str(exe))
            base = pe.OPTIONAL_HEADER.ImageBase
            sites = self.sites(game)
            for va, raw in sites:
                with self.subTest(game=game, va=hex(va)):
                    self.assertEqual(pe.get_data(va - base, len(raw)), raw)
            with self.subTest(game=game, ranges=True):
                self.assertEqual(loader_lo, sites[0][0])
                self.assertLess(screen_lo, screen_hi)
                self.assertLess(loader_lo, loader_hi)
                # the screen's maker and the loader each call SDL_CreateRGBSurface (its jump thunk) in their range
                create = next(imp.address for entry in pe.DIRECTORY_ENTRY_IMPORT for imp in entry.imports
                              if imp.name == b"SDL_CreateRGBSurface")
                image = pe.get_memory_mapped_image()
                thunk = image.find(b"\xff\x25" + create.to_bytes(4, "little"))
                self.assertGreater(thunk, 0)
                for lo, hi in ((screen_lo, screen_hi), (loader_lo, loader_hi)):
                    calls = [off for off in range(lo - base, hi - base - 5) if image[off] == 0xE8 and
                             off + 5 + int.from_bytes(image[off + 1:off + 5], "little", signed=True) == thunk]
                    self.assertEqual(len(calls), 1, hex(lo))


class EveryScaledDrawGetsItsSpans(unittest.TestCase):
    """New Believers' Overview Map makes over 200 scaled draws a frame (the clouds, the canopy, every villager's
    marker); the span table had room for 128, so the rest were not drawn (found in the final live pass).  One upload
    holds 512 now, draws of the same rectangles share their rows, and a frame that makes more grows its rows while
    the replay moves the GPU window to each draw: no scaled draw is ever skipped (the coordinator, 2026-12-13).  The
    window rules with a tiny table: the unit harness's span_table_never_full."""

    def setUp(self) -> None:
        self.text = RENDER.read_text(encoding="utf-8")

    def _body(self, head: str) -> str:
        start = self.text.index(head)
        return self.text[start:self.text.index("\n}\n", start)]

    def test_one_upload_holds_512_scaled_draws(self) -> None:
        self.assertIn("#define HD_SPANS_H 1024", self.text)

    def test_the_rows_grow_instead_of_running_out(self) -> None:
        body = self._body("static int hd_span_rows(")
        self.assertIn("pair = hd_span_find((const int(*)[6])hd_span_keys, row / 2, HD_SPANS_H / 2, key);", body)
        self.assertIn("int cap = hd_capspan_rows ? hd_capspan_rows * 2 : HD_SPANS_H;", body)
        self.assertNotIn("row + 2 > HD_SPANS_H", body)

    def test_the_replay_moves_the_window_to_each_draw(self) -> None:
        box = self._body("static void hd_draw_cmd(")
        box = box[box.index("case HD_OP_BOX:"):box.index("case HD_OP_FOCUS_GRAB:")]
        self.assertIn("int base = hd_span_window_base(c->first, hd_span_base, HD_SPANS_H);", box)
        self.assertLess(box.index("hd_flush();"), box.index("hd_span_upload(base)"))
        self.assertIn("dk[3] = (float)(c->first - hd_span_base);", box)
        self.assertIn("if (hd_nspan_rows > 0 && !hd_span_upload(0)) return 0;", self._body("static int hd_replay("))


class TheFilterOnTheHdPicture(unittest.TestCase):
    """The owner, 2026-12-12: "the hd art is meant to work with the 4k filter".  HD shows its screen target through
    the picture kit's own fit shaders in the Picture tab's style and Strength (the same as FP's 6e4d22a), made once
    with the device and released when HD stops; the middle target is made only when its size changes (the HD
    Remaster performance standards: nothing made per frame).  The Strength rules themselves: the unit harness."""

    def setUp(self) -> None:
        self.text = RENDER.read_text(encoding="utf-8")

    def _body(self, head: str) -> str:
        start = self.text.index(head)
        return self.text[start:self.text.index("\n}\n", start)]

    def test_the_kits_shaders_are_made_with_the_device(self) -> None:
        make = self._body("static int hd_make_device(")
        for name, code in (("hd_fit_vs", "g_sp_vs_quad"), ("hd_fit_rows", "g_sp_fit_rows"),
                           ("hd_fit_columns", "g_sp_fit_columns"), ("hd_fit_sharp", "g_sp_pixel_sharp")):
            with self.subTest(name=name):
                self.assertIn(f"(const DWORD *){code}, &{name})", make)
                self.assertIn(f"SP_RELEASE({name});", self._body("static void hd_stop("))
        self.assertIn("SP_RELEASE(hd_fit_mid);", self._body("static void hd_stop("))

    def test_the_show_runs_the_filter_as_set(self) -> None:
        show = self._body("static int hd_show(")
        self.assertIn("hd_fit_pass(hd_fit_rows, screen, sw, sh, mid);", show)
        self.assertIn("hd_fit_pass(hd_fit_columns, hd_fit_mid, cw, sh, back);", show)
        self.assertIn("hd_fit_pass(hd_fit_sharp, screen, sw, sh, back);", show)
        self.assertIn("consts[3][0] = hd_fit_strength(sp_style == SP_STYLE_PIXEL_SHARP, sp_strength);", show)
        self.assertIn("sp_kernel(consts[2], w, sw, 1);", show)
        self.assertIn("sp_fit(cw, ch, &x, &y, &w, &h);", show)
        self.assertNotIn("hd_ps_tex", show)   # no plain stretch of the screen any more

    def test_nothing_is_made_per_frame(self) -> None:
        show = self._body("static int hd_show(")
        self.assertEqual(show.count("CreateTexture("), 1)
        self.assertIn("} else if (hd_fit_mid == NULL || hd_fit_mid_w != cw || hd_fit_mid_h != sh) {", show)
        for call in ("CreatePixelShader", "CreateVertexShader", "CreateOffscreenPlainSurface", "GetRenderTargetData",
                     "LockRect"):
            with self.subTest(call=call):
                self.assertNotIn(call, show)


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
        body = art[start:art.index("\n}\n", start)]
        self.assertIn("tiles = hd_art_plan_tiles(e, s->name, hd_scale, tile_max);", body)
        self.assertIn("if (tiles == NULL) e->state = -1;", body)   # once: the entry is off for the session

    def test_each_tile_is_its_own_texture_and_counted(self) -> None:
        art = self.ART.read_text(encoding="utf-8")
        self.assertIn("j->bytes += (unsigned int)(w * h * 4);", art)
        self.assertIn("s->tiles = tiles;", art)
        release = RENDER.read_text(encoding="utf-8")
        self.assertIn("hd_art_tiles_free(s->tiles);", release)
        # tile files cut at patch time: each file decoded on its own (the worker), each freed once on the GPU
        run = art[art.index("static void hd_job_run("):art.index("static DWORD WINAPI hd_jobs_main(")]
        self.assertIn("hd_art_decode(hd_tile_files[j->tiles->file[j->decoded]].file, &j->no_memory)", run)
        self.assertIn("j->decoded - j->used < HD_TILES_AHEAD", run)   # a few tiles ahead of the copy, never the sheet
        make = art[art.index("static int hd_job_make_tiles("):art.index("static int hd_art_upload(")]
        self.assertIn("free(j->piece[n]);", make)
        decode = art[art.index("static hd_pixels *hd_art_decode("):art.index("static void hd_job_run(")]
        self.assertIn("IWICImagingFactory_CreateDecoderFromFilename(f, wpath,", decode)
        self.assertIn("IWICFormatConverter_CopyPixels(conv,", decode)

    def test_the_draw_picks_the_tile_holding_the_piece(self) -> None:
        art = self.ART.read_text(encoding="utf-8")
        draw = art[art.index("static void hd_art_draw("):]
        self.assertIn("hd_tile_of(tl->cx, tl->nx, (ox))", draw)
        self.assertIn("hd_set_source(ps, tl->tex[cur], tw, th, filter);", draw)

    def test_the_messages_ship(self) -> None:
        shipped = DLL.read_bytes()
        self.assertIn(b"cannot be cut into tiles", shipped)
        self.assertIn(b"is drawn from %d x %d tiles", shipped)


class NoFrameWaitsOnALoad(unittest.TestCase):
    """The HD Remaster performance standards (owner, 2026-12-11) and the VF1 renderer's measured freezes: HD art is
    decoded by a worker thread of its own, never in a frame; a picture whose art is not decoded yet draws the game's own
    picture that frame; the copy to the GPU is spread over frames; the game loading a scene's pictures starts their
    decode (prefetch) while they fit; the budget holds the whole set when the card has room (VF1's hd_fit_budget); and
    no load starts when the 32-bit address space is short."""

    def setUp(self) -> None:
        self.art = (NATIVE / "hd_art.h").read_text(encoding="utf-8")
        self.render = RENDER.read_text(encoding="utf-8")

    def _body(self, text: str, head: str) -> str:
        start = text.index(head)
        return text[start:text.index("\n}\n", start)]

    def test_a_worker_decodes(self) -> None:
        start = self._body(self.art, "static int hd_jobs_start(")
        self.assertIn("CreateThread(NULL, 0, hd_jobs_main, NULL, 0, NULL)", start)
        run = self._body(self.art, "static void hd_job_run(")
        self.assertIn("j->fnv = hd_art_file_fnv(j->name);", run)   # the game's file is read there too
        upload = self._body(self.art, "static int hd_art_upload(")
        for call in ("hd_art_decode(", "hd_art_read(", "hd_art_file_fnv("):
            with self.subTest(call=call):
                self.assertNotIn(call, upload)   # nothing is read or decoded in a frame
        self.assertIn("hd_job_start(s->art - 1, s->name, 1);", upload)
        self.assertIn("if (!j->done && !(e->ntiles > 0 && j->decoded > 0)) return 0;", upload)

    def test_the_worker_never_calls_the_games_sdl(self) -> None:
        # The VV1 4x run of 2026-12-13 crashed in SDL2.dll (c0000005) with SDL2_image decoding on the worker: the
        # games' SDL 2.0.3 is not safe beside the game's own thread.  The worker decodes with Windows' WIC instead.
        worker = self.art[self.art.index("static void hd_job_run("):self.art.index("static DWORD WINAPI hd_jobs_main(")]
        decode = self.art[self.art.index("static hd_pixels *hd_art_decode("):self.art.index("static void hd_job_run(")]
        for text in (worker, decode):
            for name in ("IMG_Load", "SDL_", "hd_img."):
                self.assertNotIn(name, text)
        self.assertNotIn("SDL2_image.dll", self.art)
        self.assertIn("&HD_WIC_BGRA", decode)   # straight-alpha BGRA bytes, the ARGB8888 the copy expects

    def test_the_games_own_picture_meanwhile(self) -> None:
        ready = self._body(self.render, "static int hd_source_ready(")
        self.assertIn("(s->tex == NULL || s->tex_k == 1) && hd_scale > 1 && s->kind == HD_KIND_STATIC && s->art >= 0",
                      ready)
        self.assertIn("IDirect3DTexture9 *t = hd_upload_pixels(s->surface);", ready)
        upload = self._body(self.art, "static int hd_art_upload(")
        self.assertIn("if (s->tex != NULL) {   /* the game's own picture, drawn while it loaded", upload)
        self.assertIn("hd_reg_drop_tex(&hd_reg, s);", upload)
        # a draw uses the HD art's cells only once its texture is the art
        self.assertIn("#define HD_ART_LOADED(s) ((s)->art > 0 && (s)->tex_k > 1)",
                      (NATIVE / "hd_registry.h").read_text(encoding="utf-8"))
        for text in (self.render, (NATIVE / "hd_focus.h").read_text(encoding="utf-8")):
            self.assertNotRegex(text, r"if \(s->art > 0\) \{")

    def test_the_copy_is_spread_over_frames(self) -> None:
        self.assertIn("#define HD_UPLOAD_FRAME_BYTES (8u << 20)", self.art)   # ~3-4 ms a MB on an iGPU: under 50 ms
        # every texture is filled in bands of rows within the frame's share, a big picture or tile over a few frames
        # (the 2026-12-13 runs: one 4x picture copied whole in a frame froze it 100-217 ms)
        step = self._body(self.art, "static int hd_art_step(")
        self.assertEqual(step.count("if ((hd_art_frame_bytes > 0 || hd_art_frame_ticks > 0) && hd_art_frame_full()) return 0;"), 2)
        self.assertIn("hd_art_frame_ticks += c1.QuadPart - c0.QuadPart;", step)   # texture creates count too
        self.assertIn("if (room > HD_UPLOAD_BAND_BYTES) room = HD_UPLOAD_BAND_BYTES;", step)
        self.assertIn("hd_art_frame_ticks += t1.QuadPart - t0.QuadPart;", step)
        # bytes and time: the same 8 MB took 25-52 ms on one iGPU as its load varied
        full = self._body(self.art, "static int hd_art_frame_full(")
        self.assertIn("hd_art_frame_bytes >= HD_UPLOAD_FRAME_BYTES", full)
        self.assertIn("hd_art_frame_ticks * 1000 >= (LONGLONG)HD_UPLOAD_FRAME_MS * freq.QuadPart", full)
        self.assertIn("#define HD_UPLOAD_FRAME_MS 16", self.art)
        self.assertIn("hd_art_frame_ticks = 0;", self._body(self.art, "static void hd_jobs_sweep("))
        # the art index is searched with strcmp (a locale compare is ~1 us a call, times thousands of entries)
        find = self._body(self.art, "static int hd_art_find(")
        self.assertIn("strcmp(hd_arts[i].name, low) == 0", find)
        self.assertNotIn("lstrcmpA(hd_arts", find)
        fill = self._body(self.art, "static int hd_art_fill(")
        # A BC3 picture's staging is a texture's surface: Intel's driver refuses a DXT5 plain surface at every size.
        dxt, _, plain = fill.partition("} else if (FAILED(IDirect3DDevice9_CreateOffscreenPlainSurface(")
        self.assertIn("if (dxt) {", dxt)
        self.assertIn("CreateTexture(dev, w, rows * 4, 1, 0, format, D3DPOOL_SYSTEMMEM, &holder, NULL)", dxt)
        self.assertIn("IDirect3DTexture9_Release(holder);", dxt)
        self.assertTrue(plain.startswith("dev, w, n, format, D3DPOOL_SYSTEMMEM, &staging,"))
        self.assertEqual(fill.count("CreateOffscreenPlainSurface("), 1)
        self.assertIn("IDirect3DDevice9_UpdateSurface(dev, staging, NULL, dst, &at)", fill)
        self.assertIn("IDirect3DSurface9_Release(staging);", fill)   # no CPU copy stays
        tiles = self._body(self.art, "static int hd_job_make_tiles(")
        self.assertIn("made = hd_art_step(&t->tex[n], &j->row, w, h, D3DFMT_A8R8G8B8, src, pitch);", tiles)
        upload = self._body(self.art, "static int hd_art_upload(")
        self.assertEqual(upload.count("hd_art_step(&j->gpu, &j->row,"), 2)   # a whole PNG, a BC3 file
        self.assertIn("if (j->gpu != NULL) IDirect3DTexture9_Release(j->gpu);",
                      self._body(self.art, "static void hd_job_free("))
        self.assertIn("hd_jobs_sweep();", self._body(self.render, "static void hd_frame_end("))

    def test_the_logs_stay_open(self) -> None:
        # opening and closing a log for each line took 10-200 ms a line (the file is scanned on close)
        log = self._body(self.render, "static void hd_log(")
        self.assertIn("if (hd_log_file == INVALID_HANDLE_VALUE) {", log)
        self.assertNotIn("CloseHandle", log)
        debug = (NATIVE / "hd_debug.h").read_text(encoding="utf-8")
        self.assertNotIn("CloseHandle(f);", self._body(debug, "static void hd_dbg_write("))

    def test_the_replaced_picture_is_released_frames_later(self) -> None:
        # releasing the game's own picture the frame its HD art lands waited on the GPU (13-132 ms, 2026-12-13 runs)
        upload = self._body(self.art, "static int hd_art_upload(")
        self.assertIn("if (old != NULL) hd_art_retire(old);", upload)
        self.assertIn("#define HD_RETIRE_FRAMES 3", self.art)
        self.assertIn("hd_art_retire_sweep(0);", self._body(self.art, "static void hd_jobs_sweep("))
        self.assertIn("hd_art_retire_sweep(1);", self._body(self.render, "static void hd_stop("))

    def test_prefetch_by_scene(self) -> None:
        self.assertIn("hd_art_prefetch(s);", self._body(self.render, "static int __fastcall hd_load("))
        self.assertIn("hd_art_forget(s);", self._body(self.render, "static void __cdecl hd_free("))
        start = self._body(self.art, "static void hd_job_start(")
        self.assertIn("hd_jobs_held + held > HD_PREFETCH_HELD_BYTES", start)
        self.assertIn("hd_reg.tex_bytes + hd_jobs_held + held > ((unsigned long long)hd_budget_mb << 20)", start)
        # the address space read once a frame, not per load: a scene's first frame starts or retries hundreds of loads
        # (the 2026-12-13 VV1 4x run: 116-301 ms of load time in frames that copied 7-12 ms)
        self.assertIn("hd_free_address_bytes() < held * HD_LOAD_COPIES + ((unsigned long long)hd_address_reserve_mb() << 20)", start)
        self.assertNotIn("hd_free_address_mb()", start)
        free = self._body(self.art, "static unsigned long long hd_free_address_bytes(")
        self.assertIn("if (hd_free_address_frame != hd_reg.frame) {", free)
        # the loads still waiting count too, or every frame starts more (New Believers, 2026-12-30: 79 MB left)
        self.assertIn("hd_free_address_now - hd_jobs_held * HD_LOAD_COPIES", free)
        self.assertIn("hd_free_address_now -= held * HD_LOAD_COPIES;", start)

    def test_the_budget_fits_the_card(self) -> None:
        fit = self._body(self.render, "static void hd_fit_budget(")
        self.assertIn("need = hd_set_mb + 512;", fit)
        self.assertIn("if (need > hd_budget_mb && need <= avail / 4 * 3) {", fit)
        self.assertIn("hd_fit_budget();", self._body(self.render, "static int hd_device("))
        settings = self._body(self.render, "static void hd_read_settings(")
        self.assertIn('GetPrivateProfileIntW(L"Sharp Picture", L"HDBudgetMB", -1, ini);', settings)
        self.assertIn("hd_budget_mb = tex_mb / 4 * 3;", self._body(self.render, "static void hd_frame_end("))

    def test_the_pictures_on_the_screen_stay_loaded_over_the_budget(self) -> None:
        """The frame's end starts the next frame before it releases, so hd_reg_evict there spared nothing just drawn:
        a screen over the budget loaded its pictures again every frame.  (The unit harness runs the function.)"""
        end = self._body(self.render, "static void hd_frame_end(")
        self.assertLess(end.index("hd_reg_end_frame(&hd_reg);"), end.index("hd_reg_evict_idle(&hd_reg,"))
        self.assertIn("critical ? 0 : HD_KEEP_FRAMES", end)
        self.assertIn("critical = free_mb < HD_ADDRESS_CRITICAL_MB;", end)
        self.assertNotIn("hd_reg_evict(", end)

    @unittest.skipUnless(DLL.is_file(), "the shipped DLL is not built")
    def test_the_choices_are_logged(self) -> None:
        shipped = DLL.read_bytes()
        self.assertIn(b"the whole HD set (%u MB) stays loaded", shipped)
        self.assertIn(b"graphics memory budget lowered to %u MB", shipped)


if __name__ == "__main__":
    unittest.main()
