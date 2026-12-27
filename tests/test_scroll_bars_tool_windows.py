"""Both scroll bars, always shown, on the tool windows (the owner, 2026-12-12: "I hope all windows that use
the windows dialogs have scroll bars, horizontal and vertical too. regardless if they need it").

The static checks walk the tool windows' files: every Toplevel they create either puts its controls in
scrollable_frame / scroll_both.scroll_window, is made resizable with scroll_both.always_resizable, or is
already resizable with a minimum size of its own that keeps its pickers and buttons on screen (its scrolling
areas then carry both bars). No plain ttk / tk Scrollbar is left in them (scroll_both.AlwaysScrollbar is
always shown, grayed while there is nothing to scroll), no window is fixed-size, and no tkinter.simpledialog
question box is used (scroll_both.ask_string / ask_integer have both bars). The Tk checks open real windows
-- Skin Tones for Everyone with its Apply question, Game Mechanics, the Custom Island Event Library, Stew
Recipes, the move preview and Yes / No question, and the Player Events report -- and find both bars on
screen. They run in their own interpreter and skip cleanly when there is no Tk display.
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
NO_TK = 3
FILES = ("vv_skin_tones_window.py", "vv_cie_library_window.py", "vv_copy_slot_window.py",
         "vv_backup_details_window.py", "vv_player_events_ui.py", "vv_stew_recipes_window.py",
         "vv_game_mechanics_window.py", "vv_villager_info.py", "vv5_heathen_tribe_window.py")
PAGE_HELPERS = ("scrollable_frame(", "scroll_window(", "always_resizable(")


def _windows(name: str) -> list[tuple[str, int, str]]:
    """(enclosing function, line, its source) for every Toplevel the file creates."""
    text = (SRC / name).read_text(encoding="utf-8")
    tree = ast.parse(text, filename=name)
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
                where = ".".join(n.name for n in stack) or "<module>"
                source = ast.get_source_segment(text, function) if function is not None else text
                found.append((where, child.lineno, source))
            visit(child, stack)

    visit(tree, [])
    return found


class StaticChecks(unittest.TestCase):
    def test_every_window_scrolls_or_is_resizable(self) -> None:
        problems, count = [], 0
        for name in FILES:
            for where, line, source in _windows(name):
                count += 1
                if any(helper in source for helper in PAGE_HELPERS):
                    continue
                # Already resizable, with a minimum size that keeps its controls on screen.
                if "resizable(True, True)" in source and "minsize(" in source:
                    continue
                problems.append(f"{name}::{where} (line {line}): no scrolling page and not resizable")
        self.assertGreaterEqual(count, 10, "the walk found too few windows")
        self.assertEqual(problems, [])

    def test_no_plain_scroll_bar_fixed_size_or_simpledialog(self) -> None:
        for name in FILES:
            text = (SRC / name).read_text(encoding="utf-8")
            with self.subTest(file=name):
                for plain in ("ttk.Scrollbar(", "tk.Scrollbar(", "tkinter.Scrollbar("):
                    self.assertNotIn(plain, text, f"{plain} shows only when needed: use scroll_both.AlwaysScrollbar")
                self.assertNotIn("resizable(False", text, "every window can be resized")
                self.assertNotIn("simpledialog", text, "question boxes are scroll_both.ask_string / ask_integer")

    def test_question_aliases_use_the_shared_boxes(self) -> None:
        sys.path.insert(0, str(SRC))
        try:
            import scroll_both
            import vv_cie_library_window
            import vv_player_events_ui
        finally:
            sys.path.remove(str(SRC))
        self.assertIs(vv_cie_library_window.ASK_STRING, scroll_both.ask_string)
        self.assertIs(vv_player_events_ui.ASK_INTEGER, scroll_both.ask_integer)


CHILD = r"""
import json, sys, tkinter
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1])
documents = Path(sys.argv[2])
import scroll_both, vv_save_backup
vv_save_backup.documents_folder = lambda: documents
vv_save_backup.find_save_folders = lambda title, where: []
import vv_cie_library_window, vv_copy_slot_window, vv_game_mechanics_window, vv_player_events_ui
import vv_skin_tones_window, vv_stew_recipes_window
try:
    root = tkinter.Tk()
except tkinter.TclError as exc:
    print(exc, file=sys.stderr)
    sys.exit(3)
# Not withdrawn: a window that is transient to a withdrawn parent is never shown.
root.geometry("200x100+0+0")


class Build:
    def __init__(self, title):
        self.title = title


root.builds = [Build(t) for t in vv_cie_library_window.GAME_TITLES.values()]
root._game_folders_for = lambda save_folder: []


def settle(window):
    for _ in range(8):
        window.update()


def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)


def bars(window):
    # Every always-shown bar in the window: [orient, on screen].
    settle(window)
    return sorted([str(b.cget("orient")), bool(b.winfo_ismapped())]
                  for b in walk(window) if isinstance(b, scroll_both.AlwaysScrollbar))


out = {}
# Skin Tones for Everyone, with two made-up people, and its Apply question.
entries = [SimpleNamespace(pid=n, name=f"Person {n}", sex="Male", status="Living", tone=0, reason="",
                           settable=True, generation=1, living=True) for n in range(2)]
people = SimpleNamespace(game=3, tribe="Test", slot=1, folder=documents, notes=[], entries=entries,
                         generations=lambda: [1], of_generation=lambda g: list(entries),
                         by_pid=lambda: {e.pid: e for e in entries})
skin = vv_skin_tones_window.SkinTonesWindow(root, people)
out["skin"] = bars(skin.window)
out["skin_resizable"] = list(skin.window.resizable())
original_toplevel = tkinter.Toplevel
made = []


def open_only(*args, **options):
    # The question's window, kept open: no grab, and no waiting for an answer.
    window = original_toplevel(*args, **options)
    window.grab_set = lambda: None
    window.wait_window = lambda *a: None
    made.append(window)
    return window


tkinter.Toplevel = open_only
skin._confirm(["Generation 1: Person 0: (not set yet) -> Fair"])
tkinter.Toplevel = original_toplevel
confirm = made[0]
out["skin_confirm"] = bars(confirm)
out["skin_confirm_resizable"] = list(confirm.resizable())
confirm.destroy()
skin.window.destroy()

window = vv_game_mechanics_window.open_game_mechanics(root, root.builds[2])
out["mechanics"] = bars(window)
window.mechanics_close()

window = vv_cie_library_window.open_cie_library(root, root.builds[2])
out["cie"] = bars(window)
out["cie_resizable"] = list(window.resizable())
window.cie.close()

window = vv_stew_recipes_window.open_stew_recipes(root, 3)
out["stew"] = bars(window)
window.destroy()

top, _answer = vv_copy_slot_window.build_preview(root, "Move Player Slot", "Move?", ["a  ->  b"] * 3)
out["preview"] = bars(top)
out["preview_resizable"] = list(top.resizable())
top.destroy()
top, _answer = vv_copy_slot_window.build_yes_no(root, "Copy Player Slot", "Replace it?")
out["yes_no"] = bars(top)
out["yes_no_resizable"] = list(top.resizable())
top.destroy()

parent = tkinter.Toplevel(root)
top = vv_player_events_ui.report_window(parent, "Check File", "No problems: every event is ready.")
out["report"] = bars(top)
out["report_resizable"] = list(top.resizable())
top.destroy()
parent.destroy()
root.destroy()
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
            raise AssertionError(done.stderr[-3000:])
        cls.result = json.loads(done.stdout.strip().splitlines()[-1])

    def both_shown(self, key: str) -> None:
        found = self.result[key]
        shown = sorted({orient for orient, mapped in found if mapped})
        self.assertEqual(shown, ["horizontal", "vertical"], f"{key}: {found}")

    def test_skin_tones_window_and_its_question(self) -> None:
        self.both_shown("skin")
        self.both_shown("skin_confirm")
        self.assertEqual(self.result["skin_resizable"], [True, True])
        self.assertEqual(self.result["skin_confirm_resizable"], [True, True])

    def test_game_mechanics_window(self) -> None:
        self.both_shown("mechanics")

    def test_cie_library_window(self) -> None:
        self.both_shown("cie")
        self.assertEqual(self.result["cie_resizable"], [True, True])

    def test_stew_recipes_window(self) -> None:
        self.both_shown("stew")

    def test_move_preview_and_yes_no_question(self) -> None:
        for key in ("preview", "yes_no"):
            with self.subTest(window=key):
                self.both_shown(key)
                self.assertEqual(self.result[f"{key}_resizable"], [True, True])

    def test_player_events_report(self) -> None:
        self.both_shown("report")
        self.assertEqual(self.result["report_resizable"], [True, True])


if __name__ == "__main__":
    unittest.main()
