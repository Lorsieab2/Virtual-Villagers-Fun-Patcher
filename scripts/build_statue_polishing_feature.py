"""Write New Believers' "Polish the Tribute Statue" row (the owner, 2026-12-07: "once the tribute statue is finished
people with building skill can polish the statue for practice"; on by default: the owner's own request).

The companion "VVFP Statue Polishing.dll" (native/vvfp_statue_polishing) splices the job dispatcher's Building pick
at run time.  tests/test_vv5_statue_polishing.py proves it by emulation of the stock executable.

One command after the DLL's source changes: this script builds it (scripts/build_vvfp_statue_polishing.ps1) and pins
it by SHA-256.  --no-build pins what is already built.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROW_ID = "vv5_polish_finished_statue"
NAME = "Polish the Tribute Statue"
DLL_NAME = "VVFP Statue Polishing.dll"
DLL = ROOT / "assets" / "statue_polishing" / DLL_NAME
OUT = ROOT / "data" / f"{ROW_ID}_feature.json"
INSTALLED_BY = f"{DLL_NAME}, VvfpStartup (started by VVFP More Companions.dll, third word)"

SITES = (
    (0x46CAE2, "57E8786BF9FF",
     "the job dispatcher 0x46C540's Building case, before its pick (`push edi / call 0x403660`, the game's "
     "rand(count) over the option list at [esp+0x58]): the companion may put option 13, \"Polishing the statue\", at "
     "the end of the list (edi + 1), then does the stock rand call and returns to 0x46CAE8"),
    (0x46CAF2, "83F80B0F87FC020000",
     "the Building case's option test (`cmp eax, 0xB / ja 0x46CDF7`, eax the picked option - 1): 12 (option 13) "
     "starts behaviour 0x9D with its parameter byte 0 through the dispatcher's own 0x46CB18; every other value goes "
     "on exactly as stock (0..11 to the jump table 0x46CE2C at 0x46CAFB, the rest to 0x46CDF7)"),
)


def description() -> str:
    return (
        "Once the Tribute Statue is finished, villagers practicing Building may go and polish it (\"Polishing the "
        "statue\") on their own, as one more choice beside the huts and projects they can build. In the normal game "
        "only a villager you drop on the finished statue polishes it. Polishing is the game's own: the walk, the "
        "wiping and the game's own Building practice, with the same likes and dislikes as any Building practice; a "
        "villager who dislikes Rocks chooses it far less often, as with any disliked job. It only adds a choice: it "
        "never forces anyone to polish, takes no job and reserves nothing. **Only once the statue is finished, and "
        "only for villagers old enough to practice Building** (no children). **With \"Heathen Tribe Expansion and "
        "Evolution\" on, Heathens who practice Building visit the finished statue too** (look-only, shown as "
        "\"Practicing Building\"). **Needs no other patch; works the same with every other patch and in every "
        "population mode.** **Not yet seen in a running game** (checked by emulation of the stock executable). The "
        "companion is \"VVFP Statue Polishing.dll\"; it never writes a save or a file."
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
        "output_tag": "Statue Polishing",
        "dependencies": [],
        "behavior_changes": [
            "The job dispatcher 0x46C540's Building case (0x46C791) builds its option list at [esp+0x58] (edi the "
            "count) and picks one uniformly with the game's rand(count) (0x46CAE2). Before that pick, a believer "
            "(record [esi+0x1B88], faction byte +0x1CEC 0) of 280 age units or more gets option 13 at the end of the "
            "list (fewer than 15 there) once the statue is finished (0x43AE80(14) on 0x51E008, as the statue's drop "
            "handler asks at 0x4796D9). A villager who dislikes Rocks (0x0F, 0x464F90 on +0x1F68: the statue's own "
            "build option's dislike, 0x46CBDB) keeps it only on a draw of 0..99 at most 15 -- the list's own rule for "
            "a disliked option -- of the companion's own xorshift; the game's rand 0x403660 is drawn exactly as "
            "often as before.",
            "Option 13 picked: behaviour 0x9D (\"Polishing the statue\", the script 0x455020: walks to area 0x36, "
            "poses 0x474BF0, \"Wiping\" 0x4753C0 and the game's own Building practice step 0x474780(4) -> the skill "
            "check 0x46B270 with its likes and dislikes) with its parameter byte 0, set by the dispatcher's own "
            "0x46CB18 (0x465580), as options 6 and 12 set theirs (0x46CBC2, 0x46CC80).",
        ],
        "explicit_non_changes": [
            "No executable byte is patched: the companion splices the two sites at run time, all or none, only "
            "after verifying their stock bytes.",
            "The options 1..12, their tests, their dislike rolls and their order are the game's own; VVFP Fix Huts' "
            "filter at 0x46CADA runs before and sees the stock list (an empty list there still means no Building "
            "option, so no polishing either).",
            "No job (+0x1C54) is set and no reservation is taken or blocked: the player's drop on the statue (job "
            "0x1A, 0x4796F0), its tip and the statue's other cases are the game's own.",
            "Heathens never reach the believers' dispatcher; their look-only polishing is VVFP Heathen Life.dll's "
            "(with Heathen Tribe Expansion and Evolution), which asks VvfpStatuePolishingInstalled.",
            "Nothing is written to a save, a villager record or a file; no text is shown.",
        ],
        "companion_files": [
            {"source": f"assets/statue_polishing/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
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
                        str(ROOT / "scripts" / "build_vvfp_statue_polishing.ps1")], check=True)
    OUT.write_text(json.dumps(row(sha(DLL)), indent=2) + "\n", encoding="utf-8", newline="\n")
    print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
