"""The Recycle Bin: every patcher delete goes there, never a hard delete (the Translations window's Delete...,
a translation install replacing its older-layout file, the Custom Island Event Library's Delete and Delete Player
Slot).  Windows' shell call is SHFileOperationW with FO_DELETE and FOF_ALLOWUNDO, one call for every path.

A path too long for the Recycle Bin (260 characters or more, see RECYCLE_BIN_PATH_LIMIT), where Windows could
delete it for good instead, is never sent: it is left where it is, logged, and handed back to the caller to name
to the player (refused_message).  A drive with no Recycle Bin refuses the whole call before anything is deleted.

Standard library only: the Copy Player Slot window, Delete Player Slot and the translations all import it.
"""
from __future__ import annotations

import logging
import os
import stat
import threading
from pathlib import Path

_LONG_PREFIX = "\\\\?\\"
_LONG_UNC_PREFIX = "\\\\?\\UNC\\"


def _windows_length(text: str) -> int:
    """The length Windows counts: UTF-16 units (a character outside the BMP takes two), as
    patcher_files.windows_length."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def _long_path(path) -> Path:
    """``path`` in Windows' extended-length form, which every file API takes at any length (as
    patcher_files.long_path); unchanged off Windows and when already prefixed."""
    if os.name != "nt":
        return Path(path)
    text = os.fspath(path)
    if text.startswith(_LONG_PREFIX) or text.startswith("\\\\.\\"):
        return Path(text)
    text = os.path.abspath(text)
    if text.startswith("\\\\"):
        return Path(_LONG_UNC_PREFIX + text[2:])
    return Path(_LONG_PREFIX + text)


FILE_ATTRIBUTE_REPARSE_POINT = 0x400
REPARSE_TAG_NAME_SURROGATE = 0x20000000         # IsReparseTagNameSurrogate: the item stands for another path


def is_link(item) -> bool:
    """Is ``item`` (a path, or an os.DirEntry from a scan) a link: a symbolic link or junction, which no copy, move,
    backup, delete or listing walk ever enters or copies through?  This is the patcher's ONE link test
    (vv_long_paths.is_link and vv_save_backup._is_link are this function); it lives here because this module is
    standard library only, so every module may import it.

    On Windows it is any reparse point whose tag is a name surrogate -- a junction (mount point), a symbolic link,
    any other item that stands for another path.  Python's own tests miss a junction (os.path.islink,
    Path.is_symlink) and os.walk and Path.rglob enter one, so a walk could leave the folder or loop forever.  A
    reparse point that is not a name surrogate -- OneDrive's and other cloud placeholder files and folders -- is
    the item itself and is copied like any other.  Without those fields (off Windows) it is os.path.islink's
    answer.  Any length (the extended-length form).  An item that cannot be examined (gone since it was listed)
    is not a link: there is nothing to follow."""
    try:
        if isinstance(item, os.DirEntry):
            found = item.stat(follow_symlinks=False)
        else:
            found = os.lstat(_long_path(item))
    except OSError:
        return False
    attributes = getattr(found, "st_file_attributes", None)
    tag = getattr(found, "st_reparse_tag", None)
    if attributes is None or tag is None:
        return stat.S_ISLNK(found.st_mode)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT) and bool(tag & REPARSE_TAG_NAME_SURROGATE)


class RecycleBinUnavailable(OSError):
    """The file cannot go to the Recycle Bin (none on that drive, or Windows refused): it is left in place."""


_log = logging.getLogger(__name__)

# Paths too long for the Recycle Bin.  SHFileOperationW reads pFrom as a list of NUL-terminated paths ended by a
# second NUL, and the shell handles each path in a MAX_PATH buffer: 260 UTF-16 units INCLUDING the terminating
# NUL.  So a path of 260 units or more does not fit, and Windows may then delete it for good instead of
# recycling it -- silently, with FOF_NOCONFIRMATION.  The rule, exactly: a path is refused when
#     _windows_length(recycle_bin_path(path)) >= RECYCLE_BIN_PATH_LIMIT
# where recycle_bin_path is the very string _shell_recycle puts in pFrom (absolute, resolved) and the length is
# counted in UTF-16 units as the buffer counts them (a character outside the BMP takes two).  A folder is sent
# whole and everything in it goes into the Recycle Bin too, so a folder is also refused when any path inside
# it (its pFrom path + "\" + the path below it) reaches the limit, or when it cannot be listed to check.  A
# refused path is left where it is: never deleted any other way.
RECYCLE_BIN_PATH_LIMIT = 260                     # MAX_PATH, the terminating NUL included
REFUSED_LISTED = 25                              # refused paths named in a message; the rest are counted

# The owner: everything is logged in FILES.  Each refused path is also written, with the date and time and what
# was being deleted, to "VVFP Recycle Log.txt" in the patcher's own folder where the delete happened -- made only
# when something is refused, appended to, UTF-8, one line a path (as "VVFP Save Folder Switch Log.txt" is).  None
# of these deletes is in a game copy, so its "Virtual Villagers Fun Patcher Files" folder does not apply:
#   * in a save folder (Delete Player Slot, the Custom Island Event Library): "<save folder>\Virtual Villagers Fun
#     Patcher\", the patcher's own folder there (save_folder_recycle_log);
#   * a translation (install, Delete...): the patcher's own "Installed translations" folder
#     (vv_translations.translations_recycle_log; its files are read only from the vv<N> folders inside).
RECYCLE_LOG = "VVFP Recycle Log.txt"
SAVE_FOLDER_OWN = "Virtual Villagers Fun Patcher"   # vv_save_layout.SAVES, named here to stay standard-library only


def save_folder_recycle_log(save_folder) -> Path:
    """The Recycle Log of a save folder: in the patcher's own folder there."""
    return Path(save_folder) / SAVE_FOLDER_OWN / RECYCLE_LOG


def _write_recycle_log(log_file, context: str, refused: list[Path]) -> None:
    """Each refused full path, a line each, appended to ``log_file``.  A log that cannot be written is passed
    by: the console warning has been given, and the recycle goes on."""
    import datetime  # noqa: PLC0415
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        log = _long_path(log_file)
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8", newline="\r\n") as handle:
            for path in refused:
                handle.write(f"{stamp}  {context or 'Recycle Bin'}: left in place, too long for the Recycle Bin: "
                             f"{recycle_bin_path(path)}\n")
    except Exception as exc:                     # noqa: BLE001 -- never let the log stop the recycle
        _log.warning("The Recycle Log %s could not be written (%s)", log_file, exc)


def recycle_bin_path(path) -> str:
    """The pFrom entry the Recycle Bin call hands Windows for ``path``."""
    return str(Path(path).resolve())


def _too_long_inside(folder: str) -> bool:
    """Does any path inside ``folder`` (its pFrom entry) reach the limit, or can a folder in it not be listed?
    Links and junctions are not entered: the Recycle Bin moves the link, not what it points to."""
    room = RECYCLE_BIN_PATH_LIMIT - _windows_length(folder)
    pending = [(os.fspath(_long_path(folder)), 0)]
    while pending:
        here, used = pending.pop()
        try:
            with os.scandir(here) as scan:
                entries = list(scan)
        except OSError:
            return True
        for entry in entries:
            below = used + 1 + _windows_length(entry.name)          # "\" + the name
            if below >= room:
                return True
            try:
                if not is_link(entry) and entry.is_dir(follow_symlinks=False):
                    pending.append((entry.path, below))
            except OSError:
                return True
    return False


def too_long_for_recycle_bin(path) -> bool:
    """Would ``path`` -- or, for a folder, anything in it -- be too long for the Recycle Bin (see above)?"""
    entry = recycle_bin_path(path)
    if _windows_length(entry) >= RECYCLE_BIN_PATH_LIMIT:
        return True
    return os.path.isdir(_long_path(entry)) and _too_long_inside(entry)


def refused_message(refused, show=str) -> str:
    """What the player is told about the paths ``recycle`` refused: up to REFUSED_LISTED of them, each as
    ``show`` gives it, then "...and N more"."""
    lines = [f"  {show(p)}" for p in refused[:REFUSED_LISTED]]
    if len(refused) > REFUSED_LISTED:
        lines.append(f"  ...and {len(refused) - REFUSED_LISTED} more")
    return (f"{len(refused)} path(s) were too long for the Recycle Bin ({RECYCLE_BIN_PATH_LIMIT} characters or "
            "more, where Windows could delete them for good instead), so they were left where they are:\n"
            + "\n".join(lines))


# Drives already seen to have a Recycle Bin in this run (fixed drives only: a removable or network drive can be
# swapped under the same letter, so it is asked again every time).  SHQueryRecycleBinW adds up the whole Recycle
# Bin, so it takes a noticeable time -- the owner (2026-11-25): Delete Player Slot asked it once PER FILE, about a
# third of a second each, minutes for a slot of a thousand files.  Now: once per drive per call, and a fixed
# drive once per run.
_recycle_bin_roots: set[str] = set()
_recycle_bin_lock = threading.Lock()         # one question at a time: a check already asking is waited for
DRIVE_FIXED = 3


def _drive_is_fixed(root: str) -> bool:
    import ctypes  # noqa: PLC0415
    try:
        return ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(root)) == DRIVE_FIXED
    except (AttributeError, OSError):
        return False


def _drive_root(path) -> str:
    return (os.path.splitdrive(str(path))[0] + "\\").casefold()


def _check_recycle_bins(shell32, paths) -> None:
    """Raises RecycleBinUnavailable when the drive of any of ``paths`` has no Recycle Bin (SHQueryRecycleBinW
    fails): each drive asked once, a fixed drive once per run."""
    import ctypes  # noqa: PLC0415
    from ctypes import wintypes  # noqa: PLC0415

    class SHQUERYRBINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]

    query = shell32.SHQueryRecycleBinW
    query.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(SHQUERYRBINFO)]
    query.restype = ctypes.c_long
    with _recycle_bin_lock:
        for root in dict.fromkeys(_drive_root(path) for path in paths):
            if root in _recycle_bin_roots:
                continue
            info = SHQUERYRBINFO()
            info.cbSize = ctypes.sizeof(SHQUERYRBINFO)
            result = query(root, ctypes.byref(info))
            if result != 0:
                raise RecycleBinUnavailable(
                    f"the drive {root.upper()} has no Recycle Bin (Windows error 0x{result & 0xFFFFFFFF:08X})")
            if _drive_is_fixed(root):
                _recycle_bin_roots.add(root)


def prepare_recycle_bin(path) -> threading.Thread | None:
    """Ask, off the main thread, whether the drive of ``path`` has a Recycle Bin, so the question is already
    answered when the files are sent (Delete Player Slot asks it while the player reads the list).  Only
    reads; a drive with no Recycle Bin is still refused when the files are sent."""
    if os.name != "nt" or _drive_root(path) in _recycle_bin_roots:
        return None

    def ask() -> None:
        import ctypes  # noqa: PLC0415
        try:
            _check_recycle_bins(ctypes.WinDLL("shell32"), [path])
        except OSError:
            pass                                 # said again, and refused, when the files are sent

    thread = threading.Thread(target=ask, name="Recycle Bin check", daemon=True)
    thread.start()
    return thread


def _shell_recycle(paths: list[Path]) -> None:
    """SHFileOperationW(FO_DELETE) with FOF_ALLOWUNDO: the files go to the Recycle Bin, every path in ONE call.
    Raises RecycleBinUnavailable, and deletes nothing, when a drive has no Recycle Bin (SHQueryRecycleBinW
    fails, asked once per drive) -- Windows would otherwise delete them for good.  FOF_WANTNUKEWARNING makes
    Windows ask rather than destroy a file it cannot recycle.  A path too long for the Recycle Bin (see
    RECYCLE_BIN_PATH_LIMIT; `recycle` leaves those out) refuses the whole call before Windows is asked."""
    import ctypes  # noqa: PLC0415
    from ctypes import wintypes  # noqa: PLC0415

    if os.name != "nt":
        raise RecycleBinUnavailable("the Recycle Bin needs Windows")
    entries = [recycle_bin_path(p) for p in paths]
    if any(_windows_length(e) >= RECYCLE_BIN_PATH_LIMIT for e in entries):
        raise RecycleBinUnavailable(
            f"a path is {RECYCLE_BIN_PATH_LIMIT} characters or more, too long for the Recycle Bin")
    shell32 = ctypes.WinDLL("shell32")

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_wchar_p),
                    ("pTo", ctypes.c_wchar_p), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.c_wchar_p)]

    _check_recycle_bins(shell32, paths)
    FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI, FOF_WANTNUKEWARNING = (
        3, 0x4, 0x10, 0x40, 0x400, 0x4000)
    op = SHFILEOPSTRUCTW()
    op.wFunc = FO_DELETE
    op.pFrom = "\0".join(entries) + "\0\0"
    op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI | FOF_WANTNUKEWARNING
    operation = shell32.SHFileOperationW
    operation.argtypes = [ctypes.POINTER(SHFILEOPSTRUCTW)]
    operation.restype = ctypes.c_int
    result = operation(ctypes.byref(op))
    if result != 0 or op.fAnyOperationsAborted:
        raise RecycleBinUnavailable(
            f"Windows could not move the files to the Recycle Bin (error 0x{result & 0xFFFF:X})")


def recycle(paths, *, shell=None, log_file=None, context: str = "") -> list[Path]:
    """Every path to the Recycle Bin (never a hard delete), in one call; `shell` replaces the Windows call in
    tests.  A path too long for the Recycle Bin (see RECYCLE_BIN_PATH_LIMIT) is left out, left where it is and
    logged with its full path -- on the console, and with `context` (what was being deleted) in `log_file` (see
    RECYCLE_LOG) when one is given; the others still go.  Returns the paths left out (refused_message tells the
    player); raises OSError when the others cannot all go."""
    paths = [Path(p) for p in paths]
    refused, send = [], []
    for path in paths:
        (refused if too_long_for_recycle_bin(path) else send).append(path)
    for path in refused:
        _log.warning("Left in place, too long for the Recycle Bin: %s", recycle_bin_path(path))
    if refused and log_file is not None:
        _write_recycle_log(log_file, context, refused)
    if send:
        (shell or _shell_recycle)(send)
    return refused
