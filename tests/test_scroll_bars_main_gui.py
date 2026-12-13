"""Both scroll bars, always shown, on every window of the main patcher GUI (the owner, 2026-12-12: "I hope
all windows that use the windows dialogs have scroll bars, horizontal and vertical too. regardless if they
need it").

The static checks walk src/vv_fun_patcher_gui.py: every Toplevel it creates either puts its controls in
scrollable_frame (or the App's _scrolling_dialog, which does), or is made resizable with
scroll_both.always_resizable and gives its scrolling area (a Text, or a canvas list) both bars that are
always shown (scroll_both.bars, or _canvas_bars with horizontal_bar). No plain ttk / tk Scrollbar is left
in the file, and no window is fixed-size. The Tk checks open real windows -- the main window, one patch
settings window, the "Please wait" window and the Check Saves & Logs report -- and find both bars on
screen. The App runs in its own interpreter (Tk cannot build a second App in one process); the checks
skip cleanly when there is no Tk display.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
MODULE = SRC / "vv_fun_patcher_gui.py"
NO_TK = 3

# A window goes through the page helper ...
PAGE_HELPERS = ("scrollable_frame(", "self._scrolling_dialog(")
# ... or is resizable by the shared rule and gives its scrolling area both bars, always shown.
RESIZABLE = "scroll_both.always_resizable("
BOTH_BARS = ("scroll_both.bars(", "scroll_both.scrolled(")
VERTICAL_BAR = "_canvas_bars("
HORIZONTAL_BAR = "horizontal_bar("


def _windows() -> list[tuple[str, int, str]]:
    """(enclosing function as Class.method, line, its source) for every Toplevel the file creates."""
    text = MODULE.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=MODULE.name)
    found: list[tuple[str, int, str]] = []

    def visit(node: ast.AST, stack: list) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if isinstance(child, ast.ClassDef) and any(
                        isinstance(base, ast.Attribute) and base.attr == "Toplevel" for base in child.bases):
                    found.append((child.name, child.lineno, ast.get_source_segment(text, child)))
                visit(child, stack + [child])
                continue
            if (isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute)
                    and child.func.attr == "Toplevel"):
                function = next((n for n in reversed(stack)
                                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))), None)
                name = ".".join(n.name for n in stack) or "<module>"
                source = ast.get_source_segment(text, function) if function is not None else text
                found.append((name, child.lineno, source))
            visit(child, stack)

    visit(tree, [])
    return found


class StaticChecks(unittest.TestCase):
    def test_every_window_has_both_bars_and_can_be_resized(self) -> None:
        windows = _windows()
        self.assertGreater(len(windows), 20, "the walk found too few windows")
        problems = []
        for name, line, source in windows:
            if any(helper in source for helper in PAGE_HELPERS):
                continue
            if RESIZABLE not in source:
                problems.append(f"{name} (line {line}): neither scrollable_frame nor scroll_both.always_resizable")
                continue
            both = any(helper in source for helper in BOTH_BARS)
            canvas = VERTICAL_BAR in source and HORIZONTAL_BAR in source
            if not (both or canvas):
                problems.append(f"{name} (line {line}): its scrolling area lacks one of the two bars")
        self.assertEqual(problems, [])

    def test_no_plain_scroll_bar_and_no_fixed_size_window(self) -> None:
        text = MODULE.read_text(encoding="utf-8")
        for plain in ("ttk.Scrollbar(", "tk.Scrollbar(", "tkinter.Scrollbar("):
            self.assertNotIn(plain, text, f"{plain} shows only when needed: use scroll_both.AlwaysScrollbar")
        self.assertNotIn("resizable(False", text, "every window can be resized (scroll_both.always_resizable)")
        self.assertNotIn("simpledialog", text, "question boxes are scroll_both.ask_string / ask_integer")

    def test_the_main_page_and_the_patch_lists_use_always_shown_bars(self) -> None:
        tree = ast.parse(MODULE.read_text(encoding="utf-8"))
        sources = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        sources[f"{node.name}.{item.name}"] = ast.unparse(item)
        self.assertIn("scroll_both.AlwaysScrollbar(", sources["VirtualList.__init__"])
        self.assertIn("scroll_both.AlwaysScrollbar(", sources["App._build_ui"])
        self.assertIn("horizontal_bar(self.content_canvas)", sources["App._build_ui"])


CHILD = r"""
import json, os, sys, tkinter
from pathlib import Path
from types import SimpleNamespace
from tkinter import ttk
sys.path.insert(0, sys.argv[1])
os.environ["USERPROFILE"] = sys.argv[2]
import scroll_both
import vv_fun_patcher_gui as gui
gui.SETTINGS = Path(sys.argv[2]) / "settings.json"
try:
    app = gui.App()
except tkinter.TclError as exc:
    print(exc, file=sys.stderr)
    sys.exit(3)


def settle(window=None):
    for _ in range(8):
        (window or app).update()


def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)


def bars(window):
    # Every always-shown bar in the window: [orient, on screen, live].
    return sorted([str(b.cget("orient")), bool(b.winfo_ismapped()), b.live]
                  for b in walk(window) if isinstance(b, scroll_both.AlwaysScrollbar))


settle()
out = {"main": [[str(b.cget("orient")), bool(b.winfo_ismapped()), isinstance(b, scroll_both.AlwaysScrollbar)]
                for b in (app.content_scrollbar, app.content_xbar)]}
lists = [w for w in walk(app) if isinstance(w, gui.VirtualList)]
out["list_bars"] = [isinstance(vl.scrollbar, scroll_both.AlwaysScrollbar) for vl in lists]
out["list_shown"] = any(vl.scrollbar.winfo_ismapped() for vl in lists)

key = next(k for k in sorted(app._patch_settings) if not k.endswith("_mie"))
window = app._open_patch_settings(key)
settle(window)
out["settings"] = bars(window)
out["settings_resizable"] = list(window.resizable())
window.destroy()

wait = gui.WaitWindow(app, "Please wait", "Working...", modal=False)
settle(wait._window)
out["wait"] = bars(wait._window)
out["wait_resizable"] = list(wait._window.resizable())
wait.close()

info = SimpleNamespace(name="Test Village", slot=1)
result = SimpleNamespace(summary="0 wrong", text="== Births\nOK    " + "a long line " * 40 + "\n")
before = set(app.winfo_children())
app._show_log_report(app, Path(sys.argv[2]), info, result)
report = next(w for w in app.winfo_children() if w not in before and isinstance(w, tkinter.Toplevel))
settle(report)
out["report"] = bars(report)
out["report_resizable"] = list(report.resizable())
report.destroy()
app.destroy()
print(json.dumps(out))
"""


class RealWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-c", CHILD, str(SRC), folder],
                                  capture_output=True, text=True, timeout=300)
        if done.returncode == NO_TK:
            raise unittest.SkipTest(f"no Tk display: {done.stderr.strip()[-200:]}")
        if done.returncode != 0:
            raise AssertionError(done.stderr[-2000:])
        cls.result = json.loads(done.stdout.strip().splitlines()[-1])

    def _both_shown(self, found) -> None:
        shown = sorted({orient for orient, mapped, _live in found if mapped})
        self.assertEqual(shown, ["horizontal", "vertical"], found)

    def test_main_window_shows_both_bars(self) -> None:
        r = self.result
        self.assertEqual(r["main"], [["vertical", True, True], ["horizontal", True, True]], r)
        self.assertTrue(r["list_bars"] and all(r["list_bars"]), r)
        self.assertTrue(r["list_shown"], r)

    def test_patch_settings_window_shows_both_bars(self) -> None:
        self._both_shown(self.result["settings"])
        self.assertEqual(self.result["settings_resizable"], [True, True])

    def test_please_wait_window_shows_both_bars_and_resizes(self) -> None:
        self._both_shown(self.result["wait"])
        self.assertEqual(self.result["wait_resizable"], [True, True])

    def test_report_text_box_shows_both_bars(self) -> None:
        # The report's Text wraps its words: its sideways bar is on screen, grayed.
        found = self.result["report"]
        self._both_shown(found)
        self.assertIn(["horizontal", True, False], found)
        self.assertEqual(self.result["report_resizable"], [True, True])


if __name__ == "__main__":
    unittest.main()
