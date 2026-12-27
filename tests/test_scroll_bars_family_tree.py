"""The Family Tree Maker's windows show both scroll bars, always (the owner, 2026-12-12: "I hope all
windows that use the windows dialogs have scroll bars, horizontal and vertical too. regardless if they
need it").

A static check walks src/vv_genealogy_window.py, src/vv_tree_editor_tools.py and src/vv_relationships.py:
every window (Toplevel) goes through scrollable_frame or is made resizable with
scroll_both.always_resizable (its own scrolling area then has both bars), no plain ttk/tk Scrollbar is left
(each is a scroll_both.AlwaysScrollbar, grayed while there is nothing to scroll), and no
tkinter.simpledialog box is used (scroll_both.ask_string instead). The hover tip (show_tip) is not a window
in this sense. The Tk checks open the tree editor and its dialogs for real, in a child process, and skip
cleanly when there is no Tk display.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
MODULES = ("vv_genealogy_window.py", "vv_tree_editor_tools.py", "vv_relationships.py")
TOOLTIPS = {"vv_genealogy_window.py::show_tip"}           # a borderless hover tip, not a window
WINDOW_HELPERS = {"scrollable_frame", "always_resizable", "scroll_window"}
NO_TK = 3


def _windows(module: str) -> tuple[dict[str, int], dict[str, int]]:
    """(Toplevels made per function or Toplevel subclass, sizing-helper calls per function or class)."""
    tree = ast.parse((SRC / module).read_text(encoding="utf-8"), filename=module)
    made: dict[str, int] = {}
    helped: dict[str, int] = {}

    def visit(node: ast.AST, stack: list[str], owner: str | None) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visit(child, stack + [child.name], owner)
                continue
            if isinstance(child, ast.ClassDef):
                key = ".".join(stack + [child.name])
                toplevel = any(isinstance(base, ast.Attribute) and base.attr == "Toplevel" for base in child.bases)
                if toplevel:
                    made[key] = made.get(key, 0) + 1
                visit(child, stack + [child.name], key if toplevel else owner)
                continue
            if isinstance(child, ast.Call):
                func = child.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                if name == "Toplevel":
                    key = ".".join(stack)
                    made[key] = made.get(key, 0) + 1
                if name in WINDOW_HELPERS:
                    for key in {".".join(stack), owner} - {None}:
                        helped[key] = helped.get(key, 0) + 1
            visit(child, stack, owner)

    visit(tree, [], None)
    return made, helped


class StaticChecks(unittest.TestCase):
    def test_every_window_is_scrolled_or_resizable(self):
        problems = []
        for module in MODULES:
            made, helped = _windows(module)
            for name, count in made.items():
                key = f"{module}::{name}"
                if key in TOOLTIPS:
                    continue
                if helped.get(name, 0) < count:
                    problems.append(f"{key}: {count} window(s), {helped.get(name, 0)} scrollable_frame / "
                                    "always_resizable call(s)")
        self.assertEqual(problems, [])

    def test_no_plain_scroll_bars_and_no_simpledialog(self):
        for module in MODULES:
            source = (SRC / module).read_text(encoding="utf-8")
            for word in ("ttk.Scrollbar(", "tk.Scrollbar(", "simpledialog"):
                self.assertNotIn(word, source, f"{module}: {word}")

    def test_every_scrolling_area_has_both_bars(self):
        # Each AlwaysScrollbar for a yview has an xview partner in the same function (or a horizontal_bar).
        for module in MODULES:
            text = (SRC / module).read_text(encoding="utf-8")
            tree = ast.parse(text, filename=module)
            for function in ast.walk(tree):
                if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                segment = ast.get_source_segment(text, function) or ""
                if "AlwaysScrollbar(" not in segment or function.name in ("scrollable_frame",):
                    continue
                self.assertTrue("horizontal_bar(" in segment or ".xview" in segment,
                                f"{module}::{function.name}: a vertical bar but no horizontal one")


TK_CHILD = r"""
import json, sys, tempfile, time, tkinter
from pathlib import Path
from unittest import mock
sys.path.insert(0, sys.argv[1])
sys.path.insert(0, sys.argv[2])
import scroll_both
import vv_family_tree as ft
import vv_genealogy_window as gw
import vv_tree_editor_tools as tools
from test_genealogy import village
try:
    root = tkinter.Tk()
except tkinter.TclError as exc:
    print(exc, file=sys.stderr)
    sys.exit(3)
root.withdraw()
result = {}


def settle(widget, seconds=0.4):
    end = time.time() + seconds
    while time.time() < end:
        widget.update()
        time.sleep(0.02)


def bars(holder):
    # The orientations of the AlwaysScrollbars directly in `holder` that are on screen.
    return sorted(str(w.cget("orient")) for w in holder.winfo_children()
                  if isinstance(w, scroll_both.AlwaysScrollbar) and w.winfo_ismapped())


def newest(parent):
    return [w for w in parent.winfo_children() if isinstance(w, tkinter.Toplevel)][-1]


def walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from walk(child)


def text_bars(window):
    box = next(w for w in walk(window) if isinstance(w, tkinter.Text))
    return bars(box.master)


folder = tempfile.mkdtemp()
root.builds = []
root.tree_style = ft.style_of(ft.Edits())
root._save_settings = lambda: None
root.tree_window = {"geometry": "1200x800+-6000+-6000"}
with mock.patch.object(gw.TreeEditor, "_follow_looks", lambda self, *a, **k: None), \
        mock.patch.object(gw.TreeEditor, "_write_outputs", lambda self, *a, **k: None):
    ed = gw.TreeEditor(root, Path(folder), 1, 1, "Virtual Villagers - A New Home", None, village(),
                       ft.styled(root.tree_style))
    settle(ed)
    result["editor"] = bars(ed.canvas.master)
    result["editor_resizable"] = [bool(v) for v in ed.resizable()]
    ed._help()
    settle(ed)
    help_window = newest(ed)
    result["help_page"] = bars(next(w for w in walk(help_window) if isinstance(w, scroll_both.ScrollFrame)))
    result["help_text"] = text_bars(help_window)
    help_window.destroy()

    report = Path(folder) / "report.txt"
    gw._show_text(ed, "Report", "1 Ago (a man, 20 years old)\n" * 80, report)
    settle(ed)
    shown = newest(ed)
    result["show_text"] = text_bars(shown)
    result["show_text_resizable"] = [bool(v) for v in shown.resizable()]
    shown.destroy()

    def look_at_font_list():
        window = newest(ed)
        result["font_list"] = text_bars(window)
        result["font_list_resizable"] = [bool(v) for v in window.resizable()]
        window.destroy()

    ed.after(400, look_at_font_list)
    tools.choose_font(ed, ["Arial", "Courier New", "Times New Roman"], "Arial")

    def look_at_question():
        window = newest(ed)
        page = next(w for w in walk(window) if isinstance(w, scroll_both.ScrollFrame))
        result["ask_string"] = bars(page)
        window.destroy()

    ed.after(400, look_at_question)
    scroll_both.ask_string("New mark", "What is the mark for?", parent=ed)
    ed.dirty = False
    ed.destroy()
root.destroy()
print(json.dumps(result))
"""


class RealWindows(unittest.TestCase):
    def test_the_tree_editor_and_its_dialogs_show_both_bars(self):
        done = subprocess.run([sys.executable, "-c", TK_CHILD, str(SRC), str(ROOT / "tests")],
                              capture_output=True, text=True, timeout=180)
        if done.returncode == NO_TK:
            self.skipTest("no Tk display: " + done.stderr.strip())
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout.strip().splitlines()[-1])
        both = ["horizontal", "vertical"]
        for key in ("editor", "help_page", "help_text", "show_text", "font_list", "ask_string"):
            self.assertEqual(result[key], both, (key, result))
        for key in ("editor_resizable", "show_text_resizable", "font_list_resizable"):
            self.assertEqual(result[key], [True, True], (key, result))


if __name__ == "__main__":
    unittest.main()
