"""Give a village's villagers last names, in the game and in the logs (all five games).

The owner (2026-10-06): Repair Saves & Logs may add the unused Last Names to villagers
who already have names -- "Rename in game + logs": with the game closed, each
living villager the player chooses gets " <last name>" after their name in the
save AND in every log, so the logs keep matching the save; the player picks
each last name from the game's own list (the family's by default: family
1..50 is name number family - 1, as Villagers Have Last Names gives new
villagers) or types one ("The player can type in a name or choose from the
default lists").

A name is more than the save's own field.  Everything the patcher keeps that
holds a villager's name, or a hash of it, follows (the inventory, PR #553):

  the save        the villager's name; in The Lost Children to New Believers
                  each child's father / mother name fields, and a pregnant
                  mother's father-of-the-baby field, that name them
  masks           every game's Village Masks file: its stored identities
  custom titles   Custom Titles - Save N.dat: each title's identity
  former Heathens New Believers' Former Heathens file: each identity
  A New Home      its Parentage Records file: the roster's names and every
                  father / mother / expected-father name
  Unaccounted     the Village Roster the Unaccounted Villagers log is
                  reconciled against: the names inside each snapshot
  statistics      Village Statistics' Village Roster and the Village Elders
                  file: the names on their lines
  the logs        every record of the villager -- their own "Name:" lines and
                  every Child / Mother / Father line naming them -- by name,
                  head and body

A villager is told apart by name, head and body.  When two living villagers
share all three, they are given the same last name (the logs cannot tell
which record is whose), and a dead villager whose records share them is
asked about (src/vv_log_additions.py's questions).  Only living villagers
are renamed: a grave keeps the name it was dug with.

Safety (as Rename Tribe): the game must be closed; the save folder is backed
up first ("(before last names)"); every file is written through a temporary
file, swapped in and read back; any failure puts every changed file back.
"""
from __future__ import annotations

import functools
import os
import random
import re
import struct
import zlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import vv_log_tools as tools
import vv_long_paths as lp
import vv_save_backup
import vv_save_layout as layout
from vv_game_text import GAME_TEXT, game_char  # the games' bytes: Windows-1252, every byte kept

BACKUP_LABEL = "(before last names)"
FNV_BASIS, FNV_PRIME = 2166136261, 16777619

# The longest name each game may be given: its own name field less the
# terminator, within the bound the game's own villager copy uses (A New Home
# 28 bytes; The Lost Children 24; the later games 24 of a 25-byte field).
ROOM = {1: 27, 2: 23, 3: 23, 4: 23, 5: 23}


class LastNamesError(Exception):
    """Nothing was changed (or everything was put back); the message says why."""


class NothingToDo(LastNamesError):
    """Nothing was changed because nothing needed changing: every villager already has the name chosen
    (a second run).  Not a fault: the window says so as information, not as an error."""


def _data_file(folder: Path, kind: str, name: str) -> Path:
    """The one place a save's data file `name` of the Data folder's `kind` is read and written: the
    save's own "Virtual Villagers Fun Patcher\\Save <S>\\Data\\<kind>" or the older layout's
    "Virtual Villagers Fun Patcher Data\\<kind>" (src/vv_save_layout.py route)."""
    return layout.route(Path(folder), f"{layout.DATA}\\{kind}\\{name}")


@dataclass(frozen=True)
class Fields:
    """Offsets relative to the villager's name inside a saved entry."""
    name_cap: int
    family: int
    sex: int
    male: int
    head: int
    body: int
    father: int | None
    mother: int | None
    expecting: int | None           # the mother's father-of-the-baby name
    parent_cap: int
    likes: int
    dislikes: int
    slots: int                      # likes / dislikes dwords
    looks: tuple = ()               # (father head, body, mother head, body, expecting head, body)


FIELDS = {
    # A New Home: the record window +0x33C..+0x3D8, the name at +0x370.
    1: Fields(0x1C, 0x36C - 0x370, 0x350 - 0x370, 1, 0x360 - 0x370, 0x364 - 0x370,
              None, None, None, 0, 0x398 - 0x370, 0x3A8 - 0x370, 4),
    2: Fields(0x18, 0x554 - 0x564, 0x538 - 0x564, 1, 0x548 - 0x564, 0x54C - 0x564,
              0x19, 0x32, 0x5C0 - 0x564, 0x18, 0x5F0 - 0x564, 0x6E8 - 0x564, 62,
              (0x5B0 - 0x564, 0x5B4 - 0x564, 0x5B8 - 0x564, 0x5BC - 0x564, 0x5E0 - 0x564, 0x5DC - 0x564)),
    # The Secret City: windows (0xDC4,0xA8) +4, (0xE6C,0x40) +0xAC, (0xEAC,0x18) +0xEC,
    # (0xFB4,0xC) +0x104, (0xFC0,0xC) +0x110; the name at entry +0x14.
    3: Fields(0x19, -4, -0x0C, 0, 0x1C, 0x20, 0x24, 0x3D, 0x74, 0x19, 0x104 - 0x14, 0x110 - 0x14, 3,
              (0x58, 0x5C, 0x60, 0x64, 0x94, 0x90)),
    # The Tree of Life: (0x1B8C,0xA8) +4, (0x1C34,0x28) +0xAC, (0x1C5C,0x18) +0xD4,
    # (0x1E60,0x18) +0xEC; the name at entry +0x14.
    4: Fields(0x19, -4, -0x0C, 0, 0x1C, 0x20, 0x24, 0x3D, 0x74, 0x19, 0xEC - 0x14, 0xF8 - 0x14, 3,
              (0x58, 0x5C, 0x60, 0x64, 0x94, 0x90)),
    # New Believers (its writer 0x465270): a 0x10 header, (0x1B8C,0xA8) +0x10, ..., the
    # likes and dislikes +0xFC..+0x110; the name at entry +0x20.
    5: Fields(0x19, -4, -0x0C, 0, 0x1C, 0x20, 0x24, 0x3D, 0x74, 0x19, 0xFC - 0x20, 0x108 - 0x20, 3,
              (0x58, 0x5C, 0x60, 0x64, 0x94, 0x90)),
}

# The pregnancy field, relative to the name in a saved entry: her age at conception, which the game
# zeroes at the delivery (native/population_export GAME_LAYOUTS age_at_conception: +0x358, +0x540,
# +0xE8C, +0x1C4C, +0x1C4C against the names at +0x370, +0x564, +0xDD4, +0x1B9C, +0x1B9C; in the
# later games' saves it sits in the window that also holds the litter, one dword before it).  It is
# THE test for "expecting": the expected father's name is copied onto her at conception and never
# cleared at the birth, so a mother who has delivered still holds it (live, v1.35.66: The Secret
# City's Lolla Salongo and The Tree of Life's Tautai Sakura).
PREGNANCY = {1: 0x358 - 0x370, 2: 0x540 - 0x564, 3: 0xB8, 4: 0xB0, 5: 0xB0}


def carrying(game: int, data: bytes | bytearray, at: int) -> bool:
    """Whether the villager whose name is at `at` is expecting now (the Population log's "Nursing")."""
    return _i32(data, at + PREGNANCY[game]) != 0

# Each game's graves in the save file (the owner, 2026-10-07: renames "should be retroactive too! (in
# logs, saves, graves, etc)"): (file offset, slots, stride, name field bytes, age-at-death offset,
# (head, body) offsets or None).  The game copies a villager's name there at burial; The Secret City,
# The Tree of Life and New Believers refuse a whole save whose grave name has no NUL in its first
# 0x19 bytes, so a new name is always written NUL-terminated and zero-filled within its field.
GRAVES = {
    1: (0xA320, 50, 0x2C, 0x1C, 0x24, None),        # manager +0xA31C (cod_vv12.inc)
    2: (0x2EB10, 50, 0x7C, 0x19, 0x74, None),       # world +0x2EB0C; the epitaph follows the name
    3: (0xF0C, 500, 0x30, 0x19, 0x1C, None),        # the Roster of the Dead (writer 0x454FF0)
    4: (0x908, 500, 0x5C, 0x19, 0x1C, (0x20, 0x24)),  # writer 0x45D470
    5: (0x86C, 500, 0x5C, 0x19, 0x1C, (0x20, 0x24)),  # writer 0x464C70
}
# The bytes of the name the cause-of-death fingerprint reads (cod_fingerprint, its `cap`).
GRAVE_PRINT_CAP = {1: 0x1C, 2: 0x18, 3: 0x19, 4: 0x19, 5: 0x19}


def grave_fingerprint(name: bytes, cap: int, age: int) -> int:
    """cod_fingerprint (native/vvfp_cause_of_death/vvfp_cause_of_death.c): the name to its NUL or
    `cap` bytes, 0xFF, then the age at death's four bytes."""
    h = _fnv(FNV_BASIS, name.split(b"\0", 1)[0][:cap])
    h = _fnv(h, b"\xff")
    h = _fnv(h, struct.pack("<i", age))
    return h or 1


def _rename_graves(buf: bytearray, game: int, renames: dict[tuple, str], ages: dict[tuple, int],
                   result, table: tuple | None = None) -> list[tuple[int, bytes, bytes, int]]:
    """Each renamed dead villager's grave, matched by name and age at death (and looks, where the game
    keeps them on the grave): renamed in `buf`.  An unclear match is left alone and reported.  Returns
    (place, old name, new name, age) for each grave renamed.  `table` is another grave table laid out as
    GRAVES' entries (the Shrine to the Ancestors' file); the save's own by default."""
    base, slots, stride, cap, age_at, looks = table or GRAVES[game]
    if len(buf) < base + slots * stride:
        return []
    graves = []
    for i in range(slots):
        at = base + i * stride
        name = _cstr(buf, at, cap)
        if not name:                            # an empty place (a baby may die at age 0)
            continue
        graves.append((i, at, name, _i32(buf, at + age_at),
                       (_i32(buf, at + looks[0]), _i32(buf, at + looks[1])) if looks else None))
    done = []
    for (name, head, body), new in renames.items():
        age = ages.get((name, head, body))
        if age is None:
            continue
        # A grave dug before the logs were renamed (last names given by an earlier build) still carries
        # the game's own first name.
        on_grave = name
        found = [g for g in graves if g[2] == name and g[3] == age and (g[4] is None or g[4] == (head, body))]
        if not found:
            on_grave = split_name(game, name)[0]
            found = [g for g in graves if g[2] == on_grave != name and g[3] == age
                     and (g[4] is None or g[4] == (head, body))]
        rivals = [key for key in ages if key != (name, head, body) and ages[key] == age
                  and on_grave in (key[0], split_name(game, key[0])[0])]
        if len(found) != 1 or (looks is None and rivals):
            if found:
                result.notes.append(f"The grave of {name} (age {age}) could be more than one villager's, so it "
                                    "keeps its name.")
            continue
        encoded = new.encode(GAME_TEXT, "replace")
        if len(encoded) > cap - 1:
            result.notes.append(f"{new} is too long for {name}'s grave, which keeps its name.")
            continue
        place, at, _old, _age, _looks = found[0]
        old = bytes(buf[at:at + cap])
        buf[at:at + cap] = encoded + bytes(cap - len(encoded))
        done.append((place, old, encoded, age))
    return done


# New Believers' Shrine to the Ancestors ("VVFP Heathen Mausoleum.dll", native/shared/heathen_evo.h): the
# Heathens' graves at the mud hut, kept per slot in Data\Heathen Mausoleum\Heathen Mausoleum - Save <S>.dat --
# 'VHM1', version 1, game 5, count, slot (20 bytes), then `count` entries in the Roster of the Dead's own layout
# (GRAVES[5]'s stride, name, age and looks).  Cause of Death's Graves Logged knows them as places 500-999.
SHRINE_MAGIC = b"VHM1"
SHRINE_HEADER = 20
SHRINE_MAX = 500
SHRINE_FIRST_PLACE = 500


def _plan_shrine_graves(result, folder: Path, game: int, slot: int, renames: dict[tuple, str],
                        ages: dict[tuple, int], save_renamed: list) -> list[tuple[int, bytes, bytes, int]]:
    """The renamed dead villagers' graves in the Shrine to the Ancestors (the owner: data follows the villager),
    matched by the save's graves' own rules.  A file that cannot be read, or is not a whole valid table for this
    slot, is left as it is and reported (never replaced).  A grave whose name and age a renamed save grave also
    had is left alone and reported: it could be either villager's.  Returns the renamed graves as Graves Logged
    places (500 + the Shrine's place)."""
    if game != 5:
        return []
    path = _data_file(folder, "Heathen Mausoleum", f"Heathen Mausoleum - Save {slot}.dat")
    if not path.is_file():
        return []
    try:
        original = path.read_bytes()
    except OSError:
        result.notes.append("The Shrine to the Ancestors' graves file could not be read, so its graves keep "
                            "their names.")
        return []
    base, _slots, stride, cap, age_at, looks = GRAVES[5]
    count = struct.unpack_from("<I", original, 12)[0] if len(original) >= SHRINE_HEADER else -1
    if (len(original) < SHRINE_HEADER or original[:4] != SHRINE_MAGIC or _i32(original, 4) != 1
            or _i32(original, 8) != 5 or _i32(original, 16) != slot or not 0 <= count <= SHRINE_MAX
            or len(original) != SHRINE_HEADER + stride * count):
        result.notes.append("The Shrine to the Ancestors' graves file is not one this tool can read, so its "
                            "graves keep their names.")
        return []
    table = (SHRINE_HEADER, count, stride, cap, age_at, looks)
    taken = {(old.split(b"\0", 1)[0], age) for _place, old, _new, age in save_renamed}
    buf = bytearray(original)
    done = []
    for key, new in renames.items():
        trial = bytearray(buf)
        hits = _rename_graves(trial, game, {key: new}, ages, result, table)
        if any((old.split(b"\0", 1)[0], age) in taken for _place, old, _new, age in hits):
            result.notes.append(f"A grave of {key[0]} at the Shrine to the Ancestors could be more than one "
                                "villager's, so it keeps its name.")
            continue
        buf = trial
        done += hits
    if done:
        result.changes.append(Change(path, original, bytes(buf), "the Shrine to the Ancestors' graves"))
    return [(SHRINE_FIRST_PLACE + place, old, new, age) for place, old, new, age in done]


def _plan_grave_files(result, folder: Path, game: int, slot: int, renamed: list,
                      bodies: dict[int, int] | None = None) -> None:
    """The cause-of-death files that know a grave by its name-and-age fingerprint: the Graves file
    (A New Home, The Lost Children: cause and epitaph) and Graves Logged (every game: which graves
    have their Death record), so nothing drifts or is filed twice.  `bodies` maps an unburied body's
    old fingerprint to its new one: the Graves file keeps the cause of a body still lying in the
    village (kind 1) by the name and age of its record, so a renamed body would lose its cause -- as
    the later three games' Custom Island Event Deaths file keeps the bodies that event's "Dies" left."""
    bodies = bodies or {}
    if not renamed and not bodies:
        return
    cap = GRAVE_PRINT_CAP[game]
    moved = {(place, grave_fingerprint(old, cap, age)): grave_fingerprint(new, cap, age)
             for place, old, new, age in renamed}
    data_dir = Path(folder) / tools.DATA
    graves_name = f"Virtual Villagers {game} Graves - Save {slot}.dat"
    cie_name = f"Virtual Villagers {game} Custom Island Event Deaths - Save {slot}.dat"
    for path, magic, header, size, place_kind in (
            (_data_file(folder, "Graves", graves_name), b"VCD1", 16, 44, True),
            (data_dir / graves_name, b"VCD1", 16, 44, True),
            (_data_file(folder, "Deaths", f"Virtual Villagers {game} Graves Logged - Save {slot}.dat"),
             b"VCG1", 16, 8, False),
            # The bodies the Custom Island Event's "Dies" left (The Secret City on), by record and print.
            (_data_file(folder, "Custom Island Event Deaths", cie_name), b"VCE1", 16, 8, None)):
        if not path.is_file() or (magic == b"VCD1" and game > 2) or (magic == b"VCE1" and game <= 2):
            continue
        original = path.read_bytes()
        if len(original) < header or original[:4] != magic or _i32(original, 8) != game:
            continue
        count = struct.unpack_from("<I", original, 12)[0]
        if len(original) != header + size * count:
            continue
        data = bytearray(original)
        for k in range(count):
            e = header + size * k
            if place_kind is None:              # VCE1: u16 record, u16 0, u32 fingerprint: a lying body
                new = bodies.get(struct.unpack_from("<I", data, e + 4)[0])
                if new is not None:
                    struct.pack_into("<I", data, e + 4, new)
                continue
            if place_kind:                      # VCD1: u16 kind (0 grave), u16 index, u32 fingerprint
                kind, place, fp = struct.unpack_from("<HHI", data, e)
                if kind == 1:                   # a body still lying in the village, by its record
                    new = bodies.get(fp)
                    if new is not None:
                        struct.pack_into("<I", data, e + 4, new)
                    continue
                if kind != 0:
                    continue
            else:                               # VCG1: u16 place, u16 0, u32 fingerprint
                place, _pad, fp = struct.unpack_from("<HHI", data, e)
            new = moved.get((place, fp))
            if new is not None:
                struct.pack_into("<I", data, e + 4, new)
        if bytes(data) != original:
            result.changes.append(Change(path, original, bytes(data), "the graves' cause-of-death files"))


def _renamed_bodies(game: int, people: list, original: bytes, after: bytes | bytearray,
                    name_cap: int) -> dict[int, int]:
    """Old fingerprint -> new for each record whose name the rename changes, as the cause-of-death
    companion prints a lying body (cod_record_fingerprint: the record's name and age).  A print
    two records share that would not move to one new print is left alone: the companion could no
    longer tell which body the cause was for, and the cause is never given to the wrong one."""
    cap = GRAVE_PRINT_CAP[game]
    moves: dict[int, set] = {}
    for v in people:
        if v.age is None:
            continue
        old = grave_fingerprint(bytes(original[v.at:v.at + name_cap]), cap, v.age)
        new = grave_fingerprint(bytes(after[v.at:v.at + name_cap]), cap, v.age)
        moves.setdefault(old, set()).add(new)
    return {old: next(iter(new)) for old, new in moves.items() if len(new) == 1 and old not in new}


def _death_ages(folder: Path, game: int, slot: int) -> dict[tuple, int]:
    """Each dead villager's age at death, by (name, head, body), from the Deaths log."""
    import vv_log_additions as additions
    out = {}
    for b in additions.person_blocks(folder, slot, game):
        if not b.heading.startswith("Death"):
            continue
        age = b.value("Age at death")
        name, head, body = b.identity
        if name and head is not None and body is not None and age and age.lstrip("-").isdigit():
            out[(name, head, body)] = int(age)
    return out


# The villager record's own offsets (for the Unaccounted roster's snapshots).
RECORD = {
    1: {"name": 0x370, "head": 0x360, "body": 0x364},
    2: {"name": 0x564, "head": 0x548, "body": 0x54C,
        "father": (0x57D, 0x5B0, 0x5B4), "mother": (0x596, 0x5B8, 0x5BC), "expecting": (0x5C0, 0x5E0, 0x5DC)},
    3: {"name": 0xDD4, "head": 0xDF0, "body": 0xDF4,
        "father": (0xDF8, 0xE2C, 0xE30), "mother": (0xE11, 0xE34, 0xE38), "expecting": (0xE48, 0xE68, 0xE64)},
    4: {"name": 0x1B9C, "head": 0x1BB8, "body": 0x1BBC,
        "father": (0x1BC0, 0x1BF4, 0x1BF8), "mother": (0x1BD9, 0x1BFC, 0x1C00), "expecting": (0x1C10, 0x1C30, 0x1C2C)},
    5: {"name": 0x1B9C, "head": 0x1BB8, "body": 0x1BBC,
        "father": (0x1BC0, 0x1BF4, 0x1BF8), "mother": (0x1BD9, 0x1BFC, 0x1C00), "expecting": (0x1C10, 0x1C30, 0x1C2C)},
}


def _fnv(h: int, data: bytes) -> int:
    for b in data:
        h = ((h ^ b) * FNV_PRIME) & 0xFFFFFFFF
    return h


def _cstr(data: bytes | bytearray, at: int, cap: int) -> str:
    return bytes(data[at:at + cap]).split(b"\0", 1)[0].decode(GAME_TEXT)


def _i32(data, at: int) -> int:
    return struct.unpack_from("<i", data, at)[0]


@dataclass
class Living:
    """A living villager in the save, where its name is."""
    at: int                         # the name's offset in the save file
    name: str
    sex: str
    head: int
    body: int
    family: int
    default: str                    # the family's last name, or "" outside 1..50
    alive: bool = True              # False: dead, disappeared or gone, known from the logs only (at -1)
    arrived: bool = False           # came through an event, not a founder (everyone(): ARRIVALS)
    age: int | None = None          # game units (20 a year), when known

    @property
    def identity(self) -> tuple:
        return (self.name, self.head, self.body)


def save_path(folder: Path, game: int, slot: int) -> Path:
    checker = tools.load_checker()
    return Path(folder) / f"{checker.SAVE_STEMS[game]}{slot}.ldw"


def _entries(game: int, data: bytes, bodies: bool = False) -> list[int]:
    """The name offset of every villager the game loads from the save (the checker's own reading:
    the records up to the first one not flagged present; the stale copies after it are never
    loaded, scripts/vvfp_consistency_check.py PRESENT).  With `bodies`, the unburied dead too
    (Number Duplicate Names renames a dead namesake's body, Codex #557)."""
    checker = tools.load_checker()
    if game == 1:
        out = []
        for i in range(256):
            base = checker.VV1_BLOCK0 + i * checker.VV1_STRIDE
            rel = lambda off: base + off - checker.VV1_BASE  # noqa: E731
            if data[rel(0x3D4)] != 1:                 # the byte: its dword can be 0x011C0001
                break
            name = _cstr(data, rel(0x370), 0x1B)
            if name and _i32(data, rel(0x350)) in (1, 2) \
                    and (bodies or _i32(data, rel(0x344)) > 0):   # a body keeps the name it died with
                out.append(rel(0x370))
        return out
    try:
        offsets = checker.villager_offsets(game, data, [])
    except ValueError:
        raise LastNamesError("The save's villager table was not found.") from None
    # Living villagers only, unless `bodies`: never a statue; a body's name is the one it died with.
    return [p for p in offsets if not checker.lookalike(data, p, game)
            and (bodies or _i32(data, p + checker.HEALTH[game]) > 0)]


def living(folder: Path, game: int, slot: int, bodies: bool = False) -> list[Living]:
    """The save's living villagers (and, with `bodies`, its unburied dead), with each one's family
    last name."""
    checker = tools.load_checker()
    data = save_path(folder, game, slot).read_bytes()
    f = FIELDS[game]
    names = checker.LAST_NAMES[game]
    out = []
    age_at = -0x28 if game == 1 else checker.LAYOUTS[game].age     # A New Home: record +0x348
    for at in _entries(game, data, bodies):
        family = _i32(data, at + f.family)
        out.append(Living(at, _cstr(data, at, f.name_cap), "Male" if _i32(data, at + f.sex) == f.male else "Female",
                          _i32(data, at + f.head), _i32(data, at + f.body), family,
                          names[family - 1] if 1 <= family <= 50 else "", age=_i32(data, at + age_at)))
    return out


# Where a villager's last name comes from (the owner, 2026-10-07: "an option to choose whether
# people inherit the Father or Mother's last name, or random 50:50 or player choice for each
# villager").
INHERIT = {
    "mother": "From the mother",
    "father": "From the father",
    "random": "Equal mother/father (50:50)",
    "list": "Random from list",
    "village": "Random from the existing Village Names",
    "each": "Choose from list",
}
# "Random from the existing Village Names" (the owner, 2026-10-31), the record keyword "village", the village's
# rule ("rule\tvillage") and a villager's own: each child a last name drawn at random -- every eligible name
# equally likely, a fresh draw for each child, only names that fit the name field -- among the last names the
# village has EVER used: any villager of this village, living or dead, the save's and the logs' (village_names),
# kept cumulatively in the record as "used\t<last name>" lines (never shrinking) so VVFP Last Names.dll knows
# them at a birth; the DLL adds the last names of the villagers in the game at the birth (VvfpRuleLastName3)
# and the parents'.  No name ever used: a draw from the game's own list ("list").  Repair keeps the last name
# a child carries when it is one the village has used (the game's draw) and draws one for a child with none.
# A villager with no recorded parent is not drawn for: they keep their own (separate), as under the parents'
# rules.  An earlier build's readers skip "used" lines and take "rule\tvillage" for no rule -- this file's
# read_record (INHERIT had no "village") and the DLL's (it wants six letters) -- so there the village shows and
# gives "From the father" (DEFAULT_RULE); a villager's own "village" is no own rule there (OWN_RULES had none).
VILLAGE_NAMES = "village"
# The rules where the player gives each villager's last name: a villager keeps the one they carry
# until the player changes it, so choosing the rule never wipes a name.
PLAYER_RULES = ("each",)
# The village's rules whose names are drawn, not a parent's: their picks are never "wrong" (Check Saves &
# Logs) and share names by chance, by design.
RANDOM_RULES = ("list", "village", *PLAYER_RULES)
# The rule of a village with no rule recorded: "From the father" -- the one the last-names window
# shows, and the one VVFP Last Names.dll (DEFAULT_RULE) gives its babies (the owner, 2026-10-14:
# "vv3-5 and the other games still have the last-names bug when new children are born").
DEFAULT_RULE = "father"
# The entry in each villager's own list for typing a last name of the player's own (the owner,
# 2026-10-07: "IN THE LIST THERE SHOULD BE A (CUSTOM LAST NAME - TYPE HERE...) ENTRY").
CUSTOM = "(custom last name - type here...)"


def fitter(game: int, known: set[str] | frozenset = frozenset()):
    """fits(villager, last name): whether the villager's name with that last name fits the game's name field."""
    return lambda v, last: len(with_last(game, v.name, last, known)) <= ROOM[game]


def own_last_name(name: str) -> str:
    """The last name a villager's name already carries (after its last space), or ""."""
    return name.rpartition(" ")[2] if " " in name else ""


NUMERAL = re.compile(r"^[IVXLCDM]+$")


def storable(name: str) -> bool:
    """A name the games keep and show safely: printable ASCII or a Windows-1252 letter or sign, one byte
    each (Élodie, Codex, #566; Šime, Codex, #1070) -- never a control byte, and never '%', which an
    unpatched game reads as a formatting instruction (Fix Vanilla Bugs).  The Last Names companion's
    own rule (native/vvfp_last_names utf8_of), so the two sides agree."""
    return all(ord(ch) >= 0x20 and not 0x7F <= ord(ch) < 0xA0 and game_char(ch) is not None and ch != "%"
               for ch in name)


# In a `known` set: a name (without its numeral) whose words are all one first name -- the owner,
# 2026-10-07, for a two-word name whose second word is no known last name: "Ask per villager".
WHOLE = "\0whole\t"


def last_name_list(game: int) -> tuple[str, ...]:
    """The last names a villager may be given: the game's own 50, then the player's from Custom Stuff
    (src/vv_custom_stuff.py; the owner, 2026-11-19: "treated like normal game additions")."""
    import vv_custom_stuff
    try:
        stat = vv_custom_stuff.library_path(game, "last").stat()
    except OSError:                                 # no list of the player's
        return tuple(tools.load_checker().LAST_NAMES[game])
    return _with_own_last_names(game, stat.st_mtime_ns, stat.st_size)


@functools.lru_cache(maxsize=16)
def _with_own_last_names(game: int, _changed: int, _size: int) -> tuple[str, ...]:
    import vv_custom_stuff
    own = tools.load_checker().LAST_NAMES[game]
    return (*own, *vv_custom_stuff.kept_entries(game, "last", vv_custom_stuff.read_library(game, "last")))


def guessed_last_name(game: int, name: str, known: set[str] | frozenset = frozenset()) -> str:
    """The last name `name` is only taken to carry because its second word is no first name -- not
    one of the game's list or the village's record ("Chapa Chapstick" typed in v1.35.62, or "Big
    Bob" set with Cheat Engine): the player is asked.  "" when there is nothing to ask."""
    plain = {n for n in known if not n.startswith(WHOLE)}
    last = split_name(game, name, plain)[1]
    return "" if not last or last in plain or last in last_name_list(game) else last


def split_name(game: int, name: str, known: set[str] | frozenset = frozenset()) -> tuple[str, str, str]:
    """(first, last, suffix): a name's own part, its last name -- one of the game's list, or one the
    player gave (`known`, the village's record) -- and what follows it (Number Duplicate Names'
    numeral: "Soda Akikai II").  A first word is never a last name.  The game's own names are one
    word, so any later word that is not a numeral is a last name too -- one typed in v1.35.62, before
    the village kept a record ("Chapa Chapstick"), is never given a second last name."""
    words = name.split(" ")
    k = len(words) - 1
    while k > 0 and NUMERAL.match(words[k]):
        k -= 1
    base = " ".join(words[:k + 1])
    if WHOLE + base in known:                   # the player: these words are one first name
        return base, "", " ".join(words[k + 1:])
    names = {*last_name_list(game), *known}
    for k in range(len(words) - 1, 0, -1):
        if words[k] in names:
            return " ".join(words[:k]), words[k], " ".join(words[k + 1:])
    k = len(words) - 1
    while k > 0 and NUMERAL.match(words[k]):
        k -= 1
    if k > 0:
        return " ".join(words[:k]), words[k], " ".join(words[k + 1:])
    if len(words) > 1:
        return words[0], "", " ".join(words[1:])
    return name, "", ""


def with_last(game: int, name: str, last: str, known: set[str] | frozenset = frozenset()) -> str:
    """`name` with its last name replaced by `last` ("" none), any numeral kept after it."""
    first, _old, suffix = split_name(game, name, known)
    return " ".join(word for word in (first, last, suffix) if word)


def record_path(folder: Path, game: int, slot: int) -> Path:
    return _data_file(folder, "Last Names", f"Virtual Villagers {game} Last Names - Save {slot}.dat")


RECORD_HEADER = "VVFP LAST NAMES v1 game={game}"


def read_record(folder: Path, game: int, slot: int) -> tuple[str | None, dict[tuple, str]]:
    """The village's last-name record: the rule last used, and the last names the player gave
    villagers themselves, by (first name, head, body) -- so a later check knows what "right" is (the
    owner, 2026-10-07: "implement a check for "Wrong last names"").  (None, {}) without one."""
    try:
        lines = record_path(folder, game, slot).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return None, {}
    if not lines or lines[0] != RECORD_HEADER.format(game=game):
        return None, {}
    rule, fixed = None, {}
    for line in lines[1:]:
        parts = line.split("\t")
        if parts[0] == "rule" and len(parts) == 2 and parts[1] in INHERIT:
            rule = parts[1]
        elif parts[0] == "set" and len(parts) == 5 and parts[2].lstrip("-").isdigit() and parts[3].lstrip("-").isdigit():
            fixed[(parts[1], int(parts[2]), int(parts[3]))] = parts[4]
    return rule, fixed


def read_used(folder: Path, game: int, slot: int) -> set[str]:
    """The last names the record says the village has ever used ("used" lines; VILLAGE_NAMES)."""
    try:
        lines = record_path(folder, game, slot).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return set()
    if not lines or lines[0] != RECORD_HEADER.format(game=game):
        return set()
    return {parts[1] for parts in (line.split("\t") for line in lines[1:])
            if parts[0] == "used" and len(parts) == 2 and usable_village_name(parts[1])}


def usable_village_name(last: str) -> bool:
    """A last name the "used" lines may keep: one word the games can store (storable), short enough for any
    game's name field after a one-letter first name."""
    return bool(last) and " " not in last and "\t" not in last and storable(last) and len(last) <= max(ROOM.values()) - 2


def lasts_in_use(people: list, parents: dict[tuple, tuple], carried=own_last_name) -> set[str]:
    """The last names `people` (the living and the dead the logs know) and the parents their records name
    carry: what the village has used."""
    names = {carried(v.name) for v in people}
    names |= {carried(key[0]) for pair in parents.values() for key in pair if key is not None}
    return {n for n in names if usable_village_name(n)}


def village_names(folder: Path, game: int, slot: int, people: list | None = None,
                  parents: dict[tuple, tuple] | None = None, known: set[str] | None = None) -> set[str]:
    """Every last name this village has ever used (VILLAGE_NAMES): the record's "used" lines and the last
    names of every villager the save and the logs know, living or dead (everyone).  Never a New Believers
    Heathen's (HEATHENS): theirs is no village name until they convert."""
    known = known_names(folder, game, slot) if known is None else known
    if people is None or parents is None:
        people, parents = everyone(folder, game, slot)
    import vv_genealogy as gen
    try:
        heathens = heathen_identities(folder, game, slot)
    except (gen.GenealogyError, LastNamesError, OSError, ValueError, struct.error):
        heathens = set()                # the village cannot be read: nobody is known to be a Heathen
    if heathens:
        people = [v for v in people if v.identity not in heathens]
        parents = {child: tuple(None if key in heathens else key for key in pair)
                   for child, pair in parents.items() if child not in heathens}
    return read_used(folder, game, slot) | lasts_in_use(people, parents, lambda name: split_name(game, name, known)[1])


# HEATHENS (New Believers; the owner, 2026-11-08: "in vv5, please give heathens random last names thanks!!!!";
# 2026-11-09: "among the entire heathen tribe they should have like... maybe 4-5 unique last names from the
# defaults list that don't overlap with the villagers' last names").  VVFP Last Names.dll gives each village FOUR
# Heathen family names, chosen once from the game's list among the names no believer and no "used" line has, and
# every Heathen one of the four at random, roughly even: a new Heathen as the game makes them, an existing one
# with none the first time the patched game loads the village (with a "Name changed" record, so the logs follow
# them).  Heathens sharing a family name are not related.  The record keeps them:
#     family<TAB>last name                               (the village's four, once)
#     heathen<TAB>last name<TAB>name<TAB>head<TAB>body   (named at a load: the name, head and body they had)
#     heathen<TAB>last name                              (an earlier build's, a new Heathen's: read, kept)
# Start Over deletes the record with the village.  A converted Heathen keeps the name; "Random from the existing
# Village Names" counts it only from then on (village_names leaves out the Heathens and these lines).  Repair
# keeps the lines as they are (write_record); an earlier build's reader skips them.
def read_heathen_lines(folder: Path, game: int, slot: int) -> list[str]:
    """The record's "family" and "heathen" lines, as written."""
    try:
        lines = record_path(folder, game, slot).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return []
    if not lines or lines[0] != RECORD_HEADER.format(game=game):
        return []
    return [line for line in lines[1:]
            if (line.split("\t")[0] == "heathen" and len(line.split("\t")) in (2, 5))
            or (line.split("\t")[0] == "family" and len(line.split("\t")) == 2)]


def read_heathens(folder: Path, game: int, slot: int) -> set[str]:
    """The last names the record says Heathens were given ("heathen" lines)."""
    return {line.split("\t")[1] for line in read_heathen_lines(folder, game, slot)
            if line.split("\t")[0] == "heathen" and line.split("\t")[1]}


def read_heathen_families(folder: Path, game: int, slot: int) -> list[str]:
    """The village's Heathen family names ("family" lines), in the record's order."""
    return [line.split("\t")[1] for line in read_heathen_lines(folder, game, slot)
            if line.split("\t")[0] == "family" and line.split("\t")[1]]


def read_whole(folder: Path, game: int, slot: int) -> set[str]:
    """The names the player said are one first name, not a first and a last ("whole" lines; a
    reader that does not know them skips them)."""
    try:
        lines = record_path(folder, game, slot).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return set()
    if not lines or lines[0] != RECORD_HEADER.format(game=game):
        return set()
    return {parts[1] for parts in (line.split("\t") for line in lines[1:]) if parts[0] == "whole" and len(parts) == 2}


def known_names(folder: Path, game: int, slot: int, whole: set[str] | None = None) -> set[str]:
    """What split_name needs to read this village's names: the last names the player gave, and the
    names that are one first name (`whole`, else the record's)."""
    fixed = read_record(folder, game, slot)[1]
    whole = read_whole(folder, game, slot) if whole is None else whole
    return set(fixed.values()) | {WHOLE + name for name in whole}


def write_record(folder: Path, game: int, slot: int, rule: str | None, fixed: dict[tuple, str],
                 whole: set[str] | None = None, own: dict[tuple, str] | None = None,
                 arrivals: bool | None = None, used: set[str] | None = None) -> None:
    """The record, kept whole: `whole`, `own` (each villager's own rule) and `arrivals` (the arrivals
    toggle) default to the record's.  `used` (the last names the village has used) is added to the record's
    "used" lines, never taking one away.  The "heathen" lines (HEATHENS) are kept as they are."""
    whole = read_whole(folder, game, slot) if whole is None else whole
    own = read_own(folder, game, slot) if own is None else own
    arrivals = read_arrivals(folder, game, slot) if arrivals is None else arrivals
    heathens = read_heathen_lines(folder, game, slot)
    used = read_used(folder, game, slot) | {n for n in (used or ()) if usable_village_name(n)}
    path = record_path(folder, game, slot)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [RECORD_HEADER.format(game=game)] + ([f"rule\t{rule}"] if rule else [])
    lines += [f"set\t{first}\t{head}\t{body}\t{last}" for (first, head, body), last in sorted(fixed.items())]
    lines += [f"whole\t{name}" for name in sorted(whole)]
    lines += [own_line(key, r) for key, r in sorted(own.items()) if r in OWN_RULES and r]
    if not arrivals:                            # on is the default: a line only when off
        lines.append(f"arrivals\t{ARRIVALS_NONE}")
    lines += [f"used\t{name}" for name in sorted(used)]
    lines += heathens
    _write(path, ("\n".join(lines) + "\n").encode("utf-8"))


# ARRIVING VILLAGERS' OWN LAST NAMES (the owner, v1.35.66: "please add an optional toggle (default on)
# for automatically assigning unique last names for arrived villagers").  A per-village choice kept in
# the record as one line, "arrivals<TAB>unique" (on) or "arrivals<TAB>none" (off); no line is on.  An
# earlier build's reader skips the line.  On: a villager who arrived with no last name is given one of
# the game's own list that no living villager has (and, when the list allows, no villager the logs
# know of), picked the same way each time (unique_last_name).  Babies follow the rules, never this.
ARRIVALS_UNIQUE, ARRIVALS_NONE = "unique", "none"


def read_arrivals(folder: Path, game: int, slot: int) -> bool:
    """The arrivals toggle: True (on) unless the record says "none"."""
    try:
        lines = record_path(folder, game, slot).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return True
    if not lines or lines[0] != RECORD_HEADER.format(game=game):
        return True
    for line in lines[1:]:
        parts = line.split("\t")
        if parts[0] == "arrivals" and len(parts) == 2 and parts[1] in (ARRIVALS_UNIQUE, ARRIVALS_NONE):
            return parts[1] == ARRIVALS_UNIQUE
    return True


def save_arrivals(folder: Path, game: int, slot: int, on: bool,
                  processes: vv_save_backup.ProcessController | None = None) -> None:
    """Keep the arrivals toggle in the record (refused while the game runs); the rest of the record as
    it is (no rule line when there is no record yet: the patch then names babies as it always has)."""
    controller = processes if processes is not None else vv_save_backup.WindowsProcesses()
    tools._refuse_if_running(Path(folder), controller)
    rule, fixed = read_record(folder, game, slot)
    if on == read_arrivals(folder, game, slot):
        return
    write_record(folder, game, slot, rule, fixed, arrivals=on)


def unique_last_name(game: int, v: Living, living_lasts: set[str], dead_lasts: set[str],
                     known: set[str] | frozenset = frozenset()) -> str:
    """A last name of the game's own list for an arrival `v`: one no living villager has, and no dead
    one either when the list still has such a name; the same one each time for the same villager (their
    name, head and body seed the draw).  Every name still free is equally likely: before v1.35.79 the
    list was walked from a place the villager decided and the first free name taken, so a free name
    right after a run of taken ones was picked far more often than the rest (the owner: "make sure
    random last names are truly random").  One that fits the game's name field; "" when none does."""
    pool = list(last_name_list(game))
    fits = [n for n in pool if len(with_last(game, v.name, n, known)) <= ROOM[game]]
    for avoid in (living_lasts | dead_lasts, living_lasts):
        free = [n for n in fits if n not in avoid]
        if free:
            return random.Random(zlib.crc32(repr(v.identity).encode("utf-8"))).choice(free)
    return ""


# EACH VILLAGER'S OWN RULE.  The owner, 2026-10-09: "set inheritance settings per-villager in addition
# to the existing Global Settings (so certain villagers can pass their last name with different rules
# from the rest of the village, ie so that half the village doesn't inherit a single person's last
# name)".  A living villager may have a rule of their own for their children's last name; at a birth
# (decide) one parent's own rule is used, both parents' when they agree, a fair coin for each child between
# the two when they disagree (the owner, 2026-10-31: an own rule always beats the village's), and the
# village's only when neither has one.  Kept in the same record, a line per villager:
#     villager<TAB>name<TAB>head<TAB>body<TAB>M|F<TAB>father|mother|random|list
# A villager is their whole name, head, body and sex: what a child's record (A New Home: its parentage
# entry) keeps of each parent, so VVFP Last Names.dll (VvfpRuleLastName2) finds the same villager at
# the birth -- a father who died before it too.  Two living villagers who share all four cannot have a
# rule of their own (indistinguishable); a rename (Give last names, Number Duplicate Names, restoring cut
# names) carries the line along (_plan_own_rules), and so does a change of looks the logs record.
# An earlier build's reader skips these lines.
# "list" (the owner, v1.35.79: "Random last name from the list"): each child of that villager gets a last
# name drawn at random from the game's own list -- in the game, a fresh draw for each child at its birth
# (VvfpRuleLastName2), twins and triplets each their own.  Repair keeps the one a child carries when it is
# one of the list's (the draw the game made), and gives one with none a draw of their own (inherited).
# An earlier build's reader -- this file's (OWN_RULES had no "list") and the DLL's (it wants six letters)
# -- skips such a line, so there the village's rule applies to that villager's children.
# "village" (the owner, 2026-10-31): Random from the existing Village Names (VILLAGE_NAMES).
OWN_RULES = {
    "": "Use the village rule",
    "father": "From the father",
    "mother": "From the mother",
    "random": "50:50",
    "list": "Random last name from the list",
    "village": "Random from the existing Village Names",
}
# The own rule whose children's last names are drawn from the game's list, not taken from a parent.
OWN_LIST = "list"
_SEX_LETTER = {"Male": "M", "Female": "F"}


def own_key(v: Living) -> tuple:
    """(name, head, body, sex): the villager an own-rule line is for."""
    return (v.name, v.head, v.body, v.sex)


def own_line(key: tuple, rule: str) -> str:
    name, head, body, sex = key
    return f"villager\t{name}\t{head}\t{body}\t{_SEX_LETTER[sex]}\t{rule}"


def _own_entry(line: str) -> tuple[tuple, str] | None:
    parts = line.split("\t")
    if (len(parts) == 6 and parts[0] == "villager" and parts[1] and parts[2].lstrip("-").isdigit()
            and parts[3].lstrip("-").isdigit() and parts[4] in ("M", "F") and parts[5] in OWN_RULES
            and parts[5]):
        return (parts[1], int(parts[2]), int(parts[3]), "Male" if parts[4] == "M" else "Female"), parts[5]
    return None


def read_own(folder: Path, game: int, slot: int) -> dict[tuple, str]:
    """Each villager's own rule, as the record keeps it: (name, head, body, sex) -> rule.  Two lines for
    one villager that disagree give none (as the DLL reads them)."""
    try:
        lines = record_path(folder, game, slot).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return {}
    if not lines or lines[0] != RECORD_HEADER.format(game=game):
        return {}
    out: dict[tuple, str] = {}
    clash: set[tuple] = set()
    for line in lines[1:]:
        entry = _own_entry(line)
        if entry is None:
            continue
        key, rule = entry
        if out.get(key, rule) != rule:
            clash.add(key)
        out[key] = rule
    return {key: rule for key, rule in out.items() if key not in clash}


def own_coin(identity: tuple) -> bool:
    """The fair coin that picks, for the child `identity`, whose own rule applies when both parents have one
    and they disagree: True the father's, False the mother's.  The game tosses a fresh one at each birth
    (VVFP Last Names' random_below); Repair's is the same each time for the same child."""
    return random.Random(zlib.crc32(("own rule|" + repr(identity)).encode("utf-8"))).random() < 0.5


def decide(father_rule: str | None, mother_rule: str | None, village: str | None,
           identity: tuple = ()) -> str | None:
    """The rule a birth uses (the owner, 2026-10-09 and 2026-10-31: "a villager's own rule ALWAYS overrides
    the village-wide rule"): one parent's own; both parents' when they are the same; when they disagree,
    the father's or the mother's by a fair coin for this child (own_coin of `identity`); the village's only
    when neither parent has one.  Through v1.35.85 disagreeing parents used the village's rule."""
    if father_rule and mother_rule:
        if father_rule == mother_rule:
            return father_rule
        return father_rule if own_coin(identity) else mother_rule
    return father_rule or mother_rule or village


def indistinguishable(people: list[Living]) -> dict[tuple, list[Living]]:
    """The living villagers no rule of their own can be kept for: each (name, head, body, sex) two or
    more of them share -- a birth could not tell whose it is."""
    groups: dict[tuple, list[Living]] = {}
    for v in people:
        if v.alive:
            groups.setdefault(own_key(v), []).append(v)
    return {key: group for key, group in groups.items() if len(group) > 1}


def own_rules_now(folder: Path, game: int, slot: int, people: list[Living]) -> dict[tuple, str]:
    """The record's own rules, each under the villager's key now: a line whose looks a living
    villager has since changed from (the logs' "Appearance changed" records) is theirs, and so is a line
    under the other sex for a villager whose sex changed (vv_sex_changes: the save's log names them)."""
    stored = read_own(folder, game, slot)
    if not stored:
        return {}
    import vv_sex_changes
    sex_changed = vv_sex_changes.changed_names(folder, slot)
    import vv_genealogy as gen
    looks = gen._Registry()
    try:
        gen._appearance_changes(looks, folder, game, slot)
    except (gen.GenealogyError, OSError, ValueError):
        pass
    living_keys = {own_key(v) for v in people if v.alive}
    renamed = logged_renames(folder, game, slot)
    out: dict[tuple, str] = {}
    for key, rule in stored.items():
        if key not in living_keys:
            moved = (*looks.current(key[:3]), key[3])
            # A "Name changed" record (VVFP Last Names.dll names New Believers' Heathens with no last name as
            # the village loads, and logs it so): the villager of these looks and sex under the new name.
            named = (renamed.get(moved[:3], moved[0]), *moved[1:])
            other = "Female" if moved[3] == "Male" else "Male"
            flipped = [k for k in ((*moved[:3], other), (*named[:3], other)) if k[0] in sex_changed]
            if moved in living_keys and moved not in stored:
                key = moved
            elif named in living_keys and named not in stored:
                key = named
            elif any(k in living_keys and k not in stored for k in flipped):
                key = next(k for k in flipped if k in living_keys and k not in stored)
            else:
                key = _relooked(key, stored, living_keys)
        out[key] = rule
    return out


def _sex_changed(folder: Path, slot: int) -> set[str]:
    """The names whose sex changed (vv_sex_changes: the save's log)."""
    import vv_sex_changes
    return vv_sex_changes.changed_names(folder, slot)


def logged_renames(folder: Path, game: int, slot: int) -> dict[tuple, str]:
    """(old name, head, body) -> the name a chain of the village's "Name changed" records (the Births and
    Conceptions log) ends on.  An old name and looks two records take to different names is left out
    (never a guess); none when the logs cannot be read."""
    import vv_log_additions as additions
    out: dict[tuple, str] = {}
    clash: set[tuple] = set()
    try:
        villages = additions.current_villages(folder, game, slot)
        births = [path for path in tools.load_checker().log_files(folder) if "Births and Conceptions" in path.name]
        for path in sorted(births, key=lambda q: [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", q.name)]):
            for b in additions.blocks(path):
                if b.heading != "Name changed" or not b.of(slot, game, villages):
                    continue
                new, head, body = b.identity
                old = b.value("Old name")
                if not new or not old or old == new or head is None or body is None:
                    continue
                if out.get((old, head, body), new) != new:
                    clash.add((old, head, body))
                out[(old, head, body)] = new
    except (OSError, ValueError, UnicodeError):
        return {}
    for key in clash:
        out.pop(key, None)
    done: dict[tuple, str] = {}
    for (old, head, body), new in out.items():
        seen = {old}
        while (new, head, body) in out and new not in seen and len(seen) < 16:
            seen.add(new)
            new = out[(new, head, body)]
        done[(old, head, body)] = new
    return done


def _relooked(key: tuple, stored, living_keys: set[tuple]) -> tuple:
    """A rule line whose looks no living villager has, for a name and sex only one line holds: the one
    living villager of that name and sex who has no line of their own, after a change of looks no record
    told of (the coordinator, 2026-10-09).  Else the line's own key."""
    name, _head, _body, sex = key
    if key in living_keys or sum(1 for k in stored if (k[0], k[3]) == (name, sex)) != 1:
        return key
    candidates = [k for k in living_keys if (k[0], k[3]) == (name, sex) and k not in stored]
    return candidates[0] if len(candidates) == 1 else key


def _parent_rule(own_rules: dict[tuple, str], parent: tuple | None, sex: str,
                 living_keys: set[tuple], sex_changed=frozenset()) -> str | None:
    """A parent's own rule at a birth: their line; for a parent whose sex changed since (`sex_changed`, the
    names vv_sex_changes reads: the father slot keeps them whatever their sex now), their line under the
    other sex; else, for a parent whose looks changed with no record, the one line of their name and sex
    whose looks no living villager has."""
    if parent is None:
        return None
    key = (*parent, sex)
    if key in own_rules:
        return own_rules[key] or None       # "": the village's rule, never a namesake's line below
    other = (*parent, "Female" if sex == "Male" else "Male")
    if parent[0] in sex_changed and other in own_rules:
        return own_rules[other] or None
    lines = [k for k, r in own_rules.items() if r and (k[0], k[3]) == (parent[0], sex)]
    if len(lines) == 1 and lines[0] not in living_keys:
        return own_rules[lines[0]]
    return None


def _expected_fathers(folder: Path, game: int, slot: int) -> set[str]:
    """The names a living mother's pregnancy names as the baby's father: the save's (The Lost Children
    on), A New Home's parentage records' -- so a father who died before the birth keeps his rule."""
    out: set[str] = set()
    try:
        if game == 1:
            data_dir = Path(folder) / tools.DATA
            for path in (layout.route(Path(folder), f"{layout.DATA}\\{layout.PARENTS_VV1}\\"
                                                   f"Virtual Villagers 1 Parentage Records - Save {slot}.dat"),
                         data_dir / f"Virtual Villagers 1 Parentage Records - Save {slot}.dat"):
                if path.is_file():
                    buf = path.read_bytes()
                    if buf[:4] == b"VP02" and len(buf) >= 12 + 256 * 36 + 256 * 92:
                        for i in range(256):
                            out.add(_cstr(buf, 12 + 256 * 36 + i * 92 + 64, 28))
        else:
            f = FIELDS[game]
            data = save_path(folder, game, slot).read_bytes()
            for at in _entries(game, data):
                if carrying(game, data, at):        # a delivered mother keeps the name: not expecting
                    out.add(_cstr(data, at + f.expecting, 0x18))
    except (OSError, LastNamesError, struct.error, ValueError, IndexError):
        pass
    return out - {""}


def save_own_rules(folder: Path, game: int, slot: int, rule: str, own: dict[tuple, str],
                   processes: vv_save_backup.ProcessController | None = None) -> dict[tuple, str]:
    """Keep the village's rule and each living villager's own (`own`: (name, head, body, sex) -> rule,
    "" for the village's).  Refused while the game runs, for a villager not living in the save, and for
    villagers no birth could tell apart (indistinguishable).  The dead keep no rule -- except a father
    a living mother is still expecting by (a birth after his death).  Returns the rules kept."""
    folder = Path(folder)
    controller = processes if processes is not None else vv_save_backup.WindowsProcesses()
    tools._refuse_if_running(folder, controller)
    if rule not in INHERIT:
        raise LastNamesError(f"{rule!r} is not a rule for last names.")
    try:
        people = living(folder, game, slot)
    except (OSError, struct.error, ValueError) as exc:
        raise LastNamesError(f"The save could not be read ({exc}); nothing was changed.") from exc
    alive = {own_key(v) for v in people}
    alike = indistinguishable(people)
    wanted = {key: r for key, r in own.items() if r}
    for key, r in wanted.items():
        if r not in OWN_RULES:
            raise LastNamesError(f"{r!r} is not a rule for last names.")
        if key not in alive:
            raise LastNamesError(f"{key[0]} is not a living villager of this save; nothing was changed.")
        if key in alike:
            raise LastNamesError(
                f"{key[0]} has the same name, looks and sex as another living villager, so a birth could not "
                "tell whose rule it is. Number the duplicate names first; nothing was changed.")
    expected = _expected_fathers(folder, game, slot)
    sex_changed = _sex_changed(folder, slot)
    kept = {key: r for key, r in own_rules_now(folder, game, slot, people).items()
            if key not in alive and (key[3] == "Male" or key[0] in sex_changed) and key[0] in expected}
    kept.update(wanted)
    _old_rule, fixed = read_record(folder, game, slot)
    write_record(folder, game, slot, rule, fixed, own=kept, used=_used_now(folder, game, slot))
    return kept


def _plan_own_rules(result: Plan, folder: Path, game: int, slot: int, renames: dict[tuple, str]) -> None:
    """A renamed villager's own rule follows them (`renames`: (name, head, body) -> new name)."""
    path = record_path(folder, game, slot)
    if not renames or not path.is_file():
        return
    original = path.read_bytes()
    try:
        lines = original.decode("utf-8").split("\n")
    except UnicodeError:
        return
    if lines[0].rstrip("\r") != RECORD_HEADER.format(game=game):
        return
    changed = False
    for k, line in enumerate(lines):
        entry = _own_entry(line.rstrip("\r"))
        if entry is None:
            continue
        (name, head, body, sex), rule = entry
        new = renames.get((name, head, body))
        if new and new != name:
            lines[k] = own_line((new, head, body, sex), rule) + ("\r" if line.endswith("\r") else "")
            changed = True
    if changed:
        result.changes.append(Change(path, original, "\n".join(lines).encode("utf-8"),
                                     "each villager's own last-name rule"))


def everyone(folder: Path, game: int, slot: int) -> tuple[list[Living], dict[tuple, tuple]]:
    """Every villager the save and the logs know: the living (the save's) and the dead, disappeared
    and gone (the logs', `alive` False) -- the owner: "should retroactively give last names to people
    no longer in the village but still recorded in the logs" -- and each one's (father, mother)."""
    import vv_genealogy as gen
    people = living(folder, game, slot)
    village = gen.load_village(folder, game, slot, full_names=False)   # the names as the records carry them
    # Only what the logs say: an Arrived record whose "How:" is not "Founder".  A parentless villager
    # merely first seen later (an A New Home baby from before the parentage records) is not taken
    # for an arrival (review, 2026-10-07).
    # An event's villager with parents on its record (The Secret City's Crystal of Reflections copies
    # the original's parents) is an arrival too: a birth never has an Arrived record (Codex, #566).
    arrivals = {p.key for p in village.known()
                if not p.upcoming and p.arrived and p.how and p.how != "Founder"}
    for v in people:
        v.arrived = v.identity in arrivals
    have = {v.identity for v in people}
    for p in sorted(village.known(), key=lambda q: q.order_key()):
        if p.key not in have and not p.alive and p.head is not None and p.body is not None:
            people.append(Living(-1, p.name, p.sex or "", p.head, p.body, 0, "", alive=False,
                                 arrived=p.key in arrivals, age=p.age))
            have.add(p.key)
    parents = {p.key: tuple(village.people[q].key if q is not None else None for q in (p.father, p.mother))
               for p in village.known()}
    return people, parents


# ARRIVALS.  The owner, 2026-10-07: "All newly-spawned villagers from events will default to no
# last name (because otherwise everyone will have the wrong last name)".  A villager the logs say
# arrived -- an Arrived record whose "How:" is not "Founder" (an island event's newcomer, the
# Barrel O' Babies, a Custom Island Event's villager, a converted Heathen) -- has no last
# name by default: no family name of their own, under any rule.  The founders, the village's first
# villagers, keep one of their own (separate).  The player can still pick or type one, and an
# arrival whose name already carries a last name keeps it.


def separate(people: list[Living], parents: dict[tuple, tuple], pool: list[str],
             carried=own_last_name, fixed: dict[tuple, str] | None = None) -> dict[tuple, str]:
    """A last name of their own for each living villager with no recorded parent (the owner:
    "unrelated and single individuals have no family yet and should get separate last names"):
    their family's from the game's list `pool` when no other such villager has it, else the next
    one in the list nobody has (the list's names are reused only when every one is taken).  One
    whose name already carries a last name keeps it.  An arrival gets none (ARRIVALS).  `fixed`: the last names
    the player gave villagers: taken, and never changed here."""
    fixed = fixed or {}
    alone = [v for v in people if parents.get(v.identity, (None, None)) == (None, None)
             and not carried(v.name) and not v.arrived and v.identity not in fixed]
    taken = ({carried(v.name) for v in people} | set(fixed.values())) - {""}
    out: dict[tuple, str] = {}
    for v in alone:                         # each their own family's first ...
        if v.default and v.default not in taken:
            out[v.identity] = v.default
            taken.add(v.default)
    for v in alone:                         # ... then one nobody has, for those whose was taken
        if v.identity not in out:
            name = next((n for n in pool if n not in taken), v.default)
            out[v.identity] = name
            taken.add(name)
    return out


def inherited(people: list[Living], parents: dict[tuple, tuple], rule: str,
              pool: list[str] | None = None, fixed: dict[tuple, str] | None = None,
              carried=own_last_name, own_rules: dict[tuple, str] | None = None,
              used: set[str] | None = None, fits=None, sex_changed=frozenset()) -> dict[tuple, str]:
    """Each living villager's last name by `rule` ("" for none): the father's, the mother's,
    either parent's at random, or one at random from the game's list -- a parent's being the one
    their name carries, else (a living parent being given one now) the one this rule gives them,
    parents before children.  A child whose rule names a recorded parent takes that parent's last
    name only -- none when that parent has none: never the other parent's, nor the family's (a child's
    family is the mother's; the owner, 2026-10-14: "From the father" must give the father's).  Without
    that parent on record, or under "random" with neither parent's, their own (separate) or the
    family's -- or, for an arrival, none (ARRIVALS).  The
    random pick is the same each time for the same villager.  "each" leaves every one to the player: a villager keeps the last name they carry until the player gives another.  `parents` maps a villager (name, head, body) to (father, mother).  With
    the game's list of last names (`pool`), a villager with no recorded parent has one of their own
    (separate).  `fixed`: the last names the player gave villagers themselves ("" none) -- theirs,
    and their descendants inherit them by the rule (the owner, 2026-10-07: name Chapa "Chapa
    Chapstick", and with "From the mother" her descendants are Chapsticks).  `carried` reads the
    last name a name already has: a villager listed here with a recorded parent takes the rule's
    name, not the one carried (a change of rule re-derives the family); one without keeps theirs.
    `own_rules`: each villager's own rule, (name, head, body, sex) -> rule: a child's rule is the one
    decide() gives from their father's, their mother's and `rule`; a parent's own "list" (Random last
    name from the list) keeps the list's name a child carries and draws one for a child with none.
    Parents whose own rules disagree (the owner, 2026-10-31): a child carrying the last name either
    parent's rule gives keeps it (the game's coin at the birth); any other gets the one own_coin picks.
    "village" (VILLAGE_NAMES, the village's rule or a parent's own): a child keeps a last name of `used`
    it carries and is drawn one of `used` -- every one equally likely, the same each time for the same
    child -- when it has none; `used` defaults to the last names `people` and their parents carry
    (lasts_in_use); only names `fits(villager, last name)` allows; none: as "list"."""
    fixed = fixed or {}
    own_rules = own_rules or {}
    living_keys = {own_key(v) for v in people if v.alive}
    used_names = lasts_in_use(people, parents, carried) if used is None else set(used)
    fit = fits or (lambda _v, _n: True)

    def parent_rules(v: Living) -> tuple[str | None, str | None]:
        father, mother = parents.get(v.identity, (None, None))
        return (_parent_rule(own_rules, father, "Male", living_keys, sex_changed),
                _parent_rule(own_rules, mother, "Female", living_keys, sex_changed))

    listed = set(pool or ())

    def drawn(v: Living) -> str:
        """OWN_LIST: the list's name a child carries is the game's draw at the birth and stays; a child
        with none (or another) gets one of the list's names that fit (`fits`), every one equally likely,
        the same each time for the same villager -- with none that fits, the name it has (the DLL's
        drawn_last_name leaves the name as it is).  An arrival: none by default (ARRIVALS)."""
        have = carried(v.name)
        if v.arrived or (have and (have in listed or not pool)):
            return have
        if not pool:
            return v.default
        names = [n for n in pool if fit(v, n)]
        return random.Random(zlib.crc32(repr(v.identity).encode("utf-8"))).choice(names) if names else have

    def drawn_used(v: Living) -> str:
        """VILLAGE_NAMES: a last name the village has used that a child carries is the game's draw at the
        birth and stays; a child with none gets one of them that fits, every one equally likely, the same
        each time for the same villager -- with none that fits, as OWN_LIST (the game's list, only names that
        fit; none: the name it has).  An arrival: theirs."""
        have = carried(v.name)
        if v.arrived or (have and have in used_names):
            return have
        names = sorted(n for n in used_names if fit(v, n))
        if not names:
            return drawn(v)
        return random.Random(zlib.crc32(("village|" + repr(v.identity)).encode("utf-8"))).choice(names)

    def chosen_or_listed(v: Living, r: str) -> str:
        if v.identity in fixed:
            return fixed[v.identity]
        if r in PLAYER_RULES or v.arrived:             # ARRIVALS: none by default
            return carried(v.name)
        return (random.Random(zlib.crc32(repr(v.identity).encode("utf-8"))).choice(pool) if pool
                else v.default)

    if not own_rules and rule in (*PLAYER_RULES, "list"):
        return {v.identity: chosen_or_listed(v, rule) for v in people}
    living_by = {v.identity: v for v in people}
    own = separate(people, parents, pool, carried, fixed) if pool else {}
    out: dict[tuple, str] = {}

    def last_of(key, seen: frozenset) -> str:
        if key is None:
            return ""
        if key not in living_by:
            return carried(key[0])
        return give(living_by[key], seen)

    def outcome(v: Living, r: str | None, by_own: bool, seen: frozenset) -> str | None:
        """The last name rule `r` gives `v` (a parent's own rule when `by_own`); None: a loop in the
        records, so their own."""
        father, mother = parents.get(v.identity, (None, None))
        if r == OWN_LIST and by_own:
            return drawn(v)
        if r == VILLAGE_NAMES and (by_own or father is not None or mother is not None):
            return drawn_used(v)
        if r in (*PLAYER_RULES, "list"):
            return chosen_or_listed(v, r)
        if v.identity in seen:                  # a loop in the records: their own
            return None
        if father is None and mother is None and carried(v.name):   # no parent: the name they have
            return carried(v.name)
        if v.arrived:                           # ARRIVALS: none by default, parents on record or not
            return carried(v.name)
        seen = seen | {v.identity}
        dad, mum = last_of(father, seen), last_of(mother, seen)
        if r in ("father", "mother"):           # the rule names one parent: never the other's name
            named = father if r == "father" else mother
            result = dad if r == "father" else mum
            if named is not None:               # nor the family's: a child's family is the mother's
                return result
        elif dad and mum and carried(v.name) in (dad, mum):
            # "random": a child carrying either parent's last name already had its 50:50 -- the
            # game's own at the birth (VVFP Last Names' VvfpRuleLastName2, the owner, 2026-10-08).
            result = carried(v.name)
        else:                                   # "random": 50:50 for each child (the owner)
            pick = random.Random(zlib.crc32(repr(v.identity).encode("utf-8")))
            result = pick.choice([dad, mum]) if dad and mum else (dad or mum)
        return result or own.get(v.identity) or v.default

    def give(v: Living, seen: frozenset = frozenset()) -> str:
        if v.identity in out:
            return out[v.identity]
        if v.identity in fixed:                 # the player's own choice
            out[v.identity] = fixed[v.identity]
            return out[v.identity]
        father_rule, mother_rule = parent_rules(v)
        if father_rule and mother_rule and father_rule != mother_rule:
            # Their own rules disagree (the owner, 2026-10-31): the game tossed a coin at the birth, so the
            # last name either rule gives is right; with neither, Repair's own coin for this child.
            by_father = outcome(v, father_rule, True, seen)
            by_mother = outcome(v, mother_rule, True, seen)
            if by_father is None or by_mother is None:
                return own.get(v.identity) or v.default
            have = carried(v.name)
            result = have if have and have in (by_father, by_mother) else \
                (by_father if own_coin(v.identity) else by_mother)
        else:
            result = outcome(v, decide(father_rule, mother_rule, rule), bool(father_rule or mother_rule), seen)
            if result is None:
                return own.get(v.identity) or v.default
        out[v.identity] = result
        return result

    for v in people:
        give(v)
    return out


def has_last_name(game: int, name: str) -> bool:
    return name.rpartition(" ")[2] in last_name_list(game) and " " in name


def name_problem(game: int, name: str, last: str) -> str | None:
    """Why `name` + " " + `last` cannot be given, or None."""
    if not last:
        return "No last name."
    if not storable(last) or " " in last or "\xa0" in last:
        return "A last name is one word of letters the game can hold: no spaces, no % and no letters outside Windows-1252."
    if len(name) + 1 + len(last) > ROOM[game]:
        return f"{name} {last} is longer than the game's {ROOM[game]} characters."
    return None


# ---------------------------------------------------------------------------
# The plan: every file's new bytes
# ---------------------------------------------------------------------------

@dataclass
class Change:
    path: Path
    original: bytes
    updated: bytes
    what: str


@dataclass
class Question:
    key: str
    text: str
    options: dict[str, str]                         # answer -> new name ("" for none)
    default: str
    who: tuple = ()                                 # the (name, head, body) the records carry


@dataclass
class Plan:
    renames: dict[tuple, str]                       # (name, head, body) -> new name
    changes: list[Change] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    # Namesakes with the same looks numbered one by one (plan_renames `ordered`): ((name, head, body,
    # age), new name) for each villager of the save renamed.
    numbered: list[tuple[tuple, str]] = field(default_factory=list)
    # Records naming one of them that cannot be tied to which (a parent kept by name and looks only):
    # left as they are, each said here (never guessed).
    untied: list[str] = field(default_factory=list)


def _holders(people: list, key: tuple) -> list:
    """The save's villagers of `key` (name, head, body), oldest first (the owner's oldest-first rule),
    villagers of one age in the save's record order: the order Number Duplicate Names numbers them."""
    return sorted((v for v in people if v.identity == key),
                  key=lambda v: (-(v.age if v.age is not None else -1), v.at))


def _ordered_in_save(result: Plan, people: list, ordered: dict[tuple, list[str]],
                     renames: dict[tuple, str]) -> dict[tuple, list[str]]:
    """The `ordered` namesakes the save holds exactly as many of as there are names for (any other is
    left as it is, and said)."""
    out = {}
    for key, names in sorted(ordered.items()):
        if key in renames or len(_holders(people, key)) != len(names) or len(set(names)) != len(names):
            result.notes.append(f"The {len(names)} villagers called {key[0]} (head {key[1]}, body {key[2]}) "
                                "are not all in the save as they were counted, so they keep their name.")
            continue
        out[key] = list(names)
    return out


def _tie(occurrences: list[tuple[int, int | None]], names: list[str]) -> dict[int, str] | None:
    """Each record of one place (a History snapshot, the Births log's Birth records, a roster) naming
    one of the namesakes, tied to a name: when that place names exactly as many of them as there are,
    the oldest (its own age where every record gives a different one) is the first name, else they
    go in the place's own order -- the order the game wrote them (a delivery's first child first, the
    record order).  None when the place names fewer or more: no record is guessed."""
    if len(occurrences) != len(names):
        return None
    ages = [age for _line, age in occurrences]
    if all(age is not None for age in ages) and len(set(ages)) == len(ages):
        occurrences = sorted(occurrences, key=lambda o: -o[1])
    return {line: name for (line, _age), name in zip(occurrences, names)}


NOT_THEM = "No: someone else (leave the name)"


def _put_name(buf: bytearray, at: int, cap: int, name: str) -> None:
    encoded = name.encode(GAME_TEXT)
    if len(encoded) + 1 > cap:
        raise LastNamesError(f"{name!r} does not fit a {cap}-byte name field.")
    buf[at:at + cap] = encoded + b"\0" * (cap - len(encoded))


def _title_identity(data, at: int, f: Fields) -> int:
    """native/shared/custom_titles.h vv_title_identity: name, 0xFF, likes, dislikes."""
    h = _fnv(FNV_BASIS, bytes(data[at:at + f.name_cap]).split(b"\0", 1)[0])
    h = _fnv(h, b"\xff")
    h = _fnv(h, bytes(data[at + f.likes:at + f.likes + 4 * f.slots]))
    h = _fnv(h, bytes(data[at + f.dislikes:at + f.dislikes + 4 * f.slots]))
    return h or 1


def _mask_identities(game: int, data, at: int) -> tuple[int, int, int]:
    """(identity, The Tree of Life's version-2 identity, name hash), as the checker reads them."""
    checker = tools.load_checker()
    if game == 1:
        raw = bytes(data[at - 0x34:at - 0x34 + checker.VV1_STRIDE])
        h = checker._fnv_text(FNV_BASIS, raw[0x34:0x34 + 0x1C])
        h = checker._fnv(h, b"\xff" + raw[0x350 - 0x33C:0x354 - 0x33C] + raw[0x36C - 0x33C:0x370 - 0x33C])
        return (h or 1), 0, 0
    return checker.mask_identity(game, bytes(data), at, checker.LAYOUTS[game])


def plan(folder: Path, game: int, slot: int, chosen: dict[tuple, str],
         answers: dict[str, str] | None = None, whole: set[str] | None = None) -> Plan:
    """What giving `chosen` ((name, head, body) -> last name) changes, file by file.  Reads only.

    Records whose name a renamed villager has but whose looks are no living villager's -- the
    same villager before Change Appearance, or another of the same name -- are asked about
    (Plan.questions); `answers` renames those the player says are them."""
    renames: dict[tuple, str] = {}
    known = known_names(folder, game, slot, whole)
    people, _parents = everyone(folder, game, slot)
    for v in people:
        if v.identity not in chosen:
            continue
        last = chosen[v.identity]
        if last == split_name(game, v.name, known)[1]:
            continue
        new = with_last(game, v.name, last, known)
        problem = name_problem(game, "", last) if last else None   # one printable word
        if problem:
            raise LastNamesError(f"{v.name}: {problem}")
        if len(new) > ROOM[game]:
            raise LastNamesError(f"{new} is longer than the game's {ROOM[game]} characters.")
        renames[v.identity] = new
    return plan_renames(folder, game, slot, renames, answers, dead=True, ask=True)


def plan_renames(folder: Path, game: int, slot: int, renames: dict[tuple, str],
                 answers: dict[str, str] | None = None, dead: bool = False, ask: bool | None = None,
                 ordered: dict[tuple, list[str]] | None = None) -> Plan:
    """What renaming each (name, head, body) to its new whole name changes, file by file.  Reads only.

    With `dead` (Number Duplicate Names), villagers no longer living are renamed too -- in their
    records and as the parents the save and the logs name -- and nobody is asked about look-alikes:
    each numbered villager is one name, head and body.  `ask` (default: not `dead`) asks about
    records with a renamed name but other looks; Last Names renames the dead and still asks."""
    folder = Path(folder)
    # Every rename is held here too, whoever asks for it (the owner: a character limit "IN EVERY
    # SINGLE PLACE A RENAME (OUTSIDE OF THE GAME) CAN HAPPEN"): the game's room, printable text only.
    for new in list(renames.values()) + [n for names in (ordered or {}).values() for n in names]:
        if not new or len(new) > ROOM[game] or not storable(new):
            raise LastNamesError(f"{new!r} cannot be a name: the game takes 1 to {ROOM[game]} printable "
                                 "characters.")
    f = FIELDS[game]
    people = living(folder, game, slot, bodies=dead)
    result = Plan(renames)
    if not renames and not ordered:
        return result
    # A renamed villager's earlier looks -- before Change Appearance, linked by the "Appearance
    # changed" records -- are the same villager: their records and the parent names saved with them
    # follow, so the link still holds under the new name (self-review, #558).
    import vv_genealogy as gen
    looks = gen._Registry()
    gen._appearance_changes(looks, folder, game, slot)
    renames = dict(renames)
    for old in looks.relooked:
        now = looks.current(old)
        if now in renames and old not in renames:
            renames[old] = renames[now]
    # What a name with no looks beside it becomes: every holder of the name, each as it will be
    # called (one not renamed keeps the name).  A name-only rewrite happens only when that is one
    # new name (Codex, #553): an unrenamed namesake makes the name ambiguous.
    by_name: dict[str, set] = {}
    for v in people:
        by_name.setdefault(v.name, set()).add(renames.get(v.identity, v.name))
    for (name, _head, _body), new in renames.items():
        by_name.setdefault(name, set()).add(new)
    by_name = {old: news for old, news in by_name.items() if len(news) == 1 and old not in news}

    # The save.
    path = save_path(folder, game, slot)
    original = path.read_bytes()
    after = bytearray(original)
    # A parent reference written before that parent's change of looks is asked about with the
    # logs' records (Codex, #553); a "yes" renames it in the save, the rosters and the logs.
    references = []
    if f.father is not None:
        fh, fb, mh, mb, eh, eb = f.looks
        for v in people:
            for off, cap, head, body in ((f.father, f.parent_cap, fh, fb), (f.mother, f.parent_cap, mh, mb),
                                         (f.expecting, 0x18, eh, eb)):
                references.append((_cstr(original, v.at + off, cap), _i32(original, v.at + head),
                                   _i32(original, v.at + body)))
    if (not dead) if ask is None else ask:
        result.questions = _look_alike_questions(folder, game, slot, people, renames, references)
    asked = dict(renames)
    for q in result.questions:
        new = q.options.get((answers or {}).get(q.key, ""), "")
        if new:
            asked[q.who] = new
    title_map: dict[int, int] = {}
    mask_map: dict[int, int] = {}
    before_ids = {v.at: (_title_identity(original, v.at, f), _mask_identities(game, original, v.at)) for v in people}
    # The per-villager stores of the Head Looks' shape (Head Looks, Gender Presentation, New Believers' Masks
    # Worn): kept by name, sex and parents (A New Home: name, sex and family).
    before_worn = {v.at: _store_identity(game, original, v.at, f) for v in people}
    for v in people:
        new = renames.get(v.identity)
        if new:
            _put_name(after, v.at, f.name_cap, new)
    # Namesakes with the same looks, numbered one by one (`ordered`; the owner, 2026-10-20): in the
    # save the oldest is the first name, villagers of one age in the save's record order.
    ordered = _ordered_in_save(result, people, ordered or {}, renames)
    for key, names in ordered.items():
        for v, new in zip(_holders(people, key), names):
            _put_name(after, v.at, f.name_cap, new)
            result.numbered.append(((*key, v.age), new))
    if f.father is not None:
        # A parent is the renamed villager only by name AND looks: a dead namesake is not.
        fh, fb, mh, mb, eh, eb = f.looks
        for v in people:
            for off, cap, head, body in ((f.father, f.parent_cap, fh, fb), (f.mother, f.parent_cap, mh, mb),
                                         (f.expecting, 0x18, eh, eb)):
                parent = (_cstr(original, v.at + off, cap), _i32(original, v.at + head),
                          _i32(original, v.at + body))
                if parent in asked:
                    _put_name(after, v.at + off, cap, asked[parent])
                elif parent in ordered and (head, body) != (eh, eb):
                    result.untied.append(f"the save: {v.name}'s {'father' if off == f.father else 'mother'} "
                                         f"{parent[0]} (head {parent[1]}, body {parent[2]})")
                elif parent in ordered:
                    result.untied.append(f"the save: the father {v.name} is expecting a child by, {parent[0]} "
                                         f"(head {parent[1]}, body {parent[2]})")
    # A title or mask is kept by an identity two villagers may share (the same name and likes, or
    # name and parents).  Given different names, the game could no longer tell which of them a
    # title or mask was for: when such an identity is in use in a titles or mask file, that is
    # refused rather than guessed (Codex, #553).  An identity no file holds decides nothing.
    #
    # Custom titles are resolved PER VILLAGER (v1.35.72): two villagers who share a title identity
    # but get different new ones are no conflict while the titles file's entry for that identity
    # can be tied to exactly one of them by the looks it keeps (the game's own load does the same,
    # vv_titles_file.could_be).  An entry that can not -- no looks kept, contested, or two who could
    # both be them -- is still refused rather than guessed (Codex, #553).  Masks and the Former
    # Heathens keep nothing to tell the two apart by, so they are refused as before.
    owner: dict[int, tuple[int, str]] = {}
    conflicts: dict[int, str] = {}
    holders: dict[int, list[tuple]] = {}
    worn_owner: dict[int, tuple[int, str]] = {}
    worn_conflicts: dict[int, str] = {}
    worn_map: dict[int, int] = {}
    for v in people:
        old_title, old_masks = before_ids[v.at]
        new_title, new_masks = _title_identity(after, v.at, f), _mask_identities(game, after, v.at)
        if old_title and new_title:
            holders.setdefault(old_title, []).append((v, new_title))
        for old_id, new_id in zip(old_masks, new_masks):
            if not old_id or not new_id:
                continue
            seen = owner.setdefault(old_id, (new_id, v.name))
            if seen[0] != new_id:
                conflicts[old_id] = f"{seen[1]} and {v.name}"
        for old_id, new_id in zip(old_masks, new_masks):
            if old_id and new_id and old_id != new_id:
                mask_map[old_id] = new_id
        old_worn, new_worn = before_worn[v.at], _store_identity(game, after, v.at, f)
        seen = worn_owner.setdefault(old_worn, (new_worn, v.name))
        if seen[0] != new_worn:
            worn_conflicts[old_worn] = f"{seen[1]} and {v.name}"
        if old_worn != new_worn:
            worn_map[old_worn] = new_worn
    title_split: dict[int, list[tuple]] = {}
    title_conflicts: dict[int, str] = {}
    for old_title, held in holders.items():
        if len({new for _v, new in held}) > 1:
            title_split[old_title] = held
            title_conflicts[old_title] = f"{held[0][0].name} and {held[1][0].name}"
        elif held[0][1] != old_title:
            title_map[old_title] = held[0][1]
    # The graves of the dead renamed (Number Duplicate Names, last names for the gone).
    death_ages = _death_ages(folder, game, slot) if dead else {}
    graves = _rename_graves(after, game, renames, death_ages, result) if dead else []
    result.changes.append(Change(path, original, bytes(after), "the save"))
    # New Believers' Shrine to the Ancestors keeps the Heathens' graves outside the save: the same rename there.
    if dead:
        graves = graves + _plan_shrine_graves(result, folder, game, slot, renames, death_ages, graves)
    _plan_grave_files(result, folder, game, slot, graves, _renamed_bodies(game, people, original, after, f.name_cap)
                      if dead else None)

    data_dir = folder / tools.DATA
    _plan_masks(result, game, slot, data_dir, mask_map, conflicts)
    # The Custom Titles file: version 3 (84-byte entries, v1.35.70) or 2 (40 bytes); the identity is the
    # second dword of either (native/shared/custom_titles.h, src/vv_titles_file.py).
    _plan_u32_file(result, _data_file(folder, "Custom Titles", f"Custom Titles - Save {slot}.dat"),
                   b"VCT1", {3: 84, 2: 40}, game, 16, 4, title_map, "custom titles", {},
                   _split_titles_resolver(game, original, title_split, title_conflicts,
                                          _sex_changed(folder, slot)))
    if game == 5:
        _plan_u32_file(result, _data_file(folder, "Former Heathens", f"Former Heathens - Save {slot}.dat"),
                       b"VFH1", {1: 8}, game, 16, 0, title_map, "former Heathens", title_conflicts)
        _plan_look_store(result, _data_file(folder, "Heathens Keep Masks", f"Masks Worn - Save {slot}.dat"),
                         (b"VKM1",), game, worn_map, worn_conflicts, "the masks worn")
        # New Believers' Heathen Aging file (native/vvfp_heathen_aging): former villagers, born Heathens and expecting
        # mothers by the same identity; version 2, the count at +12, 8-byte entries after a 20-byte header.
        _plan_u32_file(result, _data_file(folder, "Heathen Aging", f"Heathen Aging - Save {slot}.dat"),
                       b"VHA1", {2: 8}, game, 20, 0, title_map, "Heathen Aging", title_conflicts)
        # ...and its Heathen Couples file (native/shared/heathen_evo.h section 5): the woman's and the man's
        # identities at +0 and +4 of each 16-byte entry after a 20-byte header; version 1.
        _plan_u32_file(result, _data_file(folder, "Heathen Couples", f"Heathen Couples - Save {slot}.dat"),
                       b"VHC1", {1: 16}, game, 20, 0, title_map, "Heathen Couples", title_conflicts,
                       more_fields=(4,))
        # ...and its Heathen Parents file (heathen_evo.h section 5; kin only): a delivered baby's, its carrier's and its
        # other parent's identities at +0, +4 and +8 of each 16-byte entry after a 20-byte header; version 1.
        _plan_u32_file(result, _data_file(folder, "Heathen Parents", f"Heathen Parents - Save {slot}.dat"),
                       b"VHP1", {1: 16}, game, 20, 0, title_map, "Heathen Parents", title_conflicts,
                       more_fields=(4, 8))
        # ...and its Heathen Tribe file (heathen_evo.h section 5): 8 words (version 1), 11 (version 2) or 12 (version
        # 3) after a 20-byte header, the two Rascal caps (1 or 2, never an identity), the six purple masters'
        # identities, (version 2) the timers' small counts, never an identity either, and (version 3) the first
        # purple Devotion master's identity.
        _plan_u32_file(result, _data_file(folder, "Heathen Tribe", f"Heathen Tribe - Save {slot}.dat"),
                       b"VHT1", {1: 4, 2: 4, 3: 4}, game, 20, 0, title_map, "Heathen Tribe", title_conflicts)
        # ...and Heathen Life's Heathen Training file (native/vvfp_heathen_life): each untrained Heathen's chosen
        # skill by identity at +0 of each 8-byte entry (identity, skill) after a 20-byte header; version 1
        # (Codex, PR #899: a renamed Heathen keeps their training).
        _plan_u32_file(result, _data_file(folder, "Heathen Training", f"Heathen Training - Save {slot}.dat"),
                       b"VHS1", {1: 8}, game, 20, 0, title_map, "Heathen Training", title_conflicts)
    _plan_look_store(result, _data_file(folder, "Head Looks", f"Head Looks - Save {slot}.dat"), (b"VHL2", b"VHL1"),
                     game, worn_map, worn_conflicts, "the head looks")
    _plan_look_store(result, _data_file(folder, "Gender Presentation", f"Gender Presentation - Save {slot}.dat"),
                     (b"VGP1",), game, worn_map, worn_conflicts, "the gender presentations")
    # The skin tones (native/vvfp_skin_tones): the same store with two bytes a villager ('VST2': the tone and
    # the birth tone), or one in its first layout ('VST1').
    _plan_look_store(result, _data_file(folder, "Skin Tones", f"Skin Tones - Save {slot}.dat"), (b"VST2", b"VST1"),
                     game, worn_map, worn_conflicts, "the skin tones", value_bytes={b"VST2": 2})
    if game == 1:
        _plan_vv1_parentage(result, folder, data_dir, slot, people, renames, asked, by_name)
    _plan_unaccounted(result, game, slot, data_dir, renames, asked, by_name,
                      _dead_names(folder, game, slot) if game == 1 else frozenset(), ordered)
    renamed = {name for name, _head, _body in renames}
    # A namesake numbered one by one whose name no other villager (other looks) has: the statistics
    # roster, which keeps names alone, can follow them by count.
    alone = {key[0]: names for key, names in ordered.items()
             if key[0] not in renamed and all(v.identity == key for v in people if v.name == key[0])}
    _plan_statistics(result, game, slot, data_dir, by_name, renamed | {k[0] for k in ordered}, alone,
                     _dead_names(folder, game, slot))
    _plan_logs(result, folder, game, slot, asked, by_name, dead, renamed, ordered)
    _plan_family_trees(result, folder, game, slot, asked)
    _plan_own_rules(result, folder, game, slot, asked)
    if result.untied:
        result.notes.append("These records name one of the villagers numbered one by one and cannot be tied to "
                            "which, so they keep the name: " + "; ".join(result.untied) + ".")
    try:
        import vv_tribe_rename
        tribe = vv_tribe_rename.save_name({g.number: g for g in vv_tribe_rename.GAMES}[game], original)
        village = vv_tribe_rename.village_header(tribe, slot) if tribe else None
    except (KeyError, ValueError):
        village = None
    _plan_answers(result, folder, game, slot, asked, village)
    return result


def _plan_answers(result: Plan, folder: Path, game: int, slot: int, renames: dict[tuple, str],
                  village: str | None = None) -> None:
    """The patcher's own renames, kept in the slot's Log Decisions file (vv_log_decisions ALIAS_KIND):
    the player's remembered answers follow the renamed villagers (src/vv_answered_questions.py), and the
    read-only reconciliation reads the rename as the patcher's own -- a name, or a parent's name, that a
    rename explains is never a question (src/vv_reconcile.py).  Only added to; made when it is not there;
    one that cannot be read is left as it is."""
    import json
    import vv_log_decisions as decisions
    path = decisions.path(folder, game, slot)
    original: bytes | None = None
    kept: list[dict] = []
    if path.exists():
        try:
            original = path.read_bytes()
            data = json.loads(original.decode("utf-8"))
        except (OSError, ValueError, UnicodeError):
            return
        if not isinstance(data, dict) or data.get("version") != decisions.VERSION \
                or not isinstance(data.get("decisions"), list):
            return
        kept = [d for d in data["decisions"] if isinstance(d, dict)]
    known = decisions.aliases(kept)
    when = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    added = [{"kind": decisions.ALIAS_KIND, "village": village, "name": name, "head": head, "body": body,
              "field": new, "verdict": "renamed", "edited": False, "date": when}
             for (name, head, body), new in sorted(renames.items(), key=lambda kv: (str(kv[0]), kv[1]))
             if new and new != name and known.get((name, head, body)) != (new, head, body)]
    if added:
        result.changes.append(Change(path, original, decisions.encode(kept + added), "the answered questions"))


def _look_alike_questions(folder: Path, game: int, slot: int, people: list[Living],
                          renames: dict[tuple, str], references: list[tuple] = ()) -> list[Question]:
    """One question per (name, head, body) the logs or the save's parent `references` name that
    is a renamed villager's old name but no living villager's looks, and no dead villager's
    record: is it them?"""
    import vv_log_additions as additions
    checker = tools.load_checker()
    living_ids = {v.identity for v in people}
    renamed_by_name: dict[str, list[tuple[Living, str]]] = {}
    for v in people:
        if v.identity in renames:
            renamed_by_name.setdefault(v.name, []).append((v, renames[v.identity]))
    dead: set[tuple] = set()
    seen: dict[tuple, int] = {}
    for who in references:
        if who[0] in renamed_by_name and who not in living_ids:
            seen[who] = seen.get(who, 0) + 1
    villages = additions.current_villages(folder, game, slot)
    for path in checker.log_files(folder):
        lines = additions.read_lines(path)
        for b in additions.blocks(path, lines):
            if not b.of(slot, game, villages):
                continue
            if b.heading.startswith(("Death", "Disappeared", "Epitaph")):
                dead.add(b.identity)
                continue
            for k, line in enumerate(b.lines):
                m = PERSON_LINE.match(line)
                if not m:
                    continue
                who = additions._who_at(lines, b.start + k)
                if who[0] in renamed_by_name and who not in living_ids and who[1] is not None:
                    seen[who] = seen.get(who, 0) + 1
    out = []
    for who, count in sorted(seen.items(), key=lambda kv: (kv[0][0], kv[0][1] or 0, kv[0][2] or 0)):
        if who in dead:
            continue
        options = {f"Yes: {v.name} (now head {v.head}, body {v.body}) -> {new}": new
                   for v, new in renamed_by_name[who[0]]}
        options[NOT_THEM] = ""
        out.append(Question(
            f"who|{who[0]}|{who[1]}|{who[2]}",
            f"{count} record(s) name {who[0]} with head {who[1]} and body {who[2]}, looks no living villager "
            f"has now. Are they the villager you are renaming (before a change of looks)?",
            options, NOT_THEM, who))
    return out


def _replace_u32s(buf: bytearray, at: int, count: int, step: int, mapping: dict[int, int],
                  conflicts: dict[int, str] | None = None) -> int:
    n = 0
    for i in range(count):
        p = at + i * step
        value = struct.unpack_from("<I", buf, p)[0]
        if conflicts and value in conflicts:
            raise LastNamesError(
                f"{conflicts[value]} look the same to the game's custom titles and masks; "
                "give them the same last name (or none to both).")
        if value in mapping:
            struct.pack_into("<I", buf, p, mapping[value])
            n += 1
    return n


def _plan_masks(result: Plan, game: int, slot: int, data_dir: Path, mask_map: dict[int, int],
                conflicts: dict[int, str]) -> None:
    checker = tools.load_checker()
    name = checker.VV_MASK_FILES.get(game, "Village Masks - Save {slot}.dat").format(slot=slot)
    for path in (_data_file(data_dir.parent, "Village Masks", name), data_dir / name):
        if not path.is_file():
            continue
        original = path.read_bytes()
        buf = bytearray(original)
        magic = bytes(buf[:4])
        n = 0
        # Each format as its companion reads it (scripts/vvfp_consistency_check.py read_mask_file);
        # a file too short for its own format is left as it is (Codex, #553).
        if game == 1 and magic == b"VM02" and len(buf) >= 132 + 1024:
            n = _replace_u32s(buf, 132, 256, 4, mask_map, conflicts)
        elif game == 2 and magic in (b"VM04", b"VM06") and len(buf) >= 4 + 1024 + 256:
            n = _replace_u32s(buf, 4, 256, 4, mask_map, conflicts)
        elif game == 3 and magic == b"MSK4" and len(buf) >= 260 + 1024:
            n = _replace_u32s(buf, 260, 256, 4, mask_map, conflicts)
        elif game == 4 and magic == b"VVMK" and len(buf) >= 12:
            version, count = struct.unpack_from("<II", buf, 4)
            if version in (2, 3) and count in (150, 256) and len(buf) >= 12 + count * (9 if version == 3 else 5):
                n = _replace_u32s(buf, 12 + count, count, 4, mask_map, conflicts)
                if version == 3:
                    n += _replace_u32s(buf, 12 + count * 5, count, 4, mask_map, conflicts)
            else:
                result.notes.append(f"{path.name} is not a mask file this game reads; left as it is.")
        elif game == 5 and magic in (b"VM05", b"VM06", b"VM25", b"VM26"):
            count = 150 if magic in (b"VM05", b"VM06") else 256
            if len(buf) >= 4 + count * 4 + count // 2:
                n = _replace_u32s(buf, 4, count, 4, mask_map, conflicts)
        if n:
            result.changes.append(Change(path, original, bytes(buf), "the masks"))


def _store_identity(game: int, data, at: int, f: Fields) -> int:
    """The identity the Head Looks' store keeps a villager by, whose name is at `at` (native/vvfp_head_look
    hl_identity, as Gender Presentation and New Believers' Masks Worn use it): the name, 0xFF, then the stable part
    -- the sex dword, then the father's name, 0xFE, the mother's name, 0xFD (A New Home: the family dword) --
    folded in as one dword."""
    def text(h: int, raw: bytes, cap: int) -> int:
        return _fnv(h, bytes(raw[:cap]).split(b"\0", 1)[0])
    stable = _fnv(FNV_BASIS, bytes(data[at + f.sex:at + f.sex + 4]))
    if game == 1:
        stable = _fnv(stable, bytes(data[at + f.family:at + f.family + 4]))
    else:
        stable = _fnv(text(stable, data[at + f.father:], 0x19), b"\xfe")
        stable = _fnv(text(stable, data[at + f.mother:], 0x19), b"\xfd")
    stable = stable or 1
    h = _fnv(text(FNV_BASIS, data[at:], f.name_cap), b"\xff")
    h = ((h ^ stable) * 16777619) & 0xFFFFFFFF
    return h or 1


def _worn_identity(data, at: int, f: Fields) -> int:
    """New Believers' Masks Worn identity (native/vvfp_heathens_keep_masks: the Head Looks' store's)."""
    return _store_identity(5, data, at, f)


def _plan_look_store(result: Plan, path: Path, magics: tuple[bytes, ...], game: int, mapping: dict[int, int],
                     conflicts: dict[int, str], what: str, value_bytes: dict[bytes, int] | None = None) -> None:
    """A per-villager file of the Head Looks' store (native/vvfp_head_look/head_look_store.inc: u32 magic, game,
    count; u32 roster[count], u32 id[count], u8 value[count]; or its first layout 'VHL1': the roster and the
    values): every identity renamed carried in the roster and the ids, every other byte as it was.  A file that is
    not exactly its own format of this game is left as it is.  `value_bytes`: the bytes a villager's value takes
    under each magic that keeps more than one (the skin tones' second byte)."""
    if not path.is_file() or not mapping:
        return
    original = path.read_bytes()
    if len(original) < 12 or original[:4] not in magics or struct.unpack_from("<I", original, 4)[0] != game:
        result.notes.append(f"{path.name} is not a file of {what} this patcher writes; left as it is.")
        return
    count = struct.unpack_from("<I", original, 8)[0]
    ids = 1 if original[:4] == b"VHL1" else 2              # the first layout keeps the roster alone
    if count not in (150, 256) or len(original) != 12 + count * (4 * ids + (value_bytes or {}).get(original[:4], 1)):
        result.notes.append(f"{path.name} is damaged (its length does not match its count); left as it is.")
        return
    used = {struct.unpack_from("<I", original, 12 + 4 * k)[0] for k in range(ids * count)}
    buf = bytearray(original)
    if _replace_u32s(buf, 12, ids * count, 4, mapping, {k: v for k, v in conflicts.items() if k in used}):
        result.changes.append(Change(path, original, bytes(buf), what))


def _split_titles_resolver(game: int, save: bytes, split: dict[int, list[tuple]], names: dict[int, str],
                           sex_changed=frozenset()):
    """For the titles file: the new identity of the entry number `k` whose identity `old` two or more
    villagers share (and are given different new ones), when exactly one of them could be it by the
    looks the entry keeps -- else the refusal."""
    import vv_titles_file

    def resolve(file_data: bytes, k: int, old: int) -> int:
        if old not in split:
            return old
        version = struct.unpack_from("<I", file_data, 4)[0]
        read = vv_titles_file.read(file_data, game)
        refuse = LastNamesError(
            f"{names[old]} look the same to the game's custom titles and masks; "
            "give them the same last name (or none to both).")
        if read is None or read[0] != version or version != vv_titles_file.VERSION:
            raise refuse
        e = read[1][k]
        if not e.known or e.contested:
            raise refuse
        could = [(v, new) for v, new in split[old]
                 if vv_titles_file.could_be(game, e, vv_titles_file.looks_from_save(game, save, v.at),
                                            v.name in sex_changed)]
        could = [new for _v, new in vv_titles_file.narrow(
            e, could, lambda item: vv_titles_file.looks_from_save(game, save, item[0].at))]   # looks break a tie
        if len(could) != 1:
            raise refuse
        return could[0]

    return resolve


def _plan_u32_file(result: Plan, path: Path, magic: bytes, versions: dict[int, int], game: int, header: int,
                   field_at: int, mapping: dict[int, int], what: str,
                   conflicts: dict[int, str], resolve=None, more_fields: tuple[int, ...] = ()) -> None:
    """A file of `count` fixed entries whose u32 at `field_at` (and at each of `more_fields`) is an identity;
    `versions` gives each version's entry size.  A file that is not exactly its own format of this game (magic, a
    known version, the game at offset 8, header + count * entry bytes) is left as it is: games sharing a
    folder share these files' names (Codex, #553)."""
    if not path.is_file():
        return
    original = path.read_bytes()
    if (len(original) < header or original[:4] != magic
            or struct.unpack_from("<I", original, 4)[0] not in versions
            or struct.unpack_from("<I", original, 8)[0] != game):
        result.notes.append(f"{path.name} is not a {what} file this patcher writes; left as it is.")
        return
    entry = versions[struct.unpack_from("<I", original, 4)[0]]
    count = struct.unpack_from("<I", original, 12)[0]
    if len(original) != header + count * entry:
        result.notes.append(f"{path.name} is damaged (its length does not match its count); left as it is.")
        return
    buf = bytearray(original)
    changed = _replace_u32s(buf, header + field_at, count, entry, mapping, conflicts)
    for more in more_fields:
        changed += _replace_u32s(buf, header + more, count, entry, mapping, conflicts)
    for k in range(count if resolve is not None else 0):
        # Entries of an identity several villagers share, each tied to one of them.
        at = header + field_at + k * entry
        old = struct.unpack_from("<I", original, at)[0]
        new = resolve(original, k, old)
        if new != old:
            struct.pack_into("<I", buf, at, new)
            changed = True
    if changed:
        result.changes.append(Change(path, original, bytes(buf), what))


def _dead_names(folder: Path, game: int, slot: int) -> set[str]:
    """Every name a Death or Disappeared record of this slot's village carries."""
    import vv_log_additions as additions
    out = set()
    for b in additions.person_blocks(folder, slot, game):
        if b.heading.startswith(("Death", "Disappeared")) and b.value("Name"):
            out.add(b.value("Name"))
    return out


def _shared_with_the_gone(folder: Path, game: int, slot: int, renames: dict[tuple, str],
                          by_name: dict[str, set]) -> set[str]:
    """The names in `by_name` a Death or Disappeared record of this village carries for a villager who does not take
    the same new name: a line with that name and no looks may be theirs."""
    import vv_log_additions as additions
    return {b.identity[0] for b in additions.person_blocks(folder, slot, game)
            if b.heading.startswith(("Death", "Disappeared")) and b.identity[0] in by_name
            and renames.get(b.identity) not in by_name[b.identity[0]]}


def _plan_vv1_parentage(result: Plan, folder: Path, data_dir: Path, slot: int, people: list[Living],
                        renames: dict[tuple, str], asked: dict[tuple, str], by_name: dict[str, set]) -> None:
    """A New Home's Parentage Records: the roster is matched as the companion matches it -- by
    name and looks when the file recorded them, else by gender, family and name when every living
    holder of those takes one new name (Codex, #553); a father / mother / expected-father name by
    its looks (`asked`: a "yes" to a look-alike question too), or, in an entry written before looks
    were kept, by a name every living holder and no dead villager shares."""
    by_scalar: dict[tuple, set] = {}
    sex_changed = _sex_changed(folder, slot)
    for v in people:
        by_scalar.setdefault((v.name, 1 if v.sex == "Male" else 2, v.family), set()).add(
            renames.get(v.identity, v.name))
        if v.name in sex_changed:       # a villager whose sex changed: the entry may hold the other one
            by_scalar.setdefault((v.name, 2 if v.sex == "Male" else 1, v.family), set()).add(
                renames.get(v.identity, v.name))
    dead = _dead_names(folder, 1, slot)
    for path in (layout.route(data_dir.parent, f"{layout.DATA}\\{layout.PARENTS_VV1}\\"
                                              f"Virtual Villagers 1 Parentage Records - Save {slot}.dat"),
                 data_dir / f"Virtual Villagers 1 Parentage Records - Save {slot}.dat"):
        if not path.is_file():
            continue
        original = path.read_bytes()
        if original[:4] != b"VP02" or len(original) < 12 + 256 * 36 + 256 * 92:
            continue
        buf = bytearray(original)
        n = 0
        left: set[str] = set()
        for i in range(256):
            occ = 12 + i * 36
            if buf[occ] not in (1, 2):
                continue
            name = _cstr(buf, occ + 8, 28)
            new = None
            if buf[occ + 2] and buf[occ + 3]:
                new = renames.get((name, buf[occ + 2] - 1, buf[occ + 3] - 1))
            else:
                news = by_scalar.get((name, buf[occ], _i32(buf, occ + 4)), set())
                new = next(iter(news)) if len(news) == 1 and name not in news else None
            if new:
                _put_name(buf, occ + 8, 28, new)
                n += 1
        # The departed list after the 256 entries (src/vv1_parents_restore.py departed_list): its parents'
        # names follow a renamed parent the same way; its villagers themselves have passed away.
        listed = 0
        if len(buf) > 12 + 256 * 36 + 256 * 92:
            import vv1_parents_restore as parents_file
            found = parents_file.departed_list(bytes(buf))
            if found is None:
                continue                                    # not the companion's list: left as it is
            listed = len(found)
        for e in ([12 + 256 * 36 + i * 92 for i in range(256)]
                  + [12 + 256 * 36 + 256 * 92 + 8 + k * 128 + 36 for k in range(listed)]):
            for looks, at in ((0, 8), (2, 36), (4, 64)):
                name = _cstr(buf, e + at, 28)
                if not name:
                    continue
                if buf[e + looks] and buf[e + looks + 1]:
                    new = asked.get((name, buf[e + looks] - 1, buf[e + looks + 1] - 1))
                else:
                    news = by_name.get(name, set())
                    new = next(iter(news)) if len(news) == 1 and name not in dead else None
                    if new is None and news - {name}:
                        left.add(name)
                if new:
                    _put_name(buf, e + at, 28, new)
                    n += 1
        _left(result, path, left)
        if n:
            result.changes.append(Change(path, original, bytes(buf), "A New Home's parents"))


def _plan_unaccounted(result: Plan, game: int, slot: int, data_dir: Path, renames: dict[tuple, str],
                      asked: dict[tuple, str], by_name: dict[str, set] | None = None,
                      dead: frozenset | set = frozenset(), ordered: dict[tuple, list[str]] | None = None) -> None:
    ordered = ordered or {}
    name = f"Virtual Villagers {game} Villagers at Last Save - Save {slot}.dat"
    rec = RECORD[game]
    for path in (layout.route(data_dir.parent, f"{layout.DATA}\\Unaccounted Villagers\\{name}"),
                 data_dir / f"Virtual Villagers {game} Village Roster - Save {slot}.dat"):
        if not path.is_file():
            continue
        original = path.read_bytes()
        if original[:4] != b"VCR1" or len(original) < 32:
            continue
        version = struct.unpack_from("<I", original, 4)[0]
        count, lo, hi = struct.unpack_from("<III", original, 12)
        rec_name = RECORD[game]["name"]
        # Version 3 (A New Home): each entry ends with the villager's parents' names, 2 x char[32]
        # (native/vvfp_cause_of_death/cod_roster.inc).
        tail = 64 if version == 3 and game == 1 else 0
        if not lo <= rec_name < hi or len(original) != 32 + count * (16 + hi - lo + tail):
            result.notes.append(f"{path.name} is damaged or another build's; left as it is.")
            continue
        size = 16 + (hi - lo) + tail
        buf = bytearray(original)
        n = 0
        # The namesakes numbered one by one: the roster's entries of each, in its order (the save's
        # record order at the last save), tied when it holds as many as the save does.
        cap = FIELDS[game].name_cap
        found: dict[tuple, list[tuple[int, None]]] = {}
        for i in range(count):
            base = 32 + i * size + 16 - lo
            if base + hi > len(buf):
                break
            own = (_cstr(original, base + rec["name"], cap), _i32(original, base + rec["head"]),
                   _i32(original, base + rec["body"]))
            if own in ordered:
                found.setdefault(own, []).append((base + rec["name"], None))
        for key, occurrences in found.items():
            tied = _tie(occurrences, ordered[key])
            if tied is None:
                result.untied.append(f"{path.name}: {len(occurrences)} entr(ies) for {key[0]}")
                continue
            for at, new in tied.items():
                _put_name(buf, at, cap, new)
                n += 1
        # A parent kept by name alone is renamed only when that name is one villager's: every living
        # holder takes the one new name (`by_name`) and no dead villager has the name (as the parents
        # in A New Home's Parentage Records are).
        if by_name is not None:
            by_parent_name = {old: news for old, news in by_name.items() if old not in dead}
        else:
            by_parent_name = {}
            for (old, _head, _body), new in renames.items():
                by_parent_name.setdefault(old, set()).add(new)
        for i in range(count):
            base = 32 + i * size + 16 - lo
            if base + hi > len(buf):
                break
            if tail:
                for at in (32 + i * size + size - 64, 32 + i * size + size - 32):
                    parent = _cstr(original, at, 32)
                    news = by_parent_name.get(parent, set())
                    if parent and len(news) == 1:
                        _put_name(buf, at, 32, next(iter(news)))
                        n += 1
            cap = FIELDS[game].name_cap
            own = (_cstr(buf, base + rec["name"], cap), _i32(buf, base + rec["head"]), _i32(buf, base + rec["body"]))
            if own in renames:
                _put_name(buf, base + rec["name"], cap, renames[own])
                n += 1
            for key in ("father", "mother", "expecting"):
                if key in rec:
                    at, head, body = rec[key]
                    width = 0x18 if key == "expecting" else FIELDS[game].parent_cap
                    parent = (_cstr(original, base + at, width), _i32(original, base + head),
                              _i32(original, base + body))
                    if parent in asked:
                        _put_name(buf, base + at, width, asked[parent])
                        n += 1
                    elif parent in ordered:
                        result.untied.append(f"{path.name}: a {key} named {parent[0]}")
        if n:
            result.changes.append(Change(path, original, bytes(buf), "the Unaccounted roster"))


def _plan_family_trees(result: Plan, folder: Path, game: int, slot: int, renames: dict[tuple, str]) -> None:
    """The Family Tree Maker's edits for this save -- its edits file and the save's .vvtree files --
    keyed by each villager's name, re-keyed so the marks, text, sizes and places follow them
    (Codex, #555)."""
    import json
    import vv_family_tree as ft
    import vv_tribe_rename
    paths = [ft.Edits.path(folder, game, slot)]
    try:                                        # a reused slot's old tribe keeps its own tree (Codex, #557)
        tribe = vv_tribe_rename.save_name({g.number: g for g in vv_tribe_rename.GAMES}[game],
                                          save_path(folder, game, slot).read_bytes())
    except (OSError, KeyError, ValueError):
        tribe = None
    trees = Path(folder) / ft.TREES
    if trees.is_dir():
        for path in sorted(trees.glob(f"*{ft.TREE_SUFFIX}")):
            if lp.is_link(path):                # a tree that is a link is another file: never edited through it
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and (data.get("game"), data.get("slot")) == (game, slot) \
                    and tribe and data.get("tribe") == tribe:
                paths.append(path)
    for path in paths:
        if not path.is_file():
            continue
        original = path.read_bytes()
        updated = ft.renamed_keys(original.decode("utf-8"), renames).encode("utf-8")
        if updated != original:
            result.changes.append(Change(path, original, updated, "the family tree's edits"))


def _first_line(path: Path) -> str:
    try:
        return path.read_bytes().decode(GAME_TEXT).split("\n", 1)[0].rstrip("\r")
    except OSError:
        return ""


def _left(result: Plan, path: Path, names: set[str]) -> None:
    """A note: lines of `path` naming a renamed villager without saying which one keep the name."""
    if names:
        result.notes.append(f"{path.name} names {', '.join(sorted(names))} without saying which villager, so "
                            "those lines keep the name.")


def statistics_file_is(folder: Path, game: int, slot: int, path: Path) -> bool:
    """Whether the slot's Villagers Counted roster or Village Elders file `path` is this game's: games sharing a
    folder share these files' names (_plan_statistics)."""
    if path.name.startswith("Village Elders"):
        return _first_line(path) == f"VVFP VILLAGE ELDERS v2 game={game}"
    return (_first_line(_data_file(Path(folder), "Village Statistics", f"Village Statistics - Save {slot}.dat"))
            == f"VVFP VILLAGE STATISTICS v1 game={game}")


def _plan_statistics(result: Plan, game: int, slot: int, data_dir: Path, by_name: dict[str, set],
                     renamed: set[str] = frozenset(), alone: dict[str, list[str]] | None = None,
                     dead_names: set[str] | frozenset = frozenset()) -> None:
    """The Village Statistics roster and Village Elders.  `alone`: the names of namesakes numbered one
    by one that no other villager has, with their new names: the roster's lines of such a name are
    renamed in its order when it holds exactly as many (the roster counts villagers; it keeps no looks).  Games sharing a folder share these
    files' names (Codex, #553): the Elders file names its game on its first line, and the roster
    (which does not) is this game's only when the slot's "Village Statistics - Save N.dat" says so.
    A name these files hold for more than one new name stays, and is reported (Codex, #557).

    An elder's line that is closed -- the elder dead or gone -- and a parent named on any line are
    renamed only when no Death or Disappeared record carries the name (`dead_names`): the living
    villagers are all `by_name` knows, so a dead namesake's line took the living one's new name and
    the two elders' lines read as one villager's (the identity audit, case 5).  Such a line keeps the
    name, and is reported."""
    unique = {old: next(iter(news)) for old, news in by_name.items() if len(news) == 1}
    unique_living_only = {old: new for old, new in unique.items() if old not in dead_names}
    roster = layout.route(data_dir.parent, f"{layout.DATA}\\Village Statistics\\Villagers Counted - Save {slot}.dat")
    statistics = _first_line(_data_file(data_dir.parent, "Village Statistics", f"Village Statistics - Save {slot}.dat"))
    if roster.is_file() and statistics != f"VVFP VILLAGE STATISTICS v1 game={game}":
        result.notes.append(f"{roster.name} may be another game's (its Village Statistics file does not "
                            "name this game); left as it is.")
    elif roster.is_file():
        original = roster.read_bytes()
        lines = original.decode(GAME_TEXT).split("\n")
        changed = False
        left = set()
        alone = alone or {}
        found: dict[str, list[tuple[int, None]]] = {}
        for k, line in enumerate(lines):
            parts = line.split("\t")
            if len(parts) == 3 and parts[1] in alone:
                found.setdefault(parts[1], []).append((k, None))
        for old, occurrences in found.items():
            tied = _tie(occurrences, alone[old])
            if tied is None:
                result.untied.append(f"{roster.name}: {len(occurrences)} line(s) for {old}")
                continue
            for k, new in tied.items():
                parts = lines[k].split("\t")
                parts[1] = new[:31]
                lines[k] = "\t".join(parts)
                changed = True
        for k, line in enumerate(lines):
            parts = line.split("\t")
            if len(parts) == 3 and parts[1] in unique:
                parts[1] = unique[parts[1]][:31]
                lines[k] = "\t".join(parts)
                changed = True
            elif len(parts) == 3 and parts[1] in renamed and parts[1] not in found:
                left.add(parts[1])
        _left(result, roster, left)
        if changed:
            result.changes.append(Change(roster, original, "\n".join(lines).encode(GAME_TEXT),
                                        "the statistics roster"))
    elders = _data_file(data_dir.parent, "Village Elders", f"Village Elders - Save {slot}.dat")
    if elders.is_file() and _first_line(elders) != f"VVFP VILLAGE ELDERS v2 game={game}":
        result.notes.append(f"{elders.name} is not this game's version 2 Village Elders file; left as it is.")
    elif elders.is_file():
        original = elders.read_bytes()
        lines = original.decode(GAME_TEXT).split("\n")
        changed = False
        left = set()
        for k, line in enumerate(lines):
            parts = line.split("\t")
            if parts and parts[0] == "E" and len(parts) >= 5:
                # "E <record> <name> <father> <mother> <gone> <open>": an open line is a living elder.
                is_open = len(parts) >= 7 and parts[6].rstrip("\r") == "1"
                for col in (2, 3, 4):
                    names = unique if col == 2 and is_open else unique_living_only
                    if parts[col].rstrip("\r") in names:
                        tail = "\r" if parts[col].endswith("\r") else ""
                        parts[col] = names[parts[col].rstrip("\r")][:39] + tail
                        changed = True
                    elif parts[col].rstrip("\r") in renamed or parts[col].rstrip("\r") in unique:
                        left.add(parts[col].rstrip("\r"))
                lines[k] = "\t".join(parts)
        _left(result, elders, left)
        if changed:
            result.changes.append(Change(elders, original, "\n".join(lines).encode(GAME_TEXT), "the Village Elders"))


# ---------------------------------------------------------------------------
# The logs
# ---------------------------------------------------------------------------

# "First:" / "Second:" are the two Heathens of a "Couple formed" record (Codex, #883): each their own record,
# with their looks nested under them like a Child's.
PERSON_LINE = re.compile(r"^(\s+)(Name|Child|Mother|Father|First|Second): (.*)$")
# The carrier's note of a Birth ("named as the Father") or a Conception ("named as the Mother") record.
CARRIED_NOTE = re.compile(r"^(  Note: Carried by )(.+), who is male \(named as the (Father|Mother); (.+) is named as "
                          r"the (Mother|Father)\)(.*)$")


def _plan_logs(result: Plan, folder: Path, game: int, slot: int, renames: dict[tuple, str],
               by_name: dict[str, set], dead: bool = False, renamed: set[str] = frozenset(),
               ordered: dict[tuple, list[str]] | None = None) -> None:
    """Every record of a renamed villager: a "Name:" / "Child:" / "Mother:" / "Father:" line whose
    name, head and body are theirs.  A Death, Disappeared or Epitaph record is never theirs when
    only the living are renamed.  A line without looks is renamed when the name alone is unique
    among those renamed, and no dead or departed villager who keeps the name has it; one naming a
    renamed villager without saying which stays, and is reported.

    `ordered` (namesakes with the same looks, numbered one by one): a villager's OWN record ("Name:",
    "Child:") is tied to one of them place by place (_tie): within one History snapshot, among the
    Birth records, among the Arrived records, ... of a file -- when the place names as many of them as
    the save holds, by age where the records give each one's, else in the order the game wrote them.
    A place naming fewer or more, and a parent line ("Mother:", "Father:"), cannot be tied: it keeps
    the name and is said (Plan.untied)."""
    import vv_log_additions as additions
    checker = tools.load_checker()
    villages = additions.current_villages(folder, game, slot)
    ordered = ordered or {}
    gone = _shared_with_the_gone(folder, game, slot, renames, by_name)
    alone = {old: next(iter(news)) for old, news in by_name.items() if len(news) == 1 and old not in gone}
    for path in checker.log_files(folder):
        original = path.read_bytes()
        crlf = b"\r\n" in original
        lines = original.decode(GAME_TEXT).replace("\r\n", "\n").split("\n")
        n = 0
        left = set()
        if ordered:
            places: dict[tuple, list[tuple[int, int | None]]] = {}
            parents: dict[tuple, int] = {}
            for b in additions.blocks(path, lines):
                if not b.of(slot, game, villages):
                    continue
                for k, line in enumerate(b.lines):
                    m = PERSON_LINE.match(line)
                    if not m:
                        continue
                    who = additions._who_at(lines, b.start + k)
                    key = (m.group(3).strip(), who[1], who[2])
                    if key not in ordered:
                        continue
                    if m.group(2) in ("Mother", "Father") or b.heading == "Appearance changed":
                        parents[key] = parents.get(key, 0) + 1
                        continue
                    age = b.int_value("Age")
                    kind = b.heading.split(" ")[0] if b.heading else ""
                    places.setdefault((key, b.date, kind), []).append((b.start + k, age))
            for (key, date, kind), occurrences in places.items():
                tied = _tie(occurrences, ordered[key])
                if tied is None:
                    result.untied.append(f"{path.name}: {len(occurrences)} {kind or 'record'} record(s) of "
                                         f"{key[0]}" + (f" ({date})" if date else ""))
                    continue
                for at, new in tied.items():
                    m = PERSON_LINE.match(lines[at])
                    lines[at] = f"{m.group(1)}{m.group(2)}: {new}"
                    n += 1
            for key, count in parents.items():
                result.untied.append(f"{path.name}: {count} parent line(s) naming {key[0]}")
        for b in additions.blocks(path, lines):
            if not b.of(slot, game, villages) or not dead and b.heading.startswith(
                    ("Death", "Disappeared", "Epitaph")):
                continue
            for k, line in enumerate(b.lines):
                # A Birth's or Conception's "Note: Carried by <carrier>, who is male (named as the Father; <other>
                # is named as the Mother)" (the parents follow their sex, 2026-11-27): each name follows the
                # parent line it names, by that line's name and looks, as the person lines below do (Codex, #887).
                c = CARRIED_NOTE.match(line)
                if c:
                    texts = []
                    for name, label in ((c.group(2), c.group(3)), (c.group(4), c.group(5))):
                        parent = additions._sub_identity(b, label)
                        new = None
                        if parent is not None and parent[0] == name.strip():
                            new = renames.get(parent)
                            if new is None and parent[1] is None:
                                new = alone.get(name.strip())
                        texts.append(new or name)
                    rebuilt = (f"{c.group(1)}{texts[0]}, who is male (named as the {c.group(3)}; {texts[1]} is named "
                               f"as the {c.group(5)}){c.group(6)}")
                    if rebuilt != line:
                        lines[b.start + k] = rebuilt
                        n += 1
                    continue
                m = PERSON_LINE.match(line)
                if not m:
                    continue
                name = m.group(3).strip()
                who = additions._who_at(lines, b.start + k)
                if b.heading == "Appearance changed":   # the villager by the look they changed from
                    head, body = b.value("Old head"), b.value("Old body")
                    if head and body and head.lstrip("-").isdigit() and body.lstrip("-").isdigit():
                        who = (name, int(head), int(body))
                new = renames.get((name, who[1], who[2]))
                if new is None and who[1] is None:
                    new = alone.get(name)
                if new:
                    lines[b.start + k] = f"{m.group(1)}{m.group(2)}: {new}"
                    n += 1
                elif who[1] is None and name in renamed:
                    left.add(name)
        _left(result, path, left)
        if n:
            text = "\n".join(lines)
            if crlf:
                text = text.replace("\n", "\r\n")
            result.changes.append(Change(path, original, text.encode(GAME_TEXT), "the logs"))
    _plan_repairs_logs(result, folder, game, slot, by_name, villages, renames)


def _plan_repairs_logs(result: Plan, folder: Path, game: int, slot: int, by_name: dict[str, set],
                       villages, renames: dict[tuple, str] | None = None) -> None:
    """The Repairs log (which the checker's log list leaves out) names villagers in its own words --
    "Pregnancy: Chapa Wanjiko -- father Usutu Bahati" -- with no looks, so a name there is renamed
    only when it is one villager's alone (`by_name`), as a whole name: "Kaula Bahati" never touches
    "Kaula Bahati I" (the owner: renames are retroactive in every log, and the logs match the save)."""
    import vv_log_additions as additions
    checker = tools.load_checker()
    unique = {old: next(iter(news)) for old, news in by_name.items() if len(news) == 1 and old.strip()}
    if renames is not None and unique:
        # Unique among every villager the logs know, not just the living: a buried namesake who keeps
        # their name keeps every line too (Codex, #566).
        logged: dict[str, set] = {}
        lookless: set[str] = set()
        for b in additions.person_blocks(Path(folder), slot, game):
            name, head, body = b.identity
            if name not in unique:
                continue
            if head is not None and body is not None:
                logged.setdefault(name, set()).add((name, head, body))
            elif b.heading.startswith(("Death", "Disappeared", "Left", "Unaccounted")):
                # A gone villager's older record without looks may be a namesake's: not unique
                # (Codex, #566).
                lookless.add(name)
        for _b, _label, person in additions.family_people(Path(folder), slot, game):   # known from these alone
            if person.name in unique:
                logged.setdefault(person.name, set()).add((person.name, person.head, person.body))
        renamed = set(renames)
        unique = {old: new for old, new in unique.items()
                  if old not in lookless and logged.get(old, set()) <= renamed}
    if not unique:
        return
    # A whole name only: after the start of the line or a space, and followed by what ends a name in
    # the log's sentences (" --", " (", ",", ")", ";", A New Home's "... expected father <name> cleared"
    # or the end of the line) -- so renaming "Kaula"
    # never touches "Kaula Bahati" (review, 2026-10-07).
    pattern = re.compile(r"(?:^|(?<=[\s:]))(" + "|".join(re.escape(n) for n in sorted(unique, key=len, reverse=True))
                         + r")(?=\s--|\s\(|[,);]|\scleared\b|\s*$)")
    # The older layout's roots, then each save's own.  Never through a link (lp.walk): rglob enters a junction, so a
    # log outside the save folder would be edited, or the walk would loop; a log that is itself a link is never
    # listed either.
    walked = [p for root in checker.log_roots(Path(folder)) if root.is_dir()
              for p in sorted(f for f in lp.walk(root, errors=[]) if f.match("*.txt"))]
    # Each file once (lp.unique_by_real), by the first path that reaches it: two changes of one file, each worked
    # out from the same reading, would be written one over the other.
    for path in lp.unique_by_real(walked):
        if path.parent.name not in ("Repairs", layout.REPAIRS_LOGS):
            continue
        original = path.read_bytes()
        crlf = b"\r\n" in original
        lines = original.decode(GAME_TEXT).replace("\r\n", "\n").split("\n")
        n = 0
        for b in additions.blocks(path, lines):
            if not b.of(slot, game, villages):
                continue
            for k in range(len(b.lines)):
                line = lines[b.start + k]
                new_line, count = pattern.subn(lambda m: unique[m.group(1)], line)
                if count:
                    lines[b.start + k] = new_line
                    n += count
        if n:
            text = "\n".join(lines)
            if crlf:
                text = text.replace("\n", "\r\n")
            result.changes.append(Change(path, original, text.encode(GAME_TEXT), "the Repairs log"))


# ---------------------------------------------------------------------------
# Applying
# ---------------------------------------------------------------------------

@dataclass
class Result:
    renamed: dict[tuple, str]
    files: list[Path]
    backup: vv_save_backup.BackupResult


def _write(path: Path, data: bytes) -> None:
    temporary = path.with_name(path.name + ".lastnames-tmp")
    try:
        with temporary.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise
    if path.read_bytes() != data:
        raise LastNamesError(f"{path.name} did not read back as written.")


def give_last_names(folder: Path, game: int, slot: int, chosen: dict[tuple, str],
                    processes: vv_save_backup.ProcessController | None = None,
                    now: datetime | None = None, answers: dict[str, str] | None = None,
                    rule: str | None = None, mine: dict[tuple, str] | None = None,
                    whole: set[str] | None = None) -> Result:
    """Rename the chosen living villagers everywhere.  Refused (nothing changed) while the game
    runs; the save folder is backed up first; any failure puts every changed file back."""
    folder = Path(folder)
    controller = processes if processes is not None else vv_save_backup.WindowsProcesses()
    tools._refuse_if_running(folder, controller)
    try:
        work = plan(folder, game, slot, chosen, answers, whole)
    except (struct.error, ValueError, OSError) as exc:
        raise LastNamesError(f"A file could not be read ({exc}); nothing was changed.") from exc
    if not work.renames:
        raise NothingToDo("Nothing to do: every villager already has the last name chosen, so nothing was "
                          "changed.")
    # The last names the village has used, read BEFORE the renames: a surname whose last bearer is renamed
    # here was used all the same ("ever used", VILLAGE_NAMES), and is never read from the files again after.
    used_before = _used_now(folder, game, slot) if rule else set()
    result = apply(folder, work, controller, now, BACKUP_LABEL, "giving the last names")
    if rule:                                    # what "right" is, for Check Saves & Logs' wrong last names
        _old_rule, fixed = read_record(folder, game, slot)
        known = known_names(folder, game, slot, whole) | {last for last in (mine or {}).values() if last}
        for (name, head, body), last in (mine or {}).items():
            fixed[(split_name(game, name, known)[0], head, body)] = last
        write_record(folder, game, slot, rule, fixed, whole, used=used_before | _used_now(folder, game, slot))
    return result


def _used_now(folder: Path, game: int, slot: int) -> set[str]:
    """The last names the save and the logs know of this village now, for the record's "used" lines; none
    when they cannot be read (the record's own lines stay as they are)."""
    import vv_genealogy as gen
    try:
        return village_names(folder, game, slot)
    except (LastNamesError, gen.GenealogyError, OSError, ValueError, struct.error, UnicodeError):
        return set()


def unrelated_namesakes(people: list[Living], parents: dict[tuple, tuple],
                        lasts: dict[tuple, str]) -> dict[tuple, tuple[str, list[str]]]:
    """Villagers who share a last name with a family they are not related to (the owner, 2026-10-07:
    "an alert ... if a villager who isn't related is sharing a last name with someone" -- Thabo
    Bahati, a new arrival, beside the established Bahati family).  Related means one family tree:
    joined by any parent and child the records know, so in-laws with a child together count as
    family (review, 2026-10-07); `lasts` is each villager's last name now ("" none).  For each last
    name held by more than one unrelated group, every villager outside its largest group is returned
    with (the last name, the names of the largest group's first few)."""
    root: dict = {}

    def find(k):
        root.setdefault(k, k)
        while root[k] != k:
            root[k] = root[root[k]]
            k = root[k]
        return k

    for child, pair in parents.items():
        for parent in pair:
            if parent is not None:
                root[find(parent)] = find(child)
    names = {v.identity: v.name for v in people}
    groups: dict[tuple, dict] = {}                  # last name -> family root -> villagers
    for v in people:
        if lasts.get(v.identity):
            groups.setdefault(lasts[v.identity], {}).setdefault(find(v.identity), []).append(v.identity)
    out: dict[tuple, tuple[str, list[str]]] = {}
    for last, families in groups.items():
        if len(families) < 2:
            continue
        ranked = sorted(families.values(), key=lambda members: -len(members))
        main = [names[k] for k in ranked[0]][:4]
        for members in ranked[1:]:
            for key in members:
                out[key] = (last, main)
    return out


def with_siblings(fixed: dict[tuple, str], parents: dict[tuple, tuple]) -> dict[tuple, str]:
    """The names the player set, given to each one's brothers and sisters (the same father and mother)
    the player has not set themselves -- a family is a couple and their children, one last name (the
    owner, 2026-10-07: "if one villager's last name is filled, the other members of their family
    should auto-adjust to that last name too based on the rules")."""
    out = dict(fixed)
    for key, last in fixed.items():
        couple = parents.get(key, (None, None))
        if couple == (None, None):
            continue
        for other, theirs in parents.items():
            if theirs == couple and other not in fixed:
                out.setdefault(other, last)
    return out


def wrong_last_names(folder: Path, game: int, slot: int) -> tuple[str, list[tuple[Living, str, str]]]:
    """(rule, [(villager, last name now, the one the rule gives)]): every villager -- living or
    gone -- whose last name is not the one the village's rule gives them from their parents (the
    owner: a check for "Wrong last names").  The record's rule, else DEFAULT_RULE (as the Last Names
    patch gives babies by it); without a record only names that carry a last name are checked.  A
    name the player gave is always right."""
    rule, explained = wrong_last_names_explained(folder, game, slot)
    return rule, [(v, now, should) for v, now, should, _used, _either in explained]


def wrong_last_names_explained(folder: Path, game: int, slot: int) -> tuple[str, list[tuple]]:
    """wrong_last_names, each with the rule that gave it -- the village's, or a parent's own (the
    owner's Tiki Alosaka, 2026-10-11: "should be Powaka" under the village's "From the father", while
    her father Hoto Okelani's own rule is 50:50) -- and, for 50:50, both last names the rule allows:
    (villager, last name now, the one the rule gives, rule used, (either, or) or ())."""
    rule, fixed = read_record(folder, game, slot)
    known = known_names(folder, game, slot)
    people, parents = everyone(folder, game, slot)
    mine = {v.identity: fixed[key] for v in people
            if (key := (split_name(game, v.name, known)[0], v.head, v.body)) in fixed}
    carried = lambda name: split_name(game, name, known)[1]  # noqa: E731
    want = expected_last_names(people, parents, rule or DEFAULT_RULE, list(last_name_list(game)),
                               with_siblings(mine, parents), carried, own_rules_now(folder, game, slot, people),
                               village_names(folder, game, slot, people, parents, known), fitter(game, known),
                               _sex_changed(folder, slot))
    out = []
    for v in people:
        now = carried(v.name)
        should, used, either = want[v.identity]
        if v.identity in mine or not wrong_last_name(now, should, either) or (rule is None and not now) \
                or rule in RANDOM_RULES:
            continue
        out.append((v, now, should, used, either))
    return rule or DEFAULT_RULE, out


def check_rules(recorded: dict[tuple, str], pending: dict[tuple, str], living_keys: set[tuple]) -> dict[tuple, str]:
    """The own rules a check of the village's last names uses (the owner's Akika Akikai, v1.35.73: the
    last-names window dropped the dead fathers' own rules, so it re-derived their living children's
    names by the village's rule and marked 23 grandchildren wrong that the check found right): each
    living villager's own rule as the window has it now (`pending`; "" for a living villager whose recorded
    rule was set back to the village's, so no namesake's is taken for theirs), and each dead
    or gone villager's line as the record keeps it (`recorded`, own_rules_now) -- it was their rule at
    their children's births."""
    out = {key: "" if key in living_keys else r for key, r in recorded.items()}
    out.update({key: r for key, r in pending.items() if r and key in living_keys})
    return out


def expected_last_names(people: list[Living], parents: dict[tuple, tuple], rule: str,
                        pool: list[str] | None, fixed: dict[tuple, str], carried,
                        own_rules: dict[tuple, str], used: set[str] | None = None,
                        fits=None, sex_changed=frozenset()) -> dict[tuple, tuple[str, str, tuple]]:
    """identity -> (the last name the rules give, the rule that gave it, (either, or) or ()): the one
    reading both the last-names window's marks and Check Saves & Logs' wrong last names use, so the two
    never disagree.  The rule is decide()'s from the parents' own rules and the village's `rule`; under
    50:50 both parents' last names are right, and so they are when the parents' own rules disagree and
    each gives one of them (the game's coin at the birth).  `used`, `fits`: inherited()'s."""
    given = inherited(people, parents, rule, pool, fixed, carried, own_rules, used, fits, sex_changed)
    living_keys = {own_key(v) for v in people if v.alive}

    def last_of(key) -> str:
        return "" if key is None else (given.get(key) or carried(key[0]))
    out = {}
    for v in people:
        father, mother = parents.get(v.identity, (None, None))
        father_rule = _parent_rule(own_rules, father, "Male", living_keys, sex_changed)
        mother_rule = _parent_rule(own_rules, mother, "Female", living_keys, sex_changed)
        rule_used = decide(father_rule, mother_rule, rule, v.identity)
        both = father is not None and mother is not None
        if father_rule and mother_rule and father_rule != mother_rule and both:
            gives = {"father": (last_of(father),), "mother": (last_of(mother),),
                     "random": (last_of(father), last_of(mother))}
            either = tuple(n for n in dict.fromkeys((*gives.get(father_rule, ()), *gives.get(mother_rule, ())))
                           if n)
        else:
            either = tuple(n for n in dict.fromkeys((last_of(father), last_of(mother))) if n) \
                if rule_used == "random" and both else ()
        out[v.identity] = (given.get(v.identity, ""), rule_used, either if len(either) == 2 else ())
    return out


def wrong_last_name(have: str, should: str, either: tuple = ()) -> bool:
    """Whether a last name is not the one the rules give: under 50:50 (`either`) either parent's is right."""
    return have != should and have not in either


def wrong_last_name_mark(should: str, used: str | None, village_rule: str, either: tuple = ()) -> str:
    """The last-names window's mark beside a wrong last name: "the rule gives X" only when the rule shown
    above gave it; a parent's own rule says so ("should be Okelani or Powaka: a parent's own rule,
    50:50, applies")."""
    want = " or ".join(either) if either else (should or "none")
    if used and used != village_rule:
        return f"should be {want}: a parent's own rule, {OWN_RULES.get(used, used)}, applies"
    return f"the rule gives {want}"


def wrong_last_name_text(v, should: str, used: str | None, village_rule: str, either: tuple = ()) -> str:
    """One villager of the "last names are not what the rule gives" note: "Tiki Alosaka (should be
    Okelani or Powaka: her parent's own rule is 50:50)"."""
    want = " or ".join(either) if either else (should or "none")
    if used and used != village_rule:
        return f"{v.name} (should be {want}: a parent's own rule, {OWN_RULES.get(used, used)}, applies)"
    return f"{v.name} (should be {want})"


# RANDOM LAST NAMES.  The owner (2026-10-10): "for the repair logs, can you add an option for 'random' last
# names everywhere".  In the last-names window, Random gives villagers last names drawn at random from the
# game's own list, only to those with none or to everyone, each villager's own or one name a family shares
# (the children follow the village's rule from their parents).  It only chooses the names: the window
# shows them (changed ones in red bold), the player can edit any row, and nothing is written until OK, by
# give_last_names like every other choice.  The same seed gives the same names; Reroll draws another.
RANDOM_WHO = ("missing", "everyone")


def random_seed() -> int:
    """A fresh seed for Random last names (Reroll)."""
    return random.SystemRandom().randrange(1, 1_000_000)


def heathen_identities(folder: Path, game: int, slot: int) -> set[tuple]:
    """The villagers who are Heathens (New Believers; the save's faction for the living, the latest record for
    the dead and gone), never converted.  Repair's random last names leave them alone -- the game gives each
    Heathen a last name of their own (HEATHENS) -- and their last names are no village names (village_names)."""
    if game != 5:
        return set()
    import vv_genealogy as gen
    village = gen.load_village(Path(folder), game, slot, full_names=False)
    return {p.key for p in village.known() if gen.is_unconverted_heathen(p)}


def earlier_record_names(game: int, village, known: set[str] | frozenset = frozenset()) -> dict[tuple, set[str]]:
    """(first name, head, body) -> the last names an earlier record of that villager gives: a record of
    nobody living, dead or gone (the dead are someone else: looks and names repeat)."""
    recorded: dict[tuple, set[str]] = {}
    for p in village.known():
        if p.alive or p.gone:
            continue
        first, last, _suffix = split_name(game, p.name, known)
        if last and p.head is not None and p.body is not None:
            recorded.setdefault((first, p.head, p.body), set()).add(last)
    return recorded


def random_conflicts(folder: Path, game: int, slot: int, people: list[Living],
                     known: set[str] | frozenset = frozenset()) -> dict[tuple, list[str]]:
    """identity -> the last names an earlier record gives a living villager (the contradiction rule: the
    player is asked, never overridden), for the villagers in `people`."""
    import vv_genealogy as gen
    village = gen.load_village(Path(folder), game, slot, full_names=False)
    recorded = earlier_record_names(game, village, known)
    out = {}
    for v in people:
        earlier = sorted(recorded.get((split_name(game, v.name, known)[0], v.head, v.body), ()))
        if earlier and v.alive:
            out[v.identity] = earlier
    return out


def random_last_names(game: int, people: list[Living], parents: dict[tuple, tuple], seed: int,
                      who: str = "missing", families: bool = False, rule: str = "father",
                      current: dict[tuple, str] | None = None, known: set[str] | frozenset = frozenset(),
                      skip: set[tuple] | frozenset = frozenset(), pool: list[str] | None = None,
                      room: int | None = None) -> tuple[dict[tuple, str], list[tuple]]:
    """(the new last names, the villagers none fits): random last names from the game's list (`pool`)
    for the villagers in `people` -- "missing": only those with no last name now (`current`: identity ->
    the last name in their box, "" none, else the one their name carries); "everyone": all of them,
    each given one that differs from the one they have.  Villagers in `skip` (Heathens: the game gives them
    their own, HEATHENS) are left alone.
    Only the changed names are returned, and every one fits the game's name field (`room`).  Not
    unique by design, but a name no one else in the village has is preferred while the list has one.
    `families`: a family shares one random name -- a villager with no recorded parent gets one, and
    their children take their parents' by the village's rule `rule` ("father", "mother", or "random"
    for either; any other rule gives the father's); without families every villager draws their own.
    The same `seed` always gives the same names."""
    room = ROOM[game] if room is None else room
    names = [n for n in (pool if pool is not None else last_name_list(game)) if n and storable(n)]
    carried = lambda name: split_name(game, name, known)[1]  # noqa: E731
    now = {v.identity: (current[v.identity] if current is not None and v.identity in current else carried(v.name))
           for v in people}
    by_id = {v.identity: v for v in people}
    eligible = {v.identity for v in people
                if v.identity not in skip and (who == "everyone" or not now[v.identity])}
    used = {now[k] for k in now if k not in eligible} - {""}
    out: dict[tuple, str] = {}
    unfit: list[tuple] = []

    def fits(v: Living, n: str) -> bool:
        return len(with_last(game, v.name, n, known)) <= room

    def draw(v: Living) -> str:
        options = [n for n in names if fits(v, n)]
        if not options:
            return ""
        options = [n for n in options if n != now[v.identity]] or options
        rng = random.Random(f"{seed}|{v.identity!r}")
        pick = rng.choice([n for n in options if n not in used] or options)
        used.add(pick)
        return pick

    def parent_last(key, seen: frozenset) -> str:
        if key is None:
            return ""
        if key in by_id:
            return resolve(by_id[key], seen)
        return carried(key[0])

    def resolve(v: Living, seen: frozenset = frozenset()) -> str:
        if v.identity not in eligible:
            return now[v.identity]
        if v.identity in out:
            return out[v.identity]
        last = ""
        father, mother = parents.get(v.identity, (None, None))
        if families and v.identity not in seen and (father or mother):
            seen = seen | {v.identity}
            dad, mum = parent_last(father, seen), parent_last(mother, seen)
            if rule == "mother":
                last = mum or dad
            elif rule == "random" and dad and mum:
                last = random.Random(f"{seed}|{v.identity!r}|parent").choice([dad, mum])
            else:
                last = dad or mum
            if last and not fits(v, last):
                last = ""
        last = last or draw(v)
        if last:
            used.add(last)
        out[v.identity] = last
        return last

    for v in people:
        if v.identity in eligible:
            resolve(v)
    changed = {}
    for v in people:
        if v.identity not in eligible:
            continue
        last = out.get(v.identity, "")
        if not last:
            unfit.append(v.identity)
        elif last != now[v.identity]:
            changed[v.identity] = last
    return changed, unfit


# MISSING LAST NAMES.  The owner (v1.35.66): "if repair logs detects a missing last name, please prompt
# the player to add one if auto check is enabled" -- "like for arrivals and stuff. and direct them how to
# add last names".  In a village that uses last names, a living villager whose name carries none (as
# split_name reads it: one word, a numeral after one word, or words the player said are one first name)
# -- an island event's or a Custom Island Event's newcomer, an older villager from before the patch, a
# rename that dropped it -- is found here, with a last name suggested.  Never a current Heathen (New
# Believers: the game gives each Heathen one of their own as it loads the village, HEATHENS).  The game's quit check (native/shared/crosscheck_bridge.h) finds the
# same villagers and queues the player's answer in the slot's request file:
#     VVFP MISSING LAST NAMES v1 game=N
#     asked<TAB>remind | not now
#     villager<TAB>name<TAB>head<TAB>body              (Latin-1, the game's own bytes)
# "remind": the patcher asks the next time it opens; "not now": nobody asks again while every villager
# with no last name is one it lists.  Giving them their last names removes the file.
MISSING_HEADER = "VVFP MISSING LAST NAMES v1 game={game}"
REMIND, NOT_NOW = "remind", "not now"


@dataclass
class Missing:
    """A living villager with no last name, and the one suggested ("" none fits)."""
    villager: Living
    how: str = ""                   # an arrival's "How:" (the Arrived record), else ""
    suggested: str = ""
    why: str = ""                   # where the suggestion comes from
    auto: bool = False              # an arrival the arrivals toggle names, without asking
    conflict: list = field(default_factory=list)   # last names an earlier record of them gives

    def describe(self, who: str | None = None) -> str:
        """`who`: how to name the villager (the last-names prompt adds their age); default, their name."""
        v = self.villager
        who = v.name if who is None else who
        text = (f"{who} arrived ({self.how or 'an event'}) with no last name" if v.arrived
                else f"{who} has no last name")
        if self.conflict:
            text += f", but an earlier record calls them {' or '.join(self.conflict)}"
        return text


def missing_path(folder: Path, game: int, slot: int) -> Path:
    return _data_file(folder, "Last Names", f"Virtual Villagers {game} Missing Last Names - Save {slot}.dat")


def read_missing(folder: Path, game: int, slot: int) -> tuple[str | None, set[tuple]]:
    """The slot's request: (REMIND or NOT_NOW, the villagers it lists by (name, head, body)); (None,
    set()) without one."""
    try:
        lines = missing_path(folder, game, slot).read_bytes().decode(GAME_TEXT).splitlines()
    except OSError:
        return None, set()
    if not lines or lines[0] != MISSING_HEADER.format(game=game):
        return None, set()
    state, listed = None, set()
    for line in lines[1:]:
        parts = line.split("\t")
        if parts[0] == "asked" and len(parts) == 2 and parts[1] in (REMIND, NOT_NOW):
            state = parts[1]
        elif (parts[0] == "villager" and len(parts) == 4 and parts[2].lstrip("-").isdigit()
              and parts[3].lstrip("-").isdigit()):
            listed.add((parts[1], int(parts[2]), int(parts[3])))
    return state, listed


def write_missing(folder: Path, game: int, slot: int, state: str, who) -> None:
    """Keep the player's answer (REMIND or NOT_NOW) for these villagers ((name, head, body)), written
    through a temporary file and read back."""
    if state not in (REMIND, NOT_NOW):
        raise LastNamesError(f"{state!r} is not an answer.")
    path = missing_path(folder, game, slot)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [MISSING_HEADER.format(game=game), f"asked\t{state}"]
    lines += [f"villager\t{name}\t{head}\t{body}" for name, head, body in sorted(set(who))]
    _write(path, ("\n".join(lines) + "\n").encode(GAME_TEXT, errors="replace"))


def clear_missing(folder: Path, game: int, slot: int) -> None:
    try:
        missing_path(folder, game, slot).unlink()
    except FileNotFoundError:
        pass


def uses_last_names(folder: Path, game: int, slot: int, people: list[Living] | None = None,
                    known: set[str] | None = None) -> bool:
    """Whether the village uses last names: it has a last-names record, or the game's quit check asked
    about them (only a game with the Last Names row, or a record, does), or a living villager carries
    one of the game's own last names (the Villagers Have Last Names patch gave it)."""
    if read_record(folder, game, slot)[0] is not None or record_path(folder, game, slot).is_file():
        return True
    if read_missing(folder, game, slot)[0] is not None:
        return True
    known = known_names(folder, game, slot) if known is None else known
    people = living(folder, game, slot) if people is None else people
    names = set(last_name_list(game))
    return any(split_name(game, v.name, known)[1] in names for v in people)


def missing_last_names(folder: Path, game: int, slot: int) -> list[Missing]:
    """Every living villager with no last name, in a village that uses last names ([] in one that does
    not), each with a last name suggested: the one the village's rule -- or the parents' own rules --
    gives them from their family; for an arrival or anyone the rule gives none, their family's from
    the game's list when nobody has it yet, else the first of the list nobody has.  A suggestion is
    always one that fits the game's name field."""
    import vv_genealogy as gen
    folder = Path(folder)
    known = known_names(folder, game, slot)
    people, parents = everyone(folder, game, slot)
    alive = [v for v in people if v.alive]
    if not alive or not uses_last_names(folder, game, slot, alive, known):
        return []
    village = gen.load_village(folder, game, slot, full_names=False)
    by_key = {p.key: p for p in village.known()}

    def carried(name: str) -> str:
        return split_name(game, name, known)[1]

    found = [v for v in alive if not carried(v.name) and not getattr(by_key.get(v.identity), "heathen", False)]
    if not found:
        return []
    rule, fixed = read_record(folder, game, slot)
    pool = list(last_name_list(game))
    mine = {v.identity: fixed[key] for v in people
            if (key := (split_name(game, v.name, known)[0], v.head, v.body)) in fixed}
    given = inherited(people, parents, rule or DEFAULT_RULE, pool, with_siblings(mine, parents), carried,
                      own_rules_now(folder, game, slot, people),
                      village_names(folder, game, slot, people, parents, known), fitter(game, known),
                      _sex_changed(folder, slot))
    taken = {carried(v.name) for v in alive} - {""}
    dead = {carried(v.name) for v in people if not v.alive} - {""}
    unique = read_arrivals(folder, game, slot)
    out = []
    # A contradiction is asked about, never overwritten (the owner, v1.35.66): an earlier record of the
    # same villager -- the same first name, head and body, on a record of nobody living, dead or gone
    # (the dead are someone else: looks and names repeat) -- that gives them a last name.
    recorded = earlier_record_names(game, village, known)
    for v in found:
        record = by_key.get(v.identity)
        how = record.how if record is not None and v.arrived else ""
        earlier = sorted(recorded.get((split_name(game, v.name, known)[0], v.head, v.body), ()))
        if earlier:
            last = earlier[0] if len(earlier) == 1 and len(with_last(game, v.name, earlier[0], known)) <= ROOM[game] \
                else ""
            out.append(Missing(v, how, last, "an earlier record of this villager gives them "
                               + " or ".join(earlier) + ": the records disagree, so you are asked", conflict=earlier))
            continue
        if v.arrived and unique:            # their own new last name (the arrivals toggle)
            last = unique_last_name(game, v, taken, dead, known)
            if last:
                taken.add(last)
            out.append(Missing(v, how, last, "their own new last name (arrivals get one automatically)",
                               auto=bool(last)))
            continue
        last = given.get(v.identity, "")
        why = "the family's, by the village's rule" if last else ""
        if last and len(with_last(game, v.name, last, known)) > ROOM[game]:
            last = why = ""
        if not last:
            for name in ([v.default] if v.default else []) + pool:
                if name and name not in taken and len(with_last(game, v.name, name, known)) <= ROOM[game]:
                    last, why = name, "from the game's list, one nobody has yet"
                    break
        if last:
            taken.add(last)
        out.append(Missing(v, how, last, why))
    return out


def should_ask(folder: Path, game: int, slot: int, missing: list[Missing]) -> bool:
    """Whether to ask about these villagers: not when the player said "Not now" to every one of them."""
    if not missing:
        return False
    state, listed = read_missing(folder, game, slot)
    return not (state == NOT_NOW and {m.villager.identity for m in missing} <= listed)


def requests(folder: Path, game: int) -> list[int]:
    """The slots of `folder` whose request asks the patcher to remind the player (REMIND)."""
    out = []
    for slot in range(1, 6):
        if read_missing(folder, game, slot)[0] == REMIND:
            out.append(slot)
    return out


def give_missing(folder: Path, game: int, slot: int, missing: list[Missing],
                 processes: vv_save_backup.ProcessController | None = None, now: datetime | None = None) -> Result:
    """Give each of `missing` its suggested last name, everywhere (give_last_names: refused while the
    game runs, the save folder backed up first, every file swapped in and read back, every log
    updated); kept as the player's own in the record when the village has a rule.  The request file
    goes once nobody is left without one."""
    chosen = {m.villager.identity: m.suggested for m in missing if m.suggested}
    if not chosen:
        raise LastNamesError("No last name could be suggested for them; choose each one instead.")
    rule = read_record(folder, game, slot)[0]
    result = give_last_names(folder, game, slot, chosen, processes, now, rule=rule, mine=chosen if rule else None)
    try:
        left = missing_last_names(folder, game, slot)
    except (LastNamesError, OSError, ValueError):
        left = None
    if left is not None and not left:
        clear_missing(folder, game, slot)
    return result


def _register_question() -> None:
    """The game's reminders are one of the questions the patcher asks when it opens."""
    import vv_startup_questions as questions
    questions.register(questions.Source("missing last names", requests, "_ask_missing_last_names_for"))


_register_question()


def missing_note(game: int, missing: list[Missing], limit: int = 12) -> str:
    """Check Saves & Logs' NOTE for them."""
    shown = "; ".join(m.describe() for m in missing[:limit])
    more = f"; and {len(missing) - limit} more" if len(missing) > limit else ""
    return (f"{len(missing)} living villager(s) have no last name: {shown}{more}. Repair Saves & Logs, Give "
            "villagers last names, gives them one (their boxes are highlighted).")


def apply(folder: Path, work: Plan, controller: vv_save_backup.ProcessController, now: datetime | None,
          label: str, doing: str) -> Result:
    """Write a plan's changes: the save folder backed up first (`label` names the backup), refused
    while the game runs, every file swapped in and read back, every one put back on a failure."""
    try:
        backup = vv_save_backup.copy_save_folder(folder, now or datetime.now(), suffix=label)
    except vv_save_backup.BackupError as exc:
        raise LastNamesError(f"The backup failed, so nothing was changed. {exc}") from exc
    tools._refuse_if_running(folder, controller)
    done: list[Change] = []
    try:
        for change in work.changes:
            # original None: a file made by this change (the renames kept for the answers, _plan_answers).
            current = change.path.read_bytes() if change.original is not None or change.path.exists() else None
            if current != change.original:
                raise LastNamesError(f"{change.path.name} changed while {doing}.")
            done.append(change)
            if change.original is None:
                change.path.parent.mkdir(parents=True, exist_ok=True)
            _write(change.path, change.updated)
    except (OSError, LastNamesError) as exc:
        problems = []
        for change in reversed(done):
            try:
                if change.original is None:
                    if change.path.exists():
                        change.path.unlink()
                elif change.path.read_bytes() != change.original:
                    _write(change.path, change.original)
            except (OSError, LastNamesError) as undo:
                problems.append(f"{change.path.name}: {undo}")
        if problems:
            raise LastNamesError(f"{doing.capitalize()} failed ({exc}) and these files could not be put "
                                 f"back: {'; '.join(problems)}. Your backup is in {backup.backup_folder}.") from exc
        raise LastNamesError(f"{doing.capitalize()} failed ({exc}); every file was put back as it was. "
                             f"A backup is in {backup.backup_folder}.") from exc
    return Result(work.renames, [c.path for c in work.changes], backup)
