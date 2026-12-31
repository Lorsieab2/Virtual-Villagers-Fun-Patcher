"""Write New Believers' "Max Divine Energy Continues to Increase" row (the owner, 2026-11-25: "removes the hardcoded
1000 max energy to allow it to increase with population and collectibles") and its "Adjustable Max Divine Energy" row
(the owner, 2026-12-12: "make a patch for adjustable max divine energy with slider. for owner's defaults = 9999").

Both rows ship the one companion "VVFP Divine Energy Cap.dll" (native/vvfp_divine_energy_cap), which writes its sites
at run time, all or none: the first row's four alone (no settings file), or, with the slider's file the patcher writes
beside it for the second row (src/vv_fun_patcher.py _write_max_divine_energy_choice), the stretch's four, and the
first row's two more when both rows are in the build.  tests/test_vv5_divine_energy_cap.py and
tests/test_vv5_max_divine_energy.py prove them by emulation of the stock executable.

One command after the DLL's source changes: this script builds it (scripts/build_vvfp_divine_energy_cap.ps1) and pins
it by SHA-256 in both rows.  --no-build pins what is already built.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROW_ID = "vv5_max_divine_energy_increases"
NAME = "Max Divine Energy Continues to Increase"
DLL_NAME = "VVFP Divine Energy Cap.dll"
DLL = ROOT / "assets" / "divine_energy_cap" / DLL_NAME
OUT = ROOT / "data" / f"{ROW_ID}_feature.json"
ADJUSTABLE_ID = "vv5_adjustable_max_divine_energy"
ADJUSTABLE_NAME = "Adjustable Max Divine Energy"
ADJUSTABLE_OUT = ROOT / "data" / f"{ADJUSTABLE_ID}_feature.json"
CHOICE_FILE = "VVFP Max Divine Energy.txt"
INSTALLED_BY = f"{DLL_NAME}, VvfpStartup (started by VVFP More Companions.dll, third word)"

SITES = (
    (0x4250B4, "81FEE80300007E07BEE8030000", "81FEE8030000EB07BEE8030000",
     "the cap routine 0x425020's \"at most 1,000\" (`cmp esi, 1000 / jle 0x4250C3 / mov esi, 1000`): the jle "
     "becomes a jmp, so the cap is the routine's own formula, never held at 1,000 (still at least 0)"),
    (0x4250D8, "C787607D0100E8030000", "E9XXXXXXXX9090909090",
     "the cap routine's +0x17E11 path (`mov dword ptr [edi+0x17D60], 1000`; the byte is only ever cleared, by the "
     "village reset 0x4246A0 at 0x424807, and is not in the save): the companion stores max(the formula, 1,000) and "
     "goes on at 0x4250E2"),
    (0x44321E, "E85DD10000", "E8XXXXXXXX",
     "the HUD's call of the Divine Energy bar 0x450380 (x 0x269, y 0xC, cap, current, the chosen power's cost; the bar "
     "clamps the cap to 10..1,000 and divides by the clamped cap): above a 1,000 cap the companion passes 1,000, "
     "current x 1,000 / cap and cost x 1,000 / cap (at least 1), then calls 0x450380"),
    (0x4250E2, "8B97647D0100", "E9XXXXXXXX90",
     "the cap routine after its stores of the cap (`mov edx, [edi+0x17D64]`): while The Tribute Statue (puzzle 14) is "
     "not solved (0x43AE80) the companion holds the stored cap at 1,000, as the normal game does, then runs the "
     "displaced load and goes on at 0x4250E8"),
)


# The stretch's own sites (Adjustable Max Divine Energy), and the bar's call it shares with the first row.
ADJUSTABLE_SITES = (
    (0x4250E2, "8B97647D0100", "E9XXXXXXXX90",
     "the cap routine 0x425020 after both of its stores of the cap (+0x17D60: the formula at 0x4250D0, and the "
     "+0x17E11 path's 1,000 at 0x4250D8), before the current Divine Energy is kept at most the cap (`mov edx, "
     "[edi+0x17D64]`): the companion stores cap x the slider / 1,000, rounded half up, at most 9,999, once The Tribute Statue "
     "(puzzle 14) is solved (0x43AE80; before, the normal game's cap), then runs the "
     "displaced load and goes on at 0x4250E8, so the game's own clamp 0x424F80 keeps the Divine Energy at most the "
     "stretched cap"),
    (0x440ED6, "8B88607D0100", "E8XXXXXXXX90",
     "the Tech screen's sparkle chance (`mov ecx, [eax+0x17D60]`: cap / 50 + 10 percent a frame, rand(100) at "
     "0x440EF1): the companion loads the cap the normal game would have (the largest stock cap whose stretch is at "
     "most this one), so the sparkles come as often as in the normal game"),
    (0x440F20, "8B88607D0100", "E8XXXXXXXX90",
     "the Tech screen's sparkle length (`mov ecx, [eax+0x17D60]`: rand(cap / 80) + 3, passed to the effect "
     "spawner 0x41D460): the cap the normal game would have, as above"),
    (0x44321E, "E85DD10000", "E8XXXXXXXX",
     "the HUD's call of the Divine Energy bar 0x450380 (x 0x269, y 0xC, cap, current, the chosen power's cost): the "
     "companion passes the cap the normal game would have (so the frame grows with the village as in the normal game, "
     "full width at 1,000) and the current Divine Energy and the chosen power's cost in the same share of it (at least "
     "1 while a power is chosen), then calls 0x450380"),
)


def adjustable_description() -> str:
    return (
        "Lets you choose the most Divine Energy your village can hold, from 1,000 (the normal game) to 9,999, on the "
        "Difficulty Sliders page. **Until the Tribute Statue is fully finished (all three stages), the cap is exactly the "
        "normal game's, whatever the slider says.** Once it is finished, every step of the cap grows in proportion: in "
        "the normal game it is 5 for each "
        "believer and each baby they carry, plus 10; +50 and +50 more for the Tribute Statue's first two stages; +100 "
        "once The Tribute Statue is solved; +50 and +50 more for Spirituality 2 and 3; +3 for each piece of the first "
        "collectible set (+90 once all 24 are owned), at most 1,000. With the slider at 2,000 each of those counts "
        "twice (10 for each believer) and a full village reaches 2,000; at 9,999, 9,999. Heathens count once they are "
        "converted, as in the normal game. **The God Powers keep their normal costs**, so a higher cap lets you save "
        "up more and reach the costly powers sooner; Blessings Day, Recharge God Powers and every other fill go up to "
        "the new cap. The Divine Energy bar at the top of the screen shows the energy as a share of the cap, and the "
        "numbers beside it have room for four digits. **With \"Max Divine Energy Continues to Increase\" ticked too, "
        "the cap keeps growing past the slider's number, up to 9,999.** **At 1,000 nothing changes.** **A save made "
        "with a higher cap still loads without the patch: the game then brings the cap and the Divine Energy back down "
        "to 1,000.** **Works the same with every other patch and in every population mode.** **Not yet seen in a "
        f"running game** (checked by emulation of the stock executable). The companion is \"{DLL_NAME}\" with "
        f"\"{CHOICE_FILE}\" beside it (the slider's number); it never writes a save or a file."
    )


def adjustable_row(dll_sha: str) -> dict:
    return {
        "id": ADJUSTABLE_ID,
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": "vv5",
        "name": ADJUSTABLE_NAME,
        "description": adjustable_description(),
        "output_tag": "Max Divine Energy",
        "dependencies": [],
        "behavior_changes": [
            "Every update of the village (0x4425A3) the cap routine 0x425020 computes and stores the cap (+0x17D60) as "
            "in the normal game: 5 x (0x4713F0 + 2: the living believers and the babies they carry), +50 / +50 for the "
            "Tribute Statue's stages (0x4271C0), +100 once puzzle 14 is solved (0x43AE80), +50 / +50 for Spirituality "
            "(tech 5, 0x423600) 2 and 3, the first collectible set (0x413F50, ids from 0x68): 3 per piece, 90 with all "
            "24; at most 1,000 (0x4250B4), at least 0; 1,000 exactly on the never-set +0x17E11 path (0x4250D8). At "
            "0x4250E2 the companion then stores cap x M / 1,000, rounded half up, at most 9,999 (M the slider, 1,000 "
            "to 9,999, read once at start from \"" + CHOICE_FILE + "\": \"max_energy=M\"), so each step counts M / "
            "1,000 times its normal amount and the normal game's final 1,000 is exactly M; the game's own clamp "
            "0x424F80 then keeps the Divine Energy (+0x17D64) at most that cap. The routine recomputes the cap from "
            "the village every update, so nothing compounds.",
            "Until The Tribute Statue (puzzle 14) is solved, asked with the game's own test 0x43AE80 at every update, the "
            "companion stores the cap the normal game would (the sum, at most 1,000) and none of this applies.",
            "With \"Max Divine Energy Continues to Increase\" in the same build (\"keep_growing=1\" in the file) the "
            "companion also writes that row's two cap-routine sites (0x4250B4: the \"at most 1,000\" skipped; 0x4250D8: "
            "max(the formula, 1,000)), so the stretched cap keeps growing past M, up to 9,999.",
            "Every reader of the cap reads the stretched one: the adder's and subtractor's clamp (0x424F80 / "
            "0x424FD0), Blessings Day's fill (0x414B58), Recharge God Powers' fill, the HUD's number (\"%i\", "
            "0x4423CA; at most four digits) and the Tech screen's lit God Power icons and descriptions (cap at least "
            "the power's cost, 0x440E71 / 0x441107 / 0x44147E / 0x441569), which stay true because a power is usable "
            "once the Divine Energy reaches its cost (0x422E60).",
            "Two readers that only draw get the cap the normal game would have (the largest stock cap whose stretch is "
            "at most this one; exact below 9,999): the HUD's Divine Energy bar (0x44321E; the frame grows as in the "
            "normal game, the fill and the chosen power's glow in the same share; above 1,000, with the other row too, "
            "the first row's fit) and the Tech screen's sparkles (0x440ED6 / 0x440F20: cap / 50 + 10 percent a frame, "
            "rand(cap / 80) + 3), which would otherwise fire every frame.",
        ],
        "explicit_non_changes": [
            "No executable byte is patched: the companion writes its sites at run time, all or none (four, or six with "
            "the other row), only after verifying their stock bytes; at 1,000 without the other row it writes none.",
            "The God Powers' costs (0x498840: 10 to 800) and effects, the Divine Energy income and every term of the "
            "cap's formula are the game's own.",
            "The cap and Divine Energy are whole 32-bit numbers in the save (offsets 0x17D70 / 0x17D74); nothing is "
            "written but the cap the game itself stores; the companion only reads its one file at start.",
        ],
        "evidence_status": ("emulated on the stock executable: tests/test_vv5_max_divine_energy.py (the cap routine "
                            "at 1,000, 2,000, 5,000 and 9,999 for every step, with and without the other row, the bar, the "
                            "sparkles, all-or-none); runtime/player confirmation pending"),
        "companion_files": [
            {"source": f"assets/divine_energy_cap/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
        ],
        "patches": [],
        "runtime_detours": [
            {"va": f"0x{va:X}", "stock_bytes": stock, "written_bytes": written, "routine": what,
             "installed_by": INSTALLED_BY}
            for va, stock, written, what in ADJUSTABLE_SITES
        ],
    }


def description() -> str:
    return (
        "Removes the hardcoded 1,000 maximum Divine Energy, so the cap keeps growing with the number of believers "
        "and collectibles. The cap is worked out as in the normal game: 5 for each believer and each baby they "
        "carry, plus 10; +50 and +50 more for the Tribute Statue's first two stages; +100 once The Tribute Statue "
        "is solved; +50 and +50 more for Spirituality 2 and 3; +3 for each piece of the first collectible set (+90 "
        "once all 24 are owned). The normal game stops it at 1,000 (120 believers with every bonus); with this "
        "patch it goes on once the Tribute Statue is fully finished (all three stages): 1,150 with 150 believers and every bonus, 1,680 with 256 (\"256 Villagers "
        "(Experimental)\"). The Divine "
        "Energy bar at the top of the screen shows the energy as a share of the cap, so a full bar is still full "
        "and fits its frame. **The cap still falls when believers die or leave, as in the normal game, and the "
        "Divine Energy never goes above the cap.** **Until the statue is finished, and below 1,000, nothing "
        "changes.** **A save made with a cap above "
        "1,000 still loads without the patch: the game then brings the cap and the Divine Energy back down to "
        "1,000.** **Works the same with every other patch and in every population mode.** **Not yet seen in a "
        f"running game** (checked by emulation of the stock executable). The companion is \"{DLL_NAME}\"; it never "
        "writes a save or a file."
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
        "output_tag": "Divine Energy Cap",
        "dependencies": [],
        "behavior_changes": [
            "The cap routine 0x425020 (every update of the village, 0x4425A3) computes 5 x (0x4713F0 + 2: the living "
            "believers and the babies they carry), +50 at the Tribute Statue's stage 1 (0x4271C0), +50 more at stage 2, "
            "+100 once puzzle 14 is solved (0x43AE80), +50 at Spirituality (tech 5, 0x423600) 2, +50 more at 3, and "
            "the first collectible set (0x413F50, ids from 0x68): 3 per piece, 90 with all 24; the stock "
            "\"at most 1,000\" (0x4250B4..0x4250C1) is skipped, so the cap (+0x17D60) is that sum, at least 0: 1,150 "
            "with 150 believers and every bonus, 1,680 with 256 (256 Villagers); 1,000 is reached at 120.",
            "Until The Tribute Statue (puzzle 14) is solved, asked with the game's own test 0x43AE80 at every update, the "
            "companion holds the stored cap at the normal game's 1,000 (0x4250E2).",
            "The +0x17E11 path (0x4250D8) stores max(the sum, 1,000) instead of exactly 1,000. The byte is never set by "
            "the game (its only write is the clear at 0x424807 in the village reset 0x4246A0, run on every new village "
            "and every load; it lies past the saved part of the manager, +8..+0x17D80), so in play the path is not "
            "taken; with the patch it can never bring the cap back down to 1,000.",
            "The HUD's Divine Energy bar (0x450380, called only at 0x44321E) clamps the cap to 10..1,000 for its frame "
            "(cap x 372 / 1,000 pixels) but divides the fill by the clamped cap; with a cap above 1,000 the companion "
            "gives it a cap of 1,000, the Divine Energy x 1,000 / cap (the Divine Energy kept 0..cap first) and the "
            "chosen power's cost x 1,000 / cap (at least 1 while a power is chosen), so a full village fills the "
            "whole 372-pixel frame and nothing is drawn past it.",
        ],
        "explicit_non_changes": [
            "No executable byte is patched: the companion writes its four sites at run time, all or none, only after "
            "verifying their stock bytes.",
            "The cap's formula and every bonus, the Divine Energy income, the powers' costs and unlocks (cap at least "
            "10..800, 0x440E71 / 0x441107 / 0x44147E / 0x441569), the power buttons (0x422E60), Blessings Day's "
            "fill to the cap (0x414B58), the adder and subtractor (0x424F80 / 0x424FD0, kept 0..cap) and the HUD's "
            "numbers (\"%i\", 0x442398 / 0x4423CA) are the game's own; they read the whole 32-bit numbers.",
            "With a cap of 1,000 or less the bar's call passes its arguments unchanged.",
            "The cap and Divine Energy are whole 32-bit numbers in the save (offsets 0x17D70 / 0x17D74); nothing is "
            "written but the cap the game itself stores; no file.",
        ],
        "companion_files": [
            {"source": f"assets/divine_energy_cap/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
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
                        str(ROOT / "scripts" / "build_vvfp_divine_energy_cap.ps1")], check=True)
    OUT.write_text(json.dumps(row(sha(DLL)), indent=2) + "\n", encoding="utf-8", newline="\n")
    print("wrote", OUT.relative_to(ROOT))
    ADJUSTABLE_OUT.write_text(json.dumps(adjustable_row(sha(DLL)), indent=2) + "\n", encoding="utf-8", newline="\n")
    print("wrote", ADJUSTABLE_OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
