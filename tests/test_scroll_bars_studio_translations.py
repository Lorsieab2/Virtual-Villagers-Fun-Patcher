"""Picture Studio, its Text and Everything tabs, the Unicode Font tool and the Translations windows show both
scroll bars, always (the owner, 2026-12-12: every window and dialog has a horizontal and a vertical scroll
bar, grayed while nothing overflows, and its content scrolls both ways).

The static check walks these files: every Toplevel goes through a scrolling helper (scrollable_frame,
scroll_both.scroll_window, vv_picture_studio.scroll_whole_window) or calls scroll_both.always_resizable, and
no plain ttk.Scrollbar / tk.Scrollbar or tkinter.simpledialog is left. The Tk checks open the real windows in
a child process and skip cleanly when there is no Tk display.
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
TESTS = ROOT / "tests"
NO_TK = 3
FILES = ["vv_picture_studio.py", "vv_picture_studio_everything.py", "vv_pictures_text_tab.py",
         "vv_unicode_font.py", "vv_translations_window.py"]
SCROLLING = {"scrollable_frame", "scroll_window", "scroll_whole_window", "always_resizable"}


def _called(node: ast.AST) -> set[str]:
    names = set()
    for call in ast.walk(node):
        if isinstance(call, ast.Call):
            func = call.func
            if isinstance(func, ast.Name):
                names.add(func.id)
            elif isinstance(func, ast.Attribute):
                names.add(func.attr)
    return names


def _windows(module: str) -> list[tuple[str, int, set[str]]]:
    """(the function making a Toplevel, its line, every name the function or its class calls)."""
    tree = ast.parse((SRC / module).read_text(encoding="utf-8"), filename=module)
    found = []

    def visit(node: ast.AST, owner: ast.AST | None, name: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                visit(child, child, child.name)
                continue
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visit(child, owner if isinstance(owner, ast.ClassDef) else child,
                      f"{name}.{child.name}" if name else child.name)
                continue
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute) and child.func.attr == "Toplevel":
                found.append((name, child.lineno, _called(owner if owner is not None else tree)))
            visit(child, owner, name)

    visit(tree, None, "")
    return found


class StaticChecks(unittest.TestCase):
    def test_every_window_scrolls_or_is_resizable(self):
        problems, count = [], 0
        for module in FILES:
            for name, line, called in _windows(module):
                count += 1
                if not called & SCROLLING:
                    problems.append(f"{module}::{name} (line {line}): no scrolling helper and no always_resizable")
        self.assertEqual(problems, [])
        self.assertGreaterEqual(count, 9, "the windows in these files were not found")

    def test_no_plain_scroll_bar_or_simpledialog_is_left(self):
        problems = []
        for module in FILES:
            for number, line in enumerate((SRC / module).read_text(encoding="utf-8").splitlines(), 1):
                if "ttk.Scrollbar(" in line or "tk.Scrollbar(" in line or "simpledialog" in line:
                    problems.append(f"{module}:{number}: {line.strip()}")
        self.assertEqual(problems, [])


TK_CHILD = r"""
import json, shutil, sys, tempfile, tkinter
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
sys.path[:0] = [sys.argv[1], sys.argv[2]]
try:
    root = tkinter.Tk()
except tkinter.TclError as exc:
    print(exc, file=sys.stderr)
    sys.exit(3)
root.withdraw()
import scroll_both
import vv_picture_image as pi
import vv_pictures_common as common
import vv_picture_studio as ps
import vv_translations as tr
import vv_translations_window as w
import vv_unicode_font as uf
from test_picture_studio import FakeModule

result = {}


def settle(window):
    for _ in range(8):
        window.update()


def bars_of(window):
    # Every always-shown scroll bar in the window: (orient, shown on screen, the widget it scrolls).
    out, widgets = [], [window]
    while widgets:
        widget = widgets.pop()
        widgets.extend(widget.winfo_children())
        if isinstance(widget, scroll_both.AlwaysScrollbar):
            out.append((str(widget.cget("orient")), bool(widget.winfo_ismapped()), widget))
    return out


def page_bars(window):
    # The bars of the window's own scrolling area: the first ScrollFrame straight in the window.
    area = next(c for c in window.winfo_children() if isinstance(c, scroll_both.ScrollFrame))
    return {str(area.vbar.cget("orient")): bool(area.vbar.winfo_ismapped()),
            str(area.hbar.cget("orient")): bool(area.hbar.winfo_ismapped())}


def shrunk(window, width, height):
    # The window made smaller than its content: the page's bars come alive.
    window.geometry(f"{width}x{height}")
    settle(window)
    area = next(c for c in window.winfo_children() if isinstance(c, scroll_both.ScrollFrame))
    return [area.vbar.live, area.hbar.live]


temp = Path(tempfile.mkdtemp(prefix="vvsb"))
try:
    # Picture Studio, with the test renderer (tests/test_picture_studio.py): no game art is needed.
    (temp / "saves").mkdir()
    ps.load_renderer_module = lambda game: FakeModule
    common.save_folders = lambda game, documents=None: [temp / "saves"]
    common.slots = lambda folder, game: [(1, "Kalahuna Tribe 2")]
    pi.CACHE_ROOT = temp / "cache"
    studio = ps.open_window(root, 2)
    studio.quiet = True
    settle(studio.window)
    result["studio_page"] = page_bars(studio.window)
    result["studio_tree"] = sorted((o, m) for o, m, bar in bars_of(studio.window)
                                   if bar.master is studio.save_tree.master)
    result["studio_resizable"] = list(studio.window.resizable())
    result["studio_shrunk"] = shrunk(studio.window, 420, 300)
    help_window = ps.show_help(studio.window)
    settle(help_window)
    result["help"] = sorted((o, m) for o, m, _bar in bars_of(help_window))
    result["help_resizable"] = list(help_window.resizable())
    help_window.destroy()
    studio.notebook.select(studio.text_tab.frame)
    settle(studio.window)
    result["text_canvas"] = sorted((o, m) for o, m, bar in bars_of(studio.window)
                                   if bar.master is studio.text_tab.canvas.master)
    picker = studio.text_tab.open_picker()
    settle(picker.window)
    result["picker_page"] = page_bars(picker.window)
    result["picker_list"] = sorted((o, m) for o, m, bar in bars_of(picker.window)
                                   if bar.master is picker.results.master)
    picker.window.destroy()
    studio.close()

    # The Unicode Font tool.
    font = uf.open_window(root)
    font.quiet = True
    settle(font.window)
    result["font_page"] = page_bars(font.window)
    result["font_canvas"] = sorted((o, m) for o, m, bar in bars_of(font.window) if bar.master is font.canvas.master)
    result["font_shrunk"] = shrunk(font.window, 300, 200)
    font.close()

    # The Translations window and its editor, in a temporary translations folder.
    tr.TRANSLATIONS_DIR = temp / "Installed translations"
    tr.LEGACY_DIR = temp / "translations"
    # The window is transient to the patcher's: a shown window stands in for it (a withdrawn one would hide it).
    app = tkinter.Toplevel(root)
    app.builds = [SimpleNamespace(id=f"vv{n}", title=t) for n, t in sorted(tr.TITLES.items())]
    app.all_folder_vars = {b.id: tkinter.StringVar(master=app) for b in app.builds}
    app.exe_var = tkinter.StringVar(master=app)
    app.status_var = tkinter.StringVar(master=app)
    app.last_modified_paths = {}
    app.translation_choices = {}
    app._save_settings = lambda: None
    with mock.patch.object(w, "_win_api", side_effect=OSError("no drag and drop in tests")):
        top = w.open_translations(app, app.builds[2])
    settle(top)
    window = top.translations
    result["translations_page"] = page_bars(top)
    result["translations_list"] = sorted((o, m) for o, m, bar in bars_of(top)
                                         if bar.master is window.file_list.master)
    credit, _entry, _answer = w.build_credit(top)
    settle(credit)
    result["credit_page"] = page_bars(credit)
    credit.destroy()
    window.close()
finally:
    try:
        root.destroy()
    except tkinter.TclError:
        pass
    shutil.rmtree(temp, ignore_errors=True)
print(json.dumps(result))
"""

BOTH = [["horizontal", True], ["vertical", True]]


class RealWindows(unittest.TestCase):
    def test_both_bars_are_always_on_screen(self):
        done = subprocess.run([sys.executable, "-c", TK_CHILD, str(SRC), str(TESTS)],
                              capture_output=True, text=True, timeout=300)
        if done.returncode == NO_TK:
            self.skipTest("no Tk display: " + done.stderr.strip())
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout.strip().splitlines()[-1])
        both = {"horizontal": True, "vertical": True}
        for key in ("studio_page", "picker_page", "font_page", "translations_page", "credit_page"):
            self.assertEqual(result[key], both, key)
        for key in ("studio_tree", "help", "text_canvas", "picker_list", "font_canvas", "translations_list"):
            self.assertEqual(result[key], BOTH, key)
        self.assertEqual(result["studio_resizable"], [True, True])
        self.assertEqual(result["help_resizable"], [True, True])
        # Smaller than its content, the window scrolls both ways.
        self.assertEqual(result["studio_shrunk"], [True, True])
        self.assertEqual(result["font_shrunk"], [True, True])


if __name__ == "__main__":
    unittest.main()
