"""Repair Saves & Logs: Fix the Heathen puzzles (New Believers only; the owner, 2026-12-05: "a repair logs toggle
fixes the heathen puzzles", ON in Owner's Defaults, OFF elsewhere, backing up first).

THE RULE (native/vvfp_heathen_aging/puzzle_guard.inc): "puzzle heathens are immune to everything and behave as
vanilla until their puzzles have been solved".  While "VVFP Heathen Aging.dll" runs it keeps every puzzle Heathen of
an unsolved puzzle at the stock camp set-up's values (0x424AC0 calling the creator 0x46FD20) and makes one lost
anyway again at once -- but only one it has seen alive.  A save played before, or without, the guard can have lost
a puzzle's Heathen for good, so the puzzle could never be solved.

WHAT THIS LOOKS AT, in the save (the saved entry, offsets from the villager's name: vv5_heathen_ages,
vv5_heathen_masks_restore), for each puzzle role whose puzzle is not solved (the save's projects 0x16D30 + 8 x
puzzle, progress below what the game needs: 30 for The Hydroponic Farm, 1 for the others --
vv_game_mechanics_vv5.PUZZLE_THRESHOLDS):
    role 12 the Heathen Doctor (puzzle 1, The Sick Heathen), 13 the Heathen Chief (16), 14 the Heathen Master
    Scientist (13), 15 the Heathen Master Builder (9), 16 the Heathen Master Farmer (5, The Hydroponic Farm),
    17 the Heathen Mommy (17) -- only with the restored Heathen Parent puzzle in the game (the stock set-up's tail
    0x424F69 no longer the stock bytes B9 48 41 55 00, as the companion itself tells).
  MISSING: no living Heathen (faction not 0, health above 0) holds the role.
  CHANGED: one does, but not as the game made them -- the age or processed age not the stock one (400 units the
    Doctor and the Mommy, 540 the Masters, 1,000 the Chief), health not 90, the sick byte, an orange or red mask,
    or a pregnancy (the Mommy's own puzzle infant excepted).

WHAT IS WRITTEN.  Nothing in the save.  The save folder is backed up first, then a small request file the game reads
once (puzzle_guard.inc PG_*):
    Documents\\LDW\\<game>\\Virtual Villagers Fun Patcher\\Save <S>\\Data\\Heathen Tribe\\Heathen Puzzles - Save <S>.dat
    header 'VHP1', version 1, game 5, count 1, slot   (five little-endian words), then one word: the roles asked
    for (bit 12..17 set: that role).
When that village is next played the companion deletes the file and makes each role asked for that is still
missing with its puzzle unsolved, by the stock set-up, with an Arrived record "Replaced a puzzle Heathen before the
puzzle was solved".  A changed one needs no request: the guard puts it back as soon as the village is played.
Offered only when the game that saves into the folder is found with "VVFP Heathen Aging.dll" in its patcher files
folder (any of its rows ticked).  Refused while the game runs.
"""
from __future__ import annotations

import os
import struct
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import patcher_files
import vv_last_names as ln
import vv_log_tools as tools
import vv_save_backup
import vv5_heathen_top_up as top_up

GAME = 5
LABEL = "Fix the Heathen puzzles"
BACKUP_LABEL = "(before fixing the Heathen puzzles)"
MAGIC, VERSION, HEADER = 0x31504856, 1, 20          # 'VHP1' (puzzle_guard.inc)
FOLDER = "Heathen Tribe"
DLL = "VVFP Heathen Aging.dll"
PROJECTS = 0x16D30                                  # the save's projects, (progress, time) each
# Offsets from the villager's name in the saved entry (the writer 0x465270: a 0x10 header -- +1 the faction, +2/+3
# the orange and red masks, +0xC the role -- then the record window (0x1B8C, 0xA8) from +0x10 and (0x1C34, 0x28)
# from +0xB8; the name at +0x20).
FACTION, ORANGE, RED, ROLE = -0x1F, -0x1E, -0x1D, -0x14
AGE = 0x1B8C - 0x1B9C                               # record +0x1B8C
PROCESSED = 0xB8 + (0x1C3C - 0x1C34) - 0x20         # record +0x1C3C
HEALTH = 0xB8 + (0x1C40 - 0x1C34) - 0x20            # record +0x1C40
SICK = 0xB8 + (0x1C48 - 0x1C34) - 0x20              # record +0x1C48
PREGNANCY = ln.PREGNANCY[GAME]                      # record +0x1C4C
STOCK_HEALTH = 90                                   # the health block's set-up 0x475860 (0x47588A)
MOMMY = 17
# role: (title, its puzzle, the stock age in units)
ROLES = {
    12: ("Heathen Doctor", 1, 400),
    13: ("Heathen Chief", 16, 1000),
    14: ("Heathen Master Scientist", 13, 540),
    15: ("Heathen Master Builder", 9, 540),
    16: ("Heathen Master Farmer", 5, 540),
    17: ("Heathen Mommy", 17, 400),
}
# What each puzzle needs to be solved (the game's table 0x51DF30; vv_game_mechanics_vv5.PUZZLE_THRESHOLDS).
NEEDED = {1: 1, 5: 30, 9: 1, 13: 1, 16: 1, 17: 1}
MOMMY_SITE = 0x424F69                               # the stock bytes: mov ecx, 0x554148
MOMMY_STOCK = bytes.fromhex("B948415500")
IMAGE_BASE = 0x400000


class PuzzleFixError(Exception):
    """Nothing was written; the message says why."""


@dataclass
class Found:
    role: int
    title: str
    missing: bool
    changes: list[str] = field(default_factory=list)
    name: str = ""

    def describe(self) -> str:
        if self.missing:
            return f"the {self.title}: missing (made again by the game's own set-up when the village is next played)"
        return f"the {self.title} ({self.name}): {', '.join(self.changes)} (put back when the village is next played)"


@dataclass
class Survey:
    installed: bool = False                         # "VVFP Heathen Aging.dll" is in the game's patcher files folder
    mommy: bool = False                             # the restored Heathen Parent puzzle is in the game
    found: list[Found] = field(default_factory=list)

    @property
    def missing(self) -> list[int]:
        return [f.role for f in self.found if f.missing]

    @property
    def offered(self) -> bool:
        return self.installed and bool(self.found)

    def summary(self) -> str:
        missing = len(self.missing)
        changed = len(self.found) - missing
        parts = ([f"{missing} missing"] if missing else []) + ([f"{changed} changed"] if changed else [])
        return f"{' and '.join(parts) or 'nothing to fix'} of the unsolved puzzles' Heathens"


def request_path(folder: Path, slot: int) -> Path:
    return (Path(folder) / "Virtual Villagers Fun Patcher" / f"Save {int(slot)}" / "Data" / FOLDER
            / f"Heathen Puzzles - Save {int(slot)}.dat")


def _i32(data: bytes, at: int) -> int:
    return struct.unpack_from("<i", data, at)[0]


def solved(data: bytes, role: int) -> bool:
    """The role's puzzle is solved in the save (its progress at what the game needs); a save too short to say is
    taken as unsolved, so its puzzle Heathen is left as the game made them."""
    puzzle = ROLES[role][1]
    try:
        return _i32(data, PROJECTS + 8 * puzzle) >= NEEDED[puzzle]
    except struct.error:
        return False


def _image_bytes(exe: bytes, va: int, size: int) -> bytes | None:
    """`size` bytes of the executable's image at the address `va`, from its sections; None when not in one."""
    try:
        pe = struct.unpack_from("<I", exe, 0x3C)[0]
        sections = struct.unpack_from("<H", exe, pe + 6)[0]
        table = pe + 24 + struct.unpack_from("<H", exe, pe + 20)[0]
        rva = va - IMAGE_BASE
        for k in range(sections):
            virtual_size, address, raw_size, raw = struct.unpack_from("<IIII", exe, table + 40 * k + 8)
            if address <= rva and rva + size - address <= raw_size:
                return exe[raw + rva - address:raw + rva - address + size]
    except struct.error:
        pass
    return None


def mommy_restored(exe: Path) -> bool:
    """The restored Heathen Parent puzzle is in the game: the set-up's tail no longer holds the stock bytes."""
    try:
        found = _image_bytes(Path(exe).read_bytes(), MOMMY_SITE, len(MOMMY_STOCK))
    except OSError:
        return False
    return found is not None and found != MOMMY_STOCK


def survey_save(data: bytes, mommy: bool) -> list[Found]:
    """Each unsolved puzzle's Heathen the save lacks or holds changed (the Heathen Mommy only when `mommy`).
    Reads only."""
    entries = ln._entries(GAME, data)
    f = ln.FIELDS[GAME]
    out: list[Found] = []
    for role, (title, _puzzle, age) in ROLES.items():
        if (role == MOMMY and not mommy) or solved(data, role):
            continue
        holders = [at for at in entries
                   if data[at + FACTION] != 0 and _i32(data, at + ROLE) == role and _i32(data, at + HEALTH) > 0]
        if not holders:
            out.append(Found(role, title, True))
            continue
        at = holders[0]
        changes = []
        if _i32(data, at + AGE) != age or _i32(data, at + PROCESSED) != age:
            changes.append(f"age {_i32(data, at + AGE)} units, the game's is {age}")
        if _i32(data, at + HEALTH) != STOCK_HEALTH:
            changes.append(f"health {_i32(data, at + HEALTH)}, the game's is {STOCK_HEALTH}")
        if data[at + SICK] != 0:
            changes.append("sick")
        if data[at + ORANGE] != 0 or data[at + RED] != 0:
            changes.append("an orange or red mask")
        if role != MOMMY and _i32(data, at + PREGNANCY) != 0:
            changes.append("expecting")
        if changes:
            out.append(Found(role, title, False, changes, ln._cstr(data, at, f.name_cap)))
    return out


def survey(folder: Path, slot: int, game_folders: list[Path]) -> Survey | None:
    """The fix for this save, or None when no single game saving into the folder is found.  Reads only."""
    exe = top_up.game_exe(folder, game_folders)
    if exe is None:
        return None
    installed = (exe.parent / patcher_files.installed_relative_path(DLL)).is_file()
    mommy = mommy_restored(exe)
    data = ln.save_path(folder, GAME, slot).read_bytes()
    return Survey(installed=installed, mommy=mommy, found=survey_save(data, mommy))


def payload(slot: int, roles: list[int]) -> bytes:
    return struct.pack("<6I", MAGIC, VERSION, GAME, 1, int(slot), sum(1 << role for role in roles))


def request(folder: Path, slot: int, found: Survey, processes: vv_save_backup.ProcessController | None = None,
            now: datetime | None = None) -> tuple[Path, vv_save_backup.BackupResult]:
    """Back up the save folder, then write the request for the missing roles (none: the guard alone puts the
    changed ones back).  Refused while the game runs or when nothing is to be fixed."""
    if not found.offered:
        raise PuzzleFixError("No puzzle Heathen needs fixing, or VVFP Heathen Aging.dll is not installed; nothing "
                             "was written.")
    folder = Path(folder)
    controller = processes if processes is not None else vv_save_backup.WindowsProcesses()
    try:
        tools._refuse_if_running(folder, controller)
    except tools.LogToolError as exc:
        raise PuzzleFixError(str(exc)) from exc
    try:
        backup = vv_save_backup.copy_save_folder(folder, now or datetime.now(), suffix=BACKUP_LABEL)
    except vv_save_backup.BackupError as exc:
        raise PuzzleFixError(f"The backup failed, so nothing was written. {exc}") from exc
    path = request_path(folder, slot)
    temp = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp.write_bytes(payload(slot, found.missing))
        os.replace(temp, path)
    except OSError as exc:
        try:
            temp.unlink()
        except OSError:
            pass
        raise PuzzleFixError(f"The request could not be written ({exc}); nothing else was changed. "
                             f"A backup is in {backup.backup_folder}.") from exc
    return path, backup
