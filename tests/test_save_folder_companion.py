""""VVFP Save Folder.dll", started by "VVFP Startup.dll", answers the player's save root for Documents.

A small host program stands in for a game: it loads the committed VVFP Startup.dll from the patcher's files folder
beside it, calls VvfpStartup(1, 0) as the startup stub would (no other companion), and prints what the four shell32
Documents functions answer, before and after.  Every save root is under a temporary folder; the real Documents is
only ever read (its path is printed for the pass-through cases), never written.

Skipped where no MSVC is installed (the host is compiled; the DLLs are the committed ones).
"""
from __future__ import annotations

import ctypes
import os
import shutil
import string
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import patcher_files  # noqa: E402
import vv_save_folder  # noqa: E402

VS = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC")
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")
STARTUP = ROOT / "assets" / "startup" / "VVFP Startup.dll"
SAVE_FOLDER = ROOT / "assets" / "save_folder" / "VVFP Save Folder.dll"


def _toolchain() -> Path | None:
    """Any installed MSVC: the host is not a committed binary, so its exact version does not matter."""
    if not VS.is_dir():
        return None
    for folder in sorted(VS.iterdir(), reverse=True):
        if (folder / "bin" / "Hostx64" / "x86" / "cl.exe").is_file():
            return folder
    return None


def _sdk_version() -> str | None:
    include = SDK / "Include"
    if not include.is_dir():
        return None
    versions = sorted(p.name for p in include.iterdir() if (p / "um" / "windows.h").is_file())
    return versions[-1] if versions else None


HOST = r"""
#include <windows.h>
#include <stdio.h>
typedef HRESULT (WINAPI *fa)(HWND, int, HANDLE, DWORD, LPSTR);
typedef HRESULT (WINAPI *fw)(HWND, int, HANDLE, DWORD, LPWSTR);
typedef BOOL (WINAPI *sa)(HWND, LPSTR, int, BOOL);
typedef BOOL (WINAPI *sw)(HWND, LPWSTR, int, BOOL);
typedef void (__stdcall *startup_fn)(int, unsigned int);
static void hex_a(const char *label, const char *text) {
    printf("%s=", label);
    for (; *text; ++text) printf("%02X", (unsigned char)*text);
    printf("\n");
}
static void hex_w(const char *label, const wchar_t *text) {
    printf("%s=", label);
    for (; *text; ++text) printf("%04X", (unsigned)*text);
    printf("\n");
}
static void ask(const char *when, int csidl) {
    HMODULE shell = LoadLibraryW(L"shell32.dll");
    char a[MAX_PATH], label[32];
    wchar_t w[MAX_PATH];
    a[0] = 0; w[0] = 0;
    sprintf(label, "%s_sa", when);
    ((sa)GetProcAddress(shell, "SHGetSpecialFolderPathA"))(NULL, a, csidl, TRUE); hex_a(label, a);
    sprintf(label, "%s_sw", when);
    ((sw)GetProcAddress(shell, "SHGetSpecialFolderPathW"))(NULL, w, csidl, TRUE); hex_w(label, w);
    a[0] = 0; w[0] = 0;
    sprintf(label, "%s_fa", when);
    ((fa)GetProcAddress(shell, "SHGetFolderPathA"))(NULL, csidl | 0x8000, NULL, 0, a); hex_a(label, a);
    sprintf(label, "%s_fw", when);
    ((fw)GetProcAddress(shell, "SHGetFolderPathW"))(NULL, csidl, NULL, 0, w); hex_w(label, w);
}
int main(void) {
    wchar_t path[1024];
    DWORD n = GetModuleFileNameW(NULL, path, 1024);
    HMODULE m;
    startup_fn startup;
    while (n > 0 && path[n - 1] != L'\\') { --n; }
    lstrcpyW(path + n, L"Virtual Villagers Fun Patcher Files\\VVFP Startup.dll");
    ask("before", 5);
    ask("other_before", 0x1a);
    m = LoadLibraryW(path);
    startup = m ? (startup_fn)GetProcAddress(m, "VvfpStartup") : NULL;
    if (!startup) { puts("no loader"); return 2; }
    startup(1, 0);
    printf("loaded=%d\n", GetModuleHandleW(L"VVFP Save Folder.dll") != NULL);
    ask("after", 5);
    ask("other_after", 0x1a);
    return 0;
}
"""


@unittest.skipUnless(sys.platform == "win32", "Windows only")
@unittest.skipUnless(_toolchain() is not None and _sdk_version() is not None, "MSVC is not installed")
@unittest.skipUnless(STARTUP.is_file() and SAVE_FOLDER.is_file(), "the DLLs are not in this checkout")
class SaveFolderCompanionTests(unittest.TestCase):
    temp: tempfile.TemporaryDirectory
    host: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        tools, sdk = _toolchain(), _sdk_version()
        build = Path(cls.temp.name) / "build"
        build.mkdir()
        (build / "host.c").write_text(HOST, encoding="ascii")
        env = dict(os.environ)
        env["INCLUDE"] = ";".join(str(p) for p in (tools / "include", SDK / "Include" / sdk / "um",
                                                     SDK / "Include" / sdk / "shared", SDK / "Include" / sdk / "ucrt"))
        env["LIB"] = ";".join(str(p) for p in (tools / "lib" / "x86", SDK / "Lib" / sdk / "um" / "x86",
                                                 SDK / "Lib" / sdk / "ucrt" / "x86"))
        result = subprocess.run([str(tools / "bin" / "Hostx64" / "x86" / "cl.exe"), "/nologo", "/O1", "/MT",
                                 "host.c", "/link", "kernel32.lib"], cwd=build, env=env,
                                capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            raise RuntimeError(result.stdout + result.stderr)
        cls.host = build / "host.exe"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def run_game(self, choice: bytes | None, name: str) -> dict[str, str]:
        game = Path(self.temp.name) / name
        files = game / patcher_files.PATCHER_FILES_FOLDER
        files.mkdir(parents=True)
        shutil.copy2(self.host, game / "Virtual Villagers.exe")
        shutil.copy2(STARTUP, files / STARTUP.name)
        shutil.copy2(SAVE_FOLDER, files / SAVE_FOLDER.name)
        if choice is not None:
            (files / vv_save_folder.CHOICE_FILE).write_bytes(choice)
        result = subprocess.run([str(game / "Virtual Villagers.exe")], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        answers = {}
        for line in result.stdout.splitlines():
            key, _, value = line.partition("=")
            if key.endswith(("_sw", "_fw")):
                answers[key] = "".join(chr(int(value[i:i + 4], 16)) for i in range(0, len(value), 4))
            elif key.endswith(("_sa", "_fa")):
                answers[key] = bytes.fromhex(value).decode("mbcs")
            else:
                answers[key] = value
        # Other folders are never touched.
        for kind in ("sa", "sw", "fa", "fw"):
            self.assertEqual(answers[f"other_before_{kind}"], answers[f"other_after_{kind}"])
        return answers

    def assert_documents(self, answers: dict[str, str]) -> None:
        for kind in ("sa", "sw", "fa", "fw"):
            self.assertEqual(answers[f"after_{kind}"], answers[f"before_{kind}"], kind)

    def test_without_a_choice_file_nothing_is_loaded_or_changed(self) -> None:
        answers = self.run_game(None, "none")
        self.assertEqual(answers["loaded"], "0")
        self.assert_documents(answers)

    def test_an_empty_folder_is_documents(self) -> None:
        answers = self.run_game(b"version=1\nfolder=\n", "empty")
        self.assertEqual(answers["loaded"], "1")
        self.assert_documents(answers)

    def test_a_chosen_root_is_answered_and_made(self) -> None:
        root = Path(self.temp.name) / "Saves Here" / "VV"
        answers = self.run_game(f"version=1\nfolder={root}\n".encode(), "custom")
        self.assertEqual(answers["loaded"], "1")
        self.assertTrue(root.is_dir())
        for kind in ("sa", "sw", "fa", "fw"):
            self.assertEqual(os.path.normcase(answers[f"after_{kind}"]), os.path.normcase(str(root)), kind)

    def test_a_name_outside_the_ansi_code_page_is_one_folder_for_both_apis(self) -> None:
        root = Path(self.temp.name) / "Sauvegardes 村人たち"
        answers = self.run_game(f"version=1\nfolder={root}\n".encode("utf-8"), "unicode")
        wide, narrow = answers["after_sw"], answers["after_sa"]
        if wide == answers["before_sw"]:
            # No short name on this volume: both go to Documents, together.
            self.assert_documents(answers)
            return
        self.assertEqual(os.path.normcase(wide), os.path.normcase(str(root)))
        self.assertEqual(answers["after_fw"], wide)
        long_name = ctypes.create_unicode_buffer(1024)
        self.assertTrue(ctypes.windll.kernel32.GetLongPathNameW(narrow, long_name, 1024))
        self.assertEqual(os.path.normcase(long_name.value), os.path.normcase(str(root)))

    def test_a_root_that_cannot_be_made_falls_back_to_documents(self) -> None:
        used = ctypes.windll.kernel32.GetLogicalDrives()
        free = next((letter for i, letter in enumerate(string.ascii_uppercase) if i > 3 and not used & (1 << i)),
                    None)
        if free is None:
            self.skipTest("no free drive letter")
        answers = self.run_game(f"version=1\nfolder={free}:\\Saves\n".encode(), "missing")
        self.assertEqual(answers["loaded"], "1")
        self.assert_documents(answers)

    def test_an_unusable_file_changes_nothing(self) -> None:
        root = Path(self.temp.name) / "never"
        answers = self.run_game(f"version=2\nfolder={root}\n".encode(), "later")
        self.assert_documents(answers)
        self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()
