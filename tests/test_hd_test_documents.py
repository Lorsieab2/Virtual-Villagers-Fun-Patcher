"""The TEST build's Documents redirect (native/vvfp_sharp_picture/hd_test.h, VVFP_TEST only): a live test run on a
copy of a game writes nothing outside VVFP_TEST_DOCUMENTS.

On 2026-12-12 a live run with Story / Cheat Upgrades wrote its Story Purchases file into the real Documents\\LDW: the
redirect then replaced only the game executable's SHGetSpecialFolderPathA import, and every companion asks shell32
through its own.  Now shell32's eight Documents lookups are hot-patched for the whole process, as the save folder
companion does.  The harness (hd_test_documents_harness.c) loads the test DLL, runs VvfpStartup, checks the eight
lookups and a companion's own import, and has paid_purchases.h's own path code make and write the Story Purchases
file: it must land in the test Documents, and nothing may be made under the real Documents\\LDW.
"""
from __future__ import annotations

import ctypes
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native" / "vvfp_sharp_picture"
HARNESS = NATIVE / "hd_test_documents_harness.c"
TEST_H = NATIVE / "hd_test.h"
DLL = ROOT / "assets" / "sharp_picture" / "VVFP Sharp Picture.dll"
TEST_DLL = ROOT / "tests" / "test_dlls" / "VVFP Sharp Picture.test.dll"
VS_TOOLS = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025")
if not VS_TOOLS.is_dir():
    VS_TOOLS = max(VS_TOOLS.parent.glob("14.*"), key=lambda p: tuple(int(n) for n in p.name.split(".")),
                   default=VS_TOOLS)
CL = VS_TOOLS / "bin" / "Hostx64" / "x86" / "cl.exe"
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")
SDK_VERSION = "10.0.26100.0"
EXE_NAME = "hd_test_documents_harness"
LOOKUPS = ("SHGetFolderPathA", "SHGetFolderPathW", "SHGetSpecialFolderPathA", "SHGetSpecialFolderPathW",
           "SHGetKnownFolderPath", "SHGetKnownFolderIDList", "SHGetSpecialFolderLocation", "SHGetFolderLocation")


def real_documents() -> Path:
    buffer = ctypes.create_unicode_buffer(260)
    assert ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer) == 0
    return Path(buffer.value)


class TheSource(unittest.TestCase):
    def test_all_eight_lookups_for_the_whole_process(self) -> None:
        text = TEST_H.read_text(encoding="utf-8")
        for name in LOOKUPS:
            with self.subTest(name=name):
                self.assertIn(f'"{name}"', text)
        self.assertNotIn("IMAGE_DIRECTORY_ENTRY_IMPORT", text, "never only one module's imports again")
        self.assertIn("ExitProcess(HD_TEST_DOCS_REFUSED)", text, "a redirect that cannot go in ends the run")
        # all eight or none, written the one way every companion writes code
        self.assertIn("vvfp_install_sites(sites, count)", text)
        self.assertNotIn("PAGE_EXECUTE_READWRITE", text)
        # a lookup another module patched first (the save folder companion) is gone on to, not refused
        self.assertIn("f[0] == 0xEB && f[1] == 0xF9 && f[-5] == 0xE9", text)

    def test_first_thing_in_startup_and_only_in_the_test_build(self) -> None:
        source = (NATIVE / "vvfp_sharp_picture.c").read_text(encoding="utf-8")
        startup = source[source.index("void __stdcall VvfpStartup("):]
        startup = startup[:startup.index("\n}\n")]
        self.assertRegex(startup, r"\(void\)shipped;\s*#ifdef VVFP_TEST\s*hd_test_documents\(\);")
        self.assertEqual(startup.count("hd_test_documents"), 1)
        render = (NATIVE / "hd_render.h").read_text(encoding="utf-8")
        self.assertRegex(render, r'#ifdef VVFP_TEST\s*#include "hd_test.h"\s*#endif')

    @unittest.skipUnless(DLL.is_file(), "the shipped DLL is not built")
    def test_the_shipped_dll_has_no_redirect(self) -> None:
        names = {s.name.decode() for s in pefile.PE(str(DLL)).DIRECTORY_ENTRY_EXPORT.symbols if s.name}
        self.assertNotIn("VvfpSharpPictureTestDocuments", names)
        self.assertNotIn(b"VVFP_TEST_DOCUMENTS", DLL.read_bytes())


@unittest.skipUnless(CL.is_file(), "the 32-bit MSVC toolchain is not installed")
@unittest.skipUnless(TEST_DLL.is_file(), "the test DLL is not built")
class ARun(unittest.TestCase):
    """The harness, built from source, in its own process for each mode (the redirect lasts for the process)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="vvfp_hd_docs_")
        out = Path(cls.tmp.name)
        cls.exe = out / f"{EXE_NAME}.exe"
        build = subprocess.run(
            [str(CL), "/nologo", f"/Fo{out}\\", "/O2", "/W3", "/MT",
             "/I", str(VS_TOOLS / "include"), "/I", str(SDK / "Include" / SDK_VERSION / "um"),
             "/I", str(SDK / "Include" / SDK_VERSION / "shared"), "/I", str(SDK / "Include" / SDK_VERSION / "ucrt"),
             str(HARNESS), "/link", f"/LIBPATH:{VS_TOOLS / 'lib' / 'x86'}",
             f"/LIBPATH:{SDK / 'Lib' / SDK_VERSION / 'um' / 'x86'}",
             f"/LIBPATH:{SDK / 'Lib' / SDK_VERSION / 'ucrt' / 'x86'}", f"/OUT:{cls.exe}",
             "kernel32.lib", "user32.lib", "advapi32.lib", "shell32.lib", "ole32.lib"],
            capture_output=True, text=True, cwd=out, timeout=600)
        if build.returncode != 0:
            cls.tmp.cleanup()
            raise AssertionError(build.stdout + build.stderr)
        cls.real_tree = real_documents() / "LDW" / EXE_NAME
        cls.tree_before = cls.real_tree.exists()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def run_harness(self, *args: str) -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items() if k.upper() != "VVFP_TEST_DOCUMENTS"}
        return subprocess.run([str(self.exe), str(TEST_DLL), *args], capture_output=True, text=True, timeout=300,
                              env=env)

    def test_without_the_variable_nothing_is_redirected(self) -> None:
        run = self.run_harness("off")
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn("ALL PASSED", run.stdout)

    def test_nothing_is_written_outside_the_test_documents(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vvfp_test_documents_") as docs:
            run = self.run_harness("on", docs)
            self.assertEqual(run.returncode, 0, run.stdout)
            self.assertIn("ALL PASSED", run.stdout)
            written = Path(re.search(r"^PATH (.+)$", run.stdout, re.M).group(1).strip())
            self.assertTrue(written.is_file())
            self.assertTrue(written.is_relative_to(Path(docs) / "LDW" / EXE_NAME), written)
            self.assertIn("Story Purchases", written.name)
        if not self.tree_before:
            self.assertFalse(self.real_tree.exists(), "a folder was made under the real Documents\\LDW")


if __name__ == "__main__":
    unittest.main()
