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
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

import patcher_files
from vv_recycle import is_link   # a junction or symbolic link: never entered or copied through

CHOICE_FILE = "VVFP Save Folder.txt"
CHOICE_VERSION = 1
# The longest save root: room under MAX_PATH for "\LDW\<stem>\<the game's and the patcher's files>"
# (native/vvfp_save_folder/save_root.h SAVE_ROOT_LIMIT is the same number).
ROOT_LIMIT = 150
# The file at its longest (save_root.h SAVE_ROOT_FILE_CAP): a longer file is not a choice.
CHOICE_FILE_CAP = 16384
# The companion's one notice at start, which it shows in the copy's language when this file carries it
# (notice_title= and notice_text=, save_root.h; the owner's decision, 2026-12-12: the patcher writes the translated
# words, so the companion stays the same in every patcher).  The English is the companion's own, and the
# translation template's (vvfp.save_folder/vvfp_save_folder.give_up_at_start.s0 and .s1); "%s" is the folder the
# session saves in, which the companion fills in.
NOTICE_TITLE = "Save Folder"
NOTICE_TEXT = "Your chosen save folder couldn't be used; this session saves to %s."
NOTICE_TITLE_CAP = 64       # wide characters (UTF-16 units), as the companion counts them
NOTICE_TEXT_CAP = 1024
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
    notice_title: str | None = None     # the notice's words in the copy's language, when the file has usable ones
    notice_text: str | None = None
    # The save root the copy used before its last switch ("" = Documents; None = not known): where Copy
    # Everything Here Now copies from.  The companion ignores this line.
    previous: str | None = None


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
    notice: dict[str, str] = {}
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
        elif key.casefold() in ("notice_title", "notice_text", "previous"):
            notice[key.casefold()] = value
    if version != CHOICE_VERSION or folder is None:
        return Choice(None, usable=False)
    title = unescape_notice(notice.get("notice_title"), NOTICE_TITLE_CAP)
    words = unescape_notice(notice.get("notice_text"), NOTICE_TEXT_CAP)
    previous = notice.get("previous")
    if previous is not None:
        previous = previous.rstrip(" \t")
        if previous:
            try:
                previous = str(normalize_root(previous))
            except SaveRootError:
                previous = None             # not a folder: not known
    folder = folder.rstrip(" \t")
    if not folder:
        return Choice(None, notice_title=title, notice_text=words, previous=previous)
    try:
        return Choice(normalize_root(folder), notice_title=title, notice_text=words, previous=previous)
    except SaveRootError:
        return Choice(None, usable=False)


def _wide_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def escape_notice(text: str) -> str | None:
    """A notice line's value: a line break as "\\n", a backslash as "\\\\", nothing else escaped.  None when the
    text has another control character (a tab is a space), so the companion shows its English."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    if any(ord(ch) < 0x20 and ch != "\n" or ord(ch) == 0x7F for ch in text):
        return None
    return text.replace("\\", "\\\\").replace("\n", "\\n")


def unescape_notice(value: str | None, cap: int) -> str | None:
    """A notice line's text as the companion reads it (save_root.h save_root_notice), or None when it would show its
    English: missing, empty, another escape, a control character, or longer than `cap`."""
    if not value:
        return None
    out: list[str] = []
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == "\\":
            if i + 1 >= len(value) or value[i + 1] not in "n\\":
                return None
            out.append("\n" if value[i + 1] == "n" else "\\")
            i += 2
            continue
        if ord(ch) < 0x20 or ord(ch) == 0x7F:
            return None
        out.append(ch)
        i += 1
    text = "".join(out)
    return text if _wide_length(text) <= cap else None


def notice_for(game_folder: str | os.PathLike[str]) -> tuple[str | None, str | None]:
    """The notice's title and words in the copy's in-game language (its Translation.txt), each None when it is
    English, has no translation, or would not fit (the companion then shows its English)."""
    import vv_translations
    translation = vv_translations.runtime_path(Path(game_folder))
    if not translation.is_file():
        return None, None

    def fitted(english: str, cap: int) -> str | None:
        text = vv_translations.text_in(translation, english)
        if text == english or escape_notice(text) is None:
            return None
        return text if _wide_length(text) <= cap else None

    return fitted(NOTICE_TITLE, NOTICE_TITLE_CAP), fitted(NOTICE_TEXT, NOTICE_TEXT_CAP)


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
    if len(data) >= CHOICE_FILE_CAP:
        return Choice(None, usable=False)
    return parse_choice(data)


def choice_text(root: str | os.PathLike[str] | None,
                notice: tuple[str | None, str | None] = (None, None), previous: str | None = None) -> str:
    """The file's text for `root` (None or "" = the default), with the notice's translated title and words when
    given (notice_for); a part that is None, or that the companion would not use, is left out.  `previous`: the
    save root used before this one ("" = Documents), when known."""
    value = "" if root is None or str(root).strip() == "" else str(normalize_root(str(root).strip()))
    text = ("; The folder that stands in for Documents for this copy of the game: its saves are in\n"
            "; <folder>\\LDW\\<the game's name>.  Empty = Documents.  Set it in the Virtual Villagers Fun Patcher.\n"
            f"version={CHOICE_VERSION}\nfolder={value}\n")
    if previous is not None:
        text += f"previous={'' if not str(previous).strip() else str(normalize_root(str(previous).strip()))}\n"
    for key, words, cap in (("notice_title", notice[0], NOTICE_TITLE_CAP),
                            ("notice_text", notice[1], NOTICE_TEXT_CAP)):
        line = escape_notice(words) if words else None
        if line is not None and unescape_notice(line, cap) is not None:
            text += f"{key}={line}\n"
    return text


def write_choice(folder: str | os.PathLike[str], root: str | os.PathLike[str] | None,
                 notice: tuple[str | None, str | None] = (None, None), previous: str | None = None) -> Path:
    """Write the choice file into the patcher's files folder `folder`, atomically (a temporary file, then a
    replace), so the game never reads half a file."""
    target = patcher_files.long_path(Path(folder) / CHOICE_FILE)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_bytes(choice_text(root, notice, previous).encode("utf-8"))
    os.replace(temporary, target)
    return target


def refresh_notice(game_folder: str | os.PathLike[str]) -> None:
    """After the copy's language changed (vv_translations.apply_choice): its choice file's notice in the new
    language, the folder unchanged.  No file, or one that is not a usable choice: left as it is."""
    target = Path(game_folder) / patcher_files.PATCHER_FILES_FOLDER / CHOICE_FILE
    try:
        data = patcher_files.long_path(target).read_bytes()
    except OSError:
        return
    if len(data) >= CHOICE_FILE_CAP:
        return
    choice = parse_choice(data)
    if not choice.usable:
        return
    try:
        write_choice(target.parent, choice.root, notice_for(game_folder), choice.previous)
    except OSError:
        pass        # the notice stays in the language it was; the folder is the same either way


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
# Switching folders: everything is copied and verified (plan section 6: copy, never move)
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
    """Every file under `folder`, relative to it.  A link inside it -- a junction or symbolic link, folder or file
    (vv_recycle.is_link) -- is neither entered nor listed: os.walk enters a junction, which could copy a tree from
    outside the folder or loop forever.  A cloud placeholder (OneDrive) is not a link and is copied.  A folder
    inside it that cannot be read raises SwitchError: a switch that silently left its files out would report
    success without them."""
    base = patcher_files.long_path(folder)
    if not base.is_dir():
        return []
    found: list[Path] = []

    def unreadable(error: OSError) -> None:
        where = getattr(error, "filename", None) or folder
        raise SwitchError(f"Nothing was switched: {where} could not be read ({error.strerror or error}).")

    for current, folders, files in os.walk(base, followlinks=False, onerror=unreadable):
        folders[:] = [name for name in folders if not is_link(os.path.join(current, name))]
        for name in files:
            if not is_link(os.path.join(current, name)):
                found.append(Path(current, name).relative_to(base))
    return sorted(found)


def _same_content(one: Path, other: Path) -> bool:
    """Whether two files hold the same bytes, before anything is copied.  One that cannot be read (locked by another
    program, or not allowed) raises SwitchError naming it, so the player is told what stopped the switch."""
    digests = []
    for path in (one, other):
        try:
            digests.append(_digest(patcher_files.long_path(path)))      # deeper than 260 characters too
        except OSError as exc:
            raise SwitchError(f"Nothing was switched: {path} could not be read ({exc.strerror or exc}).") from exc
    return digests[0] == digests[1]


def _times(folder: Path) -> dict[str, tuple[Path, os.stat_result]]:
    found = {}
    for relative in files_in(folder):
        try:
            found[os.path.normcase(str(relative))] = (relative, patcher_files.long_path(folder / relative).stat())
        except OSError:
            continue
    return found


TIME_SLACK = 2.0        # seconds: a FAT or network folder keeps times this coarsely


class NewerSaves(NamedTuple):
    files: tuple[Path, ...]     # what Documents holds newer than the folder in use, relative, newest first
    newest: str                 # the date of the newest of them, "yyyy-mm-dd hh:mm"
    mixed: bool                 # the folder in use holds newer files too, so neither folder has the newest of all


def newer_fallback_saves(in_use: Path, documents_folder: Path) -> NewerSaves | None:
    r"""When the chosen save root could not be used, the companion lets the game save in Documents for that session
    (its log says so): a switch from the folder in use would leave those saves behind and copy older ones.  Compared
    file by file, so one village played later in the folder in use hides nothing (as the Virtual Families patchers
    do): a file counts when it is newer than, and different from, its namesake there, or has none there and was
    written after that folder was made (an older one was removed there since).  None when nothing counts.  `in_use`
    and `documents_folder` are <root>\LDW\<stem>."""
    import datetime
    if os.path.normcase(str(in_use)) == os.path.normcase(str(documents_folder)):
        return None
    here, there = _times(in_use), _times(documents_folder)
    made = None
    if here:
        info = patcher_files.long_path(in_use).stat()
        made = min(getattr(info, "st_birthtime", info.st_ctime), max(s.st_mtime for _r, s in here.values()))
    newer: list[tuple[float, Path]] = []
    mixed = False
    for key, (relative, info) in there.items():
        if key not in here:
            if made is None or info.st_mtime > made + TIME_SLACK:
                newer.append((info.st_mtime, relative))
            continue
        used, current = here[key]
        if abs(info.st_mtime - current.st_mtime) <= TIME_SLACK:
            continue
        if info.st_size == current.st_size and _same_content(documents_folder / relative, in_use / used):
            continue
        if info.st_mtime > current.st_mtime:
            newer.append((info.st_mtime, relative))
        else:
            mixed = True
    if not newer:
        return None
    # a file only the folder in use has, written since that folder was made (a village started there)
    mixed = mixed or any(key not in there and info.st_mtime > made + TIME_SLACK for key, (_r, info) in here.items())
    newer.sort(key=lambda item: (-item[0], str(item[1])))
    return NewerSaves(tuple(relative for _when, relative in newer),
                      datetime.datetime.fromtimestamp(newer[0][0]).strftime("%Y-%m-%d %H:%M"), mixed)


BACKUPS = "Save Folder Backups"
SWITCH_LOG = "VVFP Save Folder Switch Log.txt"
KEEP_COPIED = "copied"          # the files being copied from the folder in use replace the target's
KEEP_EXISTING = "existing"      # the target's own files stay; those are not copied


class SwitchError(SaveRootError):
    """A switch that could not finish: the choice file must not be written, and nothing is switched."""


def is_backup_folder(path: Path) -> bool:
    """Whether `path` is (or is inside) an LDW\\Save Folder Backups folder: never a live save folder."""
    parts = [part.casefold() for part in Path(path).parts]
    return any(a == LDW.casefold() and b == BACKUPS.casefold() for a, b in zip(parts, parts[1:]))


def backup_name_pattern(stem: str):
    """The names Save Folder Backups gives this game's backups: "<stem> <yyyy-mm-dd hh-mm>", " (n)" when taken."""
    import re
    return re.compile(re.escape(stem) + r" \d{4}-\d{2}-\d{2} \d{2}-\d{2}(?: \(\d+\))?", re.IGNORECASE)


def last_dot_name(exe: str | os.PathLike[str]) -> str:
    """The executable's name up to its LAST dot: the folder older companions (and older builds of some) used before
    every one cut at the first dot like the engine (native/shared/exe_stem.h)."""
    return Path(exe).stem


def inventory(ldw: Path, stem: str, exe: str | os.PathLike[str] | None = None,
              other_ldws=()) -> list[tuple[Path, Path]]:
    r"""Everything the game and the patcher keep for one copy under a save root's LDW folder (plan section 6, "What a
    switch copies"), as (path relative to LDW, the file):

    * LDW\<stem>: the saves and their slot backups (<prefix><N + 20>.ldw), the game's ldwLog.txt, the patcher's
      "Virtual Villagers Fun Patcher" folder (each save's Logs and Data: statistics, elders, the family tree, the
      retroactive logs, every .dat sidecar), the older "... Logs" / "... Data" layouts, Back Up Saves' Backups
      folder with its index, the Custom Island Event library, and anything else in it;
    * LDW\<the exe's name up to its last dot>, when that is another folder (older companions cut there);
    * LDW\Save Folder Backups\<stem> <date time>: the backups earlier switches made, from this LDW and from
      `other_ldws` (Documents' and every remembered root's), each name once.

    Nothing outside LDW depends on the save root: the patcher files folder and "Picture Studio Pictures" sit beside
    the executable and stay in use as they are."""
    ldw = Path(ldw)
    folders = [stem]
    if exe is not None:
        twin = last_dot_name(exe)
        if twin and twin.casefold() != stem.casefold():
            folders.append(twin)
    found: list[tuple[Path, Path]] = []
    seen: set[str] = set()

    def add(relative: Path, path: Path) -> None:
        key = os.path.normcase(str(relative))
        if key not in seen:
            seen.add(key)
            found.append((relative, path))

    for folder in folders:
        for relative in files_in(ldw / folder):
            add(Path(folder) / relative, ldw / folder / relative)
    pattern = backup_name_pattern(stem)
    roots = []
    for candidate in (ldw, *[Path(p) for p in other_ldws]):
        if os.path.normcase(str(candidate)) not in {os.path.normcase(str(r)) for r in roots}:
            roots.append(candidate)
    for root in roots:
        backups = patcher_files.long_path(root / BACKUPS)
        try:
            names = sorted(entry.name for entry in backups.iterdir() if entry.is_dir() and not is_link(entry))
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as exc:
            if root is not ldw:
                continue        # another root's older backups (a drive not connected now): not the folder in use
            raise SwitchError(f"Nothing was switched: {root / BACKUPS} could not be read "
                              f"({exc.strerror or exc}).") from exc
        for name in names:
            if pattern.fullmatch(name):
                for relative in files_in(root / BACKUPS / name):
                    add(Path(BACKUPS) / name / relative, root / BACKUPS / name / relative)
    return found


@dataclass
class SwitchPlan:
    r"""Moving a copy from the save root in use to another one (plan section 6): every file the game and the patcher
    keep for it (inventory), and which of them the target already holds.  Every path in `files`, `clashes` and
    `same` is relative to the new LDW folder (`destination.parent`), in the same layout as under the old one."""
    source: Path                # the folder in use: <root>\LDW\<stem>
    destination: Path           # the new one: <new root>\LDW\<stem>
    files: list[Path]           # what is copied (or, for a clash kept, left)
    clashes: list[Path]         # the target already holds a different file of that name
    backup: Path                # <new root>\LDW\Save Folder Backups\<stem> <yyyy-mm-dd hh-mm>
    origins: dict[str, Path] = field(default_factory=dict)     # normcase(relative) -> the file copied
    same: list[Path] = field(default_factory=list)              # the target already holds an identical copy

    def origin(self, relative: Path) -> Path:
        return self.origins[os.path.normcase(str(relative))]

    @property
    def target(self) -> Path:
        return self.destination.parent


@dataclass
class SwitchResult:
    copied: list[Path]
    kept: list[Path]            # the target's own files, kept (KEEP_EXISTING)
    backed_up: list[Path]       # the target's files of the same name, copied to `backup` first
    backup: Path | None
    same: list[Path] = field(default_factory=list)   # already there, identical: nothing to do


def _stamp(now) -> str:
    return now.strftime("%Y-%m-%d %H-%M")


def plan_switch(source: Path, destination: Path, now=None, exe: str | os.PathLike[str] | None = None,
                other_roots=()) -> SwitchPlan:
    r"""Everything the copy keeps is copied to the new save root (the owner, 2026-12-11: "anything that normally goes
    in the default saves folder gets copied to the "custom" one", and 2026-12-12: "how about existing files and
    backups and everythng? i want that too!"): see inventory.  `source` and `destination` are <root>\LDW\<stem>;
    `exe` names the copy (for the last-dot folder); `other_roots`: more save roots (Documents, the remembered ones)
    whose Save Folder Backups of this game come too."""
    import datetime
    now = now or datetime.datetime.now()
    source, destination = Path(source), Path(destination)
    stem = destination.name
    found = inventory(source.parent, stem, exe, [Path(r) / LDW for r in other_roots])
    target = destination.parent
    files: list[Path] = []
    clashes: list[Path] = []
    same: list[Path] = []
    origins: dict[str, Path] = {}
    for relative, path in found:
        origins[os.path.normcase(str(relative))] = path
        there = patcher_files.long_path(target / relative)
        if not there.exists():
            files.append(relative)
        elif there.is_file() and _same_content(path, target / relative):
            same.append(relative)
        else:
            files.append(relative)
            clashes.append(relative)
    planned = {os.path.normcase(str(relative.parts[1])) for relative in files
               if len(relative.parts) > 2 and relative.parts[0] == BACKUPS}
    backups = target / BACKUPS
    backup = backups / f"{stem} {_stamp(now)}"
    n = 2
    while patcher_files.long_path(backup).exists() or os.path.normcase(backup.name) in planned:
        backup = backups / f"{stem} {_stamp(now)} ({n})"
        n += 1
    return SwitchPlan(source, destination, files, clashes, backup, origins, same)


def _when(path: Path) -> str:
    import datetime
    try:
        return datetime.datetime.fromtimestamp(patcher_files.long_path(path).stat().st_mtime).strftime(
            "%Y-%m-%d %H:%M")
    except (OSError, ValueError, OverflowError):
        return "date unknown"


def clash_lines(plan: SwitchPlan, limit: int = 12) -> list[str]:
    """The files the target already holds, grouped by what they are (a file of the save folder, or a folder of
    files: one of the save folder's, the last-dot folder, Save Folder Backups), with the dates of both copies where
    they can be read."""
    stem = plan.destination.name.casefold()
    groups: dict[str, list[Path]] = {}
    for relative in plan.clashes:
        parts = relative.parts[1:] if relative.parts[0].casefold() == stem else relative.parts
        key = parts[0] if len(parts) > 1 else str(Path(*parts))
        groups.setdefault(key, []).append(relative)
    lines = []
    for key, members in groups.items():
        shown = members[0].parts[1:] if members[0].parts[0].casefold() == stem else members[0].parts
        if len(members) == 1 and str(Path(*shown)) == key:
            lines.append(f"{key}: being copied {_when(plan.origin(members[0]))}, "
                         f"already there {_when(plan.target / members[0])}")
        else:
            lines.append(f"{key}\\ ({len(members)} file{'s' if len(members) != 1 else ''})")
    if len(lines) > limit:
        lines = lines[:limit] + [f"...and {len(lines) - limit} more"]
    return lines


def _copy_verified(source: Path, destination: Path) -> None:
    """Copy one file through a temporary file beside the destination, then replace; the copy's size and SHA-256
    must match the source's."""
    import shutil
    source = patcher_files.long_path(source)
    destination = patcher_files.long_path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".vvfp-copy.tmp")
    try:
        shutil.copy2(source, temporary)
        os.replace(temporary, destination)
    finally:
        if temporary.exists():
            temporary.unlink()          # only ever our own half-written temporary file
    if _digest(source) != _digest(destination):
        raise OSError(f"the copy does not match the original ({destination.name})")


def switch_log(exe: str | os.PathLike[str], lines: list[str]) -> None:
    """Append to the copy's switch log in its patcher files folder (every switch, what was copied and kept)."""
    import datetime
    log = patcher_files.long_path(Path(exe).parent / patcher_files.PATCHER_FILES_FOLDER / SWITCH_LOG)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8", newline="\r\n") as handle:
            for line in lines:
                handle.write(f"{stamp}  {line}\n")
    except OSError:
        pass


def apply_switch(plan: SwitchPlan, keep: str = KEEP_COPIED, log=None) -> SwitchResult:
    """Copy the folder in use to the new one (the owner's "Ask each time", 2026-12-11):

    1. The target's files of the same name are first copied to `plan.backup` and verified (size and SHA-256).
    2. Every file is copied and verified; a file of the same name is replaced (KEEP_COPIED) or left as it is
       (KEEP_EXISTING).
    3. Only when everything verified may the caller write the choice file.  Any failure raises SwitchError naming
       what failed; the caller then writes nothing, so the game keeps the folder in use.

    Nothing is ever deleted: the folder in use is only read, and a replaced file's older copy is in the backup."""
    if keep not in (KEEP_COPIED, KEEP_EXISTING):
        raise ValueError(keep)
    log = log if log is not None else (lambda lines: None)
    log([f"Copy: {plan.source.parent} -> {plan.target}: {len(plan.files)} file(s) to copy, {len(plan.same)} "
         f"already there and identical, {len(plan.clashes)} already there and different "
         f"({'replaced by the copied ones' if keep == KEEP_COPIED else 'kept'})."])
    failed: list[str] = []
    backed_up: list[Path] = []
    for relative in plan.clashes:
        try:
            _copy_verified(plan.target / relative, plan.backup / relative)
            backed_up.append(relative)
        except OSError as exc:
            failed.append(f"{relative} (backup: {exc.strerror or exc})")
    if failed:
        log([f"Switch stopped: the backup of {len(failed)} file(s) failed: " + "; ".join(failed)])
        raise SwitchError(_failure("backing up the files already in the new folder", failed, plan))
    if backed_up:
        log([f"Backed up {len(backed_up)} file(s) of the new folder to {plan.backup}."])
    clashes = {os.path.normcase(str(p)) for p in plan.clashes}
    copied: list[Path] = []
    kept: list[Path] = []
    for relative in plan.files:
        if os.path.normcase(str(relative)) in clashes and keep == KEEP_EXISTING:
            kept.append(relative)
            continue
        try:
            _copy_verified(plan.origin(relative), plan.target / relative)
            copied.append(relative)
        except OSError as exc:
            failed.append(f"{relative} ({exc.strerror or exc})")
    if failed:
        log([f"Switch stopped: {len(failed)} file(s) failed to copy: " + "; ".join(failed)])
        raise SwitchError(_failure("copying", failed, plan))
    log([f"Copied and verified {len(copied)} file(s); kept {len(kept)} already there; {len(plan.same)} were "
         "already there and identical."])
    return SwitchResult(copied, kept, backed_up, plan.backup if backed_up else None, list(plan.same))


def _failure(what: str, failed: list[str], plan: SwitchPlan) -> str:
    shown = "\n".join(failed[:8]) + ("\n..." if len(failed) > 8 else "")
    return (f"The switch stopped while {what}, so the save folder was NOT changed: the game keeps using "
            f"{plan.source}.\n\n{shown}\n\nThe originals are untouched."
            + (f" The older copies of the files already in the new folder are in {plan.backup}."
               if patcher_files.long_path(plan.backup).exists() else ""))
