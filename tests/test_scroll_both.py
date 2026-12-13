"""The shared always-on scroll bars (src/scroll_both.py; the owner, 2026-12-12: "I hope all windows that
use the windows dialogs have scroll bars, horizontal and vertical too. regardless if they need it").

The module is copied byte for byte by the Virtual Families and Fish and Plant Tycoon patchers, so it
names no game and imports only tkinter. Checked here on real Tk windows (skipped without a display):

* scroll_window: both bars on screen, grayed while the content fits, live and scrolling (wheel up and
  down, Shift + wheel sideways) once the window is smaller than its content; the window resizable with
  the shared smallest size;
* a row of buttons given as `before` keeps its room when the window is shrunk, after the area in Tab;
* fill=True: the content fills the window both ways until the window is smaller than it;
* the wheel over a plain picture canvas scrolls the area around it;
* ask_string / ask_integer: both bars, and a set_text lookup changes every word they show.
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
sys.path.insert(0, str(SRC))
NO_TK = 3

CHILD = r"""
import json, sys, tkinter as tk
from tkinter import ttk
sys.path.insert(0, sys.argv[1])
import scroll_both as sb
try:
    root = tk.Tk()
except tk.TclError as exc:
    print(exc, file=sys.stderr)
    sys.exit(3)
result = {}


def settle(window, times=8):
    for _ in range(times):
        window.update()


# scroll_window with a bottom row
window = tk.Toplevel(root)
row = ttk.Frame(window)
row.pack(side="bottom", fill="x")
ok = ttk.Button(row, text="OK")
ok.pack(side="right")
frame = sb.scroll_window(window, padding=8, before=row)
for n in range(4):
    ttk.Label(frame, text=f"row {n}").pack(anchor="w")
settle(window)
area = frame.scroll_both
result["fits"] = [area.vbar.winfo_ismapped(), area.hbar.winfo_ismapped(), area.vbar.live, area.hbar.live]
result["resizable"] = list(window.resizable())
ttk.Label(frame, text="W" * 120).pack(anchor="w")
for n in range(60):
    ttk.Button(frame, text=f"button {n}").pack(anchor="w")
window.geometry("320x260")
settle(window)
result["shrunk"] = [area.vbar.live, area.hbar.live, bool(ok.winfo_ismapped())]
inside = frame.winfo_children()[0]
x, y = inside.winfo_rootx() + 2, inside.winfo_rooty() + 2
inside.event_generate("<MouseWheel>", delta=-120, rootx=x, rooty=y, when="now")
settle(window, 3)
result["wheel_y"] = area.canvas.yview()[0]
inside.event_generate("<MouseWheel>", delta=-120, state=1, rootx=x, rooty=y, when="now")
settle(window, 3)
result["shift_x"] = area.canvas.xview()[0]
children = window.winfo_children()
result["row_after_area_in_tab"] = children.index(row) > children.index(area)

# fill=True
big = tk.Toplevel(root)
big.geometry("600x400")
inner = sb.scroll_window(big, fill=True)
picture = tk.Canvas(inner, width=100, height=60)            # a plain picture canvas: no scroll command
picture.pack(anchor="nw")
box = tk.Listbox(inner, width=80, height=20)
box.pack(fill="both", expand=True)
settle(big)
result["fill_grows"] = [inner.winfo_width() >= 560, inner.winfo_height() >= 360]
big.geometry("260x180")
settle(big)
fill_area = inner.scroll_both
result["fill_shrunk_live"] = [fill_area.vbar.live, fill_area.hbar.live]
px, py = picture.winfo_rootx() + 2, picture.winfo_rooty() + 2
before = fill_area.canvas.yview()[0]
picture.event_generate("<MouseWheel>", delta=-120, rootx=px, rooty=py, when="now")
settle(big, 3)
result["picture_wheel_moves_area"] = fill_area.canvas.yview()[0] != before or not fill_area.vbar.live

# the question boxes, translated
seen = []


def lookup(key, english):
    return "<" + key + ">"


sb.set_text(lookup)
answers = {}


def poke(kind):
    tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel) and w.winfo_exists()
            and w not in (window, big)]
    top = tops[-1]
    settle(top, 4)
    words = []
    stack = [top]
    while stack:
        widget = stack.pop()
        stack.extend(widget.winfo_children())
        try:
            words.append(str(widget.cget("text")))
        except tk.TclError:
            pass
    bars = [w for w in stack_all(top) if isinstance(w, sb.AlwaysScrollbar)]
    answers[kind] = {"words": words, "bars": sorted(str(b.cget("orient")) for b in bars if b.winfo_ismapped())}
    if kind == "integer":
        entry = next(w for w in stack_all(top) if isinstance(w, ttk.Entry))
        entry.delete(0, "end")
        entry.insert(0, "abc")
        top.event_generate("<Return>")
        settle(top, 3)
        entry.delete(0, "end")
        entry.insert(0, "0")
        top.event_generate("<Return>")
        settle(top, 3)
        entry.delete(0, "end")
        entry.insert(0, "99")
        top.event_generate("<Return>")
        settle(top, 3)
        texts = []
        for widget in stack_all(top):
            try:
                texts.append(str(widget.cget("text")))
            except tk.TclError:
                pass
        answers["integer_errors"] = texts
    top.destroy()


def stack_all(top):
    out, stack = [], [top]
    while stack:
        widget = stack.pop()
        out.append(widget)
        stack.extend(widget.winfo_children())
    return out


errors = []
original_ask = sb._ask


def recording_ask(parent, title, prompt, initial, check, lookup=None):
    if "Number" in title:
        for typed in ("abc", "0", "99"):
            errors.append(check(typed)[1])
    return original_ask(parent, title, prompt, initial, check, lookup)


sb._ask = recording_ask
root.after(300, lambda: poke("string"))
sb.ask_string("Name", "Type a name", parent=root)
root.after(300, lambda: poke("integer"))
sb.ask_integer("Number", "Type a number", minvalue=1, maxvalue=10, parent=root)
answers["checks"] = errors
sb.set_text(None)
answers["english"] = [sb.text(key) for key in sb.TEXTS]
result["ask"] = answers
root.destroy()
print(json.dumps(result))
"""


class SharedModule(unittest.TestCase):
    def test_names_no_game_and_imports_only_tkinter(self):
        text = (SRC / "scroll_both.py").read_text(encoding="utf-8")
        tree = ast.parse(text)
        imported = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                    for alias in node.names}
        imported |= {node.module.split(".")[0] for node in ast.walk(tree)
                     if isinstance(node, ast.ImportFrom) and node.module}
        self.assertEqual(imported - {"__future__"}, {"tkinter"})
        # No module or name of one patcher (the docstring names the patchers that share it).
        self.assertNotIn("vv_", text)

    def test_every_word_shown_is_in_texts(self):
        text = (SRC / "scroll_both.py").read_text(encoding="utf-8")
        tree = ast.parse(text)
        # Every text= given to a widget comes from text(...): no English typed straight into a widget.
        for node in ast.walk(tree):
            if isinstance(node, ast.keyword) and node.arg == "text" and isinstance(node.value, ast.Constant):
                self.assertEqual(node.value.value, "", ast.unparse(node))
        self.assertEqual(set(__import__("scroll_both").TEXTS),
                         {"ok", "cancel", "whole_number", "smallest", "largest"})

    def test_real_windows(self):
        done = subprocess.run([sys.executable, "-c", CHILD, str(SRC)], capture_output=True, text=True, timeout=180)
        if done.returncode == NO_TK:
            self.skipTest("no Tk display: " + done.stderr.strip())
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertEqual(result["fits"], [1, 1, False, False], result)
        self.assertEqual(result["resizable"], [1, 1], result)
        self.assertEqual(result["shrunk"], [True, True, True], "both bars live, the OK row still on screen")
        self.assertGreater(result["wheel_y"], 0.0, result)
        self.assertGreater(result["shift_x"], 0.0, result)
        self.assertTrue(result["row_after_area_in_tab"], result)
        self.assertEqual(result["fill_grows"], [True, True], result)
        self.assertEqual(result["fill_shrunk_live"], [True, True], result)
        self.assertTrue(result["picture_wheel_moves_area"], result)
        ask = result["ask"]
        for kind in ("string", "integer"):
            self.assertEqual(ask[kind]["bars"], ["horizontal", "vertical"], ask)
            self.assertIn("<ok>", ask[kind]["words"], ask)
            self.assertIn("<cancel>", ask[kind]["words"], ask)
            self.assertNotIn("OK", ask[kind]["words"], ask)
            self.assertNotIn("Cancel", ask[kind]["words"], ask)
        self.assertEqual(ask["checks"], ["<whole_number>", "<smallest>", "<largest>"], ask)
        self.assertEqual(ask["english"], ["OK", "Cancel", "Please type a whole number.",
                                          "The smallest allowed is {minvalue}.",
                                          "The largest allowed is {maxvalue}."], ask)


if __name__ == "__main__":
    unittest.main()
