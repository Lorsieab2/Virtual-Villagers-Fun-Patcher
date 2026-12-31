"""Write New Believers' "Heathen Tribe Expansion and Evolution" row (v1.35.101) and its flag file.

The owner (2026-11-25 and 2026-11-26; docs/heathen-tribe-expansion-decisions.md, which overrides the design in
docs/heathen-tribe-expansion-design.md): one row, id vv5_heathen_tribe_evolution, off in Default Patches and Select
All, ON in Owner's Defaults.  It folds three earlier rows into one:

  * "Heathen Tribe Ages, Dies and Has Children"                            (vv5_heathen_tribe_ages)
  * "All Heathens Leave Skeletons"                                         (vv5_all_heathens_leave_skeletons)
  * "Heathens can be selected in Island Events/Heathen-Exclusive Events"   (vv5_heathens_in_island_events)

A saved selection naming any of them ticks this row (src/vv_fun_patcher.py FOLDED_FUN_PATCH_IDS); the companions
still honour the old flag files, and a re-patch removes them (RETIRED_PATCHER_FILES).

It ships three companions, each pinned by SHA-256, and one flag file:

  * "VVFP Heathen Aging.dll"     (W-A, native/vvfp_heathen_aging)     tribe life and population;
  * "VVFP Heathen Life.dll"      (W-B, native/vvfp_heathen_life)      sickness, Heathen doctors, show actions, skills;
  * "VVFP Heathen Mausoleum.dll" (W-C, native/vvfp_heathen_mausoleum) the Shrine to the Ancestors;
  * "VVFP Heathen Tribe Evolution.txt" (native/shared/heathen_evo.h HE_FLAG_ROW), the flag every one of them reads.

The row's Settings window (src/vv_fun_patcher_gui.py) holds the two sliders, the show-action percent, "keep every
new Heathen blue", and (the owner, 2026-11-28) the tribe size, the room kept for believers and how often the tribe
changes; the patcher writes them beside the companions at each patch ("VVFP Heathen Tribe Births.txt",
"VVFP Heathen Arrivals.txt", "VVFP Heathen Options.txt": src/vv_fun_patcher.py _write_heathen_evolution_choices).

"Former Villagers Among the Heathens Leave Skeletons" stays its own row and ships the Mausoleum too (decision 14):
scripts/build_heathen_aging_features.py imports MAUSOLEUM_DLL and MAUSOLEUM_SITES from here.

    python scripts/build_heathen_tribe_evolution_feature.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

ROW_ID = "vv5_heathen_tribe_evolution"
ROW_NAME = "Heathen Tribe Expansion and Evolution"
ROW_TAG = "Heathen Tribe Evolution"
FLAG = "VVFP Heathen Tribe Evolution.txt"
FLAG_SOURCE = ROOT / "assets" / "heathen_aging" / FLAG

AGING_DLL = "VVFP Heathen Aging.dll"
LIFE_DLL = "VVFP Heathen Life.dll"
MAUSOLEUM_DLL = "VVFP Heathen Mausoleum.dll"
DLL_SOURCES = {
    AGING_DLL: ROOT / "assets" / "heathen_aging" / AGING_DLL,
    LIFE_DLL: ROOT / "assets" / "heathen_life" / LIFE_DLL,
    MAUSOLEUM_DLL: ROOT / "assets" / "heathen_mausoleum" / MAUSOLEUM_DLL,
}
FOLDED_IDS = ("vv5_heathen_tribe_ages", "vv5_all_heathens_leave_skeletons", "vv5_heathens_in_island_events")


def _installed(dll: str) -> str:
    return f"{dll}, VvfpStartup (started by VVFP More Companions.dll, third word)"


# "VVFP Heathen Life.dll" (vvfp_heathen_life.c VvfpStartup): (VA, stock bytes, branch opcode, what it is).
LIFE_SITES = (
    (0x46F0BA, "389AEC1C0000740D", "E9",
     "the believers' next-action picker 0x46F070's faction test `cmp byte [edx+0x1CEC], bl; je`: an ordinary "
     "Heathen with nothing to do takes, on the row's show-action percent of the picks, a show action built from the "
     "game's own step adders with no skill-check or payoff step (a harvest once its puzzle is solved, carried to "
     "the encampment; a facility visit; a show meal; devotion at the mud hut; a child's nursery play while someone "
     "teaches there), a sick one the sick look; everything else the stock Heathen AI 0x46E9E0"),
    (0x466434, "E817D3FAFF", "E8",
     "the carry setter 0x466420's pick-up listener call (0x413750, whose collectibles listener takes the nearest "
     "item of that kind off the map): skipped for a Heathen child's pretend find, which only shows the sprite; every "
     "other carry asks the listeners as in the stock game"),
    (0x466464, "E857D3FAFF", "E8",
     "the carry setter's release listener call (0x4137C0, run by every stop 0x473440 through 0x466420(-1); with "
     "Collectibles Stay Collected it credits the item anywhere): skipped for a Heathen child's pretend find, so no "
     "stop -- sickness, the player picking the child up, an event -- turns it into a real mushroom or collectible"),
    (0x443D1A, "83BEFC1C00000C752A", "E9",
     "the drop handler 0x443BF0's Heathen Doctor test (`cmp dword [esi+0x1CFC], 0Ch; jne 0x443D4D`): the Doctor as "
     "stock; an ordinary Heathen who is sick and blue goes to the believers' own drop cure 0x443DB6 (the owner, "
     "2026-12-04: believers cure a sick Heathen before speaking to them, on a manual drop only), so the next drop "
     "talks; everyone else the mask test 0x443D4D as before -- once The Last Heathen (25) is solved, an orange or "
     "red Heathen is cured or talked to (0x443D65) as a blue one (its mask still worn)"),
    (0x46E32C, "8A81ED1C000084C07510", "E9",
     "the Heathens' meeting 0x46E2E0's mask test (`mov al, [ecx+0x1CED]; test al, al; jne`): as stock (orange "
     "chases, red scares) until The Last Heathen (25) is solved; then (the owner, 2026-12-07: red and orange "
     "Heathens behave like blue ones once The Last Heathen is complete) every mask is read as blue: no chase or "
     "scare. The mask itself is never changed"),
    (0x46EA31, "3899ED1C00007409", "E9",
     "the rain's shelter test (`cmp [ecx+0x1CED], bl; je`: blue shelters, orange only in weather 5): as stock until "
     "The Last Heathen (25) is solved; then an orange Heathen shelters as a blue one"),
    (0x468C3C, "389E481C0000751D", "E9",
     "the drag-a-healer cure 0x468C10's sickness test: the patient's faction is noted as the cure begins (only "
     "when the Village Statistics row's detour is not already there; with it, nothing of ours is written here)"),
    (0x468D4D, "830568D3510001", "E9",
     "the drag-a-healer cure's People Cured +1 (0x51D368): skipped for a patient who was a Heathen as the cure "
     "began (only when the Village Statistics row's detour is not already there)"),
)


# "VVFP Heathen Aging.dll" with this row's flag only (vvfp_heathen_aging.c walk_stub; the owner, 2026-11-26: an elder
# Heathen's "speed must not be impacted at elderly age").
WALK_SITES = (
    (0x4659C5, "8D8E8C1B0000E8C09D0000", "E9",
     "the walk set-up 0x465980's elder test (`lea ecx, [esi+0x1B8C]; call 0x46F790`, the slow pace 0x28 for an "
     "elder at 0x465A06): a Heathen skips it and walks at the pace of anyone who is not an elder; a believer elder "
     "still slows"),
)


# "VVFP Heathen Aging.dll" with this row's flag, in the same all-or-none set when both still hold the game's bytes
# (vvfp_heathen_aging.c nurse_stub and rascal_stub; the owner, 2026-11-27/28).
LOOK_SITES = (
    (0x46EAB8, "8B8E881B000039994C1C00007407", "E9",
     "the Heathen AI 0x46E9E0's carrier test (`mov ecx, [esi+0x1B88]; cmp [ecx+0x1C4C], ebx; je`): a Heathen carrying "
     "a baby this companion conceived (never a puzzle Heathen) holds the baby and is given the believers' mothers' "
     "routine 0x46A1D0 (\"Taking care of her baby\", washing, changing, showing baby the island) until the birth; "
     "any other carrier the stock carry"),
    (0x4430C6, "3898ED1C00007415", "E9",
     "the Details panel's Heathen child title (`cmp byte [eax+0x1CED], bl; je`): an orange OR red Heathen child is "
     "titled \"Rascal\" (string 0xD2), every other one \"Child\""),
)


def _call(va: int, target: int) -> str:
    return "E8" + ((target - (va + 5)) & 0xFFFFFFFF).to_bytes(4, "little").hex().upper()


# "VVFP Heathen Mausoleum.dll" (vvfp_heathen_mausoleum.c VvfpStartup, 17 sites).
MAUSOLEUM_SITES = (
    (0x473FA9, "E8C20CFFFF", "E8",
     "the burial's Roster of the Dead write (op 0x1D, 0x473F50): a Heathen's grave (the faction at death) goes to the "
     "Shrine to the Ancestors' own table, written by the game's own writer 0x464C70; a believer's to the Roster of "
     "the Dead as before"),
    (0x45B650, "6A14E80980FAFF83C4046A006A64B9BD0600005183C07D508BCEE8318F0100", "E9",
     "the burial script 0x45B5D0's carry walk: a Heathen's body is carried to the mud hut, a believer's to the "
     "mausoleum door; the game's rand(20) drawn as in the stock script"),
    (0x46E9E0, "83EC2053568BF1", "E9",
     "the Heathen AI's entry: an able adult Heathen (no puzzle role, not sick or expecting) starts the game's own "
     "\"Burying the dead\" on a Heathen's body nobody is burying, half the times it is asked"),
    (0x46F146, "E8F5170000", "E8",
     "the believers' burial chooser's body finder: a Heathen's body only when no Heathen can bury it or it has lain "
     "120 units -- still carried to the mud hut"),
    (0x43F4F1, "B9A8815400", "E8", "the Mausoleum screen's roster count read: the table the screen shows"),
    (0x43F735, "B9A8815400", "E8", "the Mausoleum screen's row draw read: the table the screen shows"),
    (0x43FDC0, "B9A8815400", "E8", "the Mausoleum screen's click read: the table the screen shows"),
    (0x43FED6, "B9A8815400", "E8", "the Mausoleum screen's hover read: the table the screen shows"),
    (0x43CE24, _call(0x43CE24, 0x43CC00), "E8",
     "the mausoleum's own opener: the believers' Roster of the Dead, then 0x43CC00"),
    (0x423E2B, "E880370500", "E8",
     "after the lcmap load: hotspot 0x0B registered (area-handler table 0x77DC80) and stamped on the mud hut's cells"),
    (0x4246E1, "E8CA2E0500", "E8", "after the other lcmap load: the same"),
    (0x424569, "E832060400", "E8",
     "the save's roster copy (0x4244F0): once the slot save is written, the Shrine's table is published to the slot's "
     "file, so the file always matches the save"),
    (0x424733, "E898040400", "E8", "the new village's roster clear (0x4246A0): the Shrine's table is cleared too"),
    (0x425849, "E8A2F60300", "E8", "the load's roster read (0x425640): the slot's Shrine file is read"),
    (0x43F1DF, "E8ACEBFCFF", "E8",
     "the Mausoleum screen's title widget: \"Shrine to the Ancestors\" while it shows the Heathens' graves"),
    (0x46B116, "B9A8815400E8709DFFFF", "E8",
     "the everyday \"Honoring the dead\" chooser's grave count: the believers' graves and the Shrine's"),
    (0x414DB0, "B9A8815400E8D6000500", "E8", "the Day of Honor's \"two graves or more\": the same count"),
)
MAUSOLEUM_CHANGES = [
    "\"VVFP Heathen Mausoleum.dll\" (the Shrine to the Ancestors): a Heathen's grave -- decided by the faction at "
    "death: a camp Heathen, an arrival, a puzzle Heathen or a former villager who died a Heathen -- goes to a table of "
    "its own laid out as the game's Roster of the Dead (500 graves), written by the game's own writer, so its "
    "epitaph, cause and job are the game's.  A believer's grave, a converted former villager's included, goes to "
    "the Roster of the Dead as before.  A full table: no grave, the body gone, the Death record says so.",
    "Heathens bury Heathens (decision 11): an able adult Heathen starts the game's own \"Burying the dead\" on a "
    "Heathen's body and carries it to the mud hut; believers bury it (once The Buried Mausoleum is solved) only when "
    "no Heathen can or it has lain 120 units, still to the mud hut.",
    "The mud hut (hotspot 0x0B, registered and stamped after each map load) opens the game's own Mausoleum screen on "
    "the Shrine's table with a click or a villager dropped on it, once it holds a grave; the title says \"Shrine to "
    "the Ancestors\" (translatable), the art is the game's own.  Holding a villager over it shows \"<name> sees a "
    "heartfelt memorial shrine.\" (Fix Vanilla Bugs' hovel hover line).",
    "The table is kept per save slot in \"Virtual Villagers Fun Patcher\\Save <S>\\Data\\Heathen Mausoleum\\Heathen "
    "Mausoleum - Save <S>.dat\" ('VHM1'), written only when the game saves the slot and read when it loads it; a new "
    "village clears it; Start Over forgets it (VVFP Save Reset.dll).",
    "Day of Honor, the everyday Honoring the dead, the Remembrance Ceremony and Story / Cheat Upgrades' \"graves\" "
    "condition count the Shrine's graves too; the Village Statistics never do.  The Deaths log names the grave "
    "\"the Shrine to the Ancestors (...)\", or \"no grave (the Shrine to the Ancestors was full)\".",
]

AGING_SITES_NOTE = "two sites of \"VVFP Heathen Aging.dll\" (scripts/build_heathen_aging_features.py SITES)"


def description() -> str:
    not_seen = "**Not yet seen in a running game** (checked by emulation of the stock executable)."
    return (
        "New Believers. The Heathen camp lives and grows as a tribe of its own. **A growing camp makes The Last "
        "Heathen harder to reach, or impossible: that puzzle is solved only when no Heathen is left, and with births "
        "and new arrivals the camp may never empty.** Its Settings... button holds the two sliders and the options. "
        "AGING: every Heathen ages as believers do and can die of old age by the believers' rule -- the camp's "
        "Heathens, villagers who left your tribe and the puzzle Heathens once their puzzle is solved. **Heathens age "
        "at the same rate as your believers:** the same game clock, game speed, \"Age and Nursing Timer Speed\" "
        "slider and Time Warp. "
        "PUZZLE HEATHENS: **until their puzzle is solved, the Heathen Doctor, the Heathen Chief, the three Masters "
        "and the Heathen Mommy stay exactly as the game makes them:** they never age, die, fall sick, pair, retire "
        "or are taken by an island event, and if anything changes their age, health, skills, mask or pregnancy "
        "(the Mommy always carries her one infant) the game's own values are put back. **One lost anyway is replaced "
        "at once by one of the same sex**, made by the game's own set-up, so every puzzle can still be solved and "
        "stays as in the game (an Arrived record \"Replaced a puzzle Heathen before the puzzle was solved\"). "
        "Repair Saves & Logs' \"Fix the Heathen puzzles\" brings back one an older save lost (the save folder backed "
        "up first; ticked for you while \"Repair Saves & Logs fixes the Heathen puzzles\" is ticked in Settings, "
        "as Owner's Defaults does). "
        "COUPLES AND BABIES: two adult Heathens who are not kin (never parent and child, full or half siblings) pair "
        "for life, until one dies or joins your tribe; a couple can be of either sex. A Heathen couple of a woman "
        "and a man EMBRACE as believers do -- one walks to the other, who waits for them, and they go into the Love "
        "Shack once it is built (before that they embrace where they stand) -- and the baby is conceived then. A "
        "Heathen whose title says Parent may also embrace any Heathen of the other sex who is not their kin. **Babies "
        "come whether or not the tribe's size is limited in Settings**, apart from your villagers' own population "
        "rules (with no limit, the room kept for believers still always stays free). **The tribe has 1 or 2 "
        "babies every 4 to 8 hours of village time** (10 age units an hour; at 1x of \"0.1-10x Heathen Tribe Births\", "
        "2x half as long): a timer waits 4-8 hours, then 1 or 2 couples conceive, then it waits again. With no "
        "couple who may, the baby waits until there is one; while the village is starving the timer waits too. The "
        "timer is kept with the save, and the time the game catches up when you come back counts in full. "
        "Twins and triplets come as for believers: only with Medicine at level 3 (5.25% twins, 1.75% "
        "triplets). The mother carries and nurses the baby as believers do (taking care of it, washing, changing, "
        "showing it the island) until it is two and joins the camp as a child; Heathen children grow up and can "
        "have children of their own. Births go on after The Last Heathen while a Heathen woman and a Heathen man are "
        "alive. A couple of one sex has babies only through island events. "
        "NEW ARRIVALS (\"0-10x New Heathen Arrivals\", 0 = none): **with a tribe size set, a group of 3 to 5 new "
        "Heathens arrives every 6 to 8 hours of village time** at 1x (2x half as long) -- about half of them a couple "
        "with their children aged 2-12 -- as far as the tribe size lets in, none when it is full; the timer is kept "
        "with the save and time away counts in full. Without a tribe size, one group about every 48 hours. Before The "
        "Last Heathen they come only while a Heathen is alive. **\"Stop new Heathens arriving after The Last "
        "Heathen\" (Settings, ticked unless Owner's Defaults): no arrivals after that puzzle; births go on.** "
        "Unticked, they keep coming after it, to an empty camp too. "
        "TRIBE SIZE (Settings): \"Limit the Heathen tribe's size\" unticked (the default: no limit) or ticked with "
        "a tribe size of 10 up to what the game can hold (100 in Owner's Defaults): babies on the way count, growth "
        "waits at the size, and nobody is ever removed. While it is on, \"How often the tribe changes\" "
        "(0.1-10x) scales both waits (2x half as long), and while the camp has fewer children than a tenth of its "
        "size (at least 2) arrivals are families with children. \"Room kept for believers\" (20 unless changed, at least 10) is always left free for your "
        "own villagers' babies and arrivals. "
        "MASKS: newcomers and Heathen babies are mostly blue-masked: 85% blue, 10% orange, 5% red (all blue with the "
        "option), never more than 10 orange or 10 red Heathens (the camp's own may be more), and among the children "
        "at most 1 or 2 orange and 1 or 2 red, each of them a \"Rascal\"; a village that already has more keeps them, "
        "new children are blue until it is under. A Heathen of the camp (not a puzzle Heathen) who masters a skill "
        "(100) wears the purple mask -- the first master of each of the six skills, one each, the next one when they "
        "die or leave (needs \"Heathens Keep Their Masks When Converted\" and the Origins icons); they show the "
        "game's \"Master\" titles, and only the puzzle Heathens keep their own titles. **The purple Devotion master "
        "has a title of their own (with Story / Cheat Upgrades): with the Guardians of Isola Rewrite the first one "
        "ever is the \"Esteemed Isolan Devotee\" and anyone who later takes that place an \"Isolan Master Devotee\"; "
        "without it the first one ever is the \"Esteemed Heathen Devotee\" and anyone later a \"Heathen Master "
        "Devotee\".** The title is taken off when they convert or lose the "
        "mastery. "
        "A NEW CHIEF AND MASTERS: when the Heathen Chief or a Heathen Master dies after their puzzle is solved, the "
        "eldest adult Heathen takes the role -- for show (the role's skills, mask and title) until The Last Heathen "
        "is solved, the real role after it; a regrown camp of six adults gets a Chief and Masters again. **Once The Last "
        "Heathen and The Heathen Chief are both solved, the Earthquake God Power works on every Heathen, a later Chief "
        "or Master too.** When the "
        "Heathen Doctor or the Heathen Mommy dies after their puzzle is solved, a new Heathen of either sex takes "
        "the place before The Last Heathen: a Heathen Master Doctor in the purple mask, or a Heathen Master Parent "
        "in the blue mask who arrives with an infant. Every later holder can be of either sex, ages, has babies and "
        "can die of any cause. **Their titles (with Story / Cheat Upgrades): \"Heathen Tribal Chief\", \"Heathen "
        "Master Scientist\", \"Heathen Master Builder\", \"Heathen Master Farmer\", \"Heathen Master Doctor\" and "
        "\"Heathen Master Parent\"; \"Isolan\" in place of \"Heathen\" with the Guardians of Isola Rewrite.** A show "
        "Chief who joins your tribe becomes a real Retired Chief. "
        "CHILDREN GROW UP: when one of the camp's own children reaches 14, a new child takes their place at once, in "
        "the same camp role and mask -- the Rascal, the camp's orange-masked child, is replaced by a new Rascal -- "
        "and the grown one stays as an adult (an Arrived record \"Replaced a Heathen child who grew up\"). Babies of "
        "Heathen couples, arrivals' children and children who left your tribe are the tribe's growth and are not "
        "replaced. After The Last Heathen this happens only while New Heathen Arrivals is above 0 and \"Stop new "
        "Heathens arriving after The Last Heathen\" is unticked. "
        "ELDERS RETIRE: at the game's elder age (55, later with Medicine) a Heathen with a camp role, or a Master "
        "once the puzzle is solved, retires to the encampment and the eldest younger adult Heathen takes the role. "
        "**The Heathen Chief never retires, nor a puzzle Heathen before the puzzle is solved.** With nobody younger the "
        "elder keeps the role until someone grows up or arrives. A retired Heathen does leisure like a retired believer "
        "but no jobs, and tells stories at the camp: one to three Heathens there, children first, walk up beside "
        "the elder and listen (\"Telling a story to <name>\", \"Listening to a story\"). THE TRIBE GATHERS: about "
        "every 6 to 12 hours of village time the Chief (the Chief for show, or one in the Chief's role once the "
        "Chief's puzzle is solved; never the puzzle Chief before that) calls the Heathens at the camp together "
        "(\"Gathering the tribe\") for a dance, a story told by the eldest retired Heathen (or the Chief) or a "
        "meal, with two to six of them around the Chief (\"Dancing with <Chief>\", \"Eating with <Chief>\"); a "
        "Heathen who dislikes dancing is never asked to dance, and nothing is eaten from your food store. Each "
        "gathering and each elder's story is logged in the Births and Conceptions log (\"Tribe gathering\": who "
        "led, the kind, who joined; \"Story told\": the teller and the listeners). FAMILIES: an adult Heathen "
        "sometimes calls their partner and their children (2 years old until grown) together at the camp (\"Time "
        "with the family\"), and on 1 job in 4 one of their own children at the camp goes along, watches "
        "(\"Learning from <parent>\") and slowly learns that skill; both are logged (\"Family time\", \"Learned "
        "from a parent\"). MOURNING: when a Heathen dies, their partner, grown children and parents each mourn "
        "them once at the Shrine to the Ancestors over the next game day (\"Mourning <name>\"; logged as "
        "\"Mourned\"). RESTING PLACES: each Heathen family has its own place at the camp, where any adult Heathen now "
        "and then relaxes, alone or with family who join them (\"Resting at their family's place\"). Elder "
        "Heathens keep their walking pace; elder "
        "believers still slow down as in the game. "
        "SICKNESS AND HEATHEN DOCTORS: Heathens fall sick by the believers' rule; ordinary Heathens with Healing "
        "skill heal them (never the puzzle's Heathen Doctor), walking to the spot just below the patient or, when "
        "that spot cannot be reached, to the nearest spot beside the patient that can; with nobody able they get "
        "well on their own (about 1 time in 240 a unit). A sick Heathen rests at the camp, or at the hospital once the Pain Totem is solved. "
        "CURE BEFORE TALK: drop a villager on a sick blue-masked Heathen and they cure them first, as a sick "
        "villager is cured; the next drop talks to them. Only by your drop: your healers never go to a Heathen on "
        "their own. DEATHS AND FOOD: an ordinary Heathen falls sick, starves and dies of disease or starvation like "
        "a villager; the camp has as much food as your village (Heathens never eat from your food store: when your "
        "villagers starve, so do they). Their replacements come only once there is food again. **The Chief, the "
        "Masters (real or for show) and every puzzle Heathen die only of old age:** they never starve, the puzzle "
        "Heathens never catch the new sickness, and a protected Heathen who is sick never drops below 21 health. "
        "Before their puzzle is solved the puzzle Heathens never die at all. Every puzzle stays as in the game. "
        "Heathen cures never count in People Cured. "
        "THE TRIBE GROWS BACK: the puzzle Heathen Mommy pairs and has children like any Heathen once her puzzle is solved; "
        "a tribe of only the Chief and the Masters can grow again through arrivals and children. "
        "TIME OUT OF CAMP: each Heathen spends about 75% of their time at the camp and 25% out (Quiet 15%, Lively "
        "35% in Settings...), even after every totem is down and every puzzle is solved, and may stay a long time "
        "at a place. Out of camp they really do your villagers' own jobs with the same animations, sounds and "
        "effects (splashes, sparkles and the like, as loud as a villager's at the same spot) -- for looks only: "
        "nothing is gained, taken or used up. They harvest noni, crops at the farm plots or fish, swim in the lake, dive and swim at "
        "the waterfall, soak in the hot springs (the pools) and join a pool party there when four other Heathens "
        "are in them, honor at the Believer Idol, do research at the research table, the science lab and the lab "
        "chalkboard (never touching the proof), study medicine by the hospital (once the Pain Totem is solved), do "
        "your villagers' exercise laps, examine the built huts, fix up the mud hut and repair a totem still standing "
        "(never building, never tearing a totem down), enjoy the stream, the clouds, dancing and bathing, visit "
        "the Love Shack and the Clothing Hut (no clothes), tell a story to a Heathen child, embrace another Heathen "
        "(see below) and chat, joke or argue with another Heathen -- only ever with Heathens, never your "
        "believers (nobody's Faith changes). Once a totem is down its Heathens' old actions go on at about a "
        "quarter of their old rate (health chanting by the hospital, bathing, devouring noni without taking any, "
        "guarding a totem, the lab or the noni), believers there or not. Each place is used only once "
        "your villagers have restored it (the same puzzle: the Fence for noni, the Hydroponic Farm for crops, The "
        "Lake for fishing and swimming, the Knowing Totem for the lab, the Rainbow Totem for the hot springs, a "
        "carved Idol, a built hut) and never where a believer is. Never the food bin or the granary (Heathens eat "
        "at the camp) and never your Mausoleum (they use the Shrine to the Ancestors). At the camp: a meal (about "
        "half of them shared with one or two Heathens, \"Eating with <name>\"; it can give the eater a point of "
        "health, as a villager's meal, but never takes any food), devotion at the mud hut, practice and chats. A Heathen of any mask color can do any of it. HIGHEST SKILL FIRST: out "
        "of camp a Heathen usually chooses the job of their highest skill (Farming: the harvests; Research: the "
        "research table, the lab and its chalkboard; Devotion: the Idol and the mud hut; Healing: studying medicine; "
        "Building: the huts, the mud hut, the totems and exercise; Parenting: the Love Shack, a story to a Heathen "
        "child and, about 1 time in 5, an embrace with a Heathen of the other sex aged 18 to 49 whom Heathen Aging's "
        "own conception rule allows -- an embrace never adds a baby: only the tribe's birth timer does, and it "
        "then prefers a pair that is embracing; adults never go to the nursery), a tie going the way the game breaks a villager's (the earlier skill in "
        "Farming, Parenting, Healing, Research, Building, Devotion), never forced (about 1 time in 7 something else). "
        "EVEN JOBS: apart from the Chief and the Masters, the tribe's adults lean toward a roughly equal share of "
        "every job whose place is restored; a job with too few Heathens is more likely, one with too many less "
        "likely, and the highest skill still counts. "
        "Heathens do only what believers of their age do: children play in the nursery while someone teaches there "
        "and bring a mushroom or a collectible home to the encampment (only its picture: nothing is picked up or "
        "counted), and the Love Shack only at the couples' ages. A Heathen's Details text is the believers' own for "
        "the same action (\"Researching\" at the lab, \"Harvesting noni\", \"Honoring\" at the statue), and "
        "names the other Heathen in a two-person action (\"Chatting with Kalani\", \"Telling a joke to Mele\"); "
        "only the walk back to the camp, a look at the love shack, a look at the unfinished statue and practice at "
        "the camp (\"Practicing Farming\") have words of their own. Each stays as long as a believer's would. They "
        "use a place even while believers are there, never taking or blocking a believer's "
        "spot; only a few go to one place at once; orange "
        "masks still chase and red masks still scare. None of it changes anything of your believers'. "
        "SKILLS grow by practice as believers' do, with the same practice actions at the same places, Devotion included, the village's Learning tech raising their odds as it does a believer's (no trophies); an untrained "
        "Heathen chooses a skill (the one the fewest Heathens are training), practises it until it is mastered, "
        "then the next; a Heathen keeps them on joining your tribe. "
        "WHILE CATCHING UP (time away and Time Warp) Heathens practice too, like believers: each adult Heathen who "
        "is not sick, expecting, retired or a puzzle Heathen gets the believers' 4 job turns for each age unit "
        "caught up, each a practice of their job or the skill they are training by the believers' own odds "
        "(more rest for one who dislikes work, never with under 20 health); nothing of your village is touched. "
        "THE SHRINE TO THE ANCESTORS: every Heathen who dies leaves a skeleton. Heathens carry their own dead to the "
        "mud hut and bury them there; believers do it, still to the mud hut, when no Heathen can (once The Buried "
        "Mausoleum is solved). Click the mud hut, or drop a villager on it, to see the Shrine to the Ancestors: the "
        "game's own Mausoleum screen with the Heathens' graves. A villager who left your tribe and died a Heathen "
        "goes there; one who rejoined your tribe goes to your Mausoleum. Heathen graves already in your Mausoleum "
        "stay there. "
        "ADD HEATHENS (Repair Saves & Logs): when the tribe is 20 or more below its size, Repair Saves & Logs offers "
        "(never by itself) to add 5 to 10 Heathens; they arrive at the camp as new arrivals when that village is next "
        "played (after The Last Heathen, only while \"Stop new Heathens arriving after The Last Heathen\" is "
        "unticked). Nothing in the save is changed. "
        "Day of Honor, the Remembrance Ceremony and Honoring the dead count the Shrine's graves. "
        "ISLAND EVENTS: Heathens can be chosen for island events, the new ones and the game's own, and the "
        "Heathen-Exclusive Events can happen. A sick Heathen is never chosen; the puzzles' Heathens can be in a new "
        "event but nothing in it really happens to them (\"(no effect)\"); in the game's own events a Heathen's Faith "
        "never changes; outcomes for the whole tribe happen to the Heathens' village when only Heathens are in an "
        "event (\"(no effect)\"). "
        "LOGS: each Heathen's conception, birth, couple, arrival, new role, retirement, purple master's mask taken "
        "or given up, death and grave goes in the logs, marked "
        "as a Heathen. **Heathens never count in the Village Statistics.** Heathens always leave the room kept for "
        "believers free. "
        "This row replaces \"Heathen Tribe Ages, Dies and Has Children\", \"All Heathens Leave Skeletons\" and "
        "\"Heathens can be selected in Island Events/Heathen-Exclusive Events\": a saved selection with any of them "
        "ticks this row. \"Former Villagers Keep Aging Among the Heathens\" and \"Former Villagers Among the Heathens "
        "Leave Skeletons\" stay separate (with this row on they change nothing more). Off by default and in Select "
        "All; Owner's Defaults ticks it, with new arrivals at 1x. **Needs Story / Cheat Upgrades for the island "
        "events and the show Chief's and Masters' titles; the Heathen-Exclusive Events also need the Isola Grand "
        "Event Collection.** " + not_seen + " The companions are \"VVFP Heathen Aging.dll\", \"VVFP Heathen "
        "Life.dll\" and \"VVFP Heathen Mausoleum.dll\"; they keep their own small files per save and never write a "
        "save."
    )


EVOLUTION_CHANGES = [
    "\"VVFP Heathen Aging.dll\" with \"VVFP Heathen Tribe Evolution.txt\" (which stands for the folded rows' three "
    "flags; the old flags are still read): every Heathen ages and can die of old age by the believers' rule (a "
    "puzzle Heathen only once its puzzle is solved), and every Heathen leaves a body for the burial.",
    "Puzzle Heathens (the owner, 2026-12-05: \"puzzle heathens are immune to everything and behave as vanilla until "
    "their puzzles have been solved\"; native/vvfp_heathen_aging/puzzle_guard.inc): a Heathen in role 12-17 whose "
    "puzzle (1, 16, 13, 9, 5, 17) is unsolved is never aged (ages() 0: no age credit, no life tick unit, no Heathen "
    "Life unit, no old age, no retirement), never paired or made a parent, never taken by an island event "
    "(VvfpHeathenAgingEventGone 0, VvfpHeathenAgingEventPregnancy 0).  Each throttled look puts back the stock camp "
    "set-up's values (0x424AC0 calling 0x46FD20; the restored Mommy's): the age and processed age (400 the Doctor "
    "and the Mommy, 540 the Masters, 1,000 the Chief), health 90 (0x475860), the sick byte, the orange and red mask "
    "bytes 0, the role's skill (Healing 70, Research / Building / Farming 90, the Chief all six 100 from 0x4980D4, "
    "Parenting 70), no pregnancy but the Mommy's one infant; never the sex or the Faith (every solve converts "
    "through the Faith).  A holder seen alive and then lost (removed, a body, a reused record) is made again at "
    "once by the creator with the stock set-up, of the lost one's sex, its body losing the role; a conversion first "
    "waits a few seconds of real time for its solve.  A role nobody held since the village was opened is made only "
    "by Repair Saves & Logs' request file \"...\\Data\\Heathen Tribe\\Heathen Puzzles - Save <S>.dat\" ('VHP1', "
    "src/vv5_heathen_puzzles.py: the save folder backed up first; the Mommy only with the restored Mommy puzzle).  "
    "Its Arrived record: \"Replaced a puzzle Heathen before the puzzle was solved\" (\"... a puzzle Isolan ...\").",
    "Embraces and births (the owner, 2026-11-27/28; native/vvfp_heathen_aging/heathen_tribe.inc): with the "
    "tribe size on or off (the owner, 2026-12-11: \"i would like to see actual babies and conceptions made by "
    "heathens!!!!! please!!!!! it's independent of the population growth rules\", in place of 2026-11-28's "
    "\"heathen tribe growth off = no conceptions\"; tribe_max 0 then bounds them only by room_kept), the births' "
    "timer (the owner, 2026-12-06: "
    "\"make it like 4-8 hours. something visibly obvious but not explosive\"): a wait of 40-80 units of the village's clock (10 units "
    "an hour: 0x46FE90 divides the seconds by 60 and by the game speed, 6 on Normal) x 10 / b x 10 / c (b the "
    "births slider in tenths, \"VVFP Heathen Tribe Births.txt\"), then 1 or 2 conceptions (50/50) due, then the "
    "next wait; a due conception waits for a pair, for room and while the food store is 0 or less (a famine stops "
    "the wait too).  The waits left and the conceptions due are kept in the tribe file (version 2).  The clock is "
    "the first living record's age credit and any other rise of its age (a Time Warp), and a catch-up runs every "
    "due wait in turn.  Each due conception picks a pair (a pair Heathen Life says embraces now first, its "
    "optional VvfpHeathenLifeEmbracing) "
    "at random: a couple of a woman 14-45 (not expecting, not the Heathen Mommy) and a man, or a Heathen titled "
    "Parent (0x4755C0's highest skill, or the job +0x1C74, Parenting at 20+) with a Heathen of the other sex who is "
    "not kin; both free (living, aging, adult, not sick, held or carrying; a puzzle Heathen only once its puzzle is "
    "solved).  The believers' embrace (0x46CC93): the partner behaviour 6, the seeker stopped, \"Embracing\" "
    "(0x193), the walk to the partner's spot +10 (distance 300; when the game's router cannot reach that point, the "
    "nearest point beside it that it can, native/shared/reachable_goal.h), gesture 1 -- without the embrace step 0x10 "
    "(0x4689A0's believer checks, messages and births counter).  Met within 40 px at a later look: 0x465E00 forced "
    "with 0x467D20's baby skill and value, the woman the carrier, the Medicine litter rule of the routine (single "
    "below Medicine 3), as many as fit; the twins and triplets counters put back; then both behaviour 7 (the Love "
    "Shack) once project 23 is done, else an embrace look where they stand.  Not met in 3 units: given up.  The "
    "load-time catch-up (more than 20 units in a look) conceives at once.  The believers' Parenting gate (rand(300) "
    "+ 50 - 50 x Medicine <= Parenting, 0x468B8E) is not applied: the owner's rate is the rate.  Births go on after "
    "The Last Heathen.",
    "Nursing: at 0x46EAB8 (the Heathen AI's carrier test) a carrier of a baby this companion conceived (never roles "
    "12-17) holds the baby (carry 3) and is given the believers' mothers' routine 0x46A1D0 (behaviours 0x2B / 0x4A "
    "in the rain, else 0x43, 0x42, 0x7E, 0x76, 0x77, 0xD4, 0xD5 on 80% of the picks -- look steps only); the birth "
    "40 units after the conception as before.",
    "Tribe size (\"VVFP Heathen Options.txt\": tribe_max, 0 off -- no limit but room_kept; room_kept, 20, 10-100; "
    "change_tenths, 10): "
    "conceptions, event pregnancies and arrivals add only while living Heathens plus babies on the way stay under "
    "tribe_max (10 or more, kept within the table less room_kept) and room_kept records stay free; a group is cut "
    "to the places left; arrivals are a family with children while short of children (fewer than a tenth of the "
    "size, at least 2, under 14 or on the way).  Nobody is removed.",
    "Masks (the owner, 2026-11-28): a new orange or red mask only while fewer than 10 living Heathens wear it, and "
    "for a child (a newborn, an arrival's child, a grown-up camp child's replacement) fewer than the village's "
    "Rascal cap of that colour (1 or 2 each, drawn once, kept in \"...\\Data\\Heathen Tribe\\Heathen Tribe - Save "
    "<S>.dat\", 'VHT1'); no existing mask changes.  At 0x4430C6 an orange or red Heathen child is titled \"Rascal\".  "
    "Purple masters: the first Heathen of roles 0-11 (no role for show) with a skill at 100 wears that skill's "
    "purple mask through the Origins mask store (one a skill; the next when they die, convert or leave; their "
    "identities in the tribe file, following renames).  The purple Devotion master's title (the owner, "
    "2026-12-05) through Story / Cheat Upgrades' VvfpStorySetCustomTitle: \"Esteemed Isolan Devotee\" for the "
    "first one the camp ever had (its identity the tribe file's word 11, version 3; a version 1 or 2 file's "
    "Devotion master is that first one), \"Isolan Master Devotee\" for any later one, with the Guardians of Isola "
    "Rewrite; without it \"Esteemed Heathen Devotee\" for the first and \"Heathen Master Devotee\" for any later "
    "one; taken off at a conversion or when an ordinary Heathen loses "
    "the mastery (a holder made the Chief or a Master has that role's title).  Each taking, and each giving up at a "
    "death or a "
    "disappearance, has a \"Mask changed\" record in the Births and Conceptions log (\"VVFP Cause of Death.dll\" "
    "VvfpCauseHeathenMask -> Parentage Export's WriteVillageRecord kind 14: the age, sex, the change and \"Master "
    "of: <skill>\", marked a Heathen).",
    "Couples (decision 15): two living adult Heathens of either sex, not kin (parent and child; full and half "
    "siblings, by the records' parent name, head and body), pair for life, at most one new couple a look; kept per "
    "slot in \"Virtual Villagers Fun Patcher\\Save <S>\\Data\\Heathen Couples\\Heathen Couples - Save <S>.dat\" "
    "('VHC1'), following renames.  An unreadable couples file is never replaced, and pauses that village's couples, "
    "births and arrivals.",
    "Arrivals (the owner, 2026-12-05: \"new heathens can spawn in groups of 3-5, every 6-8 hours\"): with tribe_max "
    "on, a timer of 60-80 units of the village's clock at 1x (x 10 / t x 10 / c; t the arrivals slider in tenths, "
    "0..100, \"VVFP Heathen Arrivals.txt\", 0 = none when missing), its wait left kept in the tribe file (word 9) "
    "and run through every catch-up; tribe_max off, the old roll, 1 in 4,800 / t a unit.  A group of 3-5 "
    "(group_max, default 5, cuts it), half of the groups a couple with 1-3 children aged 2-12, made by the Heathen creator 0x46FD20 (Faith 1, then the camp's "
    "Faith written), roles 0-11, placed beside a living Heathen; never from nobody before The Last Heathen.  "
    "After The Last Heathen none at all while \"VVFP Heathen Options.txt\" has stop_after_last=1 (\"Stop new "
    "Heathens arriving after The Last Heathen\"; the owner, 2026-12-05: \"Default Patches: ON. Owner's Defaults: "
    "OFF.\"), the Repair Saves & Logs top-up and grown-up camp children's replacements included; births go on.",
    "Masks of arrivals and newborns (decision 7): 85% blue, 10% orange, 5% red (\"VVFP Heathen Options.txt\" "
    "mask_orange_percent / mask_red_percent; 0 / 0 with \"Keep every new Heathen blue\"); the puzzle roles keep "
    "their own masks.",
    "Roles (decision 6): a dead Chief or Master whose puzzle is solved is succeeded by the eldest adult ordinary "
    "Heathen -- the real role 13-16 after The Last Heathen, otherwise for show (the role's skills, the Chief's or "
    "the purple mask through the Origins mask store); a regrown camp of 6 adults gets a real Chief and Masters; a "
    "show Chief who converts is given role 13 (the Retired Chief) and the title is taken off.  A dead Doctor (12) "
    "or Mommy (17) whose puzzle is solved is replaced, before The Last Heathen, by an ordinary Heathen of either "
    "sex (role 0; KIND_MASTER_DOCTOR / KIND_MASTER_PARENT in the Heathen Aging file): Healing 90 and the purple "
    "mask through the store, or Parenting 70 and an infant born 40 units later.  Every later holder's title (the "
    "owner, 2026-12-05) through Story / Cheat Upgrades' VvfpStorySetCustomTitle: \"Heathen Tribal Chief\", "
    "\"Heathen Master <job>\", \"Heathen Master Doctor\", \"Heathen Master Parent\" (\"Isolan ...\" with the "
    "Guardians of Isola Rewrite), taken off at a conversion or a retirement.",
    "Catch-up (the owner, 2026-12-05: \"Catch up is the most important thing\"): a conception made in a catch-up "
    "is dated at the unit its wait ran out, so the birth comes when the same time played would bring it; the "
    "conceptions whose embraces are under way are kept as due in the tribe file (Codex, PR #929).",
    "Children who grow up (the owner, 2026-11-26): when a camp child (a Heathen with no recorded parents, never a "
    "former villager; roles 0-11) reaches 280 units in the life tick, a new child is made at once by the Heathen "
    "creator 0x46FD20 in the same role and mask, Healing 0, the stock camp's Faith: the Rascal (the Details title "
    "0x4430AE..0x4430D6, string 0xD2: a Heathen younger than 280 in the orange mask; the stock camp's 0x424D23, "
    "age 140) by a Rascal of 140, a blue child at 120 or 240 (0x424CF9, 0x424D4D); its Arrived record \"Replaced a "
    "Heathen child who grew up\" (\"... an Isolan child ...\"), within the Rascal caps.  No room (the room "
    "kept): owed in the slot's "
    "file.  After The Last Heathen only while New Heathen Arrivals is above 0 and stop_after_last is 0.",
    "Elders retire (the owner, 2026-11-26; \"the chief shouldn't retire\"): an elder by the game's test 0x46F790 "
    "(age >= 160 x Medicine + 840) who holds a camp role 1-11, or a Master's role for show or after The Last "
    "Heathen, gives it, at a throttled look, to the eldest adult Heathen who is not an elder and holds none -- "
    "never the Chief (13) and never a puzzle role 12-17 (the owner, 2026-12-05: puzzle Heathens are immune until "
    "solved); the elder's role becomes 0, the Heathen AI's default "
    "(0x46EAD9 -> 0x46F007, the camp wander at the encampment).  Nobody younger: no retirement.  Records \"Retired "
    "to the encampment\" (VvfpCauseHeathenRetired) and \"Took the role\" (VvfpCauseHeathenRole).",
    "Elders keep their pace: at 0x4659C5 (the walk set-up 0x465980's `lea ecx, [esi+0x1B8C]; call 0x46F790`, the "
    "slow pace 0x28 for an elder at 0x465A06) a Heathen skips the elder test; a believer elder still slows.",
    "Partners: the life tick's partner cache is checked against the couple's saved identities before every use, "
    "and a Heathen who leaves (a death, an island event) is dropped from it at once, so a reused record is never "
    "taken for a partner.",
    "Room (decision 18 as changed; the owner, 2026-11-28): Heathens are born or arrive only while \"Room kept for "
    "believers\" (room_kept, 20 unless changed, never under 10) villager records stay free, in every population "
    "mode and in the 256 build.",
    "\"VVFP Heathen Life.dll\" (VvfpHeathenLifeUnit, called by Heathen Aging's life-tick splice): the believers' "
    "sickness onset 0x465F50 for ordinary Heathens, their damage never below the floor (21; options sick_floor) "
    "written straight to health (never a cause that can kill), their +1 recovery; Heathen doctors (the best Healing "
    "among ordinary adult Heathens, never role 12) judged by the believers' skill check; well on their own 1 in "
    "240 a unit with no healer; skill practice by the believers' rule with no tech bonus and no trophies.",
    "Catch-up job turns (the owner, 2026-12-11: \"heathens should be able to practice skills etc during catch up "
    "too!! (like believers)\"; vvfp_heathen_life.c THE CATCH-UP JOB TURNS): in a unit while the record is more than "
    "2 units behind (0x4732EB), an ordinary adult Heathen (280, 0x4732FC) not sick, pregnant or nursing, not a "
    "retired elder or a doctor on a visit gets 4 turns, as the believers' 0x46E8E0; each needs 20 health "
    "(0x46E90B), rests by the job chooser 0x46A3C0's odds (rand(100) < 15 unless liking work 0x2B, then 70 in 100 "
    "for one disliking it), else practises the training skill on half the turns of a trainee, else the job held "
    "(the even share) or the highest skill, when its places are open and it is above 5, on rand(100) < skill + 40. "
    "Only the Heathen's own skill floats change; no step is queued, nothing of the believers' is touched, the "
    "game's rand is never drawn.",
    "Show actions (the picker 0x46F0BA, on options show_percent of an idle ordinary adult's picks; 25 by default): "
    "the game's own step adders with the skill-check and payoff steps left out -- noni, crops (the farm plots) and "
    "fish once their puzzles (2, 5, 10) are solved, carried to the encampment; the pools, the Believer Idol once "
    "carved, the research table, the science lab and its chalkboard (0x437F00 without its proof steps), the Love "
    "Shack (the couples' ages) and the Clothing Hut (no clothes) "
    "doors once built; a show meal (no food taken); devotion at the mud hut; a child's nursery play while someone "
    "teaches at the nursery school. Each sets the Details text to where the Heathen is going and, by the game's own "
    "text step 0x474270 when the walk ends, to what they do there (the patcher's own translatable labels).",
    "Village life (vvfp_heathen_life.c section 5): the believers' own leisure looks (the adult chooser 0x46A3C0's "
    "stream, relaxing, clouds, lake, waterfall, dancing, bathing), the lab's research poses and the Idol's honoring, "
    "chats (0x4598A0's poses, the label naming the partner) with an idle Heathen only, stories to a Heathen "
    "child (0x457190 / 0x4572E0), look-only embraces (0x45D010 / 0x45CFD0, never the embrace step) between "
    "Heathens Heathen Aging's VvfpHeathenAgingMayEmbrace allows, reported by VvfpHeathenLifeEmbracing; building "
    "practice at built huts (0x463E80), the mud hut (0x459ED0 without its payoff 0x50) and standing totems "
    "(0x433020 without its lumber and payoff 0x24); once a totem is down its Heathens' own scripts (health "
    "chanting 0x455580, bathing 0x455960, devouring noni 0x4579C0 without its payoff 0x53, the guards 0x462F40 / "
    "0x463010 / 0x463140 / 0x4630E0) at 27% of their stock share of the tribe; the pool party 0x45C070 when four "
    "Heathens are in the pools; a child's find (a mushroom 0x80..0x82 or a "
    "collectible 0x50..0x7F as a carry id only, set down at the encampment, never at the granary or the lab where "
    "the drop handler 0x4146B0 counts it); the believers' water scripts (swimming 0x45BF80, the pools' soak "
    "0x45C000 without its payoff 0x16, the waterfall's dive and swim 0x45C960: step types 8 and 0x0D) and their "
    "sound (0x475160) and effect (0x474F50) steps; each Heathen's time out measured on the real clock (out_percent, "
    "default 25), the believers' own durations, an away cap and a per-action cap (options busyness, away_max, "
    "same_action_max, out_percent, outing_cooldown); the lab gated on the Knowing Totem (4), the pools on the "
    "Rainbow Totem (12), swimming on The Lake (10), the believers' dislikes honored; the highest skill (the game's "
    "0x4755C0 rule) preferred 86 times in 100; places shared with believers (no reservation taken or blocked); retired "
    "elders do leisure but no jobs; training of an untrained Heathen's chosen skill, kept per save slot (Heathen Training - Save "
    "<S>.dat).",
    "Mourning and resting places (vvfp_heathen_life.c section 8, the owner 2026-12-12): Heathen Aging's gone() "
    "calls the new export VvfpHeathenLifeDied(record, partner) for a death (HA_DIED, HA_TAKEN_DIED) before the "
    "partner is forgotten; the partner, the children and the parents (living ordinary adults) each mourn once "
    "within MOURN_UNITS 240 of their own units, on MOURN_PERCENT 34 of their picks while the time out allows: a walk "
    "to the mud hut's front (2176..2271 x 1576..1599), the praising pose (gesture 0x1E of 0x10) twice, back to the "
    "camp, \"Mourning <name>\", one \"Mourned\" record (kind 31: Faction, Mourner, For). Each couple (or single "
    "adult) has one of 8 resting spots on the camp area 0x39's own walk-map cells, by the lower identity of the "
    "two; any adult who does not dislike relaxing (preference 2), alone or with family, is offered the rest on one "
    "camp pick in REST_EVERY 6 (a count, not a roll; the owner 2026-12-12: \"Anyone, now and then\") and rests "
    "there with 0x459790's gestures, and "
    "each of their family at the camp joins on REST_JOIN_PERCENT 50 (\"Resting at their family's place\"); a rest "
    "that family joined is a \"Family time\" record with \"Where: their family's resting place\". New key rows: "
    "mourn, rest.",
    "Families (vvfp_heathen_life.c section 7, the owner 2026-12-12): family time at the camp -- the partner "
    "(VvfpHeathenAgingCoupleOf) and the children of either from 40 units (2 years) to 279 by the records' parent "
    "fields, at most 6, free in their camp wander, walk to a ring around the parent (listening poses; the parent "
    "the storyteller's gestures), \"Time with the family\"; a child learning: on LEARN_PERCENT 25 of an adult's "
    "job outings (a show action away from the camp that practises a skill) one of their own children at the camp "
    "walks to the same area and back (\"Learning from <parent>\", listening poses) and on 1 unit in LEARN_ODDS 3 "
    "practises that skill by practise() (the believers' check rule). Logged: \"Family time\" (Faction, With, "
    "Joined) and \"Learned from a parent\" (Faction, Child, Parent, Skill), WriteVillageWideRecord kinds 29 and "
    "30. New key rows: family, learn, from.",
    "The tribe together (vvfp_heathen_life.c section 6, the owner 2026-12-12): a retired elder's story at the camp "
    "to 1-3 free Heathens (the storyteller's 0x457190 gestures where the elder stands; the listeners walk up and "
    "take 0x4572E0's poses, or an adult the chat partner's listening pose), no practice; the Chief's gathering "
    "every 60-120 of the Chief's life units (the Chief for show, HE_LIFE_HELD, or role 13 once puzzle 16 is "
    "solved): the talk's call gesture, then 2-6 free Heathens at the camp in a ring around the Chief for a dance "
    "(0x4575D0's poses, never a disliker of 0x28), a story (the eldest retired elder telling it when there is "
    "one) or a meal (0x457D30; of its payoff 0x57 only the eater's health point, never the food or the statistic). Walks, poses, gestures, sound stops and texts only; the "
    "new Details text \"Gathering the tribe\" is a translatable key row. Logged (the owner 2026-12-06: everything "
    "is logged): one \"Tribe gathering\" (Faction, Led by, Kind, Told by for an elder's story, Joined) or \"Story "
    "told\" (Faction, Told by, Listened) village record each, Parentage Export's WriteVillageWideRecord kinds "
    "27 and 28, in the Births and Conceptions log at the next save; an elder telling a gathering's story counts "
    "toward its cap.",
    "People Cured: the drag-a-healer cure's +1 is skipped for a Heathen patient (the Village Statistics row's own "
    "technique; with that row applied its detours are left alone).",
    "Logs: every forced Heathen conception gets its Conception record (WriteParentageRecordWithFather); a couple a "
    "\"Couple formed\" record (WriteParentageHeathenCouple); a new arrival an Arrived record \"Arrived at the "
    "Heathen camp\" or \"... with N other(s)\" (\"Isolan\" with Guardians of Isola Rewrite; VvfpCauseHeathenArrived); "
    "a new Chief or Master a \"Took the role\" record (VvfpCauseHeathenRole); each marked \"Faction: Heathen\".",
]
NON_CHANGES = [
    "No executable byte is patched: the three companions splice their sites at run time, only after verifying "
    "their stock bytes, each all or none; Story / Cheat Upgrades splices the game's-own-event sites the same way.",
    "Nothing is written to a save.  The companions keep their own files per save slot (Heathen Aging, Heathen "
    "Couples, Heathen Mausoleum), each written atomically and never replaced when unreadable.",
    "Heathens never count in the Village Statistics: births, arrivals, cures, deaths and the Shrine's graves are "
    "all left out; Babies Made, People Cured, the twins and triplets counters and the death counter are put back or "
    "never touched.",
    "No Heathen action ever takes food, tech points or any other resource of the village (the owner, 2026-12-12: "
    "\"Everything heathens do never takes any resource\"); show actions never take from a source, a building or a "
    "believer's skill.",
    "The puzzle Heathens (roles 12-17) keep their stock behaviour while their puzzles are unsolved.",
]


def flag_text() -> bytes:
    return (f"Virtual Villagers Fun Patcher: \"{ROW_NAME}\" (New Believers).\n"
            "While this file is here, \"VVFP Heathen Aging.dll\", \"VVFP Heathen Life.dll\" and \"VVFP Heathen "
            "Mausoleum.dll\" make the Heathen camp a tribe of its own.\n"
            "The patcher adds and removes this file with the patch; nothing reads what it says.\n").encode("ascii")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def detours(sites, dll: str) -> list[dict]:
    return [{"va": f"0x{va:X}", "stock_bytes": stock,
             "written_bytes": f"{op}XXXXXXXX" + "90" * (len(stock) // 2 - 5),
             "routine": what, "installed_by": _installed(dll)} for va, stock, op, what in sites]


def row() -> dict:
    import build_heathen_aging_features as aging
    import build_island_event_content_features as content
    events = content.heathens_row(5)
    files = [{"source": DLL_SOURCES[dll].relative_to(ROOT).as_posix(), "destination": dll,
              "sha256": sha(DLL_SOURCES[dll])} for dll in (AGING_DLL, LIFE_DLL, MAUSOLEUM_DLL)]
    files.append({"source": FLAG_SOURCE.relative_to(ROOT).as_posix(), "destination": FLAG, "sha256": sha(FLAG_SOURCE)})
    aging_detours = [{"va": f"0x{va:X}", "stock_bytes": stock,
                      "written_bytes": "E9XXXXXXXX" + "90" * (len(stock) // 2 - 5),
                      "routine": what, "installed_by": aging.INSTALLED_BY} for va, stock, what in aging.SITES]
    story_detours = [d for d in events["runtime_detours"] if "Story Upgrades" in d["installed_by"]]
    return {
        "id": ROW_ID,
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": "vv5",
        "name": ROW_NAME,
        "description": description(),
        "output_tag": ROW_TAG,
        "dependencies": [],
        "needs_on": [
            {"id": "vv5_story_cheat_upgrades",
             "for": "the island-event engine that chooses the villagers, and the show Chief's and Masters' titles"},
            {"id": "vv5_isola_grand_event_collection", "for": "the Heathen-Exclusive Events"},
        ],
        "conflicts": [],
        "behavior_changes": (aging.AGING_CHANGES + aging.QUAKE_CHANGES + EVOLUTION_CHANGES + MAUSOLEUM_CHANGES
                             + events["behavior_changes"]),
        "explicit_non_changes": NON_CHANGES + events["explicit_non_changes"][1:],
        "evidence_status": ("emulated on the stock executable: tests/test_vv5_heathen_aging.py, "
                            "tests/test_vv5_heathen_evolution.py, tests/test_vv5_heathen_tribe_looks.py, "
                            "tests/test_vv5_heathen_life.py, "
                            "tests/test_vv5_heathen_mausoleum.py, tests/test_vv5_heathen_evo_logs.py, "
                            "tests/test_heathens_in_island_events.py, tests/test_heathens_in_existing_events.py, "
                            "tests/test_heathen_only_events.py; the row in tests/test_vv5_heathen_tribe_evolution.py; "
                            "runtime/player confirmation pending"),
        "companion_files": files,
        "patches": [],
        "runtime_detours": (aging_detours + detours(WALK_SITES, AGING_DLL) + detours(LOOK_SITES, AGING_DLL)
                            + detours(LIFE_SITES, LIFE_DLL) + detours(MAUSOLEUM_SITES, MAUSOLEUM_DLL)
                            + story_detours),
    }


def main() -> None:
    FLAG_SOURCE.parent.mkdir(parents=True, exist_ok=True)
    FLAG_SOURCE.write_bytes(flag_text())
    out = ROOT / "data" / f"{ROW_ID}_feature.json"
    out.write_text(json.dumps(row(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
