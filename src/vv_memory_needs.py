"""How much memory the games need, and the question before a patch (the owner, 2026-12-30: "put a prompt in the patcher
saying how much memory is required").

The numbers are the most memory each patched game used in a test run on 2026-12-30: about 45 seconds from its start,
with a big village, Skin Tones and the player's other patches on, first with HD Graphics off, then at 4x (2x uses
smaller pictures of the same kind, so it is told as "up to").  Rounded up to the next 0.1 GB.
"""
from __future__ import annotations

import ctypes
import sys

# {game: (its title, GB with HD Graphics off, GB with 4x HD Graphics)}
NEEDS = {
    "vv1": ("A New Home", 0.7, 1.7),
    "vv2": ("The Lost Children", 0.0, 0.0),
    "vv3": ("The Secret City", 0.8, 1.9),
    "vv4": ("The Tree of Life", 0.0, 0.0),
    "vv5": ("New Believers", 1.0, 2.2),
}
# Free memory beyond the game's own: Windows and the game's graphics driver need some while it runs.
SPARE_GB = 0.5
TITLE = "Memory these games need"


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
        (name, ctypes.c_ulonglong) for name in ("total", "free", "total_page", "free_page", "total_virtual",
                                                "free_virtual", "free_extended")]


def pc_memory() -> tuple[float, float] | None:
    """(this PC's memory, the memory free now) in GB; None when Windows does not say."""
    if sys.platform != "win32":
        return None
    status = _MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return status.total / 2 ** 30, status.free / 2 ** 30


def windows_is_64_bit() -> bool:
    """Whether Windows is 64-bit: only then does a game get 4 GB (a 32-bit Windows gives every game 2 GB)."""
    if sys.maxsize > 2 ** 32 or sys.platform != "win32":
        return True
    wow = ctypes.c_int(0)
    kernel = ctypes.windll.kernel32
    return bool(kernel.IsWow64Process(ctypes.c_void_p(-1), ctypes.byref(wow)) and wow.value)


def need_gb(game: str, hd_scale: int) -> float:
    return NEEDS[game][2 if hd_scale else 1]


def prompt_text(hd_scales: dict[str, int], memory: tuple[float, float] | None, is_64_bit: bool = True) -> str:
    """The question before a patch, for the games about to be patched ({game: its HD scale, 0 for off})."""
    lines = ["How much memory (RAM) each game can use while you play:", ""]
    for game, scale in hd_scales.items():
        with_hd = f"with {scale}x HD Graphics" if scale else "with HD Graphics off"
        lines.append(f"\u2022 {NEEDS[game][0]}: up to about {need_gb(game, scale):.1f} GB, {with_hd}")
    lines += ["", "That is for one game at a time, measured with a big village. Closing the game frees it all."]
    most = max(need_gb(game, scale) for game, scale in hd_scales.items())
    hd = any(hd_scales.values())
    if memory is not None:
        total, free = memory
        lines += ["", f"This PC has {total:.1f} GB, and {free:.1f} GB is free now."]
        if free < most + SPARE_GB:
            lines.append("That may not be enough right now. Close other programs before you play"
                         + (", or choose a lower HD Graphics setting on the Upscaling tab." if hd else "."))
    if hd and not is_64_bit:
        lines += ["", "This Windows is 32-bit, which gives a game only 2 GB. HD Graphics may leave some pictures in the "
                  "original art, or the game may close. 64-bit Windows is recommended for HD Graphics."]
    lines += ["", "Patch now?"]
    return "\n".join(lines)
