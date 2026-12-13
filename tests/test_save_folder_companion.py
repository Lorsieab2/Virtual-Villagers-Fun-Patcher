"""The save folder companion answers the player's save root for every Documents lookup, or for none.

The owner's "Full coverage" decision (2026-12-11, every patcher): shell32's eight Documents lookups are redirected
all together or not at all, only for the current user's Documents, and any failure means stock Documents, a log
line and ONE notice at start (docs/wip/custom-save-folder-plan.md).

The companion is compiled from native/vvfp_save_folder/ into a temporary folder with any installed MSVC (it is a
test build, never shipped: SAVE_FOLDER_NO_NOTICE_BOX writes the notice to the log only, so no window opens).  A
small host program stands in for a game: it asks all eight lookups for Documents and for another folder, loads the
companion by full path, calls VvfpStartup twice, and asks again.  Every save root is under a temporary folder; the
real Documents is only ever read (its path is printed for the pass-through cases), never written.

The committed loader ("VVFP Startup.dll") is checked too, where the DLLs are in this checkout.
"""
from __future__ import annotations

import ctypes
import os
import re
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

NATIVE = ROOT / "native" / "vvfp_save_folder"
VS = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC")
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")
STARTUP = ROOT / "assets" / "startup" / "VVFP Startup.dll"
SAVE_FOLDER = ROOT / "assets" / "save_folder" / "VVFP Save Folder.dll"
DLL_NAME = "VVFP Save Folder.dll"
LOG_NAME = "VVFP Save Folder Log.txt"
GAME = "My Game.v2.exe"                      # the engine's name ends at the first dot: "My Game"
KINDS = ("sa", "sw", "fa", "fw", "kp", "kl", "sl", "fl")
NOTICE = "Your chosen save folder couldn't be used; this session saves to Documents\\LDW\\My Game."


def _toolchain() -> Path | None:
    """Any installed MSVC: neither program is a shipped binary, so its exact version does not matter."""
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
typedef HRESULT (WINAPI *fa_fn)(HWND, int, HANDLE, DWORD, LPSTR);
typedef HRESULT (WINAPI *fw_fn)(HWND, int, HANDLE, DWORD, LPWSTR);
typedef BOOL (WINAPI *sa_fn)(HWND, LPSTR, int, BOOL);
typedef BOOL (WINAPI *sw_fn)(HWND, LPWSTR, int, BOOL);
typedef HRESULT (WINAPI *kp_fn)(const GUID *, DWORD, HANDLE, PWSTR *);
typedef HRESULT (WINAPI *kl_fn)(const GUID *, DWORD, HANDLE, void **);
typedef HRESULT (WINAPI *sl_fn)(HWND, int, void **);
typedef HRESULT (WINAPI *fl_fn)(HWND, int, HANDLE, DWORD, void **);
typedef BOOL (WINAPI *from_list_fn)(const void *, LPWSTR);
typedef void (WINAPI *free_fn)(void *);
typedef void (__stdcall *startup_fn)(int, unsigned int);
static const GUID documents = {0xFDD39AD0, 0x238F, 0x46AF, {0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7}};
static const GUID roaming = {0x3EB685DB, 0x65F9, 0x4CF6, {0xA0, 0x3A, 0xE3, 0xEF, 0x65, 0x72, 0x9F, 0x3D}};
static HMODULE shell;
static free_fn co_free;
static from_list_fn from_list;
static void hex_a(const char *when, const char *kind, const char *text) {
    printf("%s_%s=", when, kind);
    for (; *text; ++text) printf("%02X", (unsigned char)*text);
    printf("\n");
}
static void hex_w(const char *when, const char *kind, const wchar_t *text) {
    printf("%s_%s=", when, kind);
    for (; *text; ++text) printf("%04X", (unsigned)*text);
    printf("\n");
}
static void list(const char *when, const char *kind, HRESULT hr, void *pidl) {
    wchar_t w[MAX_PATH];
    w[0] = 0;
    if (SUCCEEDED(hr) && pidl != NULL) {
        from_list(pidl, w);
        co_free(pidl);
    }
    hex_w(when, kind, w);
}
static void ask(const char *when, int csidl, const GUID *id) {
    char a[MAX_PATH];
    wchar_t w[MAX_PATH];
    PWSTR p = NULL;
    void *pidl = NULL;
    HRESULT hr;
    a[0] = 0; ((sa_fn)GetProcAddress(shell, "SHGetSpecialFolderPathA"))(NULL, a, csidl, TRUE); hex_a(when, "sa", a);
    w[0] = 0; ((sw_fn)GetProcAddress(shell, "SHGetSpecialFolderPathW"))(NULL, w, csidl, TRUE); hex_w(when, "sw", w);
    a[0] = 0; ((fa_fn)GetProcAddress(shell, "SHGetFolderPathA"))(NULL, csidl | 0x8000, NULL, 0, a); hex_a(when, "fa", a);
    w[0] = 0; ((fw_fn)GetProcAddress(shell, "SHGetFolderPathW"))(NULL, csidl, NULL, 0, w); hex_w(when, "fw", w);
    w[0] = 0; ((fw_fn)GetProcAddress(shell, "SHGetFolderPathW"))(NULL, csidl, (HANDLE)-1, 0, w);
    hex_w(when, "fwdefault", w);
    hr = ((kp_fn)GetProcAddress(shell, "SHGetKnownFolderPath"))(id, 0, NULL, &p);
    hex_w(when, "kp", SUCCEEDED(hr) && p != NULL ? p : L"");
    if (p != NULL) co_free(p);
    p = NULL;
    hr = ((kp_fn)GetProcAddress(shell, "SHGetKnownFolderPath"))(id, 0, (HANDLE)-1, &p);
    hex_w(when, "kpdefault", SUCCEEDED(hr) && p != NULL ? p : L"");
    if (p != NULL) co_free(p);
    pidl = NULL; hr = ((kl_fn)GetProcAddress(shell, "SHGetKnownFolderIDList"))(id, 0, NULL, &pidl);
    list(when, "kl", hr, pidl);
    pidl = NULL; hr = ((sl_fn)GetProcAddress(shell, "SHGetSpecialFolderLocation"))(NULL, csidl, &pidl);
    list(when, "sl", hr, pidl);
    pidl = NULL; hr = ((fl_fn)GetProcAddress(shell, "SHGetFolderLocation"))(NULL, csidl, NULL, 0, &pidl);
    list(when, "fl", hr, pidl);
}
int main(int argc, char **argv) {
    wchar_t path[1024];
    wchar_t root[MAX_PATH];
    DWORD n = GetModuleFileNameW(NULL, path, 1024);
    HMODULE m;
    startup_fn startup;
    shell = LoadLibraryW(L"shell32.dll");
    co_free = (free_fn)GetProcAddress(LoadLibraryW(L"ole32.dll"), "CoTaskMemFree");
    from_list = (from_list_fn)GetProcAddress(shell, "SHGetPathFromIDListW");
    ask("before", 5, &documents);
    ask("other_before", 0x1a, &roaming);
    if (argc > 2 && strcmp(argv[1], "break") == 0) {
        /* Another program already changed one entry: the companion must patch none. */
        unsigned char *f = (unsigned char *)GetProcAddress(shell, argv[2]);
        DWORD old;
        VirtualProtect(f, 2, PAGE_EXECUTE_READWRITE, &old);
        f[0] = 0x90;
        f[1] = 0x90;
        VirtualProtect(f, 2, old, &old);
    }
    while (n > 0 && path[n - 1] != L'\\') { --n; }
    lstrcpyW(path + n, L"Files\\VVFP Save Folder.dll");
    m = LoadLibraryW(path);
    startup = m ? (startup_fn)GetProcAddress(m, "VvfpStartup") : NULL;
    if (!startup) { puts("no companion"); return 2; }
    startup(1, 0);
    startup(1, 0);
    ask("after", 5, &documents);
    ask("other_after", 0x1a, &roaming);
    if (argc > 1 && strcmp(argv[1], "unplug") == 0) {
        /* The root stops being a folder during play. */
        HANDLE h;
        root[0] = 0;
        ((sw_fn)GetProcAddress(shell, "SHGetSpecialFolderPathW"))(NULL, root, 5, FALSE);
        RemoveDirectoryW(root);
        h = CreateFileW(root, GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
        if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
        ask("late", 5, &documents);
        ask("later", 5, &documents);
        DeleteFileW(root);
    }
    return 0;
}
"""


def _environment(tools: Path, sdk: str) -> dict[str, str]:
    env = dict(os.environ)
    env["INCLUDE"] = ";".join(str(p) for p in (tools / "include", SDK / "Include" / sdk / "um",
                                                 SDK / "Include" / sdk / "shared", SDK / "Include" / sdk / "ucrt"))
    env["LIB"] = ";".join(str(p) for p in (tools / "lib" / "x86", SDK / "Lib" / sdk / "um" / "x86",
                                             SDK / "Lib" / sdk / "ucrt" / "x86"))
    return env


def _compile(arguments: list[str], cwd: Path) -> None:
    tools, sdk = _toolchain(), _sdk_version()
    result = subprocess.run([str(tools / "bin" / "Hostx64" / "x86" / "cl.exe"), *arguments], cwd=cwd,
                            env=_environment(tools, sdk), capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(result.stdout + result.stderr)


def _code(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


class PatcherNeutralTests(unittest.TestCase):
    """Every patcher ships native/vvfp_save_folder/ byte for byte (the owner, 2026-12-11)."""

    def test_the_companion_includes_only_windows_its_own_header_and_the_shared_writer(self) -> None:
        # The shared writer (native/shared/install_sites.h) is the one way any companion writes code; every
        # patcher has it.
        for path in (NATIVE / "vvfp_save_folder.c", NATIVE / "save_root.h"):
            includes = re.findall(r'#include\s+([<"][^>"]+[>"])', path.read_text(encoding="utf-8"))
            with self.subTest(file=path.name):
                self.assertTrue(set(includes) <= {"<windows.h>", '"save_root.h"', '"../shared/install_sites.h"'},
                                includes)

    def test_the_hooks_are_written_by_the_shared_writer(self) -> None:
        code = _code(NATIVE / "vvfp_save_folder.c")
        self.assertIn("vvfp_install_sites(sites, count)", code)
        self.assertNotIn("VirtualProtect", code)

    def test_no_game_or_patcher_is_named_in_the_code(self) -> None:
        for path in (NATIVE / "vvfp_save_folder.c", NATIVE / "save_root.h"):
            # The export's name and the shared writer's (native/shared/install_sites.h) are the same in every patcher.
            code = re.sub(r"\bvvfp_(?:install_sites|site_\w+)\b|VVFP_SITE_\w+", "", _code(path).replace("VvfpStartup", ""))
            with self.subTest(file=path.name):
                self.assertNotRegex(code, r"(?i)vvfp|virtual villagers|fun patcher")

    def test_the_choice_and_log_are_named_after_the_dll(self) -> None:
        code = _code(NATIVE / "vvfp_save_folder.c")
        self.assertIn('own_file(choice, OWN_PATH_CAP, L".txt")', code)
        self.assertIn('own_file(path, OWN_PATH_CAP, L" Log.txt")', code)
        self.assertEqual(Path(DLL_NAME).stem + ".txt", vv_save_folder.CHOICE_FILE)

    def test_all_eight_lookups_are_hooked(self) -> None:
        code = _code(NATIVE / "vvfp_save_folder.c")
        for name in ("SHGetFolderPathA", "SHGetFolderPathW", "SHGetSpecialFolderPathA", "SHGetSpecialFolderPathW",
                     "SHGetKnownFolderPath", "SHGetKnownFolderIDList", "SHGetSpecialFolderLocation",
                     "SHGetFolderLocation"):
            self.assertIn(f'"{name}"', code)


@unittest.skipUnless(sys.platform == "win32", "Windows only")
@unittest.skipUnless(_toolchain() is not None and _sdk_version() is not None, "MSVC is not installed")
class SaveFolderCompanionTests(unittest.TestCase):
    temp: tempfile.TemporaryDirectory
    host: Path
    dll: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        build = Path(cls.temp.name) / "build"
        build.mkdir()
        (build / "host.c").write_text(HOST, encoding="ascii")
        _compile(["/nologo", "/O1", "/MT", "/W3", "host.c", "/link", "kernel32.lib"], build)
        source, definition = NATIVE / "vvfp_save_folder.c", NATIVE / "vvfp_save_folder.def"
        # The shipped form compiles cleanly too (its notice is a message box, so it is not run here).
        shipped = build / "shipped"
        shipped.mkdir()
        _compile(["/nologo", "/LD", "/O2", "/MT", "/W4", "/WX", str(source), "/Fe:shipped.dll", "/link",
                  f"/DEF:{definition}", "kernel32.lib"], shipped)
        _compile(["/nologo", "/LD", "/O2", "/MT", "/W4", "/WX", "/DSAVE_FOLDER_NO_NOTICE_BOX", str(source),
                  "/Fe:companion.dll", "/link", f"/DEF:{definition}", "kernel32.lib"], build)
        cls.host = build / "host.exe"
        cls.dll = build / "companion.dll"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def run_game(self, choice: bytes | None, name: str, *arguments: str) -> tuple[dict[str, str], list[str]]:
        game = Path(self.temp.name) / name
        files = game / "Files"
        files.mkdir(parents=True)
        shutil.copy2(self.host, game / GAME)
        shutil.copy2(self.dll, files / DLL_NAME)
        if choice is not None:
            (files / vv_save_folder.CHOICE_FILE).write_bytes(choice)
        result = subprocess.run([str(game / GAME), *arguments], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        answers = {}
        for line in result.stdout.splitlines():
            key, _, value = line.partition("=")
            if key.endswith(("_sa", "_fa")):
                answers[key] = bytes.fromhex(value).decode("mbcs")
            else:
                answers[key] = "".join(chr(int(value[i:i + 4], 16)) for i in range(0, len(value), 4))
        # Another folder, and another user's Documents, are never touched.
        for kind in KINDS:
            self.assertEqual(answers[f"other_after_{kind}"], answers[f"other_before_{kind}"], kind)
        for kind in ("fwdefault", "kpdefault"):
            self.assertEqual(answers[f"after_{kind}"], answers[f"before_{kind}"], kind)
        log = files / LOG_NAME
        lines = log.read_text(encoding="utf-8").splitlines() if log.is_file() else []
        return answers, lines

    def assert_documents(self, answers: dict[str, str], when: str = "after") -> None:
        for kind in KINDS:
            self.assertEqual(answers[f"{when}_{kind}"], answers[f"before_{kind}"], f"{when}_{kind}")
        self.assertTrue(answers["before_sw"])

    def assert_root(self, answers: dict[str, str], root: Path) -> None:
        for kind in KINDS:
            self.assertEqual(os.path.normcase(answers[f"after_{kind}"]), os.path.normcase(str(root)), kind)

    def assert_one_notice(self, lines: list[str], reason: str) -> str:
        """One give-up: its English log line, then (the test build has no box) what the box would show.  Returns
        that: "[<title>] <text>", a line break written as "\\n"."""
        self.assertEqual(len(lines), 2, lines)
        self.assertIn(NOTICE, lines[0])
        self.assertIn(reason, lines[0])
        self.assertIn("  Notice [", lines[1])
        return lines[1].split("  Notice ", 1)[1]

    def test_without_a_choice_file_nothing_changes(self) -> None:
        answers, lines = self.run_game(None, "none")
        self.assert_documents(answers)
        self.assertEqual(lines, [])

    def test_an_empty_folder_is_documents(self) -> None:
        answers, lines = self.run_game(b"version=1\nfolder=\n", "empty")
        self.assert_documents(answers)
        self.assertEqual(lines, [])

    def test_every_documents_lookup_answers_the_chosen_root(self) -> None:
        root = Path(self.temp.name) / "Saves Here" / "VV"
        answers, lines = self.run_game(f"version=1\nfolder={root}\n".encode(), "custom")
        self.assertTrue(root.is_dir())
        self.assert_root(answers, root)
        self.assertEqual(lines, [])

    def test_a_name_outside_the_ansi_code_page_is_one_folder_for_both_apis(self) -> None:
        root = Path(self.temp.name) / "Sauvegardes 村人たち"
        answers, lines = self.run_game(f"version=1\nfolder={root}\n".encode("utf-8"), "unicode")
        if answers["after_sw"] == answers["before_sw"]:
            # No short name on this volume: both go to Documents, together, and the player is told once.
            self.assert_documents(answers)
            self.assert_one_notice(lines, "8.3 short name")
            return
        for kind in ("sw", "fw", "kp", "kl", "sl", "fl"):
            self.assertEqual(os.path.normcase(answers[f"after_{kind}"]), os.path.normcase(str(root)), kind)
        long_name = ctypes.create_unicode_buffer(1024)
        for kind in ("sa", "fa"):
            self.assertTrue(ctypes.windll.kernel32.GetLongPathNameW(answers[f"after_{kind}"], long_name, 1024))
            self.assertEqual(os.path.normcase(long_name.value), os.path.normcase(str(root)), kind)
        self.assertEqual(lines, [])

    def test_a_root_that_cannot_be_made_is_documents_with_one_notice(self) -> None:
        used = ctypes.windll.kernel32.GetLogicalDrives()
        free = next((letter for i, letter in enumerate(string.ascii_uppercase) if i > 3 and not used & (1 << i)),
                    None)
        if free is None:
            self.skipTest("no free drive letter")
        answers, lines = self.run_game(f"version=1\nfolder={free}:\\Saves\n".encode(), "missing")
        self.assert_documents(answers)
        self.assert_one_notice(lines, "could not be made or reached")
        self.assertIn(f"{free}:\\Saves", lines[0])

    def test_a_root_the_game_cannot_write_in_is_documents_with_one_notice(self) -> None:
        # The folder exists and its name is fine, but writing a file in it is denied (as on a drive made read-only,
        # or a permission taken away, after the patcher checked it).
        root = Path(self.temp.name) / "Locked Saves"
        root.mkdir()
        user = f"{os.environ.get('USERDOMAIN', '')}\\{os.environ['USERNAME']}".lstrip("\\")
        denied = subprocess.run(["icacls", str(root), "/deny", f"{user}:(WD,AD)"], capture_output=True, text=True)
        if denied.returncode != 0:
            self.skipTest("icacls could not deny writing: " + denied.stdout + denied.stderr)
        self.addCleanup(subprocess.run, ["icacls", str(root), "/remove:d", user], capture_output=True)
        answers, lines = self.run_game(f"version=1\nfolder={root}\n".encode(), "locked")
        self.assert_documents(answers)
        self.assert_one_notice(lines, "cannot save there")
        self.assertEqual(list(root.iterdir()), [])

    def test_an_unusable_file_is_documents_with_one_notice(self) -> None:
        root = Path(self.temp.name) / "never"
        answers, lines = self.run_game(f"version=2\nfolder={root}\n".encode(), "later")
        self.assert_documents(answers)
        self.assertFalse(root.exists())
        self.assert_one_notice(lines, "setting could not be read")

    # The notice in the copy's language (the main VV chat's decision, 2026-12-12): the patcher writes it into the
    # choice file, already translated; the companion shows it, else its English.
    JA_TITLE = "保存フォルダー"
    JA_TEXT = "選んだ保存フォルダーを使えませんでした。今回は %s に保存します。"

    def give_up_with(self, notice: str, label: str) -> str:
        """The unusable-file give-up (version=2), with `notice` lines appended; what the box would show."""
        choice = f"version=2\nfolder={Path(self.temp.name) / 'never'}\n{notice}".encode("utf-8")
        answers, lines = self.run_game(choice, label)
        self.assert_documents(answers)
        return self.assert_one_notice(lines, "setting could not be read")

    def test_without_notice_lines_the_notice_is_english(self) -> None:
        shown = self.give_up_with("", "notice english")
        self.assertEqual(shown, "[Save Folder] " + NOTICE)

    def test_the_notice_lines_are_shown_in_the_copys_language(self) -> None:
        shown = self.give_up_with(f"notice_title={self.JA_TITLE}\nnotice_text={self.JA_TEXT}\\n\\\\x\n",
                                  "notice ja")
        self.assertEqual(shown, f"[{self.JA_TITLE}] 選んだ保存フォルダーを使えませんでした。今回は "
                                "Documents\\LDW\\My Game に保存します。\\n\\x")

    def test_a_notice_line_that_is_not_usable_is_english_and_the_other_still_shows(self) -> None:
        for label, notice, title, text in (
                ("bad escape", f"notice_title={self.JA_TITLE}\nnotice_text=a\\tb\n", self.JA_TITLE, NOTICE),
                ("ends in a backslash", f"notice_title=T\\\nnotice_text={self.JA_TEXT}\n", "Save Folder", None),
                ("a raw tab", f"notice_title=T\tU\nnotice_text=\n", "Save Folder", NOTICE),
                ("title too long", f"notice_title={'x' * 65}\nnotice_text=ok %s\n", "Save Folder",
                 "ok Documents\\LDW\\My Game")):
            with self.subTest(case=label):
                shown = self.give_up_with(notice, f"notice {label}")
                self.assertTrue(shown.startswith(f"[{title}] "), shown)
                if text is not None:
                    self.assertEqual(shown, f"[{title}] {text}")

    def test_the_notice_text_cap_is_1024_wide_characters(self) -> None:
        fits = "あ" * 1024
        shown = self.give_up_with(f"notice_text={fits}\n", "notice 1024")
        self.assertTrue(shown.startswith("[Save Folder] " + "あ" * 900), shown[:40])
        shown = self.give_up_with(f"notice_text={fits}あ\n", "notice 1025")
        self.assertEqual(shown, "[Save Folder] " + NOTICE)

    def test_bad_notice_lines_never_stop_the_redirect(self) -> None:
        root = Path(self.temp.name) / "Notice Lines Ignored"
        notice = f"notice_title={'x' * 200}\nnotice_text=\\q\xff\n".encode("latin-1")
        answers, lines = self.run_game(f"version=1\nfolder={root}\n".encode() + notice, "notice redirect")
        self.assert_root(answers, root)
        self.assertEqual(lines, [])

    def test_the_patchers_previous_line_is_ignored(self) -> None:
        """The patcher records the save root used before a switch (previous=, for Copy Everything Here Now): the
        companion takes only folder=."""
        root = Path(self.temp.name) / "With Previous"
        choice = vv_save_folder.choice_text(root, previous=str(Path(self.temp.name) / "Old Root")).encode("utf-8")
        self.assertIn(b"\nprevious=", choice)
        answers, lines = self.run_game(choice, "previous")
        self.assert_root(answers, root)
        self.assertEqual(lines, [])

    def test_one_entry_that_cannot_be_patched_means_none_is(self) -> None:
        for name in ("SHGetSpecialFolderPathA", "SHGetKnownFolderIDList", "SHGetFolderLocation"):
            with self.subTest(entry=name):
                root = Path(self.temp.name) / f"all-or-none {name}"
                answers, lines = self.run_game(f"version=1\nfolder={root}\n".encode(), f"broken {name}",
                                               "break", name)
                self.assert_documents(answers)
                self.assert_one_notice(lines, f"shell32's {name} does not start as expected")

    def test_a_root_lost_during_play_sends_every_later_lookup_to_documents(self) -> None:
        root = Path(self.temp.name) / "Unplugged"
        answers, lines = self.run_game(f"version=1\nfolder={root}\n".encode(), "unplug", "unplug")
        self.assert_root(answers, root)
        self.assert_documents(answers, "late")
        self.assert_documents(answers, "later")
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("stopped being usable during play", lines[0])
        self.assertNotIn(NOTICE, lines[0])


@unittest.skipUnless(sys.platform == "win32", "Windows only")
@unittest.skipUnless(_toolchain() is not None and _sdk_version() is not None, "MSVC is not installed")
@unittest.skipUnless(STARTUP.is_file() and SAVE_FOLDER.is_file(), "the DLLs are not in this checkout")
class LoaderTests(unittest.TestCase):
    """The committed "VVFP Startup.dll" starts the committed companion only when the choice file is there."""

    LOADER = r"""
#include <windows.h>
#include <stdio.h>
typedef void (__stdcall *startup_fn)(int, unsigned int);
typedef BOOL (WINAPI *sw_fn)(HWND, LPWSTR, int, BOOL);
int main(void) {
    wchar_t path[1024], w[MAX_PATH];
    DWORD n = GetModuleFileNameW(NULL, path, 1024);
    HMODULE m;
    startup_fn startup;
    while (n > 0 && path[n - 1] != L'\\') { --n; }
    lstrcpyW(path + n, L"Virtual Villagers Fun Patcher Files\\VVFP Startup.dll");
    m = LoadLibraryW(path);
    startup = m ? (startup_fn)GetProcAddress(m, "VvfpStartup") : NULL;
    if (!startup) { puts("no loader"); return 2; }
    startup(1, 0);
    printf("loaded=%d\n", GetModuleHandleW(L"VVFP Save Folder.dll") != NULL);
    w[0] = 0;
    ((sw_fn)GetProcAddress(LoadLibraryW(L"shell32.dll"), "SHGetSpecialFolderPathW"))(NULL, w, 5, FALSE);
    wprintf(L"documents=%s\n", w);
    return 0;
}
"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        build = Path(cls.temp.name) / "build"
        build.mkdir()
        (build / "loader.c").write_text(cls.LOADER, encoding="ascii")
        _compile(["/nologo", "/O1", "/MT", "loader.c", "/link", "kernel32.lib"], build)
        cls.host = build / "loader.exe"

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
        return dict(line.partition("=")[::2] for line in result.stdout.splitlines())

    def test_without_a_choice_file_the_companion_is_not_loaded(self) -> None:
        self.assertEqual(self.run_game(None, "none")["loaded"], "0")

    def test_with_a_choice_file_it_is_started_first(self) -> None:
        root = Path(self.temp.name) / "Loader Saves"
        answers = self.run_game(f"version=1\nfolder={root}\n".encode(), "custom")
        self.assertEqual(answers["loaded"], "1")
        self.assertEqual(os.path.normcase(answers["documents"]), os.path.normcase(str(root)))


if __name__ == "__main__":
    unittest.main()
