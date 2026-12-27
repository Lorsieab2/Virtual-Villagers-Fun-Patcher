"""The HD shadow renderer's Focus Window and filled triangle (The Tree of Life, New Believers):
native/vvfp_sharp_picture/hd_focus.h and hd_tri.h, and the VV4/VV5 arithmetic hd_math.h is shared with.

* The unit harness native/vvfp_sharp_picture/hd_focus_tri_harness.c: the triangle's rows (the game's own, including
  its quirks), the screen grab's and the mask copy's rectangles, and the mask scaled to K.
* The hooked entries: the bytes the headers expect are the stock bytes, whole instructions (when the stock
  executables are present).
* The game's own code run in Unicorn (when the stock executables are present):
  - New Believers' filled triangle 0x409350 fills exactly the rows hd_tri_spans gives;
  - the screen grab and the mask alpha copy (VV4 and VV5) blit and copy exactly the rectangles hd_focus.h gives;
  - the Ex blitter (H2, every path: the box average, the nearest pixel, alpha only) and the rectangle fill and line
    (H4, H5) of The Tree of Life and New Believers write exactly what A New Home's do on the same inputs (whose
    arithmetic hd_math.h mirrors), the colors coming through each game's own facade conversion.
"""
from __future__ import annotations

import random
import re
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import pefile

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_ESP, UC_X86_REG_FPCW
    HAVE_UNICORN = True
except ImportError:  # pragma: no cover - the dev requirements carry it
    HAVE_UNICORN = False

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native" / "vvfp_sharp_picture"
HARNESS = NATIVE / "hd_focus_tri_harness.c"
RENDER = NATIVE / "hd_render.h"
STOCK = ROOT / "research" / "stock-executables"
VV1 = STOCK / "Virtual Villagers - A New Home.exe"
VV4 = STOCK / "Virtual Villagers - The Tree of Life.exe"
VV5 = STOCK / "Virtual Villagers - New Believers.exe"
EXES = {1: VV1, 4: VV4, 5: VV5}
VS_TOOLS = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025")
if not VS_TOOLS.is_dir():
    VS_TOOLS = max(VS_TOOLS.parent.glob("14.*"), key=lambda p: tuple(int(n) for n in p.name.split(".")),
                   default=VS_TOOLS)
CL = VS_TOOLS / "bin" / "Hostx64" / "x86" / "cl.exe"
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")
SDK_VERSION = "10.0.26100.0"

_harness: Path | None = None
_build_dir: tempfile.TemporaryDirectory | None = None


def harness(test: unittest.TestCase) -> Path:
    """The harness, built once per run (32-bit, /W4 /WX, as test_hd_renderer.py builds its own)."""
    global _harness, _build_dir
    if _harness is None:
        _build_dir = tempfile.TemporaryDirectory(prefix="vvfp_hd_focus_")
        out = Path(_build_dir.name)
        exe = out / "hd_focus_tri_harness.exe"
        build = subprocess.run(
            [str(CL), "/nologo", f"/Fo{out}\\", "/O2", "/W4", "/WX", "/I", str(VS_TOOLS / "include"),
             "/I", str(SDK / "Include" / SDK_VERSION / "ucrt"), str(HARNESS), "/link",
             f"/LIBPATH:{VS_TOOLS / 'lib' / 'x86'}", f"/LIBPATH:{SDK / 'Lib' / SDK_VERSION / 'um' / 'x86'}",
             f"/LIBPATH:{SDK / 'Lib' / SDK_VERSION / 'ucrt' / 'x86'}", f"/OUT:{exe}"],
            capture_output=True, text=True, cwd=out, timeout=600)
        test.assertEqual(build.returncode, 0, build.stdout + build.stderr)
        _harness = exe
    return _harness


def ask(test: unittest.TestCase, mode: str, lines: list[str]) -> list[tuple[int, ...]]:
    run = subprocess.run([str(harness(test)), mode], input="".join(lines), capture_output=True, text=True,
                         timeout=600)
    test.assertEqual(run.returncode, 0, run.stdout + run.stderr)
    return [tuple(int(v) for v in line.split()) for line in run.stdout.splitlines()]


def tearDownModule() -> None:
    if _build_dir is not None:
        _build_dir.cleanup()


# ---- a small emulator: one engine routine (thiscall) on fake objects ------------------------------------------------

HEAP, HEAP_SIZE = 0x10000000, 0x04000000
STACK, STACK_SIZE = 0x0F000000, 0x00100000
STOP = 0x0EFFF000
FAKE = 0x0E000000
ARGB8888, ABGR8888 = 0x16362004, 0x16762004


class Game:
    """The stock executable mapped at its image base; its imports go to Python handlers (cdecl)."""

    def __init__(self, path: Path) -> None:
        pe = pefile.PE(str(path), fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
        base = pe.OPTIONAL_HEADER.ImageBase
        size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF
        self.uc = uc = Uc(UC_ARCH_X86, UC_MODE_32)
        uc.mem_map(base, size)
        uc.mem_write(base, pe.get_memory_mapped_image()[:size])
        uc.mem_map(HEAP, HEAP_SIZE)
        uc.mem_map(STACK, STACK_SIZE)
        uc.mem_map(STOP, 0x1000)
        uc.mem_map(FAKE, 0x10000)
        self.names: dict[int, str] = {}
        at = FAKE
        for entry in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in entry.imports:
                if imp.name is not None:
                    uc.mem_write(imp.address, struct.pack("<I", at))
                    uc.mem_write(at, b"\xC3")
                    self.names[at] = imp.name.decode()
                    at += 0x10
        self.handlers: dict = {
            "SDL_LockSurface": lambda g, a: 0,
            "SDL_UnlockSurface": lambda g, a: 0,
            "SDL_MapRGB": lambda g, a: g.map(a(0), a(1), a(2), a(3), 0xFF),
            "SDL_MapRGBA": lambda g, a: g.map(a(0), a(1), a(2), a(3), a(4)),
            "SDL_FillRect": Game.fill,
            "SDL_UpperBlit": Game.blit,
        }
        self.blits: list = []
        self.fills: list = []
        self.brk = HEAP
        uc.hook_add(UC_HOOK_CODE, self._import, begin=FAKE, end=FAKE + 0xFFFF)

    def _import(self, uc, addr, size, user) -> None:
        name = self.names.get(addr)
        if name is None:
            return
        esp = uc.reg_read(UC_X86_REG_ESP)
        result = self.handlers[name](self, lambda i: struct.unpack("<I", uc.mem_read(esp + 4 + 4 * i, 4))[0])
        uc.reg_write(UC_X86_REG_EAX, (result or 0) & 0xFFFFFFFF)

    def map(self, fmt: int, r: int, g: int, b: int, a: int) -> int:
        r, g, b, a = r & 0xFF, g & 0xFF, b & 0xFF, a & 0xFF
        if self.r32(fmt) == ABGR8888:
            return a << 24 | b << 16 | g << 8 | r
        return a << 24 | r << 16 | g << 8 | b

    @staticmethod
    def fill(g: "Game", a) -> int:
        rect = tuple(g.i32(a(1) + 4 * i) for i in range(4)) if a(1) else None
        g.fills.append((rect, a(2)))
        return 0

    @staticmethod
    def blit(g: "Game", a) -> int:
        def rect(p):
            return tuple(g.i32(p + 4 * i) for i in range(4)) if p else None
        g.blits.append((a(0), rect(a(1)), a(2), rect(a(3))))
        return 0

    def reset(self) -> None:
        self.brk = HEAP
        self.blits = []
        self.fills = []

    def alloc(self, n: int) -> int:
        self.brk = (self.brk + 15) & ~15
        at = self.brk
        self.brk += n
        self.uc.mem_write(at, b"\0" * n)
        return at

    def w32(self, at: int, v: int) -> None:
        self.uc.mem_write(at, struct.pack("<I", v & 0xFFFFFFFF))

    def r32(self, at: int) -> int:
        return struct.unpack("<I", self.uc.mem_read(at, 4))[0]

    def i32(self, at: int) -> int:
        return struct.unpack("<i", self.uc.mem_read(at, 4))[0]

    def surface(self, w: int, h: int, fmt: int = ARGB8888, pixels: bytes | None = None) -> int:
        """SDL 2.0.3's SDL_Surface (32-bit): format, w, h, pitch, pixels, clip rect (the whole surface)."""
        pf = self.alloc(40)
        self.w32(pf, fmt)
        s = self.alloc(60)
        px = self.alloc(w * h * 4)
        if pixels is not None:
            self.uc.mem_write(px, pixels)
        for off, v in ((4, pf), (8, w), (12, h), (16, w * 4), (20, px), (36, 0), (40, 0), (44, w), (48, h)):
            self.w32(s + off, v)
        return s

    def pixels(self, s: int) -> bytes:
        return bytes(self.uc.mem_read(self.r32(s + 20), self.r32(s + 8) * self.r32(s + 12) * 4))

    def gfx(self, target: int, w: int, h: int, clip: tuple[int, int, int, int]) -> int:
        g = self.alloc(0x200)
        self.w32(g + 8, w)
        self.w32(g + 12, h)
        self.w32(g + 0x30, target)
        for i, v in enumerate(clip):
            self.w32(g + 0x60 + 4 * i, v)
        return g

    def sprite(self, surface: int, flag: int) -> tuple[int, int]:
        image = self.alloc(16)
        self.w32(image, surface)
        self.uc.mem_write(image + 4, bytes([flag]))
        sprite = self.alloc(16)
        self.w32(sprite + 4, image)
        return sprite, image

    def call(self, fn: int, this: int, args: list) -> None:
        """thiscall fn(this, args); a float argument is ("f", value).  The x87 at 53 bits, as the games run."""
        words = [struct.unpack("<I", struct.pack("<f", a[1]))[0] if isinstance(a, tuple) else a & 0xFFFFFFFF
                 for a in args]
        esp = STACK + STACK_SIZE - 0x1000 - 4 * len(words)
        for i, v in enumerate(words):
            self.w32(esp + 4 * i, v)
        esp -= 4
        self.w32(esp, STOP)
        self.uc.reg_write(UC_X86_REG_ESP, esp)
        self.uc.reg_write(UC_X86_REG_ECX, this)
        self.uc.reg_write(UC_X86_REG_FPCW, 0x027F)
        self.uc.emu_start(fn, STOP, count=50_000_000)


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


# ---- the harness ------------------------------------------------------------------------------------------------------

@unittest.skipUnless(CL.is_file(), "the 32-bit MSVC toolchain is not installed")
class UnitHarness(unittest.TestCase):
    def test_the_harness(self) -> None:
        run = subprocess.run([str(harness(self))], capture_output=True, text=True, timeout=600)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn("ALL PASSED", run.stdout)
        self.assertNotIn("FAIL", run.stdout)


class HookedEntries(unittest.TestCase):
    """hd_render.h's HD_VV4 and HD_VV5 rows past the six (H11/H12 the graded line and the raw copy, then H13-H15 the
    Focus Window and H16 the triangle) are these routines; test_hd_renderer.py checks every row's bytes against the
    stock executables."""

    @staticmethod
    def rows(game: int) -> list[int]:
        text = RENDER.read_text(encoding="utf-8")
        block = text[text.index(f"HD_VV{game}[HD_SITES] = {{"):]
        block = block[:block.index("};")]
        return [int(va, 16) for va in re.findall(r"\{(0x[0-9A-Fa-f]+), \d+, \{", block)]

    def test_the_sites(self) -> None:
        self.assertEqual(self.rows(4)[6:], [0x404280, 0x403AA0, 0x40B2A0, 0x404640, 0x40B3C0])
        self.assertEqual(self.rows(5)[6:], [0x404210, 0x403A30, 0x40B7A0, 0x4045D0, 0x40B8B0, 0x409350])
        text = RENDER.read_text(encoding="utf-8")
        self.assertIn("HD_RAMP, HD_RAW, HD_BLANK, HD_GRAB, HD_ALPHA, HD_TRI,", text)


# ---- the game's own code ----------------------------------------------------------------------------------------------

@unittest.skipUnless(HAVE_UNICORN and CL.is_file() and VV5.is_file(), "requires the VV5 stock executable")
class TheTriangle(unittest.TestCase):
    W, H = 1024, 768

    def test_the_rows_are_the_games(self) -> None:
        game = Game(VV5)
        target = game.surface(self.W, self.H)
        gfx = game.gfx(target, self.W, self.H, (0, 0, self.W, self.H))
        px = game.r32(target + 20)
        rng = random.Random(20261212)
        tris = []
        for i in range(600):
            p = [v for _ in range(3) for v in (rng.randint(100, 900), rng.randint(100, 650))]
            if i % 4 == 1:   # small, the pointer's size
                cx, cy = rng.randint(40, 980), rng.randint(40, 720)
                p = [cx, cy, cx + rng.randint(-12, 12), cy + rng.randint(1, 25), cx + rng.randint(-12, 12),
                     cy + rng.randint(-3, 25)]
            elif i % 4 == 2:  # a shared y
                a, b = rng.sample(range(3), 2)
                p[2 * b + 1] = p[2 * a + 1]
            elif i % 4 == 3:  # a shared x
                a, b = rng.sample(range(3), 2)
                p[2 * b] = p[2 * a]
            tris.append(p)
        want = []
        for p in tris:
            ys = p[1::2]
            lo, hi = min(ys), max(ys)
            game.uc.mem_write(px + lo * self.W * 4, b"\0" * ((hi - lo + 1) * self.W * 4))
            game.call(0x409350, gfx, p + [0x00123456])
            data = bytes(game.uc.mem_read(px + lo * self.W * 4, (hi - lo + 1) * self.W * 4))
            rows = []
            for y in range(hi - lo + 1):
                xs = [x for x in range(self.W) if data[(y * self.W + x) * 4 + 3]]
                if xs:
                    self.assertEqual(xs[-1] - xs[0] + 1, len(xs))
                    self.assertEqual(data[(y * self.W + xs[0]) * 4:(y * self.W + xs[0]) * 4 + 4], b"\x12\x34\x56\xff")
                    rows.append((lo + y, xs[0], xs[-1]))
            want.append(rows)
        got = ask(self, "spans", [" ".join(map(str, p)) + "\n" for p in tris])
        drawn = 0
        for p, rows, line in zip(tris, want, got):
            mine = [tuple(line[1 + 3 * i:4 + 3 * i]) for i in range(line[0])]
            self.assertEqual(mine, rows, p)
            drawn += bool(rows)
        self.assertGreater(drawn, 400)


@unittest.skipUnless(HAVE_UNICORN and CL.is_file() and VV4.is_file() and VV5.is_file(),
                     "requires the VV4 and VV5 stock executables")
class TheFocusWindow(unittest.TestCase):
    GRAB = {4: 0x404640, 5: 0x4045D0}
    ALPHA = {4: 0x40B3C0, 5: 0x40B8B0}

    def test_the_grab_blits_the_rectangles(self) -> None:
        for number in (4, 5):
            game = Game(EXES[number])
            rng = random.Random(number)
            expect, lines = [], []
            for _ in range(400):
                game.reset()
                screen = game.surface(1024, 768)
                sw, sh = rng.randint(1, 300), rng.randint(1, 300)
                sprite, _ = game.sprite(game.surface(sw, sh, ABGR8888), 1)
                gfx = game.gfx(screen, 1024, 768, (0, 0, 1024, 768))
                x1, y1 = rng.randint(-50, 900), rng.randint(-50, 700)
                r = [x1, y1, x1 + rng.randint(-20, 300), y1 + rng.randint(-20, 300)]
                x, y = rng.randint(-30, 250), rng.randint(-30, 250)
                rp = game.alloc(16)
                for i, v in enumerate(r):
                    game.w32(rp + 4 * i, v)
                game.call(self.GRAB[number], gfx, [sprite, rp, x, y])
                if game.blits:
                    src, sr, _dst, dr = game.blits[0]
                    self.assertEqual(src, screen)
                    self.assertEqual(sr[2:], dr[2:])
                    expect.append((1, sr[0], sr[1], dr[0], dr[1], sr[2], sr[3]))
                else:
                    expect.append((0,))
                lines.append("%d %d %d %d %d %d %d %d\n" % (*r, x, y, sw, sh))
            self.assertEqual(ask(self, "grab", lines), expect)
            self.assertGreater(sum(e[0] for e in expect), 100)

    def test_the_mask_copy_writes_the_alpha_of_the_rectangles(self) -> None:
        for number in (4, 5):
            game = Game(EXES[number])
            rng = random.Random(10 + number)
            cases, lines = [], []
            for _ in range(250):
                game.reset()
                iw, ih, mw, mh = (rng.randint(1, 90) for _ in range(4))
                ipx = bytes(rng.getrandbits(8) for _ in range(iw * ih * 4))
                mpx = bytes(rng.getrandbits(8) for _ in range(mw * mh * 4))
                isurf = game.surface(iw, ih, ABGR8888, ipx)
                iflag, mflag = rng.choice([(1, 1)] * 6 + [(0, 1), (1, 0)])
                _, image = game.sprite(isurf, iflag)
                mask, _ = game.sprite(game.surface(mw, mh, ARGB8888, mpx), mflag)
                x, y = rng.randint(0, iw + 5), rng.randint(0, ih + 5)
                r, rp = [0, 0, 0, 0], 0
                if rng.random() < 0.5:
                    rx, ry = rng.randint(0, mw - 1), rng.randint(0, mh - 1)
                    r = [rx, ry, rng.randint(rx, mw), rng.randint(ry, mh)]
                    rp = game.alloc(16)
                    for i, v in enumerate(r):
                        game.w32(rp + 4 * i, v)
                game.call(self.ALPHA[number], image, [mask, x, y, rp])
                cases.append((ipx, mpx, iw, mw, game.pixels(isurf), iflag and mflag))
                lines.append("%d %d %d %d %d %d %d %d %d %d %d\n" % (mw, mh, int(rp != 0), *r, x, y, iw, ih))
            copied = 0
            for (ipx, mpx, iw, mw, got, flags), answer in zip(cases, ask(self, "alpha", lines)):
                want = bytearray(ipx)
                if flags and answer[0] == 1:
                    _, sx, sy, dx, dy, w, h = answer
                    for j in range(h):
                        for i in range(w):
                            want[((dy + j) * iw + dx + i) * 4 + 3] = mpx[((sy + j) * mw + sx + i) * 4 + 3]
                    copied += 1
                self.assertEqual(got, bytes(want))
            self.assertGreater(copied, 80)


@unittest.skipUnless(HAVE_UNICORN and CL.is_file() and VV4.is_file() and VV5.is_file(),
                     "requires the VV4 and VV5 stock executables")
class TheRawCopy(unittest.TestCase):
    """The Tree of Life's and New Believers' raw copy (the splash video's frame; H12, as The Secret City's): the
    game's code copies exactly what hd_raw_copy_stride says, every byte of the screen."""

    RAW = {4: (0x403AA0, 800, 600), 5: (0x403A30, 1024, 768)}

    def test_the_copies_follow_the_rule(self) -> None:
        for number, (raw, sw, sh) in self.RAW.items():
            game = Game(EXES[number])
            rng = random.Random(30 + number)
            cases, lines = [], []
            screen_px = bytes(rng.getrandbits(8) for _ in range(sw * sh * 4))
            for case in range(300):
                game.reset()
                screen = game.surface(sw, sh, ARGB8888, screen_px)
                cx1, cy1 = rng.choice(((0, 0), (rng.randint(0, 200), rng.randint(0, 200))))
                cx2, cy2 = rng.choice(((sw - 1, sh - 1), (rng.randint(cx1, sw - 1), rng.randint(cy1, sh - 1))))
                gfx = game.gfx(screen, sw, sh, (cx1, cy1, cx2, cy2))
                w, h = rng.randint(-2, 70), rng.randint(-2, 50)
                x, y = rng.randint(-30, sw + 5), rng.randint(-30, sh + 5)
                if case % 3 == 0:   # inside the clip
                    w, h = rng.randint(1, max(1, min(70, cx2 - cx1 + 1))), rng.randint(1, max(1, min(50, cy2 - cy1 + 1)))
                    x, y = rng.randint(cx1, max(cx1, cx2 - w + 1)), rng.randint(cy1, max(cy1, cy2 - h + 1))
                skip = 0 if rng.random() < 0.85 else rng.choice((1, -1, 7))
                pitch = rng.choice((0, max(w, 0) * 4, max(w, 0) * 4 + 4 * rng.randint(1, 9), max(w, 0) * 4 + rng.randint(1, 3)))
                src_len = (max(h, 1) + 1) * (abs(pitch) // 4 + max(w, 1) + 4) * 4
                source = bytes(rng.getrandbits(8) for _ in range(src_len))
                at = game.alloc(src_len)
                game.uc.mem_write(at, source)
                game.call(raw, gfx, [x, y, w, h, skip, at, pitch])
                cases.append((x, y, w, h, source, game.pixels(screen)))
                lines.append("%d %d %d %d %d %d %d %d %d %d\n" % (x, y, w, h, skip, pitch, cx1, cy1, cx2, cy2))
            copied = 0
            for (x, y, w, h, source, got), answer in zip(cases, ask(self, "raw", lines)):
                stride = answer[0]
                want = bytearray(screen_px)
                if stride:
                    copied += 1
                    for row in range(h):
                        at = ((y + row) * sw + x) * 4
                        want[at:at + w * 4] = source[row * stride * 4:row * stride * 4 + w * 4]
                self.assertEqual(got, bytes(want), (number, x, y, w, h))
            self.assertGreater(copied, 80)


@unittest.skipUnless(HAVE_UNICORN and VV1.is_file() and VV4.is_file() and VV5.is_file(),
                     "requires the VV1, VV4 and VV5 stock executables")
class VV4AndVV5MatchANewHome(unittest.TestCase):
    """hd_math.h mirrors A New Home's arithmetic; these show the later games' compiled code computes the same."""

    EX = {1: 0x403D70, 4: 0x404CB0, 5: 0x404C40}
    RECT = {1: 0x403240, 4: 0x403BC0, 5: 0x403B50}
    LINE = {1: 0x403460, 4: 0x403E50, 5: 0x403DE0}

    @classmethod
    def setUpClass(cls) -> None:
        cls.games = {n: Game(EXES[n]) for n in (1, 4, 5)}

    def heap(self, game: Game) -> bytes:
        return bytes(game.uc.mem_read(HEAP, game.brk - HEAP))

    def test_the_ex_blitter(self) -> None:
        rng = random.Random(1212)
        down = 0
        for case in range(500):
            sw, sh = rng.randint(1, 40), rng.randint(1, 40)
            spx = bytearray(rng.getrandbits(8) for _ in range(sw * sh * 4))
            for i in range(3, len(spx), 4):
                spx[i] = rng.choice((0, 255, spx[i]))
            tpx = bytes(rng.getrandbits(8) for _ in range(120 * 90 * 4))
            sx1, sx2 = sorted(rng.sample(range(sw + 1), 2)) if sw > 1 else (0, 1)
            sy1, sy2 = sorted(rng.sample(range(sh + 1), 2)) if sh > 1 else (0, 1)
            m = max(sx2 - sx1, sy2 - sy1)
            kind = case % 4
            if kind == 0 and m >= 2:       # a box walk landing on exact integers
                scale = rng.randint(1, m - 1) / m
            elif kind in (0, 1):
                scale = rng.uniform(0.05, 0.999)
            elif kind == 2:
                scale = rng.uniform(1.001, 3.5)
            else:
                scale = 1.0
            alpha = rng.choice((1.0, rng.uniform(0.01, 0.999)))
            if scale == 1.0 and alpha == 1.0:
                alpha = 0.5
            down += scale < 1.0
            args = [rng.randint(-50, 130), rng.randint(-50, 100), sx1, sy1, sx2, sy2, ("f", alpha), ("f", scale),
                    rng.randint(0, 1)]
            heaps = {}
            for number, game in self.games.items():
                game.reset()
                game.alloc(0x10000)
                target = game.surface(120, 90, pixels=tpx)
                game.alloc(0x10000)
                src = game.surface(sw, sh, pixels=bytes(spx))
                gfx = game.gfx(target, 120, 90, (0, 0, 120, 90))
                game.alloc(0x10000)
                game.call(self.EX[number], gfx, [src] + args)
                heaps[number] = (self.heap(game), game.blits)
            self.assertEqual(heaps[4], heaps[1], (case, args))
            self.assertEqual(heaps[5], heaps[1], (case, args))
        self.assertGreater(down, 200)

    def test_the_rectangle_fill_and_the_line(self) -> None:
        one = f32(1.0 / 255.0)

        def facade(number: int, c: int) -> float:   # A New Home: c * (float)(1/255); VV4, VV5: c / 255.0
            return f32(c * one) if number == 1 else f32(c / 255.0)

        rng = random.Random(255)
        for case in range(600):
            tpx = bytes(rng.getrandbits(8) for _ in range(48 * 32 * 4))
            color = [rng.randrange(256) for _ in range(3)]
            if case < 256:
                color[case % 3] = case
            a = rng.choice((255, 0, 1, 254, rng.randrange(256)))
            rect = case % 2 == 0
            x1, x2 = rng.randint(-4, 52), rng.randint(-4, 52)
            y1, y2 = rng.randint(-4, 36), rng.randint(-4, 36)
            if rect:   # the fill takes (x1, y1) top-left, (x2, y2) bottom-right
                x1, x2 = sorted((x1, x2))
                y1, y2 = sorted((y1, y2))
            elif case % 10 == 1:
                y2 = y1   # straight lines: the fill
            elif case % 10 == 3:
                x2 = x1
            out = {}
            for number, game in self.games.items():
                game.reset()
                target = game.surface(48, 32, pixels=tpx)
                gfx = game.gfx(target, 48, 32, (2, 3, 44, 30))
                floats = [("f", facade(number, v)) for v in color + [a]]
                if rect:
                    rp = game.alloc(16)
                    for i, v in enumerate((x1, y1, x2, y2)):
                        game.w32(rp + 4 * i, v)
                    game.call(self.RECT[number], gfx, [rp] + floats)
                else:
                    game.call(self.LINE[number], gfx, [x1, y1, x2, y2] + floats)
                out[number] = (game.pixels(target), game.fills)
            self.assertEqual(out[4], out[1], (case, color, a))
            self.assertEqual(out[5], out[1], (case, color, a))


if __name__ == "__main__":
    unittest.main()
