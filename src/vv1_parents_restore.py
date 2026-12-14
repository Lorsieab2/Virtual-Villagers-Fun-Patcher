"""Restore A New Home's parents from the copies the patcher kept of its parentage file.

A New Home keeps no parents in its save: "VVFP VV1 Parentage.dll" keeps them in
"Virtual Villagers 1 Parentage Records - Save <n>.dat" (native/vv1_parentage/vv1_parentage.c:
a 12-byte 'VP02' header, 256 roster occupants of 36 bytes, 256 entries of 92 bytes).  v1.35.66 and
v1.35.67 could write an empty table over that file (the title screen's seeded founders, fixed in
v1.35.68), and the Births log can give back only the parents of villagers whose Birth record still
matches their name and looks: a villager whose looks changed since birth (an island event, Change
Appearance) and the dead have their parents only in the file.

Every copy the patcher made of the file -- before each repair ("<name>.before-...", beside it or in
"Copies Made Before Repairs"), a file set aside ("<name>.unreadable-...", "<name>.another-village-...")
-- is read, newest first, and for each villager the file now names with NO parents at all, the newest
copy that names parents for that villager (gender, family number and name, the companion's own
identity) gives them back.  It only ever adds:

  - an entry that has any parent now is never changed (a newer real change wins);
  - a pregnancy's expected father is never touched;
  - a villager the file no longer names (dead and dropped by an older build) comes back as a departed
    entry in a free record, or -- every record in use, a village at the 256 cap -- on the file's
    departed list, which has room for every villager who ever lived, so the logs and the family tree
    keep their parents;
  - a copy is a source only when it is THIS village's: a strict majority of the smaller roster is found in\n    both (an ".another-village-..." copy is often a different village that was in the slot);\n  - two villagers who share the identity in the file or in a copy are left alone, never guessed;
  - a copy whose parents disagree with the villager's own Birth record (same name and looks) is not
    used for them: that is a contradiction the player decides (Check Saves & Logs lists it).

Refused while the game runs.  The save folder is backed up first, the file is copied into Copies Made
Before Repairs, and a Repair record goes into the Repairs Made log."""
from __future__ import annotations

import os
import re
import struct
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import vv_log_tools as tools
import vv_long_paths as lp
import vv_repair_copies as repair_copies
import vv_save_backup
import vv_save_layout as layout
from vv_game_text import GAME_TEXT  # the games' bytes: Windows-1252, every byte kept
from vv_not_kept import is_not_kept

MAGIC = b"VP02"
HEADER = 12
OCCUPANT = 36
ENTRY = 92
COUNT = 256
SIZE = HEADER + COUNT * OCCUPANT + COUNT * ENTRY
NAME = 28
COPY_SUFFIX = ".before-parents-restore"
# The departed list after the 256 entries (native/vv1_parentage/vv1_parentage.c g_departed): 'VPD1', a
# count, then that many entries of the departed villager as the roster named them (36 bytes) and their
# entry (92 bytes) -- the room every villager who ever lived has, a village at the 256 cap included.  A
# file with nobody on it has no list at all (the earlier builds' file, byte for byte).
DEPARTED_MAGIC = b"VPD1"
DEPARTED = OCCUPANT + ENTRY
DEPARTED_MAX = 1_000_000


def departed_list(data: bytes) -> list[bytes] | None:
    """The departed list of a parentage file's bytes: its 128-byte entries ([] when the file has none),
    or None when what follows the 256 entries is not a list the companion wrote."""
    tail = bytes(data[SIZE:])
    if not tail:
        return []
    if len(tail) < 8 or tail[:4] != DEPARTED_MAGIC:
        return None
    count = struct.unpack_from("<I", tail, 4)[0]
    if not 0 < count <= DEPARTED_MAX or len(tail) != 8 + count * DEPARTED:
        return None
    return [tail[8 + k * DEPARTED:8 + (k + 1) * DEPARTED] for k in range(count)]


class RestoreError(Exception):
    pass


def file_name(slot: int) -> str:
    return f"Virtual Villagers 1 Parentage Records - Save {slot}.dat"


def parents_path(folder: Path, slot: int) -> Path:
    """The file the companion reads and writes (native vv1_parents_path): "Parents (A New Home)" or
    an older build's "Parentage Records", whichever holds it; else the loose name in the Data folder."""
    folder = Path(folder)
    found = layout.route(folder, f"{layout.DATA}\\{layout.PARENTS_VV1}\\{file_name(slot)}")
    if found.is_file():
        return found
    loose = folder / layout.DATA / file_name(slot)
    return loose if loose.is_file() else found


def _cstr(buf: bytes, at: int) -> str:
    return bytes(buf[at:at + NAME]).split(b"\0", 1)[0].decode(GAME_TEXT)


@dataclass
class Table:
    """The file: its 256 records (indices 0..255) and its departed list (indices 256 on)."""
    data: bytearray
    departed: list[bytes] = field(default_factory=list)

    def size(self) -> int:
        return COUNT + len(self.departed)

    def _occ(self, i: int) -> tuple[bytes | bytearray, int]:
        return (self.data, HEADER + i * OCCUPANT) if i < COUNT else (self.departed[i - COUNT], 0)

    def _ent(self, i: int) -> tuple[bytes | bytearray, int]:
        return (self.data, HEADER + COUNT * OCCUPANT + i * ENTRY) if i < COUNT else (self.departed[i - COUNT],
                                                                                        OCCUPANT)

    def occupant(self, i: int) -> tuple[int, int, int, int, int, str]:
        d, o = self._occ(i)
        return d[o], d[o + 1], d[o + 2], d[o + 3], struct.unpack_from("<i", d, o + 4)[0], _cstr(d, o + 8)

    def identity(self, i: int) -> tuple[str, int, int] | None:
        gender, _dep, _h, _b, scalar, name = self.occupant(i)
        return (name, gender, scalar) if gender in (1, 2) else None

    def entry_at(self, i: int) -> int:
        return HEADER + COUNT * OCCUPANT + i * ENTRY

    def parents(self, i: int) -> bytes:
        """The father and mother: looks bytes 0..3 and the two names; never the stash."""
        d, e = self._ent(i)
        return bytes(d[e:e + 4]) + bytes(d[e + 8:e + 8 + 2 * NAME])

    def has_parents(self, i: int) -> bool:
        return any(self.parents(i))

    def names(self, i: int) -> tuple[str, str]:
        d, e = self._ent(i)
        return _cstr(d, e + 8), _cstr(d, e + 8 + NAME)

    def looks(self, i: int) -> tuple[int, int]:
        _g, _d, h, b, _s, _n = self.occupant(i)
        return h - 1, b - 1                                # stored + 1; 0 (-1 here) = not recorded

    def put_parents(self, i: int, parents: bytes) -> None:
        if i >= COUNT:
            raise ValueError("an entry of the departed list is never changed")
        e = self.entry_at(i)
        self.data[e:e + 4] = parents[:4]
        self.data[e + 8:e + 8 + 2 * NAME] = parents[4:]

    def empty_record(self, i: int) -> bool:
        e = self.entry_at(i)
        o = HEADER + i * OCCUPANT
        return not any(self.data[o:o + OCCUPANT]) and not any(self.data[e:e + ENTRY])

    def add_departed(self, occupant: bytes, parents: bytes) -> int:
        """A departed villager's parents on the departed list, as the companion puts them there
        (vv1_departed_add): the roster's 36 bytes with departed set, and an entry naming the father
        and the mother.  Never twice: an identical entry already there is the one returned."""
        item = bytearray(DEPARTED)
        item[:OCCUPANT] = occupant[:OCCUPANT]
        item[1] = 1                                        # departed
        item[OCCUPANT:OCCUPANT + 4] = parents[:4]
        item[OCCUPANT + 8:OCCUPANT + 8 + 2 * NAME] = parents[4:4 + 2 * NAME]
        for k, have in enumerate(self.departed):
            if bytes(have) == bytes(item):
                return COUNT + k
        self.departed.append(bytes(item))
        return COUNT + len(self.departed) - 1

    def to_bytes(self) -> bytes:
        out = bytes(self.data[:SIZE])
        if self.departed:
            out += DEPARTED_MAGIC + struct.pack("<I", len(self.departed)) + b"".join(self.departed)
        return out


def read_table(path: Path, slot: int, strict: bool = True) -> Table | None:
    """The slot's parentage file, or None when it is not one.  `strict` False (a copy read only as a
    source): a departed list that is not the companion's is left out and the 256 records still read."""
    try:
        data = lp.read_bytes(path)
    except OSError:
        return None
    if len(data) < SIZE or data[:4] != MAGIC or struct.unpack_from("<I", data, 8)[0] != slot:
        return None
    departed = departed_list(data)
    if departed is None:
        if strict:
            return None
        departed = []
    return Table(bytearray(data[:SIZE]), departed)


def copies(folder: Path, slot: int) -> list[Path]:
    """Every copy of the slot's file the patcher made, newest first."""
    folder = Path(folder)
    stem = file_name(slot) + "."
    out = []
    # The older layout's Data folder, and the save's own "Virtual Villagers Fun Patcher\Save <slot>\Data"
    # (src/vv_save_layout.py).
    for data in (folder / layout.DATA, folder / layout.save_root(slot) / layout.SAVE_DATA):
        # Any length (vv_long_paths): an older build's copy can run past 259 characters.
        for path in lp.walk(data):
            if path.name.startswith(stem) and not path.name.endswith(".tmp"):
                out.append(path)
    # This build's copies: short names ("Parentage Records - Save 1.dat.bak1"), the index naming the file.
    out += [k.copy for k in repair_copies.all_kept(folder)
            if Path(k.original.replace("\\", "/")).name.casefold() == file_name(slot).casefold()]
    out.sort(key=lp.mtime, reverse=True)
    return out


@dataclass
class Restored:
    name: str
    father: str
    mother: str
    source: str
    departed: bool = False


@dataclass
class Plan:
    path: Path
    original: bytes
    table: Table
    restored: list[Restored] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    ambiguous: list[str] = field(default_factory=list)
    no_room: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        out = []
        for r in self.restored:
            what = "a departed villager's parents kept" if r.departed else "parents restored"
            out.append(f"{r.name}: {what} -- father {r.father or '(unknown)'}, mother {r.mother or '(unknown)'} "
                       f"(from {r.source})")
        out += [f"Not restored (the copy and the Births log disagree, so nothing is guessed): {c}"
                for c in self.conflicts]
        out += [f"Not restored (two villagers share the name, family and gender): {a}" for a in self.ambiguous]
        out += [f"Not restored (a villager who passed away, and every record of the parentage file is in use, "
                f"so there is no room to keep their parents): {n}" for n in self.no_room]
        return out


def _log_files(folder: Path, pattern: str) -> list[Path]:
    """Every file matching `pattern` under the older layout's Logs folder, then under each save's own
    "Virtual Villagers Fun Patcher\\Save <S>\\Logs" (src/vv_save_layout.py), each file once.

    Never through a link below a root (lp.walk): rglob enters a junction, so a junction back to the logs would
    loop, and one to another village's logs would have its records steer the parents written into this save.
    A root that, links followed, is the game folder or holds it (lp.holds) is passed by: every file under it
    would be read as a log.  A file two roots reach (one a junction to the other) is listed once
    (lp.unique_by_real)."""
    roots = [Path(folder) / layout.LOGS] + [Path(folder) / layout.save_root(s) / layout.SAVE_LOGS
                                             for s in layout.SLOTS]
    walked = [path for root in roots if root.is_dir() and not lp.holds(root, folder)
              for path in sorted(p for p in lp.walk(root, errors=[]) if p.match(pattern))]
    return lp.unique_by_real(walked)


def _births_log_parents(folder: Path, slot: int) -> dict[tuple[str, int, int], set[tuple[str, str]]]:
    """(child name, head, body) -> the (father, mother) names its Birth records give, for this slot's
    village (every numbered file of A New Home's Births and Conceptions log)."""
    out: dict[tuple[str, int, int], set[tuple[str, str]]] = {}
    for path in _log_files(folder, "Virtual Villagers 1 Births and Conceptions Log *.txt"):
        if not path.is_file() or not re.search(r"Log \d+\.txt$", path.name):
            continue
        try:
            text = path.read_bytes().decode(GAME_TEXT)
        except OSError:
            continue
        ours = False
        for block in re.split(r"\r?\n\s*\r?\n", text):
            lines = block.strip("\r\n").splitlines()
            for ln in lines:
                if ln.startswith("Village:"):
                    ours = ln.rstrip().endswith(f"(Save {slot})")
            heads = [ln for ln in lines if ln and not ln.startswith(" ") and not ln.startswith("Village:")]
            if not ours or not heads or not re.match(r"^Birth( \d+)?\s*$", heads[0]):
                continue
            if is_not_kept(lines):
                continue                  # never in the saved village (src/vv_not_kept.py): nobody's parents
            who: dict[str, list] = {}
            cur = None
            for ln in lines:
                m = re.match(r"^\s+(Child|Mother|Father): ?(.*)$", ln)
                if m:
                    cur = m.group(1)
                    who[cur] = [m.group(2).strip(), None, None]
                    continue
                m = re.match(r"^\s+(Head|Body): (-?\d+)", ln)
                if m and cur is not None:
                    k = 1 if m.group(1) == "Head" else 2
                    if who[cur][k] is None:
                        who[cur][k] = int(m.group(2))
                if re.match(r"^\s+(Skills|Born as|Note)", ln):
                    cur = None
            if "Child" in who and who["Child"][1] is not None and who["Child"][2] is not None:
                key = (who["Child"][0], who["Child"][1], who["Child"][2])
                father = who.get("Father", [""])[0]
                mother = who.get("Mother", [""])[0]
                out.setdefault(key, set()).add((father if father != "(unknown)" else "",
                                                mother if mother != "(unknown)" else ""))
    return out


def _slot_blocks(folder: Path, slot: int, pattern: str):
    """Every record block of this slot's village in A New Home's logs matching the file `pattern`."""
    for path in _log_files(folder, pattern):
        if not path.is_file() or not re.search(r" \d+\.txt$", path.name):
            continue
        try:
            text = path.read_bytes().decode(GAME_TEXT)
        except OSError:
            continue
        ours = False
        for block in re.split(r"\r?\n\s*\r?\n", text):
            lines = block.strip("\r\n").splitlines()
            for ln in lines:
                if ln.startswith("Village:"):
                    ours = ln.rstrip().endswith(f"(Save {slot})")
            heads = [ln for ln in lines if ln and not ln.startswith(" ") and not ln.startswith("Village:")]
            if ours and heads:
                yield heads[0].strip(), lines


def _value(lines: list[str], key: str) -> str | None:
    for ln in lines:
        m = re.match(rf"^\s+{key}: ?(.*)$", ln)
        if m:
            return m.group(1).strip()
    return None


def _dead_names(folder: Path, slot: int) -> set[str]:
    out = set()
    for head, lines in _slot_blocks(folder, slot, "Virtual Villagers 1 Deaths Log *.txt"):
        if head.startswith(("Death", "Disappeared")) and _value(lines, "Name"):
            out.add(_value(lines, "Name"))
    return out


def _arrived_names(folder: Path, slot: int) -> set[str]:
    """Villagers the log says ARRIVED, with a "How:" that says how (not a backfilled "unknown"):
    villagers not born here have no parents (the owner's rule)."""
    out = set()
    for head, lines in _slot_blocks(folder, slot, "Virtual Villagers 1 Births and Conceptions Log *.txt"):
        how = _value(lines, "How") or ""
        if head.startswith("Arrived") and _value(lines, "Name") and how and how.lower() != "unknown":
            out.add(_value(lines, "Name"))
    return out


def _same_village(now: dict[tuple, list[int]], old: dict[tuple, list[int]]) -> bool:
    """Is a copy this village's?  A copy set aside as "another-village" is very often a DIFFERENT
    village (a save copied into the slot), and names and family numbers repeat across villages, so a
    copy is a source only when a strict majority of the smaller roster is found in both, each identity
    once on each side (the companion's own rule, vv1_roster_overlap)."""
    if not now or not old:
        return False
    found = sum(1 for ident, at in old.items() if len(at) == 1 and len(now.get(ident, [])) == 1)
    return found >= min(len(now), len(old)) // 2 + 1


def _by_identity(table: Table, records_only: bool = False) -> dict[tuple, list[int]]:
    """Identity -> where the file names it: its 256 records, then (unless `records_only`) its
    departed list."""
    out: dict[tuple, list[int]] = {}
    for i in range(COUNT if records_only else table.size()):
        ident = table.identity(i)
        if ident is not None:
            out.setdefault(ident, []).append(i)
    return out


def _refined(table: Table, by_identity: dict[tuple, list[int]], shared: set[tuple]) -> dict[tuple, list[int]]:
    """`by_identity` with every identity in `shared` split by the looks the roster recorded:
    (name, gender, family, head, body).  A record with no looks recorded keeps the bare identity, so
    two such records stay one ambiguous key."""
    out: dict[tuple, list[int]] = {}
    for ident, at in by_identity.items():
        for i in at:
            head, body = table.looks(i)
            key = (*ident, head, body) if ident in shared and head >= 0 and body >= 0 else ident
            out.setdefault(key, []).append(i)
    return out


def _name_field(name: str) -> bytes:
    return name.encode(GAME_TEXT).ljust(NAME, b"\0")


def _same_but_numbered(father: str, mother: str, logged: set[tuple[str, str]]) -> tuple[str, str] | None:
    """The one (father, mother) of the Births log that names the copy's parents but for a number Number
    Duplicate Names gave since (as src/vv_genealogy.py unnumbered reads it), and that fits the file; else
    None."""
    def unnumbered(name: str) -> str:               # vv_genealogy.unnumbered (this module imports no tree code)
        words = name.split(" ")
        return " ".join(words[:-1]) if len(words) > 1 and re.fullmatch(r"[IVXLCDM]+", words[-1]) else name

    found = {(f, m) for f, m in logged
             if unnumbered(f) == unnumbered(father) and unnumbered(m) == unnumbered(mother)}
    if len(found) != 1:
        return None
    f, m = next(iter(found))
    try:
        if len(f.encode(GAME_TEXT)) >= NAME or len(m.encode(GAME_TEXT)) >= NAME:
            return None
    except UnicodeEncodeError:
        return None
    return f, m


def plan(folder: Path, slot: int) -> Plan:
    folder = Path(folder)
    path = parents_path(folder, slot)
    if not path.is_file():
        raise RestoreError(f"There is no A New Home parentage file for Save {slot}; nothing to restore.")
    original = path.read_bytes()
    table = read_table(path, slot)
    if table is None:
        raise RestoreError(f"{path.name} is not a parentage file this patcher can read; nothing was changed.")
    result = Plan(path, original, table)
    births = _births_log_parents(folder, slot)
    by_name: dict[str, set[tuple[str, str]]] = {}
    for (child, _h, _b), parents in births.items():
        by_name.setdefault(child, set()).update(parents)
    dead = _dead_names(folder, slot)
    arrived = _arrived_names(folder, slot)
    done: set[tuple] = set()
    skipped: set[tuple] = set()
    for copy in copies(folder, slot):
        old = read_table(copy, slot, strict=False)
        if old is None:
            continue
        plain = _by_identity(table)                        # again: a departed entry may have been added
        seen_plain = _by_identity(old)
        # NAMESAKES (the owner's two Soda Bahatis, 2026-10-11): an identity two villagers share, in the
        # file or the copy, is told apart by the looks both rosters recorded -- the companion's own
        # follow (vv1_follow_roster) -- and stays ambiguous where either side recorded none.
        shared = {ident for ident, at in list(plain.items()) + list(seen_plain.items()) if len(at) > 1}
        where = _refined(table, plain, shared)
        seen = _refined(old, seen_plain, shared)
        # Whose village a copy is, by the 256 records alone, as the companion decides it: the departed
        # list is the village's history, not its roster.
        plain_records, seen_records = _by_identity(table, True), _by_identity(old, True)
        shared_records = {ident for ident, at in list(plain_records.items()) + list(seen_records.items())
                          if len(at) > 1}
        if not _same_village(_refined(table, plain_records, shared_records),
                             _refined(old, seen_records, shared_records)):
            continue                                       # another village's file: not a source
        for ident, at in seen.items():
            if ident in done or ident in skipped:
                continue
            if len(at) != 1:
                if any(old.has_parents(i) for i in at):
                    skipped.add(ident)
                    result.ambiguous.append(ident[0])
                continue
            i = at[0]
            if not old.has_parents(i):
                continue
            now_at = where.get(ident, [])
            if len(now_at) > 1:
                skipped.add(ident)
                result.ambiguous.append(ident[0])
                continue
            if now_at and table.has_parents(now_at[0]):
                done.add(ident)                            # a parent is there now: never changed
                continue
            if now_at and now_at[0] >= COUNT:
                now_at = []                                # on the departed list with no parents: never
                                                           # changed there, a new entry is added instead
            father, mother = old.names(i)
            if ident[0] in arrived:
                continue                                   # an arrival has no parents: never given any
            if not now_at and ident[0] not in dead:
                # Not in the file now and no Death record under this name: an older name (before Last
                # Names, before a rename) or an entry an older build let drift -- never brought back.
                continue
            head, body = (table.looks(now_at[0]) if now_at else old.looks(i))
            logged = births.get((ident[0], head, body))
            if not now_at and not logged and ident[0] in by_name:
                logged = by_name[ident[0]]                 # the dead: their Birth records by name
            parents = old.parents(i)
            if logged and (father, mother) not in logged:
                # A parent numbered since the copy was made (Number Duplicate Names: "Lisha Akikai" is now
                # "Lisha Akikai I") is the same parent: given back under the name the Births log has now.
                same = _same_but_numbered(father, mother, logged)
                if same is not None:
                    father, mother = same
                    parents = parents[:4] + _name_field(father) + _name_field(mother)
                    logged = None
            if logged and (father, mother) not in logged:
                skipped.add(ident)
                result.conflicts.append(f"{ident[0]} -- the copy says father {father or '(unknown)'}, mother "
                                        f"{mother or '(unknown)'}; the Births log says "
                                        + "; ".join(f"father {f or '(unknown)'}, mother {m or '(unknown)'}"
                                                    for f, m in sorted(logged)))
                continue
            if now_at:
                table.put_parents(now_at[0], parents)
                result.restored.append(Restored(ident[0], father, mother, copy.name))
            else:
                d, src = old._occ(i)
                occupant = bytes(d[src:src + OCCUPANT])
                free = next((k for k in range(COUNT) if table.empty_record(k)), None)
                if free is not None:
                    o = HEADER + free * OCCUPANT
                    table.data[o:o + OCCUPANT] = occupant
                    table.data[o + 1] = 1                  # departed
                    table.put_parents(free, parents)
                else:
                    # Every record of the file is in use (a village at the 256 cap): the departed list,
                    # which has room for every villager who ever lived (the owner, 2026-10-20).
                    free = table.add_departed(occupant, parents)
                where[ident] = [free]
                result.restored.append(Restored(ident[0], father, mother, copy.name, departed=True))
            done.add(ident)
    return result


@dataclass
class Result:
    plan: Plan
    copy: Path | None
    backup: vv_save_backup.BackupResult | None


def _village(folder: Path, slot: int) -> str | None:
    """The slot's latest "Village:" header in A New Home's Births and Conceptions log: the shared
    folder's files, then the slot's own folder's (src/vv_save_layout.py)."""
    found = None
    for path in layout.numbered_logs(Path(folder), "Births and Conceptions",
                                     "Virtual Villagers 1 Births and Conceptions Log", slot):
        try:
            for ln in path.read_bytes().decode(GAME_TEXT).splitlines():
                if ln.startswith("Village:") and ln.rstrip().endswith(f"(Save {slot})"):
                    found = ln.rstrip()
        except OSError:
            continue
    return found


def restore(folder: Path, slot: int, processes: vv_save_backup.ProcessController | None = None,
            now: datetime | None = None) -> Result:
    folder = Path(folder)
    controller = processes if processes is not None else vv_save_backup.WindowsProcesses()
    tools._refuse_if_running(folder, controller)
    try:
        work = plan(folder, slot)
    except (OSError, struct.error, ValueError) as exc:
        raise RestoreError(f"A file could not be read ({exc}); nothing was changed.") from exc
    if not work.restored:
        return Result(work, None, None)
    backup = vv_save_backup.copy_save_folder(folder, now or datetime.now(), suffix="(before parents restore)")
    for k in range(1, 1000):
        target = tools.copy_before_repair(folder, work.path, COPY_SUFFIX + ("" if k == 1 else f"-{k}"))
        if not target.exists():
            break
    else:
        raise RestoreError(f"{work.path.name} has too many copies already; nothing was changed.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "xb") as copy:
        copy.write(work.original)
    if work.path.read_bytes() != work.original:
        raise RestoreError(f"{work.path.name} changed while it was being read; nothing was changed.")
    temporary = work.path.with_name(work.path.name + ".restore.tmp")
    temporary.write_bytes(work.table.to_bytes())
    os.replace(temporary, work.path)
    fixes = [tools.WordFix(r.name + (" (departed)" if r.departed else "")
                           + f": father {r.father or '(unknown)'}, mother {r.mother or '(unknown)'} from {r.source}",
                           -1, target.name) for r in work.restored]
    tools.note_word_repair(folder, 1, _village(folder, slot), fixes, now,
                           checked="the parents in A New Home's parentage file, against the copies the patcher "
                                   "kept of it (only villagers with no parents now; nothing else changed)",
                           corrected="Parents restored", unit="villager(s)", slot=slot)
    return Result(work, target, backup)
