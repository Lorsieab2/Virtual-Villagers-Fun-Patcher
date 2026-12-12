"""Write New Believers' "Recharge God Powers" row (the owner, 2026-12-07: "please add an upgrade for 1,000 tech points
to recharge God Powers in the tech screen menu", then "or make it 2,000"; on by default: the owner's own request).

The companion "VVFP Recharge God Powers.dll" (native/vvfp_recharge_god_powers) splices the Tech screen's constructor
and click handler at run time.  tests/test_vv5_recharge_god_powers.py proves it by emulation of the stock executable.

One command after the DLL's source changes: this script builds it (scripts/build_vvfp_recharge_god_powers.ps1) and
pins it by SHA-256.  --no-build pins what is already built.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROW_ID = "vv5_recharge_god_powers"
NAME = "Recharge God Powers"
DLL_NAME = "VVFP Recharge God Powers.dll"
DLL = ROOT / "assets" / "recharge_god_powers" / DLL_NAME
OUT = ROOT / "data" / f"{ROW_ID}_feature.json"
INSTALLED_BY = f"{DLL_NAME}, VvfpStartup (started by VVFP More Companions.dll, third word)"
PRICE = 2000

SITES = (
    (0x440738, "6A14E89DB40300",
     "the Tech screen constructor 0x4405F0's allocation of its Back button (`push 0x14 / call 0x47BBDC`): the "
     "companion first makes and attaches a \"Recharge God Powers\" button as the Back button is made (operator new "
     "0x47BBDC, picture 0x44FA20(0x65: ultra_wide_button.png, the island-event answer button) of the image manager "
     "0x44FBB0, constructor 0x401BD0 at x 562, y 674, label 0x4015D0 in the colors 0x4CD2A0..0x4CD2A8, attach "
     "0x40C680), then does the stock allocation and returns to 0x44073F"),
    (0x441608, "83FE0C0F87D6000000",
     "the Tech screen click handler 0x4415F0's id test (`cmp esi, 0xC / ja 0x4416E7`): the Recharge God Powers "
     "button's id "
     "0x5247 buys the recharge and returns through 0x4416E7; every other id goes on exactly as stock (0..12 to "
     "0x441611, the rest to 0x4416E7)"),
)


def description() -> str:
    return (
        "Adds a \"Recharge God Powers\" button to the Tech screen, under the God Powers panel on the right. It "
        "costs 2,000 tech points and fills Divine Energy (your God Powers) right up to its maximum: 1,000 in the "
        "normal game, or the higher maximum \"Max Divine Energy Continues to Increase\" gives. Clicking it asks "
        "first, in a Windows box (\"Buy Recharge God Powers for 2,000 tech points?\", OK or Cancel); the game waits "
        "while the box is open, and Cancel changes nothing. You can buy it again and again, whenever you have the "
        "tech points and Divine Energy is not already full. When Divine Energy is already full, or you have too "
        "few tech points, a Windows box says why and nothing is taken. **Costs 0 tech points when \"Story / Cheat "
        "Upgrades\" is on and \"Story / Cheat Upgrades cost Tech Points\" is off** (the same rule that makes the "
        "Origins upgrades free). The button is the game's own (the wide stone of its island-event answer buttons) "
        "with its whole label on one line in the game's own font. **Each purchase is logged** as a \"Village "
        "changed\" record in the Births and Conceptions log (Divine Energy and tech points before and after, and "
        "what it cost, free or not) **when \"Parentage Export\" is on and has the village-wide record**; without it "
        "the purchase works the same and is not logged. **Needs no other patch; works in every population mode.** "
        "Seen working in a running game: the button, the boxes, a 2,000-point purchase, Cancel, and a free one with "
        "Story / Cheat Upgrades; the log record is checked by emulation of the stock executable. The companion is "
        "\"VVFP Recharge God Powers.dll\"; it never writes a save or a file."
    )


def row(dll_sha: str) -> dict:
    return {
        "id": ROW_ID,
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": "vv5",
        "name": NAME,
        "description": description(),
        "output_tag": "Recharge God Powers",
        "dependencies": [],
        "behavior_changes": [
            "The Tech screen (vtable 0x49A20C, constructor 0x4405F0) gets one more button of the game's own, id "
            "0x5247, made as its Back button is but with the picture of the island-event answer buttons (image 0x65 "
            "ultra_wide_button.png, three 401 x 42 frames) at x 562, y 674 (centered under the right-hand panel, "
            "x 515..1010, above the bottom bar), labeled \"Recharge God Powers\" on one line (227 px in the game's "
            "ldwBurweed27; translated through VVFP Translations.dll).",
            f"Clicking it, with the village manager (the word 0x4DACE0; the getter 0x425950 is never called) "
            f"there: the click sound 0x62 (0x44C440 on 0x51F440); then Windows boxes owned by the game's window "
            f"(modal: the game's loop waits and its window takes no input until a box is closed), never the "
            f"message line 0x520F68. Divine Energy (+0x17D64) at or above its cap (+0x17D60) -> a box says it is "
            f"full, nothing is charged; tech points (0x51D5F8) under the price -> a box says so, nothing is "
            f"charged; else an OK/Cancel box asks to buy for the price. Cancel: nothing changes. OK: the game's own "
            f"adder 0x424F80(cap - energy) fills it (kept 0..cap by the game), and only when it then reads the cap "
            f"is the price taken through the game's own 0x4237B0(-price) (as the stock purchase 0x44169F does; "
            f"never below 0) and the purchase sound 0x60 plays.",
            f"The price is {PRICE:,} tech points, or 0 while \"VVFP Story Upgrades.dll\" (loaded by the Origins "
            "companion) answers VvfpStoryActive(5) = 1: Story / Cheat Upgrades in and its \"cost Tech Points\" row "
            "off, the answer the Origins companion shows and charges 0 by. The Story DLL is only looked for "
            "(GetModuleHandleA), never loaded by this companion.",
            "Each purchase calls WriteVillageWideRecord(5, 24, ...) of VVFP Parentage Export.dll when that export "
            "is there: a \"Village changed\" record with \"Divine Energy: a -> b\", \"Tech points: x -> y\", "
            "\"Cost: 2,000 tech points\" (or \"Cost: 0 tech points (free with Story / Cheat Upgrades)\") and "
            "\"Changed by: Recharge God Powers\".",
        ],
        "explicit_non_changes": [
            "No executable byte is patched: the companion splices the two sites at run time, all or none, only "
            "after verifying their stock bytes.",
            "The six technologies, their prices, their \"?\" buttons, the Back button and every other id of the "
            "click handler are the game's own; the Origins Upgrades button (0x440A24, 0x4415F0) and Village "
            "Solidarity's counter (0x4407B7, 0x44121C, 0x49A218) are other sites and go on working beside it.",
            "The Divine Energy cap, its growth and every other Divine Energy gain are the game's own (and the other "
            "patches' own); the game's rand 0x403660 is never drawn.",
            "Nothing is written to a save, a villager record or a file by this companion; the log record, when "
            "there is one, is written by the Parentage Export at the next save.",
        ],
        "companion_files": [
            {"source": f"assets/recharge_god_powers/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
        ],
        "patches": [],
        "runtime_detours": [
            {"va": f"0x{va:X}", "stock_bytes": stock, "written_bytes": "E9XXXXXXXX" + "90" * (len(stock) // 2 - 5),
             "routine": what, "installed_by": INSTALLED_BY}
            for va, stock, what in SITES
        ],
    }


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def main() -> None:
    if "--no-build" not in sys.argv[1:]:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "scripts" / "build_vvfp_recharge_god_powers.ps1")], check=True)
    OUT.write_text(json.dumps(row(sha(DLL)), indent=2) + "\n", encoding="utf-8", newline="\n")
    print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
