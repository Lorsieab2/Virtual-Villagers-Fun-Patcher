"""Generate data/vv4_no_racing_or_jumping_contest_feature.json and data/vv5_no_racing_or_jumping_contest_feature.json.

The owner (2026-12-07): "default off patches to disable Racing! and Jumping Contest! when two children are dropped on
each other." -- "the no racing and jumping contest must be one patch!" -- "that one is off in owners defaults."

One row, "No Racing or Jumping Contest", in each game that has the two games: The Tree of Life and New Believers (A New
Home, The Lost Children and The Secret City carry neither string and start no contest).  Off by default and in Owner's
Defaults.  Companion only: "VVFP No Racing.dll" (native/vvfp_no_racing), started by VVFP More Companions.dll from the
third word (bit 27), writes one site per game at run time after checking its stock bytes.  The DLL is pinned by
SHA-256, so re-run this after every rebuild (it rebuilds first unless --no-build).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "No Racing or Jumping Contest"
DLL_NAME = "VVFP No Racing.dll"
DLL = ROOT / "assets" / "no_racing" / DLL_NAME
INSTALLED_BY = f"{DLL_NAME}, VvfpStartup (started by VVFP More Companions.dll, third word)"
GAMES = (4, 5)


def row_id(game: int) -> str:
    return f"vv{game}_no_racing_or_jumping_contest"


# game: (the site, its stock bytes, the bytes written, what the site is, the stock block, the fall-through)
SITES = {
    4: (0x440D20, "8BCFE8397F0200", "E9CD0100009090",
        "the village input handler's villager drop 0x440C60 (called from 0x441065), after both villagers are found "
        "under 14 (age below 280, 0x440CFF..0x440D1A): `mov ecx, edi / call 0x468C60`, the dropped child's step "
        "clear that begins the Racing! / Jumping contest block. Written as `jmp 0x440EF2` (the routine's own exit "
        "for a child dropped on a 14-17 year old) and two nops",
        "both villagers' steps cleared (0x468C60), the game's rand(3) (0x4036D0): 0 -> both get Racing! (behaviour "
        "0xBF, 0x440D96..0x440DBB), 1 -> both get Jumping contest (0x43, 0x440D69..0x440D88), 2 -> the village's "
        "children's Jumping contest started (0x4671A0 on 0x50E568 with 0x43, 0x440D4A..0x440D5B)",
        "0x440EF2, the routine's epilogue: the same exit a child dropped on a 14-17 year old takes "
        "(0x440DC9 -> 0x440E5C -> 0x440EF2), so the drop does nothing more"),
    5: (0x443E18, "8BCFE821F60200", "E91B0200009090",
        "the village input handler's villager drop 0x443BF0 (called from 0x444201), after both villagers are found "
        "under 14 (age below 280, 0x443DFD..0x443E12): `mov ecx, edi / call 0x473440`, the dropped child's step "
        "clear that begins the Racing! / Jumping contest! block. Written as `jmp 0x444038` (the routine's own "
        "\"not handled\" exit, al = 0, for a child dropped on a 14-17 year old) and two nops",
        "both villagers' steps cleared (0x473440), the game's rand(3) (0x403660): 0 -> both get Racing! (behaviour "
        "0x83, 0x443E8F..0x443EB4), 1 -> both get Jumping contest! (0x49, 0x443E60..0x443E7F), 2 -> the village's "
        "children's Jumping contest! started (0x470C60 on 0x554148 with 0x49, 0x443E3E..0x443E50)",
        "0x444038, the routine's \"not handled\" exit (al = 0): the same exit a child dropped on a 14-17 year old "
        "takes (0x443EC4 -> 0x443F95 -> 0x444038); its caller then treats the drop as a drop on the ground there "
        "(0x44420A: the area dispatcher 0x4794A0 with 0), as for a drop on nobody"),
}


def description(game: int) -> str:
    after = ("nothing happens, as when you drop a child on a 14-17 year old" if game == 4 else
             "the child is dropped on that spot as if no one stood there, as when you drop a child on a 14-17 "
             "year old")
    return (
        "Dropping a child (under 14) on another child normally starts Racing! or Jumping Contest!: the two race or "
        "jump, or the village's children start a jumping contest. With this patch, that drop never starts either: "
        f"{after}. Neither child is stopped or held, and both go on with what they were doing. **In The Tree of Life "
        "and New Believers only: A New Home, The Lost Children and The Secret City have no Racing! or Jumping "
        "Contest!.** **Only your drops change: children still race and hold jumping contests by themselves, as in "
        "the normal game.** A sick child you drop on is still sent for healing, and every other drop works as "
        "before. **Off by default and in Owner's Defaults.** **Needs no other patch; works the same with every "
        "other patch and in every population mode.** **Not yet seen in a running game** (checked by emulation of "
        "the stock executable). The companion is \"VVFP No Racing.dll\"; it never writes a save or a file."
    )


def row(game: int, dll_sha: str) -> dict:
    va, stock, written, what, block, exit_ = SITES[game]
    return {
        "id": row_id(game),
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": f"vv{game}",
        "name": NAME,
        "description": description(game),
        "output_tag": "No Racing",
        "dependencies": [],
        "behavior_changes": [
            f"A child (age below 280) dropped on a child: the stock block -- {block} -- is skipped; the drop goes "
            f"to {exit_}. Neither villager's steps are cleared, no behaviour is set, no contest is started and the "
            "game's rand is not drawn.",
        ],
        "explicit_non_changes": [
            "No executable byte is patched: the companion writes the one site at run time, only after verifying its "
            "stock bytes; the jump enters the routine's own exit with the stack and saved registers as its other "
            "exits leave them.",
            "Children starting Racing! or Jumping contest by themselves, and the Custom Island Event's actions, are "
            "the game's own: only the player's drop of a child on a child changes.",
            "A sick villager dropped on (healing), and every other pair of ages (an adult or a 14-17 year old on "
            "anyone, a child on a 14-17 year old or an adult) keep their stock result.",
            "Nothing is written to a save, a villager record or a file; no text is shown.",
        ],
        "companion_files": [
            {"source": f"assets/no_racing/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
        ],
        "patches": [],
        "runtime_detours": [
            {"va": f"0x{va:X}", "stock_bytes": stock, "written_bytes": written, "routine": what,
             "installed_by": INSTALLED_BY},
        ],
    }


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def main() -> None:
    if "--no-build" not in sys.argv[1:]:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "scripts" / "build_vvfp_no_racing.ps1")], check=True)
    digest = sha(DLL)
    for game in GAMES:
        out = ROOT / "data" / f"{row_id(game)}_feature.json"
        out.write_text(json.dumps(row(game, digest), indent=2) + "\n", encoding="utf-8", newline="\n")
        print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
