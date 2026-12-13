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
* ask_string / ask_integer: both bars, and a set_text lookup changes every word they show;
* a window closed at once (no update between building and destroying it) leaves nothing queued to
  run: an after_idle left behind runs as a command Tk has deleted, a Tcl background error.

And native/shared/scroll_both.h, the companions' own windows' copy: only the keyboard (Tab, Shift+Tab, an
arrow key, a mnemonic) scrolls the control it focuses into view; the window activated again (Windows giving
the focus back to a control scrolled out of view) and a mouse click leave the scroll position where it was --
checked on a real dialog by the dialog kit harness (scripts/build_dialog_kit_harness.ps1).
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
NO_TK = 3
VS_CL = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025"
             r"\bin\Hostx64\x86\cl.exe")
HARNESS = ROOT / "scripts" / "build_dialog_kit_harness.ps1"
FOCUS_CHECKS = 12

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
# another window over that spot (as on a busy desktop): the wheel sent to this window still scrolls it
cover = tk.Toplevel(root)
cover.geometry(f"80x80+{x - 20}+{y - 20}")
cover.lift()
settle(cover)
# its client area (not its title bar) on the spot
cover.geometry(f"80x80+{2 * x - 20 - cover.winfo_rootx()}+{2 * y - 20 - cover.winfo_rooty()}")
settle(cover)
result["covered"] = inside.winfo_containing(x, y) is not None and inside.winfo_containing(x, y).winfo_toplevel() is cover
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

# Each window built, then destroyed at once, with no update between; the event loop then runs long enough for
# anything still queued (an after_idle) to fire. A Tcl background error ("invalid command name ...settle") is
# what a queued callback of a destroyed window turns into.
CLOSED_AT_ONCE = r"""
import json, sys, time, tkinter as tk
from tkinter import ttk
sys.path.insert(0, sys.argv[1])
try:
    root = tk.Tk()
except tk.TclError:
    sys.exit(3)
root.withdraw()
import scroll_both as sb

errors = []
root.tk.createcommand("bgerror", lambda *message: errors.append(" ".join(str(m) for m in message)))


def pump(seconds=0.4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(0.01)


def scroll_window():
    window = tk.Toplevel(root)
    ttk.Label(sb.scroll_window(window, padding=8), text="").pack()
    window.destroy()


def scroll_window_fill():
    window = tk.Toplevel(root)
    sb.scroll_window(window, fill=True)
    window.destroy()


def scroll_frame():
    window = tk.Toplevel(root)
    sb.ScrollFrame(window, padding=4).pack(fill="both", expand=True)
    window.destroy()


def scroll_frame_fill_measuring():
    window = tk.Toplevel(root)
    area = sb.ScrollFrame(window, fill=True)
    area.pack(fill="both", expand=True)
    area._later()                               # the window's <Configure> came: a measure is queued for idle
    window.destroy()


def scroll_frame_alone():
    window = tk.Toplevel(root)
    area = sb.ScrollFrame(window, fill=True)
    area.pack(fill="both", expand=True)
    area._later()
    area.destroy()                              # the area goes, its window stays
    area._later()                               # the window's <Configure> still reaches it
    pump()
    window.destroy()


def always_resizable():
    window = tk.Toplevel(root)
    sb.always_resizable(window)
    window.destroy()


result = {}
for case in (scroll_window, scroll_window_fill, scroll_frame, scroll_frame_fill_measuring, scroll_frame_alone,
             always_resizable):
    errors.clear()
    case()
    pump()
    result[case.__name__] = list(errors)

# Left open, it still settles: its smallest size is set once it is idle.
window = tk.Toplevel(root)
ttk.Label(sb.scroll_window(window, padding=8), text="").pack()
pump()
result["settles"] = list(window.minsize())
window.destroy()
pump()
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
        self.assertTrue(result["covered"], result)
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

    def test_a_window_closed_at_once_leaves_nothing_to_run(self):
        """VF's Tk check: always_resizable's settle and a fill area's measure were queued with after_idle and
        never cancelled, so a window closed before it was idle left them to run as deleted commands."""
        done = subprocess.run([sys.executable, "-c", CLOSED_AT_ONCE, str(SRC)], capture_output=True, text=True,
                              timeout=180)
        if done.returncode == NO_TK:
            self.skipTest("no Tk display: " + done.stderr.strip())
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout.strip().splitlines()[-1])
        for case in ("scroll_window", "scroll_window_fill", "scroll_frame", "scroll_frame_fill_measuring",
                     "scroll_frame_alone", "always_resizable"):
            with self.subTest(case=case):
                self.assertEqual(result[case], [], "a callback ran after its window was destroyed")
        self.assertGreater(min(result["settles"]), 1, result)


class SharedNativeHeader(unittest.TestCase):
    """native/shared/scroll_both.h gives the companions' own windows both bars, always shown."""

    def setUp(self):
        self.header = (ROOT / "native/shared/scroll_both.h").read_text(encoding="utf-8")

    def test_names_no_game_and_needs_only_windows_h(self):
        includes = [line.split(None, 1)[1].strip() for line in self.header.splitlines()
                    if line.startswith("#include")]
        self.assertEqual(includes, ["<windows.h>"])
        self.assertNotIn("vv", self.header.lower().replace("vvfp", "").replace("vv fun", ""))

    def test_both_bars_always_shown(self):
        attach = self.header[self.header.index("static void scroll_both_attach("):]
        self.assertRegex(self.header, r"#define SCROLL_BOTH_STYLES \(WS_HSCROLL \| WS_VSCROLL\)")
        self.assertIn("added = SCROLL_BOTH_STYLES", attach)
        self.assertIn("ShowScrollBar(window, SB_BOTH, TRUE)", attach)
        # grayed, never hidden, when nothing is past the edge
        rng = self.header[self.header.index("static void scroll_both_range("):]
        self.assertIn("SIF_DISABLENOSCROLL", rng[:rng.index("\n}\n")])
        # resizable, with a smallest size of its own
        self.assertIn("WS_THICKFRAME", attach)
        self.assertIn("WM_GETMINMAXINFO", self.header)
        # the wheel scrolls both ways
        for message in ("WM_MOUSEWHEEL", "WM_MOUSEHWHEEL", "MK_SHIFT", "WM_VSCROLL", "WM_HSCROLL"):
            self.assertIn(message, self.header)
        # Shift + the wheel down scrolls right, as in Tk: the vertical wheel's delta (positive = up) turns round;
        # the sideways wheel's own (positive = right) keeps its sign
        proc = self.header[self.header.index("case WM_MOUSEWHEEL:"):]
        shift = proc[:proc.index("case WM_MOUSEHWHEEL:")]
        self.assertIn("scroll_both_wheel(window, SB_HORZ, -GET_WHEEL_DELTA_WPARAM(wparam));", shift)
        self.assertIn("scroll_both_wheel(window, SB_VERT, GET_WHEEL_DELTA_WPARAM(wparam));", shift)
        tilt = proc[proc.index("case WM_MOUSEHWHEEL:"):proc.index("case WM_SIZE:")]
        self.assertIn("scroll_both_wheel(window, SB_HORZ, GET_WHEEL_DELTA_WPARAM(wparam));", tilt)
        # and the harness checks each of the three on every shipped companion's dialogs
        harness = (ROOT / "native/shared/dialog_kit_harness.c").read_text(encoding="utf-8")
        for check in ("MAKEWPARAM(MK_SHIFT, (WORD)(short)-WHEEL_DELTA)", "MAKEWPARAM(MK_SHIFT, (WORD)(short)WHEEL_DELTA)",
                      "WM_MOUSEHWHEEL, MAKEWPARAM(0, (WORD)(short)WHEEL_DELTA)"):
            self.assertIn(check, harness)

    def test_only_the_keyboard_brings_the_focus_into_view(self):
        child = self.header[self.header.index("static LRESULT CALLBACK scroll_both_child_proc("):]
        child = child[:child.index("\n}\n")]
        self.assertIn("if (message == WM_SETFOCUS && scroll_both_by_keyboard(child, (HWND)wparam)) {", child)
        self.assertEqual(self.header.count("scroll_both_show(GetParent(child), child);"), 1)
        keyboard = self.header[self.header.index("static int scroll_both_by_keyboard("):]
        keyboard = keyboard[:keyboard.index("\n}\n")]
        # from another control of the same top-level window: never from nothing, another window or the window
        # itself, which is where the focus comes from when the window is activated again
        self.assertIn("HWND top = GetAncestor(child, GA_ROOT);", keyboard)
        self.assertIn("if (from == NULL || from == top || !IsChild(top, from) || !GetKeyboardState(keys)) {",
                      keyboard)
        # a key of the thread's own keyboard down, and no mouse button (a click)
        for button in ("VK_LBUTTON", "VK_RBUTTON", "VK_MBUTTON", "VK_XBUTTON1", "VK_XBUTTON2"):
            self.assertIn(f"keys[{button}]", keyboard)
        # and the harness checks each case on a real dialog
        harness = (ROOT / "native/shared/dialog_kit_harness.c").read_text(encoding="utf-8")
        for label in ("activated again", "activated again with Alt + Tab", "the dialog given the focus",
                      "another window activated, then the dialog", "a click on a control cut off",
                      "a click on a control in view", "Tab", "Shift+Tab", "the down arrow",
                      "Alt+N (a label's mnemonic)", "Alt+Z (a check box's mnemonic)", "Tab round to the top"):
            self.assertIn(f'"{label}")', harness)
        self.assertIn("check_focus_scrolling();", harness[harness.index("int main("):])

    def test_a_window_cut_to_the_work_area_is_moved_inside_it(self):
        attach = self.header[self.header.index("static void scroll_both_attach("):]
        attach = attach[:attach.index("\n}\n")]
        # cut to the work area: centered on where it opened, then wholly inside (the title bar never above the top)
        self.assertIn("if (clamped && !(style & WS_CHILD)) {", attach)
        for edge in ("if (x + w > work.right) {", "if (y + h > work.bottom) {", "if (x < work.left) {",
                     "if (y < work.top) {"):
            self.assertIn(edge, attach)
        # a window that fits keeps its place
        self.assertIn("UINT move = SWP_NOMOVE;", attach)
        self.assertIn("SetWindowPos(window, NULL, x, y, w, h, move | SWP_NOZORDER", attach)
        # and the harness checks it on every shipped dialog on two made-up smaller screens
        harness = (ROOT / "native/shared/dialog_kit_harness.c").read_text(encoding="utf-8")
        self.assertIn("static const int SMALL[] = { 816, 600 };", harness)
        self.assertIn("not inside the work area", harness)
        self.assertIn("it fits, yet it moved or changed size", harness)

    def test_the_dialog_kit_and_the_tech_menu_attach_it(self):
        kit = (ROOT / "native/shared/vvfp_dialog_kit.h").read_text(encoding="utf-8")
        self.assertIn('#include "scroll_both.h"', kit)
        hook = kit[kit.index("vk_dialog_hook("):]
        init = hook[hook.index("WM_INITDIALOG"):]
        self.assertIn("scroll_both_attach(dialog);", init[:init.index("return")])
        layout = (ROOT / "native/shared/story_layout.h").read_text(encoding="utf-8")
        self.assertIn('#include "scroll_both.h"', layout)
        self.assertIn("scroll_both_attach(dialog);", layout)
        # the Tech menu's own vertical-only scroller is gone
        self.assertNotIn("vvfp_story_make_scrollable", layout)


@unittest.skipUnless(os.name == "nt" and VS_CL.is_file(), "needs Windows and the Visual Studio x86 compiler")
class NativeFocusOnARealDialog(unittest.TestCase):
    """The dialog kit harness's own dialog (no companion DLL needed), hidden, taller and wider than its window."""

    def test_only_the_keyboard_scrolls_to_the_focus(self):
        run = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HARNESS)],
                             capture_output=True, text=True, timeout=600)
        out = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, out)
        self.assertNotIn("FAIL", out)
        self.assertIn(f"focus: {FOCUS_CHECKS} checks", out)
        self.assertIn("dialogs 0, failures 0", out)


if __name__ == "__main__":
    unittest.main()
