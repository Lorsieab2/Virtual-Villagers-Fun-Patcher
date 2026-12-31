"""Game Mechanics for New Believers (VV5): every technology level, God power, puzzle, building, repair, upgrade and item
the player can buy, earn, build or use, and what each one does (the owner, 2026-10-27: "Elaborate on what every store
item and upgrade and research and everything does!!!").

ITEMS_GROUP is the heading the coordinator wires into vv_game_mechanics.GROUPS; item_facts() gives the lines in the
page's own Fact form.  Each entry is one bullet, "<name> (<cost, or how it is earned>): <exact effect>", with its
sub-bullets; a patch that changes it comes after the stock value as "With the patcher (<patch>, on/off by default):".

THE LABELS (the owner's standing rule; label() gives them):
  VERIFIED-E  gm.RUNNING -- emulated, or read with exact odds, from a caller the game reaches (re-used from the God
              powers, Faith and Heathens, Chances, Island events and New Believers modules, with their evidence);
  VERIFIED-C  gm.CODE    -- traced on a live path of the stock exe, at the addresses cited (this module's own reads, and
              docs/hidden-gates-all-five-games.md's New Believers rules it marks Reached), or the patcher's own code
              that runs it (native/vv5_task9_origins, scripts/build_vv5_task9_native_actions.py, the feature manifests);
  UNCONFIRMED False      -- anything not yet proven that way; the page shows it with the label.

The stock exe: research/stock-executables/Virtual Villagers - New Believers.exe (SHA-256 92946781...C65D).  Read here:
  * the tech cost table 0x4CA3B4 (three dwords a tech; 0x4236D0 reads table[3 x id + level + 1], 0 past level 3), the
    levels 0x51D5CC (all six set to 1 by 0x423590; a loaded level outside 1..3 is refused, 0x423720), the purchase in the
    Tech screen's handler 0x441655-0x4416B4 (refused with too few tech points, else 0x4237B0 takes the cost and
    0x423610 raises the level), the tech labels eTech*Label 0x4A7C2C-0x4A7CD8;
  * the projects 0x51E008, each registered by 0x43ABB0(id, points needed) from its class's constructor (RTTI names):
    0 CNurserySchool, 1 CConvertMasterDoctorPuzzle, 2 CFencePuzzle, 3 CFoodTotemPuzzle, 4 CResearchTotemPuzzle,
    5 CHydroFarm (30), 6 CRestoreMausoleumPuzzle, 7 CBuildingTotemPuzzle, 8 CChildrensTotemPuzzle,
    9 CConvertMasterBuilderPuzzle, 10 CRestoreLake (2), 11 CMedicineTotemPuzzle, 12 CRainbowTotemPuzzle,
    13 CConvertMasterScientistPuzzle, 14 CBelieverIdolPuzzle, 15 CClosedEyeTotemPuzzle, 16 CConvertHeathenChiefPuzzle,
    17 CHeathenMommyPuzzle, 18 CFirePit (3), 19-21 CHouse1-3 (2,000), 22 CClothingHut (2,000), 23 CLoveShack (2,000),
    24 CNurseryHut (2,000), 25 CConvertLastHeathenPuzzle; the rest need 1;
  * the build step 0x434D20 (reached from 0x473E3A): a successful build action adds the building's +0x24 points one at a
    time (CHouse1 12, CHouse2 4, CHouse3 1, CClothingHut 12, CLoveShack 400, CNurseryHut 50: 0x4359E2-0x435C82);
  * the clothes: work event 90 of the dispatcher 0x46CE60 (table 0x46DEB0, queued at 0x45CF5F) needs 5,000 tech points
    (0x46CE93), takes them (0x46CEC7) and opens the outfit chooser 0x419DF0, which steps the body (record +0x1BBC)
    through 0 to 28 (0x419CE0) and on its fourth button puts the old body back and returns the 5,000 (0x419E77-0x419E9E);
  * Divine Energy: the adder 0x424F80 (kept 0 to the cap); work event 40 adds 1 (0x46DA1B).
Read only: nothing here writes anything.
"""
from __future__ import annotations

from dataclasses import dataclass

import vv_game_mechanics as gm
import vv_game_mechanics_faith_vv5 as faith
import vv_game_mechanics_powers_vv5 as powers
from vv_game_mechanics_chances import at_most, below, chance, times

ITEMS_GROUP = "Technologies, items and buildings"
GROUPS = (ITEMS_GROUP,)

VERIFIED_E, VERIFIED_C, UNCONFIRMED = gm.RUNNING, gm.CODE, False
LABELS = {gm.RUNNING: "VERIFIED-E", gm.CLAMP: "VERIFIED-E", gm.CODE: "VERIFIED-C"}

TECH, POWER, PUZZLE, BUILDING, ITEM, PATCHER = "technology", "power", "puzzle", "building", "item", "patcher"
KINDS = (TECH, POWER, PUZZLE, BUILDING, ITEM, PATCHER)


def label(fact: gm.Fact) -> str:
    """The owner's label for a line: VERIFIED-E, VERIFIED-C or UNCONFIRMED."""
    return LABELS.get(fact.verified, gm.UNCONFIRMED)


@dataclass(frozen=True)
class Entry:
    """One bullet: what kind of thing it is, its name (the game's own), its cost or how it is earned, its exact
    effect, and what stands behind it; `subs` are (text, verified) sub-bullets."""
    kind: str
    name: str
    cost: str
    text: str
    verified: bool | str
    subs: tuple[tuple[str, bool | str], ...] = ()


AGE_UNIT = "age unit (3, 6 or 10 real-life minutes on Fast, Normal or Slow speed; 20 make a villager year)"


# ---------------------------------------------------------------------------
# The game's own tables (the tests read each one from the stock exe)
# ---------------------------------------------------------------------------

# (id, the game's label, level 2 cost, level 3 cost): table 0x4CA3B4, labels eTech*Label.
TECHS = ((0, "Science", 8_000, 70_000), (1, "Medicine", 5_000, 50_000), (2, "Learning", 4_000, 35_000),
         (3, "Construction", 5_000, 65_000), (4, "Food Mastery", 3_000, 40_000), (5, "Spirituality", 8_000, 80_000))
TECH_TABLE, TECH_LEVELS = 0x4CA3B4, 0x51D5CC

# The 16 puzzles of the Puzzles screen (project ids 1 to 16; the names are the game's own completion tips) and the
# class each registers as.
PUZZLE_CLASSES = {1: ("The Sick Heathen", "CConvertMasterDoctorPuzzle"), 2: ("The Prison Break", "CFencePuzzle"),
                  3: ("The Hungry Totem", "CFoodTotemPuzzle"), 4: ("The Knowing Totem", "CResearchTotemPuzzle"),
                  5: ("The Hydroponic Farm", "CHydroFarm"), 6: ("The Buried Mausoleum", "CRestoreMausoleumPuzzle"),
                  7: ("The Blocking Totem", "CBuildingTotemPuzzle"), 8: ("The Hollow Totem", "CChildrensTotemPuzzle"),
                  9: ("The Heathen Builder", "CConvertMasterBuilderPuzzle"), 10: ("The Lake", "CRestoreLake"),
                  11: ("The Pain Totem", "CMedicineTotemPuzzle"), 12: ("The Rainbow Totem", "CRainbowTotemPuzzle"),
                  13: ("The Heathen Scientist", "CConvertMasterScientistPuzzle"),
                  14: ("The Tribute Statue", "CBelieverIdolPuzzle"), 15: ("The Blind Totem", "CClosedEyeTotemPuzzle"),
                  16: ("The Heathen Chief", "CConvertHeathenChiefPuzzle")}
# The buildings (the game's own milestone tips name them), their project ids, classes and points needed.
BUILDING_CLASSES = {19: ("Hut 1", "CHouse1", 2_000, 12), 20: ("Hut 2", "CHouse2", 2_000, 4),
                    21: ("Hut 3", "CHouse3", 2_000, 1), 22: ("The Clothing Hut", "CClothingHut", 2_000, 12),
                    23: ("The Love Shack", "CLoveShack", 2_000, 400), 24: ("The Nursery School", "CNurseryHut", 2_000, 50),
                    18: ("The fire pit", "CFirePit", 3, None)}


def _actions(points: int, per: int) -> int:
    return -(-points // per)


def _conceive(parenting: int, medicine: int) -> str:
    """rand(300) + 50 - 50 x Medicine <= Parenting (0x468BB6), as the Births and gender group gives it."""
    return chance(sum(1 for v in range(32768) if v % 300 + 50 - 50 * medicine <= parenting))


_MULTI, _TRIPLE = below(100, 7), below(100, 25)
_TWINS = times(_MULTI, 32768 - _TRIPLE)
_TRIPLETS = times(_MULTI, _TRIPLE)


def _feature(feature: str) -> str:
    """"With the patcher (<name>, on/off by default)": the patch's name and whether the patcher ticks it by default."""
    return f"With the patcher (\"{gm.feature_name(feature)}\", {'off' if feature in DEFAULT_OFF else 'on'} by default)"


# The VV5 patches named below that the patcher's default selection leaves off (vv_fun_patcher_gui.DEFAULT_OFF_FUN_PATCH_IDS;
# the test keeps the two the same).
# Story / Cheat Upgrades and its cost row are on by default (owner, 2026-11-01).
DEFAULT_OFF = frozenset({"vv5_learning_never_fails", "vv5_everyone_collects_like_vv1", "vv5_super_secret_golden_mushroom",
                         "vv5_collectibles_stay_collected", "vv5_science_collectibles_complete",
                         "vv5_divine_energy_gain"})
ORIGINS = "vv5_enable_origins_exclusive_features"
STORY = "vv5_story_cheat_upgrades"
STORY_COST = "vv5_story_cheat_upgrades_cost_tech_points"
PATCHES = (ORIGINS, STORY, STORY_COST, "vv5_learning_never_fails", "vv5_heathen_mommy_puzzle",
           "vv5_statue_polishing_or_honoring", "vv5_easier_devotee_training", "vv5_vv4_nursery_divisor_parity",
           "vv5_builders_fix_huts", "vv5_builders_and_healers_work_first", "vv5_super_secret_golden_mushroom",
           "vv5_everyone_collects_like_vv1", "vv5_collectibles_stay_collected", "vv5_adult_confused",
           "vv5_science_collectibles_complete", "vv5_divine_energy_gain", "vv5_unfinished_statue_drops_honor",
           "vv5_polish_finished_statue")
# Villagers Dropped on an Unfinished Statue May Honor (the owner, 2026-11-27; on by default).
STATUE_HONORING = "vv5_unfinished_statue_drops_honor"
# Polish the Tribute Statue (the owner, 2026-12-07; on by default).
STATUE_POLISHING = "vv5_polish_finished_statue"


# ---------------------------------------------------------------------------
# Technologies
# ---------------------------------------------------------------------------

def _tech_entries() -> list[Entry]:
    p = faith._p
    sick = (chance(at_most(1440, 3)), chance(at_most(2460, 3)), chance(at_most(5400, 2)))
    # Every level set to 1 by 0x423590; the price table 0x4CA3B4; the purchase 0x44167F-0x4416B4.
    out = [Entry(TECH, "The Tech screen", "tech points", (
        "every one of the six technologies starts at level 1 in a new village and goes up to level 3. Each level is "
        "bought with tech points at the price the game lists. With fewer tech points the purchase is refused and "
        "nothing is spent; otherwise the price is taken at once and the level goes up by 1. At level 3 the game "
        "shows \"Fully Researched\" and nothing more can be bought. Three island "
        "events can also raise a level for free, each on one of its two choices: You're Doing It Wrong! and The "
        "Advanced Artifacts (Science, 49.95% of the time) and The Migrating Fruit Bats (Food Mastery, every time) "
        "(see Island events)."), VERIFIED_C)]
    research = {1: ("÷ 11", "÷ 7"), 2: ("÷ 9", "÷ 7"), 3: ("÷ 7", "÷ 5")}
    effects = {
        "Science": {
            1: ("each successful research session gives the researcher's Research skill {0} tech points (rounded down), "
                "twice that on Fast and 0.6 of it on Slow; while catching up {1} at any speed (see Tech points and "
                "effects).", ()),
            2: ("research gives the Research skill {0} (catching up {1}).",
                # The reveal 0x4357FC, run by the buildings' update 0x434BF0.
                (("The Clothing Hut's site appears once Science is above 1.", VERIFIED_C),
                 ("The Advanced Artifacts island event needs Science exactly at level 2; You're Doing It Wrong! needs it "
                  "below 2 (see Island events).", VERIFIED_E))),
            3: ("research gives the Research skill {0} (catching up {1}).", ()),
        },
        "Medicine": {
            1: (f"each believer who is not sick falls sick with a chance of {sick[0]} each {AGE_UNIT}; an old believer "
                f"(50 years or more) who escapes that roll has a second one of {chance(at_most(1000, 14))}; old-age "
                f"death rolls start past 55 years; a pregnancy is "
                f"always one baby; at Parenting 50 an embrace conceives {_conceive(50, 1)} of the time.", ()),
            2: (f"falling sick {sick[1]} an age unit; old from 58 years; old-age rolls past 63; at Parenting 50 an "
                f"embrace conceives {_conceive(50, 2)} of the time.",
                # The study tests 0x47998F, 0x46BDED; the drop handler 0x479980 is registered for map area 16 by the
                # start-up table (0x47A9A6: 0x479810(0x10, 0x479980, 6, 0)), so a drop on that area runs it.
                (("Dropping a villager on the medicine spot to study needs Medicine 2, and a studying villager keeps the "
                  "task only with Healing 6 or more. The game sends any villager dropped on that spot (its map area 16) "
                  "to that test.", VERIFIED_C),)),
            3: (f"falling sick {sick[2]} an age unit; old from 66 years; old-age rolls past 71; at Parenting 50 an "
                f"embrace conceives {_conceive(50, 3)} of the time; a believer who is not sick passes the regain-health "
                f"check (+1 health) every age unit while there is food (see Chances); and a pregnancy brings twins "
                f"{chance(_TWINS)} and triplets "
                f"{chance(_TRIPLETS)} of the time (only at this level).", ()),
        },
        "Learning": {
            1: (f"every task's skill check (a harvest, a build action, a cure, research, an embrace, Honoring) succeeds "
                f"on a roll of 0 to 99 at or under the skill + 33: {chance(below(100, 34))} at skill 0.", ()),
            2: (f"the skill check gets 15 more: skill + 48 or under, {chance(below(100, 49))} at skill 0.", ()),
            3: (f"the skill check gets 30 more: skill + 63 or under, {chance(below(100, 64))} at skill 0.",
                # The reveal 0x4358BC.
                (("The Nursery School's site appears once Learning is above 2.", VERIFIED_C),)),
        },
        "Construction": {
            1: ("only Hut 1's site is open; Hut 2 and Hut 3 do not appear yet, so the tribe cannot grow past 16 "
                "believers (the babies they carry counted) until Construction 2 and Hut 2.", ()),
            # Hut 2's reveal 0x4356FC, Hut 3's 0x43576C; the statue's stages 0x432350.
            2: ("Hut 2's site appears; the Tribute Statue's second stage can be worked on once Spirituality is at "
                "level 2 too.", ()),
            3: ("Hut 3's site appears; the Tribute Statue's third stage can be worked on once Spirituality is at "
                "level 3 too.", ()),
        },
        "Food Mastery": {
            1: ("every food gain is stored as it is.", ()),
            # The food-gain multiplier: x1.5 at 0x41EB5B, x2 at 0x41EB62.
            2: ("every food gain is raised by half, rounded down: a brown mushroom 6 becomes 9, a red one 35 becomes "
                "52; losses are not changed.", ()),
            3: ("every food gain is doubled: a brown mushroom 12, a red one 70; losses are not changed.", ()),
        },
        "Spirituality": {
            # The Devotion gain 0x46BC89; the cap 0x425071 and 0x425085; the statue's stages 0x432350.
            1: (f"each {AGE_UNIT} every believer gains 1 Faith {p(10)} of the time from this roll (see Faith and "
                "Heathens); every successful Devotion skill check gains 1 more Devotion.", ()),
            2: (f"Faith +1 {p(20)} of the time each age unit; the Divine Energy cap +50; the Tribute Statue's second "
                "stage can be worked on with Construction 2; every successful Devotion skill check gains 2 more "
                "Devotion.", ()),
            3: (f"Faith +1 {p(30)} of the time each age unit; the Divine Energy cap +50 more; the statue's third "
                "stage with Construction 3; every successful Devotion check gains 3 more Devotion.", ()),
        },
    }
    for tid, name, two, three in TECHS:
        for level, cost in ((1, "every village starts at it"), (2, f"{two:,} tech points"),
                            (3, f"{three:,} tech points")):
            text, subs = effects[name][level]
            if name == "Science":
                text = text.format(*research[level])
            subs = tuple(subs)
            if name == "Learning":
                subs += ((f"{_feature('vv5_learning_never_fails')}: every believer's work skill check succeeds "
                          "(Farming, Building, Research, Healing, Parenting and Devotion), at every Learning level.",
                          VERIFIED_C),) if level == 1 else ()
            verified = VERIFIED_C if name == "Construction" else VERIFIED_E
            out.append(Entry(TECH, f"{name} level {level}", cost, text, verified, subs))
    return out


# ---------------------------------------------------------------------------
# God powers (the full lines are under God powers; each one's own entry here)
# ---------------------------------------------------------------------------

POWER_WORDS = {
    "Spawn Butterflies": "for 2 minutes 6 seconds of real-life time (real time, at every speed, paused or not) every living child under 14 not being carried "
                         "goes \"Playing with butterflies!\"; adults are not drawn.",
    "Swarm of Bees": "every living villager within 150 pixels hides or runs, nobody loses health; cast on the noni "
                     "bushes it gives +20 noni at once.",
    "Sunshine": "makes it sunny at once (a weather spell of 1.5 to 3, 3 to 6 or 5 to 10 real-life minutes on Fast, "
                "Normal or Slow), ending a Tempest or any rain.",
    "Lightning Strike": "everyone within 300 pixels hides, nobody loses health; on the built fire pit it lights the "
                        "fire for 10, 20 or 33 hours 20 minutes of real-life play on Fast, Normal or Slow; on the Pain "
                        "Totem it opens 75 real-life seconds in which villagers work on taking it down.",
    "Hand of Bloom": "on the field with the Hydroponic Farm built, fills the crops to 800; on the noni bushes +100 to "
                     "+199 noni over 100 to 199 updates; elsewhere 17 to 22 plants within 104 pixels, each a mushroom "
                     "half the time while 10 to 12 mushroom places are left.",
    "Tempest": "a full-strength storm (weather 5) for one weather spell; while it rains every random spawn is a "
               "mushroom; with The Lake not started and the weather level above 50, The Lake gets 1 of its 2 points "
               "120 real-life seconds later (real time).",
    # The Heathens' fog test 0x476260.
    "Fog of Doom": "thick fog for 2 real-life minutes (real time, at every speed, paused or not); while it lasts Heathens "
                   "do not see believers, so none is chased away or scared off, and the tribe's villagers "
                   "are drawn faded; mushrooms and collectibles appear twice as often (36 in 32,768 each update "
                   "instead of 18).",
    # The age credit 0x470051; the action divisor 0x4735AB; the step loop 0x471EF9.
    "Time Warp": "for 5 real-life minutes (real time, paused or not) the target gains 6, 3 or 2 age units each "
                 "real-life minute on Fast, Normal or Slow (20 ÷ the speed value), 18, 18 or 20 times as fast: 24 "
                 "to 43, 12 to 31 or 8 to 28 age units in all; each timed action lasts a tenth as long and each "
                 "update moves the target 10 steps; not saved, ended by quitting.",
    "Revive": "a dead villager still lying on the island comes back with 100 health after 4 real-life seconds (real time); cast "
              "on the dry lake bed with The Lake not started, The Lake gets 1 of its 2 points.",
    "Grant Youth": "a living believer of 14 or more is brought back to 5 years old (100 age units), 3 age units each "
                   "update; skills, likes and Faith are kept. A pregnant villager stays pregnant, but the time she had "
                   "already carried is added on instead of taken off: the baby comes after a full pregnancy (41 "
                   "age units) plus the time she had already carried, not when she gets back to the age she was when "
                   "she conceived (see God powers for an example).",  # 0x41FEB0; the arithmetic: God powers' comment
    "Earthquake": "every living villager but the six special roles (the Heathen Doctor, Heathen Chief, Heathen "
                  "Master Scientist, Heathen Master Builder, Heathen Master Farmer and Heathen Mommy, and the Retired "
                  "Chief, who keeps the Heathen Chief's role; see God powers) gains 2 to 8 Faith (a Heathen above 0 "
                  "joins the tribe); 10 real-life seconds (real time) later one collectible drops (72% uncommon, 28% "
                  "rare) and each unfinished project with progress loses part of it (each started hut 100 of its "
                  "2,000).",
}


def _power_entries() -> list[Entry]:
    out = [Entry(POWER, "Divine Energy", "how it is earned", (
        "the God powers' currency. Each believer adds 1 every age unit, 4 at Devotion 50 or more, 9 at 88 or more; "
        "Honoring adds 3, 7 or 12 at those Devotion levels; a relic found again adds 10, 50 or 150 by rarity; the "
        "Blessings Day Celebration island event fills it to the cap. The cap is 5 x (believers + the babies they carry "
        "+ 2), raised by the Tribute Statue, Spirituality and the relics (their own entries), at most 1,000 (the "
        "patcher's \"Max Divine Energy Continues to Increase\" lifts that limit once the Tribute Statue is finished); a power "
        "can be cast whenever the Divine Energy is at least its cost (see God powers)."), VERIFIED_E,
        # The new village's builder 0x4259D0 (called from the new-village paths 0x4404D9 and 0x43E726; it makes the
        # villagers and sets the tips' marks 0x44EC40) ends at 0x425DA6: the cap +0x17D60 = 50, then the adder
        # 0x424F80(50).
        (("A new village starts with a Divine Energy cap of 50 and 50 Divine Energy: the game's new-village set-up "
          "sets both as its last step.", VERIFIED_C),
         # native/vvfp_divine_energy_gain: the adder's calls 0x472D25/0x472D43/0x472D61/0x472DDB (each believer) and
         # 0x46D893/0x46D8B3/0x46D8D7 (Honoring), 0x46DA1F (work event 40) go through the companion.
         (f"{_feature('vv5_divine_energy_gain')}: the believers' Divine Energy (each age unit and Honoring) is "
          "multiplied by its slider's number, 0.1 to 10 (1, the normal game, unless moved); the cap, the powers' "
          "costs, relics found again and island events are the game's own.", VERIFIED_C)))]
    for name, cost, _ in powers.TABLE:
        out.append(Entry(POWER, name, f"{cost:,} Divine Energy",
                         POWER_WORDS[name] + " Every number and its source: God powers.", VERIFIED_E))
    return out


# ---------------------------------------------------------------------------
# Puzzles
# ---------------------------------------------------------------------------

def _puzzle_entries() -> list[Entry]:
    p = faith._p
    return [
        Entry(PUZZLE, "The Sick Heathen", "cure the sick Heathen Doctor", (
            "a healer's successful cure sets the Heathen Doctor's Faith to 25 to 59, each equally likely, so the "
            "Doctor joins the tribe as a believer."), VERIFIED_E),  # the cure 0x468CFB
        Entry(PUZZLE, "The Prison Break", "30 successful \"Making a granary out of the fence\" building actions", (
            # +1 a successful action, done at 30 (0x438BB3); the food jobs need the bin (0x46C583).
            "the bamboo fence becomes the food bin. Until then no villager gathers food on their own: noni picking, "
            "crop harvests and fishing all need it."),
         VERIFIED_C),
        Entry(PUZZLE, "The Hungry Totem", "villagers dismantle it (\"Dismantling the Hungry Totem\")", (
            # The catch-up test 0x46C5B5.
            "while the game catches up time away, noni is picked only once this totem is down; in play noni is "
            "picked once the food bin is built."), VERIFIED_C,
              # CFoodTotemPuzzle 0x439650 (work event, 0x46D87A): +1 at +8, solved at 12 (0x43966B); the status line
              # "%d%% of the Hungry Totem dismantled" (string 605) shows count x 100 / 12 (0x43C0C0).
              (("It takes 12 dismantling actions: each one that reaches its end adds 1, and the totem falls at 12. "
                "The status line shows the share done (\"N% of the Hungry Totem dismantled\").", VERIFIED_C),
               # The solve time is kept by Advance 0x43AF80; the Puzzles screen's branch jumps 0x44917C -> 0x449075,
               # past 0x449073.
               ("The game keeps the time it was solved at, as for every puzzle, but in the normal game the Puzzles "
                "screen always says \"Completed in 0 hours\" for it: the screen skips the step that reads the kept "
                "time. "
                f"{_feature('vv5_fix_vanilla_bugs')}: the screen shows the kept hours, for a village that solved it "
                "before the patch too.", VERIFIED_C))),
        Entry(PUZZLE, "The Knowing Totem", "villagers dismantle it (\"Dismantling the Knowing Totem\")", (
            # The catch-up test 0x46C75E.
            "opens the lab: while catching up, research is done only once it is down; the second "
            "collectible set (the lab gear) can appear only from then on; The Pesky Critter island event becomes "
            "possible."), VERIFIED_C,
              # CResearchTotemPuzzle 0x43C360: +1 at +8, solved at 12 (0x43C377).
              (("It takes 12 dismantling actions: each one that reaches its end adds 1, and the totem falls at 12.",
                VERIFIED_C),)),
        Entry(PUZZLE, "The Hydroponic Farm", "30 points, from the aqueduct repair", (
            "the farm's crops are refilled to 800 every 40 age units (2 hours, 4 hours or 6 hours 40 minutes of "
            "real-life play on Fast, Normal or Slow) and a harvest gives 10, 7 or 4 food (7 while catching up), before "
            # The +80 Faith at 0x439E35.
            "Food Mastery; Hand of Bloom on the field fills the crops at once; solving it adds 80 Faith to the Heathen "
            "Master Farmer; the Army Ants!, Aphid Infestation! and The River Breaks Its Banks events "
            "become possible. The Earthquake takes 1 of the 30 points from an unfinished farm."), VERIFIED_E,
              # The Research master test 0x46BE38.  CHydroFarm's work event 0x439DF0 calls 0x43AF80(5), which adds 1 to
              # the farm's progress (0x43AF96) and solves it at its threshold (30, table 0x51DF30); nothing else adds.
              (("The repair is \"Directing aqueduct repair\", which only a master of Research (88 or more) is kept on, "
                "and \"Repairing aqueduct\"; each repair step at the farm that reaches its end adds 1 point, so it "
                "takes 30.", VERIFIED_C),)),
        Entry(PUZZLE, "The Buried Mausoleum", "villagers restore it (\"Restoring the mausoleum\")", (
            # The burial pick 0x46F130; the Earthquake's +50 at 0x43C9C0.
            "the dead are buried from then on: with a body waiting, an idle villager buries it 25% of the time, and "
            "one with Healing 50 or more 70% of the rest. The Earthquake adds 50 of the 1,000 restoring points it "
            "needs."), VERIFIED_C),
        # CBuildingTotemPuzzle 0x4332A0 (work event, 0x46D9F5): +1 at +8, solved at 40 (0x4332B7).  The work
        # dispatcher offers "Restoring the mausoleum" while catching up only with it solved (0x46C3FF..0x46C415); live
        # it does not test it.
        Entry(PUZZLE, "The Blocking Totem", "40 dismantling actions (\"Dismantling the Blocking Totem\")", (
            "each action that reaches its end adds 1, and the totem falls at 40. Solved, villagers also restore the "
            "mausoleum while the game catches up time away; in play they can restore it with the totem still "
            "standing (the game's tip says the mausoleum can then be dug out safely)."), VERIFIED_C),
        # CChildrensTotemPuzzle: the work event 0x46D17C sets the count of villagers in action 0x9F (0x4717A0) into
        # 0x4335A0; at 6 a 5-second real-clock wait starts, and the update 0x4335D0 solves it when it is passed.
        Entry(PUZZLE, "The Hollow Totem", "six village children squeezing into it at once (\"Squeezing into the "
                                          "Hollow Totem\")", (
            "when six children are squeezing into it at the same moment, it breaks 5 real-life seconds later "
            "(real time)."), VERIFIED_C,
              # The walk-map flag 0x478855 -> 0x478240(0x56, solved ? 0 : 1) -> 0x477900 writes bit 0 of every cell of
              # area 0x56, the walkability grid's "blocked" bit (docs/improved-pathfinding.md: VV3-VV5, bit 0).
              (("The game's tip says the lake becomes the believers'. In the code, one area of the island's ground "
                "(the one the tip means) is marked closed to the villagers' walking until the totem falls; solving it "
                "opens that ground, so villagers can walk there.", VERIFIED_C),)),
        # CConvertMasterBuilderPuzzle: the drop 0x4379D0 (area 0x20) needs no structure up and the Heathen Master
        # Builder (role 14) standing at the build-off spot (x 501-851, y 2141-2354); the believer does 0xAD (events
        # 0x39..0x36, the tribe's structure 0x18..0x15) while the Heathen does 0xB0 (0x3D..0x3A, his 0x1C..0x19).
        # At his last stage (0x46D5BA) the tribe's last stage shown -> 0xB1 "The heathen is impressed" -> event 0x3E:
        # Faith set to 25 + rand(35) (0x467F90) and puzzle 9 +1 (solved); otherwise 0xB2 "...not impressed" -> 0x3F.
        Entry(PUZZLE, "The Heathen Builder", "a build-off with the Heathen Master Builder", (
            "drop a villager on the build-off spot while the Heathen Master Builder stands there: the villager and the "
            "Heathen each build their own structure in four stages, at the same time. If the villager's is finished "
            "when the Heathen finishes his, \"The heathen is impressed\": his Faith is set to 25 to 59 (each equally "
            "likely), so he joins the tribe, and the puzzle is solved; otherwise \"The heathen is not impressed\" and "
            "it can be tried again."), VERIFIED_C),
        Entry(PUZZLE, "The Lake", "2 points", (
            "1 point from a Tempest cast while The Lake has none and the weather level is above 50 (it comes 120 "
            # The points 0x43C7E0, 0x4233DD; the fish 0x46D790.
            "real-life seconds later, real time), 1 from Revive cast on the dry lake bed. Solved, the lake has fish: a "
            "fishing trip gives 4 food a fish, before Food Mastery, and nothing runs out."),
         VERIFIED_E),
        Entry(PUZZLE, "The Pain Totem", "a Lightning Strike on it, then villagers take it down", (
            # The strike's window 0x43A0C0; the healers' studying 0x46CD24.
            "villagers work on taking it down only during the 75 real-life seconds (real time) after each strike on "
            "it. Solved, healers with nobody to cure study medicine on their own."), VERIFIED_E),
        # CRainbowTotemPuzzle 0x43BD70 (work event, 0x46D9E2): +1 at +0x4C, solved at 30 (0x43BD8B).
        Entry(PUZZLE, "The Rainbow Totem", "villagers put three dyes in the pools and dismantle it", (
            "the dismantling takes 30 actions: each one that reaches its end adds 1, and the totem falls at 30."),
         VERIFIED_C,
              # The walk-map flag 0x478899 -> 0x478240(0x72, solved ? 0 : 1): bit 0 ("blocked") of area 0x72's cells.
              (("The game's tip says the warm springs become the villagers'. In the code, one area of the island's "
                "ground (the one the tip means) is marked closed to the villagers' walking until the totem falls; "
                "solving it opens that ground, so villagers can walk there.", VERIFIED_C),)),
        # CConvertMasterScientistPuzzle: the drop 0x438250 (area 0x1F) starts 0xAC "Attempting the proof" (Learning
        # 2 checked at 0x4382CE); its end (0x43815B) compares Research (+0x1C68) with 88.0: 88 or more queues event
        # 0x32 (the Heathen 0xE4 "Celebrating the solution!"), less 0x33 (0xE3 "Examining the proposed solution").
        # 0xE4's event 0x35 (0x46D2A8): Faith +30 (0x468020) and, with Faith above 0, puzzle 13 solved.
        Entry(PUZZLE, "The Heathen Scientist", "a proof the Heathen Master Scientist examines", (
            "drop a villager on the drawing board (\"Attempting the proof\") while the Heathen Master Scientist "
            "watches. With Research 88 or more the proof is right: the Heathen celebrates the solution, gains 30 "
            "Faith, and once his Faith is above 0 he joins the tribe and the puzzle is solved. With less, he only "
            "examines it and nothing changes."), VERIFIED_C),
        Entry(PUZZLE, "The Tribute Statue", "three building stages", (
            f"each stage raises the Divine Energy cap: +50 at the first, +50 more at the second, +100 once solved; "
            f"each age unit every believer gains 1 Faith {p(10)} of the time at the first stage, {p(20)} at the second "
            # The stages' tests 0x432350; Honoring offered from the first stage at 0x46CDB6.
            f"and {p(30)} once solved. The second stage needs Construction and Spirituality both at 2 or more, the "
            "third both at 3. From the first stage villagers choose Honoring as a job."),
         VERIFIED_E,
              # Work event 40 at 0x46DA16 (+1 through the clamped adder 0x424F80): the work-event step 0x474EF0 is
              # queued at 58 places, none with 40; polishing (action 0x9D, 0x455020) queues Building practice
              # 0x474780(4) but no work event. Fix Vanilla Bugs queues event 40 after that practice (0x455109).
              (("The game's tip says polishing the finished statue gives energy and building skill, and the game has "
                "a step that adds 1 Divine Energy for it, but in the normal game no action ever asks for that step, so "
                "\"Polishing the statue\" trains Building and gives no Divine Energy. "
                f"{_feature('vv5_fix_vanilla_bugs')}: each polish also adds 1 Divine Energy, never above the "
                "Divine Energy cap.", VERIFIED_C),
               (f"{_feature('vv5_statue_polishing_or_honoring')}: a villager dropped on the finished statue polishes it "
                "or Honors, 50% each, whatever their skills; one who carries the job on alone keeps the 50/50 only when "
                "checked on that skill, and anyone else 14% of the time.", VERIFIED_C),
               # The statue's area 0x18, handler 0x479560 (permission 0: 0x4794F1 turns children and expecting
               # mothers away); its drop case 0x47969C: 0x432350 -> 0x95, solved -> 0x9D, else 0x1F (0x47971D).
               ("Dropping an adult on the statue (children and nursing mothers cannot be dropped on it): while a "
                "stage can be worked on, \"Building a statue\"; once solved, \"Polishing the statue\"; in between -- "
                "carved to its first or second stage, the next stage waiting for Construction and Spirituality -- the "
                "villager is \"Confused\".", VERIFIED_C),
               # native/vvfp_statue_honoring: 0x479726's push 0x1F, the stage +8 of 0x51D950 at 1 or 2 (0x46CDC6).
               (f"{_feature(STATUE_HONORING)}: in that in-between case a believer Honors instead 1 time in 2 (the "
                "patcher's own roll, never the game's), the game's own Honoring with its Devotion practice and Divine "
                "Energy; otherwise Confused as before.", VERIFIED_C),
               # native/vvfp_statue_polishing: the job dispatcher 0x46C540's Building list (0x46CAE2), option 13 ->
               # behaviour 0x9D at 0x46CAF2; finished = 0x43AE80(14); Rocks 0x0F kept on 16 in 100.
               ("In the normal game nobody polishes the finished statue unless you drop them on it. "
                f"{_feature(STATUE_POLISHING)}: once it is finished, an adult believer going to practice Building "
                "may choose \"Polishing the statue\" on their own, as one more choice beside the huts and projects "
                "there are to build (the game picks among them evenly), or instead of doing nothing when there is "
                "nothing left to build. It is the game's own polishing with its Building practice. A villager who "
                "dislikes Rocks keeps the choice only 16 times in 100. With "
                f"{_feature('vv5_fix_vanilla_bugs')}, each polish also gives +1 Divine Energy (the game's work event "
                "40, as its tip says; in the normal game it gives none). With "
                f"{_feature('vv5_heathen_tribe_evolution')}, Heathens practicing Building may visit the finished "
                "statue too (look only, shown as \"Practicing Building\").", VERIFIED_C))),
        Entry(PUZZLE, "The Blind Totem", "villagers make and install a golden eye (panning, smelting, installing)", (
            "until it is solved no God power can be cast on the island's north-east corner (world x past 1,815 and y "
            "above 445): the game says \"Your vision and power are blocked here!\""), VERIFIED_E,  # 0x4234C8
              # The totem's area 0x2D, handler 0x434520: its hover case (message 1, 0x434554) showed nothing; the
              # game's own 0x256 eSayTotemNeedsEye / 0x257 eSayTotemShinyEye were never used.
              ((f"A villager held over the other totems says something (\"The Hungry Totem should be torn down.\", "
                "and once one is down \"{name} sees the remnants of a totem.\"), but over The Blind Totem the game "
                f"says nothing. {_feature('vv5_fix_vanilla_bugs')}: it says the game's own unused lines, \"The "
                "totem is missing its eye.\" until it is solved and \"The totem has a shiny eye!\" after. Dropping a "
                "villager on it or clicking it says \"It's missing its eye\" until it is solved, in both.",
                VERIFIED_C),)),
        Entry(PUZZLE, "The Heathen Chief", "four necklace pieces brought to the Chief", (
            "the Heathen Chief's Faith is set to 100, so the Chief joins the tribe."), VERIFIED_E,  # 0x4360EE
              # CConvertHeathenChiefPuzzle registers four drop places (0x436CEE..0x436D1E): areas 0x26 (farmer's,
              # needs puzzle 5), 0x27 (scientist's, puzzle 13), 0x28 (doctor's, puzzle 1), 0x29 (builder's, puzzle 9),
              # each only while puzzle 16 is unsolved; the actions 0xB9..0xBC pick the piece up, 0xBD assembles.
              (("The pieces are the scientist's, the doctor's, the farmer's and the builder's (the game's own action "
                "names). Each lies at its own place on the island and can be picked up only once its Heathen master "
                "has joined: the farmer's after The Hydroponic Farm, the doctor's after The Sick Heathen, the "
                "builder's after The Heathen Builder and the scientist's after The Heathen Scientist (before that "
                "the villager only \"sees a piece of a necklace\").", VERIFIED_C),)),
        Entry(PUZZLE, "The Heathen Parent", "convert the Heathen Mommy", (
            f"{_feature('vv5_heathen_mommy_puzzle')} only: a new village's Heathen Mommy carries one baby, and solving "
            # Her Faith set at 0x43979C; the Puzzles screen's count 0x44974C.
            "her puzzle sets her Faith to 50 to 59, each equally likely, which brings her into the tribe; it is the "
            "17th puzzle on the Puzzles screen. Without the patch the Puzzles screen stops after puzzle 16."),
         VERIFIED_E),
    ]


# ---------------------------------------------------------------------------
# Buildings, repairs and upgrades
# ---------------------------------------------------------------------------

def _building_entries() -> list[Entry]:
    # The builders' site test 0x46C791-0x46CA80; the points added one at a time at 0x434D9B.
    build = ("Builders only work on a site that already has some progress (more than 1%), so the player drops the "
             "first builder on it; every successful Building skill check adds the points one at a time.")
    h1, h2, h3 = (BUILDING_CLASSES[n] for n in (19, 20, 21))
    clothing, shack, nursery = (BUILDING_CLASSES[n] for n in (22, 23, 24))
    return [
        Entry(BUILDING, "Hut 1", f"{h1[2]:,} points, {h1[3]} a successful build action ({_actions(h1[2], h1[3])} "
                                 "actions)", (
            # The room check 0x472C74.
            "the tribe can grow to 10 believers or more (the babies they carry counted) only with it built: without "
            "it a pregnancy is refused at 10 to 16 believers. " + build), VERIFIED_C),
        Entry(BUILDING, "Hut 2", f"{h2[2]:,} points, {h2[3]} a successful build action ({_actions(h2[2], h2[3])} "
                                 "actions)", (
            # The room check 0x472C65; the reveal 0x4356FC.
            "needed for 17 believers or more; its site appears only at Construction 2."),
         VERIFIED_C),
        Entry(BUILDING, "Hut 3", f"{h3[2]:,} points, {h3[3]} a successful build action ({_actions(h3[2], h3[3]):,} "
                                 "actions)", (
            # The room check 0x472C56, the limit 0x472BDC; the reveal 0x43576C.
            "needed for 35 believers or more; its site appears only at Construction 3. The overall limit is 90 "
            "believers, 95 with one collection completed, 105 with both."), VERIFIED_C),
        Entry(BUILDING, "The Clothing Hut", f"{clothing[2]:,} points, {clothing[3]} a successful build action "
                                            f"({_actions(clothing[2], clothing[3])} actions)", (
            "its site appears at Science 2. Built, a villager dropped on it changes clothes (its own entry)."),
         VERIFIED_C),  # the reveal 0x4357FC
        Entry(BUILDING, "The Love Shack", f"{shack[2]:,} points, {shack[3]} a successful build action "
                                          f"({_actions(shack[2], shack[3])} actions)", (
            "no baby is conceived in play until it is built: the embrace is refused without it. Time away does not "
            "need it (see Time away (catch-up))."), VERIFIED_C),  # the embrace's test 0x468A69
        Entry(BUILDING, "The Nursery School", f"{nursery[2]:,} points, {nursery[3]} a successful build action "
                                              f"({_actions(nursery[2], nursery[3])} actions)", (
            # The reveal 0x4358BC; the teacher 0x43A990, 0x43AA06; the fifth 0x425FDF.
            "its site appears at Learning 3. Built, a villager dropped on it with at least 3 of the six skills at 50 or "
            "more becomes the teacher, and every age unit the teacher's lesson raises every child's skills, Heathen "
            "children included: a lesson spread over all six skills gives each a fifth of the lesson, six fifths in "
            "all; the rule is under Tech points and effects. A nursing mother dropped on it is refused (\"Nursing "
            "mothers don't work while they are caring for an infant.\"), and a teacher who becomes a mother keeps "
            "teaching (also under Tech points and effects)."),
         VERIFIED_C,
              ((f"{_feature('vv5_vv4_nursery_divisor_parity')}: a spread lesson gives each of the six skills a sixth, "
                "exactly one lesson in all; lessons on the strongest skill are unchanged.", VERIFIED_C),)),
        Entry(BUILDING, "The fire pit", "3 points, from \"Gathering dry grass\", \"Gathering firewood\" and \"Starting "
                                        "a fire\"", (
            "the Lightning Strike lights the built pit for 10, 20 or 33 hours 20 minutes of real-life play on Fast, "
            "Normal or Slow. While it burns a believer who fails the health check gets a second roll (see Chances) and "
            "a research success gives 1 more tech point 10.01% of the time; the Cold Snap island event puts it out."),
         VERIFIED_E,
              # CFirePit's put-down handler 0x439100 (area type 1): item 4 (firewood) +1 once (byte +5), item 15
              # (dry grass, carried by "Gathering dry grass" 0x45AF83) +1 once (byte +4), an empty hand with both in +1
              # (0x4391A3); "Starting a fire" ends with the build step 0x474FC0(0x12) -> slot 10 0x438D40 (+1 while
              # unsolved).  Each +1 is 0x43AF80(18).
              (("\"Gathering firewood\" gives the first point when its wood is put in the pit, \"Gathering dry "
                "grass\" the second when its grass is put in (each counts once), and \"Starting a fire\" with both in "
                "gives the third.", VERIFIED_C),)),
        Entry(BUILDING, "Fixing a hut (the repair)", "free; a builder's own job", (
            # Offered at 0x46C9E6; the 70% at 0x463F47.
            "offered only once Huts 1 to 3 and the Clothing Hut are all built: the builder examines one of the three "
            "huts, picked at random, and fixes it 70% of the time; the fix ends with a Building skill check that "
            "trains Building."), VERIFIED_C,
              ((f"{_feature('vv5_builders_fix_huts')}: about three times in four a builder builds first, and with no "
                "project to work on examines and fixes a built hut even before every hut stands.", VERIFIED_C),
               (f"{_feature('vv5_builders_and_healers_work_first')}: farmers, researchers, healers, builders and "
                "devotees try their own work first about three times in four (devotees while you play only without "
                "Easier Devotee Training), once that skill is above 5; the game's \"untrained\" mark is turned off, so "
                "a believer never dropped on a job works on their own too, as in Virtual Villagers 1-3.",
                VERIFIED_C))),
    ]


# ---------------------------------------------------------------------------
# Items: mushrooms, collectibles, clothes
# ---------------------------------------------------------------------------

def _item_entries() -> list[Entry]:
    return [
        Entry(ITEM, "Brown mushroom", "appears on the island at random, see Mushrooms", (
            "6 food (9 at Food Mastery 2, 12 at 3) when it reaches the food bin, counted in Mushrooms Found. 92% of "
            "the mushrooms that appear are brown; an unpicked one is gone after 1 minute 30 seconds (real time, the same at every speed) of real-life "
            "time."), VERIFIED_E),
        Entry(ITEM, "Red (rare) mushroom", "appears on the island at random, see Mushrooms", (
            "35 food (52 at Food Mastery 2, 70 at 3), 8% of the mushrooms that appear."), VERIFIED_E,
              ((f"{_feature('vv5_super_secret_golden_mushroom')}: 1 in 1,000,000 random brown or red mushrooms is a "
                "Golden Mushroom worth 100 food, counted as a mushroom.", VERIFIED_E),
               # The row NOPs the reservation jne 0x413E5F of the drop hit-test 0x413E40; emulated on the stock and
               # the rendered bytes in tests/test_everyone_collects.py; the pickup returns 1 after the item is gone
               # and the award depends only on the carried id (that test's reading).
               (f"{_feature('vv5_everyone_collects_like_vv1')}: several children dropped on one mushroom or collectible "
                "each pick it up, so it is counted and paid once for each.", VERIFIED_C),
               # vf0 0x413DC0 removes the nearest item of the carried id within distance squared 0xF4240 (1,000
               # pixels); Fix Vanilla Bugs' "VVFP Exact Pickups.dll" removes the slot the drop 0x413E40 chose
               # (vtable 0x4974F8, tests/test_duplicate_pickups.py).
               (f"{_feature('vv5_fix_vanilla_bugs')}: with several children on one mushroom or collectible, each "
                "takes only the item it was dropped on, and every other item stays, however close it lies; in the "
                "normal game each child after the first takes the nearest "
                "other item of the same kind off the island (up to 1,000 pixels away), with no food or count for it "
                "-- the other red mushrooms after a Hand of Bloom, say.", VERIFIED_C),
               # The release listener 0x4146B0: 0x4146E6 ja becomes jmp 0x414713, past the three place tests
               # (vv5_collectibles_stay_collected).
               (f"{_feature('vv5_collectibles_stay_collected')}: a mushroom, relic or lab gear piece a child has "
                "picked up counts wherever the child puts it down, once, not only at its own place (the food bin, "
                "the relic spot, the lab).", VERIFIED_C),
               # The drop's calls 0x413700 / 0x41371A (data/builds.json vv5_adult_confused).
               (f"{_feature('vv5_adult_confused')}: a villager of 14 or more dropped on a mushroom, relic or lab gear "
                "piece does the game's own Confused action and the status line says \"Only children can see and "
                "pick up mushrooms.\" or \"Only children can see and pick up collectibles.\" (in the normal game "
                "the grown-up just stands there).", VERIFIED_C))),
        Entry(ITEM, "Relics (the first collectible set, 24 pieces)", "appear on the island at random, 82% common, 13% "
                                                                     "uncommon, 5% rare; see Collectibles", (
            "each piece owned raises the Divine Energy cap by 3 while the set is incomplete (69 with 23 pieces); all "
            "24 give a flat +90. A piece found again gives 10, 50 or 150 Divine Energy by rarity. Completing the set "
            "raises the believers' limit by 5 (90 to 95; 105 with both sets)."), VERIFIED_E),
        Entry(ITEM, "Lab gear (the second collectible set, 24 pieces)", "appear at random only once the Knowing Totem "
                                                                        "is down", (
            "every successful research session gives 0 to (half the pieces owned, less 1) more tech points, each "
            "equally likely (0 to 11 with all 24). A piece found again gives 100, 250 or 1,500 tech points by rarity. "
            "Completing the set raises the believers' limit by 5. Once the Knowing Totem is down, half of the "
            "collectibles that appear are from each set."), VERIFIED_E,
              # The bonus 0x46DE5F: 12 with all 24 pieces, else 0 (scripts/build_science_collectibles_complete_features.py;
              # emulated in tests/test_science_collectibles_complete.py).
              ((f"{_feature('vv5_science_collectibles_complete')}: the pieces add nothing to research until all 24 "
                "are found; with all 24, 0 to 11 more as in the normal game. A piece found again still gives 100, 250 "
                "or 1,500 tech points, and completing the set still raises the believers' limit by 5.", VERIFIED_C),)),
        Entry(ITEM, "A change of clothes", "5,000 tech points, at the built Clothing Hut", (
            # Work event 90, queued at 0x45CF5F, takes the 5,000 at 0x46CEC7; the chooser steps the body 0 to 28
            # (0x419CE0); its fourth button returns the 5,000 (0x419E77); too few points at 0x46CE93.
            "changing clothes takes 5,000 tech points and opens the outfit chooser: its arrows step the villager's "
            "body through the game's 29 outfits (0 to 28); one of its buttons puts the old outfit back and returns "
            "the 5,000. With fewer than 5,000 tech points the villager is \"Confused\" and nothing is spent."),
         VERIFIED_C),
        # The same snack as The Tree of Life's (0x46438D there), found in New Believers 2026-10-27: the "Eating" action
        # 0x457D30 (registered as action 0x33 at 0x4641AF; its name, string 0x4C4) queues work event 0x57 (0x457DBB),
        # which the work-event dispatcher 0x46CE60 (table 0x46DEB0, entry 76) sends to 0x46CEF6.
        Entry(ITEM, "A snack at the food bin", "free; a villager who goes \"Eating\"", (
            # The health test 0x46CEFC, the food test 0x46CF09, the roll 0x46CF16..0x46CF35 (rand(100) < 50), the
            # food taken 0x46CF48 through the food adder 0x41EB40.
            "a villager below 100 health while the food bin holds food regains 1 health 50% of the time, and the bin "
            "loses 1 food either way."), VERIFIED_C),
        Entry(ITEM, "Tech points", "how they are earned", (
            "research (Science level 1 to 3 above), the lab gear, the fire, duplicate lab gear and island events; "
            "they are spent on the technologies and a change of clothes."), VERIFIED_E),
    ]


# ---------------------------------------------------------------------------
# The patcher's upgrades and cheats (Origins, Story / Cheat Upgrades)
# ---------------------------------------------------------------------------

# (row as the menu shows it, stock price) -- native/vv5_task9_origins/vv5_task9_origins.c action_cost, and
# scripts/build_vv5_task9_native_actions.py for the three village events.
ORIGINS_TECH = (
    ("Time Warp", 50_000, "the village moves on 12, 6 or 3 villager years on Fast, Normal or Slow speed (one 12-hour "
                          "real-life clock jump on Fast or Normal, 10 hours on Slow), each villager's age credited as "
                          "the game's ageing does; refused, nothing spent, while paused or with nobody alive."),
    ("Island Event", 30_000, "makes the next island event due now; the game picks it as usual. One at a time: refused, "
                             "nothing spent, while an Island Event or Barrel of Babies is waiting."),
    ("Barrel of Babies", 75_000, "after the Tech screen closes, the game's Barrel O' Babies! event comes (up to 3 "
                                 "children). Refused, nothing spent, without room for 3 more villagers."),
    ("Tech Point Doubler", 500_000, "doubles every tech point research earns (the base, the lab gear bonus and the "
                                    "fire's +1) and duplicate lab gear; island events, rewards, purchases and cheats "
                                    "are not doubled. Removable for free (no refund) and buyable again; not sold with "
                                    "256 Villagers (Experimental)."),
    # The whitelist: noni, crops, lake fish, the mushroom pickup and the food jobs inherited from VV4.
    ("Food Point Doubler", 500_000, "doubles the food gathered from food sources, after Food Mastery: noni picks, "
                                    "crop harvests, lake fishing and mushrooms; island events, rewards, purchases and "
                                    "cheats are not doubled. Removable for free (no refund) and buyable again; not "
                                    "sold with 256 Villagers (Experimental)."),
    ("Full Heal / Cure All", 30_000, "every living believer is cured of sickness and set to 100 health; each cure "
                                     "counts in People Cured. Heathens are skipped."),
    ("Complete All Collections", 1_000_000, "marks all 48 collectibles found and earns the collection goals still "
                                            "open (the relics, the science items, Master Collector)."),
    ("Reset All Collections", 1_000_000, "clears all 48 collectibles."),
    ("Grant Running to All Villagers", 1_000_000, "every living believer likes running (a free like slot is needed; a "
                                                  "dislike of running is removed)."),
    ("Grant Full Mastery to All Villagers", 1_000_000, "every living believer's six skills are set to 100."),
    ("All Villagers are Exactly 18", 1_000_000, "every living believer is set to 18 years (360 age units)."),
    ("Equal Division of Labor (Includes Parenting)", 1_000_000, "every living believer's job checkmark is shared out "
                                                                 "evenly over the six jobs, men and women each."),
    ("Equal Division of Labor (No Parenting)", 1_000_000, "the same over five jobs, Parenting left out."),
    ("Change Appearance for All", 450_000, "the heads, bodies and masks chosen (by sex, for the whole village, or a "
                                           "mask spread) are written to every active villager at once; charged only "
                                           "when at least one villager changes."),
    ("Clear All Skill Preferences", 500_000, "every living believer's job checkmark is cleared."),
    ("Check Highest Skill (Includes Parenting)", 1_000_000, "every living believer's job checkmark is set to their "
                                                            "highest skill."),
    ("Check Highest Skill (No Parenting)", 1_000_000, "the same, Parenting left out."),
)
ORIGINS_DETAILS = (
    ("Grant Youth", 50_000, "the chosen believer is 35 villager years younger (700 age units), but no younger than 5 "
                            "(100 age units)."),
    ("Grant Full Mastery", 100_000, "the chosen believer's six skills are set to 100."),
    ("Grant Running", 40_000, "the chosen believer likes running; refused, nothing spent, when all three like slots "
                              "are full."),
    ("Set Age to 18", 50_000, "the chosen believer is set to 18 years (360 age units)."),
    ("Change Appearance", 5_000, "the chosen villager's head, body and Heathen mask."),
)


NO_CHANGE_CHECK = frozenset({"Time Warp", "Island Event", "Barrel of Babies", "Tech Point Doubler",
                             "Food Point Doubler"})


def _patcher_entries() -> list[Entry]:
    lead = _feature(ORIGINS)
    out = []
    for screen, rows in (("the Tech screen's Upgrades", ORIGINS_TECH), ("the Villager Details screen's Upgrades",
                                                                       ORIGINS_DETAILS)):
        for name, price, effect in rows:
            subs = ()
            if name == "Barrel of Babies":
                # The selector body (scripts/build_vv5_origins_feature.py BARREL_SELECTOR_BODY_REPAIRED: mov esi, 26)
                # picks event 26 of the event table 0x4DC850; tests/test_vv5_barrel_event_index.py re-derives it.
                subs = (("The purchase brings the believers' Barrel O' Babies! (the game's event 26), not the "
                         "Heathens' one.", VERIFIED_C),)
            unchanged = "" if name in NO_CHANGE_CHECK else " Nothing is spent when nothing would change."
            out.append(Entry(PATCHER, name, f"{price:,} tech points", (
                f"{lead}: on {screen}: {effect}{unchanged}"), VERIFIED_C, subs))
    out.append(Entry(PATCHER, "Story / Cheat Upgrades", "0 tech points", (
        f"{_feature(STORY)}: every Origins upgrade above costs 0 tech points, and the Tech screen's Upgrades add Choose "
        "Time Skip Amount (1 to 72 villager years, run as Time Warps one after another), Pick Island Event (the chosen "
        "event happens if its own condition holds, with the game's odds) and Custom Island Event."), VERIFIED_C,
        ((f"{_feature(STORY_COST)}: the Origins upgrades keep their prices, Pick Island Event and Custom Island Event "
          "cost 30,000 tech points each, and Choose Time Skip Amount 50,000, taken once when the skip starts; ticking "
          "Story / Cheat Upgrades ticks this too. A paid Pick Island Event that never comes (it could not happen "
          "when it was due, did not come within ten minutes, or could not be put back when the village was loaded "
          "again) gives back exactly the tech points it cost, once.", VERIFIED_C),)))
    return out


ENTRIES: tuple[Entry, ...] = ()


def entries() -> tuple[Entry, ...]:
    """Every entry, in the page's order: technologies, God powers, puzzles, buildings, items, the patcher's upgrades."""
    global ENTRIES
    if not ENTRIES:
        ENTRIES = tuple(_tech_entries() + _power_entries() + _puzzle_entries() + _building_entries()
                        + _item_entries() + _patcher_entries())
    return ENTRIES


def item_facts(village: gm.Village | None = None) -> list[gm.Fact]:
    """The group's lines: each entry a bullet ("<name> (<cost>): <effect>"), its sub-lines indented under it.  The
    general rules only: nothing here is read from a save (`village` is accepted for the page's wiring)."""
    out: list[gm.Fact] = []
    for entry in entries():
        out.append(gm.Fact(ITEMS_GROUP, f"{entry.name} ({entry.cost}): {entry.text}", entry.verified))
        for text, verified in entry.subs:
            out.append(gm.Fact(ITEMS_GROUP, text, verified, sub=True))
    return out
