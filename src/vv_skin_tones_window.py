"""The Skin Tones for Everyone window (the owner, 2026-12-08: settings "to give everyone who ever existed in the village
skin tones", like Virtual Families' Skin Tones window), on the Tools tab and in the Skin Tones row's Settings.

Everyone who ever lived in the chosen village, a generation at a time (src/vv_skin_tones_everyone.py has the rules):
each person's own tone, and a tone or Random for the whole generation.  A tone chosen for one person by hand is never
changed by a whole-generation Set or Random.  Anyone who can not be matched safely is grayed out with the reason.
Changes show in red bold, and nothing is written until Apply.

The window is resizable: the people are a list with its own scroll bars, both always shown (never a tall page), and
the controls around it keep their height, a minimum size keeping them on screen (tests/test_window_scrollbars.py).
"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont, messagebox, ttk

import scroll_both
import vv_skin_tones as st
import vv_skin_tones_everyone as everyone

TITLE = "Skin Tones for Everyone"
INTRO = ("Give a skin tone to everyone who ever lived in this village: the living, the Heathens, the dead (their "
         "graves, the Mausoleum and Revive), the departed and the disappeared, and everyone the logs name. The tone "
         "is used wherever the game, the Family Tree and Revive draw them. Pick a generation (1 is the founders), "
         "then set each person's tone, or one tone or Random for the whole generation. A tone you chose for one "
         "person is kept when you set the whole generation. Changes show in red; nothing is saved until Apply.")
NOT_SET = "(not set yet)"
RED = "#b00020"
GRAY = "#8a8a8a"
WIDTH, HEIGHT = 980, 680
MIN_WIDTH, MIN_HEIGHT = 720, 480
COLUMNS = (("name", "Name", 190), ("sex", "Sex", 70), ("status", "Status", 170), ("now", "Skin tone now", 150),
           ("new", "New skin tone", 150), ("why", "Why it can't be changed", 640))


def tone_label(tone: int) -> str:
    return st.logged_name(tone) or NOT_SET


def tone_names(game: int) -> list[str]:
    """The game's eleven tones, light to dark, as the lists show them."""
    return [st.tone_name(t) for t in st.scale(game)]


def generation_label(generation: int) -> str:
    return f"{generation} (founders)" if generation == 1 else str(generation)


class SkinTonesWindow:
    """One village's window; `people` from vv_skin_tones_everyone.load."""

    def __init__(self, parent, people: everyone.People, processes=None):
        self.people = people
        self.processes = processes
        self.changes: dict[int, int] = {}
        self.hand_set: set[int] = set()
        game = people.game
        self.names = tone_names(game)
        self.tones = st.scale(game)
        window = self.window = tk.Toplevel(parent)
        window.title(f"{TITLE} - {people.tribe or 'Village'} (Save {people.slot}) - {people.folder.name}")
        window.transient(parent)
        width = min(WIDTH, max(MIN_WIDTH, window.winfo_screenwidth() - 80))
        height = min(HEIGHT, max(MIN_HEIGHT, window.winfo_screenheight() - 120))
        window.geometry(f"{width}x{height}")
        window.minsize(MIN_WIDTH, MIN_HEIGHT)
        window.resizable(True, True)
        outer = ttk.Frame(window, padding=12)
        outer.pack(fill="both", expand=True)
        intro = ttk.Label(outer, text=INTRO, wraplength=width - 60, justify="left")
        intro.pack(anchor="w")
        wrapped = [intro]
        for note in people.notes:
            label = ttk.Label(outer, text=note, wraplength=width - 60, justify="left")
            label.pack(anchor="w", pady=(4, 0))
            wrapped.append(label)
        # The intro and notes wrap to the window's width, so none of their words are cut off when it is narrowed.
        outer.bind("<Configure>", lambda event: [label.configure(wraplength=max(200, event.width - 32))
                                                 for label in wrapped])

        line = ttk.Frame(outer)
        line.pack(fill="x", pady=(10, 2))
        ttk.Label(line, text="Generation:").pack(side="left")
        generations = people.generations() or [1]
        self.generation_var = tk.StringVar(value=generation_label(generations[0]))
        self.generation_box = ttk.Combobox(line, textvariable=self.generation_var, state="readonly", width=14,
                                           values=[generation_label(g) for g in generations])
        self.generation_box.pack(side="left", padx=(4, 8))
        self.generation_box.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        last = generations[-1]
        ttk.Label(line, text=f"This village has {'1 generation' if last == 1 else f'generations 1 to {last}'}, "
                             f"{len(people.entries)} people in all.").pack(side="left")

        whole = ttk.Frame(outer)
        whole.pack(fill="x", pady=2)
        ttk.Label(whole, text="Whole generation:").pack(side="left")
        self.whole_var = tk.StringVar(value=self.names[0])
        ttk.Combobox(whole, textvariable=self.whole_var, values=self.names, state="readonly",
                     width=max(len(n) for n in self.names) + 2).pack(side="left", padx=(4, 4))
        self.set_whole_button = ttk.Button(whole, text="Set", command=self.set_whole)
        self.set_whole_button.pack(side="left")
        self.random_whole_button = ttk.Button(whole, text="Random", command=self.random_whole)
        self.random_whole_button.pack(side="left", padx=(4, 0))

        buttons = ttk.Frame(outer)
        buttons.pack(side="bottom", fill="x", pady=(8, 0))
        self.count_var = tk.StringVar()
        ttk.Label(buttons, textvariable=self.count_var).pack(side="left")
        ttk.Button(buttons, text="Close", command=window.destroy).pack(side="right")
        self.apply_button = ttk.Button(buttons, text="Apply", command=self.apply)
        self.apply_button.pack(side="right", padx=(0, 8))

        chosen = ttk.Frame(outer)
        chosen.pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Label(chosen, text="Selected people:").pack(side="left")
        self.one_var = tk.StringVar(value=self.names[0])
        ttk.Combobox(chosen, textvariable=self.one_var, values=self.names, state="readonly",
                     width=max(len(n) for n in self.names) + 2).pack(side="left", padx=(4, 4))
        self.set_one_button = ttk.Button(chosen, text="Set", command=self.set_selected)
        self.set_one_button.pack(side="left")
        self.random_one_button = ttk.Button(chosen, text="Random", command=self.random_selected)
        self.random_one_button.pack(side="left", padx=(4, 0))
        ttk.Button(chosen, text="Undo", command=self.undo_selected).pack(side="left", padx=(12, 0))

        table = ttk.Frame(outer)
        table.pack(fill="both", expand=True, pady=(6, 0))
        # Rows tall enough for the bold red of a change at any Windows scaling (the default row height clips it).
        plain = tkfont.nametofont("TkDefaultFont")
        self.bold = plain.copy()
        self.bold.configure(weight="bold")
        style = ttk.Style(window)
        style.configure("SkinTones.Treeview", rowheight=int(self.bold.metrics("linespace") * 1.25) + 2)
        self.tree = ttk.Treeview(table, columns=[c[0] for c in COLUMNS], show="headings", selectmode="extended",
                                 style="SkinTones.Treeview")
        for key, heading, size in COLUMNS:
            self.tree.heading(key, text=heading, anchor="w")
            self.tree.column(key, width=size, minwidth=60, stretch=key == "why")
        # Both bars always shown (the owner, 2026-12-12), grayed while the list fits.
        scroll_both.bars(self.tree, table)
        self.tree.tag_configure("grayed", foreground=GRAY)
        self.tree.tag_configure("changed", foreground=RED, font=self.bold)
        self.refresh()

    # -- what is shown ----------------------------------------------------------------------------------------

    def generation(self) -> int:
        text = self.generation_var.get().split(" ", 1)[0]
        return int(text) if text.isdigit() else 1

    def refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for e in self.people.of_generation(self.generation()):
            new = self.changes.get(e.pid)
            tags = ("grayed",) if not e.settable else ("changed",) if new is not None else ()
            self.tree.insert("", "end", iid=str(e.pid), tags=tags, values=(
                e.name, e.sex, e.status, tone_label(e.tone), "" if new is None else tone_label(new), e.reason))
        n = len(self.changes)
        self.count_var.set("No changes yet." if n == 0 else f"{n} change{'s' if n != 1 else ''} to apply.")

    def _keep(self, plan: dict[int, int], by_hand: bool) -> None:
        by = self.people.by_pid()
        for pid, tone in plan.items():
            if tone == by[pid].tone:
                self.changes.pop(pid, None)
            else:
                self.changes[pid] = tone
            if by_hand:
                self.hand_set.add(pid)
        self.refresh()

    # -- the buttons --------------------------------------------------------------------------------------------

    def _tone(self, var: tk.StringVar) -> int:
        return self.tones[self.names.index(var.get())]

    def set_whole(self) -> None:
        self._keep(everyone.plan_generation(self.people, self.generation(), self._tone(self.whole_var),
                                            self.hand_set), False)

    def random_whole(self) -> None:
        self._keep(everyone.plan_generation(self.people, self.generation(), everyone.RANDOM, self.hand_set), False)

    def _selected(self) -> list[everyone.Entry]:
        by = self.people.by_pid()
        return [by[int(i)] for i in self.tree.selection() if by[int(i)].settable]

    def set_selected(self) -> None:
        self._keep({e.pid: self._tone(self.one_var) for e in self._selected()}, True)

    def random_selected(self) -> None:
        self._keep({e.pid: everyone.random_tone(self.people.game) for e in self._selected()}, True)

    def undo_selected(self) -> None:
        for e in self._selected():
            self.changes.pop(e.pid, None)
            self.hand_set.discard(e.pid)
        self.refresh()

    def summary(self) -> list[str]:
        by = self.people.by_pid()
        out = []
        for pid, tone in sorted(self.changes.items(), key=lambda kv: (by[kv[0]].generation, by[kv[0]].name)):
            e = by[pid]
            where = "" if e.living else " (not in the village now)"
            out.append(f"Generation {e.generation}: {e.name}{where}: {tone_label(e.tone)} -> {tone_label(tone)}")
        return out

    def apply(self, confirm=None) -> everyone.Applied | None:
        if not self.changes:
            messagebox.showinfo(TITLE, "Nothing has been changed yet.", parent=self.window)
            return None
        ask = confirm or self._confirm
        if not ask(self.summary()):
            return None
        try:
            done = everyone.apply(self.people, dict(self.changes), self.processes)
        except everyone.SkinTonesError as exc:
            messagebox.showerror(TITLE, str(exc), parent=self.window)
            return None
        self.changes.clear()
        self.hand_set.clear()
        self.refresh()
        messagebox.showinfo(TITLE, f"{len(done.changed)} skin tone{'s' if len(done.changed) != 1 else ''} saved. "
                                   "The save folder was backed up first (\"(before skin tones)\"), and each change is "
                                   "in the Births and Conceptions log.", parent=self.window)
        return done

    def _confirm(self, lines: list[str]) -> bool:
        """Every change listed in a box that scrolls, with Apply and Cancel."""
        dialog = tk.Toplevel(self.window)
        dialog.title(TITLE)
        dialog.transient(self.window)
        dialog.geometry("640x420")
        dialog.minsize(420, 260)
        dialog.resizable(True, True)
        frame = ttk.Frame(dialog, padding=10)
        frame.pack(fill="both", expand=True)
        question = ttk.Label(frame, text=f"Save these {len(lines)} skin tone{'s' if len(lines) != 1 else ''}? The save "
                                         "folder is backed up first. The game must be closed.", wraplength=600,
                             justify="left")
        question.pack(anchor="w")
        # The question wraps to the window's width, so none of it is cut off when the window is narrowed.
        frame.bind("<Configure>", lambda event: question.configure(wraplength=max(200, event.width - 24)), add="+")
        answer = {"yes": False}
        row = ttk.Frame(frame)
        row.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(row, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(row, text="Apply", command=lambda: (answer.update(yes=True), dialog.destroy())).pack(
            side="right", padx=(0, 8))
        # Both bars always shown (the owner, 2026-12-12); the words wrap, so the horizontal one stays grayed.
        holder, box = scroll_both.scrolled(frame, tk.Text, wrap="word", height=10)
        holder.pack(side="left", fill="both", expand=True, pady=(6, 0))
        box.insert("1.0", "\n".join(lines))
        box.configure(state="disabled")
        dialog.grab_set()
        dialog.wait_window()
        return answer["yes"]


def show(parent, folder, game: int, slot: int, processes=None) -> SkinTonesWindow | None:
    """The window for the save in slot `slot` of `folder`; an error told and None when it can not be read."""
    try:
        people = everyone.load(folder, game, slot)
    except Exception as exc:  # noqa: BLE001 -- told, never fatal: nothing was written
        messagebox.showerror(TITLE, f"This village could not be read, so nothing was changed ({exc}).", parent=parent)
        return None
    return SkinTonesWindow(parent, people, processes)


def open_skin_tones(app, build) -> None:
    """Choose a game, its save folder and a tribe, then the window."""
    import vv_genealogy_window
    vv_genealogy_window.pick_village(
        app, build, TITLE,
        "Give a skin tone to everyone who ever lived in the chosen village, a generation at a time. Nothing is "
        "changed until you press Apply in the next window; then the save folder is backed up first, and the game "
        "must be closed.",
        "Choose Skin Tones...", lambda dialog, folder, game, info, title, images: show(dialog, folder, game, info.slot),
        ask_game_folder=False)
