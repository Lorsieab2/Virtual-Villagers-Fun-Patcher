"""Every native path under LDW is cut from the executable's name as the engine cuts it: at the FIRST dot.

Every game's SavePath ends the save folder's name at the first dot of the executable's file name
(strchr(name, '.')), so "Virtual Villagers - Modded 1.5.exe" saves in LDW\\"Virtual Villagers - Modded 1".
Companions used to cut at the last dot and looked in a folder the game never writes
(docs/wip/custom-save-folder-plan.md, section 1).  native/shared/exe_stem.h is now the one cut:

* every native source that asks Windows for Documents cuts the name with it, and none keeps a cut of its own
  (a last-dot search, or stripping only ".exe");
* the helper itself, compiled and run where MSVC is installed, cuts as the engine does.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
SUFFIXES = {".c", ".h", ".inc"}

DOCUMENTS = re.compile(r"SHGet(Special)?FolderPath[AW]?\s*\(")
OWN_CUTS = [
    re.compile(r"\b(strrchr|wcsrchr)\s*\([^;]*,\s*L?'\.'\s*\)"),            # dot = strrchr(base, '.')
    re.compile(r"if\s*\(\s*\*p\s*==\s*L?'\.'\s*\)\s*\{?\s*dot\s*=\s*p"),       # a loop keeping the last dot
    re.compile(r"\}\s*else\s+if\s*\(\s*\*p\s*==\s*L?'\.'\s*\)\s*\{\s*dot\s*=\s*p\s*;"),
    re.compile(r"ext\[1\]\s*==\s*'e'"),                                     # stripping only ".exe"
]


def is_harness(path: Path) -> bool:
    """A test program, never shipped: its own name has no dot but the extension's, so its cut changes nothing."""
    return "harness" in path.stem


def sources() -> list[Path]:
    """Every native source that ships (in a companion DLL or a header they share)."""
    return sorted(p for p in NATIVE.rglob("*") if p.suffix in SUFFIXES and p.is_file() and not is_harness(p))


def code(path: Path) -> str:
    """The source without its comments (a comment may quote the old code)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.name == "save_layout.h":
        # vv_layout_short_name cuts the name of a LOG or DATA file at its extension, never the game's exe.
        text, cuts = re.subn(r"^static void vv_layout_short_name\(.*?^\}", " ", text, flags=re.S | re.M)
        assert cuts == 1, "vv_layout_short_name moved: look at this exception again"
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


class EveryCutIsTheEnginesTests(unittest.TestCase):
    def test_every_documents_lookup_cuts_the_name_with_the_helper(self) -> None:
        users = [p for p in sources() if DOCUMENTS.search(code(p))]
        self.assertTrue(users)
        for path in users:
            text = code(path)
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertRegex(text, r"vv_exe_stem_(a|w|span_a)\s*\(|vv_save_data_path\s*\(|vv_save_folder(_w)?\s*\(",
                                 "builds a path under Documents without exe_stem.h")

    def test_no_source_keeps_a_cut_of_its_own(self) -> None:
        for path in sources():
            text = code(path)
            for pattern in OWN_CUTS:
                with self.subTest(file=str(path.relative_to(ROOT)), pattern=pattern.pattern):
                    self.assertIsNone(pattern.search(text))


VS = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC")
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")


def _toolchain() -> tuple[Path, str] | None:
    """Any installed MSVC and SDK: the test program is not a shipped binary."""
    if not VS.is_dir() or not (SDK / "Include").is_dir():
        return None
    tools = next((f for f in sorted(VS.iterdir(), reverse=True)
                  if (f / "bin" / "Hostx64" / "x86" / "cl.exe").is_file()), None)
    sdks = sorted(p.name for p in (SDK / "Include").iterdir() if (p / "um" / "windows.h").is_file())
    return (tools, sdks[-1]) if tools and sdks else None


PROGRAM = r"""
#include <stdio.h>
#include "exe_stem.h"
int main(void) {
    static const char *cases[] = {
        "C:\\Games\\VV\\Virtual Villagers.exe", "C:\\Games\\VV\\Virtual Villagers - Modded 1.5.exe",
        "C:\\a.b\\c.d.e.exe", "C:\\x\\NoDot", "Plain.exe", ".exe",
    };
    int i;
    for (i = 0; i < 6; ++i) {
        char a[260];
        wchar_t w[260];
        int length;
        const char *span;
        lstrcpyA(a, cases[i]);
        MultiByteToWideChar(CP_ACP, 0, cases[i], -1, w, 260);
        span = vv_exe_stem_span_a(cases[i], &length);
        printf("%s|%ls|%.*s\n", vv_exe_stem_a(a), vv_exe_stem_w(w), length, span);
    }
    return 0;
}
"""


@unittest.skipUnless(sys.platform == "win32" and _toolchain() is not None, "MSVC is not installed")
class HelperTests(unittest.TestCase):
    def test_the_helper_cuts_at_the_first_dot_after_the_last_backslash(self) -> None:
        tools, sdk = _toolchain()
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "stem.c").write_text(PROGRAM, encoding="ascii")
            env = dict(os.environ)
            env["INCLUDE"] = ";".join(str(p) for p in (NATIVE / "shared", tools / "include",
                                                         SDK / "Include" / sdk / "um", SDK / "Include" / sdk / "shared",
                                                         SDK / "Include" / sdk / "ucrt"))
            env["LIB"] = ";".join(str(p) for p in (tools / "lib" / "x86", SDK / "Lib" / sdk / "um" / "x86",
                                                     SDK / "Lib" / sdk / "ucrt" / "x86"))
            built = subprocess.run([str(tools / "bin" / "Hostx64" / "x86" / "cl.exe"), "/nologo", "/W4", "/WX",
                                    "stem.c", "/link", "kernel32.lib"], cwd=temp, env=env,
                                   capture_output=True, text=True, timeout=300)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            run = subprocess.run([str(Path(temp) / "stem.exe")], capture_output=True, text=True, timeout=60)
        lines = run.stdout.splitlines()
        expected = ["Virtual Villagers", "Virtual Villagers - Modded 1", "c", "NoDot", "Plain", ""]
        self.assertEqual(lines, [f"{e}|{e}|{e}" for e in expected])


if __name__ == "__main__":
    unittest.main()
