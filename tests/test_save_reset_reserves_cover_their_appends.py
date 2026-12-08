"""Every reserve in save_reset.c must cover what its call site then appends.

`wsprintfA`/`wsprintfW` take no destination bound, so a reserve shorter than
the tail that follows it is a stack overrun of a MAX_PATH buffer, not a
truncation. The reserve is the only thing standing between a long Documents
path -- redirected to OneDrive, a network share, a deeply nested profile --
and memory corruption during Start Over.

This checks the arithmetic against the strings actually in the source, so it
cannot drift when a name is edited. It was written after a review flagged a
suspected overrun here; the arithmetic held, but nothing was proving it, and
"I read it carefully" is not a guard.

How the reserve composes:

  * `vv_save_folder_w(out, reserve)` refuses unless
    `len(Documents) + 5 + len(exe stem) + reserve < MAX_PATH`, so `reserve`
    must cover everything the caller appends after the save folder.
  * `vv_save_subfolder_w(out, sub, reserve)` adds `wcslen(sub) + 1` itself,
    so its `reserve` covers only the caller's own append -- not `sub`.
  * `legacy_subfolder_w(out, sub)` keeps room for the folder only: every name its callers add is measured
    where it is added (vv_path_format_w, native/shared/save_data_path.h).
"""
from __future__ import annotations

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "native" / "shared" / "save_reset.c"
FOLDER_SOURCE = ROOT / "native" / "shared" / "save_folder.c"

MAX_PATH = 260
MAX_LOG_FILES = 4096
# The widest slot and roll-over numbers that can be formatted into a name.
WIDEST_SLOT = len("5")
WIDEST_LOG_NUMBER = len(str(MAX_LOG_FILES))


def source() -> str:
    return SOURCE.read_text(encoding="utf-8")


class SaveResetReservesCoverTheirAppendsTests(unittest.TestCase):
    def test_the_sources_are_present(self) -> None:
        """Guard the guard: a moved file would pass everything vacuously."""
        self.assertTrue(SOURCE.is_file(), SOURCE)
        self.assertTrue(FOLDER_SOURCE.is_file(), FOLDER_SOURCE)

    def test_the_folder_helper_actually_enforces_its_reserve(self) -> None:
        """The whole argument rests on this refusal existing."""
        text = FOLDER_SOURCE.read_text(encoding="utf-8")
        self.assertIn(
            "docs_len + 5 + base_len + reserve >= MAX_PATH",
            text,
            "vv_save_folder_w no longer refuses when the reserve does not fit, "
            "so every reserve below is decorative",
        )
        self.assertIn(
            "vv_save_folder_w(folder, (int)wcslen(sub) + 1 + reserve)",
            text,
            "vv_save_subfolder_w no longer adds the subfolder length itself, "
            "so its callers' reserves are now short by len(sub) + 1",
        )

    def test_the_narrow_sidecar_reserve_covers_the_longest_name(self) -> None:
        """The sidecars are formatted straight onto the save folder.

        Since each kind of data file got a folder of its own, every format
        is bounded by the code itself from SIDECAR_FORMATS: each is "%s" +
        tail + "%d" + ".dat", so it formats to the folder plus
        (len(format) - 4) + one slot digit, and needs len(format) - 2 with
        the NUL. The folder is resolved with the SHORTEST format's room (so
        a longest nested name that does not fit never blocks deleting a
        shorter loose file -- Codex on #519), and each format is checked
        against MAX_PATH just before wsprintfA formats it. This checks both
        that the code does exactly that, and that the formula is the real
        length of the longest format in the table (the DATA_FORMAT rows
        expanded the way the preprocessor does)."""
        text = source()
        self.assertIn(
            "if (fmt != NULL && (reserve == 0 || lstrlenA(fmt) - 4 + 2 < reserve)) {\n"
            "                reserve = lstrlenA(fmt) - 4 + 2;",
            text,
            "the folder is no longer resolved with the shortest format's room",
        )
        self.assertIn("const char *fmt = SIDECAR_FORMATS[game - 1][i];", text)
        self.assertIn("if (!vv_save_folder(folder, reserve)) {", text)
        # The reserve loop runs before the deletion loop formats anything,
        # and every format is bounded immediately before it is formatted.
        self.assertLess(text.index("vv_save_folder(folder, reserve)"),
                        text.index("wsprintfA(path, fmt, folder, slot);"))
        bound = "if (lstrlenA(folder) + lstrlenA(fmt) - 4 + 2 > MAX_PATH) {\n            continue;"
        self.assertIn(bound, text)
        between = text[text.index(bound):text.index("wsprintfA(path, fmt, folder, slot);")]
        self.assertNotIn("wsprintf", between)
        # Expand the table and measure the real longest tail.
        macros = dict(re.findall(r'#define (VV_DATA_SUB_\w+)\s+"([^"]*)"',
                                 (ROOT / "native" / "shared" / "data_subfolder.h").read_text(encoding="utf-8")))
        table = text.split("static const char *const SIDECAR_FORMATS", 1)[1].split("};", 1)[0]
        formats = []
        for sub, name in re.findall(r'DATA_FORMAT\((VV_DATA_SUB_\w+), "([^"]*)"\)', table):
            formats.append("%s\\Virtual Villagers Fun Patcher Data\\" + macros[sub] + "\\" + name + " - Save %d.dat")
        for n in re.findall(r'CAUSE_OF_DEATH_FORMAT\("(\d)"\)', table):
            formats.append("%s\\Virtual Villagers Fun Patcher Data\\Virtual Villagers " + n + " Graves - Save %d.dat")
        for n in re.findall(r'ROSTER_FORMAT\("(\d)"\)', table):
            formats.append("%s\\Virtual Villagers Fun Patcher Data\\Virtual Villagers " + n + " Village Roster - Save %d.dat")
        formats += [f.replace("\\\\", "\\") for f in re.findall(r'"(%s\\\\[^"]*)"', table)]
        self.assertGreaterEqual(len(formats), 30, "the table was not read")
        longest = max(formats, key=len)
        tail = len(longest.replace("%s", "").replace("%d", "5")) + 1   # + NUL
        self.assertEqual(len(longest) - 2, tail, longest)

    def test_every_name_added_to_a_probed_folder_is_measured(self) -> None:
        """A probed folder is resolved with room for itself only, and every name added to it is MEASURED.

        The folders used to be resolved with a fixed 64 characters of slack for whatever the caller appended, and the
        callers appended with wsprintfW, which takes no bound: the slack was both the overrun guard and a guess that
        refused real paths (a long OneDrive Documents folder with a long executable name, the owner's 2026-12-07
        Shrine to the Ancestors).  Now each name goes through vv_path_format_w (native/shared/save_data_path.h),
        which formats into a buffer far larger than any path and is used only when the whole path fits MAX_PATH.

        So no wsprintfW may format onto a folder here unless the line just before it measured that very path."""
        text = source()
        self.assertIn('#include "save_data_path.h"', text)
        self.assertGreaterEqual(text.count("vv_path_format_w(path_w, 0, L\"%ls"), 9, "the measured appends moved")
        self.assertIn('vv_path_format_w(filter, 0, L"%ls\\\\%ls *.txt", sub_w, stem)', text)
        # The wsprintfW calls left are each measured right before them.
        measured_before = {
            'wsprintfW(out, L"%ls\\\\%ls", root, sub);': "if (!vv_save_folder_w(root, (int)wcslen(sub) + 1)) {",
            'wsprintfW(filter, L"%ls\\\\Village Population *.txt", dir);':
                "if (dir_len + 1 + stem_len + 5 + 1 >= MAX_PATH) {",
            'wsprintfW(path, L"%ls\\\\%ls", dir, found.cFileName);':
                "|| dir_len + 1 + lstrlenW(found.cFileName) >= MAX_PATH) {",
        }
        calls = re.findall(r"wsprintfW\([^;]*;", text)
        self.assertEqual(sorted(calls), sorted(measured_before), "a wsprintfW formats onto a folder unmeasured")
        for call, check in measured_before.items():
            with self.subTest(call=call):
                at = text.index(call)
                self.assertIn(check, text[max(0, at - 400):at])

    def test_the_probed_folders_need_no_slack(self) -> None:
        text = source()
        self.assertIn("vv_save_folder_w(root, (int)wcslen(sub) + 1)) {", text)
        self.assertIn("!vv_save_folder_w(root, (int)wcslen(slot_sub) + 1)) {", text)
        self.assertNotIn("+ 1 + 64", text)
        self.assertNotIn("vv_save_folder_w(root, 96)", text)
        self.assertNotIn("vv_save_folder_w(folder_w, 64)", text)
        # The save's own slot folder ("...Fun Patcher\Save <S>\Logs\<sub>") is exactly as long as the older layout's
        # ("...Fun Patcher Logs\Save <S>\<sub>"), so own_subfolder_w needs no more room than legacy_subfolder_w.
        self.assertEqual(len("Virtual Villagers Fun Patcher\\Save 5\\Logs\\"),
                         len("Virtual Villagers Fun Patcher Logs\\Save 5\\"))


if __name__ == "__main__":
    unittest.main()
