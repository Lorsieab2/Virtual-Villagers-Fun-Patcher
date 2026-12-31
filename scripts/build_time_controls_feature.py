"""Generate data/vv1_time_controls_feature.json .. data/vv5_time_controls_feature.json.

The owner (2026-12-30): "can you add Time Controls to all the VV games the way the Virtual Families and Fish/Plant
Tycoon Patchers do?"

One row, "Time Controls", in each game: on by default and in Owner's Defaults.  Companion only: "VVFP Time Controls.dll"
(native/vvfp_time_controls), started by VVFP More Companions.dll from the fourth word (bit 2), writes its five sites at
run time after checking their stock bytes, all or none.  The sites are read from the DLL's source, which holds the one
table of them.  The DLL is pinned by SHA-256, so re-run this after every rebuild (it rebuilds first unless --no-build).
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "Time Controls"
DLL_NAME = "VVFP Time Controls.dll"
DLL = ROOT / "assets" / "time_controls" / DLL_NAME
SOURCE = ROOT / "native" / "vvfp_time_controls" / "vvfp_time_controls.c"
INSTALLED_BY = f"{DLL_NAME}, VvfpStartup (started by VVFP More Companions.dll, fourth word)"
FIELDS = ("epoch", "wide", "read_site", "read_stock", "load_site", "done_call", "attach", "vtable", "mouse", "message",
          "state", "x", "y", "fast_y", "strings", "speed", "kept", "make", "button", "label", "picture",
          "images", "image", "image_id", "colors")


def row_id(game: int) -> str:
    return f"vv{game}_time_controls"


def tables() -> dict[int, dict]:
    """The companion's own table (GAMES in its source), by game."""
    text = SOURCE.read_text(encoding="utf-8")
    body = text.split("static const tc_game GAMES[6] = {", 1)[1].split("\n};", 1)[0]
    out = {}
    for game, entry in enumerate(re.findall(r"\{(0x[^{}]*\{[^{}]*\}[^{}]*)\}", body), 1):
        stock = re.search(r"\{([^{}]*)\}", entry)
        values = [v.strip() for v in entry.replace(stock.group(0), "STOCK").split(",")]
        row = dict(zip(FIELDS, values, strict=True))
        row["read_stock"] = bytes(int(v, 16) for v in stock.group(1).split(","))
        out[game] = {k: v if k in ("read_stock", "picture") else int(v.rstrip("u"), 0) for k, v in row.items()}
    assert sorted(out) == [1, 2, 3, 4, 5]
    return out


def sites(t: dict) -> list[dict]:
    call = b"\xE8" + struct.pack("<i", t["attach"] - (t["done_call"] + 5))
    listed = [
        (t["read_site"], t["read_stock"], "the clock routine's read of the clock's epoch: `call` the companion, which "
         "moves the epoch while 5x or 10x is on and then makes the same read"),
        (t["load_site"], b"\x89\x0D" + struct.pack("<I", t["epoch"]), "the load routine's write of the save's own "
         "epoch: `call` the companion, which makes the same write and ends 5x and 10x"),
        (t["done_call"], call, "the Options screen's constructor, `call attach` for its Done button: `call` the "
         "companion, which makes the same call and adds the Time Controls button beside it"),
        (t["vtable"] + 4, struct.pack("<I", t["mouse"]), "the Options screen's vtable slot 1 (mouse): the companion, "
         "which ends 5x and 10x on a press on Fast and calls the stock handler"),
        (t["vtable"] + 12, struct.pack("<I", t["message"]), "the Options screen's vtable slot 3 (messages): the "
         "companion, which opens the window for its own button and calls the stock handler for everything else"),
    ]
    return [{"va": f"0x{va:X}", "stock_bytes": stock.hex().upper(), "routine": what, "installed_by": INSTALLED_BY}
            for va, stock, what in listed]


DESCRIPTION = (
    "Adds a \"Time Controls\" button beside Done on the game's Options screen. It opens a window that shows the "
    "game's speed and has Pause, Resume, Slow, Normal, Fast, 5x and 10x. Slow, Normal, Fast and Pause are the game's "
    "own. **5x and 10x are exactly five and ten times Normal speed (Fast is twice Normal):** everything the game "
    "times goes that much faster, from aging and pregnancy to crops, research and island events. Villagers walk and "
    "move at their usual pace. **5x and 10x last until you pick another speed, load a village or close the game; "
    "while the game is closed, the village goes on at Fast, never at 5x or 10x.** Pausing only holds them. "
    "**With \"Story / Cheat Upgrades\" on, the window also has \"Choose Time Skip Amount...\"**, the same upgrade at "
    "the same price. **On by default and in Owner's Defaults; nothing changes until you use it.** **Needs no other "
    "patch; works in every population mode.** The companion is \"VVFP Time Controls.dll\"; it never writes a file."
)


def row(game: int, dll_sha: str) -> dict:
    t = tables()[game]
    return {
        "id": row_id(game),
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": f"vv{game}",
        "name": NAME,
        "description": DESCRIPTION,
        "output_tag": "Time Controls",
        "dependencies": [],
        "behavior_changes": [
            f"The Options screen has one more button beside Done, made by the game's own button code. Its window makes "
            f"the game's own speed change (the state's +0x{t['speed']:X}: 10 Slow, 6 Normal, 3 Fast, 999 more while "
            "paused).",
            f"5x and 10x: the game is set to its own Fast, and the epoch of its clock (0x{t['epoch']:X}) goes back by "
            "1.5 or 4 more seconds for each second that passes, a second or a few at a time, so the clock runs at 5 or "
            "10 times Normal. No new speed value is ever stored.",
        ],
        "explicit_non_changes": [
            "No executable byte is patched: the companion writes its five sites at run time, only after verifying "
            "their stock bytes, all or none.",
            "The speed field never holds anything but the game's own values, so the time that passes while the game is "
            "closed is counted at Fast, as when Fast itself was on. Loading any save ends 5x and 10x.",
            "At most 2 seconds of real time are counted at each read of the clock: a PC that slept, or a window left "
            "open, adds nothing extra.",
            "No villager is created, removed, aged directly or renamed: births, the special ways children arrive, "
            "deaths and events all come from the game's own rules as its clock reaches them.",
            "Walking, animation and sounds keep their usual pace. Nothing is written to a file; the save holds the "
            "same fields as the stock game's.",
        ],
        "companion_files": [
            {"source": f"assets/time_controls/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
        ],
        "patches": [],
        "runtime_detours": sites(t),
    }


def main() -> None:
    if "--no-build" not in sys.argv[1:]:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "scripts" / "build_vvfp_time_controls.ps1")], check=True)
    digest = hashlib.sha256(DLL.read_bytes()).hexdigest().upper()
    for game in range(1, 6):
        out = ROOT / "data" / f"{row_id(game)}_feature.json"
        out.write_text(json.dumps(row(game, digest), indent=2) + "\n", encoding="utf-8", newline="\n")
        print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
