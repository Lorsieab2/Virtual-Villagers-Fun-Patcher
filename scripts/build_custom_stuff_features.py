"""Write data/vv<N>_custom_stuff_feature.json: "Custom Stuff: Your Own Names, Likes and Dislikes", all
five games (the owner, 2026-11-19 and 2026-12-27).

The row ships "VVFP Custom Names.dll" (native/vvfp_custom_names) and "VVFP Custom Likes.dll"
(native/vvfp_custom_likes), started by "VVFP More Companions.dll" from the fourth word of companions
(native/shared/startup_companions_4.h).  The player's lists are made in the patcher's Custom Stuff window
(src/vv_custom_stuff_window.py) and copied into "<game>\\Virtual Villagers Fun Patcher Files\\Custom Stuff\\" after
every build and whenever the window saves (src/vv_custom_stuff.py apply_library).  The owner's rule: custom items are
additions treated exactly like the game's own -- every first name equally likely, custom last names in the pool
wherever "VVFP Last Names.dll" draws, founders included.  On by default (it adds content; with empty lists the game
names villagers exactly as before).

One command after a DLL's source changes: this script builds both (scripts/build_vvfp_custom_names.ps1,
build_vvfp_custom_likes.ps1) and pins them by SHA-256 in all five rows.  --no-build pins what is already built.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DLL_NAME = "VVFP Custom Names.dll"
DLL = ROOT / "assets" / "custom_names" / DLL_NAME
LIKES_NAME = "VVFP Custom Likes.dll"
LIKES_DLL = ROOT / "assets" / "custom_likes" / LIKES_NAME
GAMES = (1, 2, 3, 4, 5)

# vvfp_custom_likes.c SITES: (where a new villager's lists have just been picked, its stock bytes, what is there),
# the calls that build the shown lines, the bound of the game's roll and the push that holds it.
LIKES = {
    1: (0x43C596, "8B44244848 83F804".replace(" ", ""), (0x4492ED, 0x44932F), 46, 0x43C483),
    2: (0x44CB16, "8B842484010000", (0x465687, 0x4656C9), 47, 0x44CA12),
    3: (0x45644D, "E86EE4FFFF", (0x46DB84, 0x46DB9B), 79, 0x455430),
    4: (0x45F1BD, "E83EE1FFFF", (0x43BB25, 0x43BB39, 0x447BD0, 0x447BE7), 81, 0x45D870),
    5: (0x4684AC, "E84FC6FFFF", (0x43E515, 0x43E529, 0x44B0E4, 0x44B0FB), 83, 0x4650B0),
}
SHOWN = {
    0x4492ED: "E82E27FFFF", 0x44932F: "E8BC27FFFF", 0x465687: "E85461FEFF", 0x4656C9: "E8E261FEFF",
    0x46DB84: "E8C777FEFF", 0x46DB9B: "E8306CFEFF", 0x43BB25: "E8461C0200", 0x43BB39: "E8D2160200",
    0x447BD0: "E89B5B0100", 0x447BE7: "E824560100", 0x43E515: "E8966A0200", 0x43E529: "E8E2640200",
    0x44B0E4: "E8C79E0100", 0x44B0FB: "E810990100",
}

# (naming routine, its stock first instruction, the push of the first-name roll's bound, stock bound, bound with
# Fix Vanilla Bugs) -- vvfp_custom_names.c SITES.
NAMING = {
    1: (0x43B950, "81ECC4060000", 0x43C645, 100, 101),
    2: (0x44B710, "81EC24080000", 0x44CCF1, 123, 125),
    3: (0x45C670, "81EC24070000", 0x45C677, 123, 125),
    4: (0x465DA0, "81EC9C090000", 0x465DB5, 183, 185),
    5: (0x46F680, "81EC9C090000", 0x46F695, 183, 185),
}

DESCRIPTION = (
    "Adds your own first names, last names, likes and dislikes to the game's, made in the patcher's **Custom Stuff...** window "
    "(Tools tab). They are additions: the game's own always stay, and every one is treated the same. "
    "**First names:** whenever the game names a new villager, your names for that sex are in the same pool as the "
    "game's own, every name equally likely (with {stock} names of the game's and 20 of yours, each comes up 1 time "
    "in {stock_plus}). **Last names:** your last names join the game's list of 50 wherever Villagers Have Last Names "
    "draws one -- a new village's founders, \"Random last name from the list\", and (New Believers) the Heathens' "
    "family names -- every name equally likely; children then take their parents' last names by your rule as "
    "always. **Likes and dislikes:** each like or dislike the game gives a new villager can be one of yours, every "
    "one, the game's and yours, equally likely, and it shows on the villager's Details screen. For each you may pick "
    "an **Effect** in the window: one of this game's own likes or dislikes, and the villager then acts exactly as with "
    "that one (your \"racing\" with the effect of \"running\"), or Nothing, and it is only shown. A name is one word, at most 10 letters (first names) or 12 (last names), with no numbers-only Roman "
    "numerals and no %; a like or dislike is at most 16 letters with no comma; the window checks every one and says why one is refused. **On by default:** with nothing "
    "of your own the game does exactly as before. **Needs no other patch; only your last names "
    "need Villagers Have Last Names.** **Works the same with every other patch and in every population "
    "mode.** Villagers who are already there keep their names, likes and dislikes. A name is the text the game "
    "saves anyway, so it stays if this patch is later removed; a like or dislike of yours then shows as one of the "
    "game's own, because the save holds only the game's own words (yours are kept in a file beside it, which Start "
    "Over deletes). **Not yet seen in a running game.** The companions are \"" + DLL_NAME + "\" and \""
    + LIKES_NAME + "\"; your lists are copied to the game's \"Virtual Villagers Fun Patcher Files\\Custom "
    "Stuff\" folder, and saves are never written by it."
)


def row(game: int, dll_sha: str, likes_sha: str) -> dict:
    picked, picked_stock, shown, words, words_at = LIKES[game]
    routine, prologue, bound, stock, fixed = NAMING[game]
    return {
        "id": f"vv{game}_custom_stuff",
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": f"vv{game}",
        "name": "Custom Stuff: Your Own Names, Likes and Dislikes",
        "description": DESCRIPTION.format(stock=fixed, stock_plus=fixed + 20),
        "output_tag": "Custom Stuff",
        "dependencies": [],
        "behavior_changes": [
            f"After the naming routine 0x{routine:06X} writes a first name drawn from S of the game's names (S the "
            f"bound pushed at 0x{bound:06X}: {stock}, or {fixed} with Fix Vanilla Bugs, read at run time), the "
            "companion gives one of the player's C names for the villager's sex instead with chance C / (S + C), each "
            "equally likely, so every name is 1 in (S + C). Called by VVFP Last Names.dll's wrapper before it adds a "
            "last name; when the routine still holds its stock first instruction (Last Names not in the game) the "
            "companion detours it itself.",
            "VVFP Last Names.dll adds the player's last names to its list of 50 wherever it draws: a founder's last "
            "name is one of the player's with chance C / (50 + C) (else the family's, as before), \"Random last name "
            "from the list\" and the village rule's fallback draw from all 50 + C, and New Believers' four Heathen "
            "family names are chosen among all 50 + C.",
            "The player's lists: \"Virtual Villagers Fun Patcher Files\\Custom Stuff\\First Names - Male.txt\", "
            "\"First Names - Female.txt\" and \"Last Names.txt\" (UTF-8, one name per line), read once as the game "
            "opens; a name that is not one word, holds '%', a control byte or only Roman-numeral letters, or is longer "
            "than 10 (first) / 12 (last) bytes is skipped; one outside Windows-1252 only when the game draws UTF-8.",
            f"When the game has picked a new villager's likes and dislikes (0x{picked:06X}), each of its picks becomes one "
            f"of the player's C words with chance C / (S + C), each equally likely; S is the bound pushed at "
            f"0x{words_at:06X} ({words}), read at run time. In the villager's list stands the number of one of the "
            "game's own words: the one whose effect the player chose, or, for no effect, one that no code of the game "
            "asks for (green, red, yellow, bananas, sunlight, crab meat, whale meat, papaya, flies). No word twice on "
            "a villager, and never a number already in either list.",
            "The calls that build the shown lines (" + ", ".join(f"0x{va:06X}" for va in shown) + ") go through the "
            "companion: the game's own routine runs, then that word is shown as the player's.",
            "Which villager has which of the player's words is kept in \"Virtual Villagers Fun Patcher\\Save <S>\\"
            "Data\\Custom Likes\\Custom Likes - Save <S>.dat\" (written atomically), with the words themselves, so a "
            "later change of the list changes no villager. Twins share theirs, as they share the game's.",
        ],
        "explicit_non_changes": [
            "No executable byte is patched: the companion's only site, when it needs one, is the naming routine's first "
            "instruction, verified first (with the roll's push); otherwise nothing is installed.",
            "The game's own names, villagers who already have names, sexes, looks and families are unchanged; the save "
            "format is unchanged, and no save holds a like or dislike number the game does not have.",
            "The likes and dislikes of villagers who were already there, and how many a new villager gets, are "
            "unchanged; no random number is taken from the game's own sequence.",
            "A birth's last name still comes from its parents by the Last Names rule; the family number's name stays "
            "the fallback.",
        ],
        "evidence_status": "static exact-build verification of the naming routines, the first-name roll bound and "
                           "the sex field each routine reads; the companion's draw tested on its own exports "
                           "(tests/test_custom_stuff.py), the likes on the stock executables' own routines, emulated "
                           "(tests/test_custom_likes.py); runtime/player confirmation pending",
        "companion_files": [
            {"source": f"assets/custom_names/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
            {"source": f"assets/custom_likes/{LIKES_NAME}", "destination": LIKES_NAME, "sha256": likes_sha},
        ],
        "patches": [],
        "runtime_detours": [
            {"va": f"0x{routine:06X}", "stock_bytes": prologue,
             "routine": "the villager naming routine (only when VVFP Last Names.dll has not detoured it)",
             "installed_by": f"{DLL_NAME}, VvfpStartup (started by VVFP More Companions.dll, fourth word)"},
            {"va": f"0x{picked:06X}", "stock_bytes": picked_stock,
             "routine": "a new villager's likes and dislikes have just been picked",
             "installed_by": f"{LIKES_NAME}, VvfpStartup (started by VVFP More Companions.dll, fourth word)"},
            *({"va": f"0x{va:06X}", "stock_bytes": SHOWN[va],
               "routine": "the call that builds a villager's shown likes or dislikes",
               "installed_by": f"{LIKES_NAME}, VvfpStartup (started by VVFP More Companions.dll, fourth word)"}
              for va in shown),
        ],
    }


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def main() -> None:
    if "--no-build" not in sys.argv[1:]:
        for script in ("build_vvfp_custom_names.ps1", "build_vvfp_custom_likes.ps1"):
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(ROOT / "scripts" / script)], check=True)
    digest, likes_digest = sha(DLL), sha(LIKES_DLL)
    for game in GAMES:
        out = ROOT / "data" / f"vv{game}_custom_stuff_feature.json"
        out.write_text(json.dumps(row(game, digest, likes_digest), indent=2) + "\n", encoding="utf-8", newline="\n")
        print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
