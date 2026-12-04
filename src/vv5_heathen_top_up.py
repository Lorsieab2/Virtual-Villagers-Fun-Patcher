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
tribe's ordinary arrivals (groups of at most four, each with its Arrived record), as far as the tribe size and the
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
    tribe_max: int = 0                              # the row's tribe size (0: off)
    notes: list[str] = field(default_factory=list)

    @property
    def below(self) -> int:
        return self.tribe_max - self.tribe if self.tribe_max > 0 else 0

    @property
    def offered(self) -> bool:
        return self.tribe_max > 0 and self.below >= BELOW

    def most(self) -> int:
        """The largest chunk offered: up to 10, never past the tribe size."""
        return max(LEAST, min(MOST, self.below))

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


def row_settings(game_folder: Path) -> tuple[bool, int]:
    """(the row is installed, its tribe_max) for the game in `game_folder` (the patcher's files folder beside it)."""
    files = Path(game_folder)
    flag = files / patcher_files.installed_relative_path(FLAG)
    options = files / patcher_files.installed_relative_path(OPTIONS)
    if not flag.is_file():
        return False, 0
    tribe_max = 0
    try:
        for line in options.read_text(encoding="ascii", errors="replace").splitlines():
            key, sep, value = line.split("#", 1)[0].partition("=")
            if sep and key.strip() == "tribe_max":
                tribe_max = int(value.strip()) if value.strip().isdigit() else 0
    except OSError:
        tribe_max = 0
    return True, max(0, tribe_max)


def game_folder(folder: Path, game_folders: list[Path]) -> Path | None:
    """The folder of the game that saves into `folder`, when exactly one is found (vv_game_mechanics._game_exes,
    the repair window's own search)."""
    import vv_game_mechanics
    exes = vv_game_mechanics._game_exes(Path(folder), list(game_folders))
    return exes[0].parent if len(exes) == 1 else None


def survey(folder: Path, slot: int, game_folders: list[Path]) -> Survey | None:
    """The offer for this save, or None when it is not offered at all (no single game found, the row not installed
    or its tribe size off).  Reads only."""
    found = game_folder(folder, game_folders)
    if found is None:
        return None
    installed, tribe_max = row_settings(found)
    if not installed or tribe_max <= 0:
        return None
    data = ln.save_path(folder, GAME, slot).read_bytes()
    return Survey(tribe=tribe_count(data), tribe_max=tribe_max)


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
