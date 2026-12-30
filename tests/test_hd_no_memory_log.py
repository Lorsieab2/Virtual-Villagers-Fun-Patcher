"""HD Graphics' log says why a picture's HD art was not used: a file the game had no memory left to read is not called
"missing or damaged", and a sheet with no memory for its tile plan is not called one that cannot be cut.

native/vvfp_sharp_picture/hd_no_memory_harness.c runs hd_art.h's own loading code with malloc failing on
request.  It needs the 32-bit MSVC toolchain, not a graphics card.
"""
from __future__ import annotations

import struct
import subprocess
import tempfile
import unittest
import zlib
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


def _png(side: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + b"\x10\x20\x30\xff" * side for _ in range(side))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class WhyTheArtIsNotUsed(unittest.TestCase):
    @unittest.skipUnless(CL.is_file(), "the 32-bit MSVC toolchain is not installed")
    def test_no_memory_is_not_a_damaged_file(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vvfp_hd_mem_") as folder:
            out = Path(folder)
            (out / "good.png").write_bytes(_png(16))
            (out / "bad.png").write_bytes(b"not a picture")
            (out / "good.dds").write_bytes(b"DDS " + bytes(140))
            art = (NATIVE / "hd_art.h").read_text(encoding="utf-8")
            loading = art[:art.index("/* A draw from a picture with HD art:")]   # the draws need the whole renderer
            (out / "hd_art_loading.h").write_text(loading, encoding="utf-8")
            exe = out / "hd_no_memory_harness.exe"
            include, lib = SDK / "Include" / SDK_VERSION, SDK / "Lib" / SDK_VERSION
            made = subprocess.run(
                [str(CL), "/nologo", f"/Fo{out}\\", "/W3", "/I", str(out), "/I", str(NATIVE), "/I",
                 str(VS_TOOLS / "include"), "/I", str(include / "ucrt"), "/I",
                 str(include / "um"), "/I", str(include / "shared"),
                 str(NATIVE / "hd_no_memory_harness.c"), "/link", f"/LIBPATH:{VS_TOOLS / 'lib' / 'x86'}",
                 f"/LIBPATH:{lib / 'um' / 'x86'}", f"/LIBPATH:{lib / 'ucrt' / 'x86'}", f"/OUT:{exe}", "user32.lib"],
                capture_output=True, text=True, cwd=out, timeout=600)
            self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
            run = subprocess.run([str(exe), str(out)], capture_output=True, text=True, timeout=60)
            if run.returncode == 2:
                self.skipTest(run.stdout.strip())
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("ALL PASSED", run.stdout)
            self.assertEqual(run.stdout.count("PASS "), 10, run.stdout)

    def test_the_log_line_uses_it(self) -> None:
        text = (NATIVE / "hd_art.h").read_text(encoding="utf-8")
        self.assertRegex(text, r'j->read_ok \? "no graphics memory for it" :\s+j->no_memory \? "the game had no memory')


if __name__ == "__main__":
    unittest.main()
