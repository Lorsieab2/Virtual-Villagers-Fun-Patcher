"""Write New Believers' two grave-mask rows (the owner, 2026-12-07), both shipping "VVFP Grave Masks.dll":

  "Heathen Masks on the Shrine to the Ancestors" -- "in owners defaults toggle heathen masks on for shrine to
      ancestors"; asked what it should do, the owner chose "Mask on the portrait".
  "Masks on the Mausoleum's Graves" -- "i also wanted a toggle for the mausoleum too. for people who wore masks to
      wear them or not".

Both off in Default Patches and on in Owner's Defaults.  The companion (native/vvfp_grave_masks) splices the
Mausoleum screen's head draw and the roster writer's entry at run time; tests/test_vv5_grave_masks.py proves it by
emulation of the stock executable.

One command after the DLL's source changes: this script builds it (scripts/build_vvfp_grave_masks.ps1), writes each
row's flag file and pins everything by SHA-256.  --no-build pins what is already built.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DLL_NAME = "VVFP Grave Masks.dll"
ASSETS = ROOT / "assets" / "grave_masks"
DLL = ASSETS / DLL_NAME
INSTALLED_BY = f"{DLL_NAME}, VvfpStartup (started by VVFP More Companions.dll, third word)"

SHRINE_ID = "vv5_shrine_grave_masks"
MAUSOLEUM_ID = "vv5_mausoleum_grave_masks"
SHRINE_NAME = "Heathen Masks on the Shrine to the Ancestors"
MAUSOLEUM_NAME = "Masks on the Mausoleum's Graves"
SHRINE_FLAG = "VVFP Shrine Grave Masks.txt"
MAUSOLEUM_FLAG = "VVFP Mausoleum Grave Masks.txt"

SITES = (
    (0x43F910, "E88BA3FCFF", "E8XXXXXXXX",
     "the Mausoleum screen's row draw 0x43F749..0x43F93B (ebp the grave): its head draw `call 0x409CA0` (sheet, x, "
     "y, row = the grave's head, column 5 (+8 for a grave of 1100 or more), the integer scale, 0). The companion "
     "calls the game's own draw with the same arguments first, then -- for a grave of a ticked roster whose mask is "
     "proven -- the game's own head fetch 0x451DA0 (sprite manager 0x5258B8) for the head and for head 0x1E + the "
     "mask (0 Blue .. 4 the Tribal Chief's: the mask sheet), facing 5 and the row's own float scale ([esp+0x34] at "
     "the draw's entry, the head fetch's), and the draw 0x409CA0 on the same renderer at the head's place (its "
     "offset put back, the mask's taken off), row = the mask, column 5, the head's integer scale, as the village "
     "draws a Heathen's mask (0x472919..0x47298F); every register and flag as the stock call leaves them"),
    (0x464C70, "515556894C2408", "E9XXXXXXXX9090",
     "the Roster of the Dead writer 0x464C70's entry `push ecx; push ebp; push esi; mov [esp+8], ecx` (thiscall "
     "(record, burier id); ecx the believers' roster 0x5481A8 or the Heathens' table of VVFP Heathen "
     "Mausoleum.dll): the mask drawn on the one who died (native/shared/mask_line.h vv_mask_value) is kept with the "
     "grave's roster, name +0x1B9C, age +0x1B8C, head +0x1BB8 and body +0x1BBC (what the writer copies into the "
     "grave), then the same four instructions and on at 0x464C77"),
)

COMMON_BEHAVIOR = [
    "THE MASK AT DEATH: at the Roster of the Dead writer's entry (0x464C70: every burial, the believers' at "
    "0x473FA9 and the Heathens' the Heathen Mausoleum routes there, and every grave VVFP Cause of Death.dll lays) "
    "the record is still the one who died; the mask drawn on them (a Heathen's own: the game's choice at 0x4728C6 -- "
    "purple for the roles 12 and 14-16, the Chief's for 13, else orange +0x1CED, red +0x1CEE or blue -- or the one "
    "Heathens Keep Their Masks When Converted draws on one who went back; else the Origins companion's VvfpMaskOf, "
    "a mask chosen with Change Appearance or kept at a conversion) is written at once, with the grave's roster, "
    "name, age, head and body, to the save slot's own \"Virtual Villagers Fun Patcher\\Save <S>\\Data\\Grave "
    "Masks\\Grave Masks - Save <S>.dat\" (header 'VGM1', version 1, game 5, count, slot; 48-byte entries; the "
    "newest 4,096 kept; written through native/shared/sidecar_io.h: a file that is not exactly that is set aside, "
    "never overwritten, and a locked one is written once it opens). So a record slot reused after the death never "
    "changes a grave's mask.",
    "PROOF, newest first: what was kept at the death (that file: the same roster, name, age, head and body); else "
    "the save's Deaths logs (\"...\\Save <S>\\Logs\\Deaths and Disappearances\\Virtual Villagers 5 Deaths Log "
    "<n>.txt\", and the older \"Virtual Villagers Fun Patcher Logs\\Save <S>\\Deaths and Disappearances\" and "
    "\"...\\Deaths\" folders): a \"Death\" record of the same \"Name\", \"Age at death\", \"Head\" and \"Body\" whose "
    "\"Grave:\" is that roster's (\"the Shrine to the Ancestors (...)\" the Heathens', any other grave the "
    "believers', \"no grave\" none) and its \"Mask:\" line -- every such record must name the same mask. Otherwise "
    "the grave is drawn unmasked.",
    "THE DRAW: at the Mausoleum screen's head draw (0x43F910) the head is drawn first as in the stock game; then a "
    "proven mask is drawn with the game's own mask art (the head fetch 0x451DA0 with head 0x1E + the mask answers "
    "the mask sheet the village draws Heathens' masks from, vv5_heathenheads: 8 facings x 5 masks), the portrait's "
    "front facing (5), at the head's place and the head's scale, exactly as the village draws a Heathen's mask.",
]

COMMON_NON_CHANGES = [
    "No executable byte is patched: the companion splices the two sites at run time, only after verifying their "
    "stock bytes, both or none; every register and flag is as the stock instructions leave them.",
    "The graves themselves, the Roster of the Dead, the Heathens' table and its file, the screen's title, rows, "
    "text, epitaph editing and every other draw are the game's own (and the other patches' own). Nothing is written "
    "to a save, a villager record, a grave or a log; no text is shown, so no font is used.",
    "A mask is never invented: a grave whose mask is not proven (dug before this patch with no Deaths log Mask line "
    "for it, or records that disagree) keeps the stock portrait.",
]


def flag_text(name: str, what: str) -> str:
    return (f"Virtual Villagers Fun Patcher: \"{name}\" (New Believers).\n"
            f"While this file is here, \"{DLL_NAME}\" {what}.\n"
            "The patcher adds and removes this file with the patch; nothing reads what it says.\n")


FLAGS = {
    SHRINE_FLAG: flag_text(SHRINE_NAME, "draws each Heathen grave at the Shrine to the Ancestors wearing the mask "
                                        "they wore in life"),
    MAUSOLEUM_FLAG: flag_text(MAUSOLEUM_NAME, "draws each grave in the Mausoleum whose villager wore a mask "
                                              "wearing it"),
}

SHRINE_DESCRIPTION = (
    "On the Shrine to the Ancestors (the Heathens' graves, opened by clicking the mud hut or dropping a villager on "
    "it), each Heathen's portrait wears the mask they wore in life: the blue, orange, red or purple mask, or the "
    "Tribal Chief's. The masks are the game's own art, drawn on the portrait's head exactly as the village draws a "
    "Heathen's mask. **The mask is kept when a Heathen is buried**, so a grave keeps its mask even after a new "
    "villager takes the old one's place in the game. **Graves from before this patch wear a mask only when the "
    "Deaths log names it** (its \"Mask:\" line, from Log Every Death, Disappearance and Unaccounted Villager); a grave "
    "whose mask cannot be proven keeps the normal portrait, never a guessed one. **Needs the Shrine to the "
    "Ancestors**: Heathen Tribe Expansion and Evolution, or Former Villagers Among the Heathens Leave Skeletons. "
    "Masks on the Mausoleum's Graves does the same for the believers' own Mausoleum. **Works the same with every "
    "other patch and in every population mode.** **Not yet seen in a running game** (checked by emulation of the "
    "stock executable). The companion is \"VVFP Grave Masks.dll\"; it writes only its own Grave Masks file (the mask "
    "each grave's villager wore), never a save."
)

MAUSOLEUM_DESCRIPTION = (
    "In the believers' own Mausoleum, each villager who wore a mask is shown wearing it: a former Heathen who kept "
    "their mask (Heathens Keep Their Masks When Converted), a villager whose mask you chose with Change Appearance, "
    "or a Heathen buried there before the Shrine to the Ancestors existed. Untick it and they are shown without it, "
    "as in the normal game. The masks are the game's own art, drawn on the portrait's head exactly as the village "
    "draws a Heathen's mask. **The mask is kept when a villager is buried**, so a grave keeps its mask even after a "
    "new villager takes the old one's place in the game. **Graves from before this patch wear a mask only when the "
    "Deaths log names it** (its \"Mask:\" line, from Log Every Death, Disappearance and Unaccounted Villager); a "
    "grave whose mask cannot be proven keeps the normal portrait, never a guessed one. Villagers who wore no mask "
    "are unchanged. Heathen Masks on the Shrine to the Ancestors does the same for the Heathens' graves. **Works the "
    "same with every other patch and in every population mode.** **Not yet seen in a running game** (checked by "
    "emulation of the stock executable). The companion is \"VVFP Grave Masks.dll\"; it writes only its own Grave "
    "Masks file (the mask each grave's villager wore), never a save."
)

LOGS_NEED = {"id": "vv5_cause_of_death",
             "for": "the masks of graves dug before this patch, read from the Deaths log's \"Mask:\" lines"}


def row(row_id: str, name: str, tag: str, description: str, flag: str, roster_line: str, needs_on: list, dll_sha: str,
        flag_sha: str) -> dict:
    return {
        "id": row_id,
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": "vv5",
        "name": name,
        "description": description,
        "output_tag": tag,
        "dependencies": [],
        "needs_on": needs_on,
        "behavior_changes": [roster_line] + COMMON_BEHAVIOR,
        "explicit_non_changes": COMMON_NON_CHANGES,
        "companion_files": [
            {"source": f"assets/grave_masks/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
            {"source": f"assets/grave_masks/{flag}", "destination": flag, "sha256": flag_sha},
        ],
        "patches": [],
        "runtime_detours": [
            {"va": f"0x{va:X}", "stock_bytes": stock, "written_bytes": written, "routine": what,
             "installed_by": INSTALLED_BY}
            for va, stock, written, what in SITES
        ],
    }


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def main() -> None:
    if "--no-build" not in sys.argv[1:]:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "scripts" / "build_vvfp_grave_masks.ps1")], check=True)
    for flag, text in FLAGS.items():
        (ASSETS / flag).write_bytes(text.encode("ascii"))
    dll_sha = sha(DLL)
    rows = (
        row(SHRINE_ID, SHRINE_NAME, "Shrine Grave Masks", SHRINE_DESCRIPTION, SHRINE_FLAG,
            "With \"VVFP Shrine Grave Masks.txt\" beside it: the Heathens' graves at the Shrine to the Ancestors "
            "(VVFP Heathen Mausoleum.dll's table, shown by the game's own Mausoleum screen) are drawn with their "
            "proven masks.",
            [{"id": "vv5_heathen_tribe_evolution", "or": ["vv5_former_villager_heathens_leave_skeletons"],
              "for": "the Shrine to the Ancestors itself, the Heathens' graves at the mud hut",
              "without": "there is no Shrine to the Ancestors, so this patch has no graves to draw masks on"},
             LOGS_NEED],
            dll_sha, sha(ASSETS / SHRINE_FLAG)),
        row(MAUSOLEUM_ID, MAUSOLEUM_NAME, "Mausoleum Grave Masks", MAUSOLEUM_DESCRIPTION, MAUSOLEUM_FLAG,
            "With \"VVFP Mausoleum Grave Masks.txt\" beside it: the graves in the believers' own Roster of the Dead "
            "0x5481A8 are drawn with their proven masks; without it (the row unticked) they are drawn as in the "
            "stock game.",
            [LOGS_NEED], dll_sha, sha(ASSETS / MAUSOLEUM_FLAG)),
    )
    for r in rows:
        out = ROOT / "data" / f"{r['id']}_feature.json"
        out.write_text(json.dumps(r, indent=2) + "\n", encoding="utf-8", newline="\n")
        print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
