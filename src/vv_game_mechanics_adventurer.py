"""The Aspiring Adventurer in the Game Mechanics pages' island events (all five games; the owner, 2026-11-12).

One Event per game, shown only when the exe has the patch (vvN_more_island_events).  Every number comes from
src/vv_aspiring_adventurer.py, the same source the companion's words and the tests use; the companion
(native/vvfp_more_island_events/adv_core.inc) rolls exactly these odds with the game's own random routine.
"""
from __future__ import annotations

import vv_aspiring_adventurer as adv
import vv_cave_explorers as cave
import vv_the_climb as climb
import vv_troubling_signs as ts
import vv_diving_for_treasure as dt
import vv_playful_dolphins as dp
import vv_mysterious_mask as mm
from vv_game_mechanics_events import Event, Line

TITLE = adv.TITLE

NOT_SPECIAL = {
    1: "not the Golden Child",
    2: "not an Esteemed Elder's totem statue",
    3: "not the Tribal Chief",
    4: "not a body or a ghost",
    5: "a believer (never a Heathen), not the chief, the Retired Chief or another of the special roles the game's own "
       "picker skips, and not a Reanimated spirit",
}
# The owner's protected villagers (2026-11-13; native/vvfp_more_island_events/adv_core.inc adv_is_protected): never
# picked by any of these events, whatever the role.
PROTECTED = {
    1: "the Golden Child",
    2: "an Esteemed Elder's totem statue",
    3: "the Tribal Chief",
    4: "a body or a ghost",
    5: "a Reanimated spirit, and the chief, the Retired Chief and the other roles the game's own island events never "
       "pick",
}


def never_picked(game: int) -> str:
    """The owner's protected villagers in plain words (the same for every role of every event of the game)."""
    return (f"Never picked, in any role (the owner's protected villagers): a nursing mother or father, "
            f"{PROTECTED[game]}, and anyone the game's own island events never pick. Everyone else may be picked "
            "(titles, Esteemed Elders who are not statues, founders and the like included).")
# Story / Cheat Upgrades replaces a natural island event with one of the patcher's events this often, percent; below
# this population an event one of whose endings can take more than REPLACE_MAX_GONE villagers stays out of that draw:
# SC_REPLACE_PERCENT, SC_MIN_POPULATION and SC_MAX_GONE in native/vvfp_story_upgrades/story_collection.inc
# (tests/test_more_island_events_stock_odds.py keeps them equal; the owner, 2026-11-15 and 2026-11-27).  The chance is
# the player's slider since 2026-12-05 (the owner: "Slider, 50% in OD"): REPLACE_PERCENT unless moved,
# REPLACE_OWNERS_PERCENT in Owner's Defaults (vv_fun_patcher EVENT_REPLACE_DEFAULT / EVENT_REPLACE_OWNERS_DEFAULT).
REPLACE_PERCENT = 30                # one roll in 100 each time, unless the slider is moved (SC_REPLACE_PERCENT)
REPLACE_OWNERS_PERCENT = 50         # Owner's Defaults
REPLACE_MIN_POPULATION = 61         # below it the casualty limit holds (SC_MIN_POPULATION)
REPLACE_MAX_GONE = 2                # ... at most this many villagers killed or made to disappear (SC_MAX_GONE)


def replace_chance_words() -> str:
    """The replacement chance in plain words, after "each natural island event" (every page that states it)."""
    return (f"has a {REPLACE_PERCENT}% chance (the island event replacement chance, a slider in the More Island Events "
            f"and Creator row's Settings: 0 to 100%, {REPLACE_PERCENT}% unless moved, {REPLACE_OWNERS_PERCENT}% in "
            "Owner's Defaults)")


def casualty_limit_words() -> str:
    """The casualty limit in plain words (every page and row that states the rule says it this way)."""
    return (f"Every new event can come at any population, but while the village has fewer than {REPLACE_MIN_POPULATION} "
            f"villagers an event that can kill or make disappear more than {REPLACE_MAX_GONE} villagers in one of its "
            "endings is left out (a lost pregnancy counts as no one)")


def rare(game: int) -> str:
    """How every More Island Events event comes (the owner, 2026-11-14: the stock island events' chances never
    change; 2026-11-15: in a natural event's place; 2026-11-27: half of the natural events, at most 2 villagers
    taken below 61): never through the game's own draw, only in a natural event's place or through Pick Island
    Event."""
    return ("it never takes a share of the game's own draw: each natural island event "
            f"{replace_chance_words()} to be one of the patcher's new "
            "events instead (Story / Cheat Upgrades; the game's own event then does not come that time, and the game's "
            "own events keep their chances among themselves), never one of the village's two opening events and never while "
            "the village is in trouble (the game's own rescue rule -- a rescue event "
            "is never replaced -- food below 10 a villager, half the village sick, or fewer than 6 villagers of 14 "
            "or more); every new event that can happen then is equally likely (with the Isola Grand Event "
            "Collection installed too, its events are drawn with More Island Events', each as likely as any other), "
            "and when none can, the game's own event comes; " + casualty_limit_words()[0].lower()
            + casualty_limit_words()[1:] + "; Pick Island Event can also pick it")


HOW = {
    1: "one of the villager encounters (the two-choice island events) when it comes; never the village's first "
       "island event (always a visitor); " + rare(1),
    2: "a two-choice island event (family A) when it comes; never the village's first island event; " + rare(2),
    3: "an island event when it comes; " + rare(3),
    4: "an island event when it comes; " + rare(4),
    5: "an island event when it comes; " + rare(5),
}
REWARD = {
    1: "as drawn (scaled only with Island Events Scale ticked: below)",
    2: "times the game's own two-choice factor: x1 up to 25 villagers, x2 up to 50, x3 above",
    3: "times m, the game's own multiplier for its events (the villagers it counts, divided by 20, plus 1)",
    4: "as drawn (scaled only with Island Events Scale ticked: below)",
    5: "as drawn (scaled only with Island Events Scale ticked: below)",
}
FOOD_WRITER = {4: " (the game's own food writer then raises food by half at Food Mastery level 2 and doubles it at "
                  "level 3, as for its own events)",
               5: " (the game's own food writer then raises food by half at Food Mastery level 2 and doubles it at "
                  "level 3, as for its own events)"}


def reward_line(game: int) -> str:
    """The Aspiring Adventurer's reward in plain words (the owner, 2026-11-12: a random award, scaling)."""
    return (f"The reward is a random amount, each equally likely: {adv.award_words(game, 'food')} for the meat, "
            f"{adv.award_words(game, 'tech')} for the chest -- from the smallest to the largest food or tech-point "
            "gain of the game's own island events -- given only in A1, A5 and A8 through the game's own food or tech "
            f"writer{FOOD_WRITER.get(game, '')}, {REWARD[game]}.")
JOINS = {
    5: "becomes a Heathen through the game's own conversion (\"...joined the Isolans' tribe\" with Guardians of Isola, "
       "\"...the heathens' tribe\" without)",
}


def _pct(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text + "%"


def adventurer_event(game: int) -> Event:
    feature = f"vv{game}_more_island_events"
    who = "alive and present, 14 villager years or more, not nursing a baby (mother or father)"
    if NOT_SPECIAL[game]:
        who += ", " + NOT_SPECIAL[game]
    chances = adv.outcome_chances()
    a, b = chances["A"], chances["B"]
    joins = JOINS.get(game, "joins another tribe: gone for good, no grave")
    subs = [
        f"Who: the adventurer is drawn from the villagers who are {who}, each equally likely; the friend of ending A8 "
        "is drawn the same way from the others (never the adventurer). The event needs two such villagers, so in "
        "play the friend always exists and A8 is always possible.",
        never_picked(game),
        "\"Go Investigate!\" (one popup with the opening and the find, then one with the ending): the find is a pile "
        "of dirt 50%, meat 25% (a food award) or a golden chest of artifacts 25% (a tech-point award); then 50% a "
        "surviving ending and 50% a deadly one, each equally likely within its half.",
        "After the dirt: A7 (home safe) 25%, A9 (laughs it off) 25%; A2, A3, A4, A6 12.5% each. After the meat or "
        "the chest: A1 (gets away), A5 (escapes the trap), A8 (a friend comes to help) 16.67% each (1 in 6), each "
        "with the reward; A2, A3, A4, A6 12.5% each, no reward.",
        f"Out of every investigation: A1 {_pct(a['A1'])}, A5 {_pct(a['A5'])}, A8 {_pct(a['A8'])} (each half with "
        f"food, half with tech points); A7 {_pct(a['A7'])}; A9 {_pct(a['A9'])}; A2 (the beast, dies, a grave) "
        f"{_pct(a['A2'])}; A3 (the beast, disappears, no grave) {_pct(a['A3'])}; A4 (the knife, dies, a grave) "
        f"{_pct(a['A4'])}; A6 (the knife, disappears, no grave) {_pct(a['A6'])}. In all: home safe 50% (12.5% with "
        "the food, 12.5% with the tech points, 25% with nothing), dies 25%, disappears 25%. The stranger of A4 and A6 "
        "is a man or a woman, 50% each.",
        "\"Stay on the Safe Path\" (one popup with the walk home; when lost, a second with the ending; after the "
        f"healers, a third): home safe {_pct(b['HOME'])}; lost {adv.LOST_PERCENT}%, then each of the six lost "
        "endings 1 in 6.",
        f"Lost ending 1, brought to the healers, then 1 in 3 each: dies, a grave ({_pct(b['H1'])}); a full recovery "
        f"({_pct(b['H2'])}); disabled -- health set to 10 to 50 (each equally likely) and now dislikes running "
        f"({_pct(b['H3'])}).",
        f"Lost ending 2 ({_pct(b['L2'])}): {joins}. Lost ending 3 ({_pct(b['L3'])}): the survivalist gains 20 to 30 "
        "points (each equally likely) in Farming, Building, Research or Healing (1 in 4 each), up to 100. Lost "
        f"endings 4 (a fallen tree) and 5 (a stony cliff), {_pct(b['L4'])} each: dies, a grave. Lost ending 6 "
        f"({_pct(b['L6'])}): disappears, no grave.",
        f"In all, staying on the path: home alive {_pct(b['HOME'] + b['L3'] + b['H2'] + b['H3'])}, dies "
        f"{_pct(b['H1'] + b['L4'] + b['L5'])}, disappears {_pct(b['L6'])}, "
        + ("becomes a Heathen " if game == 5 else "joins another tribe ") + f"{_pct(b['L2'])}.",
        reward_line(game),
        "A death is the game's own (\"Unknown causes\", as the game's own island events give; the body is buried and "
        "gets a grave); a disappearance takes the villager with no body and no grave, and the Deaths log records it "
        "as a disappearance. The effects wait for their own page: they come when the page that ends the ending's "
        "text is shown, and the Island Events log keeps one entry for the event, with the answer and every change.",
    ]
    if game in (1, 4, 5):
        subs.append(Line("With the patcher's \"Island Events Scale With Population (like The Lost Children)\" (in this "
                         "game): the reward is multiplied by k (1 up to 25 people, 2 up to 50, 3 above; see the rules "
                         "above).", only_with=f"vv{game}_island_events_scale_with_population"))
        subs.append(Line("With the patcher's \"Island Events Scale With Stored Food and Tech Points\" (in this "
                         "game): the reward gains a tenth of what is stored (see the rules above).",
                         only_with=f"vv{game}_island_events_scale_with_stored_amounts"))
    return Event(
        TITLE,
        f"needs at least two villagers who are {who}; {HOW[game]}; added by \"More Island Events\" (without it the "
        "event does not exist)",
        tuple(subs),
        only_with=feature,
    )


def cave_explorers_event() -> Event:
    """The Cave Explorers (A New Home only; the owner, 2026-11-12): every number from src/vv_cave_explorers.py, the
    rewards from src/vv_aspiring_adventurer.py's ranges; the companion (native/vvfp_more_island_events/cave_core.inc)
    rolls exactly these odds with the game's own random routine."""
    c = cave.outcome_chances()
    p, run, ret, keep = c["PROCEED"], c["RUN"], c["RETURN"], c["KEEP"]
    who = ("alive and present, 18 villager years or more, not nursing a baby (mother or father), not the Golden "
           "Child")
    subs = [
        f"Who: two villagers who are {who}, at most {cave.MAX_AGE_GAP_YEARS} villager years apart (name1 and name2: "
        "every such pair equally likely, either way round).",
        never_picked(1),
        "Three questions in a row in the encounter's own popup, each after its pages: \"Explore the Cave\" or "
        "\"Don't Explore\"; then \"Proceed Further\" or \"Stay Here\"; then, depending on the way, \"Run Towards the "
        "Left Path\" or \"Run Towards the Right Path\" (the same odds either way), or \"You're Right, I'll Return "
        "Them.\" or \"Curses Schmurses. I'm Keeping Them.\"",
        "After \"Don't Explore\" nothing happens.",
        f"After \"Proceed Further\", {_pct(p['A'])} a scream in the dark (A), {_pct(100 - p['A'])} a find (B). In A the "
        "one who screams is name1 or name2 (1 in 2) and what they felt one of four (1 in 4 each); then they run: "
        f"they argue {_pct(run['ARGUE'])} (nothing happens), they make up {_pct(run['MAKEUP'])} (nothing happens), "
        f"or the chasm {_pct(run['CHASM'])}: both disappear, gone for good, no grave and no food from the berries.",
        f"In B the finder is name1 or name2 (1 in 2) and the find is a map {cave.B_FINDS['FIND_MAP']}% (both leave "
        "for a strange place: they disappear, no grave), gold coins "
        f"{cave.B_FINDS['FIND_COINS']}% ({adv.award_words(1, 'tech')}), a treasure map "
        f"{cave.B_FINDS['FIND_TREASURE']}% (a huge award, three times: {adv.award_words(1, 'tech', 'huge')}) or "
        f"preserved food {cave.B_FINDS['FIND_FOOD']}% (a large award, twice: {adv.award_words(1, 'food', 'large')}). "
        f"Out of every \"Proceed Further\": the map {_pct(p['FIND_MAP'])}, the coins {_pct(p['FIND_COINS'])}, the "
        f"treasure map {_pct(p['FIND_TREASURE'])}, the food {_pct(p['FIND_FOOD'])}, and in A the chasm "
        f"{_pct(p['A'] * run['CHASM'] / 100)}.",
        f"\"Stay Here\", then \"You're Right, I'll Return Them.\": food {_pct(ret['RETURN_FOOD'])} "
        f"({adv.award_words(1, 'food')}) or tech points {_pct(ret['RETURN_TECH'])} ({adv.award_words(1, 'tech')}).",
        f"After \"Curses Schmurses. I'm Keeping Them.\", the researchers {_pct(keep['KEEP_RESEARCH'])} "
        f"({adv.award_words(1, 'tech')}); both die {_pct(keep['KEEP_BOTH'])} (name2, then name1: two graves); only "
        f"name2 dies {_pct(keep['KEEP_ONE'])} (one grave).",
        "Each amount is drawn, each equally likely, from the smallest to the largest food or tech-point gain of the "
        "game's own island events (a large award twice that, a huge one three times), given through the game's own "
        "food or tech writer; with Island Events Scale ticked it is then scaled as that patch scales the game's own "
        "encounters (below).",
        "A death is the game's own (\"Unknown causes\", as the game's own island events give; the body is buried and "
        "gets a grave); a disappearance takes the villager with no body and no grave, and the Deaths log records it "
        "as a disappearance. The effects wait for their own page: they come when the page that ends the ending's "
        "text is shown; the Island Events log keeps one entry for the event, with each answer clicked and every "
        "change.",
        Line("With the patcher's \"Island Events Scale With Population (like The Lost Children)\" (in this game): "
             "each award is multiplied by k (1 up to 25 people, 2 up to 50, 3 above; see the rules above).",
             only_with="vv1_island_events_scale_with_population"),
        Line("With the patcher's \"Island Events Scale With Stored Food and Tech Points\" (in this game): each award "
             "gains a tenth of what is stored (see the rules above).",
             only_with="vv1_island_events_scale_with_stored_amounts"),
    ]
    return Event(
        cave.TITLE,
        "needs The Cave puzzle done (the Golden Child has opened the cave) and two villagers who are " + who
        + f", at most {cave.MAX_AGE_GAP_YEARS} villager years apart; " + HOW[1] + "; added by \"More Island "
        "Events\" (without it the event does not exist)",
        tuple(subs),
        only_with="vv1_more_island_events",
    )


def troubling_signs_event() -> Event:
    """The Troubling Signs (The Secret City only; the owner, 2026-11-13): every rule from src/vv_troubling_signs.py,
    the awards from src/vv_aspiring_adventurer.py's ranges; the companion (native/vvfp_more_island_events/
    troubling_core.inc, troubling_vv3.inc) does exactly this."""
    who = (f"alive and present, {ts.ADULT_YEARS} villager years or more, not nursing a baby (mother or father), not "
           "the Tribal Chief")
    food, tech = adv.award_words(3, "food"), adv.award_words(3, "tech")
    subs = [
        "Who: the Tribal Chief wearing the chief's robe (a chief the clothing has dressed otherwise does not count) is "
        f"the speaker. Then {ts.ADVISORS + ts.TRAVELLERS} other villagers, all different, each {who}: "
        f"{ts.ADVISORS} advisors, one for each group the chief may ask (each named on that group's page; they stay), "
        f"and {ts.TRAVELLERS} travellers (they leave). Any {ts.ADVISORS + ts.TRAVELLERS} such villagers are equally "
        "likely; family members may be picked together.",
        "Never picked, in any role (the owner's protected villagers): a nursing mother or father, and anyone the game's "
        "own island events never pick; the Tribal Chief is only ever the speaker. Everyone else may be picked (titles, "
        "Esteemed Elders and founders included).",
        "One question with four answers, in the game's own island-event popup with two more buttons in the game's own "
        "look: \"Consult the Spiritual Leaders\", \"Ask the Magicians for Advice\", \"Call the Naturalists to a "
        "Discussion\" or \"Talk with the Scientists and Healers\" (the mouse, or the keys 1 to 4; Enter or Esc for "
        "OK).",
        "Every answer shows that group's advice, then the chief's call to the tribe (\"Hear me, O ...!\", the tribe's "
        f"own name), then the decree; the {ts.TRAVELLERS} travellers then leave for good: no body, no grave, and the "
        "Deaths log records each as a disappearance.",
        f"The spiritual leaders: the village loses food ({food}). The magicians: the village gains tech points "
        f"({tech}). The naturalists: the village gains food ({food}). The scientists and healers: the village loses "
        f"tech points ({tech}).",
        "Each amount is drawn when the popup opens, each equally likely, from the smallest to the largest food or "
        "tech-point gain of the game's own island events, times m, the game's own multiplier for its events (the "
        "villagers it counts, divided by 20, plus 1), through the game's own food or tech writer. The decree says "
        "the exact amount made: a gain the full amount drawn; a loss the amount drawn, but never more than the "
        "village has when the popup opens, and exactly that is taken (with nothing to take, the decree says no loss).",
        "The effects wait for their own page: the travellers leave and the award comes when the decree's last page is "
        "shown, never on an earlier page; the Island Events log keeps one entry for the event, with the answer and "
        "every change. Quitting before that page leaves the village as it was, and the event does not come back.",
    ]
    return Event(
        ts.TITLE,
        f"needs the Tribal Chief in the robe, {ts.ADVISORS + ts.TRAVELLERS} other villagers who are {who}, and a "
        f"population of {ts.POPULATION_AT_LEAST} or more counted as The Lost Children's \"A Dangerous Mission\" counts "
        "it (the living villagers plus the babies being carried); " + HOW[3] + "; added by \"More Island Events\" "
        "(without it the event does not exist)",
        tuple(subs),
        only_with="vv3_more_island_events",
    )


def diving_for_treasure_event() -> Event:
    """Diving for Treasure (The Secret City only; the owner, 2026-11-13): every number from
    src/vv_diving_for_treasure.py, the awards from src/vv_aspiring_adventurer.py's ranges; the companion
    (native/vvfp_more_island_events/dive_core.inc, dive_vv3.inc) rolls exactly these odds with the game's own random
    routine."""
    c = {k: v + 1e-9 for k, v in dt.outcome_chances()["DEEPER"].items()}   # 4.125% shows as 4.13% (half up)
    lo, hi = dt.SKILL_GAIN
    who = (f"alive and present, {dt.ADULT_YEARS} villager years or more, not nursing a baby (mother or father), not "
           "the Tribal Chief")
    subs = [
        f"Who: the diver is a villager who is {who}, drawn among them, each equally likely; no spouse or children are "
        "needed. The \"head Doctor\" named on the rescue page is only a name in the story: any other such villager, "
        "drawn at random, never the diver; nothing happens to them.",
        "Never picked (the owner's protected villagers): a nursing mother or father, the Tribal Chief, and anyone the "
        f"game's own island events never pick; nor anyone under {dt.ADULT_YEARS}. Everyone else may be picked "
        "(titles, Esteemed Elders and founders included).",
        "One question in the game's own two-choice popup: \"Swim Deeper\" or \"Better Not\".",
        f"\"Swim Deeper\": a crate of golden doubloons {_pct(c['A'])}, a chewed-up buoy {_pct(c['B'])}, a shipping "
        f"container of exotic ingredients {_pct(c['C'])}, or an air tank pops {dt.FIND_PERCENT}% (1 in 4 each).",
        f"The doubloons: the village gains tech points ({adv.award_words(3, 'tech')}). The buoy: nothing happens. "
        f"The container: the village gains food ({adv.award_words(3, 'food')}). Each amount is drawn when the popup "
        "opens, each equally likely, times m, the game's own multiplier for its events (the villagers it counts, "
        "divided by 20, plus 1), through the game's own food or tech writer.",
        f"The air tank: {dt.SURVIVE_PERCENT}% the diver makes it ashore (overall {_pct(c['D1'])}) and now dislikes "
        "swimming (the game's own dislike: taken from the likes if it was one, added to the dislikes); "
        f"{100 - dt.SURVIVE_PERCENT}% the diver sinks (overall {_pct(c['D2A'] + c['D2B'] + c['D2C'])}).",
        f"Sinking: {dt.DIES_PERCENT}% the body washes ashore -- the diver dies, the game's own death (\"Unknown "
        f"causes\", a grave; overall {_pct(c['D2A'])}); {dt.DISAPPEARS_PERCENT}% the body is never found -- gone for "
        f"good, no body, no grave, the Deaths log records a disappearance (overall {_pct(c['D2B'])}); "
        f"{dt.RESCUED_PERCENT}% rescued -- +{lo} to {hi} Healing (each equally likely), at most {dt.SKILL_MAX}, the "
        f"game's maximum (overall {_pct(c['D2C'])}).",
        f"\"Better Not\": always +{lo} to {hi} Parenting (each equally likely), at most {dt.SKILL_MAX}; nothing else "
        "happens.",
        "The effects wait for their own page: they come when the page that ends that ending's text is shown, never on "
        "an earlier page; the Island Events log keeps one entry for the event, with the answer and every change. "
        "Quitting before that page leaves the village as it was, and the event does not come back.",
    ]
    return Event(
        dt.TITLE,
        f"needs two villagers who are {who} (the diver and someone to name on the rescue page); " + HOW[3]
        + "; added by \"More Island Events\" (without it the event does not exist)",
        tuple(subs),
        only_with="vv3_more_island_events",
    )


def playful_dolphins_event() -> Event:
    """The Playful Dolphins (The Tree of Life only; the owner, 2026-11-13): every number from
    src/vv_playful_dolphins.py, the awards from src/vv_aspiring_adventurer.py's range; the companion
    (native/vvfp_more_island_events/dolphin_core.inc, dolphin_vv4.inc) rolls exactly these odds with the game's own
    random routine."""
    c = dp.outcome_chances()["SWIM"]
    food = adv.award_range(4, "food")[0]
    lo, hi = dp.SLAP_LOSS
    who = (f"alive and present, {dp.ADULT_YEARS} villager years or more, not nursing a baby (mother or father), not a "
           "body or a ghost")
    subs = [
        f"Who: the swimmer is a villager who is {who}, drawn among them, each equally likely.",
        never_picked(4) + f" Nor anyone under {dp.ADULT_YEARS}.",
        "Needs no fishing nets or other puzzle.",
        "One question in the game's own two-choice popup: \"Swim Towards the Dolphins\" or \"Hang Back\".",
        f"\"Swim Towards the Dolphins\": the hunt {_pct(c['HUNT'])} or the tail slap {_pct(c['SLAP'])}.",
        f"The hunt: the swimmer's Farming becomes {dp.SKILL_MAX} (fully mastered, the game's maximum), and the village "
        f"gains a large food award, twice a normal one: {2 * food:,} food{FOOD_WRITER[4]}.",
        f"The tail slap: the swimmer loses {lo} to {hi} health (out of 100; each equally likely), never below "
        f"{dp.HEALTH_LEFT_AT_LEAST} -- the slap never kills. Nothing else happens.",
        f"\"Hang Back\": always a small food award, half a normal one: {food // 2:,} food{FOOD_WRITER[4]}.",
        "Each award is drawn when the popup opens and goes through the game's own food writer, as drawn (scaled only "
        "with Island Events Scale ticked: below).",
        Line("With the patcher's \"Island Events Scale With Population (like The Lost Children)\" (in this game): each "
             "award is multiplied by k (1 up to 25 people, 2 up to 50, 3 above; see the rules above).",
             only_with="vv4_island_events_scale_with_population"),
        Line("With the patcher's \"Island Events Scale With Stored Food and Tech Points\" (in this game): each award "
             "gains a tenth of the food stored (see the rules above).",
             only_with="vv4_island_events_scale_with_stored_amounts"),
        "The effects wait for their own page: they come when the page that ends that ending's text is shown, never on "
        "an earlier page; the Island Events log keeps one entry for the event, with the answer and every change. "
        "Quitting before that page leaves the village as it was, and the event does not come back.",
    ]
    return Event(
        dp.TITLE,
        f"needs two villagers who are {who}, and no puzzle; " + HOW[4] + "; added by \"More Island Events\" "
        "(without it the event does not exist)",
        tuple(subs),
        only_with="vv4_more_island_events",
    )


def mysterious_mask_event() -> Event:
    """The Mysterious Mask (The Tree of Life only; the owner, 2026-11-13): every number from src/vv_mysterious_mask.py;
    the companion (native/vvfp_more_island_events/mask_core.inc, mask_vv4.inc) rolls exactly these odds with the
    game's own random routine."""
    lo, hi = mm.CHILDREN
    c = mm.outcome_chances()["CLEARING"]
    protected = "not nursing a baby (mother or father), not a body or a ghost"
    subs = [
        f"Who: the group is {lo} to {hi} children under {mm.CHILD_UNDER_YEARS} villager years -- {hi} when there are "
        f"more, else all of them; any age under {mm.CHILD_UNDER_YEARS}, however young (babies still being carried are "
        "not villagers, so never in it) -- each drawn among those left, each equally likely; one of them finds the "
        "mask, and "
        f"another is named in the story. The expedition is {mm.VOLUNTEERS} villagers of {mm.ADULT_YEARS} villager years "
        f"or more, drawn the same way. Everyone picked is alive and present, {protected}; family ties do not matter "
        "(a volunteer may be a child's parent).",
        never_picked(4),
        "One question in the game's own island-event popup with four answers, one above the other (click one, or press "
        "the keys 1 to 4): \"Wait for Their Parents to Come\", \"Cry for Help\", \"Walk Towards the Clearing\" or "
        "\"Walk Towards the Forest\". Its pages are laid out shorter (3 lines less for each answer past two), so the "
        "popup is no taller than a two-answer one.",
        "\"Wait for Their Parents to Come\" and \"Cry for Help\": the children are safe.",
        f"\"Walk Towards the Clearing\" and \"Walk Towards the Forest\" (the same odds): home safe {mm.HOME_PERCENT}%; "
        f"lost {100 - mm.HOME_PERCENT}%, then rescued {100 - mm.CAPTURED_PERCENT}% or captured "
        f"{mm.CAPTURED_PERCENT}%. Out of every walk: home safe {_pct(c['CLEARING_HOME'])}, rescued "
        f"{_pct(c['CLEARING_RESCUED'])}, captured {_pct(c['CLEARING_CAPTURED'])}. Captured: every child of the group "
        "is gone for good (no body, no graves); the Deaths log records each as a disappearance.",
        f"Every ending: the elders tell the village what happened (one of five speeches) and the {mm.VOLUNTEERS} "
        "villagers of the expedition -- the five volunteers -- leave for good (no body, no graves); the Deaths log "
        "records each as a disappearance.",
        "The effects wait for their own page: they come when the elders' last page is shown, never on an earlier page; "
        "the Island Events log keeps one entry for the event, with the answer and every change. Quitting before that "
        "page leaves the village as it was, and the event does not come back.",
    ]
    return Event(
        mm.TITLE,
        f"needs a population of {mm.POPULATION_AT_LEAST} or more (the living villagers plus the babies being carried, "
        f"The Lost Children's \"A Dangerous Mission\" rule), {lo} children under {mm.CHILD_UNDER_YEARS} and "
        f"{mm.VOLUNTEERS} villagers of {mm.ADULT_YEARS} villager years or more, all {protected}; " + HOW[4]
        + "; added by \"More Island Events\" (without it the event does not exist)",
        tuple(subs),
        only_with="vv4_more_island_events",
    )


def the_climb_event() -> Event:
    """The Climb (The Lost Children only; the owner, 2026-11-12): every number from src/vv_the_climb.py, the award from
    src/vv_aspiring_adventurer.py's ranges; the companion (native/vvfp_more_island_events/climb_core.inc) rolls exactly
    these odds with the game's own random routine."""
    c = climb.outcome_chances()
    lo, hi = climb.ADVICE_GAIN
    who = (f"alive and present, {climb.ADULT_YEARS} villager years or more, with a Research of "
           f"{climb.RESEARCH_TRAINEE} or more (the game's own \"Trainee\" level: below {climb.RESEARCH_TRAINEE} the "
           "Details screen says \"Untrained\"), not nursing a baby (mother or father), not an Esteemed Elder's totem "
           "statue")
    subs = [
        f"Who: a villager who is {who}; one such villager is enough, and the villager is drawn among them, each "
        "equally likely; anyone younger or below Trainee in Research never climbs.",
        never_picked(2),
        "One question in the game's own two-choice popup: \"Go with the Plan\" or \"Follow the Scientists' "
        "Advice\".",
        f"\"Go with the Plan\" (its page, then the climb): the fall {c['PLAN']['FALL']:g}% or the summit "
        f"{c['PLAN']['SUMMIT']:g}%.",
        "The fall: the villager dies, the game's own death (\"Unknown causes\", as the game's own island events "
        "give; the body is buried and gets a grave).",
        f"The summit: the villager's Research becomes {climb.RESEARCH_MAX} (the game's maximum); the village gains a "
        "large tech award -- twice a normal one (a normal one is drawn, each amount equally likely, from "
        f"{adv.award_words(2, 'tech')}): {adv.award_words(2, 'tech', 'large')} -- times the game's own two-choice factor (x1 up to 25 villagers, x2 "
        "up to 50, x3 above), through the game's own tech writer; and the village celebrates as in the game's own Old "
        "Friends event (every living villager of 14 or more who is not sick and does not dislike crowds goes "
        "\"Celebrating\"). \"Distinguished Scientist\" is the story's words only: no title is given.",
        f"\"Follow the Scientists' Advice\" gives +{lo} to {hi} Research (each equally likely), at most "
        f"{climb.RESEARCH_MAX}; nothing else happens.",
        "The effects wait for their own page: the fall's, the summit's and the advice's come when the page that ends "
        "that text is shown (never on the plan's page); the Island Events log keeps one entry for the event, with the "
        "answer and every change.",
    ]
    return Event(
        climb.TITLE,
        "needs one villager who is " + who + "; " + HOW[2] + "; added by \"More Island Events\" (without it the "
        "event does not exist)",
        tuple(subs),
        only_with="vv2_more_island_events",
    )
