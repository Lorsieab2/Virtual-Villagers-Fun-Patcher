"""Write the "Skin Tones" rows: data/vv1_skin_tones_feature.json .. vv5_... (the owner, 2026-11-06 and
2026-11-26: "implement the skin tone mod in all 5 games!! with inheritance and mixing").

The row ships "VVFP Skin Tones.dll" (native/vvfp_skin_tones), started by VVFP More Companions.dll from the third word
of companions (native/shared/startup_companions_3.h).  The DLL keeps each villager's tone in the save's own Skin
Tones file, hands it down by the games' head rule, and draws each villager from that tone's copy of the head and
body sheets.  Those copies are made at patch time from the player's own pictures (src/vv_skin_tone_art.py,
vv_fun_patcher._write_skin_tone_sheets): the game's art is never shipped.

All five games have the row (A New Home and The Lost Children since their engine draws were spliced).  Off in the
normal defaults and Select All, on in Owner's Defaults (the owner, 2026-11-28).

One command after the DLL's source changes: this script builds it (scripts/build_vvfp_skin_tones.ps1) and pins it by
SHA-256 in the rows.  --no-build pins what is already built.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import vv_skin_tones  # noqa: E402

NAME = "Skin Tones"
DLL_NAME = "VVFP Skin Tones.dll"
DLL = ROOT / "assets" / "skin_tones" / DLL_NAME
SOURCE = ROOT / "native" / "vvfp_skin_tones" / "vvfp_skin_tones.c"
GAMES = (1, 2, 3, 4, 5)
INSTALLED_BY = f"{DLL_NAME}, VvfpStartup (started by VVFP More Companions.dll, third word)"
STOCK = {1: "Virtual Villagers - A New Home.exe", 2: "Virtual Villagers - The Lost Children.exe",
         3: "Virtual Villagers - The Secret City.exe", 4: "Virtual Villagers - The Tree of Life.exe",
         5: "Virtual Villagers - New Believers.exe"}


# The owner's note on the head rule's 1-in-20 "any tone" (2026-11-28: "handwave it as real-life genetics; perhaps the
# parents had an ancestor with different genes. no real life offense/controversy intended (put that message)").
ANCESTOR_NOTE = (
    "Now and then (about 1 baby in 20) a baby's skin tone is quite different from both parents', just as in real "
    "life, where a family may carry genes from an ancestor long ago. This is only for fun and variety; no real-life "
    "offense or controversy is intended.")


def row_id(game: int) -> str:
    return f"vv{game}_skin_tones"


def _stock_bytes(game: int, va: int, count: int) -> str:
    """The stock executable's bytes at a site (research/stock-executables; the DLL checks the same bytes)."""
    import pefile
    pe = pefile.PE(str(ROOT / "research" / "stock-executables" / STOCK[game]), fast_load=True)
    return pe.get_data(va - pe.OPTIONAL_HEADER.ImageBase, count).hex().upper()


def sites(game: int) -> list[tuple[int, int, str]]:
    """(va, bytes replaced, what it is) of each site, read from the DLL's own tables."""
    text = SOURCE.read_text(encoding="utf-8")
    return own_sites(game, text) + parent_sites(game, text) + grave_sites(game, text)


def parent_sites(game: int, text: str) -> list[tuple[int, int, str]]:
    """The Villager Details parents' four draws (The Lost Children, The Secret City)."""
    if game not in (2, 3):
        return []
    body = text[text.index(f"static const st_draws VV{game}_DRAWS = {{"):]
    body = body[:body.index("};")]
    thunk, group = re.search(r"(0x[0-9A-F]+)u, \{ ((?:0x[0-9A-F]+u, ){3}0x[0-9A-F]+u) \}, [01], \{", body).groups()
    what = ("father's body", "father's head", "mother's body", "mother's head")
    return [(int(va[:-1], 16), 5, f"the call of the draw thunk {thunk} of the {w} on Villager Details (drawn in that "
                                  "parent's tone; the sheet is its first argument)")
            for va, w in zip(group.split(", "), what)]


def grave_sites(game: int, text: str) -> list[tuple[int, int, str]]:
    """The memorial list's head and body fetches (The Tree of Life, New Believers)."""
    if game not in (4, 5):
        return []
    body = text[text.index(f"static const st_draws VV{game}_DRAWS = {{"):]
    body = body[:body.index("};")]
    head, fetched = re.search(r"\n    0x[0-9A-F]+u, (0x[0-9A-F]+)u, (0x[0-9A-F]+)u,\n", body).groups()
    return [(int(head, 16), 5, "the call of the head sheet fetcher in the memorial list (the departed villager's "
                               "tone, from their Revive snapshot)"),
            (int(fetched, 16), 5, "the call of the body sheet fetcher in the memorial list")]


def carry_extra_sites(body: str) -> list[tuple[int, int, str]]:
    """The carried-item draw's calls of the world draw for the second and third held babies."""
    second, third = re.search(r"0x[0-9A-F]+u, \{ (0x[0-9A-F]+)u, (0x[0-9A-F]+)u \},\s*$", body).groups()
    return [(int(va, 16), 5, f"the call of the world draw for the {which} held baby in the village's carried-item "
                             "draw: it is drawn from its own tone's copy")
            for va, which in ((second, "second (a twin)"), (third, "third (a triplet)"))]


def own_sites(game: int, text: str) -> list[tuple[int, int, str]]:
    if game in (1, 2):
        body = text[text.index(f"static const st_old_draws VV{game}_OLD = {{"):]
        body = body[:body.index("};")]
        first, second = re.search(r"\{ 0x([0-9A-F]+)u, 0x([0-9A-F]+)u \}, 0x[0-9A-F]+u,", body).groups()
        names = (("0x408AF0", "0x409410"), ("0x408740", "0x4093C0")) if game == 1 else (
            ("0x408CF0", "0x409600"), ("0x408940", "0x4095B0"))
        out = [(int(va, 16), 8, f"the third instruction of the engine's sprite draw {entry} (reached through the "
                                f"thunk {thunk}), which draws every villager's head and body: the sprite is its "
                                "first argument; the routine's first two instructions are left alone"
                                + (" (\"VVFP VV1 Grey Hair.dll\" splices them)" if game == 1 else ""))
               for va, (entry, thunk) in zip((first, second), names)]
        cells = re.search(r"\{ \d+u, \d+u \}, \{ 0x([0-9A-F]+)u, 0x([0-9A-F]+)u \},", body).groups()
        thunks = ("0x4093D0", "0x409420") if game == 1 else ("0x4095C0", "0x409610")
        what = ("the village's carried items", "the Villager Details portrait's held babies and the map's items")
        out += [(int(va, 16), 5, f"the entry of the engine's cell draw 0x{va} (reached through the thunk {thunk}), "
                                 f"which draws {w}: cell 3 of the game's own carrying.png (the held baby) is drawn "
                                 "from the baby's tone's copy")
                for va, thunk, w in zip(cells, thunks, what)]
        return out
    if game == 3:
        entry = int(re.search(r"#define VV3_VILLAGE_DRAW 0x([0-9A-F]+)u", text).group(1), 16)
        thunk = int(re.search(r"#define VV3_DRAW_THUNK 0x([0-9A-F]+)u", text).group(1), 16)
        body = text[text.index("static const st_draws VV3_DRAWS = {"):]
        body = body[:body.index("};")]
        carry, details = re.search(r"0x[0-9A-F]+u, (0x[0-9A-F]+)u, 0x[0-9A-F]+u, 0x[0-9A-F]+u, "
                                   r"\{ ((?:0x[0-9A-F]+u, ){2}0x[0-9A-F]+u), 0u, 0u, 0u \}", body).groups()
        return [(entry, 5, "the entry of the village's draw of a villager's head or body (the sheet is its first "
                           "argument)"),
                (thunk, 7, "the entry of the draw thunk the Villager Details portrait and an island event's figure "
                           "call (the sheet is its first argument)"),
                (int(carry, 16), 5, "the entry of the village's carried-item draw: while it draws a held baby, the "
                                    "sprite manager's carrying sheet is the baby's tone's copy")] + [
                (int(va[:-1], 16), 5, "the call of the draw of the held baby (cell 3 of carrying.png) in the Villager "
                                      f"Details portrait{extra}")
                for va, extra in zip(details.split(", "), ("", " (a twin)", " (a triplet)"))] + carry_extra_sites(body)
    body = text[text.index(f"static const st_draws VV{game}_DRAWS = {{"):]
    body = body[:body.index("};")]
    heads, bodies = re.findall(r"\{ (0x[0-9A-F]+u, 0x[0-9A-F]+u, 0x[0-9A-F]+u) \}", body)
    # The second of each is in the Villager Details big figure (VV5 0x466C40, which draws at 200%), the third in
    # the small one (100%), as the held baby's draws below.
    where = ("the village's draw", "the Villager Details big figure", "the small figure")
    out = []
    for part, group in (("head", heads), ("body", bodies)):
        for place, va in zip(where, group.split(", ")):
            out.append((int(va[:-1], 16), 5, f"the call of the {part} sheet fetcher in {place}"))
    held = re.search(r"0x[0-9A-F]+u, (0x[0-9A-F]+)u, 0x[0-9A-F]+u, 0x[0-9A-F]+u,\s*"
                     r"\{ ((?:0x[0-9A-F]+u, ){5}0x[0-9A-F]+u) \}", body)
    out.append((int(held.group(1), 16), 5, "the entry of the village's carried-item draw: while it draws a held "
                                           "baby, the sprite manager's carrying sheet is the baby's tone's copy"))
    for n, va in enumerate(held.group(2).split(", ")):
        figure = "the Villager Details big figure" if n < 3 else "the small figure"
        extra = ("", " (a twin)", " (a triplet)")[n % 3]
        out.append((int(va[:-1], 16), 5, f"the call of the draw of the held baby (cell 3 of carrying.png) in "
                                         f"{figure}{extra}"))
    return out + carry_extra_sites(body)


def description() -> str:
    tones = ", ".join(vv_skin_tones.tone_name(n) for n in range(1, vv_skin_tones.TONE_COUNT + 1))
    return (
        f"Gives every villager one of eleven skin tones (Default/Base Game, the game's own skin, first; then "
        f"{tones}) and draws them with it in the village, on Villager "
        "Details and in island event pictures. **Babies inherit their tone the way they inherit their heads** (the "
        "owner, 2026-11-28: \"like head inheritance\"): about 19 babies in 20 get a tone between the two parents' "
        "tones (their average, give or take one step on the scale); twins and triplets copy the first baby unless the "
        "Twins and triplets sliders say otherwise (below); with only "
        "one parent known, that parent's tone counts for both. Its Settings window's Random inheritance (off unless "
        "ticked; on at 50 in Owner's Defaults) gives that share of babies any of the eleven tones instead. "
        "Its Twins and triplets sliders (Same tone, Each inherits from the parents, Each random; 0 to 100 each) pick "
        "one way for each birth of twins or triplets, each as often as its slider against the other two: the second "
        "and third babies get the first baby's tone, each get their own tone from the parents like any baby, or each "
        "get any of the eleven tones. Same tone is 100 and the others 0 unless changed, so twins and triplets match; "
        "Owner's Defaults puts all three at 100, an equal chance; all three at 0 is Same tone. The first baby's tone is "
        "never changed by them, and the Births and Conceptions log names the way picked under each twin's or "
        "triplet's skin tone. "
        + ANCESTOR_NOTE + " Founders and arrivals get any tone, and so "
        "does everyone already in a village the first time it is loaded with this patch; its Settings window's "
        "Preferred skin tone gives 4 in 5 of them one tone of your choice instead (no preference unless chosen). The "
        "row's \"?\" shows a woman and a man in each tone, made from your own game's pictures. The tone a baby will have "
        "is decided from the parents named in its record. The tones are made when you patch, from your own game's pictures: ten copies "
        "of each head and body sheet are added to the patched game's Images folder (files named vvfp_skin_...), "
        "which takes a few minutes the first time. The game's own pictures are never changed, hair, eyes, clothes "
        "and masks keep the game's own colors, and patching without this patch leaves the copies out. Each "
        "villager's tone is kept in the save's own Skin Tones file and follows them through deaths, reloads and "
        "renames; Back Up Saves copies it and Start Over clears it. Each villager's Change Appearance window has a Skin "
        "tone list (the eleven tones, Default/Base Game first) and Reset to birth tone; a skin tone change alone costs "
        "nothing. In A New Home with Grey Hair at 55, the grey heads are drawn in the villager's tone too. The parents' "
        "small figures on Villager Details are drawn in each parent's own tone, and the memorial list's figures (The "
        "Tree of Life and New Believers) in the tone the villager had: **a villager who died or disappeared is drawn "
        "in the tone Skin Tones for Everyone gave them, else the one Cause of Death's Revive snapshot keeps**, "
        "otherwise their figure keeps the game's own art. **Revive always brings a villager back in a tone**: the one "
        "they had, else Skin Tones for Everyone's, else their last known tone, else a random one. **Skin Tones for "
        "Everyone** (the Tools tab, or the button in this row's Settings window; the owner: \"everyone gets whatever "
        "skin tone they're set to\") gives a tone to everyone who ever lived in a village (the living, the Heathens, "
        "the dead, the departed and the disappeared), a generation at a time, one by one or one tone or Random for "
        "the whole generation. Change Appearance for All has one Skin tone list for everyone (Leave as is, Random -- each "
        "villager rolled alone --, Reset to birth tone, or any of the eleven tones); a skin tone change alone "
        "costs nothing there either (the owner, 2026-11-28: \"Skin tones and gender should be free\"), and with any "
        "other change the window's full price. Each baby a villager holds is drawn in that baby's own "
        "tone in all five games, in the village and on Villager Details, twins and triplets each in their own: the "
        "tone it will be born with, rolled at the conception (the second and third babies' by the Twins and "
        "triplets sliders) and kept in the save's own Skin Tones Babies file, so nobody changes colour when born (a "
        "baby whose tone is Default/Base Game keeps the game's own art). In New Believers the Heathens get tones too (the owner, 2026-11-28: \"Yes "
        "everyone gets skin tones\"): camp Heathens and Heathen arrivals as founders do (Preferred skin tone "
        "included), **babies of Heathen couples by the same head rule (with Heathen Tribe Expansion and Evolution, "
        "which gives the Heathens children)**, and a Heathen who converts, or a villager who turns Heathen, keeps "
        "their tone; their masks and face paint always keep the game's own art, only the skin around them is "
        "toned. **A Heathen's grave at the mud hut (the Heathens' own graves, Heathen Tribe Expansion and Evolution) "
        "is drawn in their tone when Skin Tones for Everyone or Cause of Death keeps one.** **Needs Write Births and Conceptions Log "
        "to Text File, which tells it each conception and birth with both parents, so a baby inherits from both "
        "(in A New Home, whose villagers keep no parents, it is the only way); ticking Skin Tones ticks it.** "
        "**Start Over clears the village's tones.** **Off by default and in Select All; on "
        "in Owner's Defaults.** **Works "
        "the same with every other patch and in every population mode.** **Not yet seen in a running game** (checked "
        f"by emulation of each game's own draw code). The companion is \"{DLL_NAME}\", started by VVFP More "
        "Companions.dll; nothing is written into a save or a villager record."
    )


def row(game: int, dll_sha: str) -> dict:
    return {
        "id": row_id(game),
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": f"vv{game}",
        "name": NAME,
        "description": description(),
        "output_tag": "Skin Tones",
        # A baby's tone follows both parents only through the conception and birth notices Parentage Export sends
        # (A New Home's records name no parents at all; in the later games a held baby's tone is otherwise chosen
        # from the carrier alone) -- installed by Write Births and Conceptions Log (Codex, PR #900): ticking Skin
        # Tones ticks it, in every game.
        "dependencies": [f"vv{game}_write_parentage_log"],
        "behavior_changes": [
            f"\"{DLL_NAME}\" keeps one tone (1..{vv_skin_tones.TONE_COUNT}, or {vv_skin_tones.TONE_GAMES_OWN}: the "
            "game's own art chosen) and one birth tone for every held villager in \"Virtual Villagers Fun Patcher\\"
            "Save <S>\\Data\\Skin Tones\\Skin Tones - Save <S>.dat\" (the Head Looks' store, magic 'VST2', two bytes "
            "a villager), following each villager by identity.",
            "At each conception it also rolls the second and third babies' tones of that pregnancy with the first (by "
            "the Twins and triplets sliders) and keeps them in \"Virtual Villagers Fun Patcher\\Save <S>\\Data\\Skin "
            "Tones\\Skin Tones Babies - Save <S>.dat\" (magic 'VSB1', the game, the count, then 8 bytes a carrier: "
            "identity, first, second and third tones, twins outcome), written atomically and only by the companion; "
            "a carrier with no entry (a village from before) is rolled the first time its babies are seen. Each held "
            "baby is drawn from its own tone's copy of carrying.png, and at the birth each newborn is given exactly "
            "that tone; the entry is let go when the pregnancy ends.",
            "Whenever the village on screen is known, every held villager with no tone is given one, the oldest "
            "first: with a parent named in the record, the games' head rule on the tone numbers (rand(100) >= 5 and "
            "a parent known: (father + mother) / 2 + rand(3) - 1, kept within 1..10; else any tone), a missing "
            "parent counting as the other; a second or third baby of the same pregnancy is given its tone by the "
            "birth's twins outcome (below); anyone else any "
            "tone. Every roll is the companion's own generator: the game's rand() sequence is not disturbed.",
            "The row's Settings window's Twins and triplets sliders are written beside the companion as \"VVFP Skin "
            "Tones Twins.txt\" (\"<same> <inherit> <random>\", each 0..100 in steps of 5), read at start; a missing or "
            "unreadable file is 100 0 0. Each multiple birth rolls one outcome for all its extra babies, each "
            "outcome's chance its slider over the sum of the three (all three 0: Same tone): Same tone, the first "
            "baby's tone; Each inherits from the parents, the newborn rule on the parents the record names (A New "
            "Home: the carrier's tone), Random inheritance included; Each random, any of the eleven, each as likely. "
            "A birth told at once by Write Births and Conceptions Log (every game, catch-up births included) rolls it "
            "with the first baby; a delivery the companion finds for itself rolls it when the second baby is found. "
            "The Birth record of a second or third baby, and of the first when the delivery was two or three, "
            "says \"Twins and triplets skin tone: <outcome>\" under the child's \"Skin tone:\" line.",
            "The row's Settings window's Preferred skin tone is written beside the companion as \"VVFP Skin "
            "Tones.txt\" (\"0\" no preference, else the tone 1..10), read at start: with a tone, 80 in 100 of the "
            "villagers given a random tone get it and the rest one of the other nine, each as likely; a baby's tone "
            "is always the head rule's. A missing or unreadable file is no preference.",
            "A New Home and The Lost Children: at +7 of each engine sprite draw the villager is named by the draw "
            "routine's own registers (ESI the game object; EDI the record in the Villager Details portrait and a "
            "dialog's figure, EDI the count into the draw order in the village, EBP the map's pointer (VV1) or count "
            "(VV2)), the routine found by the return address (or, from a patch's own hook, the first draw routine's "
            "address above it on the stack); only the game object's villager sheets (and in A New Home \"VVFP VV1 "
            "Grey Hair.dll\"'s grey heads, asked through Vv1GreyHairSheetFor) are changed.",
            "At each site below the sheet about to be drawn from is changed to the villager's tone's copy of it "
            "(\"vvfp_skin_<NN>_<the game's own file name>\" in Images), loaded the first time it is needed and only "
            "when every file of it is there; otherwise the game's own sheet is drawn.",
            "The held baby (all five games): cell 3 of carrying.png, drawn by the village's carried-item draw and "
            "by Villager Details (A New Home and The Lost Children: the engine's two cell draws, the villager named "
            "by the draw routine's registers as above; the map's carried items too), comes from the baby's tone's copy "
            "\"vvfp_skin_<NN>_carrying.png\": the tone rolled at the conception and kept on the carrier, or, when "
            "none is kept while the carrier is pregnant or nursing, chosen the first time the baby is drawn (the head "
            "rule on the carrier's tone; a random tone when the carrier has none) and kept the same way, so the "
            "newborn is given exactly it. Twins and triplets held together are drawn alike (each extra baby's own "
            "tone is given at the birth, by the Twins and triplets sliders). The carrier may be of either sex.",
            "New Believers' Heathens (records of the same villager table, faction byte +0x1CEC) are kept, given "
            "tones, inherited and drawn exactly as believers are: nothing tests the faction, so converting keeps the "
            "tone. Their body and head come from the same fetches as a believer's (0x472683, 0x47233B, before the "
            "Heathen tests at 0x472729 and 0x472880); the mask's own fetch 0x472945 (vv5_heathenheads.png) is never "
            "a site. The memorial list's figures of the Heathens' graves at the mud hut (\"VVFP Heathen "
            "Mausoleum.dll\"'s table, VvfpHeathenMausoleumTable / VvfpHeathenMausoleumCount, read only) are matched "
            "to the departed's Revive snapshots as the roster's graves are.",
            "At patch time the patcher makes those copies from the pictures in the patched game's own Images folder "
            "(src/vv_skin_tone_art.py): each skin pixel takes the tone's hue and its own shading; every pixel "
            "outside the skin is byte for byte the game's. \"vvfp-skin-tones.json\" there records what they were "
            "made from, so patching again does not make them again.",
        ],
        "explicit_non_changes": [
            "No executable byte is patched: the companion splices its sites at run time, only after verifying every "
            "one holds its stock bytes; all are written or none (a different build installs none, and then every "
            "villager is drawn with the game's own art).",
            "No picture of the game is changed or replaced, and none is shipped: only new files are added.",
            "The villager record and the save are never written. Nothing depends on a villager's sex.",
            "Masks, skeletons and every sheet that is not a villager's head or body sheet or carrying.png are never "
            "changed; on carrying.png only the held baby's cell is drawn from the copy.",
        ],
        "evidence_status": "each game's draw routines read statically; the splices emulated on the stock "
                           "executables in tests/test_skin_tone_draws.py and the inheritance in "
                           "tests/test_skin_tones.py; runtime/player confirmation pending",
        "companion_files": [
            {"source": f"assets/skin_tones/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
        ],
        "patches": [],
        "runtime_detours": [
            {"va": f"0x{va:06X}", "stock_bytes": _stock_bytes(game, va, count), "routine": what,
             "installed_by": INSTALLED_BY}
            for va, count, what in sites(game)
        ],
    }


def main() -> None:
    if "--no-build" not in sys.argv[1:]:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "scripts" / "build_vvfp_skin_tones.ps1")], check=True)
    dll_sha = hashlib.sha256(DLL.read_bytes()).hexdigest().upper()
    for game in GAMES:
        out = ROOT / "data" / f"{row_id(game)}_feature.json"
        out.write_text(json.dumps(row(game, dll_sha), indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
                       newline="\n")
        print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
