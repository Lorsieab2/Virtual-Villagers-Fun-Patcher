"""The Save Folder window (One Game tab and Tools): where a patched copy of a game saves.

The owner, 2026-12-11: "Custom Save Folder Location for each of the games or all of them.  The default location =
Documents\\LDW\\(Game Name) but I would like players to have the ability to select their own locations."  Per patched
copy, the player picks a folder that stands in for Documents; the game then saves in <folder>\\LDW\\<game name>
(docs/wip/custom-save-folder-plan.md, option (a)).  The choice is "VVFP Save Folder.txt" in the copy's patcher folder
(src/vv_save_folder.py), read by "VVFP Save Folder.dll" when the game starts: changing it needs no re-patch.

Saves are never moved: when the old folder holds the copy's saves, the player chooses to copy them (checked file by
file; nothing is overwritten) or to start with an empty folder.  The originals stay where they were.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import patcher_files
import vv_save_backup
import vv_save_folder as sf

TITLE = "Save Folder"
COMPANION = "VVFP Save Folder.dll"


def ships_companion(exe: Path) -> bool:
    """Whether this copy was patched with the save folder companion (then a change is only the choice file)."""
    return (exe.parent / patcher_files.PATCHER_FILES_FOLDER / COMPANION).is_file()


def describe(exe: Path, documents: Path | None) -> str:
    choice = sf.read_choice(exe)
    folder = sf.save_folder_for(exe, documents)
    where = str(folder) if folder is not None else "(Windows did not report your Documents folder)"
    if not choice.usable:
        return (f"{where}\n(The copy's choice file cannot be read, so the game saves in Documents. Choose a folder "
                "or Use Default to write it again.)")
    if choice.root is None:
        return f"{where}\n(the default: Documents)"
    problem = sf.last_problem(exe)
    return f"{where}\nLast problem: {problem}" if problem else where


def change(app, exe: Path, root: str | None, remember: Callable[[Path], None]) -> bool:
    """Set the copy's save root (None: the default), offering to copy its saves.  True when the choice was
    written."""
    documents = sf.documents_folder()
    old_folder = sf.save_folder_for(exe, documents)
    if not ships_companion(exe):
        messagebox.showerror(TITLE, "This copy was patched by an older patcher. Patch it again with this "
                                    "version first, then choose its save folder.", parent=app)
        return False
    if old_folder is not None and vv_save_backup.running_game_count(old_folder) > 0:
        messagebox.showerror(TITLE, "Close the game first: it is running and saves in the current folder.",
                             parent=app)
        return False
    new_root: Path | None = None
    if root is not None:
        try:
            new_root, warnings = sf.check_root(root, game_folders=[exe.parent])
        except sf.SaveRootError as exc:
            messagebox.showerror(TITLE, str(exc), parent=app)
            return False
        if warnings and not messagebox.askokcancel(TITLE, "\n\n".join(warnings), parent=app):
            return False
    new_folder = (new_root if new_root is not None else documents)
    new_folder = None if new_folder is None else new_folder / sf.LDW / sf.exe_stem(exe)
    if new_folder is not None and old_folder is not None \
            and os.path.normcase(str(new_folder)) == os.path.normcase(str(old_folder)):
        sf.write_choice(exe.parent / patcher_files.PATCHER_FILES_FOLDER, new_root)
        return True
    if old_folder is not None and new_folder is not None and sf.files_in(old_folder):
        answer = messagebox.askyesnocancel(
            TITLE,
            f"This copy's saves are in {old_folder}.\n\n"
            f"Copy them to {new_folder}?\n\n"
            "Yes copies them (each file is checked; nothing in the new folder is overwritten). No starts with an "
            "empty folder. Either way the originals stay where they are and the game no longer uses them.",
            parent=app)
        if answer is None:
            return False
        if answer:
            try:
                copied = sf.copy_saves(old_folder, new_folder)
            except (sf.SaveRootError, OSError) as exc:
                messagebox.showerror(TITLE, str(exc), parent=app)
                return False
            messagebox.showinfo(TITLE, f"Copied {len(copied)} file(s). The originals are still in {old_folder}.",
                                parent=app)
    sf.write_choice(exe.parent / patcher_files.PATCHER_FILES_FOLDER, new_root)
    if new_root is not None:
        remember(new_root)
    return True


def open_save_folder(app, exe: Path | None = None, remember: Callable[[Path], None] | None = None) -> None:
    """The window, for the patched copy `exe` (None: the player browses to one)."""
    remember = remember or (lambda root: None)
    dialog = tk.Toplevel(app)
    dialog.title(TITLE)
    dialog.transient(app)
    frame = ttk.Frame(dialog, padding=16)
    frame.pack(fill="both", expand=True)
    ttk.Label(
        frame,
        text=("Where this patched copy of the game saves. The folder you choose stands in for Documents: the game "
              "makes LDW\\<game name> inside it, as it does in Documents. Each patched copy has its own choice; "
              "nothing chosen means Documents, as the unpatched game. Your saves are never moved: you can copy "
              "them to the new folder, and the originals stay where they are. If the folder cannot be used when the "
              "game starts (a drive that is not plugged in), the game saves in Documents for that session and says "
              "so once.\n\n"
              "A OneDrive folder works too, but cloud syncing can lock a save file for a moment while it uploads."),
        wraplength=560, justify="left",
    ).pack(anchor="w")
    exe_var = tk.StringVar(value=str(exe) if exe else "")
    row = ttk.Frame(frame)
    row.pack(fill="x", pady=(12, 0))
    ttk.Label(row, text="Patched game:").pack(side="left")
    ttk.Entry(row, textvariable=exe_var, width=60).pack(side="left", padx=(6, 0), fill="x", expand=True)
    where = ttk.Label(frame, text="", wraplength=560, justify="left")

    def current() -> Path | None:
        text = exe_var.get().strip()
        path = Path(text) if text else None
        return path if path is not None and path.is_file() and path.suffix.lower() == ".exe" else None

    def refresh(*_args) -> None:
        path = current()
        where.configure(text="Saves are in: " + (describe(path, sf.documents_folder()) if path
                                                 else "(choose a patched game's .exe)"))

    def browse() -> None:
        chosen = filedialog.askopenfilename(parent=dialog, title="The patched game",
                                            filetypes=(("Games", "*.exe"),))
        if chosen:
            exe_var.set(chosen)

    def pick() -> None:
        path = current()
        if path is None:
            return
        chosen = filedialog.askdirectory(parent=dialog, title="The folder that stands in for Documents",
                                         mustexist=False)
        if chosen and change(dialog, path, chosen, remember):
            refresh()

    def default() -> None:
        path = current()
        if path is not None and change(dialog, path, None, remember):
            refresh()

    def open_folder() -> None:
        path = current()
        folder = sf.save_folder_for(path) if path else None
        if folder is None:
            return
        if not folder.is_dir():
            messagebox.showinfo(TITLE, f"{folder} does not exist yet: the game makes it the first time it saves.",
                                parent=dialog)
            return
        os.startfile(folder)  # noqa: S606 -- the player's own folder, in Explorer

    ttk.Button(row, text="Browse...", command=browse).pack(side="left", padx=(6, 0))
    where.pack(anchor="w", pady=(12, 0))
    buttons = ttk.Frame(frame)
    buttons.pack(anchor="w", pady=(12, 0))
    ttk.Button(buttons, text="Change...", command=pick).pack(side="left")
    ttk.Button(buttons, text="Use Default (Documents)", command=default).pack(side="left", padx=(8, 0))
    ttk.Button(buttons, text="Open Save Folder", command=open_folder).pack(side="left", padx=(8, 0))
    ttk.Button(buttons, text="Close", command=dialog.destroy).pack(side="left", padx=(8, 0))
    exe_var.trace_add("write", refresh)
    refresh()
