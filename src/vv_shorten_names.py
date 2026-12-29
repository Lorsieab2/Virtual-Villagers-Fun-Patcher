"""Repair Saves & Logs' "Shorten Long File Names..." (the owner, 2026-12-29: "for the patcher files in the
save folder use short filenames. I keep getting path too long errors").

Since v1.35.97 a new backup and a new copy made before a repair have short names (vv_save_backup "SHORT
NAMES", vv_repair_copies), but what an older build made kept its long name, and in a long save folder runs
past the 259 characters Windows takes: Explorer then refuses to copy, move or delete it.  Only when the
player presses the button, with the game closed, and after the list was shown:

  * a backup named "Backup <date>[ (n)][ (before ...)]" becomes "<yyyy-mm-dd hhmm>[ n]"; its date to the
    second, its order and its label go in "Backups Index.txt" first, so Restore Saves lists it as before;
  * a file still too long inside a backup goes in that backup's "Long Paths (Fun Patcher)" folder under a
    short name, its own place in "Long Paths Index.txt" first, so it is restored to its own place;
  * a copy made before a repair becomes "<short name>.bak<n>" straight in its Copies Made Before Repairs
    folder; the file it is a copy of, why, when and its older name go in "Copies Index.txt" first.

Everything is a rename on the same drive: no file's bytes or times change, nothing is deleted and nothing is
ever written over.  The index line is written BEFORE the rename: stopped between the two, the file is still
found under its older name, and a line for a file that is not there is passed by.  One that cannot be renamed
keeps its name and is reported; the others go on.  An
unfinished "Backup <date> ... INCOMPLETE" becomes "<yyyy-mm-dd hhmm> INCOMPLETE", as this build names one, with
no index line: it is still never offered.  The game's saves, the logs and the data files, folders the patcher
did not name and everything behind a link are left as they are."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import vv_long_paths as lp
import vv_repair_copies as copies
import vv_save_backup as backup
import vv_save_layout as layout

TITLE = "Shorten Long File Names"
R_LINKED = "a link: left as it is"
R_UNFINISHED = "not a backup Restore Saves lists: left as it is"

_INCOMPLETE = re.compile(
    r"^Backup (\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2})(?: \(\d+\))?(?: \(?before [^()]+\)?)? INCOMPLETE(?: \(\d+\))?$")
_BEFORE = re.compile(r"\.before-", re.I)
_BEFORE_MOVE = re.compile(r" \(before [^()]+\)(?:-\d+)?$", re.I)
_TRIES = re.compile(r"-\d{1,3}$")                   # a caller's "-2", "-3"; a date and time stays in the reason
_STAMP = re.compile(r"-(\d{8}-\d{6})(?:-\d{1,3})?$")


class ShortenError(Exception):
    """Nothing was changed; the message says why."""


@dataclass
class BackupItem:
    name: str                     # the folder's name now
    new: str                      # its short name (the same when it has one)
    when: datetime
    order: int
    label: str
    long: list[Path] = field(default_factory=list)      # the places still too long under the new name
    finished: bool = True         # False: an "INCOMPLETE" one, renamed with no index line


@dataclass
class CopyItem:
    old: Path                     # the copy now
    original: str                 # the file it is a copy of, relative to the save folder
    reason: str
    when: datetime


@dataclass
class Plan:
    folder: Path
    backups: list[BackupItem] = field(default_factory=list)
    copies: list[CopyItem] = field(default_factory=list)
    left: list[tuple[str, str]] = field(default_factory=list)        # (what, why), only what is too long

    @property
    def empty(self) -> bool:
        return not self.backups and not self.copies

    def key(self) -> tuple:
        """What the player was shown: the work done must be this and nothing else."""
        return ([(b.name, b.new, tuple(map(str, b.long))) for b in self.backups],
                [(str(c.old), c.original, c.reason) for c in self.copies])

    def describe(self) -> str:
        renamed = [b for b in self.backups if b.new != b.name]
        inside = [b for b in self.backups if b.long]
        out = [f"Save folder \"{self.folder.name}\"."]
        if renamed:
            out += ["", f"{len(renamed)} backup(s) get a short name. Restore Saves still lists each with its date "
                    "and its label:"]
            out += [f"  {b.name}\n    -> {b.new}" for b in renamed]
            if not all(b.finished for b in renamed):
                out.append("  (An INCOMPLETE one is a copy that stopped part-way: Restore Saves never lists it.)")
        if inside:
            out += ["", "Files still too long inside a backup get a short name in its "
                    f"\"{backup.LONG_PATHS}\" folder; a restore puts each back at its own place:"]
            out += [f"  {b.new}: {len(b.long)} file(s)" for b in inside]
        if self.copies:
            out += ["", f"{len(self.copies)} copy(ies) made before repairs get a short name "
                    f"(\"{copies.INDEX}\" beside them says which file each is a copy of):"]
            out += [f"  {_shown(self.folder, c.old)}\n    -> {copies.short_name(c.original.rpartition(chr(92))[2])}"
                    ".bak<number>" for c in self.copies]
        if self.left:
            out += ["", f"Too long and left as they are ({len(self.left)}), each with the reason:"]
            out += [f"  {what} -- {why}" for what, why in self.left]
        out += ["", "Files are only renamed: nothing in them changes, nothing is deleted and nothing is written "
                "over. The game's saves, the logs and the game's data files are not touched. An older patcher "
                "(before v1.35.97) does not list a backup with a short name."]
        return "\n".join(out)


@dataclass
class Result:
    backups: int = 0
    inside: int = 0
    copies: int = 0
    problems: list[str] = field(default_factory=list)


def _shown(folder: Path, path: Path) -> str:
    try:
        return str(Path(path).relative_to(folder))
    except ValueError:
        return str(path)


# ---------------------------------------------------------------------------
# What is renamed (reads only)
# ---------------------------------------------------------------------------


def _incomplete(name: str) -> datetime | None:
    """When an older build's backup that stopped part-way was made; None for any other name."""
    match = _INCOMPLETE.match(name)
    try:
        return datetime.strptime(match.group(1), "%Y-%m-%d %H-%M-%S") if match else None
    except ValueError:
        return None


def _plan_backups(folder: Path, out: Plan) -> None:
    root = folder / backup.BACKUPS_FOLDER
    if not lp.is_dir(root) or lp.is_link(root):
        return
    index = backup.backups_index(root)
    taken = set(index)
    found = []
    with os.scandir(lp.extended(root)) as scan:
        names = sorted(entry.name for entry in scan if entry.is_dir(follow_symlinks=False))
    taken.update(name.casefold() for name in names)
    for name in names:
        place = root / name
        entry = backup._backup_entry(index, name)
        stopped = _incomplete(name) if entry is None and not lp.is_link(place) else None
        if stopped is not None:
            new = next(n for n in (f"{backup.short_backup_name(stopped)}{backup.INCOMPLETE}" + ("" if k == 1 else f" ({k})")
                                   for k in range(1, 100000)) if n.casefold() not in taken)
            taken.add(new.casefold())
            out.backups.append(BackupItem(name, new, stopped, 1, "", finished=False))
            out.left += [(_shown(folder, p), R_UNFINISHED) for p in lp.walk(place, errors=[])
                         if lp.too_long(root / new / p.relative_to(place))]
            continue
        if entry is None or lp.is_link(place):
            why = R_LINKED if lp.is_link(place) else R_UNFINISHED
            if name.casefold() not in index:
                out.left += [(_shown(folder, p), why) for p in lp.walk(place, errors=[]) if lp.too_long(p)]
            continue
        found.append((entry[0], entry[1], name, entry[2]))
    for when, order, name, label in sorted(found):
        new = name
        if name.casefold() not in index:
            new = next(n for n in (backup.short_backup_name(when, k) for k in range(1, 100000))
                       if n.casefold() not in taken)
            taken.add(new.casefold())
        long = [place for place, at in sorted(backup.backup_contents(root / name).items(), key=lambda i: str(i[0]))
                if at == root / name / place and lp.too_long(root / new / place)]
        if new != name or long:
            out.backups.append(BackupItem(name, new, when, order, label, long))


def _split(name: str) -> tuple[str, str] | None:
    """(the file's name, the older build's suffix) of a copy's older name, None when it is not one."""
    at = _BEFORE.search(name) or _BEFORE_MOVE.search(name)
    return (name[:at.start()], name[at.start():]) if at is not None and at.start() else None


def _reason(suffix: str) -> str:
    """The suffix as the index says it (vv_repair_copies.reason_of), a date and time in it kept."""
    text = _BEFORE_MOVE.sub("", suffix) if _BEFORE.match(suffix) else suffix.strip()
    text = _TRIES.sub("", text)
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    return text.lstrip(".").strip()


def _when(path: Path, suffix: str) -> datetime:
    """When the copy was made: the date and time in its name, else when the file was created."""
    stamp = _STAMP.search(_BEFORE_MOVE.sub("", suffix))
    if stamp:
        try:
            return datetime.strptime(stamp.group(1), "%Y%m%d-%H%M%S")
        except ValueError:
            pass
    st = lp.stat(path)
    return datetime.fromtimestamp(getattr(st, "st_birthtime", st.st_ctime))


def _plan_copies(folder: Path, out: Plan) -> None:
    for root in copies._all_copies_folders(folder):
        # Never through a link: a rename would reach a file outside the save folder.
        if not lp.is_dir(root) or any(lp.is_link(p) for p in (root, *root.parents)
                                      if p != folder and p.is_relative_to(folder)):
            continue
        # The save's own folder ("Virtual Villagers Fun Patcher\\Save <S>") keeps its copies at their places in it;
        # the older layout's folder at their places in the save folder.
        base = root.parent.parent.relative_to(folder)
        indexed = {k.copy.name.casefold() for k in copies.entries(root)}
        for path in lp.walk(root, errors=[]):
            place = path.relative_to(root)
            if len(place.parts) == 1 and (path.name.casefold() in indexed
                                          or path.name.casefold() == copies.INDEX.casefold()):
                continue
            split = _split(path.name)
            if split is None:
                if lp.too_long(path):
                    out.left.append((_shown(folder, path), "its name does not say what it is a copy of"))
                continue
            original = str(base / place.with_name(split[0]))
            try:
                target = copies.copies_folder(folder, folder / original)
            except ValueError:
                target = None
            if target != root:
                if lp.too_long(path):
                    out.left.append((_shown(folder, path), "the file it is a copy of cannot be told"))
                continue
            out.copies.append(CopyItem(path, original, _reason(split[1]), _when(path, split[1])))
    out.copies.sort(key=lambda c: (c.when, str(c.old).casefold()))


def plan(folder: Path) -> Plan:
    """Every backup and copy the button renames, and everything too long that it leaves, with the reason."""
    out = Plan(Path(folder))
    _plan_backups(out.folder, out)
    _plan_copies(out.folder, out)
    return out


# ---------------------------------------------------------------------------
# Renaming
# ---------------------------------------------------------------------------


def _rename(old: Path, new: Path) -> None:
    """Never over anything: os.rename refuses a name in use on Windows, and is asked first elsewhere."""
    if os.path.lexists(lp.extended(new)):
        raise FileExistsError(f"{new.name} is already there")
    os.rename(lp.extended(old), lp.extended(new))


def _drop_empty(folder: Path, top: Path) -> None:
    """The folders a rename left empty, up to `top` (kept)."""
    while folder != top and folder.is_relative_to(top):
        try:
            os.rmdir(lp.extended(folder))
        except OSError:
            return
        folder = folder.parent


def _shorten_inside(place: Path, long: list[Path], result: Result) -> None:
    """The files of the backup `place` still too long, into its Long Paths folder."""
    store = place / backup.LONG_PATHS
    index = lp.extended(store / backup.LONG_PATHS_INDEX)
    lp.makedirs(store)
    try:
        used = [line.partition("\t")[0] for line in index.read_bytes().decode("utf-8", "replace").splitlines()]
    except FileNotFoundError:
        used = []
    used += os.listdir(lp.extended(store))
    number = max((int(m.group()) for m in (re.match(r"\d+", name) for name in used) if m), default=0)
    for relative in long:
        number += 1
        stored = backup._long_path_name(number, relative.name)
        try:
            if backup._own_place(str(relative)) is None:
                raise OSError("its place could not be written in the index")
            with open(index, "ab") as handle:
                handle.write(f"{stored}\t{relative}\r\n".encode("utf-8"))
            _rename(place / relative, store / stored)
        except OSError as exc:
            result.problems.append(f"{place.name}\\{relative}: {exc.strerror or exc}")
            continue
        result.inside += 1
        _drop_empty((place / relative).parent, place)


def _shorten_backup(folder: Path, item: BackupItem, result: Result) -> None:
    root = folder / backup.BACKUPS_FOLDER
    place = root / item.new
    if item.new != item.name:
        try:
            if item.finished:
                backup.note_in_backups_index(root, item.new, backup.KIND_BACKUP, item.when, item.order, item.label)
        except OSError as exc:
            result.problems.append(f"{item.name}: {exc.strerror or exc}")
            return
        try:
            _rename(root / item.name, place)
        except OSError as exc:
            if item.finished:
                backup._forget_in_backups_index(root, item.new)
            result.problems.append(f"{item.name}: {exc.strerror or exc}")
            return
        result.backups += 1
    if item.long:
        try:
            _shorten_inside(place, item.long, result)
        except OSError as exc:
            result.problems.append(f"{item.new}: {exc.strerror or exc}")


def _shorten_copy(folder: Path, item: CopyItem, result: Result) -> None:
    root = copies.copies_folder(folder, folder / item.original)
    try:
        new = copies.new_copy(folder, folder / item.original, "", item.when, was=item.old.name, reason=item.reason)
        _rename(item.old, new)
    except OSError as exc:
        result.problems.append(f"{_shown(folder, item.old)}: {exc.strerror or exc}")
        return
    result.copies += 1
    _drop_empty(item.old.parent, root)


def shorten(folder: Path, processes=None, *, confirmed: Plan) -> Result:
    """Rename what `confirmed` -- the plan the player was shown -- lists.  ShortenError, and nothing changed,
    while the game runs or when the save folder changed since."""
    folder = Path(folder)
    if backup.running_game_count(folder, processes):
        raise ShortenError(f"{backup.game_exe_name(folder)} is running. Quit the game first (from its own menu), "
                           "then try again. Nothing was changed.")
    work = plan(folder)
    if work.key() != confirmed.key():
        raise ShortenError("The save folder changed since the list was made, so nothing was changed. "
                           "Press the button again.")
    result = Result()
    for item in work.backups:
        _shorten_backup(folder, item, result)
    for item in work.copies:
        _shorten_copy(folder, item, result)
    return result
