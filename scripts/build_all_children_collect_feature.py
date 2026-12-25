"""Write the five "All Children Collect a Dropped-On Item" rows (the owner, 2026-12-07: "new default off patch except
in owners defaults: dropping one child on a mushroom or collectible makes all of them run over and collect it. even
if it disappears, all the children will run over and collect that item exactly once."; "dropping a child on another
item makes all the children grab it instantly."; "the running over and collecting it part is cosmetic but they
already have it. incase they get interrupted it still counts when dropped").

THE CHANGE: "VVFP All Children Collect.dll" (native/vvfp_all_children_collect; its header has the per-game research)
takes over the drop's call of the item job (A New Home, The Lost Children) or of the item dispatcher and three entries
of the collectible manager's vtable (The Secret City, The Tree of Life, New Believers).  At the drop every child the
game lets pick items is credited once by the game's own award; the others with empty hands run over and play the
pick and carry, which removes and awards nothing.  The owner (2026-12-11): "the item itself should visually still be
able to be picked up by children as normal (stock game)": the item stays until the dropped child's own pick takes
it, and later drops on it are the game's own but pay a credited child nothing more.
tests/test_all_children_collect.py runs it by emulation.

One command after the DLL's source changes: this script builds it (scripts/build_vvfp_all_children_collect.ps1) and
pins it by SHA-256 in all five rows.  --no-build pins what is already built.
"""
from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DLL_NAME = "VVFP All Children Collect.dll"
DLL = ROOT / "assets" / "all_children_collect" / DLL_NAME
INSTALLED_BY = f"{DLL_NAME}, VvfpStartup (started by VVFP More Companions.dll, third word)"
STOCK = ROOT / "research" / "stock-executables"
EXE = {1: "A New Home", 2: "The Lost Children", 3: "The Secret City", 4: "The Tree of Life", 5: "New Believers"}
NAME = "All Children Collect a Dropped-On Item"

# The drop's calls taken over: (call site, the routine it calls, what it is).
SITES = {
    1: ((0x4251CC, 0x444500, "the mushroom pick job"),),
    2: ((0x430CC9, 0x45BCA0, "the mushroom pick job"), (0x430D0A, 0x45BF10, "the collectible pick job")),
    3: ((0x46991A, 0x42D2E0, "the item dispatcher"),),
    4: ((0x441024, 0x4131A0, "the item dispatcher"),),
    5: ((0x4441C9, 0x413660, "the item dispatcher"),),
}
# The collectible manager's vtable (The Secret City, The Tree of Life, New Believers): vf0 the pickup, vf1 the award,
# vf2 the drop's hit test, with the stock routine each holds.
VTABLE = {
    3: (0x482938, (0x42D5E0, 0x42DEB0, 0x42DDB0)),
    4: (0x48C4D8, (0x4139A0, 0x414410, 0x413A20)),
    5: (0x4974F8, (0x413DC0, 0x4146B0, 0x413E40)),
}
VF_NAMES = ("the pickup (vf0)", "the award (vf1)", "the drop's hit test (vf2)")

ITEMS = {
    1: "a mushroom (A New Home has mushrooms only)",
    2: "a mushroom or a collectible",
    3: "a mushroom or a collectible",
    4: "a mushroom or a collectible",
    5: "a mushroom or a collectible",
}
CREDIT = {
    1: "the food (8, or 45 for the rare mushroom), Mushrooms Found and the food tip",
    2: "the food (the Super-Secret Golden Mushroom's 100), Mushrooms Found, the collection piece found and the tips",
    3: "the food, Mushrooms Found (the golden mushroom counts), the collection piece or its tech points",
    4: "the food, Mushrooms Found (the golden mushroom counts), the collection piece or its tech points",
    5: "the food, Mushrooms Found (the golden mushroom counts), the collection piece or its tech points",
}
EXTRA = {
    1: "",
    2: "",
    3: "",
    4: (" **A mushroom dropped on while the stew quest wants mushrooms is left to the game** (the child takes it to "
        "the stew as usual)."),
    5: " **Heathens and a child on the healer's stretcher are left out**, as the game leaves them out of picking.",
}

COMMON_TAIL = (
    " **Off by default; Owner's Defaults ticks it.** **Needs no other patch.** **Works with Fix Vanilla Bugs, Picked "
    "Up Collectibles Stay Collected (still exactly once each) and in every population mode.** **Not yet seen in a running game** (checked by emulation of the stock executable). "
    "The companion is \"VVFP All Children Collect.dll\", started by VVFP More Companions.dll; nothing is written to a "
    "save."
)


def description(game: int) -> str:
    return (
        f"Drop one child on {ITEMS[game]} and every child gets one. At that moment each child the game lets pick "
        "things up (not an adult, not one holding a baby or being carried) is credited once, exactly as if they had "
        f"picked and delivered it: {CREDIT[game]}. **The item stays on the island as in the normal game**: the "
        "child you dropped walks over, bends down and picks it up, and it disappears then; until then you can drop "
        "another child on it as the game allows. Every other child with empty "
        "hands runs over, bends down and carries one to the store, as the game's own pickup looks; **that run is "
        "only for show**: they already have it, so if it is interrupted nothing is lost, and finishing it adds "
        "nothing. **Each child is credited only once per item**: the dropped child's own delivery, a later drop on "
        "the same item and a later pickup of it pay nothing more (a child who could not pick things up at the first "
        "drop is the game's own). A child already carrying something keeps its own load and is credited too. "
        "Dropping a child on the next item does the same again. Dropping an adult is the game's own pickup, "
        "unchanged." + EXTRA[game] + VV2_RUN.get(game, "") + (CHEAT if game != 1 else "") + COMMON_TAIL
    )


VV2_RUN = {2: (" When the dropped child picks the item up, the game stops one other child still on its way to it, as "
               "it does when two children are dropped on one item; that child's run was only for show.")}
CHEAT = (" **With the VV1 Mushroom/Collectible Duplication Cheat also ticked, more children dropped on the item each "
         "pick it up, but it does not multiply** (every child already got one).")


BEHAVIOR = {
    1: ["The drop on the mushroom's map area 0x21 calls the job 0x444500 at 0x4251CC (its only caller); that call "
        "goes to the companion. The stock job runs for the dropped child; its award steps (step 0xE, callback 0x20 "
        "+ the kind) are taken out of its queue (record +0x44, 29 entries) and its pick (step 0xE, callback 42: end time "
        "+0xACAC = 1, the map update 0x416380) stays, so the mushroom leaves the island when the child picks it.",
        "Each child in use (+0x28), not in the hand (+0x2A), alive (+0x344 > 0), under 0x118 (+0x348) and not "
        "holding a baby (+0x358), the dropped child included, is credited once by the dispatcher 0x43A230 with "
        "callback 0x20 + the mushroom's kind. Picked Up Collectibles Stay Collected pays at the pick: its companion asks "
        "this one first, and a child credited for that mushroom is paid nothing more. The mushroom (its top-left and end time) is remembered with "
        "the children credited: a later drop on it gives a child it credited the job without its award steps, any "
        "other child the stock job.",
        "The others with empty hands (+0x3C = 0x13) get the job 0x444500, every step 0xE (pick and award) taken "
        "out, a walk (step 3, speed 100) to the mushroom pushed in front (0x4399F0 mode 2) and the queue started "
        "again (0x43DEF0)."],
    2: ["The drops on the map areas 0x2F / 0x30 call the mushroom job 0x45BCA0 (0x430CC9) and the collectible job "
        "0x45BF10 (0x430D0A), their only callers; those calls go to the companion. The job runs for the dropped "
        "child; its award step (step 0x11 calling 39, 40 or 41) is taken out of its queue (record +0x4C, 49 "
        "entries) and its pick (step 0x11 calling 0x3E or 0x3F: the game's own removal 0x415280 of the item "
        "[villagers+0xE574F4]) stays, so the item leaves the island when the child picks it.",
        "Each child in use (+0x30), alive (+0x52C > 0), +0x558 = 0, not holding a baby (+0x540) and under 0x118 "
        "(+0x530), the dropped child included, is credited once by the dispatcher 0x461B10 (41 a collectible, 39 a "
        "mushroom, 40 the golden mushroom), its carried field +0x44 set to the item's kind + 0x1E for that call as "
        "the job's carry step sets it, and put back after. The item (its kind, place and end time +0x24) is "
        "remembered with the children credited: a later drop on it gives a child it credited the job without its "
        "award step, any other child the stock job.",
        "The others with empty hands (+0x44 = 0x1A) get the job, its pick and award steps taken out, a walk (step 3, "
        "speed 100) to the item pushed in front (0x449B70 mode 2) and the queue started again (0x44FBB0). The stock "
        "pick then stops the first other child whose status is still the pick's, as for two children dropped on "
        "one item: possibly one of these runs."],
}
LATER_NAMES = {3: "The Secret City", 4: "The Tree of Life", 5: "New Believers"}
LATER = {
    3: dict(manager=0x58F428, remove=0x42D520, act=0x455570, walk=0x4611B0, start=0x461BF0, point=0x4202F0,
            area_at=0x4205B0, actions="0x2F / 0x30", who="in use (+0xF10), not in the hand (+0xF12), alive (+0xE78), "
            "not nursing (+0xE8C), under 0x118 (+0xDC4)", carried="+0xF20"),
    4: dict(manager=0x4CC838, remove=0x4138C0, act=0x45DEC0, walk=0x469050, start=0x46A030, point=0x46C660,
            area_at=0x46C3F0, actions="0x1E / 0x1F (the stew quest's 0x90 is left to the game)",
            who="in use (+0x1CC4), not in the hand (+0x1CC5), not a body (+0x1CC7), alive (+0x1C40), not nursing "
            "(+0x1C4C), under 0x118 (+0x1B8C)", carried="+0x1CDC"),
    5: dict(manager=0x4DBFC8, remove=0x413CE0, act=0x465580, walk=0x4745A0, start=0x473590, point=0x477B90,
            area_at=0x477840, actions="0x23 / 0x24",
            who="in use (+0x1CD4), not in the hand (+0x1CD5), alive (+0x1C40), not nursing (+0x1C4C), under 0x118 "
            "(+0x1B8C), not a Heathen (+0x1CEC), not on the stretcher (+0x1CE1)", carried="+0x1D0C"),
}
for _g, _d in LATER.items():
    _site, _disp, _ = SITES[_g][0]
    _vt, _vfs = VTABLE[_g]
    BEHAVIOR[_g] = [
        f"The drop handler's call of the item dispatcher (0x{_site:X} -> 0x{_disp:X}) goes to the companion, and the "
        f"collectible manager's (0x{_d['manager']:X}) vtable entries vf0, vf1, vf2 at 0x{_vt:X} point at the "
        "companion, each calling the entry it held before (Fix Vanilla Bugs' Exact Pickups included).",
        f"The dispatcher runs as stock; when the drop hit an item (the slot whose reservation vf2 stamped), the "
        f"child is under 0x118, the action is the pick ({_d['actions']}) and the slot is not one already credited: "
        "the slot stays on the island and is remembered (id, end time +8, place) with the children credited; each "
        f"child {_d['who']} is credited once through the game's own vf1, given a zeroed adult stand-in whose feet "
        f"are on a point of the item's delivery area (0x{_d['point']:X}, checked by 0x{_d['area_at']:X}); with no "
        "such point the drop is left as stock. A drop on a remembered slot still there is the game's own.",
        "The dropped child's vf0 is the game's own and takes the item; its load, and the load of any credited child "
        "later dropped on that item or taking it some other way, is marked paid: its vf1 credits nothing. "
        f"The others with empty hands ({_d['carried']} = -1) are marked as runs: their vf0 removes nothing and "
        "answers 1, their vf1 credits nothing and clears the mark. They get the game's own pick "
        f"action (0x{_d['act']:X}), a walk at speed 100 pushed in front (0x{_d['walk']:X}) and the queue started "
        f"again (0x{_d['start']:X}).",
    ]

NON_CHANGES = [
    "No executable byte is patched: the companion replaces the call(s) and vtable entries at run time, only after "
    "verifying every one and the first bytes of every routine it calls against the stock game; all are written or "
    "none.",
    "No item is taken off the island at the drop: the dropped-on item leaves it only by the game's own pick, as in "
    "the normal game; no other item is removed or added. Each child is credited exactly once per item, by the "
    "game's own award routine, with exactly what the stock pickup gives.",
    "Adults dropped on an item, and every pickup not started by a drop on a child, are the game's own. Reservations "
    "and a carrying child's own job are never touched; the runs use the game's own walk and router.",
    "Nothing is written to a save, a file or a villager record except through the game's own routines (and, in The "
    "Lost Children, the carried field for the length of one award call).",
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def file_offset(data: bytes, va: int) -> int:
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    count = struct.unpack_from("<H", data, pe + 6)[0]
    table = pe + 24 + struct.unpack_from("<H", data, pe + 20)[0]
    image = struct.unpack_from("<I", data, pe + 52)[0]
    for n in range(count):
        size, rva, _, raw = struct.unpack_from("<IIII", data, table + 40 * n + 8)
        if rva <= va - image < rva + size:
            return va - image - rva + raw
    raise ValueError(hex(va))


def stock_bytes(game: int, va: int, expect: bytes) -> str:
    exe = STOCK / f"Virtual Villagers - {EXE[game]}.exe"
    if exe.is_file():
        data = exe.read_bytes()
        at = file_offset(data, va)
        assert data[at:at + len(expect)] == expect, (game, hex(va))
    return expect.hex().upper()


def detours(game: int) -> list[dict]:
    out = []
    for site, target, what in SITES[game]:
        call = b"\xE8" + struct.pack("<I", (target - (site + 5)) & 0xFFFFFFFF)
        out.append({"va": f"0x{site:X}", "stock_bytes": stock_bytes(game, site, call), "written_bytes": "E8XXXXXXXX",
                    "routine": f"the drop's call of {what} 0x{target:X} goes to the companion, which calls it, then "
                               "credits every child once and sends the others with empty hands to run over",
                    "installed_by": INSTALLED_BY})
    if game in VTABLE:
        base, stock = VTABLE[game]
        for n, routine in enumerate(stock):
            out.append({"va": f"0x{base + 4 * n:X}",
                        "stock_bytes": stock_bytes(game, base + 4 * n, struct.pack("<I", routine)),
                        "written_bytes": "XXXXXXXX",
                        "routine": f"the collectible manager's {VF_NAMES[n]} 0x{routine:X} goes to the companion, "
                                   "which calls the entry held before except for a child the drop already credited",
                        "installed_by": INSTALLED_BY})
    return out


def row(game: int, dll_sha: str) -> dict:
    return {
        "id": f"vv{game}_all_children_collect",
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": f"vv{game}",
        "name": NAME,
        "description": description(game),
        "output_tag": NAME,
        "dependencies": [],
        "behavior_changes": BEHAVIOR[game],
        "explicit_non_changes": NON_CHANGES,
        "evidence_status": ("the stock drops, pick jobs, awards and item removal traced statically; the companion's "
                            "install, the credit once per child, the cosmetic runs, interrupted runs and the stock "
                            "drop without it emulated on the rendered executable in tests/test_all_children_collect.py; "
                            "runtime/player confirmation pending"),
        "companion_files": [
            {"source": f"assets/all_children_collect/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
        ],
        "patches": [],
        "runtime_detours": detours(game),
    }


def main() -> None:
    if "--no-build" not in sys.argv[1:]:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "scripts" / "build_vvfp_all_children_collect.ps1")], check=True)
    dll_sha = sha(DLL)
    for game in range(1, 6):
        out = ROOT / "data" / f"vv{game}_all_children_collect_feature.json"
        out.write_text(json.dumps(row(game, dll_sha), indent=2) + "\n", encoding="utf-8", newline="\n")
        print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
