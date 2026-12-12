"""Where a game copy saves: the player's save root, the LDW folder and the executable's stem.

The owner, 2026-12-11: "Custom Save Folder Location for each of the games or all of them.  The default location =
Documents\\LDW\\(Game Name) but I would like players to have the ability to select their own locations."  Option (a)
(docs/wip/custom-save-folder-plan.md): the player picks, per patched copy, a folder that stands in for Documents (the
"save root"); the game keeps making LDW\\<stem> inside it.  Nothing picked = Documents, as the stock game.

The choice is one file in the patcher's files folder beside the executable, "VVFP Save Folder.txt"
(native/vvfp_save_folder/save_root.h reads the same format; "VVFP Save Folder.dll" applies it in the game):

    version=1
    folder=D:\\My Saves

The stem is the executable's name up to its FIRST dot, as the engine cuts it (strchr(name, '.') in every game's
SavePath): "Virtual Villagers - Modded 1.5.exe" saves in "...\\LDW\\Virtual Villagers - Modded 1".

Nothing here moves, copies or deletes a save.
"""
from __future__ import annotations

import ctypes
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import patcher_files

CHOICE_FILE = "VVFP Save Folder.txt"
CHOICE_VERSION = 1
# The longest save root: room under MAX_PATH for "\LDW\<stem>\<the game's and the patcher's files>"
# (native/vvfp_save_folder/save_root.h SAVE_ROOT_LIMIT is the same number).
ROOT_LIMIT = 150
LDW = "LDW"

# The save roots the player picked for any copy (the patcher window remembers them), so the tools that list every
# save folder of a game (Back Up Saves, Restore Saves, Copy Player Slot ...) find saves kept there too.
_remembered_roots: list[Path] = []


class SaveRootError(ValueError):
    """A save root the patcher will not use (the message says why, for the player)."""


@dataclass(frozen=True)
class Choice:
    """A copy's choice file.  `root` None = the default (Documents); `usable` False = a file that is there but is
    not a usable choice (the game then saves in Documents, as the stock game)."""

    root: Path | None
    usable: bool = True


def exe_stem(exe: str | os.PathLike[str]) -> str:
    """The executable's name up to its first dot: the engine's save folder name."""
    name = Path(exe).name
    return name.split(".", 1)[0]


def choice_path(exe: str | os.PathLike[str]) -> Path:
    return Path(exe).parent / patcher_files.PATCHER_FILES_FOLDER / CHOICE_FILE


def parse_choice(data: bytes) -> Choice:
    """Read the file's bytes as native/vvfp_save_folder/save_root.h does."""
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return Choice(None, usable=False)
    version: int | None = None
    folder: str | None = None
    for raw in text.split("\n"):
        line = raw.rstrip("\r").lstrip(" \t")
        if not line or line.startswith(";"):
            continue
        key, sep, value = line.partition("=")
        if not sep:
            continue
        if key.casefold() == "version":
            if not value.isascii() or not value.isdigit():
                return Choice(None, usable=False)
            version = int(value)
        elif key.casefold() == "folder":
            folder = value
    if version != CHOICE_VERSION or folder is None:
        return Choice(None, usable=False)
    folder = folder.rstrip(" \t")
    if not folder:
        return Choice(None)
    try:
        return Choice(normalize_root(folder))
    except SaveRootError:
        return Choice(None, usable=False)


def normalize_root(folder: str | os.PathLike[str]) -> Path:
    """An absolute save root without trailing separators ("D:" becomes "D:\\"); SaveRootError otherwise."""
    text = str(folder).replace("/", "\\")
    while len(text) > 3 and text.endswith("\\") and not text.endswith(":\\"):
        text = text[:-1]
    if len(text) == 2 and text[1] == ":":
        text += "\\"
    drive = len(text) >= 3 and text[0].isascii() and text[0].isalpha() and text[1:3] == ":\\"
    share = text.startswith("\\\\") and len(text) >= 5 and text[2] not in "?."
    if not (drive or share):
        raise SaveRootError("Pick a whole folder path, such as D:\\My Saves.")
    if len(text) > ROOT_LIMIT:
        raise SaveRootError(f"That folder's path is {len(text) - ROOT_LIMIT} characters too long "
                            f"(at most {ROOT_LIMIT}).")
    bad = set('"<>|*?') | {chr(c) for c in range(32)}
    if any(ch in bad for ch in text) or ":" in text[2:]:
        raise SaveRootError("That folder's name has a character Windows does not allow in a path.")
    return Path(text)


def read_choice(exe: str | os.PathLike[str]) -> Choice:
    """The copy's choice; no file = the default."""
    try:
        data = choice_path(exe).read_bytes()
    except FileNotFoundError:
        return Choice(None)
    except OSError:
        return Choice(None, usable=False)
    if len(data) >= 4096:
        return Choice(None, usable=False)
    return parse_choice(data)


def choice_text(root: str | os.PathLike[str] | None) -> str:
    """The file's text for `root` (None or "" = the default)."""
    value = "" if root is None or str(root).strip() == "" else str(normalize_root(str(root).strip()))
    return ("; The folder that stands in for Documents for this copy of the game: its saves are in\n"
            "; <folder>\\LDW\\<the game's name>.  Empty = Documents.  Set it in the Virtual Villagers Fun Patcher.\n"
            f"version={CHOICE_VERSION}\nfolder={value}\n")


def write_choice(folder: str | os.PathLike[str], root: str | os.PathLike[str] | None) -> Path:
    """Write the choice file into the patcher's files folder `folder`, atomically (a temporary file, then a
    replace), so the game never reads half a file."""
    target = patcher_files.long_path(Path(folder) / CHOICE_FILE)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_bytes(choice_text(root).encode("utf-8"))
    os.replace(temporary, target)
    return target


def documents_folder() -> Path | None:
    """The real Documents folder, as Windows resolves it (it follows a Documents moved to OneDrive)."""
    from vv_save_backup import documents_folder as resolve
    return resolve()


def save_root_for(exe: str | os.PathLike[str], documents: Path | None = None) -> Path | None:
    """The folder that stands in for Documents for this copy: its chosen root, else Documents."""
    choice = read_choice(exe)
    if choice.root is not None:
        return choice.root
    return documents if documents is not None else documents_folder()


def save_folder_for(exe: str | os.PathLike[str], documents: Path | None = None) -> Path | None:
    """<save root>\\LDW\\<stem>: where this copy's game saves."""
    root = save_root_for(exe, documents)
    return None if root is None else root / LDW / exe_stem(exe)


def remember_roots(roots) -> list[Path]:
    """Set the save roots the tools also search (the patcher window's remembered list); returns them."""
    global _remembered_roots
    found: list[Path] = []
    for root in roots or ():
        try:
            path = normalize_root(str(root))
        except (SaveRootError, TypeError):
            continue
        if all(os.path.normcase(str(path)) != os.path.normcase(str(other)) for other in found):
            found.append(path)
    _remembered_roots = found
    return list(found)


def remembered_roots() -> list[Path]:
    return list(_remembered_roots)


def ldw_folders(documents: Path | None) -> list[Path]:
    """Every LDW folder a game may save in: Documents' first, then each remembered save root's."""
    folders: list[Path] = []
    seen: set[str] = set()
    for root in ([documents] if documents is not None else []) + _remembered_roots:
        folder = root / LDW
        key = os.path.normcase(str(folder))
        if key not in seen:
            seen.add(key)
            folders.append(folder)
    return folders


# ---------------------------------------------------------------------------
# Checks made when the player picks a folder (plan section 2.2, 7)
# ---------------------------------------------------------------------------

def _ansi_spellable(path: Path) -> bool:
    """Whether the game's ANSI API can spell the folder: exactly in the ANSI code page, or as its 8.3 short name
    (the folder must exist for the second)."""
    text = str(path)
    if sys.platform != "win32":
        return text.isascii()
    kernel32 = ctypes.windll.kernel32

    def exact(value: str) -> bool:
        lost = ctypes.c_int(0)
        size = kernel32.WideCharToMultiByte(0, 0x400, value, -1, None, 0, None, ctypes.byref(lost))
        return size > 0 and not lost.value

    if exact(text):
        return True
    buffer = ctypes.create_unicode_buffer(260)
    n = kernel32.GetShortPathNameW(text, buffer, 260)
    return 0 < n < 260 and exact(buffer.value)


def _is_cloud_synced(path: Path) -> bool:
    text = os.path.normcase(str(path))
    for variable in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        value = os.environ.get(variable)
        if value and (text + "\\").startswith(os.path.normcase(value.rstrip("\\")) + "\\"):
            return True
    return any(part.casefold().startswith("onedrive") for part in path.parts[1:])


LOG_FILE = "VVFP Save Folder Log.txt"


def last_problem(exe: str | os.PathLike[str]) -> str | None:
    """The last line of the companion's log beside it (written only when the save root could not be used: at the
    game's start, or during play), or None."""
    log = patcher_files.long_path(Path(exe).parent / patcher_files.PATCHER_FILES_FOLDER / LOG_FILE)
    try:
        lines = [line for line in log.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]
    except OSError:
        return None
    return lines[-1] if lines else None


def check_root(root: str | os.PathLike[str], game_folders=()) -> tuple[Path, list[str]]:
    """Check a folder the player picked.  Returns the normalized root and the warnings to show; raises
    SaveRootError for a folder the patcher refuses (the message says why): one the game could not write, or one
    whose name the game's ANSI calls cannot spell with no 8.3 short name either (the owner, 2026-12-11).  A
    removable or network drive gets no warning when it is picked (if it is not connected when the game starts, the
    companion uses Documents for that session and says so once); a OneDrive folder gets the owner's one-line note.  The folder is made when missing, the
    way the game would make it, and a test file is written and removed to be sure it can be written."""
    path = normalize_root(root)
    warnings: list[str] = []
    resolved = os.path.normcase(str(path))
    if any(part.casefold() == LDW.casefold() for part in path.parts[1:]):
        raise SaveRootError("Pick the folder that holds LDW, not the LDW folder or one inside it: the game makes "
                            "LDW\\<game name> inside the folder you pick.")
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "SystemRoot"):
        value = os.environ.get(variable)
        protected = os.path.normcase(value.rstrip("\\")) if value else ""
        if protected and (resolved == protected or resolved.startswith(protected + "\\")):
            raise SaveRootError("Pick a folder outside Program Files and Windows: Windows would quietly keep the "
                                "saves somewhere else.")
    for folder in game_folders:
        game = os.path.normcase(str(Path(folder)))
        if resolved == game or resolved.startswith(game.rstrip("\\") + "\\"):
            raise SaveRootError("Pick a folder outside the game's folder: reinstalling or re-patching the game "
                                "could remove it.")
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise SaveRootError(f"That folder cannot be made: {exc.strerror or exc}.") from exc
    probe = path / ".vvfp-save-folder-check.tmp"
    try:
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as exc:
        raise SaveRootError(f"The game could not save in that folder: {exc.strerror or exc}.") from exc
    if not _ansi_spellable(path):
        raise SaveRootError("The game cannot use that folder's name: the games spell folder names in your "
                            "Windows language's code page, that name has letters outside it, and the drive "
                            "keeps no short (8.3) names to use instead.  Pick another folder, or rename it.")
    if _is_cloud_synced(path):
        warnings.append("Cloud syncing (OneDrive and the like) can lock a save file for a moment while it uploads.")
    if path.parent == path:
        warnings.append("That is the top of a drive: the game's LDW folder will be made there.")
    return path, warnings


# ---------------------------------------------------------------------------
# Copying a copy's saves to its new folder (plan section 6: copy, never move)
# ---------------------------------------------------------------------------

def _digest(path: Path) -> tuple[int, str]:
    import hashlib
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
            size += len(block)
    return size, h.hexdigest()


def files_in(folder: Path) -> list[Path]:
    """Every file under `folder`, relative to it (no junction or link is entered)."""
    base = patcher_files.long_path(folder)
    if not base.is_dir():
        return []
    found: list[Path] = []
    for current, folders, files in os.walk(base, followlinks=False):
        folders[:] = [name for name in folders if not os.path.islink(os.path.join(current, name))]
        for name in files:
            found.append(Path(current, name).relative_to(base))
    return sorted(found)


def copy_saves(source: Path, destination: Path) -> list[Path]:
    """Copy every file of the save folder `source` into `destination`, then check each copy's size and SHA-256.
    Nothing is overwritten: when `destination` already holds a file of the same name, nothing is copied and
    SaveRootError names the clashes.  The originals are never changed.  Returns the files copied (relative)."""
    import shutil
    relatives = files_in(source)
    target = patcher_files.long_path(destination)
    clashes = [relative for relative in relatives if (target / relative).exists()]
    if clashes:
        shown = ", ".join(str(p) for p in clashes[:5]) + (" ..." if len(clashes) > 5 else "")
        raise SaveRootError(f"The new folder already holds {len(clashes)} file(s) of the same name ({shown}). "
                            "Nothing was copied: pick another folder, or empty that one yourself.")
    base = patcher_files.long_path(source)
    for relative in relatives:
        (target / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(base / relative, target / relative)
    for relative in relatives:
        if _digest(base / relative) != _digest(target / relative):
            raise SaveRootError(f"The copy of {relative} does not match the original; the originals are "
                                "unchanged.")
    return relatives
