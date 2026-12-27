"""The Heathen Tribe window (New Believers; the owner, 2026-12-27): a tool of its own on the Tools tab that shows one
village's Heathen camp (src/vv5_heathen_tribe.py).  It reads the save and the patcher's logs and writes nothing."""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import messagebox, ttk

import scroll_both
import vv5_heathen_tribe as tribe_page
import vv_genealogy as gen
import vv_genealogy_window
import vv_tool_fonts

TITLE = "Heathen Tribe"
INTRO = ("Shows how a New Believers village's Heathen tribe is doing: its size, couples, eldest, masters, families, "
         "births and deaths. It only reads the save and the patcher's logs; nothing is changed.")
NOTE = ("Heathens are never counted in your Village Statistics. The save is read as the game last saved it, and the "
        "logs count only records that say they are a Heathen's.")
WIDTH, HEIGHT = 760, 680
MIN_WIDTH, MIN_HEIGHT = 480, 360


def open_heathen_tribe(app, build) -> None:
    vv_genealogy_window.pick_village(
        app, build, TITLE, INTRO, "Show the Tribe",
        lambda dialog, folder, _game, info, _title, _images: _show(app, dialog, folder, info),
        ask_game_folder=False, only_game=tribe_page.GAME)


def _show(app, dialog, folder: Path, info) -> None:
    def read() -> str:
        return app._run_with_wait("Reading the Heathen tribe...\n\nNothing is changed.",
                                  lambda: tribe_page.page(tribe_page.load(folder, info.slot)))
    try:
        text = read()
    except (gen.GenealogyError, OSError, ValueError) as exc:
        messagebox.showerror(TITLE, str(exc), parent=dialog)
        return
    show_page(dialog, f"{TITLE} - {info.name} (Save {info.slot})", text, read)


def show_page(parent, title: str, text: str, refresh) -> tk.Toplevel:
    """The page; Refresh reads the save and the logs again."""
    window = tk.Toplevel(parent)
    window.title(title)
    window.transient(parent)
    window.geometry(f"{min(WIDTH, max(MIN_WIDTH, window.winfo_screenwidth() - 80))}x"
                    f"{min(HEIGHT, max(MIN_HEIGHT, window.winfo_screenheight() - 120))}")
    window.minsize(MIN_WIDTH, MIN_HEIGHT)
    window.resizable(True, True)
    outer = ttk.Frame(window, padding=12)
    outer.pack(fill="both", expand=True)
    note = ttk.Label(outer, text=NOTE, wraplength=MIN_WIDTH - 40, justify="left")
    note.pack(anchor="w", pady=(0, 8))
    outer.bind("<Configure>", lambda event: note.configure(wraplength=max(200, event.width - 32)))
    buttons = ttk.Frame(outer)
    buttons.pack(side="bottom", fill="x", pady=(8, 0))
    ttk.Button(buttons, text="Close", command=window.destroy).pack(side="right")
    holder = ttk.Frame(outer)
    holder.pack(fill="both", expand=True)
    box = vv_tool_fonts.tool_text(holder, wrap="word", height=1, padx=8, pady=8, borderwidth=1, relief="solid")
    scroll_both.bars(box, holder)
    bold = tkfont.nametofont(box.cget("font")).copy()
    bold.configure(weight="bold")
    window.bold_font = bold                 # kept while the window is open
    box.tag_configure("heading", font=bold)

    def fill(words: str) -> None:
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", words)
        for number, line in enumerate(words.split("\n"), 1):
            if line.startswith("== "):
                box.tag_add("heading", f"{number}.0", f"{number}.end")
        box.configure(state="disabled")

    def again() -> None:
        try:
            words = refresh()
        except (gen.GenealogyError, OSError, ValueError) as exc:
            messagebox.showerror(TITLE, str(exc), parent=window)
            return
        fill(words)

    ttk.Button(buttons, text="Refresh", command=again).pack(side="left")
    fill(text)
    window.tribe_box, window.tribe_refresh = box, again         # for the tests
    return window
