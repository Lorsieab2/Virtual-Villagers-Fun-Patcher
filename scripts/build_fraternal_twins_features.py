"""Generate data/vv1_fraternal_twins_feature.json .. data/vv5_fraternal_twins_feature.json.

The owner (2026-12-30): "can you build an optional Fraternal Twins/Triplets patch that makes them possible? 50% chance
for twins/triplet births to be fraternal instead of identical. for all 5 games, default on in owner's defaults only".

One row, "Fraternal Twins and Triplets", in each game: off by default, on in Owner's Defaults.  Companion only: "VVFP
Fraternal Twins.dll" (native/vvfp_fraternal_twins), started by VVFP More Companions.dll from the fourth word (bit 3),
writes its one site at run time after checking its stock bytes.  The site is read from the DLL's source, which holds the
one table of them.  The DLL is pinned by SHA-256, so re-run this after every rebuild (it rebuilds first unless
--no-build).
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "Fraternal Twins and Triplets"
DLL_NAME = "VVFP Fraternal Twins.dll"
DLL = ROOT / "assets" / "fraternal_twins" / DLL_NAME
SOURCE = ROOT / "native" / "vvfp_fraternal_twins" / "vvfp_fraternal_twins.c"
INSTALLED_BY = f"{DLL_NAME}, VvfpStartup (started by VVFP More Companions.dll, fourth word)"
FIELDS = ("site", "length", "stock", "rand", "inner_at", "inner", "outer_at", "twin", "triplet", "sex", "boy", "head",
          "body", "parents", "likes", "dislikes", "places", "like_bound", "dislike_bound", "roll_likes",
          "roll_dislikes", "body_bound")
COPY = {1: 0x43C840, 2: 0x44CEC0, 3: 0x4566E0, 4: 0x45D9B0, 5: 0x4687F0}


def row_id(game: int) -> str:
    return f"vv{game}_fraternal_twins"


def tables() -> dict[int, dict]:
    """The companion's own table (GAMES in its source), by game."""
    body = SOURCE.read_text(encoding="utf-8").split("static const ft_game GAMES[6] = {", 1)[1].split("\n};", 1)[0]
    out = {}
    for game, entry in enumerate(re.findall(r"\{ (0x[^{}]*\{[^{}]*\}[^{}]*) \}", body), 1):
        stock = re.search(r"\{([^{}]*)\}", entry)
        values = [v.strip() for v in entry.replace(stock.group(0), "0").split(",")]
        row = {k: int(v.rstrip("u"), 0) for k, v in zip(FIELDS, values, strict=True)}
        row["stock"] = bytes(int(v, 16) for v in stock.group(1).split(","))
        assert len(row["stock"]) == row["length"]
        out[game] = row
    assert sorted(out) == [1, 2, 3, 4, 5]
    return out


LOOKS = {
    1: "any looks of its sex, as every baby in this game (with \"Genetics\" on, a head from its parents)",
    2: "its own head from its parents and any body, as the first baby gets them",
}
KEPT = {
    1: "The Golden Child, and any baby of the Golden Child's own family, keep the Golden Child's look.",
    2: "The copy The Silver Mirror makes stays exact.",
    3: "The copies the Crystal of Reflections and the amber vial make stay exact.",
}


def description(game: int) -> str:
    return (
        "In the original game twins and triplets are always identical. With this patch, **half of the twin and triplet "
        "births are fraternal**: a fraternal baby has its own sex (boy or girl, an even chance), "
        f"{LOOKS.get(game, LOOKS[2])}, and its own likes and dislikes. Twins: 50% identical, 50% fraternal. Triplets: "
        "50% all identical, 25% two identical and one different, 25% all three different. How often twins and triplets "
        "are born is not changed. "
        + (KEPT[game] + " " if game in KEPT else "")
        + "Skin tones follow the \"Twins and triplets\" sliders of \"Skin Tones\". **Off by default; on in Owner's "
        "Defaults.** **Needs no other patch; works in every population mode.** Only babies born from now on; nobody "
        f"already in the village changes. The companion is \"{DLL_NAME}\"; it never writes a file."
    )


def row(game: int, dll_sha: str) -> dict:
    t = tables()[game]
    head = ("the head is any of its sex's (or, with \"VVFP VV1 Genetics.dll\", the parents' rule)" if game == 1 else
            "the head is the parents' average, one lower or one higher, or on 5 births in 100 any head")
    return {
        "id": row_id(game),
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": f"vv{game}",
        "name": NAME,
        "description": description(game),
        "output_tag": "Fraternal Twins",
        "dependencies": [],
        "behavior_changes": [
            f"The routine that copies the first baby into a second or third one (0x{COPY[game]:X}), when the delivery "
            f"calls it (returning to 0x{t['twin']:X} or 0x{t['triplet']:X}): the second baby is its own on rand(100) < 50. "
            "Then the third, which the game copies from the second, is on rand(100) its own (below 50), the second's "
            "copy (below 75) or the first's double; when the second is identical, so is the third.",
            f"A baby of its own is given, before it is named: sex, an even chance; {head}; "
            "any body the game's own creator gives; likes and dislikes rolled as for a first baby (a Custom Stuff word "
            "may take a place). All with the game's own rand.",
        ],
        "explicit_non_changes": [
            "No executable byte is patched: the companion writes its one site at run time, only after verifying its "
            "stock bytes.",
            "No villager is created or removed, and the number and chance of twins and triplets stay the game's. Every "
            "delivery is covered: during play, in the catch-up when a village is loaded, after a time skip, and "
            "pregnancies an island event gave."
            + (" The Heathen camp's own babies (Heathen Tribe Expansion and Evolution) are made one by one and never were "
               "identical." if game == 5 else ""),
            "Copies that are not births (a Custom Island Event's copy of a villager"
            + {2: ", The Silver Mirror's", 3: ", the Crystal of Reflections' and the amber vial's"}.get(game, "")
            + ") stay exact.",
            "The baby's parents, family, age and skills stay the game's copy; its name is chosen afterwards by the "
            "game's own code, so it fits its sex. Villagers born before the patch are never touched.",
        ],
        "companion_files": [
            {"source": f"assets/fraternal_twins/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
        ],
        "patches": [],
        "runtime_detours": [{
            "va": f"0x{t['site']:X}", "stock_bytes": t["stock"].hex().upper(),
            "routine": f"the copy routine 0x{COPY[game]:X} (twins and triplets), after everything is copied and before "
                       "the baby is named: `jmp` the companion, which runs the same instructions and goes back",
            "installed_by": INSTALLED_BY,
        }],
    }


def main() -> None:
    if "--no-build" not in sys.argv[1:]:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "scripts" / "build_vvfp_fraternal_twins.ps1")], check=True)
    digest = hashlib.sha256(DLL.read_bytes()).hexdigest().upper()
    for game in range(1, 6):
        out = ROOT / "data" / f"{row_id(game)}_feature.json"
        out.write_text(json.dumps(row(game, digest), indent=2) + "\n", encoding="utf-8", newline="\n")
        print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
