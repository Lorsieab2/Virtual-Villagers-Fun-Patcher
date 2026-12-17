"""Back Up Saves: pause a running game, then copy its save folder into itself.

The owner's request: "an easy tool to pause the player's saves and make a copy
of them in the save folder too", as a button in the patcher window that pauses
the game and then copies.

Where the saves are
    Every Virtual Villagers game saves under Documents\\LDW\\<its exe's name>.
    A patched game is "<title> - Modded.exe" (or "- Modded 256", "- Modded
    Playtest", "- Modded 256 Playtest"), so its saves are in
    Documents\\LDW\\<title> - Modded...\\. Documents is resolved through the
    Windows Known Folder API, because it may be redirected (to OneDrive, as on
    the owner's machine); a home-relative guess would name a folder the games
    never write to.

What is copied
    Everything in the save folder -- the game's .ldw saves, the patcher's
    "Virtual Villagers Fun Patcher" folder (each save's own Logs and Data), the
    older "Virtual Villagers Fun Patcher Logs" and "Virtual Villagers Fun Patcher
    Data" folders with all their subfolders, and any other file the patcher
    keeps beside the saves -- except the "Backups" folder itself. A link inside
    the save folder is never followed, except a log folder the player moved to
    another drive and left a junction or link in place of (moved_log_folders):
    its logs are copied as real files, at the place they would have if it had
    not been moved. The copy goes
    into a new "Backups\\YYYY-MM-DD HHMM" folder inside that same save folder
    (its date, time and label in "Backups Index.txt": short_backup_name; older
    builds' "Backups\\Backup <date> (...)" folders are read as before). An
    existing backup is never written into or replaced, and
    every copied file is read back and checked against the original's size and
    SHA-256.

Pausing
    If the game that uses the folder is running, every process of it is
    suspended for the copy and always resumed afterwards, even when the copy
    fails. If any of them cannot be suspended the backup is refused rather
    than taken while the game might be writing. The game is never closed.
    These games save when the player quits normally and autosave every 10
    real-life minutes while running (checked every frame, counting while
    paused; src/vv_game_mechanics.py autosave_line), so a backup of a
    running game holds the village as of its last save or autosave.

Restore
    A backup is restored -- the whole save folder, or one save slot -- only
    while the game is closed, and only after the current saves have been
    backed up, labelled "(before restore)". See restore_backup. The logs of a
    log folder the player moved are written back through the link, to where
    they really are; the link is never replaced and nothing there is removed
    (plan_restore, _refuse_lost_log_links). Any other file behind a link is
    written back through it the same way, after it is backed up; a restore
    in which two names are one real file through a link is refused, nothing
    changed (_refuse_one_file_two_names). Every refusal comes before any file
    changes, The Secret City's backups too (prepare_restore).

Nothing here touches Tk, so the GUI runs it on a worker thread, and the tests
drive it with a fake Documents folder and a fake process controller.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import re
import shutil
import stat
import sys
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PureWindowsPath
from typing import Callable, Iterator, Protocol

import vv_long_paths as lp
import vv_save_clock
import vv_save_layout as layout
import vv3_second_faction

# The folder the backups go into, inside each save folder. Every patcher
# feature that reads or deletes files in a save folder looks only at named
# files or at its own named subfolders, so nothing in here is ever read,
# migrated or deleted by them (tests/test_save_backup.py pins that).
BACKUPS_FOLDER = "Backups"
BACKUP_PREFIX = "Backup "

# The suffixes the patcher gives a built game, in the order they are listed.
# A save folder with one of these names was made by a patched game, so the
# chooser ticks it by default; other "<title> - Modded..." folders (a copy the
# player made, say) are listed but left for the player to tick.
PATCHER_SUFFIXES = (
    "Modded",
    "Modded 256",
    "Modded Playtest",
    "Modded 256 Playtest",
)

HASH_CHUNK = 1024 * 1024


class BackupError(Exception):
    """A backup that could not be made, with a reason a player can read."""


class PauseRefused(BackupError):
    """The game is running and could not be paused, so nothing was copied."""


# ---------------------------------------------------------------------------
# Documents and the save folders
# ---------------------------------------------------------------------------


def documents_folder() -> Path | None:
    """The Documents folder as Windows resolves it, or None if it cannot.

    SHGetKnownFolderPath(FOLDERID_Documents) follows folder redirection, so a
    Documents moved to OneDrive or a network share is found where the games
    actually save. There is deliberately no home-relative fallback: a guessed
    folder would only make the tool report "no saves found" for a player whose
    saves are elsewhere.
    """
    if sys.platform != "win32":
        return None
    try:
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}
        folder_id = GUID(
            0xFDD39AD0,
            0x238F,
            0x46AF,
            (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7),
        )
        shell32 = ctypes.windll.shell32
        ole32 = ctypes.windll.ole32
        shell32.SHGetKnownFolderPath.argtypes = [
            ctypes.POINTER(GUID),
            wintypes.DWORD,
            wintypes.HANDLE,
            ctypes.POINTER(ctypes.c_wchar_p),
        ]
        shell32.SHGetKnownFolderPath.restype = ctypes.c_long
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole32.CoTaskMemFree.restype = None
        result = ctypes.c_wchar_p()
        status = shell32.SHGetKnownFolderPath(
            ctypes.byref(folder_id), 0, None, ctypes.byref(result)
        )
        try:
            if status == 0 and result.value:
                return Path(result.value)
        finally:
            ole32.CoTaskMemFree(ctypes.cast(result, ctypes.c_void_p))
    except (OSError, AttributeError):
        pass
    return None


def is_patcher_save_folder(title: str, name: str) -> bool:
    """Whether ``name`` is the save folder of a game the patcher built."""
    return any(
        name.casefold() == f"{title} - {suffix}".casefold()
        for suffix in PATCHER_SUFFIXES
    )


def find_save_folders(title: str, documents: Path | None) -> list[Path]:
    """Every Documents\\LDW\\<title> - Modded... folder, patcher-made ones first.

    The stock game's own "<title>" folder is not listed: the tool backs up the
    patched games' saves. Any other folder whose name starts with
    "<title> - Modded" -- a copy the player made, a renamed test build -- is
    listed too, because a game run from such an exe saves there.

    A copy given its own save root (src/vv_save_folder.py) saves in <root>\\LDW instead: every save root the
    patcher window remembers is searched after Documents.
    """
    import vv_save_folder

    prefix = f"{title} - Modded".casefold()
    found = []
    for ldw in vv_save_folder.ldw_folders(documents):
        if not ldw.is_dir():
            continue
        found.extend(
            entry
            for entry in ldw.iterdir()
            if entry.name.casefold().startswith(prefix) and entry.is_dir()
            and not vv_save_folder.is_backup_folder(entry)    # never LDW\Save Folder Backups
        )

    def order(path: Path) -> tuple[int, int, str]:
        names = [f"{title} - {suffix}".casefold() for suffix in PATCHER_SUFFIXES]
        key = path.name.casefold()
        if key in names:
            return (0, names.index(key), key)
        return (1, 0, key)

    return sorted(found, key=order)


def game_exe_name(save_folder: Path) -> str:
    """The exe that saves into ``save_folder``: the games name it after themselves."""
    return f"{save_folder.name}.exe"


# ---------------------------------------------------------------------------
# What is copied
# ---------------------------------------------------------------------------


# A symbolic link or junction, which the copy never follows: the patcher's one link test (vv_recycle.is_link, as
# vv_long_paths.is_link), at any length.  Any name-surrogate reparse point is a link; other reparse points --
# OneDrive's cloud files and folders -- are ordinary content and are copied.  Named here too so a test can stand
# in for it (the copy looks it up when it runs).
_is_link = lp.is_link


def files_to_back_up(save_folder: Path) -> list[Path]:
    """Every file under ``save_folder`` except those in its Backups folder.

    Paths are returned relative to the save folder, sorted. A linked folder
    (junction or symbolic link) inside the save folder is not entered, so a
    link can never pull an unrelated tree -- or the save folder itself -- into
    the copy.
    """
    # Any length (vv_long_paths): a file of an older build's Copies Made Before Repairs, or of a backup,
    # can run past 259 characters; a folder that cannot be listed fails the whole listing, never skipped.
    root = Path(save_folder)
    if not lp.is_dir(root):
        raise FileNotFoundError(f"{root} is not there")
    backups = root / BACKUPS_FOLDER
    return [p.relative_to(root) for p in lp.walk(root, skip=lambda d: d.parent == root and
                                                  d.name.casefold() == backups.name.casefold(),
                                                  link=_is_link)]


# MOVED LOGS (the owner: "Back them up first").  A player may move a save's logs to another drive and leave a
# junction or symbolic link in their place.  Last Names, Rename Tribe and Repair Saves & Logs edit the logs where
# they are, through such a link (a log folder itself is followed, scripts/vvfp_consistency_check.py log_roots; a
# link inside one never is), so the backup each of them takes first copies those logs too: as real files in the
# backup, at the place they would have if the folder had not been moved.  These are the folders whose files they
# edit in place: the checker's log_roots (the older layout's two Logs folders, then each save's own Logs), and the
# Family Trees folder, whose saved trees Last Names and Rename Tribe rewrite.  Every other link is still never
# followed (files_to_back_up).
LOG_ROOTS = (
    Path(layout.LOGS),
    Path("VVFP Logs"),
    *(Path(layout.save_root(slot)) / layout.SAVE_LOGS for slot in layout.SLOTS),
    Path(layout.TREES),
)


def _real(path: Path) -> Path:
    """``path`` with every link on its way followed and its ".." parts taken out, compared as Windows compares
    paths (without case), at any length."""
    return Path(os.path.normcase(lp.plain(os.path.realpath(lp.extended(path)))))


def _linked_on_the_way(save_folder: Path, relative: Path) -> bool:
    """Is a folder on the way from ``save_folder`` to ``relative`` in it, or ``relative`` itself, a link?"""
    place = Path(save_folder)
    for part in relative.parts:
        place = place / part
        if _is_link(place):
            return True
    return False


def _under(relative: Path, folders: list[Path]) -> Path | None:
    """The folder of ``folders`` (relative to the save folder) that ``relative`` is in, compared without case."""
    parts = [part.casefold() for part in relative.parts]
    for folder in folders:
        top = [part.casefold() for part in folder.parts]
        if parts[:len(top)] == top and len(parts) > len(top):
            return folder
    return None


def moved_log_folders(save_folder: Path) -> list[Path]:
    """Each log folder (LOG_ROOTS, relative to the save folder) the player moved: it, or a folder on the way to it
    inside the save folder, is a link (_is_link) to a folder that is there.  Never one that stands for the save
    folder, a folder holding it or a folder inside it: a walk from there would copy the save folder (its Backups
    too) into its own backup, or files the backup already holds at their own place.  Nor one that stands for the
    Backups folder as it really is (moved to another drive behind a link too), a folder in it or a folder holding
    it (Codex review on #1051): a backup never copies a backup, and a restore never writes into one."""
    root = Path(save_folder)
    try:
        home = _real(root)
        backups = _real(root / BACKUPS_FOLDER)
    except (OSError, ValueError):
        return []
    out: list[Path] = []
    for relative in LOG_ROOTS:
        if not _linked_on_the_way(root, relative) or not lp.is_dir(root / relative):
            continue
        try:
            real = _real(root / relative)
        except (OSError, ValueError):
            continue
        if home.is_relative_to(real) or real.is_relative_to(home):
            continue
        if backups.is_relative_to(real) or real.is_relative_to(backups):
            continue
        out.append(relative)
    return out


def _into_backups(save_folder: Path, relative: Path) -> bool:
    """Is ``relative``'s real place (every link on its way followed) in the save folder's Backups folder as it
    really is -- moved to another drive behind a link too?  (False when either cannot be resolved: each caller
    resolves the place itself too, and refuses one that cannot be.)"""
    try:
        return _real(Path(save_folder) / relative).is_relative_to(_real(Path(save_folder) / BACKUPS_FOLDER))
    except (OSError, ValueError):
        return False


def _moved_key(real_top: Path, top: Path, relative: Path) -> Path:
    """The real place of ``relative``, a file in the moved log folder ``top`` whose real place is ``real_top``: no
    link below ``top`` is followed (lp.walk), so it is ``real_top`` and the rest of the path."""
    return real_top / os.path.normcase(str(Path(*relative.parts[len(top.parts):])))


def moved_log_files(save_folder: Path, folders: list[Path] | None = None) -> list[Path]:
    """Every file in the moved log folders (moved_log_folders, or ``folders``), relative to the save folder at the
    place it has through the link.  Never through a link inside one (lp.walk), and each real file once, at the
    first place that reaches it (two log folders moved to one place): it is copied once, and restored once."""
    root = Path(save_folder)
    seen: set[Path] = set()
    out: list[Path] = []
    for top in moved_log_folders(root) if folders is None else folders:
        real_top = _real(root / top)
        for path in lp.walk(root / top, link=_is_link):
            relative = path.relative_to(root)
            key = _moved_key(real_top, top, relative)
            if key not in seen:
                seen.add(key)
                out.append(relative)
    return out


# ---------------------------------------------------------------------------
# The copy
# ---------------------------------------------------------------------------


@dataclass
class CopiedFile:
    relative: Path
    size: int
    sha256: str
    times: tuple[int, int] | None = None     # the original's (access, modification) in ns, kept on the copy


@dataclass
class BackupResult:
    save_folder: Path
    backup_folder: Path
    files: list[CopiedFile] = field(default_factory=list)
    paused: int = 0          # how many game processes were paused for the copy
    resume_problems: list[str] = field(default_factory=list)
    paused_slots: list[str] = field(default_factory=list)   # slot saves whose copy was set to Paused
    paused_from: dict[Path, int] = field(default_factory=dict)   # ... and the speed each one had
    # ... and each one's bytes as they were (the original's), so a failed restore puts them back
    # exactly: pausing changes the clock and its timers too, which no speed write could undo.
    unpaused_bytes: dict[Path, bytes] = field(default_factory=dict)
    # Slot saves whose copy could not be paused exactly as the game pauses (kept as they were).
    not_paused: list[tuple[str, str]] = field(default_factory=list)

    @property
    def file_count(self) -> int:
        return len(self.files)

    @property
    def total_bytes(self) -> int:
        return sum(item.size for item in self.files)


def unchanged_since(backup: BackupResult) -> bool:
    """Whether the save folder is still exactly as `backup` copied it: the same files, each the same size
    and modification time.  A file written again, even with the same bytes, counts as changed, so a
    backup is only ever found unneeded when nothing at all was written after it."""
    folder = Path(backup.save_folder)
    try:
        now = files_to_back_up(folder) + moved_log_files(folder)
    except OSError:
        return False
    copied = {Path(f.relative): f for f in backup.files}
    if set(now) != set(copied):
        return False
    for relative in now:
        f = copied[relative]
        if f.times is None:
            return False
        try:
            st = lp.stat(folder / relative)
        except OSError:
            return False
        if st.st_size != f.size or st.st_mtime_ns != f.times[1]:
            return False
    return True


def backup_folder_name(now: datetime) -> str:
    """An OLDER build's name for a backup made at `now` ("Backup <date>"); new backups are named
    short_backup_name's way."""
    return f"{BACKUP_PREFIX}{now.strftime('%Y-%m-%d %H-%M-%S')}"


IN_PROGRESS = " (in progress)"

# SHORT NAMES (the owner, 2026-11-20: "fix ALL path too long errors"; Explorer copies nothing of 260
# characters or more).  A new backup is "Backups\<yyyy-mm-dd hhmm>" (" 2", " 3" ... when that minute is
# taken): every file in it is only 24 characters (at most 26) deeper than in the save folder.  Its date
# and time to the second, its order and its label ("(before restore)" ...) are one line of "Backups
# Index.txt" in the Backups folder, which list_backups reads, so the list and its labels look exactly as
# before.  A folder of an older build ("Backup <date>[ (n)][ (before ...)]") is read by its name, forever,
# and never renamed.  A folder with no line (a copy that stopped part-way) is never offered.
BACKUPS_INDEX = "Backups Index.txt"
_INDEX_HEAD = "# Each backup in this folder: its folder, what it is, when it was made, its order that second, its label.\r\n"
KIND_BACKUP = "backup"
KIND_REPLACED = "replaced"           # Copy Player Slot's "Replaced by copy" folder (src/vv_copy_slot.py)


def short_backup_name(now: datetime, attempt: int = 1) -> str:
    base = now.strftime("%Y-%m-%d %H%M")
    return base if attempt == 1 else f"{base} {attempt}"


def backups_index(backups: Path) -> dict[str, tuple[str, datetime, int, str]]:
    """Folder name (casefolded) -> (kind, when, order, label) for every line of the Backups folder's index
    (a name given twice: the later line)."""
    out: dict[str, tuple[str, datetime, int, str]] = {}
    try:
        text = lp.read_bytes(Path(backups) / BACKUPS_INDEX).decode("utf-8", "replace")
    except OSError:
        return out
    for line in text.splitlines():
        parts = line.split("\t")
        if line.startswith("#") or len(parts) < 5:
            continue
        try:
            when = datetime.strptime(parts[2], "%Y-%m-%d %H-%M-%S")
            order = int(parts[3])
        except ValueError:
            continue
        out[parts[0].casefold()] = (parts[1], when, order, parts[4])
    return out


def note_in_backups_index(backups: Path, name: str, kind: str, when: datetime, order: int, label: str,
                          moved: list[Path] | tuple[Path, ...] = ()) -> None:
    """One line of the Backups folder's index (made with its heading the first time).  ``moved``: the log folders
    the backup copied through a link (moved_log_folders), named in one more field after the label, only when there
    are any; an older build reads the first five fields and passes it by."""
    index = lp.extended(Path(backups) / BACKUPS_INDEX)
    head = b"" if index.exists() else _INDEX_HEAD.encode("utf-8")
    fields = [name, kind, when.strftime("%Y-%m-%d %H-%M-%S"), str(order),
              label.replace("\t", " ").replace("\r", " ").replace("\n", " ")]
    if moved:
        fields.append(_MOVED_FIELD + "|".join(str(folder) for folder in moved))
    line = "\t".join(fields) + "\r\n"
    with open(index, "ab") as handle:
        handle.write(head + line.encode("utf-8"))


_MOVED_FIELD = "moved logs: "


def recorded_moved_folders(backup: Path) -> list[Path]:
    """The log folders a backup copied through a link when it was made, as its line in the Backups index names
    them (note_in_backups_index).  Only names of LOG_ROOTS are taken, so a damaged or hand-edited line names
    nothing else."""
    backup = Path(backup)
    try:
        text = lp.read_bytes(backup.parent / BACKUPS_INDEX).decode("utf-8", "replace")
    except OSError:
        return []
    field = ""
    for line in text.splitlines():
        parts = line.split("\t")
        if not line.startswith("#") and len(parts) >= 5 and parts[0].casefold() == backup.name.casefold():
            field = parts[5] if len(parts) > 5 else ""      # the later line, as backups_index reads it
    if not field.startswith(_MOVED_FIELD):
        return []
    named = {name.casefold() for name in field[len(_MOVED_FIELD):].split("|")}
    return [folder for folder in LOG_ROOTS if str(folder).casefold() in named]


def _forget_in_backups_index(backups: Path, name: str) -> None:
    """A deleted backup's lines taken out of the Backups index (through a temporary file moved into place;
    the index removed when no line is left).  An index that cannot be rewritten keeps the line: the folder
    is gone, so nothing is listed for it."""
    index = lp.extended(Path(backups) / BACKUPS_INDEX)
    try:
        lines = index.read_bytes().decode("utf-8", "replace").splitlines()
    except OSError:
        return
    kept = [ln for ln in lines if ln.startswith("#") or ln.split("\t", 1)[0].casefold() != name.casefold()]
    try:
        if not any(not ln.startswith("#") for ln in kept):
            index.unlink()
            return
        temporary = index.with_name(index.name + f".{uuid.uuid4().hex[:12]}.tmp")
        temporary.write_bytes(("\r\n".join(kept) + "\r\n").encode("utf-8"))
        os.replace(temporary, index)
    except OSError:
        pass


def new_short_folder(backups: Path, when: datetime, minute_name=short_backup_name) -> tuple[Path, int]:
    """A new, empty folder in Backups named for `when`'s minute (" 2", " 3" ... when taken, or named in the
    index): mkdir without exist_ok is the claim, so nothing there is ever written into.  (folder, order)."""
    lp.makedirs(backups)
    known = backups_index(backups)
    for attempt in range(1, 1000):
        name = minute_name(when, attempt)
        candidate = Path(backups) / name
        if name.casefold() in known or os.path.lexists(lp.extended(candidate)):
            continue
        try:
            lp.extended(candidate).mkdir()
        except FileExistsError:
            continue
        return candidate, attempt
    raise BackupError(f"Too many backups made at {when:%Y-%m-%d %H:%M} in {backups}.")


def _new_backup_folder(save_folder: Path, now: datetime, suffix: str = "") -> Path:
    """Create and return a new, empty backup folder (short_backup_name).  It is a backup only once
    _finish_backup writes its line in the Backups index, after every file was verified -- so a copy that
    fails or is interrupted can never look like a usable backup."""
    return new_short_folder(Path(save_folder) / BACKUPS_FOLDER, now)[0]


def _finish_backup(staging: Path, now: datetime, suffix: str, moved: list[Path] | tuple[Path, ...] = ()) -> Path:
    """A verified backup becomes one: its line in the Backups index (its order: the number its name ends
    in, 1 when none; the log folders it copied through a link, ``moved``)."""
    # Only the " N" short_backup_name adds after the date and time: the bare "YYYY-MM-DD HHMM" is order 1,
    # never its HHMM (Codex review on #769: "2026-11-22 1305" was read as order 1305).
    found = re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{4} (\d+)", staging.name)
    label = suffix.strip()
    if label and not label.startswith("("):
        label = f"({label})"
    note_in_backups_index(staging.parent, staging.name, KIND_BACKUP, now, int(found.group(1)) if found else 1, label,
                          moved)
    return staging


def _set_aside(staging: Path, label: str) -> Path:
    """Rename a failed backup "... INCOMPLETE", "... INCOMPLETE (2)" ...

    If no rename succeeds it keeps its name with no line in the Backups index, so it is not offered
    as a backup either.
    """
    base = staging.name.removesuffix(IN_PROGRESS) + label
    for attempt in range(1, 100):
        target = staging.with_name(base if attempt == 1 else f"{base} ({attempt})")
        if target.exists():
            continue
        try:
            staging.rename(target)
        except OSError:
            continue
        return target
    return staging


def _hash_file(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with lp.extended(path).open("rb") as handle:
        while True:
            chunk = handle.read(HASH_CHUNK)
            if not chunk:
                break
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def _copy_one(source: Path, destination: Path) -> CopiedFile:
    """Copy one file, never over an existing one, and verify it by size and hash."""
    lp.makedirs(destination.parent)
    digest = hashlib.sha256()
    size = 0
    original = lp.stat(source)
    with lp.extended(source).open("rb") as reader, lp.extended(destination).open("xb") as writer:
        while True:
            chunk = reader.read(HASH_CHUNK)
            if not chunk:
                break
            size += len(chunk)
            digest.update(chunk)
            writer.write(chunk)
    expected = digest.hexdigest()
    copied_size, copied_hash = _hash_file(destination)
    if copied_size != size or copied_hash != expected:
        raise BackupError(
            f"The copy of {source.name} does not match the original "
            f"({copied_size} of {size} bytes)."
        )
    # The original must still be what was read: a file that changed while it
    # was being copied would leave a backup of neither version.
    source_size, source_hash = _hash_file(source)
    if source_size != size or source_hash != expected:
        raise BackupError(f"{source.name} changed while it was being copied.")
    times = (original.st_atime_ns, original.st_mtime_ns)
    _keep_times(destination, times)
    return CopiedFile(Path(), size, expected, times)


def _keep_times(path: Path, times: tuple[int, int]) -> None:
    """Give `path` the access and modification time of the file it is a copy of.  The companions
    believe a queued purchase only when the slot's save was last written AFTER it (the save then
    holds its charge): a copy or a restore that stamped "now" on an older save would make that save
    look newer than a purchase it never paid for, and the purchase would be delivered free.

    So the time is part of the copy (review of #585): if it cannot be set -- or does not read back
    within the 2 seconds the coarsest Windows file system (FAT) keeps -- BackupError, and the backup
    or the restore fails safely as any other bad copy does, instead of passing with the copy time."""
    try:
        os.utime(lp.extended(path), ns=times)
        kept = lp.stat(path).st_mtime_ns
    except OSError as exc:
        raise BackupError(f"The time of {path.name} could not be kept ({exc}).") from exc
    if abs(kept - times[1]) > 2_000_000_000:
        raise BackupError(f"The time of {path.name} could not be kept (it reads back as another time).")


LONG_PATHS = "Long Paths (Fun Patcher)"
LONG_PATHS_INDEX = "Long Paths Index.txt"


def _long_path_name(number: int, name: str) -> str:
    """A long file's short name in a backup's Long Paths folder: "<n> <its name, at most 40 letters>"."""
    short = re.sub(r"^Virtual Villagers(?: [1-5]| -) ", "", name)
    return f"{number} {short[:40].rstrip(' .')}"


def backup_contents(backup: Path) -> dict[Path, Path]:
    """Every file a backup holds: its place in the save folder -> where it is in the backup (a file kept
    under a short name in the backup's Long Paths folder, at its own place)."""
    root = Path(backup)
    out = {p: root / p for p in files_to_back_up(root) if not (p.parts and p.parts[0] == LONG_PATHS)}
    out.update(long_places(root))
    return out


def long_places(backup: Path) -> dict[Path, Path]:
    """Only the files a backup keeps under a short name in its Long Paths folder (its index read, the backup
    never listed): their place in the save folder -> where they are.  Every other file is at its own place.

    A line is used only when both its halves are ones copy_save_folder writes: the stored name one plain name
    in the Long Paths folder (_stored_name), and the place one inside the save folder and outside the
    patcher's own folders (_own_place).  Any other line -- a damaged or hand-edited index -- is passed by like
    a line with no tab, so a restore never writes anywhere it names."""
    root = Path(backup)
    out: dict[Path, Path] = {}
    try:
        text = lp.read_bytes(root / LONG_PATHS / LONG_PATHS_INDEX).decode("utf-8", "replace")
    except FileNotFoundError:
        return out
    for line in text.splitlines():
        stored, tab, relative = line.partition("\t")
        place = _own_place(relative)
        if not tab or place is None or not _stored_name(stored):
            continue
        at = root / LONG_PATHS / stored
        if lp.is_file(at) and not _is_link(at):
            out[place] = at
    return out


# The patcher's own folders at the top of a save folder.  No long file's place is ever in one: files_to_back_up
# never lists the Backups folder, and only a backup has a Long Paths folder.
_OWN_FOLDERS = frozenset(name.casefold() for name in (BACKUPS_FOLDER, LONG_PATHS))


def _own_place(place: str) -> Path | None:
    """A long file's place in the save folder as a Long Paths index line names it, or None when it is not one
    a restore may write: empty; absolute, rooted, on a drive or a network share ("C:\\...", "\\...",
    "\\\\server\\share\\..."); with a ":" (a drive, or another stream of a file) or a NUL; with an empty, "."
    or ".." part, or a part ending in a dot or a space (Windows drops those, so "Backups." is Backups); or
    in the Backups or Long Paths folder, compared without case as Windows compares names."""
    if not place or "\0" in place or ":" in place or place[0] in "\\/":
        return None
    windows = PureWindowsPath(place)
    if windows.drive or windows.root or windows.anchor:
        return None
    parts = re.split(r"[\\/]", place)
    if any(part in ("", ".", "..") or part != part.rstrip(" .") for part in parts):
        return None
    if parts[0].casefold() in _OWN_FOLDERS:
        return None
    return Path(*parts)


def _stored_name(stored: str) -> bool:
    """Is ``stored`` a name copy_save_folder gives a file in the Long Paths folder: one name in that folder,
    never a path, a drive ("D:name") or another stream of a file ("name:stream")?"""
    return bool(stored) and stored not in (".", "..") and not any(c in stored for c in "\\/:\0")


def _inside(save_folder: Path, target: Path) -> bool:
    """Does ``target`` -- its ".." parts taken out and any link or junction on its way followed -- stay inside
    ``save_folder``, and outside its Backups folder?  Compared as Windows compares paths (without case)."""
    def resolved(path: Path) -> Path:
        return Path(os.path.normcase(lp.plain(os.path.realpath(lp.extended(path)))))    # any length
    try:
        folder = resolved(save_folder)
        place = resolved(target)
    except (OSError, ValueError):
        return False
    backups = folder / os.path.normcase(BACKUPS_FOLDER)
    return place != folder and place.is_relative_to(folder) and not place.is_relative_to(backups)


def copy_save_folder(
    save_folder: Path, now: datetime | None = None, suffix: str = "", also: list[Path] | tuple[Path, ...] = ()
) -> BackupResult:
    """Copy the save folder into a new Backups\\Backup <date> folder inside it.

    ``also``: files behind a link a restore is about to write through (RestorePlan.behind_links), copied at their
    place in the save folder too, so the "(before restore)" backup holds what the restore writes over.

    On any failure the partial backup is renamed "... INCOMPLETE" (never
    deleted, and never left looking like a good backup) and BackupError is
    raised.
    """
    if not save_folder.is_dir():
        raise BackupError(f"The save folder does not exist: {save_folder}")
    # The logs the player moved to another drive too (moved_log_folders), at their place in the save folder.
    moved = moved_log_folders(save_folder)
    relatives = files_to_back_up(save_folder) + moved_log_files(save_folder, moved)
    known = set(relatives)
    relatives += [p for p in also if p not in known]
    if not relatives:
        raise BackupError(f"There is nothing to back up in {save_folder}.")
    when = now or datetime.now()
    staging = _new_backup_folder(save_folder, when, suffix)
    result = BackupResult(save_folder, staging)
    try:
        long_names: list[tuple[str, Path]] = []
        stored_at: dict[Path, Path] = {}     # each file's place in the backup (backup_contents)
        for relative in relatives:
            target = staging / relative
            if lp.too_long(target):
                # A file whose place in the backup would run past 259 characters (an older build's long copy
                # deep in Copies Made Before Repairs): kept under a short name in the backup's Long Paths
                # folder, its place named in that folder's index, and restored to its own place.
                stored = _long_path_name(len(long_names) + 1, relative.name)
                long_names.append((stored, relative))
                target = staging / LONG_PATHS / stored
            copied = _copy_one(save_folder / relative, target)
            copied.relative = relative
            stored_at[relative] = target
            result.files.append(copied)
        if long_names:
            (lp.extended(staging / LONG_PATHS / LONG_PATHS_INDEX)).write_bytes(
                "".join(f"{stored}\t{relative}\r\n" for stored, relative in long_names).encode("utf-8"))
        game = game_number(save_folder)
        if game is not None:
            for copied in result.files:
                # The copy where it is: a slot save of a save folder deep enough is in the Long Paths folder
                # too (Codex review on #769: a 250-character Modded folder's backup was left INCOMPLETE).
                place = lp.readable(stored_at[copied.relative])     # any length: the Long Paths can be long too
                original = place.read_bytes() if is_slot_save(copied.relative) else b""
                try:
                    speed = pause_save_copy(game, place, copied.relative)
                except SpeedRefused as exc:
                    result.not_paused.append((copied.relative.name, str(exc)))
                    continue
                if speed is not None:
                    _relink_second_faction(game, staging, copied.relative, original, result, stored_at)
                    copied.size, copied.sha256 = _hash_file(place)
                    result.paused_slots.append(copied.relative.name)
                    result.paused_from[copied.relative] = speed
                    result.unpaused_bytes[copied.relative] = original
                    if copied.times is not None:
                        _keep_times(place, copied.times)   # the pause rewrote it
        result.backup_folder = _finish_backup(staging, when, suffix, moved)
    except (OSError, BackupError) as exc:
        where = _set_aside(staging, INCOMPLETE)
        reason = exc if isinstance(exc, BackupError) else f"{type(exc).__name__}: {exc}"
        raise BackupError(
            f"The backup could not be completed ({reason}). The partial copy "
            f"was kept as {where} and is NOT a usable backup."
        ) from exc
    return result


# ---------------------------------------------------------------------------
# Pausing the game
# ---------------------------------------------------------------------------


class ProcessController(Protocol):
    def find(self, exe_name: str) -> list[int]: ...
    def suspend(self, pid: int, exe_name: str) -> object: ...
    def resume(self, handle: object) -> None: ...


class WindowsProcesses:
    """Find, suspend and resume game processes with the Windows API."""

    PROCESS_SUSPEND_RESUME = 0x0800
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    TH32CS_SNAPPROCESS = 0x00000002
    ERROR_NO_MORE_FILES = 18

    def __init__(self) -> None:
        from ctypes import wintypes

        self._wintypes = wintypes
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._ntdll = ctypes.WinDLL("ntdll")
        k = self._kernel32
        k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.OpenProcess.restype = wintypes.HANDLE
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.CloseHandle.restype = wintypes.BOOL
        k.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        ]
        k.QueryFullProcessImageNameW.restype = wintypes.BOOL
        for name in ("NtSuspendProcess", "NtResumeProcess"):
            function = getattr(self._ntdll, name)
            function.argtypes = [wintypes.HANDLE]
            function.restype = ctypes.c_long

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        self._entry_type = PROCESSENTRY32W
        k.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        k.Process32FirstW.restype = wintypes.BOOL
        k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        k.Process32NextW.restype = wintypes.BOOL

    def find(self, exe_name: str) -> list[int]:
        k = self._kernel32
        snapshot = k.CreateToolhelp32Snapshot(self.TH32CS_SNAPPROCESS, 0)
        if not snapshot or snapshot == self._wintypes.HANDLE(-1).value:
            raise BackupError(
                "Could not list the running programs to check whether the game is "
                f"running (error {ctypes.get_last_error()})."
            )
        pids: list[int] = []
        try:
            entry = self._entry_type()
            entry.dwSize = ctypes.sizeof(entry)
            more = k.Process32FirstW(snapshot, ctypes.byref(entry))
            while more:
                if entry.szExeFile.casefold() == exe_name.casefold():
                    pids.append(int(entry.th32ProcessID))
                more = k.Process32NextW(snapshot, ctypes.byref(entry))
            # FALSE means either "no more processes" or a failure; only the
            # first is a complete list.
            error = ctypes.get_last_error()
            if error != self.ERROR_NO_MORE_FILES:
                raise BackupError(
                    "Could not read the whole list of running programs to check "
                    f"whether the game is running (error {error})."
                )
        finally:
            k.CloseHandle(snapshot)
        return pids

    def suspend(self, pid: int, exe_name: str) -> object:
        k = self._kernel32
        handle = k.OpenProcess(
            self.PROCESS_SUSPEND_RESUME | self.PROCESS_QUERY_LIMITED_INFORMATION,
            False,
            pid,
        )
        if not handle:
            error = ctypes.get_last_error()
            reason = "access was denied" if error == 5 else f"Windows error {error}"
            raise PauseRefused(
                f"{exe_name} (process {pid}) is running but could not be paused: "
                f"{reason}."
            )
        try:
            # The process list was taken a moment ago; make sure this id still
            # belongs to the game before pausing it.
            buffer = ctypes.create_unicode_buffer(32768)
            length = self._wintypes.DWORD(len(buffer))
            if not k.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(length)):
                raise PauseRefused(
                    f"{exe_name} (process {pid}) could not be checked before pausing "
                    f"(Windows error {ctypes.get_last_error()})."
                )
            if Path(buffer.value).name.casefold() != exe_name.casefold():
                raise PauseRefused(
                    f"Process {pid} is no longer {exe_name}; try the backup again."
                )
            status = self._ntdll.NtSuspendProcess(handle)
            if status != 0:
                raise PauseRefused(
                    f"{exe_name} (process {pid}) is running but could not be paused "
                    f"(status 0x{status & 0xFFFFFFFF:08X})."
                )
        except BaseException:
            k.CloseHandle(handle)
            raise
        return handle

    def resume(self, handle: object) -> None:
        try:
            status = self._ntdll.NtResumeProcess(handle)
            if status != 0:
                raise BackupError(
                    f"The game could not be resumed (status 0x{status & 0xFFFFFFFF:08X}). "
                    "Close it from Task Manager if it stays frozen."
                )
        finally:
            self._kernel32.CloseHandle(handle)


@dataclass
class Pause:
    count: int = 0                                   # processes paused
    problems: list[str] = field(default_factory=list)  # resumes that failed


@contextmanager
def paused_game(
    exe_name: str, processes: ProcessController
) -> Iterator[Pause]:
    """Suspend every running process of ``exe_name``; always resume them.

    If any process cannot be paused, the ones already paused are resumed and
    PauseRefused is raised before the caller copies anything. Every paused
    process is resumed even if another's resume fails; a failed resume is
    recorded in ``Pause.problems`` (or noted on the error already on its way
    out), so a backup that succeeded is still reported as made.
    """
    pause = Pause()
    paused: list[object] = []
    failure: BaseException | None = None
    try:
        for pid in processes.find(exe_name):
            paused.append(processes.suspend(pid, exe_name))
        pause.count = len(paused)
        yield pause
    except BaseException as exc:
        failure = exc
        raise
    finally:
        errors: list[str] = []
        for handle in reversed(paused):
            try:
                processes.resume(handle)
            except Exception as exc:  # resume the rest before reporting
                errors.append(str(exc))
        if errors:
            if failure is not None:
                failure.add_note("The game could not be resumed: " + "; ".join(errors))
            else:
                pause.problems.extend(errors)


def back_up_save_folder(
    save_folder: Path,
    processes: ProcessController | None = None,
    now: datetime | None = None,
) -> BackupResult:
    """Pause the game that uses ``save_folder`` (if running), copy, resume."""
    controller = processes if processes is not None else WindowsProcesses()
    with paused_game(game_exe_name(save_folder), controller) as pause:
        result = copy_save_folder(save_folder, now)
    result.paused = pause.count
    result.resume_problems = list(pause.problems)
    return result


def running_game_count(save_folder: Path, processes: ProcessController | None = None) -> int:
    """How many processes of the game that saves here are running (0 if none or unknown)."""
    try:
        controller = processes if processes is not None else WindowsProcesses()
        return len(controller.find(game_exe_name(save_folder)))
    except (OSError, BackupError, AttributeError):
        return 0


def describe_size(size: int) -> str:
    if size < 1024:
        return f"{size} bytes"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


# ---------------------------------------------------------------------------
# Restore
# ---------------------------------------------------------------------------
#
# The owner: "Is there a backup and restore feature for vv saves? The player
# should be able to choose from a list." A backup is restored only while the
# game is closed (a running game writes its village over the restored save
# when it quits), and only after the current state has itself been backed up
# as "Backup <date> (before restore)", so every restore can be undone. A
# backup is never modified by a restore; only Delete Backup removes one.

BEFORE_RESTORE = "(before restore)"
# Rename Tribe (src/vv_tribe_rename.py) backs the folder up first under this
# label; such a backup is listed and restored like any other.
BEFORE_RENAME = "(before rename)"
# Repair Saves & Logs (src/vv_log_tools.py) backs the folder up first under this label.
BEFORE_REARM = "(before repair re-arm)"
# Copy Player Slot (src/vv_copy_slot.py) backs the folder up first under this label.
BEFORE_COPY = "(before copy)"
# Move Player Slot (src/vv_move_slot.py, in the Copy Player Slot window) backs the folder up first under this label.
BEFORE_MOVE = "(before move)"
INCOMPLETE = " INCOMPLETE"
# Every tool that backs the folder up first names its backup "Backup <date>[ (n)] (before <what it did>)"
# (copy_save_folder's suffix): Last Names "(before last names)", Number Duplicate Names "(before numbering
# names)", the Elder Totems tools, Graves, Lost Titles... ANY such label is a usable backup, listed and
# restored like the others (tests/test_save_backup_labels.py collects every label the source uses).  Before
# that, only the four labels named here were recognised, and every other tool's backup was never offered.
# Restore A New Home Parents once passed its label without the brackets ("Backup <date> before parents
# restore"); such a backup is recognised too.  A failed copy -- "... INCOMPLETE", "... (in progress)" -- never is.
_BACKUP_NAME = re.compile(
    r"^Backup (\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2})(?: \((\d+)\))?(?: (\(before [^()]+\)|before [^()]+))?$")
_FAILED_BACKUP = re.compile(r"(?: INCOMPLETE(?: \(\d+\))?| \(in progress\))$")
_TEMP_GLOB = "*.vvfp-restore-*.tmp"

# The game's save file: a small file header, then the save buffer (measured
# per game; see native/save_reset_export/save_reset_export.c and
# native/shared/village_identity.c, which read the same names the same way).
_SAVE_HEADER = {1: 12, 2: 12, 3: 12, 4: 24, 5: 24}
_SAVE_LENGTH_AT = {1: 8, 2: 8, 3: 8, 4: 16, 5: 16}
_SAVE_BUFFERS = {
    1: (0x0ABDC,),
    2: (0x30370,),
    3: (0x12F1C, 0x1A4B4),   # stock, 256 Villagers (Experimental)
    4: (0x1710C, 0x1DCB4),
    5: (0x17D78, 0x1F168),
}
_NAME_OFFSET = {1: 0x8, 2: 0x8, 3: 0x12ECC, 4: 0x170B8, 5: 0x17D14}
_NAME_MAX = 64

# Patcher files that name their slot as "<stem>_<slot>.dat" (the names used
# before the data files moved into "Virtual Villagers Fun Patcher Data").
_LEGACY_SLOT_FILE = re.compile(
    r"^(?:vv1_masks|vv1_doublers|vv1_parents|vv2_masks|vvfp_masks)_([1-5])\.dat$", re.I
)
# Every patcher data file and per-save log names its slot as
# "<stem> - Save <slot>.dat|.txt", with the companions' ".tmp" and
# ".unreadable-..." variants. Only files inside the patcher's own folders (and
# the one statistics log that used to sit beside the saves) are attributed.
_SAVE_N = re.compile(r" - Save ([1-5])\.(?:dat|txt)(?:\.tmp|\.unreadable-[^\\/]*)?$", re.I)
_PATCHER_FOLDERS = (
    "virtual villagers fun patcher logs",
    "virtual villagers fun patcher data",
    # "Family Trees\Reports": "Logs\Genealogy" in older builds (src/vv_save_layout.py), restored by
    # slot under either name alike.
    "virtual villagers fun patcher family trees",
    "vvfp logs",
    # Everything of one save in one folder, "Virtual Villagers Fun Patcher\Save <S>\" (its Logs and its
    # Data, src/vv_save_layout.py): every file in it is that slot's.
    "virtual villagers fun patcher",
)
_SAVES_FOLDER = "virtual villagers fun patcher"
_LOG_FOLDERS = ("virtual villagers fun patcher logs", "vvfp logs")
# Village-headed logs (births, deaths, unaccounted, population pages) are
# numbered by roll-over, not by slot; their header names the slot instead.
_HEADER_SAVE_N = re.compile(r"^Village: .*\(Save ([1-5])\)\s*$")
# The game engine's own diagnostic log, which is not part of any save.
ENGINE_LOG = "ldwLog.txt"


class RestoreRefused(BackupError):
    """A restore that was not started, with the reason; nothing was changed."""


@dataclass
class BackupInfo:
    path: Path
    when: datetime
    before_restore: bool
    file_count: int
    size: int
    villages: dict[int, str]     # slot -> village name ("" when unreadable)
    before_rename: bool = False
    before_rearm: bool = False
    before_copy: bool = False
    suffix: str = ""             # the backup's own label, "(before <what>)"; "" for a plain backup

    @property
    def label(self) -> str:
        text = self.when.strftime("%Y-%m-%d %H:%M:%S")
        if self.suffix:
            return f"{text} {self.suffix}"
        if self.before_restore:
            text += " " + BEFORE_RESTORE
        if self.before_rename:
            text += " " + BEFORE_RENAME
        if self.before_rearm:
            text += " " + BEFORE_REARM
        if self.before_copy:
            text += " " + BEFORE_COPY
        return text


def game_number(save_folder: Path) -> int | None:
    """1-5 for a save folder named after one of the five games, else None."""
    titles = {
        "Virtual Villagers - A New Home": 1,
        "Virtual Villagers - The Lost Children": 2,
        "Virtual Villagers - The Secret City": 3,
        "Virtual Villagers - The Tree of Life": 4,
        "Virtual Villagers - New Believers": 5,
    }
    name = save_folder.name.casefold()
    for title, number in titles.items():
        if name.startswith(f"{title} - Modded".casefold()):
            return number
    return None


def _save_number(name: str) -> int | None:
    """The number in "<base><number>.ldw", or None for anything else."""
    match = re.fullmatch(r"(.*\D)(\d+)\.ldw", name, re.I)
    return int(match.group(2)) if match else None


def read_village_name(game: int, path: Path) -> str | None:
    """The village name in a slot's save file, or None if it is not a valid save.

    Read-only. The file must open with "ldwg", hold the game's buffer length
    in its length field and be exactly header + buffer long, as the patcher's
    companions require before they trust a name.
    """
    try:
        data = path.read_bytes()
    except OSError:
        return None
    header = _SAVE_HEADER[game]
    if len(data) < header or data[:4] != b"ldwg":
        return None
    length = int.from_bytes(data[_SAVE_LENGTH_AT[game]:_SAVE_LENGTH_AT[game] + 4], "little")
    if length not in _SAVE_BUFFERS[game] or len(data) != header + length:
        return None
    raw = data[header + _NAME_OFFSET[game]: header + _NAME_OFFSET[game] + _NAME_MAX]
    name = raw.split(b"\0", 1)[0]
    # Printable ASCII or, since Render Unicode with In-Game Fonts (v1.35.87), any printable Windows-1252
    # character: the companions' own rule (native/shared/village_identity.c is_name_byte).
    from vv_game_text import GAME_TEXT, printable
    text = name.decode(GAME_TEXT)
    if not all(printable(ch) for ch in text):
        return ""
    return text


# GAME SPEED.  Every game keeps its speed in the save buffer, as a dword the game
# reads as 3 (fast), 6 (normal) or 10 (slow), with 999 ADDED while paused (1002,
# 1005, 1009): the in-memory field (A New Home state +0xA318, The Lost Children
# +0x2EB08, The Secret City +0x12F20, The Tree of Life +0x17110, New Believers
# +0x17D7C; docs/hidden-gates-all-five-games.md) less 8 in the buffer.  Read on
# every one of the owner's saves of all five games (315 files, read-only):
# every one held one of those six values there.  The 256 Villagers builds keep
# the stock bytes first, so the field is at the same place.  A paused village
# does not age or catch up while the game is closed, so a backup is set to
# Paused: restoring an old backup must never fast-forward the village through
# the real time since it was saved (the owner, 2026-10-08).
#
# The dword is never written on its own (the owner, 2026-10-24: a Game speed change that wrote only
# it left The Secret City's clock running at the old speed, and the campfire then burned for the old
# speed's length).  Every change replays the game's own pause / unpause / speed-change routine on the
# save -- its clock and every timer the game ties to the clock, at the save's last tick or the
# clock's last change after it (src/vv_save_clock.py).  It always works on a save the game wrote (the
# owner, v1.35.92: "the game speed should always be able to be altered in the save using repair
# saves!!!!!!!! for all 5 games"); only a file that is not the game's save is refused.
_SPEED_IN_BUFFER = {1: 0xA310, 2: 0x2EB00, 3: 0x12F18, 4: 0x17108, 5: 0x17D74}
_SPEEDS = (3, 6, 10)
_PAUSED = 999
# (header, where its length field is) each game's saves have had: older Tree of
# Life saves have the 12-byte header (src/vv_tribe_rename.py).
_SAVE_LAYOUTS = {1: ((12, 8),), 2: ((12, 8),), 3: ((12, 8),), 4: ((24, 16), (12, 8)), 5: ((24, 16),)}


class SpeedRefused(BackupError):
    """The file is not a save of the game whose speed can be changed; nothing was written."""


def _save_header(game: int, data: bytes) -> int | None:
    """The header length of a slot save of this game, or None when the file is not one."""
    if data[:4] != b"ldwg":
        return None
    for header, length_at in _SAVE_LAYOUTS[game]:
        if len(data) < header:
            continue
        length = int.from_bytes(data[length_at:length_at + 4], "little")
        if length in _SAVE_BUFFERS[game] and len(data) == header + length:
            return header
    return None


def save_speed(game: int, data: bytes) -> tuple[int, int] | None:
    """(file offset of the speed, its value) in a slot save, or None when the file is not one
    of this game's saves or the value there is not a speed the game writes."""
    header = _save_header(game, data)
    if header is None:
        return None
    offset = header + _SPEED_IN_BUFFER[game]
    value = int.from_bytes(data[offset:offset + 4], "little")
    if value in _SPEEDS or value - _PAUSED in _SPEEDS:
        return offset, value
    return None


def _speed_edit(game: int, data: bytes, speed: int, paused: bool) -> bytes | None:
    """The save set to ``speed``, paused or not, the way the game itself does it (src/vv_save_clock.py),
    or None when it already is so.  SpeedRefused when the file is not a save the game can load."""
    header = _save_header(game, data)
    if header is None:
        return None
    try:
        return vv_save_clock.edit_speed(game, data, header, speed, paused)
    except vv_save_clock.SpeedEditRefused as exc:
        raise SpeedRefused(f"this is not a save the game can load ({exc}), so it was left as it "
                           f"is") from exc


def pause_save_bytes(game: int, data: bytes) -> bytes | None:
    """The save set to Paused at the speed it had, exactly as the game's pause key leaves it (the
    speed plus 999, the game clock stopped and its timers kept, src/vv_save_clock.py); None when it
    already is so or is not a save this can read.  SpeedRefused when the file is not a save the game
    can load."""
    found = save_speed(game, data)
    if found is None:
        return None
    value = found[1]
    return _speed_edit(game, data, value - _PAUSED if value >= _PAUSED else value, True)


def is_slot_save(relative: Path) -> bool:
    """A slot's own save, "<base><1-5>.ldw", at the top of the save folder (the game's older
    generations "<base>2<n>.ldw" / "<base>4<n>.ldw" and the slot list "<base>0.ldw" are not)."""
    number = _save_number(relative.name)
    return relative.parent == Path() and number is not None and 1 <= number <= 5


def _swap_in(path: Path, data: bytes) -> None:
    """``data`` swapped in through a temporary file of its own: a new, unique name created
    exclusively, so nothing already beside the save is ever written over or moved (Codex, #575)."""
    path = lp.extended(path)                 # any length: the temporary name is longer (vv_long_paths)
    temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.vvfp-pause-tmp")
    try:
        with temporary.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _write_save(path: Path, data: bytes, original: bytes) -> None:
    """Swap ``data`` in and read it back.  If it does not read back as written, the original is
    put back the same way before the error is raised (Codex, #575): a save is never left changed
    and reported unchanged."""
    _swap_in(path, data)
    try:
        ok = path.read_bytes() == data
    except OSError:
        ok = False
    if ok:
        return
    try:
        _swap_in(path, original)
        back = path.read_bytes() == original
    except OSError:
        back = False
    if not back:
        raise BackupError(f"{path.name} did not read back as written, and could not be put back as it "
                          "was: restore it from a backup.")
    raise BackupError(f"{path.name} did not read back as written; it was put back as it was.")


def _backup_holding(path: Path) -> Path | None:
    """The backup folder a file directly in it, or in its Long Paths folder, belongs to; None for any other."""
    folder = path.parent.parent if path.parent.name == LONG_PATHS else path.parent
    return folder if folder.parent.name.casefold() == BACKUPS_FOLDER.casefold() else None


def _faction_beside(path: Path, slot: int) -> Path:
    """The Secret City's faction file of the save at ``path``: beside it, or in a backup at its own place (a
    long one kept in the backup's Long Paths folder, long_places)."""
    relative = vv3_second_faction.faction_file(Path(), slot)
    held = _backup_holding(path)
    if held is not None:
        try:
            return lp.readable(long_places(held).get(relative, held / relative))     # any length
        except OSError:
            return lp.readable(held / relative)
    return path.parent / relative


def _slot_saves_in(contents: dict[Path, Path]) -> list[tuple[Path, Path]]:
    """A backup's slot saves (backup_contents): (its place in the save folder, where it is in the backup)."""
    return sorted(((relative, at) for relative, at in contents.items()
                   if len(relative.parts) == 1 and is_slot_save(relative)),
                  key=lambda item: str(item[0]).casefold())


def _rewrite_slot_save(game: int, path: Path, data: bytes, changed: bytes,
                       recover: Callable[[], object] | None = None, slot: int | None = None) -> None:
    """Swap ``changed`` in for a slot save's ``data``, as one step: The Secret City's second faction carried
    to the new bytes (vv3_second_faction.relink, in the faction file beside the save) and the file's access
    and modified times kept (the companions believe a queued purchase only when the save was written after it,
    see _keep_times).  ``recover`` runs first (a backup's lost faction link found again, while its bytes are
    still the ones the game's copies pause to).  If anything fails, the save's bytes and times and the
    faction file are all put back as they were and BackupError says so (Codex, #750): a file reported as left
    as it is always is."""
    path = lp.readable(path)            # any length: a backup's save in its Long Paths folder can be long too
    found = path.stat()
    times = (found.st_atime_ns, found.st_mtime_ns)
    if slot is None:
        slot = _save_number(path.name)
    number = slot
    faction = (_faction_beside(path, number) if game == vv3_second_faction.GAME and number is not None else None)
    try:
        faction_before = faction.read_bytes() if faction is not None and faction.is_file() else None
    except OSError as exc:
        raise BackupError(f"{path.name}: its second faction file could not be read ({exc}); it was left as "
                          "it is.") from exc
    written = False
    try:
        if recover is not None:
            recover()
        _write_save(path, changed, data)
        written = True
        if faction is not None:
            vv3_second_faction.relink(path.parent, number, data, changed, faction)
        _keep_times(path, times)
    except (OSError, BackupError) as exc:
        problems = []
        if written:
            try:
                _swap_in(path, data)
                if path.read_bytes() != data:
                    problems.append("its bytes")
            except OSError:
                problems.append("its bytes")
        try:
            os.utime(path, ns=times)
        except OSError:
            problems.append("its file time")
        if faction_before is not None:
            try:
                if faction.read_bytes() != faction_before:
                    _swap_in(faction, faction_before)
                if faction.read_bytes() != faction_before:
                    problems.append("its second faction file")
            except OSError:
                problems.append("its second faction file")
        if problems:
            raise BackupError(f"{path.name}: {exc}; {' and '.join(problems)} could not be put back as they "
                              "were: restore it from a backup.") from exc
        raise BackupError(f"{path.name}: {exc}; it was put back exactly as it was.") from exc


def pause_save_file(game: int, path: Path) -> int | None:
    """Set one save file to Paused, through a temporary file and a read-back.  Returns the speed
    it had, or None when it was already paused or is not a save this can read (then it is left
    exactly as it was).  SpeedRefused (and the file left as it is) when it is not a save the game
    can load."""
    data = path.read_bytes()
    try:
        paused = pause_save_bytes(game, data)
    except SpeedRefused as exc:
        raise SpeedRefused(f"{path.name}: {exc}.") from exc
    if paused is None:
        return None
    _write_save(path, paused, data)
    return save_speed(game, data)[1]


# Repair Saves & Logs' Game speed (the owner, 2026-10-08: "options to change the game save speed in
# Repair Logs. Paused, slow, normal, fast"): the values the games' own Options write -- 3 is Fast
# ("2x speed"), 6 Normal, 10 Slow ("1/2 speed") -- and Paused is the speed it had, plus 999.
SPEED_CHOICES = {"paused": "Paused", "slow": "Slow", "normal": "Normal", "fast": "Fast"}
_SPEED_VALUES = {"slow": 10, "normal": 6, "fast": 3}


def speed_words(value: int) -> str:
    """A save's speed as the player knows it: "Normal", or just "Paused" (the owner, 2026-10-08:
    the speed under a pause is not shown, to avoid confusion)."""
    if value >= _PAUSED:
        return SPEED_CHOICES["paused"]
    return {v: SPEED_CHOICES[k] for k, v in _SPEED_VALUES.items()}.get(value, str(value))


def set_speed_choice(game: int, path: Path, choice: str,
                     processes: ProcessController | None = None) -> tuple[int, int] | None:
    """Set one save to Paused, Slow, Normal or Fast, exactly as the game's own pause key, unpause key
    and Options speed buttons leave it -- the speed dword, the game clock and every timer the game
    ties to its clock (src/vv_save_clock.py); the speed it keeps under Paused is the one it had.
    Returns (old value, new value), or None when it already is so.  A file that is not a save of this
    game (SpeedRefused), or whose game is running or cannot be checked (Codex, #576), is refused and
    left exactly as it is; the state of its clock never is (src/vv_save_clock.py).  The file keeps its
    times and The Secret City's second faction, or is put back whole (_rewrite_slot_save)."""
    exe = game_exe_name(path.parent)
    try:
        controller = processes if processes is not None else WindowsProcesses()
        running = bool(controller.find(exe))
    except Exception as exc:  # noqa: BLE001 -- any failure to look is a refusal
        raise BackupError(f"Could not check whether {exe} is running ({exc}); the save was left as it is.")
    if running:
        raise BackupError(f"{exe} is running; quit it from its own menu first. The save was left as it is.")
    data = path.read_bytes()
    found = save_speed(game, data)
    if found is None:
        raise BackupError(f"{path.name} is not a save whose speed can be read; it was left as it is.")
    old = found[1]
    base = old - _PAUSED if old >= _PAUSED else old
    paused = choice == "paused"
    speed = base if paused else _SPEED_VALUES[choice]
    try:
        changed = _speed_edit(game, data, speed, paused)
    except SpeedRefused as exc:
        raise SpeedRefused(f"{path.name}: {exc}.") from exc
    if changed is None:
        return None
    _rewrite_slot_save(game, path, changed=changed, data=data)
    return old, speed + _PAUSED if paused else speed


@dataclass
class BackupSpeedOutcome:
    changed: list[tuple[str, int, int]] = field(default_factory=list)   # (file, old value, new value)
    already: list[str] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)


def set_backup_speed(save_folder: Path, backup: Path, choice: str) -> BackupSpeedOutcome:
    """Repair Saves & Logs' Game speed in a backup (the owner, v1.35.92: "ALLOW THE ABILITY IN REPAIR SAVES
    TO SET THE GAME SPEED IN BACKUPS TOO"): every slot save in one of this folder's backups set to Paused,
    Slow, Normal or Fast exactly as set_speed_choice sets a save.  Only that backup's files change (each
    through a temporary file and a read-back, its file times kept); the live saves never do.  The game
    never reads a backup, so whether it is running does not matter.  A backup that is not one of this
    folder's is refused; a file in it that is not a save of the game is listed and left as it is."""
    game = game_number(save_folder)
    if game is None:
        raise BackupError(f"{save_folder.name} is not a Virtual Villagers save folder.")
    if choice not in SPEED_CHOICES:
        raise ValueError(choice)
    try:
        ours = {info.path.resolve() for info in list_backups(save_folder)}
        chosen = backup.resolve()
    except OSError as exc:
        raise BackupError(f"The backups of {save_folder.name} could not be read ({exc}).") from exc
    if chosen not in ours:
        raise BackupError(f"{backup.name} is not one of the backups in {save_folder / BACKUPS_FOLDER}; "
                          "nothing was changed.")
    outcome = BackupSpeedOutcome()
    try:
        contents = backup_contents(chosen)
    except OSError as exc:
        raise BackupError(f"{backup.name} could not be read ({exc}); nothing was changed.") from exc
    # Each slot save where it is in the backup: a long one in its Long Paths folder (backup_contents).
    for relative, path in _slot_saves_in(contents):
        name = relative.name
        path = lp.readable(path)                # any length: the Long Paths folder can be long too
        try:
            data = path.read_bytes()
            found = save_speed(game, data)
            if found is None:
                outcome.skipped.append((name, "not a save whose speed can be read"))
                continue
            old = found[1]
            base = old - _PAUSED if old >= _PAUSED else old
            paused = choice == "paused"
            speed = base if paused else _SPEED_VALUES[choice]
            changed = _speed_edit(game, data, speed, paused)
            if changed is None:
                outcome.already.append(name)
                continue
            recover = None
            slot = _save_number(name)
            if game == vv3_second_faction.GAME:
                # A backup made before the patcher kept the faction link: found again from the game's copy
                # that pauses to these bytes, before they change and can no longer be matched (Codex, #750).
                faction_relative = vv3_second_faction.faction_file(Path(), slot)
                recover = (lambda name=name, slot=slot, path=path, faction=lp.readable(contents.get(
                    faction_relative, chosen / faction_relative)): vv3_second_faction.recognise(
                    save_folder, slot, name, lambda copy: pause_save_bytes(game, copy), chosen,
                    save_path=path, faction=faction))
            _rewrite_slot_save(game, path, data, changed, recover, slot=slot)
            outcome.changed.append((name, old, speed + _PAUSED if paused else speed))
        except (OSError, BackupError) as exc:
            outcome.skipped.append((name, str(exc)))
    return outcome


def pause_save_copy(game: int, path: Path, relative: Path) -> int | None:
    """A backup's copy of a slot save, set to Paused: the speed it had, or None."""
    return pause_save_file(game, path) if is_slot_save(relative) else None


def unpaused_backup_saves(save_folder: Path) -> list[Path]:
    """Every slot save in the folder's finished backups that is not paused as the game pauses
    (backups made before v1.35.63-v6, copies the player made of a backup, and backups whose pause
    wrote only the speed dword, so that their game clock kept running)."""
    game = game_number(save_folder)
    found: list[Path] = []
    if game is None:
        return found
    for info in list_backups(save_folder):
        try:
            contents = backup_contents(info.path)
        except OSError:
            continue
        for _relative, path in _slot_saves_in(contents):    # a long one in the Long Paths folder too
            try:
                if pause_save_bytes(game, lp.read_bytes(path)) is not None:
                    found.append(path)
            except (OSError, SpeedRefused):
                continue
    return found


def save_game(path: Path) -> int | None:
    """Which game a save file the player picked belongs to: the one game whose layout and speed
    it fits, or None."""
    try:
        data = lp.read_bytes(path)
    except OSError:
        return None
    games = [game for game in _SAVE_LAYOUTS if save_speed(game, data) is not None]
    return games[0] if len(games) == 1 else None


@dataclass
class PauseOutcome:
    paused: list[Path] = field(default_factory=list)
    already: list[Path] = field(default_factory=list)
    skipped: list[tuple[Path, str]] = field(default_factory=list)


def pause_saves(paths: list[Path], processes: ProcessController | None = None) -> PauseOutcome:
    """Set each save to Paused game speed (Repair Saves & Logs; the owner, 2026-10-08: "retroactively
    pause backed-up saves or any saves the player clicks on").  Only the speed changes, to what the
    game itself writes when the player pauses and quits.  A file that is not a save of one of the
    five games, or whose game is running (it would write over the save when it quits), is left
    exactly as it is and listed."""
    outcome = PauseOutcome()
    for path in paths:
        game = save_game(path)
        if game is None:
            outcome.skipped.append((path, "not a Virtual Villagers save this can read"))
            continue
        # A backup's save (a long one in its Long Paths folder too): the game of the save folder it is in.
        held = _backup_holding(path)
        live_folder = path.parent if held is None else held.parent.parent
        # Not knowing is not "closed" (Codex, #575): if the running programs cannot be listed, the
        # save is left alone, as when its game is running.
        try:
            controller = processes if processes is not None else WindowsProcesses()
            running = bool(controller.find(game_exe_name(live_folder)))
        except Exception as exc:  # noqa: BLE001 -- any failure to look is a refusal
            outcome.skipped.append((path, f"could not check whether {game_exe_name(live_folder)} is running ({exc})"))
            continue
        if running:
            outcome.skipped.append((path, f"{game_exe_name(live_folder)} is running"))
            continue
        try:
            before = lp.read_bytes(path)         # any length (a backup's Long Paths folder can be long too)
            paused = pause_save_bytes(game, before)
            if paused is not None:
                _rewrite_slot_save(game, path, before, paused)
                outcome.paused.append(path)
            else:
                outcome.already.append(path)
        except (OSError, BackupError) as exc:
            outcome.skipped.append((path, str(exc)))
    return outcome


def _parse_backup_name(name: str) -> tuple[datetime, int, str] | None:
    """(when, sequence, label) -- the label "" for a plain backup, else "(before <what>)" (BEFORE_RESTORE,
    BEFORE_RENAME, BEFORE_REARM, BEFORE_COPY or any other tool's); None for a name this tool never gives a
    usable backup, a failed copy's among them."""
    if _FAILED_BACKUP.search(name):
        return None
    match = _BACKUP_NAME.match(name)
    if not match:
        return None
    try:
        when = datetime.strptime(match.group(1), "%Y-%m-%d %H-%M-%S")
    except ValueError:
        return None
    label = match.group(3) or ""
    if label and not label.startswith("("):
        label = f"({label})"                 # an older build's label without its brackets
    return when, int(match.group(2) or 1), label


def slot_villages(game: int, folder: Path, contents: dict[Path, Path] | None = None) -> dict[int, str]:
    """Slot -> village name for every slot whose own save is in ``folder``.  ``contents``: a backup's
    (backup_contents), so a save kept under a short name in its Long Paths folder is read where it is."""
    villages: dict[int, str] = {}
    if contents is not None:
        entries = [(relative.name, lp.readable(at)) for relative, at in _slot_saves_in(contents)]   # any length
    else:
        try:
            entries = [(entry.name, entry) for entry in folder.iterdir()]
        except OSError:
            return villages
    for entry_name, entry in entries:
        number = _save_number(entry_name)
        if number is None or not 1 <= number <= 5 or not entry.is_file():
            continue
        name = read_village_name(game, entry)
        if name is not None:
            villages[number] = name
    return dict(sorted(villages.items()))


def _backup_entry(index: dict, name: str) -> tuple[datetime, int, str] | None:
    """(when, order, label) of the backup folder `name`: its line in the Backups index (this build's short
    names), else its own name (an older build's); None when it is not a usable backup."""
    found = index.get(name.casefold())
    if found is not None:
        kind, when, order, label = found
        return (when, order, label) if kind == KIND_BACKUP else None
    return _parse_backup_name(name)


def backup_label(backup: Path) -> str:
    """A backup folder's label ("(before restore)" ...; "" for a plain backup or a folder that is not one):
    from the Backups index, or an older build's folder name."""
    found = _backup_entry(backups_index(Path(backup).parent), Path(backup).name)
    return found[2] if found is not None else ""


def list_backups(save_folder: Path) -> list[BackupInfo]:
    """The usable backups in ``save_folder``\\Backups, newest first.

    Only folders the patcher names ("Backup <date>", "Backup <date> (2)",
    "Backup <date> (before <what>)", whichever tool made it) are listed; an
    "... INCOMPLETE" or "... (in progress)" copy is not a usable backup and is
    never offered.
    """
    backups = save_folder / BACKUPS_FOLDER
    game = game_number(save_folder)
    found: list[tuple[datetime, int, BackupInfo]] = []
    if not backups.is_dir():
        return []
    index = backups_index(backups)
    for entry in backups.iterdir():
        parsed = _backup_entry(index, entry.name)
        if parsed is None or not entry.is_dir() or _is_link(entry):
            continue
        when, sequence, label = parsed
        contents = backup_contents(entry)
        files = list(contents)
        size = sum(lp.stat(path).st_size for path in contents.values())
        villages = slot_villages(game, entry, contents) if game else {}
        found.append((
            when,
            sequence,
            BackupInfo(
                entry, when, label == BEFORE_RESTORE, len(files), size, villages,
                before_rename=label == BEFORE_RENAME,
                before_rearm=label == BEFORE_REARM,
                before_copy=label == BEFORE_COPY,
                suffix=label,
            ),
        ))
    found.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [info for _when, _sequence, info in found]


def file_slot(relative: Path, folder: Path, source: Path | None = None) -> int | str:
    """Which save slot a file in a save folder (or backup) belongs to.

    Returns 1-5, "engine log" for the game engine's own diagnostic log,
    "meta" for the game's shared slot-0 save, or "unknown". ``folder`` is
    where the file is, so a village-headed log's header can be read;
    ``source`` is the file itself when it is not at ``folder`` / ``relative``
    (a backup's long file kept in its Long Paths folder, backup_contents).
    Its name and folders are always read from ``relative``.
    """
    name = relative.name
    if len(relative.parts) == 1:
        number = _save_number(name)
        if number is not None:
            if number == 0:
                return "meta"
            if 1 <= number <= 5 or 21 <= number <= 25 or 41 <= number <= 45:
                return (number - 1) % 20 + 1    # N, N+20, N+40: one village's generations
            return "unknown"
        if name.casefold() == ENGINE_LOG.casefold():
            return "engine log"
    top = relative.parts[0].casefold()
    if len(relative.parts) == 1:
        match = _LEGACY_SLOT_FILE.match(name)
        if match:
            return int(match.group(1))
        match = re.fullmatch(r"Village Statistics - Save ([1-5])\.txt", name, re.I)
        return int(match.group(1)) if match else "unknown"
    if top not in _PATCHER_FOLDERS:
        return "unknown"
    # One folder of logs per save slot (src/vv_save_layout.py): everything in
    # "Virtual Villagers Fun Patcher Logs\Save <S>\" is that slot's.
    # The same for the save's own "Virtual Villagers Fun Patcher\Save <S>\" (its Logs, its Data).
    if top in (_LOG_FOLDERS[0], _SAVES_FOLDER) and len(relative.parts) >= 3:
        match = re.fullmatch(r"save ([1-5])", relative.parts[1].casefold())
        if match:
            return int(match.group(1))
    match = _SAVE_N.search(name)
    if match:
        return int(match.group(1))
    if top in _LOG_FOLDERS and name.lower().endswith(".txt"):
        try:
            place = folder / relative if source is None else source
            with lp.extended(place).open("r", encoding="utf-8", errors="replace") as handle:
                head = [handle.readline() for _ in range(3)]
        except OSError:
            return "unknown"
        for line in head:
            match = _HEADER_SAVE_N.match(line.strip())
            if match:
                return int(match.group(1))
    return "unknown"


@dataclass
class RestorePlan:
    save_folder: Path
    backup: Path
    slot: int | None                      # None: the whole save folder
    replace: list[Path] = field(default_factory=list)   # in both; backup's copy wins
    add: list[Path] = field(default_factory=list)       # only in the backup
    remove: list[Path] = field(default_factory=list)    # only in the save folder now
    unchanged: list[Path] = field(default_factory=list)
    sources: dict[Path, Path] = field(default_factory=dict)   # each file's place in the backup (backup_contents)
    # Only in the save folder now, in a log folder the player moved (moved_log_folders): never removed through
    # the link, so a restore deletes nothing where the logs really are.
    kept: list[Path] = field(default_factory=list)
    # In the backup and in the save folder now behind a link that is not a moved log folder (a folder the player
    # moved to another drive): compared, copied into the "(before restore)" backup and written back through the link.
    behind_links: list[Path] = field(default_factory=list)

    @property
    def changes(self) -> int:
        return len(self.replace) + len(self.add) + len(self.remove)


def _same_file(a: Path, b: Path) -> bool:
    try:
        return _hash_file(a) == _hash_file(b)
    except OSError:
        return False


def plan_restore(save_folder: Path, backup: Path, slot: int | None = None) -> RestorePlan:
    """Work out exactly which files a restore replaces, adds and removes.

    Whole folder: the save folder becomes the backup -- every file in it is
    restored and every other file (outside Backups) is removed.

    One slot: only files that belong to that slot on both sides are touched.
    It is refused (RestoreRefused, nothing changed) when a file that cannot
    be attributed to a slot -- the game's shared slot-0 save, or a patcher
    file with no slot in its name or header -- differs between the backup and
    the save folder, because restoring the slot without it, or with it, would
    each leave the other slots or this one inconsistent; and when a file the
    backup would put back is now another slot's (a log page number reused by
    another village).

    A log folder the player moved to another drive, leaving a link in its place
    (moved_log_folders), is compared and written as if it were where the link
    is: each file goes back through the link to where it really is, and a file
    only there now is kept, never removed through the link (``kept``).  The
    restore is refused, nothing changed, when such logs could only be written
    somewhere the player did not put them (_refuse_lost_log_links), and when a
    file it would write or remove there is reached through another link below
    the moved folder (_link_below), which the backup never follows.

    A file the backup holds that is behind any other link now (a folder the
    player moved) is compared, backed up first and written back through the
    link the same way (``behind_links``); a file only behind such a link is
    never removed.  The restore is refused, nothing changed, when two names it
    knows are one real file through a link and it writes or removes either
    (_refuse_one_file_two_names: A a junction to B, A/a.dat and B/a.dat), and
    when such a link leads nowhere now or into Backups (_refuse_link_on_the_way),
    or when a file it would replace, add or remove is itself a link.  A place only the backup's Long Paths index
    names is never written out of the save folder, through a link or not.
    """
    _require_backup_of(save_folder, backup)
    contents = backup_contents(backup)            # a long file kept under a short name: at its own place
    in_backup = set(contents)
    moved = moved_log_folders(save_folder)        # the logs the player moved: at their place, as the backup has them
    in_folder = set(files_to_back_up(save_folder) + moved_log_files(save_folder, moved))
    # A file of the backup that is behind another link now (a folder the player moved): seen through it, so it is
    # compared and backed up first like any other file, and never written over unseen.
    behind = sorted((p for p in in_backup - in_folder if _under(p, moved) is None and _behind_link(save_folder, p)),
                    key=lambda p: str(p).casefold())
    in_folder.update(behind)
    plan = RestorePlan(save_folder, backup, slot, sources=contents, behind_links=behind)
    for relative in sorted(in_backup | in_folder, key=lambda p: str(p).casefold()):
        here = relative in in_folder
        there = relative in in_backup
        if slot is not None:
            # The backup's copy read where it is (a long one in its Long Paths folder; Codex review on #769:
            # a legacy log known by its header alone was "unknown" there and the slot restore refused).
            owner_backup = file_slot(relative, backup, contents[relative]) if there else None
            owner_folder = file_slot(relative, save_folder) if here else None
            owners = {owner for owner in (owner_backup, owner_folder) if owner is not None}
            if owners == {"engine log"}:
                continue
            if slot not in owners:
                if owners & {"meta", "unknown"} and not (
                    here and there and _same_file(save_folder / relative, contents[relative])
                ):
                    what = (
                        "the game's shared save (slot 0), which records every slot"
                        if "meta" in owners
                        else "a file that does not say which save it belongs to"
                    )
                    raise RestoreRefused(
                        f"Only the whole save folder can be restored from this backup: "
                        f"{relative} is {what}, and it is different in the backup."
                    )
                continue
            if len(owners) > 1:
                raise RestoreRefused(
                    f"Only the whole save folder can be restored from this backup: "
                    f"{relative} belongs to Save {slot} in one copy and not in the other."
                )
        if here and there:
            if _same_file(save_folder / relative, contents[relative]):
                plan.unchanged.append(relative)
            else:
                plan.replace.append(relative)
        elif there:
            plan.add.append(relative)
        elif _under(relative, moved) is not None:
            plan.kept.append(relative)
        else:
            plan.remove.append(relative)
    if slot is not None and not any(
        file_slot(p, backup, contents[p]) == slot for p in in_backup
    ):
        raise RestoreRefused(f"This backup holds nothing for Save {slot}.")
    _refuse_lost_log_links(save_folder, backup, plan, moved, in_folder)
    # Every file the restore writes or removes stays inside the save folder and out of its Backups, wherever
    # its place came from (the Long Paths index's places are checked in long_places): checked before any write.
    # A log the player moved is written back through the link, to where it really is, and must stay in the folder
    # the link stands for.  Any other file behind a link (``behind_links``, or one only in the backup) goes back
    # through it too, but never into the Backups folder, through a link that leads nowhere now, or over a link
    # itself -- and a place only the Long Paths index names (which a damaged or hand-edited index could name)
    # never out of the save folder at all.
    for relative in plan.replace + plan.add + plan.remove:
        top = _under(relative, moved)
        if top is not None:
            link = _link_below(save_folder, top, relative)
            if link is not None:
                raise RestoreRefused(
                    f"This backup cannot be restored: {link} in {save_folder.name} is a link (a junction, say) "
                    f"inside the moved log folder {top}, and a backup never follows such a link, so {relative} "
                    "cannot be put back through it. Nothing was changed."
                )
            if _into_backups(save_folder, relative):
                # moved_log_folders never takes such a folder; checked again where the file is written.
                _refuse_into_backups(save_folder, _link_below(save_folder, Path(), top) or top, relative)
            inside = _inside_moved(save_folder / top, save_folder / relative)
        else:
            if _is_link(save_folder / relative):
                # The file itself, whatever link is on its way (Codex review on #1051): os.replace would put a real
                # file in its place, and no backup holds the link.
                raise RestoreRefused(
                    f"This backup cannot be restored: {relative} in {save_folder.name} is a link (a symbolic link, "
                    "say), and a restore never replaces one. Nothing was changed.")
            link = _link_below(save_folder, Path(), relative)
            stored = contents.get(relative)
            indexed = stored is not None and stored.parent == Path(backup) / LONG_PATHS
            inside = (_inside(save_folder, save_folder / relative) if link is None or indexed
                      else _refuse_link_on_the_way(save_folder, link, relative))
        if not inside:
            raise RestoreRefused(
                f"This backup cannot be restored: {relative} is not a place inside {save_folder.name}. "
                "Nothing was changed."
            )
    _refuse_one_file_two_names(save_folder, plan, in_folder)
    return plan


def _behind_link(save_folder: Path, relative: Path) -> bool:
    """Is ``relative`` a file of the save folder now, reached through a link on its way (_link_below)?"""
    return _link_below(save_folder, Path(), relative) is not None and lp.is_file(save_folder / relative)


def _refuse_link_on_the_way(save_folder: Path, link: Path, relative: Path) -> bool:
    """RestoreRefused, nothing changed, when ``relative``, a file the restore writes behind ``link`` (the first link
    on its way, not a moved log folder), cannot be written through it: the link leads to a folder that is not there
    now, or into the save folder's Backups.  True otherwise (a place to write).  (A file that is itself a link is
    refused before, in plan_restore.)"""
    where = save_folder.name
    if not lp.is_dir(save_folder / link):
        raise RestoreRefused(
            f"This backup cannot be restored: {link} in {where} is a link to a folder that is not there now (on a "
            f"drive that is not connected, say), so {relative} cannot be put back through it. Nothing was changed.")
    try:
        _real(save_folder / relative)
    except (OSError, ValueError):
        return False
    if _into_backups(save_folder, relative):
        _refuse_into_backups(save_folder, link, relative)
    return True


def _holds_moved_backups(save_folder: Path, relative: Path) -> bool:
    """Does ``relative``'s real place hold the save folder's Backups folder as it really is, but not the save folder
    (the Backups folder moved to another drive, and a link to a folder holding it)?"""
    try:
        real = _real(Path(save_folder) / relative)
        return (_real(Path(save_folder) / BACKUPS_FOLDER).is_relative_to(real)
                and not _real(Path(save_folder)).is_relative_to(real))
    except (OSError, ValueError):
        return False


def _refuse_into_backups(save_folder: Path, link: Path, relative: Path) -> None:
    """RestoreRefused: ``relative`` is behind ``link`` in the save folder's Backups folder (_into_backups)."""
    raise RestoreRefused(
        f"This backup cannot be restored: {link} in {save_folder.name} is a link (a junction, say) into its Backups "
        f"folder, so {relative} cannot be put back through it. Nothing was changed.")


def _refuse_one_file_two_names(save_folder: Path, plan: RestorePlan, in_folder: set[Path]) -> None:
    """RestoreRefused, before anything is changed, when two names the restore knows -- each file it writes or
    removes, each it keeps, each other file of the save it sees (``in_folder``) -- are one real file through a link
    (A a junction to B: A/a.dat and B/a.dat; b.dat a symbolic link to A/a.dat), and the restore writes or removes
    either.  Putting one back would overwrite or remove the other (the backup never follows a link, so it never saw
    them as one).  Each name is resolved through every link on its way, and through itself when it is a link."""
    touched = set(plan.replace + plan.add + plan.remove)
    names: dict[Path, list[Path]] = {}
    real_folders: dict[Path, Path] = {}
    for relative in sorted(in_folder | touched, key=lambda p: str(p).casefold()):
        parent = relative.parent
        try:
            if relative not in touched and _is_link(save_folder / relative):
                # A file the restore leaves as it is that is itself a link (Codex review on #1051): where it leads,
                # which a file the restore writes could be.  (One it writes or removes was refused before.)
                key = _real(save_folder / relative)
            else:
                if parent not in real_folders:
                    real_folders[parent] = _real(save_folder / parent)
                key = real_folders[parent] / os.path.normcase(relative.name)
        except (OSError, ValueError):
            key = save_folder / relative
        names.setdefault(key, []).append(relative)
    for group in names.values():
        if len(group) < 2 or not touched.intersection(group):
            continue
        first, second = group[0], group[1]
        links = list(dict.fromkeys(link for link in (_link_below(save_folder, Path(), first),
                                                     _link_below(save_folder, Path(), second)) if link is not None))
        named = (f"{' and '.join(map(str, links))} in {save_folder.name} "
                 f"{'is a link' if len(links) == 1 else 'are links'} (a junction, say), so " if links else "")
        raise RestoreRefused(
            f"This backup cannot be restored: {named}{first} and {second} are one file now, and putting back one "
            "would overwrite or remove the other. Nothing was changed.")


def _inside_moved(top: Path, target: Path) -> bool:
    """Does ``target`` -- its ".." parts taken out and any link on its way followed -- stay inside the moved log
    folder ``top`` (where its link leads)?"""
    try:
        folder, place = _real(top), _real(target)
    except (OSError, ValueError):
        return False
    return place != folder and place.is_relative_to(folder)


def _link_below(save_folder: Path, top: Path, relative: Path) -> Path | None:
    """The first folder below ``top`` on the way to ``relative`` in it, or ``relative`` itself, that is a link
    (_is_link), relative to the save folder; None when there is none.  ``top`` is a moved log folder, or Path()
    for the save folder itself.  The backup never follows such a link (files_to_back_up, moved_log_files), so a
    restore never writes through one below a moved log folder."""
    place = Path(top)
    for part in relative.parts[len(top.parts):]:
        place = place / part
        if _is_link(save_folder / place):
            return place
    return None


def _refuse_lost_log_links(save_folder: Path, backup: Path, plan: RestorePlan, moved: list[Path],
                           in_folder: set[Path]) -> None:
    """RestoreRefused, before anything is changed, when the logs the restore would write into a log folder
    (LOG_ROOTS) could only go somewhere the player did not put them:

    - the folder, or one on the way to it, is a link the backup does not follow (moved_log_folders): to a folder
      that is not there now (a drive not plugged in), to the save folder, a folder holding it or one inside it, or
      into its Backups folder (moved to another drive too) or to a folder holding that;
    - the folder was a link when the backup was made (recorded_moved_folders) and is not there at all now: the
      restore would make a new, real folder in place of the player's link;
    - two of its files are one real file through the links (two log folders moved to one place since).

    A real folder where the link was is restored into as any folder is: the player put it there."""
    writes = plan.replace + plan.add
    recorded = recorded_moved_folders(backup)
    for top in LOG_ROOTS:
        if top in moved or not any(_under(path, [top]) for path in writes):
            continue
        place = save_folder / top
        if _linked_on_the_way(save_folder, top):
            if lp.is_dir(place) and _into_backups(save_folder, top):
                _refuse_into_backups(save_folder, _link_below(save_folder, Path(), top) or top,
                                     next(path for path in writes if _under(path, [top])))
            where = ("a folder that is not there now (on a drive that is not connected, say)" if not lp.is_dir(place)
                     else "a folder holding its Backups folder" if _holds_moved_backups(save_folder, top)
                     else "the save folder, a folder holding it or a folder inside it")
            raise RestoreRefused(
                f"This backup cannot be restored: {top} in {save_folder.name} is a link to {where}, so its logs "
                "cannot be put back through it. Nothing was changed.")
        if top in recorded and not os.path.lexists(lp.extended(place)):
            raise RestoreRefused(
                f"This backup cannot be restored: {top} was a link to another folder (the logs moved to another "
                f"drive, say) when this backup was made, and it is not in {save_folder.name} now, so restoring "
                "would make a new folder in its place. Put the link back (and connect the drive it leads to) and "
                "restore again; or, to restore those logs into the save folder itself, make an empty folder named "
                f"{top.name} there first. Nothing was changed.")
    reals: dict[Path, Path] = {}
    real_tops: dict[Path, Path] = {}
    for relative in sorted(in_folder | set(writes), key=lambda p: str(p).casefold()):
        top = _under(relative, moved)
        if top is None:
            continue
        try:
            if top not in real_tops:
                real_tops[top] = _real(save_folder / top)
        except (OSError, ValueError):
            continue
        key = _moved_key(real_tops[top], top, relative)
        other = reals.setdefault(key, relative)
        if other != relative:
            raise RestoreRefused(
                f"This backup cannot be restored: {other} and {relative} are one file now (two log folders lead "
                "to one place), so the backup's copies of both cannot be put back. Nothing was changed.")


def _require_backup_of(save_folder: Path, backup: Path) -> None:
    """A backup must be a folder this tool made, directly inside Backups."""
    backups = (save_folder / BACKUPS_FOLDER).resolve()
    if (
        backup.resolve().parent != backups
        or _backup_entry(backups_index(save_folder / BACKUPS_FOLDER), backup.name) is None
        or not backup.is_dir()
        or _is_link(backup)
    ):
        raise RestoreRefused(f"{backup} is not one of this save folder's backups.")


def _place(source: Path, target: Path) -> None:
    """Replace ``target`` with a verified copy of ``source``, atomically.

    The copy is written beside the target, checked against the source by
    size and SHA-256, and only then moved over the target with os.replace,
    so the target is at every moment either its old file or the new one.
    """
    lp.makedirs(target.parent)
    expected = _hash_file(source)
    target = lp.extended(target)         # any length (vv_long_paths)
    while True:
        temp = target.with_name(f"{target.name}.vvfp-restore-{uuid.uuid4().hex[:12]}.tmp")
        try:
            writer = temp.open("xb")     # a name nothing else holds
        except FileExistsError:
            continue
        break
    try:
        with lp.extended(source).open("rb") as reader, writer:
            while True:
                chunk = reader.read(HASH_CHUNK)
                if not chunk:
                    break
                writer.write(chunk)
        if _hash_file(temp) != expected:
            raise BackupError(f"The restored copy of {target.name} did not match the backup.")
        kept = lp.stat(source)
        _keep_times(temp, (kept.st_atime_ns, kept.st_mtime_ns))   # the time the file had when it was backed up
        os.replace(temp, target)
    finally:
        if temp.exists():
            temp.unlink()
    if _hash_file(target) != expected:
        raise BackupError(f"{target.name} did not match the backup after it was restored.")


@dataclass
class RestoreResult:
    plan: RestorePlan
    before_restore: BackupResult | None
    # The Secret City: {slot: True / False} for each restored save whose second faction was re-linked
    # (or could not be); see _recognise_second_factions.
    second_factions: dict[int, bool] = field(default_factory=dict)
    # {backup folder name: {slot: True / False}} for the backups re-linked before the restore.
    backups_relinked: dict[str, dict[int, bool]] = field(default_factory=dict)


def _game_running(save_folder: Path, processes: ProcessController) -> int:
    return len(processes.find(game_exe_name(save_folder)))


def prepare_restore(save_folder: Path, backup: Path,
                    slot: int | None = None) -> tuple[RestorePlan, dict[str, dict[int, bool]]]:
    """The plan of a restore (plan_restore), and The Secret City's backups linked again (relink_backups).

    Backups made before the patcher kept the second faction's link get it back first (the owner, 2026-10-27:
    "retroactively fix ... the recent backups"), so the one restored has it too -- but only after the plan is made
    once: every refusal comes before any file changes, so a refused restore changed nothing, in Backups either.  The
    plan is made again when a backup was linked (its faction file changed).  (plan, relink_backups' answer)."""
    plan = plan_restore(save_folder, backup, slot)
    relinked = relink_backups(save_folder)
    if any(linked for found in relinked.values() for linked in found.values()):
        plan = plan_restore(save_folder, backup, slot)
    return plan, relinked


def restore_backup(
    save_folder: Path,
    backup: Path,
    slot: int | None = None,
    processes: ProcessController | None = None,
    now: datetime | None = None,
) -> RestoreResult:
    """Restore ``backup`` (all of it, or one slot) into ``save_folder``.

    Refused while the game is running. First backs the current state up as
    "Backup <date> (before restore)", then applies the plan file by file. On
    any failure every file already changed is put back from that before-
    restore backup, and the error says whether that succeeded.
    """
    controller = processes if processes is not None else WindowsProcesses()
    if _game_running(save_folder, controller):
        raise RestoreRefused(
            f"{game_exe_name(save_folder)} is running. Quit the game from its own "
            "menu first: a running game writes its village over the restored save "
            "when it quits. Nothing was changed."
        )
    plan, relinked = prepare_restore(save_folder, backup, slot)
    if plan.changes == 0:
        return RestoreResult(plan, None, backups_relinked=relinked)
    before = None
    if files_to_back_up(save_folder) or moved_log_files(save_folder) or plan.behind_links:
        before = copy_save_folder(save_folder, now, suffix=BEFORE_RESTORE, also=plan.behind_links)
    # The game could have been started while the safety backup was made.
    if _game_running(save_folder, controller):
        raise RestoreRefused(
            f"{game_exe_name(save_folder)} was started during the restore, so it was "
            f"stopped before anything was changed. Your current saves are also in "
            f"{before.backup_folder if before else 'the save folder'}."
        )
    done: list[Path] = []
    started = (
        f"{game_exe_name(save_folder)} was started during the restore. Quit it from "
        "its own menu and restore again."
    )
    try:
        for relative in plan.replace + plan.add:
            if _game_running(save_folder, controller):
                raise BackupError(started)
            done.append(relative)
            _place(plan.sources.get(relative, backup / relative), save_folder / relative)
        for relative in plan.remove:
            if _game_running(save_folder, controller):
                raise BackupError(started)
            done.append(relative)
            lp.extended(save_folder / relative).unlink()       # any length (vv_long_paths)
    except (OSError, BackupError) as exc:
        problems = _roll_back(save_folder, before, done)
        if problems:
            raise BackupError(
                f"The restore failed ({exc}) and some files could not be put back: "
                f"{', '.join(problems)}. Your saves as they were before the restore "
                f"are in {before.backup_folder if before else '(no files)'}."
            ) from exc
        raise BackupError(
            f"The restore failed ({exc}). Every file was put back as it was; "
            "nothing changed."
        ) from exc
    result = RestoreResult(plan, before, backups_relinked=relinked)
    result.second_factions = _recognise_second_factions(save_folder, plan, slot)
    return result


def relink_backups(save_folder: Path) -> dict[str, dict[int, bool]]:
    """The Secret City: every finished backup's paused slot save that lost its second faction's link (backups
    made before the patcher kept it) is linked again, in that backup's own faction file, from the game's copy
    of the save it was made from (vv3_second_faction.recognise).  {backup name: {slot: linked}}, only backups
    where something was found to do."""
    game = game_number(save_folder)
    out: dict[str, dict[int, bool]] = {}
    if game != vv3_second_faction.GAME:
        return out
    for info in list_backups(save_folder):
        try:
            contents = backup_contents(info.path)
        except OSError:
            continue
        for relative, path in _slot_saves_in(contents):     # a long one in the Long Paths folder too
            number = _save_number(relative.name)
            if number is None:
                continue
            faction_relative = vv3_second_faction.faction_file(Path(), number)
            try:
                linked = vv3_second_faction.recognise(save_folder, number, relative.name,
                                                      lambda data: pause_save_bytes(game, data), info.path,
                                                      save_path=lp.readable(path),      # any length
                                                      faction=lp.readable(contents.get(
                                                          faction_relative, info.path / faction_relative)))
            except OSError:
                linked = False
            if linked is not None:
                out.setdefault(info.path.name, {})[number] = linked
    return out


def _relink_second_faction(game: int, folder: Path, relative: Path, before: bytes, result: "BackupResult",
                           stored_at: dict[Path, Path] | None = None) -> None:
    """The Secret City: the paused copy keeps the second faction its save had (vv3_second_faction), and the
    backup's record of the faction file follows the new bytes.  The file's own bytes as copied are kept with the
    unpaused saves, so a failed restore puts it back exactly as it was (Codex, #651: adding an entry to a full
    file drops its oldest).  ``stored_at``: each file's place in the backup (a long one in its Long Paths
    folder), else ``folder`` / its place."""
    if game != vv3_second_faction.GAME:
        return
    number = _save_number(relative.name)
    if number is None:
        return
    places = stored_at or {}
    faction_relative = vv3_second_faction.faction_file(Path(), number)
    changed = lp.readable(places.get(faction_relative, folder / faction_relative))     # any length
    try:
        as_copied = changed.read_bytes()
    except OSError:
        return
    if not vv3_second_faction.relink(folder, number, before, lp.read_bytes(places.get(relative, folder / relative)),
                                     changed):
        return
    for copied in result.files:
        if Path(copied.relative) == faction_relative:
            result.unpaused_bytes.setdefault(copied.relative, as_copied)
            copied.size, copied.sha256 = _hash_file(changed)


def _recognise_second_factions(save_folder: Path, plan, slot: int | None) -> dict[int, bool]:
    """The Secret City: each restored save that lost its second faction to an earlier backup's pause (before
    the patcher kept the link) gets it back from the game's own copy of it (vv3_second_faction.recognise).
    {slot: True linked / False could not be}; slots with nothing to do are left out."""
    game = game_number(save_folder)
    out: dict[int, bool] = {}
    if game != vv3_second_faction.GAME:
        return out
    for relative in plan.replace + plan.add:
        number = _save_number(relative.name)
        if not is_slot_save(relative) or number is None or (slot is not None and number != slot):
            continue
        try:
            linked = vv3_second_faction.recognise(save_folder, number, relative.name,
                                                  lambda data: pause_save_bytes(game, data))
        except OSError:
            linked = False
        if linked is not None:
            out[number] = linked
    return out


def _roll_back(save_folder: Path, before: BackupResult | None, done: list[Path]) -> list[str]:
    problems: list[str] = []
    try:
        stored = backup_contents(before.backup_folder) if before else {}
    except OSError:
        stored = {}
    for relative in reversed(done):
        target = lp.extended(save_folder / relative)           # any length (vv_long_paths)
        original = lp.extended(stored.get(relative, before.backup_folder / relative)) if before else None
        try:
            if original is not None and original.is_file():
                # The before-restore backup's saves are Paused (their clock and timers too); such a
                # save goes back byte for byte as it was, from the bytes kept when it was copied.
                if relative in before.unpaused_bytes:
                    _write_save(target, before.unpaused_bytes[relative],
                                target.read_bytes() if target.exists() else b"")
                    kept = original.stat()
                    _keep_times(target, (kept.st_atime_ns, kept.st_mtime_ns))
                else:
                    _place(original, target)
            elif target.exists():
                target.unlink()
        except (OSError, BackupError):
            problems.append(str(relative))
    return problems


DELETING = " (deleting)"
DELETE_ATTEMPTS = 5
DELETE_RETRY_SECONDS = 0.5


def _clear_read_only(path: str) -> None:
    """Clear the read-only attribute, which OneDrive and Explorer set on folders."""
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass


def delete_backup(save_folder: Path, backup: Path) -> None:
    """Delete one backup folder, which must be one of this save folder's backups.

    The folder is first renamed "... (deleting)", which takes it off the list
    in one step, so a delete that is interrupted part-way never leaves a
    half-emptied folder that still looks like a usable backup. Read-only
    files and folders (OneDrive marks folders read-only) are made writable as
    they are removed, and a file briefly held by a sync or indexing program is
    retried. If the rename itself is refused nothing has been deleted.
    """
    _require_backup_of(save_folder, backup)
    doomed = backup.with_name(backup.name + DELETING)
    try:
        backup.rename(doomed)
    except OSError as exc:
        raise BackupError(
            f"The backup could not be deleted ({exc}); nothing was deleted. "
            "If another program has it open, close that and try again."
        ) from exc

    def retry_writable(function, path, _error):
        _clear_read_only(path)
        parent = os.path.dirname(path)
        if parent:
            _clear_read_only(parent)
        function(path)

    last: OSError | None = None
    for attempt in range(DELETE_ATTEMPTS):
        try:
            shutil.rmtree(lp.extended(doomed), onexc=retry_writable)   # any length (vv_long_paths)
            _forget_in_backups_index(backup.parent, backup.name)
            return
        except FileNotFoundError:
            _forget_in_backups_index(backup.parent, backup.name)
            return
        except OSError as exc:
            last = exc
            time.sleep(DELETE_RETRY_SECONDS)
    raise BackupError(
        f"The backup was taken off the list but its folder could not be removed "
        f"completely ({last}). You can delete {doomed} yourself; it is no longer "
        "a usable backup."
    )
