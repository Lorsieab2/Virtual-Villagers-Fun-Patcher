"""Repair Saves & Logs: Add Heathens to a small tribe (New Believers only; the owner, 2026-12-04: Check/Repair Saves
OFFERS -- never automatically -- to add Heathens in chunks of 5 to 10 when the tribe is 20 or more below its size).

Part of "Heathen Tribe Expansion and Evolution" (row vv5_heathen_tribe_evolution).  Offered only when all of these
hold:
  * the game that saves into the folder is found and has the row (its flag "VVFP Heathen Tribe Evolution.txt"
    beside the game, in the patcher's own files folder);
  * the row's "Heathen tribe size" is on (tribe_max in "VVFP Heathen Options.txt", 1 or more);
  * the save's tribe -- its living Heathens, the puzzle Heathens included, and one more for each expecting Heathen,
    as "VVFP Heathen Aging.dll" counts it (tribe_count) -- is HE_TOPUP_BELOW (20) or more below that size.

WHAT IS WRITTEN.  Nothing in the save.  The player's choice (5 to 10) goes in a small request file the game reads
once (native/shared/heathen_evo.h HE_TOPUP_*):
    Documents\\LDW\\<game>\\Virtual Villagers Fun Patcher\\Save <S>\\Data\\Heathen Tribe\\Heathen Top-up - Save <S>.dat
    header  'VHU1', version 1, game 5, count 1, slot   (five little-endian words), then one word: how many.
When that village is next played, "VVFP Heathen Aging.dll" deletes the file and adds that many Heathens as the
tribe's ordinary arrivals (groups of at most five, each with its Arrived record), as far as the tribe size and the
room kept for believers let in -- never before The Last Heathen while no Heathen lives.  Refused while the game
runs.  Ticking it again before playing replaces the request; it never adds twice.
"""
from __future__ import annotations

import os
import struct
from dataclasses import dataclass, field
from pathlib import Path

import patcher_files
import vv_last_names as ln
import vv_log_tools as tools
import vv_save_backup

GAME = 5
LABEL = "Add Heathens to a small tribe"
MAGIC, VERSION, HEADER = 0x31554856, 1, 20          # 'VHU1' (heathen_evo.h)
LEAST, MOST, BELOW = 5, 10, 20                      # HE_TOPUP_MIN, HE_TOPUP_MAX, HE_TOPUP_BELOW
ROOM_MIN, ROOM_MAX, ROOM_DEFAULT = 10, 100, 20          # HE_ROOM_MIN, HE_ROOM_MAX, HE_ROOM_DEFAULT
TRIBE_MIN = 10                                      # HE_TRIBE_MIN
PROJECTS = 0x16D30                                  # the save's projects, (progress, time) each (G_PUZZLE_PROGRESS)
LAST_HEATHEN = 25                                   # The Last Heathen: solved at progress 1 (0x437171 registers it)
FOLDER = "Heathen Tribe"
FLAG = "VVFP Heathen Tribe Evolution.txt"
OPTIONS = "VVFP Heathen Options.txt"
FACTION = -0x1F                                     # record +0x1CEC from the name, not 0: a Heathen
PREGNANCY = ln.PREGNANCY[GAME]                      # record +0x1C4C, not 0: expecting
LITTER = PREGNANCY + 4                              # record +0x1C50: the babies on the way (R_LITTER)


class TopUpError(Exception):
    """Nothing was written; the message says why."""


@dataclass
class Survey:
    tribe: int = 0                                  # the tribe as the game's companion counts it
    tribe_max: int = 0                              # the tribe size the companion keeps (0: off)
    spare: int = 256                                # free records beyond the room kept for believers
    dormant: bool = False                           # no Heathen alive before The Last Heathen: the request is dropped
    notes: list[str] = field(default_factory=list)

    @property
    def below(self) -> int:
        return self.tribe_max - self.tribe if self.tribe_max > 0 else 0

    @property
    def offered(self) -> bool:
        """The companion would add at least LEAST: the tribe 20 or more below its size, LEAST records free beyond
        the room kept for believers (heathens_fit), and not the case keep_topup drops (no Heathen alive while The
        Last Heathen is unsolved)."""
        return self.tribe_max > 0 and self.below >= BELOW and self.spare >= LEAST and not self.dormant

    def most(self) -> int:
        """The largest chunk offered: up to 10, never past the tribe size or the free records."""
        return max(LEAST, min(MOST, self.below, self.spare))

    def summary(self) -> str:
        return (f"the tribe has {self.tribe} of its size {self.tribe_max}, {self.below} below; add {LEAST} to "
                f"{self.most()} Heathens as arrivals when the village is next played")


def request_path(folder: Path, slot: int) -> Path:
    return (Path(folder) / "Virtual Villagers Fun Patcher" / f"Save {int(slot)}" / "Data" / FOLDER
            / f"Heathen Top-up - Save {int(slot)}.dat")


def tribe_count(data: bytes) -> int:
    """The save's living Heathens plus every baby on the way, as the companion's tribe_count counts them: an
    expecting Heathen adds her litter (twins 2, triplets 3), or 1 when the litter field is not set."""
    n = 0
    for at in ln._entries(GAME, data):
        if data[at + FACTION] != 0:
            n += 1
            if struct.unpack_from("<i", data, at + PREGNANCY)[0] != 0:
                litter = struct.unpack_from("<i", data, at + LITTER)[0]
                n += litter if litter > 0 else 1
    return n


def _option(text: str, key: str, fallback: int, minimum: int, maximum: int) -> int:
    """heathen_evo.h he_option(): the first line "key=value" (spaces around either ignored, a decimal integer, '-'
    allowed, digits read until the first other character), kept within [minimum, maximum]; `fallback` when the key
    or its number is missing."""
    for raw in text[:4095].split("\n"):
        line = raw.lstrip(" \t\r\n")
        if line.startswith("#") or len(line) <= len(key) or not line.startswith(key):
            continue
        rest = line[len(key):].lstrip(" \t")
        if not rest.startswith("="):
            continue
        rest = rest[1:].lstrip(" \t")
        negative = rest.startswith("-")
        digits = ""
        for ch in rest[1:] if negative else rest:
            if not ch.isdigit() or not ch.isascii():
                break
            digits += ch
        if not digits:
            return fallback
        value = -int(digits) if negative else int(digits)
        return max(minimum, min(maximum, value))
    return fallback


def row_settings(game_folder: Path) -> tuple[bool, int, int]:
    """(the row is installed, its tribe_max, its room_kept) for the game in `game_folder` (the patcher's files
    folder beside it), read as the companion reads them (HE_OPT_TRIBE_MAX 0..256, HE_OPT_ROOM 10..100, 20)."""
    files = Path(game_folder)
    flag = files / patcher_files.installed_relative_path(FLAG)
    options = files / patcher_files.installed_relative_path(OPTIONS)
    if not flag.is_file():
        return False, 0, ROOM_DEFAULT
    try:
        text = options.read_bytes()[:4095].decode("ascii", errors="replace")
    except OSError:
        text = ""
    return (True, _option(text, "tribe_max", 0, 0, 256),
            _option(text, "room_kept", ROOM_DEFAULT, ROOM_MIN, ROOM_MAX))


def slot_count(exe: Path) -> int:
    """The villager table's size, as native/shared/vv5_villager_table.h reads it from the executable's own
    instructions: 256 only when the manager immediate (RVA 0x94051, after B9, before E9) is 0x800000 and the slot
    immediate (RVA 0x1F1E6) is 256; else the stock 150."""
    try:
        data = Path(exe).read_bytes()
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        sections = struct.unpack_from("<H", data, pe + 6)[0]
        table = pe + 24 + struct.unpack_from("<H", data, pe + 20)[0]

        def at(rva: int, size: int) -> bytes:
            for k in range(sections):
                virtual_size, address, raw_size, raw = struct.unpack_from("<IIII", data, table + 40 * k + 8)
                if address <= rva and rva + size <= address + max(virtual_size, raw_size) \
                        and rva + size - address <= raw_size:
                    return data[raw + rva - address:raw + rva - address + size]
            raise ValueError(rva)

        manager = at(0x94051 - 1, 6)
        if manager[0] == 0xB9 and manager[5] == 0xE9 and struct.unpack_from("<I", manager, 1)[0] == 0x800000 \
                and struct.unpack("<I", at(0x1F1E6, 4))[0] == 256:
            return 256
    except (OSError, ValueError, struct.error):
        pass
    return 150


def effective_tribe_max(tribe_max: int, room: int, slots: int) -> int:
    """The tribe size the companion keeps (VvfpStartup): at least HE_TRIBE_MIN, and never into the room kept for
    believers (the table's slots less room_kept, at least HE_TRIBE_MIN); 0 stays off."""
    if tribe_max <= 0:
        return 0
    tribe_max = max(tribe_max, TRIBE_MIN)
    if tribe_max > slots - room:
        tribe_max = max(slots - room, TRIBE_MIN)
    return tribe_max


def game_exe(folder: Path, game_folders: list[Path]) -> Path | None:
    """The executable of the game that saves into `folder`, when exactly one is found (vv_game_mechanics._game_exes,
    the repair window's own search)."""
    import vv_game_mechanics
    exes = vv_game_mechanics._game_exes(Path(folder), list(game_folders))
    return exes[0] if len(exes) == 1 else None


def game_folder(folder: Path, game_folders: list[Path]) -> Path | None:
    """The folder of that game (see game_exe)."""
    exe = game_exe(folder, game_folders)
    return exe.parent if exe is not None else None


def survey(folder: Path, slot: int, game_folders: list[Path]) -> Survey | None:
    """The offer for this save, or None when it is not offered at all (no single game found, the row not installed
    or its tribe size off).  The tribe size is the one the companion keeps (effective_tribe_max).  Reads only."""
    exe = game_exe(folder, game_folders)
    if exe is None:
        return None
    installed, tribe_max, room = row_settings(exe.parent)
    tribe_max = effective_tribe_max(tribe_max, room, slot_count(exe))
    if not installed or tribe_max <= 0:
        return None
    data = ln.save_path(folder, GAME, slot).read_bytes()
    return Survey(tribe=tribe_count(data), tribe_max=tribe_max, spare=spare(data, slot_count(exe), room),
                  dormant=dormant(data))


def spare(data: bytes, slots: int, room: int) -> int:
    """heathens_fit(): the records the save leaves free (the table's slots less every record the game loads,
    statues and bodies included) less the room kept for believers; 0 when the table is not found."""
    try:
        used = len(tools.load_checker().villager_offsets(GAME, data, []))
    except ValueError:
        return 0
    return max(0, slots - used - room)


def dormant(data: bytes) -> bool:
    """keep_topup() drops a request while no Heathen is alive and The Last Heathen is unsolved."""
    alive = any(data[at + FACTION] != 0 for at in ln._entries(GAME, data))
    return not alive and struct.unpack_from("<i", data, PROJECTS + 8 * LAST_HEATHEN)[0] < 1


def payload(slot: int, count: int) -> bytes:
    return struct.pack("<6I", MAGIC, VERSION, GAME, 1, int(slot), int(count))


def request(folder: Path, slot: int, count: int, found: Survey,
            processes: vv_save_backup.ProcessController | None = None) -> Path:
    """Write the request for `count` (5 to 10) Heathens.  Refused while the game runs or when the offer no longer
    holds."""
    if not found.offered:
        raise TopUpError("The tribe is not 20 or more below its size; nothing was written.")
    if not LEAST <= int(count) <= found.most():
        raise TopUpError(f"Choose {LEAST} to {found.most()} Heathens; nothing was written.")
    folder = Path(folder)
    controller = processes if processes is not None else vv_save_backup.WindowsProcesses()
    try:
        tools._refuse_if_running(folder, controller)
    except tools.LogToolError as exc:
        raise TopUpError(str(exc)) from exc
    path = request_path(folder, slot)
    temp = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp.write_bytes(payload(slot, count))
        os.replace(temp, path)
    except OSError as exc:
        try:
            temp.unlink()
        except OSError:
            pass
        raise TopUpError(f"The request could not be written ({exc}); nothing was changed.") from exc
    return path
