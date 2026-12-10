"""The patcher's window and taskbar icon (src/vv_patcher_icon.py): the One Game tab's game's own 32x32 icon.

The owner, 2026-12-09: "hey do you mind putting the game icons as the patcher icon", then "32 px is good".  Here: the
reader on a synthetic program (always runs); with the stock executables (research/stock-executables), each game's
32x32 icon is read with its see-through corners, read only; and in the real patcher window, the icon follows the
game chosen, falls back to the island, and nothing is written to the game folder.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_patcher_icon as pi  # noqa: E402
from test_window_icon import GAMES, icon_dib, stock_exe, synthetic_exe  # noqa: E402

NO_TK = 3


def have_stock() -> bool:
    return all(stock_exe(build_id).is_file() for build_id in GAMES)


def folder_state(folder: Path) -> dict[str, tuple[int, int, str]]:
    return {str(p.relative_to(folder)): (p.stat().st_size, p.stat().st_mtime_ns,
                                         hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "")
            for p in sorted(folder.rglob("*"))}


class SyntheticIcon(unittest.TestCase):
    def test_reads_the_32_with_its_see_through_rows(self):
        exe = synthetic_exe({1: (32, 32, 8, icon_dib(10, hidden_rows=4))})
        images = pi.icon_images(exe)
        self.assertEqual(list(images), [32])
        image = images[32]
        # Bottom-up DIB: the first rows stored (the hidden ones) are the picture's bottom rows.
        self.assertEqual(image.pixel(0, 31)[3], 0)
        self.assertEqual(image.pixel(5, 0), (5, 245, 10, 255))

    def test_other_sizes_are_left_out(self):
        exe = synthetic_exe({1: (16, 16, 8, icon_dib(10)), 2: (32, 32, 8, icon_dib(20))})
        self.assertEqual(list(pi.icon_images(exe)), [32])

    def test_no_32_or_not_a_program_raises(self):
        with self.assertRaises(pi.IconError):
            pi.icon_images(synthetic_exe({1: (16, 16, 8, icon_dib(10))}))
        with self.assertRaises(pi.IconError):
            pi.icon_images(b"not a program at all" * 10)

    def test_a_file_that_is_not_an_exe_raises(self):
        with tempfile.TemporaryDirectory() as folder:
            text = Path(folder) / "notes.txt"
            text.write_text("hello")
            with self.assertRaises(pi.IconError):
                pi.exe_icon_images(text)
            with self.assertRaises(pi.IconError):
                pi.exe_icon_images(Path(folder) / "missing.exe")


@unittest.skipUnless(have_stock(), "the stock executables are not in research/stock-executables")
class StockIcons(unittest.TestCase):
    def test_each_game_has_its_own_32_with_see_through_corners(self):
        seen = {}
        for build_id in GAMES:
            with self.subTest(build_id):
                before = folder_state(stock_exe(build_id).parent)
                images = pi.exe_icon_images(stock_exe(build_id))
                self.assertEqual(list(images), [32])
                image = images[32]
                seen[build_id] = bytes(image.data)
                alphas = set(image.data[3::4])
                if build_id == "vv4":
                    self.assertEqual(alphas, {255}, "The Tree of Life's icon is a full square picture")
                else:
                    self.assertEqual(alphas, {0, 255}, "the see-through parts are kept")
                self.assertEqual(folder_state(stock_exe(build_id).parent), before, "the EXE is only read")
        self.assertEqual(len(set(seen.values())), len(GAMES), "five different icons")

    def test_the_title_picture_is_the_32_doubled_in_crisp_blocks(self):
        for build_id in GAMES:
            with self.subTest(build_id):
                icon = pi.exe_icon_images(stock_exe(build_id))[32]
                big = pi.title_image({32: icon})
                self.assertEqual((big.width, big.height), (64, 64))
                for y in range(64):
                    for x in range(64):
                        self.assertEqual(big.pixel(x, y), icon.pixel(x // 2, y // 2), (x, y))


CHILD = r"""
import json, sys, tkinter
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import vv_fun_patcher_gui as gui
gui.SETTINGS = Path(sys.argv[2])
gui.App._ask_startup_questions = lambda self: None
try:
    app = gui.App()
except tkinter.TclError as exc:
    print(exc, file=sys.stderr)
    sys.exit(3)
app.withdraw()
shown = []
real_show = gui.vv_patcher_icon.show
def show(tk_mod, root, icons):
    shown.append([p.width() for p in icons])
    real_show(tk_mod, root, icons)
gui.vv_patcher_icon.show = show
window = tkinter.Toplevel(app)
calls = []
real_iconphoto = window.iconphoto
window.iconphoto = lambda default, *icons: (calls.append(len(icons)), real_iconphoto(default, *icons))
island = app._window_icons
result = {}
for name, value in json.loads(sys.argv[3]):
    app.exe_var.set(value)
    app._show_game_icon()
    icons = app._window_icons
    title = app._title_icon
    result[name] = {"island": icons == island, "widths": [p.width() for p in icons], "key": [str(p) for p in icons],
                    "title": str(title), "title_size": [title.width(), title.height()],
                    "title_is_island": str(title) == str(app.island_inline),
                    "labels": [" ".join(map(str, app.tk.splitlist(label.cget("image"))))
                               for label in app._title_icon_labels]}
result["shown"] = shown
result["toplevel_calls"] = calls
print(json.dumps(result))
app.destroy()
"""


@unittest.skipUnless(have_stock(), "the stock executables are not in research/stock-executables")
class PatcherWindowIcon(unittest.TestCase):
    def test_follows_the_game_falls_back_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            games = temp / "games"
            exes = {}
            for build_id in ("vv1", "vv5"):
                folder = games / build_id
                folder.mkdir(parents=True)
                exes[build_id] = folder / stock_exe(build_id).name
                shutil.copyfile(stock_exe(build_id), exes[build_id])
            other = games / "other" / "Some Program.exe"
            other.parent.mkdir()
            other.write_bytes(b"MZ" + b"\0" * 200)
            before = folder_state(games)
            steps = [("vv1", str(exes["vv1"])), ("vv5", str(exes["vv5"])), ("none", ""),
                     ("other", str(other)), ("missing", str(games / "gone.exe")), ("vv1_again", str(exes["vv1"]))]
            run = subprocess.run(
                [sys.executable, "-c", CHILD, str(ROOT / "src"), str(temp / "settings.json"), json.dumps(steps)],
                capture_output=True, text=True, timeout=600)
            if run.returncode == NO_TK:
                self.skipTest("no display for Tk: " + run.stderr.strip())
            self.assertEqual(run.returncode, 0, run.stderr)
            result = json.loads(run.stdout.strip().splitlines()[-1])
            self.assertEqual(folder_state(games), before, "nothing is written to the game folders")
        for name in ("vv1", "vv5", "vv1_again"):
            self.assertFalse(result[name]["island"], name)
            self.assertEqual(result[name]["widths"], [32], name)
        self.assertNotEqual(result["vv1"]["key"], result["vv5"]["key"], "switching games switches the icon")
        self.assertEqual(result["vv1"]["key"], result["vv1_again"]["key"], "read once, kept for the session")
        for name in ("none", "other", "missing"):
            self.assertTrue(result[name]["island"], name)
            self.assertTrue(result[name]["title_is_island"], name)
        for name, step in result.items():
            if isinstance(step, dict):
                self.assertEqual(step["labels"], [step["title"]] * 2, f"{name}: both sides of the title")
        for name in ("vv1", "vv5", "vv1_again"):
            self.assertFalse(result[name]["title_is_island"], name)
            self.assertEqual(result[name]["title_size"], [64, 64], name)
        self.assertNotEqual(result["vv1"]["title"], result["vv5"]["title"], "the title picture follows the game")
        self.assertEqual(len(result["shown"]), 4, "shown once per change of icon")
        self.assertEqual(len(result["toplevel_calls"]), 4, "an open window follows each change")


if __name__ == "__main__":
    unittest.main()
