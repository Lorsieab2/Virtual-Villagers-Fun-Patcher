"""HD Graphics, a 1x picture enlarged (it has no HD art, or its HD art is not loaded now): no thin line from the sheet's
next cell between a dialog's tiles, no gray outline around a white icon (reported in the Virtual Families patchers,
2026-12-28, whose renderer this is).

* native/vvfp_sharp_picture/hd_soft_harness.c draws both on the real graphics card, in a hidden window: with the card's
  linear filter, as before (the line and the outline must show, or the check proves nothing), and with
  hd_shaders.hlsl's soft draws.  It needs the 32-bit MSVC toolchain, the Windows SDK's fxc and a Direct3D 9Ex device.
* Every draw of a picture that is not HD art goes through hd_draw_plain, which picks the soft draws.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native" / "vvfp_sharp_picture"
VS_TOOLS = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025")
if not VS_TOOLS.is_dir():
    VS_TOOLS = max(VS_TOOLS.parent.glob("14.*"), key=lambda p: tuple(int(n) for n in p.name.split(".")),
                   default=VS_TOOLS)
CL = VS_TOOLS / "bin" / "Hostx64" / "x86" / "cl.exe"
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")
SDK_VERSION = "10.0.26100.0"
FXC = SDK / "bin" / SDK_VERSION / "x86" / "fxc.exe"
KINDS = ("tex", "sdl", "ex", "tint")


class OnTheGraphicsCard(unittest.TestCase):
    @unittest.skipUnless(CL.is_file() and FXC.is_file(), "the 32-bit MSVC toolchain and fxc are not installed")
    def test_no_line_and_no_outline(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vvfp_hd_soft_") as folder:
            out = Path(folder)
            for entry in ("vs_draw", *(f"ps_{k}" for k in KINDS), *(f"ps_soft_{k}" for k in KINDS)):
                made = subprocess.run(
                    [str(FXC), "/nologo", "/T", "vs_3_0" if entry == "vs_draw" else "ps_3_0", "/E", entry, "/O3",
                     "/Vn", f"g_hd_{entry}", "/Fh", str(out / f"hd_{entry}.h"), str(NATIVE / "hd_shaders.hlsl")],
                    capture_output=True, text=True, timeout=120)
                self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
            exe = out / "hd_soft_harness.exe"
            include, lib = SDK / "Include" / SDK_VERSION, SDK / "Lib" / SDK_VERSION
            made = subprocess.run(
                [str(CL), "/nologo", f"/Fo{out}\\", "/O2", "/W4", "/WX", "/I", str(out), "/I",
                 str(VS_TOOLS / "include"), "/I", str(include / "ucrt"), "/I", str(include / "um"), "/I",
                 str(include / "shared"), str(NATIVE / "hd_soft_harness.c"), "/link",
                 f"/LIBPATH:{VS_TOOLS / 'lib' / 'x86'}", f"/LIBPATH:{lib / 'um' / 'x86'}",
                 f"/LIBPATH:{lib / 'ucrt' / 'x86'}", f"/OUT:{exe}", "d3d9.lib", "user32.lib"],
                capture_output=True, text=True, cwd=out, timeout=600)
            self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
            if run.returncode == 2:
                self.skipTest(run.stdout.strip())
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("ALL PASSED", run.stdout)
            self.assertEqual(run.stdout.count("PASS "), 10, run.stdout)


class EveryEnlargedDraw(unittest.TestCase):
    def setUp(self) -> None:
        self.render = (NATIVE / "hd_render.h").read_text(encoding="utf-8")
        self.focus = (NATIVE / "hd_focus.h").read_text(encoding="utf-8")

    def _body(self, text: str, head: str) -> str:
        start = text.index(head)
        return text[start:text.index("\n}\n", start)]

    def test_the_draws_go_through_one_function(self) -> None:
        self.assertIn("hd_draw_plain(c, ps,", self._body(self.render, "static void hd_draw_cmd("))
        self.assertIn("hd_draw_plain(c, ps,", self._body(self.focus, "static void hd_focus_draw_grab("))
        self.assertIn("hd_draw_plain(c, hd_ps_tex,", self._body(self.focus, "static void hd_focus_draw_alpha("))

    def test_only_hd_art_is_drawn_with_the_cards_filter(self) -> None:
        self.assertNotIn("D3DTEXF_LINEAR", self.focus)
        self.assertNotIn("D3DTEXF_LINEAR", self.render)

    def test_each_shader_has_its_soft_one(self) -> None:
        plain = self._body(self.render, "static void hd_draw_plain(")
        for kind in KINDS:
            with self.subTest(kind=kind):
                self.assertIn(f"hd_ps_soft_{kind}", plain)
                self.assertIn(f"g_hd_ps_soft_{kind}, &hd_ps_soft_{kind}", self.render)
                self.assertIn(f"SP_RELEASE(hd_ps_soft_{kind});", self.render)

    def test_the_build_makes_them(self) -> None:
        build = (ROOT / "scripts" / "build_vvfp_sharp_picture.ps1").read_text(encoding="utf-8")
        self.assertEqual(sorted(re.findall(r'@\("ps_soft_(\w+)", "ps_3_0"\)', build)), sorted(KINDS))


if __name__ == "__main__":
    unittest.main()
