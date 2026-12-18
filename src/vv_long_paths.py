"""Paths of 260 characters or more in the save folders (the owner, 2026-11-20: "no path-too-long errors").

Windows refuses a path of 260 characters or more (MAX_PATH) unless the machine has long paths turned on
(LongPathsEnabled), which most players' machines do not.  A save folder can hold such paths all the same:
the copies older builds kept in "Copies Made Before Repairs" under their full names ("...\\Virtual Villagers
1 Parentage Records - Save 1.dat.before-parents-restore"), and every file of a Back Up Saves backup, one
"Backups\\Backup <date> (...)" folder deeper than the file it copies.  Nothing here renames or deletes them.

Every patcher read, write, listing or delete that can meet such a path goes through `extended`: Windows'
extended-length form ("\\\\?\\C:\\...", "\\\\?\\UNC\\server\\share\\..."), which every file API accepts at any
length whatever the setting.  `walk` lists a folder tree that way and hands back ordinary paths (shown to
the player, compared with other paths); `plain` takes the prefix off again.  Off Windows both are the path
itself."""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Callable, Iterable, Iterator, TypeVar

from patcher_files import long_path as extended   # `path` in the extended-length form   # noqa: F401
from patcher_files import plain_path as plain     # ...and without its prefix                # noqa: F401
from vv_recycle import is_link                    # a symbolic link or junction, never entered   # noqa: F401

LIMIT = 259                       # the longest path Windows takes without long paths turned on
T = TypeVar("T")


def too_long(path: os.PathLike | str) -> bool:
    """Would Windows refuse `path` (its absolute form) without long paths turned on?"""
    return len(os.path.abspath(os.fspath(plain(path)))) > LIMIT


def readable(path: os.PathLike | str) -> Path:
    """`path` as it is when Windows takes it, else its extended-length form: for code that reads or writes it
    with the plain file APIs (a backup's Long Paths folder can itself run past 259 characters)."""
    return extended(path) if too_long(path) else Path(path)


def exists(path: os.PathLike | str) -> bool:
    return extended(path).exists()


def is_file(path: os.PathLike | str) -> bool:
    return extended(path).is_file()


def is_dir(path: os.PathLike | str) -> bool:
    return extended(path).is_dir()


def stat(path: os.PathLike | str) -> os.stat_result:
    return os.stat(extended(path))


def lstat(path: os.PathLike | str) -> os.stat_result:
    return os.lstat(extended(path))


def read_bytes(path: os.PathLike | str) -> bytes:
    return extended(path).read_bytes()


def mtime(path: os.PathLike | str) -> float:
    return stat(path).st_mtime


def walk(root: os.PathLike | str, *, skip: Callable[[Path], bool] | None = None,
         errors: list[str] | None = None, link: Callable[[Path], bool] | None = None) -> Iterator[Path]:
    """Every file under `root`, at any depth and length, as an ordinary path under `root` as given;
    sorted by name within each folder.  A link or junction -- or what `link(path)` also calls one -- is
    never entered or listed; a folder `skip(path)` says is passed by.  A folder that cannot be listed is
    named in `errors` (when given) and passed by -- or, with no `errors` list, raises its OSError: never
    left out unsaid."""
    root = Path(root)
    base = os.fspath(extended(root))

    def listed(folder: str, shown: Path) -> Iterator[Path]:
        try:
            with os.scandir(folder) as scan:
                entries = sorted(scan, key=lambda e: e.name.casefold())
        except OSError as exc:
            if errors is None:
                raise
            errors.append(f"{shown} could not be listed ({exc.strerror or exc})")
            return
        for entry in entries:
            here = shown / entry.name
            try:
                linked = is_link(entry)
                folder_entry = entry.is_dir(follow_symlinks=False)
            except OSError as exc:
                if errors is None:
                    raise
                errors.append(f"{here} could not be examined ({exc.strerror or exc})")
                continue
            if linked or (link is not None and link(here)):
                continue
            if folder_entry:
                if skip is not None and skip(here):
                    continue
                yield from listed(os.path.join(folder, entry.name), here)
            else:
                yield here

    if not os.path.isdir(base):
        return
    yield from listed(base, root)


def folders(root: os.PathLike | str) -> list[Path]:
    """Every folder under `root` (not `root` itself), at any depth and length, deepest first, as ordinary paths
    under `root` as given: for removing the folders a copy, move or delete has emptied.  A link or junction is
    never entered or listed -- os.walk and Path.rglob enter a junction, and would empty (or loop through) a
    folder outside `root`.  A folder that cannot be listed is passed by (its own removal fails later anyway)."""
    root = Path(root)
    found: list[Path] = []

    def listed(folder: str, shown: Path) -> None:
        try:
            with os.scandir(folder) as scan:
                entries = list(scan)
        except OSError:
            return
        for entry in entries:
            try:
                if is_link(entry) or not entry.is_dir(follow_symlinks=False):
                    continue
            except OSError:
                continue
            found.append(shown / entry.name)
            listed(os.path.join(folder, entry.name), shown / entry.name)

    base = os.fspath(extended(root))
    if os.path.isdir(base) and not is_link(root):
        listed(base, root)
    return sorted(found, key=lambda p: -len(p.parts))


def links(root: os.PathLike | str) -> list[Path]:
    """Every link (junction or symbolic link, folder or file) under `root`, at any depth and length, as ordinary
    paths under `root` as given.  None is entered, so a link back to `root` cannot make the listing loop.  A folder
    that cannot be listed is passed by."""
    root = Path(root)
    found: list[Path] = []

    def listed(folder: str, shown: Path) -> None:
        try:
            with os.scandir(folder) as scan:
                entries = sorted(scan, key=lambda e: e.name.casefold())
        except OSError:
            return
        for entry in entries:
            here = shown / entry.name
            if is_link(entry):
                found.append(here)
                continue
            try:
                folder_entry = entry.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if folder_entry:
                listed(os.path.join(folder, entry.name), here)

    base = os.fspath(extended(root))
    if os.path.isdir(base):
        listed(base, root)
    return found


def real_key(path: os.PathLike | str) -> str:
    """Where `path` really is -- every link or junction on its way followed -- as Windows compares paths (without
    case), at any length: two paths with the same key are one file or folder.  OSError or ValueError when it
    cannot be resolved."""
    return os.path.normcase(plain(os.path.realpath(extended(path))))


def _key(path: os.PathLike | str, keys: dict | None) -> str:
    """real_key(path), worked out once per path in `keys` (when given), its OSError or ValueError too: each
    real_key is a file open (realpath), and with 1,000 logs those opens made a check three times slower."""
    if keys is None:
        return real_key(path)
    name = os.fspath(path)
    if name not in keys:
        try:
            keys[name] = real_key(path)
        except (OSError, ValueError) as exc:
            keys[name] = exc
    if isinstance(keys[name], Exception):
        raise keys[name]
    return keys[name]


def holds(root: os.PathLike | str, folder: os.PathLike | str, keys: dict | None = None) -> bool:
    """Is `root` -- any link or junction on its way followed -- `folder` itself or a folder that holds it?  A walk
    from such a root covers all of `folder` (its Backups too) or more.  Compared as Windows compares paths (without
    case), at any length; a path that cannot be resolved holds nothing.  `keys`, one dict passed to every call of
    one check, resolves each path once (_key)."""
    try:
        return Path(_key(folder, keys)).is_relative_to(Path(_key(root, keys)))
    except (OSError, ValueError):
        return False


def unique_by_real(items: Iterable[T], path: Callable[[T], os.PathLike | str] | None = None, *,
                   walked: bool = False) -> list[T]:
    """`items` in their order, each file or folder once: of the items whose paths (`path(item)`, or the item itself)
    are one file by real_key -- two log folders where one is a junction to the other, say -- only the first is
    kept.  A plan built from such a list never edits one file twice (each edit is worked out from one reading of
    the file, so a second would be applied to bytes it was not worked out for).  A path that cannot be resolved
    is compared as written.

    `walked`: every path is one `walk` listed, so none is a link and where it really is is where its folder
    really is, under its own name -- each folder is resolved once, not each file (the same keys)."""
    seen: set[str] = set()
    out: list[T] = []
    folders: dict = {}
    for item in items:
        where = item if path is None else path(item)
        try:
            if walked:
                folder, name = os.path.split(os.fspath(where))
                try:
                    key = os.path.join(_key(folder or os.curdir, folders), os.path.normcase(name))
                except (OSError, ValueError):
                    key = real_key(where)          # its folder cannot be resolved: the file itself, as before
            else:
                key = real_key(where)
        except (OSError, ValueError):
            key = os.path.normcase(os.path.abspath(os.fspath(where)))
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def makedirs(path: os.PathLike | str) -> None:
    os.makedirs(extended(path), exist_ok=True)


def unlink(path: os.PathLike | str) -> None:
    os.unlink(extended(path))


def rmtree(path: os.PathLike | str, onexc=None) -> None:
    if onexc is None:
        shutil.rmtree(extended(path))
    else:
        shutil.rmtree(extended(path), onexc=onexc)
