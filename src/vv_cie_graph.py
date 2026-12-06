"""Branching Custom Island Events: the node-graph format, its checks, its binary form and its odds.

The owner (v1.35.97): "allow the player to create multiple branching complicated outcome events like I just made for
Aspiring Adventurer in Custom Island Events".  The owner's rules: outside files instead of squeezing things into the
game; Custom Island Events skip the natural-event requirement (two eligible villagers); risky effects are allowed with a
warning (refuse only a crash or corruption); patched text never runs off the screen.

Phase 1 is this module: the JSON format a graph is written in, every check a graph must pass, the compact binary .cieg
the Story / Cheat Upgrades companion reads (phase 2), and the "chances of every outcome" table.  Nothing here touches a
game, a save or an exe.

THE JSON FORMAT  ("format": "vvfp-cie-graph", "version": 2; version 1 is still read, and checked by its own rules)
------------------------------------------------------------
  VERSION 2 (v1.35.97, the owner: "build branching events as complex as The Cave Explorers") lets a question be ANY
  node, any number of times on a history, mixed freely with chance splits, conditions and changes; it adds the
  double quote to the characters text may use.  Its rules: a question makes no changes itself; after each answer a
  page (a "popup" node) is shown before the next question or the end (the game shows the answer's result page at the
  click: it cannot be a question); changes before a question come with a page of their own; at most
  MAX_QUESTIONS_PER_RUN questions and MAX_POPUPS_PER_RUN_V2 popups on one history.  Version 1 keeps exactly its old
  rules (a question only at the start, six popups), and its .cieg is the same bytes as before.

  VERSION 3 (the owner, 2026-11-13: "add all three") adds
    * award ranges: {"do": "food" | "tech", "amount": min, "max": max, ...} -- each amount min..max equally likely,
      drawn with the walk that reaches it (the game's own random routine), then scaled by "Island Events Scale" as a
      fixed amount is; the (award) placeholder shows the amount drawn;
    * "only after a puzzle is solved": requirement {"puzzles": {"<game>": ["<puzzle>", ...]}} with each game's
      puzzles as PUZZLES lists them -- the purchase is refused until every one listed for the game played is solved;
    * "at most N years apart": a villager role's {"max_age_gap": {"role": other, "years": N}} -- the roles are
      filled only by villagers within N years of each other; no such pair: the purchase is refused, as when no
      villager fits a role (and at delivery the event keeps waiting).
  Version 1 and 2 graphs load, compile and play exactly as before.

  VERSION 5 (the owner, v1.35.97: "per-game award ranges in one reward step"): a food / tech effect may carry
  "per_game": {"<game>": [min, max], ...} -- each listed game's own amount (min = max) or range, drawn and scaled as
  a version 3 range is; a game not listed uses the effect's "amount" (and "max").  In the .cieg it is the effect's
  string, "<game>:<min>-<max>;..." (games increasing), which a version 1-4 effect never has.  Versions 1 to 4 load,
  compile and play exactly as before.

  VERSION 4 (the owner, 2026-11-13: "Make the 2-4 option thing general"): a question has 2, 3 or 4 "choices", each
  with its own label and its own next part.  The game shows them in its own two-choice popup with one or two more
  buttons made as it makes its two (native/shared/vvfp_multi_answer.h; vvfp_multi_answer_12.h for A New Home and The
  Lost Children),
  stacked and centred; the keys 1 to 4 pick them where the game delivers keys.  The question's popup (and its
  answer's first page, shown in it) keeps ANSWER_LINES text lines for each answer past two, so it is no taller than
  with two.  Every other rule is version 3's.  Versions 1, 2 and 3 load, compile and play exactly as before.

  {
    "format": "vvfp-cie-graph", "version": 2,
    "title": "The Aspiring Adventurer",          # the popups' title: 47 bytes, one line in every game listed
    "games": [1, 2, 3, 4, 5],                     # the games it is made for (A New Home .. New Believers)
    "patches": ["guardians_of_isola"],            # patch ids the conditions may name ([a-z0-9_])
    "requirement": {"min_eligible": 2},           # a shipped event's natural requirement (eligible villagers);
                                                  # IGNORED by Custom Island Events (the owner: the player decides)
    "roles": {
      "subject":  {"kind": "villager"},           # the main villager; the first role is "subject"
      "friend":   {"kind": "villager", "optional": true},
      "stranger": {"kind": "stranger", "sex": "random"}
    },
    "start": "intro",
    "nodes": { "<id>": NODE, ... }
  }

  ROLE (villager): "optional" (default false: the event needs it), "sex" "any" | "male" | "female", "min_age" years
  (default 14), "exclude_nursing" (default true: never a mother or father nursing a baby), "exclude_special" (default
  true: SPECIAL_VILLAGERS below), "believers_only" (default true: New Believers' believers only).  Two villager roles are
  always two different villagers.  ROLE (stranger): no record, only a sex: "random" (default), "male" or "female".

  NODE:
    "type": "popup" (default) | "question" | "branch"
        popup     text shown in a popup;
        question  text and two "choices" [{"label", "next"}] (the game's two-button popup) -- version 4: two to
                  four; version 1: the start node only;
        branch    no text and no popup: a silent weighted split (e.g. "survives" vs "deadly").
    "popup": "new" (default) | "append"           append: the text continues the popup open on the path
    "join": "space" (default) | "paragraph"       how an appended text joins the popup's text
    "text": "..."                                 paragraphs split by "\n"; placeholders below
    "variants": [{"if": COND, "text": "..."}]     the first whose condition holds replaces "text"
    "effects": [EFFECT, ...]                      applied when the node is reached
    "children": [{"next": id, "weight": 1.., "if": COND, "else": id}]
        one child is drawn, weighted.  A child whose "if" fails is replaced by its "else" (same weight) or, with no
        "else", left out.  None left: the node's "else"; no children at all: the event ends here.
    "else": id                                    the fallback when no child is left
    "summary": "..."                              the ending's words in the chances table (never shown in game)
    "outcome": "..."                              the "In all" group of the chances table (default from the effects)

  COND: {"visited": id} | {"role": id} (bound in this event) | {"game": n or [n, ...]} | {"patch": id} |
        {"not": COND} | {"all": [COND, ...]} | {"any": [COND, ...]}

  EFFECT ("role" defaults to "subject"; every villager effect needs a villager role):
    {"do": "food" | "tech", "amount": n, "scaled": bool, "defer": bool}
        add (or, below 0, take) food / tech points; "scaled": the "Island Events Scale ..." patches apply;
        "defer": not given yet -- the event's award, given by a later {"do": "pay_award"} (once)
    {"do": "pay_award"}
    {"do": "kill", "role": r, "cause": "custom" | "unknown" | "<words>"}
        custom = "Died in a custom island event" (today's CIE), unknown = "Unknown causes" (the stock island events)
    {"do": "vanish", "role": r}                    gone for good, no grave
    {"do": "status", "role": r, "status": "heathen"}   New Believers only
    {"do": "health", "role": r, "min": 1..100, "max": 1..100}    ("value": n for min = max)
    {"do": "preference", "role": r, "list": "likes" | "dislikes", "preference": "<the game's own word>"}
    {"do": "skill", "role": r, "skills": ["Farming", ...], "min": n, "max": n}   one skill at random, + min..max
    {"do": "sick", "role": r}

  PLACEHOLDERS in text and labels (a role prefix "friend." / "stranger." picks the role; no prefix = the subject):
    (name) (Name)                          the villager's name (never a stranger's)
    (name1) (Name1) / (name2) (Name2)      the subject / the role "friend"
    (he/she) (He/She) (his/her) (His/Her) (him/her) (Him/Her) (man/woman) (Man/Woman)   by that role's sex
    (award) (award_unit)                   the award's amount actually given, and "food" / "tech points"
    (award2)                               version 6: the amount of the node's own food / tech change -- its
                                           first food or tech effect that is not the award (award2_effect)
  Text is the Custom Island Event's character set: letters, digits, space and . , ! ? : - ' -- and, in version 2, the
  double quote " (every game's font draws it: src/vv_font_glyphs.py) -- so a parenthesis is only ever a placeholder.

WHAT A GRAPH MUST PASS (validate):  every next / else / start names a node; no cycle; every node reachable; on every
history (every game, every patch on or off, every optional role bound or not) a node with children has one or an else;
weights 1..MAX_WEIGHT; a question has exactly two choices -- version 4: two to four (version 1: and is the start
node; version 2: the page
rules above); titles, labels and text fit each game
with the longest names (FIT below); only the allowed characters; every effect is one the game's Custom Island Event
supports (GAMES[g].caps, the CAP_* bits of native/vvfp_story_upgrades/story_custom.h and story_c1..c5.inc); no more than
MAX_POPUPS_PER_RUN popups on any history; a role used where it may be unbound, an award paid that was never deferred,
or an effect on a villager already gone are errors.

FIT.  The text is laid out as the companion's ce_wrap lays it out (words wrapped at the popup's characters a line;
a word longer than a line is cut), with the longest name the game holds (GAMES[g].name_room characters -- (name) is
the FULL name when the patcher's Last Names are on, the owner 2026-11-12, and Last Names never makes "first last"
longer than this room: vv_last_names.ROOM, pinned equal in tests/test_cie_graph.py), the longer
pronoun, and the award's widest amount.  Without scrolling a popup is shown in pages (whole paragraphs where they fit,
else whole sentences, as the shipped Aspiring Adventurer pages its text): a sentence taller than a page, or more than
MAX_PAGES pages, runs off the screen.  With scrolling (v1.35.97's popup scrollbars) any height fits and only the bytes
the game's popup holds (POPUP_TEXT_MAX) count.

THE BINARY .cieg (version 1 or 2, little-endian) -- see compile_graph / decompile_graph.  Version 2 is laid out exactly as
version 1; its number says a question may be any node (and text may hold "), so a companion that reads only version 1
refuses it cleanly instead of misreading it.  A version 1 graph is compiled as version 1.  Version 4 is laid out as
version 3; its number says a question's children may be two to four choices (a companion that reads only up to
version 3 refuses it).
  header (80 bytes)
     0 4s magic "CIEG"          4 H version (1, 2)         6 H header bytes (80)     8 I file bytes
    12 I crc32 of the whole file with this field 0      16 I games mask (bit g-1)
    20 H title string           22 H start node          24 H requirement min_eligible (0 = none)
    26 H role count  28 H node count  30 H child count  32 H effect count  34 H cond count  36 H variant count
    38 H string count  40 H patch count  42 H the requirement's condition (version 3: an ALL of puzzle conditions,
    op 8: a = the puzzle's name, b = its game; NONE = none; 0 in versions 1 and 2)
    44 I roles  48 I nodes  52 I children  56 I effects  60 I conds  64 I variants  68 I patches  72 I strings (offsets)
    76 I 0
  role     8 bytes: B kind (0 villager, 1 stranger), B flags (1 optional, 2 exclude_nursing, 4 exclude_special,
                    8 believers_only), B sex (0 any, 1 male, 2 female, 3 random), B min_age years, H id string,
                    B age-gap role + 1 (0 none), B its years (version 3; 0 0 before)
  node    28 bytes: B type (0 popup, 1 question, 2 branch), B popup (0 new, 1 append), B join (0 space, 1 paragraph),
                    B 0, H id string, H text string, H first variant, H variants, H first child, H children
                    (a question's: its two choices), H else node, H first effect, H effects, H summary string,
                    H outcome string, H 0
  child   12 bytes: H next node, H weight, H cond, H else node, H label string (choices only), H 0
  effect  16 bytes: B type (EFFECT_CODES), B role, B flags (1 scaled, 2 defer, 4 dislikes), B 0, i a, i b, H string, H 0
                    food/tech a = amount (b = a range's top, version 3; 0 = fixed); health a..b; skill a..b and string = the skills, comma separated;
                    preference string = the word; kill string = the cause; status a = 1 (heathen)
  cond     8 bytes: B op (COND_CODES), B operand count, H a, H b, H 0 -- visited a = node, role a = role, game a = mask,
                    patch a = patch, not a = operand, all / any: operands a .. a + count - 1 (consecutive)
  variant  4 bytes: H cond, H text string
  patch    2 bytes: H id string
  strings: I offset[count] from the strings section, then NUL-terminated ASCII.  NONE = 0xFFFF everywhere.
"""
from __future__ import annotations

import contextvars
import copy
import json
import re
import struct
import sys
import zlib
from dataclasses import dataclass, field, replace
from fractions import Fraction
from functools import lru_cache
from itertools import product
from pathlib import Path
from typing import Any, Iterable

FORMAT = "vvfp-cie-graph"
VERSION = 3                   # what new events are written in (a third answer makes an event version 4)
VERSION_ANSWERS = 4           # the first version whose questions may have three or four answers
VERSION_PER_GAME = 5          # the first version whose food / tech effect may give each game its own amount or range
VERSION_V6 = 6               # the Isola Grand Event Collection: pools, game words, aliases, requirements, 5-7 answers
VERSIONS = (1, 2, 3, 4, 5, 6)  # what this patcher reads
BINARY_MAGIC = b"CIEG"
BINARY_VERSION = 6            # a graph is compiled as its own version (1 to 5 byte for byte as before)
MIN_ANSWERS = 2               # a question's answers (version 4: 2..4; version 6: 2..7; before: exactly 2)
MAX_ANSWERS = 7               # version 6: up to seven buttons (vvfp_multi_answer.h)
MAX_ANSWERS_V4 = 4            # versions 4 and 5: the game's two-choice popup with up to two more buttons
ANSWER_LINES = 3              # text lines a third or fourth answer's button takes (1.5 button heights of 20-px lines)
NONE = 0xFFFF

TITLE_BYTES = 47              # CE_TITLE_BYTES 48, NUL included
BUTTON_BYTES = 39             # CE_BUTTON_BYTES 40, NUL included
NODE_TEXT_MAX = 1990          # a node's text, bytes
POPUP_TEXT_MAX = 1990         # a popup's text, bytes (the later games build the popup text in 2,000)
# PRACTICALLY UNLIMITED TEXT (the owner, 2026-11-16: "With the scrollbar patch active, Custom Island Events should have
# a practically unlimited character and word count for any text").  With Scrolling Popups (validate(scrolling=True))
# a text, a title and a label are limited only by these sanity caps, sized to the file (story_custom.h
# CE_LONG_TEXT_MAX, CE_LONG_LINE_BYTES; story_graph.inc CG_MAX_FILE 1 MiB): the dialog's field holds a long text's
# start and Scrolling Popups draws the whole (native/shared/one_popup.h); a choice's row grows to as many lines as its
# label needs and a long title wraps.  Without it the caps above stay (the engine refuses to queue an event whose
# texts are longer than them where the popups do not scroll: story_graph.inc cg_refusal).
LONG_TEXT_MAX = 100000        # a node's text and a popup's text, bytes, with scrolling
LONG_LINE_BYTES = 4095        # a title or a label, bytes, with scrolling (CE_LONG_LINE_BYTES 4096, NUL included)
MAX_FILE_BYTES = 0x1000000    # a compiled .cieg the game reads (story_graph.inc CG_MAX_FILE, 16 MiB)
DISPLAY_BYTES = 0x100000      # every popup's words of one run, the engine keeps them (story_graph.inc CG_DISPLAY_BYTES)
_SCROLL_CAPS: "contextvars.ContextVar[bool]" = contextvars.ContextVar("vv_cie_scroll_caps", default=False)


def scroll_caps() -> bool:
    """True inside validate(scrolling=True): the long caps apply."""
    return _SCROLL_CAPS.get()


def text_cap() -> int:
    """A node's text at most this many bytes (NODE_TEXT_MAX, or LONG_TEXT_MAX with scrolling)."""
    return LONG_TEXT_MAX if scroll_caps() else NODE_TEXT_MAX


def cause_cap() -> int:
    """A death's own cause words at most this many characters: CAUSE_BYTES, or LONG_LINE_BYTES with scrolling (the
    owner, 2026-11-17: the grave's popup scrolls too; story_graph.inc cg_cause_bytes, "VVFP Cause of Death.dll" words
    file version 2)."""
    return LONG_LINE_BYTES if scroll_caps() else CAUSE_BYTES
MAX_PAGES = 10                # pages a popup may take without scrolling (the shipped event's ADV_MAX_PAGES)
MAX_POPUPS_PER_RUN = 6        # popups on one history, the question's included (version 1)
MAX_POPUPS_PER_RUN_V2 = 16    # ... version 2 (questions anywhere): the companion keeps 96 pages a run
MAX_QUESTIONS_PER_RUN = 16    # questions on one history (version 2; story_graph.inc CG_MAX_QUESTIONS)
MAX_WEIGHT = 10000
MAX_NODES = 1000
MAX_PATHS = 200000
MAX_AMOUNT = 0x7FFFFFFF - 1000000   # CE_MAX_AMOUNT
HEALTH_MAX = 100
SKILL_ADD_MAX = 100
REFUSAL_LINES = 2             # a blank line and "N changes could not be made." under a popup with villager effects
AWARD_WIDEST = 10             # a scaled award's widest amount, digits (CE_MAX_AMOUNT)
CAUSE_BYTES = 63
ID_RE = re.compile(r"^[A-Za-z0-9_]{1,32}$")
NAME_MAX = 60                 # a part's name (node "name"): the editor's words for it, never compiled


def name_problem(name: str) -> str | None:
    """Why `name` cannot be a part's name (the owner: what the author sees is plain words, never a code label), or
    None: 1 to NAME_MAX letters, digits, spaces and . , ! ? : - ' ( ) /, starting with a letter or digit."""
    if not isinstance(name, str) or not name.strip() or len(name) > NAME_MAX:
        return f"is 1 to {NAME_MAX} characters"
    if not (name[0].isascii() and name[0].isalnum()):
        return "starts with a letter or a digit"
    if not all((c.isascii() and c.isalnum()) or c in " .,!?:-'()/" for c in name):
        return "has only letters, digits, spaces and . , ! ? : - ' ( ) /"
    return None
PATCH_RE = re.compile(r"^[a-z0-9_]{1,48}$")

# ---- The games: the CAP bits and popups of native/vvfp_story_upgrades (story_custom.h, story_c1..c5.inc) ----

CAP_FOOD = 0x00000001
CAP_TECH = 0x00000002
CAP_REFILL = 0x00000004
CAP_SPAWN = 0x00000008
CAP_KILL = 0x00000010
CAP_VANISH = 0x00000020
CAP_SICK = 0x00000040
CAP_PREGNANT = 0x00000080
CAP_PREFS = 0x00000100
CAP_APPEARANCE = 0x00000200
CAP_SKILLS = 0x00000400
CAP_PARENTS = 0x00000800
CAP_TITLE = 0x00001000
CAP_MASK = 0x00002000
CAP_STATUS = 0x00004000
CAP_BEHAVIOUR = 0x00008000
CAP_VILLAGE = 0x00010000
CAP_SPAWN_NAME = 0x00020000
CAP_SPAWN_FACTION = 0x00040000
CAP_MALE_PREGNANCY = 0x00080000
CAP_VALUES = 0x00100000
CAP_PUZZLES = 0x00200000
CAP_CANCEL = 0x00400000
CAP_RELITTER = 0x00800000
CAP_UNBORN = 0x01000000
CAP_REVIVE = 0x02000000
CAP_CHOICE = 0x04000000
CAP_FAITH = 0x08000000

_COMMON = (CAP_FOOD | CAP_TECH | CAP_REFILL | CAP_SPAWN | CAP_KILL | CAP_VANISH | CAP_SICK | CAP_PREGNANT | CAP_PREFS
           | CAP_APPEARANCE | CAP_SKILLS | CAP_PARENTS | CAP_TITLE | CAP_MASK | CAP_BEHAVIOUR | CAP_SPAWN_NAME
           | CAP_MALE_PREGNANCY | CAP_VALUES | CAP_PUZZLES | CAP_CANCEL | CAP_RELITTER | CAP_UNBORN | CAP_REVIVE
           | CAP_CHOICE)

_PREFS_VV1 = ("ants,crowds,resting,laundry,medicine,turnips,butterflies,flowers,bees,the dark,caves,herbs,berries,"
              "snakes,wind,rocks,rough wood,the ocean,playing,exploring,blue,green,red,yellow,drums,bushes,bananas,"
              "coconuts,sand,sunlight,drift wood,crab meat,whale meat,fish,fruit,papaya,flies,swimming,running,"
              "dancing,monkeys,birds,work,lifting,surprises,jokes,sleeping")
_PREFS_VV2 = ("ants,crowds,resting,laundry,medicine,turnips,butterflies,flowers,bees,the dark,caves,herbs,berries,"
              "snakes,wind,rocks,heights,the ocean,playing,exploring,blue,green,red,yellow,drums,bushes,bananas,"
              "coconuts,sand,sunlight,wood,crab meat,whale meat,fish,fruit,papaya,flies,swimming,running,learning,"
              "dancing,monkeys,parrots,work,lifting,surprises,jokes,sleeping,jumping,cooking,fire,eating,dragonflies,"
              "owls,dreaming,children,talking,holidays,vegetables,quiet,clouds,dirt")
_PREFS_VV3 = (_PREFS_VV2 + ",alchemy,potions,magic,plants,rain,fog,sitting,sharks,honey,stories,coral,thunder,"
              "lightning,pearls,stars,mango,nature")
_PREFS_VV45 = (_PREFS_VV2 + ",frogs,soap,magic,plants,rain,fog,sitting,sharks,honey,stories,coral,thunder,"
               "lightning,pearls,stars,mango,nature")


@dataclass(frozen=True)
class Layout:
    width: int           # characters a line
    lines: int           # lines, the title's included when with_title
    with_title: bool     # the text starts with the title and four line breaks (A New Home, The Lost Children)


@dataclass(frozen=True)
class Game:
    number: int
    name: str
    caps: int
    name_room: int       # the longest name the game holds, characters
    title_width: int
    plain: Layout        # the plain island-event popup (a graph whose start is not a question)
    question: Layout     # the two-choice question popup
    result: Layout       # every later popup
    label_width: int     # a label's characters: the bytes the companion keeps (CE_BUTTON_BYTES - 1)
    skills: tuple[str, ...]
    preferences: tuple[str, ...]
    statuses: dict[str, int]          # status word -> the game's status list index
    special: str                      # who exclude_special leaves out (the companion applies it)


GAMES: dict[int, Game] = {
    1: Game(1, "A New Home", _COMMON | CAP_VILLAGE | CAP_STATUS, 27, 51,
            Layout(51, 14, True), Layout(49, 13, True), Layout(49, 13, True), 39,
            ("Parenting", "Building", "Farming", "Healing", "Research"), tuple(_PREFS_VV1.split(",")), {},
            "the Golden Child"),
    2: Game(2, "The Lost Children", _COMMON | CAP_STATUS, 23, 46,
            Layout(46, 20, True), Layout(46, 16, True), Layout(46, 16, True), 39,
            ("Parenting", "Building", "Farming", "Healing", "Research"), tuple(_PREFS_VV2.split(",")), {},
            "the Esteemed Elders' totem statues"),
    3: Game(3, "The Secret City", _COMMON | CAP_STATUS, 23, 30,
            Layout(48, 14, False), Layout(48, 11, False), Layout(48, 11, False), 39,
            ("Farming", "Parenting", "Healing", "Research", "Building"), tuple(_PREFS_VV3.split(",")), {},
            "the tribal chief"),
    4: Game(4, "The Tree of Life", _COMMON | CAP_VILLAGE, 23, 30,
            Layout(48, 14, False), Layout(48, 11, False), Layout(48, 11, False), 39,
            ("Farming", "Parenting", "Healing", "Research", "Building"), tuple(_PREFS_VV45.split(",")), {},
            "no one else"),
    5: Game(5, "New Believers", _COMMON | CAP_STATUS | CAP_SPAWN_FACTION | CAP_FAITH, 23, 30,
            Layout(48, 14, False), Layout(48, 11, False), Layout(48, 17, False), 39,
            ("Farming", "Parenting", "Healing", "Research", "Building", "Devotion"), tuple(_PREFS_VV45.split(",")),
            {"heathen": 1},
            "the Heathens (believers_only), the chief, the Retired Chief, the other special roles the game never "
            "sends on events, and Reanimated spirits"),
}

# ---- Puzzles (version 3: "only after a puzzle is solved") ----------------------------------------------------------
#
# Each game's puzzles as its Custom Island Event adapter lists them (native/vvfp_story_upgrades/story_c1..c5.inc
# C<n>_PUZZLE_DEFS, mirrored in tests/test_cie_graph.py).  The companion reads a puzzle solved from the same flag the
# game's Puzzles and Statistics screens read (the adapter's puzzle_solved: A New Home's world bytes, e.g. The Cave
# [world +0x9FA8], world = [0x48AEDC]; the other games' tables beside it).

PUZZLES: dict[int, tuple[str, ...]] = {
    1: ("The Well", "The Hut (the first small hut)", "The Beach", "The School", "The Lagoon",
        "The Magic Fish of Fertility", "The Cemetery", "Herb Mastery", "The Garden", "The Magic Plant of Life",
        "The Temple", "The Idol", "The Butterflies", "The Treasure", "The Cave",
        "The second small hut (not on the Puzzles screen)", "The third small hut (not on the Puzzles screen)"),
    2: ("The Lovely Hut (not on the Puzzles screen)", "Fire", "The Scarecrow", "The Elder Totem", "The Hospital",
        "Herb Mastery", "The Sewing Hut", "The Dam", "The Cutting Tool", "The Stew", "The Vine Wall",
        "The Ancient Mosaic", "The Boxed Gong Piece", "The Sunken Gong Piece", "The Inlaid Gong Piece",
        "The Overgrown Gong Piece", "Sustainable Fishing"),
    3: ("The First Chief", "The Bee Hive", "The Alchemy Lab", "The Roster of the Dead", "Weather Dancing", "The Lift",
        "The Ruins", "The Ancient Bath", "The Statue", "The Orchard", "The Sharks", "Aromatherapy", "The Ash Key",
        "The Cliff Key", "The Clam Key", "The Chief and the Princess"),
    4: ("The Cutting Tool", "The Stream", "Boiling Water", "Soap Invented", "The Butterflies", "The Frog Rescue",
        "The Cooking Pit", "Cloth Invented", "The Nursery School", "The Mossy Rocks", "The Grand Feast",
        "Fishing Nets", "Pruning the Tree", "Honoring the Tree", "Purify Tree", "Decorating the Tree"),
    5: ("The Nursery School (the milestone, not on the Puzzles screen)", "The Prison Break", "The Hungry Totem",
        "The Knowing Totem", "The Buried Mausoleum", "The Blocking Totem", "The Hollow Totem", "The Lake",
        "The Pain Totem", "The Rainbow Totem", "The Tribute Statue", "The Blind Totem",
        "Hut 1 (not on the Puzzles screen)", "Hut 2 (not on the Puzzles screen)", "Hut 3 (not on the Puzzles screen)",
        "The clothing hut", "The love shack", "The nursery school building"),
}
MAX_AGE_GAP = 80              # years

# ---- Effects, conditions, placeholders ----------------------------------------------------------------------------

EFFECT_CODES = {"food": 1, "tech": 2, "pay_award": 3, "kill": 4, "vanish": 5, "status": 6, "health": 7,
                "preference": 8, "skill": 9, "sick": 10}
EFFECT_CAPS = {"food": CAP_FOOD, "tech": CAP_TECH, "pay_award": 0, "kill": CAP_KILL, "vanish": CAP_VANISH,
               "status": CAP_STATUS, "health": 0, "preference": CAP_PREFS, "skill": CAP_SKILLS, "sick": CAP_SICK}
VILLAGER_EFFECTS = ("kill", "vanish", "status", "health", "preference", "skill", "sick")
GONE_EFFECTS = ("kill", "vanish")
STATUS_CODES = {"heathen": 1}
CAUSES = ("custom", "unknown")
COND_CODES = {"visited": 1, "role": 2, "game": 3, "patch": 4, "not": 5, "all": 6, "any": 7}
COND_PUZZLE = 8              # version 3, the requirement only: a = the puzzle's name, b = its game
SEX_CODES = {"any": 0, "male": 1, "female": 2, "random": 3,
             "same": 4, "other": 5}      # v6, a new name only (cie-v6-binary.md 28): the villager's sex, the other one
NEW_NAME_FLAG = 2             # cie-v6-binary.md 28: a stranger's flags bit: a new name for a villager role
LAST_NAME_CODES = {"same": 0, "different": 1, "random": 2}   # ... its last name (with Last Names in the game)

# ---- Version 6 (docs/event-collection/cie-v6-binary.md is the engine's contract) ---------------------------------

V6_EFFECTS = ("celebrate", "action", "mood", "health_change", "damage",     # the new "do" words
              "appearance", "die_unrecovered", "baby_lost",                  # cie-v6-binary.md 22
              "birth_then_die",                                              # cie-v6-binary.md 23
              "old_look",                                                    # ... 27
              "sex_change",                                                  # ... 29
              "deliver_early",                                               # ... 30
              "presentation",                                                # ... 31
              "new_villager", "pregnant", "nursing", "clone", "body_swap",   # ... 31 (codes 27-32)
              "lose_name", "change_name", "change_age",                      # ... 31 (33, 34)
              "cure", "repair", "young_look",
              "supply",
              "trade", "group", "village",                                # ... 32 (35-37); 38-41 (supply, trade, group, village)
              "faith", "join", "apostasy")                                # 33c / 48: New Believers' Faith (codes 38-40)
TRAIT_EFFECT_CODE = 26        # cie-v6-binary.md 32
TRAIT_CODES = {"mute": 1}     # 32: a story trait's bit
ROLE_SPEAKS = 0x80            # 32: a villager role's byte 13 bit: the role's words have them speak
ROLE_HEATHEN = 0x40           # 33c: ... New Believers: a Heathen's role (an Isolan), cast as the game's picker casts one
# 45 (the owner, 2026-11-23): New Believers' row "Heathens can be selected in Island Events/Heathen-Exclusive Events"
# (heathens_in_island_events).  A villager role's "heathens": "allowed" -- with the row an ordinary Heathen may take
# it as well as a believer -- or "only" -- with the row only an ordinary Heathen, without it nobody (the event is not
# offered).  Default (no key, or "never"): a believer's.  Never a puzzle's Heathen (roles 12-17).
# "kin" (the owner, 2026-11-23, the audit's SAME-FACTION): as "allowed", but a Heathen only beside Heathen family --
# the role its kinship relation names, or its pregnancy's other parent -- and a believer only beside believers (bit 3
# with bit 5; story_graph.inc cg_gap_ok).
ROLE_HEATHEN_MAY = 0x20
ROLE_HEATHEN_ONLY = 0x10
ROLE_HEATHEN_KIN = 0x08
HEATHENS_MODES = {"never": 0, "allowed": ROLE_HEATHEN_MAY, "only": ROLE_HEATHEN_ONLY,
                  "kin": ROLE_HEATHEN_MAY | ROLE_HEATHEN_KIN}
HEATHENS_BITS = ROLE_HEATHEN_MAY | ROLE_HEATHEN_ONLY | ROLE_HEATHEN_KIN
HEATHENS_ROW = "heathens_in_island_events"
# What never happens to a Heathen cast through the row (story_graph.inc cg_heathen_never_effect): a birth that kills
# its parent, a lost baby, a baby born early, a copy or a double, becoming a Heathen.  A death, a disappearance, a
# pregnancy or a nursing baby happen by the Heathens' own rules ("VVFP Heathen Aging.dll", the owner 2026-11-23).
HEATHEN_BARRED_EFFECTS = ("birth_then_die", "baby_lost", "deliver_early", "clone", "new_villager", "status",
                          "apostasy")
EFFECT_CODES.update({"celebrate": 11, "action": 12, "mood": 13, "health_change": 14, "skill_set": 15, "damage": 16,
                     "appearance": 17, "die_unrecovered": 18, "baby_lost": 19,
                     "birth_then_die": 20, "old_look": 21,
                     "sex_change": 22,     # 29
                     "presentation": 23,   # 31: the gender presentation (a cross-sex look, the sex field kept)
                     "deliver_early": 24,   # 30
                     # 31 (the owner, 2026-11-15): known only at run time (the engine side)
                     "new_villager": 27, "pregnant": 28, "nursing": 29, "clone": 30, "body_swap": 31,
                     "lose_name": 32, "change_name": 33, "change_age": 34,
                     "cure": 35, "repair": 36, "young_look": 37,
                     # 25 is reserved (a rest period once; the owner took the rest periods out, 2026-11-15)
                     # 26: a story trait kept for the villager (The Quiet Hands: "mute"), never a change to them
                     "trait": TRAIT_EFFECT_CODE,
                     "supply": 25,         # 38, 39: The Tree of Life's supplies, every game's goods (the reserved 25)
                     # 39-41: a trade, a group behaviour, the village (#813 had 26-28, round 6's trait / new_villager /
                     # pregnant; 38-40 are the engine's Faith codes)
                     "trade": 41, "group": 42, "village": 43,
                     # 33c / 48: New Believers' Faith -- raised or lowered (38), a Heathen joins (39), a believer
                     # becomes a Heathen by their own choice (40)
                     "faith": 38, "join": 39, "apostasy": 40})
FAITH_STEP_MAX = 35           # 38: a Faith change is 1..35 either way (vanilla raises by 5..35)
NEW_VILLAGER_AGES = {"any": 0, "child": 1, "teen": 2, "adult": 3, "elder": 4}
ANY_BIRTH_SEX_FLAG = 1        # 31: flags bit 0 of a pregnant / nursing effect
# 31, code 34: change_age mode (the flags byte): child 1-13, teen 14-17, 18, adult 20-49, 50, elder 55-75, or 6 = add a..b years
CHANGE_AGE_TO = {"child": 0, "teen": 1, "18": 2, "adult": 3, "50": 4, "elder": 5,
                 # 47: mode 7, exactly 16 and a half (330 units), as the stock "The Strange Nectar" sets it (HE-17)
                 "16.5": 7}
CHANGE_AGE_ADD = 6
CHANGE_AGE_YEARS_MAX = 120
CHANGE_NAME_MAX = 31          # code 33: a fixed name (the engine's rule; any other refuses the whole file)
CHANGE_NAME_RE = re.compile(r"^[A-Za-z](?:[A-Za-z '.\-]{0,29}[A-Za-z'.\-])?$")
CLONE_COUNTS = (1, 2)         # code 30: how many doubles (value a; 0 or 1 = one, 2 = two)
# Group targets (engine 3a3651283): role byte 254, the selector in byte 3, its value in the last H.
TARGET_ROLE = 254
TARGET_EFFECTS = ("health", "preference", "skill", "sick", "action", "mood", "health_change", "cure", "young_look",
                  "old_look", "celebrate", "appearance")          # skill covers skill_set; appearance: 5ee2b3dc0
TARGET_ALL, TARGET_SKILL, TARGET_RANDOM = 1, 2, 3   # every villager / every one with the skill >= 50 / N at random
# 47 (E10, the owner 2026-11-23): New Believers' ordinary Heathens -- every one / N at random (story_graph.inc
# CG_GROUP_HEATHENS, CG_GROUP_HEATHENS_RANDOM; the engine's 4-7 are its age groups)
TARGET_HEATHENS, TARGET_HEATHENS_RANDOM = 8, 9
# The villagers this event made (new_villager, clone): role bytes 253 (the newest) and 252 (the one before).
NEW_ROLES = {"$newest": 253, "$previous": 252}
NEW_ROLE_NAMES = {v: k for k, v in NEW_ROLES.items()}
NEW_VILLAGER_SEX = {"random": 0, "male": 1, "female": 2}   # code 27: value b
CHILD_OF_NEWEST_FLAG = 1      # code 27: flags bit 0, a child of the two newest villagers
# codes 28 / 29 (engine 8ebafe54f): the babies, flags bits 1-2: "roll" the game's own multiple-birth roll (bit 1), twins
# (bit 2), triplets (both); left out, one baby
BABIES_FLAGS = {"roll": 2, 2: 4, 3: 6}
BABIES_NAMES = {v: k for k, v in BABIES_FLAGS.items()}
# codes 28 / 29: flags bit 3 (value 8), "the partner may carry" (the owner, 2026-11-16; engine story_graph.inc
# CG_FX_PARTNER_MAY_CARRY): with a partner role, at the player's partner_carry_percent the partner carries instead (any
# birth sex) when they pass the carrier's checks.  Every couple pregnancy of the new events sets it
# ("partner_may_carry": true); a reason-based one (any_birth_sex) and one with no partner never do.
PARTNER_MAY_CARRY_FLAG = 8
SKILL_BEST_FLAG = 32          # codes 9 / 15: flags bit 32, the villager's best skill (string "best")
HEALTH_RESTORE_FLAG = 1       # code 14: flags bit 0, "restore": a..b percent of the villager's earlier loss (25a)


def restored(lost: int, percent: int) -> int:
    """What a health_change "restore" gives back: `percent` of the health `lost` (rounded; story_graph.inc
    cg_restored)."""
    return (max(lost, 0) * percent + 50) // 100
EFFECT_CAPS.update({"celebrate": CAP_BEHAVIOUR, "action": CAP_BEHAVIOUR, "mood": CAP_BEHAVIOUR, "health_change": 0,
                    "skill_set": CAP_SKILLS, "damage": 0, "appearance": CAP_APPEARANCE, "die_unrecovered": CAP_VANISH,
                    "baby_lost": CAP_CANCEL, "birth_then_die": CAP_KILL,
                    "old_look": 0,         # 27: "VVFP Head Look.dll", known only at run time
                    "sex_change": 0,       # 29: known only at run time (the companions loaded)
                    "deliver_early": CAP_CANCEL,    # 30: the nursing parent's pregnancy (the adapter's deliver)
                    "presentation": 0,     # 31: "VVFP Gender Presentation.dll", known only at run time
                    "new_villager": 0, "pregnant": 0, "nursing": 0, "clone": 0, "body_swap": 0,
                    "lose_name": 0, "change_name": 0, "change_age": 0,              # 32: known only at run time
                    "cure": 0, "repair": 0, "young_look": 0,
                    "trait": 0,
                    "supply": 0,           # 38: The Tree of Life only; its puzzle solved, known only at run time
                    "trade": 0, "village": 0,   # 39, 41: known only at run time
                    "group": CAP_BEHAVIOUR,     # 40
                    "faith": 0, "join": 0, "apostasy": 0})   # 38-40: New Believers only, known at run time
# Section 38: the supplies (the item word the .cieg holds) -> the puzzle that invents each in The Tree of Life.
SUPPLY_ITEMS = {"cutting_tools": "The Cutting Tool", "soap": "Soap Invented", "cloth": "Cloth Invented"}
SUPPLY_GAME = 4
SUPPLY_MAX = 99               # an effect's change is 1..99 either way (the counts are kept 0..6, or 0..99)
# Sections 39-41 (the owner's spec of 2026-11-16/17; docs/event-collection/traders-and-effects-research.md): every
# game's goods a trader may give or take (story_graph_village.inc CG_GOODS) -> the games that keep each.  A word a
# game does not keep is story only there.
GOODS = {"food": (1, 2, 3, 4, 5), "tech": (1, 2, 3, 4, 5), "berries": (1,), "coconuts": (2,), "fish": (2,),
         "collectible": (2, 3, 4, 5), "honey": (3,), "fruit": (3,), "blackberries": (4,), "cutting_tools": (4,),
         "soap": (4,), "cloth": (4,), "noni": (5,),
         "yellow_fruit": (4,)}    # 42: "VVFP VV4 Fruit Supply.dll"'s tree, only with Yellow Fruit Trees limited
GOOD_MAX = 9999               # one supply / trade change of a good other than The Tree of Life's three supplies
GROUP_KINDS = ("relax", "swim", "dance", "pray", "celebrate", "pond", "play", "stories", "song", "chant", "speech",
               "sick", "cure", "work", "effect")
GROUP_WHOLE_ONLY = ("sick", "cure", "work")    # the whole village's only
# Section 42: a work rush's skill; the temporary effects (story_graph_village.inc CG_TEMPS) -> the game of each.
WORK_SKILLS = ("Farming", "Building", "Research", "Healing", "Parenting", "Devotion")
TEMP_EFFECTS: dict[str, int] = {}   # the owner, 2026-11-18: no vanilla event makes any of these: words only
TEMP_WORDS_ONLY = ("smarter", "inspired", "healing", "bouncy", "hiccups", "swift", "stinky_breath", "soapy_taste",
                   "nonsense_talk", "clean", "glow", "gunk", "stew_wait")
TECH_AREAS = {1: ("Spirituality", "Science", "Construction", "Medicine", "Fertility", "Farming"),
              2: ("Culture", "Science", "Engineering", "Medicine", "Exploration", "Farming"),
              3: ("Science", "Medicine", "Alchemy", "Restoration", "Leadership", "Nature", "Magic"),
              4: ("Science", "Medicine", "Learning", "Construction", "Food Mastery", "Dendrology"),
              5: ("Science", "Medicine", "Learning", "Construction", "Food Mastery", "Spirituality")}
WEATHER = {"clear": (3, 4, 5), "sun": (4, 5), "rain": (3, 4, 5), "storm": (3, 4, 5), "fog": (3, 4, 5)}
VILLAGE_WHAT = ("event_timer", "tech_level", "weather")   # the owner's final list: construction and the spawn burst are words only
EVENT_TIMER_HOURS = 72
CONSTRUCTION_MAX = 2000
VILLAGER_EFFECTS_V6 = VILLAGER_EFFECTS + ("action", "mood", "health_change", "appearance", "die_unrecovered",
                                          "baby_lost", "birth_then_die", "old_look", "sex_change",
                                          "deliver_early", "presentation", "pregnant", "nursing", "clone",
                                          "body_swap", "lose_name", "change_name", "change_age", "cure",
                                          "young_look", "faith", "join", "apostasy")
GONE_EFFECTS_V6 = GONE_EFFECTS + ("die_unrecovered", "birth_then_die")
# Section 22: each game's head and body rows (its sprite sheets' rows; the adapters' head_count / body_count).
HEAD_ROWS = {1: 20, 2: 30, 3: 30, 4: 30, 5: 30}
BODY_ROWS = {1: 20, 2: 30, 3: 30, 4: 30, 5: 30}
LOOK_RANDOM = -1              # an appearance effect's head / body: "random" (any row but the current one)
LOOK_KEEP = -2                # ... not changed
# Section 21: kinship relations (the relations table; the header is then 104 bytes).
PREF_RANDOM = "random"        # cie-v6-binary.md 24: a random like or dislike
PREF_RANDOM_FLAG = 8          # ... the effect's flags bit
LINE_FLAG = 16                # kill / vanish: the result line's other wording (cie-v6-binary.md 25, "line")
LINE_WORDS = {"kill": "injuries", "vanish": "leaves"}
PREF_REMOVE_FLAG = 16         # ... "remove": true takes the like / dislike away (random: one the villager holds)
NODE_AUTO_TEXT = 1            # cie-v6-binary.md 25: the node flags' bit for the automatic outcome lines
NODE_NEW_PAGE = 2             # cie-v6-binary.md 19a: a popup node that starts the event's one popup afresh
# Village Solidarity (the owner, 2026-11-17; src/vv_village_scores.py): a page's "solidarity" tag in the node flags'
# bits 2-3 (byte 3), in every version: 1 raise, 2 lower, 3 neutral.  Untagged nodes keep 0, so an untagged graph
# compiles to the same bytes as before.  (Bit 1 is NODE_NEW_PAGE.)
SOLIDARITY_CODES = {"raise": 1, "lower": 2, "neutral": 3}
NODE_SOLIDARITY_SHIFT = 2
NODE_SOLIDARITY_MASK = 12
RELATION_CODES = {"spouse_of": 1, "parent_of": 2, "child_of": 3, "sibling_of": 4,
                  # gap C2: wider kinship, through a living villager in between
                  "grandparent_of": 5, "grandchild_of": 6, "aunt_or_uncle_of": 7, "cousin_of": 8}
HEADER_BYTES_REL = 104
V6_CONDS = ("harmable", "special_present", "min_population", "min_children", "age", "skill_at_least",
            "has_living_child", "drew", "has_dead_relative", "is_special", "has_supply", "min_graves")
COND_CODES.update({"harmable": 9, "special_present": 10, "min_population": 11, "min_children": 12,
                   "age": 13, "skill_at_least": 14, "has_living_child": 15, "drew": 16,
                   "has_dead_relative": 17,     # 21a (gap C3)
                   "is_special": 18,            # 37: the role's villager is the Golden Child / the Tribal Chief
                   "has_supply": 19,            # 39: the village has at least n of a good to give (#813 had 18)
                   "min_graves": 20})           # 47: at least n graves (New Believers only: the game's own count)
# 47 (the owner, 2026-11-23; Heathen-Exclusive Events, E8): "at least N graves", the game's grave count as the Remembrance
# Ceremony reads it (New Believers: 0x464E90 on 0x5481A8).  New Believers only: an event that asks for it is VV5 only.
GRAVES_GAMES = (5,)
COUNT_FACTS = ("min_population", "min_children", "min_graves")   # thresholds that rise together (the facts)
ROLE_FACTS = ("age", "skill_at_least", "has_living_child", "has_dead_relative",
              "is_special")                     # run-time facts of a bound role
ONE_ROLE_FACTS = ("has_living_child", "has_dead_relative", "is_special")   # ... whose argument is the role's id


def fact_of(op: str, arg: Any) -> str:
    """The fact string of a run-time condition leaf (Context.facts; cie-v6-binary.md 8)."""
    if op == "age":
        return f"age:{arg['role']}:{arg['min']}:{arg['max'] or 0}"
    if op == "skill_at_least":
        return f"skill_at_least:{arg['role']}:{arg['skill']}:{arg['min']}"
    if op == "drew":
        return f"drew:{arg['pool']}:{arg['instance']}:{arg['item']}"
    if op == "has_supply":
        return f"has_supply:{arg['item']}:{arg['min']}"
    return f"{op}:{arg}"


def fact_role(op: str, arg: Any) -> str | None:
    return arg if op in ONE_ROLE_FACTS else arg["role"] if op in ("age", "skill_at_least") \
        else None
STATIC_CONDS = ("game", "patch", "role", "special_present", "not", "all", "any")   # a choice's "if"
TITLE_CONDS = ("game", "patch", "not", "all", "any")   # a title variant's "if": known before anyone is cast
SPECIAL_CODES = {"golden_child": 1, "tribal_chief": 2, "nursing_parent": 3}
NURSING_PARENT_MIN_AGE = 18          # years: children never carry in events (cie-v6-binary.md 22)
SPECIAL_GAMES = {"golden_child": (1,), "tribal_chief": (3,), "nursing_parent": (1, 2, 3, 4, 5)}
# cie-v6-binary.md 37: a role that PREFERS the Golden Child / the Tribal Chief (byte 9: 4, 5): they are cast when they
# may take the role, else any villager the role takes.  Allowed in every game (the owner, 2026-11-16).
PREFER_CODES = {"golden_child": 4, "tribal_chief": 5,
                # 47 (the owner's Heathen-Exclusive Events, 2026-11-23): "an elder 50 or older, or the oldest adult if
                # there is none": the oldest of the villagers the role may take (a tie drawn)
                "oldest": 6}
POOL_LINKED = 2               # 35: a pool's flags bit: it draws the item number the first linked pool drawn drew
# 35: the chief's title words (the owner, 2026-11-16): a game word of these names is the chief's title; each run draws
# one title, the same on every page (linked pools): "Chief", "leader", "elder", "headman" / "headwoman" (a cast chief's
# presentation) or "council head"; The Secret City's real Tribal Chief, cast in the event's chief role, is the Chief.
CHIEF_WORDS = ("chief", "Chief", "a_chief", "A_chief", "chiefs_possessive", "village_chief", "tribal_chief",
               "Tribal_chief")
CHIEF_TITLES = ("chief", "leader", "elder", "headman", "council head")
_CHIEF_NOUN = re.compile(r"\b(?:Tribal |tribal |TRIBAL )?(?:Chief|chief|CHIEF|Leader|leader|LEADER)\b")
PRESENT_CODES = {"golden_child": 1, "tribal_chief": 2}
PROTECTED_MODES = ("auto", "exclude", "allow")
PICK_CODES = {"random": 0, "highest": 1}
ROLE_FLAG_HARM = 16
ROLE_FLAG_PROTECT = 32
LABEL_BYTES_V6 = 95           # a version 6 label (cg_labels[7][96])
HEADER_BYTES_V6 = 96
MAX_POOLS = 1000
MAX_ITEMS = 8000
MAX_INSTANCE = 8              # {A.1} .. {A.8}
MAX_POOL_DEPTH = 3            # a pool's item may hold pool tokens, three deep at most
MAX_PICKS = 256               # pool instances a run holds (CG_MAX_PICKS)
DAMAGE_ANY = "any"
POOL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_]{0,31}$")    # an author's pool name ("_" and "@" are the compiler's)
COLLECTION_ID_RE = re.compile(r"^[a-z0-9_]{1,64}$")
KEYWORDS = ("name", "name1", "name2", "award", "award_unit", "award2")
# Engine 5ee2b3dc0: (made1) / (made2), the newest / the one before of the villagers the event made (new_villager,
# clone), body text only (never a label or a title); measured as a full name.
MADE_PLACEHOLDERS = {"made1": "$newest", "made2": "$previous",
                     "renamed": "$renamed"}     # a4f4f1d0b (33a): the latest change_name's new name
PRONOUNS_V6 = {"he/she": ("he", "she"), "his/her": ("his", "her"), "him/her": ("him", "her"),
               "his/hers": ("his", "hers"),            # engine 5ee2b3dc0: the possessive that stands alone
               "man/woman": ("man", "woman"), "himself/herself": ("himself", "herself"),
               "woman/man": ("man", "woman"), "boy/girl": ("boy", "girl"), "son/daughter": ("son", "daughter"),
               # Role-sex words (male word, female word), as the pronouns (cie-v6-binary.md 5).
               "mother/father": ("father", "mother"), "father/mother": ("father", "mother"), "mom/dad": ("dad", "mom"),
               "sister/brother": ("brother", "sister"), "aunt/uncle": ("uncle", "aunt"), "girl/boy": ("boy", "girl"),
               "lady/gentleman": ("gentleman", "lady"),
               # 35: the chief's title, as a role-sex word (a cast chief's words follow Gender Presentation)
               "headman/headwoman": ("headman", "headwoman")}
HINT_PRONOUNS = ("he/she", "him/her", "his/her", "himself/herself")   # a label name's fallback forms (section 15)
HINT_DEFAULT = "him/her"
GLYPH_FALLBACK = {";": ",", "(": "-", ")": "-", "&": "and", "%": " percent"}
FALLBACK_GAMES = (1, 2)       # A New Home and The Lost Children's fonts lack ; ( ) & %
SIZES = {"small": (1, 2), "normal": (1, 1), "large": (2, 1), "huge": (3, 1)}     # multiply, divide (rounding down)
SIZE_TABLE = {"food": {1: (200, 1500), 2: (100, 1500), 3: (200, 600), 4: (300, 300), 5: (50, 300)},
              "tech": {1: (500, 4999), 2: (500, 3000), 3: (1000, 2000), 4: (500, 5000), 5: (500, 3000)}}
AUTHORING_KEYS = ("name", "src", "text_only_reason")    # kept by normalize, never compiled (without_names drops them)
SHARED_POOLS = Path(__file__).resolve().parents[1] / "data" / "event_collection" / "shared_pools.json"
ACTIONS = Path(__file__).resolve().parents[1] / "data" / "cie_actions.json"
_ACTION_TABLE: dict | None = None


def size_range(kind: str, size: str, game: int) -> tuple[int, int]:
    """A size word's amount range in `game` (design A3): the normal range halved, doubled or tripled."""
    lo, hi = SIZE_TABLE[kind][game]
    mul, div = SIZES[size]
    return lo * mul // div, hi * mul // div


# 47 (the owner, 2026-11-23; Heathen-Exclusive Events, E9): the encampment's honoring and reflecting, New Believers
# only.  With "Memorial Actions Can Also Occur at the Heathen Hovel" installed they start through that patch's own
# entries (0x494B83 Honoring the dead, 0x494DF1 Reflecting: their walks go to the old hovel, as the Remembrance
# Ceremony sends a villager there); without it the villager sits where they are ("Sitting").  The third is the
# Remembrance Ceremony's own split: each villager one of the two, 50% each.  Never harmful (devotion).
# The owner, 2026-12-05: the words shown are the short ones ("Honoring the dead", "Reflecting", "Honoring the dead or
# reflecting").  The two short ones are also the believers' own actions (data/cie_actions.json), so the event file
# and the engine (story_graph.inc cg_encampment_kind) carry these keys instead -- never shown, never one of the game's
# action words -- and ENCAMPMENT_LABELS gives the words a player sees.
ENCAMPMENT_ACTIONS = {"encampment:honor": 1, "encampment:reflect": 2, "encampment:either": 3}
ENCAMPMENT_LABELS = {"encampment:honor": "Honoring the dead", "encampment:reflect": "Reflecting",
                     "encampment:either": "Honoring the dead or reflecting"}
# The words an event saved before 2026-12-05 holds (a player's own library copy): read as the key, never written again
# (the engine reads them too: story_graph.inc cg_encampment_kind).
ENCAMPMENT_LEGACY = {"Honoring the dead (at the encampment)": "encampment:honor",
                     "Reflecting (at the encampment)": "encampment:reflect",
                     "Honoring the dead or reflecting (at the encampment)": "encampment:either"}


def action_label(words: str) -> str:
    """The words a player sees for an action effect's `action`: the encampment's short ones, else the game's own."""
    return ENCAMPMENT_LABELS.get(ENCAMPMENT_LEGACY.get(words, words), words)


def actions(game: int) -> dict[str, dict]:
    """The game's Custom Island Event villager actions by label: {"group", "unsafe"} (data/cie_actions.json)."""
    global _ACTION_TABLE
    if _ACTION_TABLE is None:
        _ACTION_TABLE = json.loads(ACTIONS.read_text(encoding="utf-8"))["games"]
    return {a["label"]: a for a in _ACTION_TABLE[str(game)]}


def glyph_fallback(text: str, game: int, unicode: bool = False) -> str:
    """The text as A New Home and The Lost Children draw it without the Unicode Text companion (section 9)."""
    if unicode or game not in FALLBACK_GAMES:
        return text
    return "".join(GLYPH_FALLBACK.get(c, c) for c in text)
NODE_TYPES = ("popup", "question", "branch")
UNITS = {"food": "food", "tech": "tech points"}

PLACEHOLDER_RE = re.compile(r"\(([^()\n]*)\)")
PRONOUNS = {"he/she": ("he", "she"), "his/her": ("his", "her"), "him/her": ("him", "her"),
            "man/woman": ("man", "woman")}
_NAME_ALIASES = {"name1": "subject", "name2": "friend"}


def answer_letter(b: int) -> str:
    """An answer as the chances table names it: A to G (an eighth, which the checks refuse, by its number)."""
    return "ABCDEFG"[b] if 0 <= b < 7 else str(b + 1)


def answer_room(answers: int, layout: "Layout | None" = None) -> int:
    """The text lines a question's popup (and its answer's first page, shown in it) keeps for its buttons beyond the
    game's two, as story_graph.inc cg_answer_room keeps them (its CG_ANSWER_LINES table; tests/test_cie_graph_v6.py
    pins the two together).  Up to four answers: 1.5 button heights (3 lines of 20 px) each past two.  Five to
    seven (version 6): the buttons stand 1.25 heights apart (vvfp_multi_answer.h ma_step), so the first stands
    (n - 1) x 1.25 - 1.5 heights above the game's own first: ceil(2.5 (n - 1) - 3) lines; and, laid out in
    `layout`, never so many that a page keeps fewer than three text lines below the title the popup leads with
    (A New Home and The Lost Children: the title and four line breaks, 5 lines)."""
    if answers <= MAX_ANSWERS_V4:
        return ANSWER_LINES * max(0, answers - 2)
    room = -(-(5 * (answers - 1) - 6) // 2)
    if layout is None:
        return room
    most = layout.lines - (5 if layout.with_title else 0) - 3
    return max(0, most) if room > most else room


V6_EXTRA_CHARS = ";/&%"       # version 6 text adds these (VV1/VV2 show them through GLYPH_FALLBACK)


def text_char_ok(c: str, version: int = 1) -> bool:
    """story_custom.inc ce_text_char_ok, line breaks allowed; version 2 adds the double quote, which every game's
    font draws (src/vv_font_glyphs.py: A New Home's and The Lost Children's fonts hold ! " ' , . ? / ` : -);
    version 6 adds ; / & % (docs/event-collection/cie-v6-binary.md section 5)."""
    return (c.isascii() and c.isalnum()) or c in " .,!?:-'\n" or (version >= 2 and c == '"') \
        or (version >= VERSION_V6 and c in V6_EXTRA_CHARS)


# ---- Button labels (the owner, 2026-11-13: a label may run off its button, as long as it is readable) ----------
#
# Each game draws a question's two labels in its story font, centred on its button, the two buttons one above the
# other in the middle of the screen (scripts/build_cie_label_widths.py): a label is limited only by the bytes the
# companion keeps (BUTTON_BYTES) and by the screen's width, measured with the game's own font widths.

LABEL_WIDTHS = Path(__file__).resolve().parents[1] / "data" / "cie_label_widths.json"
_LABEL_TABLE: dict | None = None


def _label_table(game: int) -> dict:
    global _LABEL_TABLE
    if _LABEL_TABLE is None:
        _LABEL_TABLE = json.loads(LABEL_WIDTHS.read_text(encoding="utf-8"))["games"]
    return _LABEL_TABLE[str(game)]


def label_px(game: int, text: str) -> int:
    """`text` measured as the game measures it (its story font, ldwBurweed27)."""
    t = _label_table(game)
    if not text:
        return 0
    w = t["widths"]
    total = sum(w[ord(c) - 32] if 32 <= ord(c) < 127 else w[ord("A") - 32] for c in text)
    return total + t["spacing"] * (len(text) - 1)


# ---- Titles in The Secret City, The Tree of Life and New Believers (version 6) ---------------------------------
#
# Their island-event dialog draws the title as a string of its own, on ONE line, centred: the body draw (VV3
# 0x418510, VV4 0x416EC0, VV5 0x417660) calls the centred text draw (0x40A070 / 0x409BE0 / 0x409EB0) with the title
# [dialog+0x54], at x = [+0x848] (half the panel) and y = [+0x84C], in the dialog's font [+0x82C] -- the font the
# constructor (0x4192F0 / 0x417790 / 0x418020) copies from the text manager, the one its body text uses
# (tests/scrolling_popups_emulation.py: ldwarialbold).  Nothing wraps or cuts it.  A version 6 title is therefore
# checked by its pixels in that font (data/font_glyph_tables.json), against the width the body text gets (the panel
# less 0x28 at each side: 0x1B0 in VV3 / VV4, 0x270 in VV5), so it stands inside the panel with the text's margins;
# tests/test_cie_graph_v6.py pins the measure against the emulated stock dialog.  Versions 1-5 keep their
# 30-character rule; A New Home and The Lost Children wrap the title into the text (title_width).

FONT_TABLES = Path(__file__).resolve().parents[1] / "data" / "font_glyph_tables.json"
TITLE_FONT = "ldwarialbold"
TITLE_BOX_PX = {3: 0x200 - 0x50, 4: 0x200 - 0x50, 5: 0x2C0 - 0x50}
_TITLE_TABLE: dict = {}


def title_px(game: int, text: str) -> int:
    """`text` as the later games' dialog draws its title: each glyph's box (a character the font lacks as "A") plus
    the font's spacing between them."""
    if game not in _TITLE_TABLE:
        font = json.loads(FONT_TABLES.read_text(encoding="utf-8"))["games"][f"vv{game}"]["fonts"][TITLE_FONT]
        _TITLE_TABLE[game] = ({e[0]: e[3] - e[1] for e in font["entries"]}, font["spacing"])
    widths, spacing = _TITLE_TABLE[game]
    if not text:
        return 0
    return sum(widths.get(ord(c), widths[ord("A")]) for c in text) + spacing * (len(text) - 1)


def label_max_px(game: int) -> int:
    """The widest label the game's screen shows whole, centred."""
    return _label_table(game)["max_px"]


VILLAGER_NAMES = Path(__file__).resolve().parents[1] / "data" / "cie_villager_names.json"


@lru_cache(maxsize=None)
def villager_names(game: int) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The game's own first-name lists, male then female (scripts/build_cie_villager_names.py): a named stranger's
    name is drawn from them (cie-v6-binary.md 16)."""
    d = json.loads(VILLAGER_NAMES.read_text(encoding="utf-8"))["games"][str(game)]
    return tuple(d["male"]), tuple(d["female"])


def stranger_name_room(game: int) -> int:
    """The longest name in the game's lists: a named stranger's worst case."""
    return max(len(n) for names in villager_names(game) for n in names)


@lru_cache(maxsize=None)
def last_names(game: int) -> tuple[str, ...]:
    """The game's own list of 50 last names (the one "VVFP Last Names.dll" names from): a new name's last name
    (cie-v6-binary.md 28)."""
    return tuple(json.loads(VILLAGER_NAMES.read_text(encoding="utf-8"))["games"][str(game)]["last"])


def role_name_room(role: dict, game: int) -> int | None:
    """A stranger role's name at its widest (16; 27: a new name, a first name, a space and a last name), else None
    (a villager's: the game's name_room)."""
    if role.get("kind") != "stranger":
        return None
    if role.get("new_name_for"):
        return stranger_name_room(game) + 1 + max(len(n) for n in last_names(game))
    return stranger_name_room(game)


def label_fits(game: int, text: str) -> bool:
    """A version 6 label as shown fits: at most LABEL_BYTES_V6 bytes and the screen's width (section 15)."""
    return len(text) <= LABEL_BYTES_V6 and label_px(game, text) <= label_max_px(game)


def label_shown(label: str, g: dict, bindings: dict, game: int, aliases: dict | None = None,
                tribe: str | None = None, unicode: bool = False, picks: dict | None = None) -> str:
    """A version 6 button label as the player reads it (`g` lowered): the real names, or -- when that does not fit
    the screen (label_fits) -- every name as its role's pronoun (cie-v6-binary.md 15)."""
    real = expand_v6(label, g, bindings, picks, None, game, unicode, aliases, tribe=tribe, label=True)
    if label_fits(game, real):
        return real
    return expand_v6(label, g, bindings, picks, None, game, unicode, aliases, tribe=tribe, pronoun_names=True,
                     label=True)


class GraphError(ValueError):
    """A graph that does not pass; .problems lists every reason."""

    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


# ---- Loading: shape checks and the normalized form ----------------------------------------------------------------


def _norm_cond(c: Any, where: str, problems: list[str], version: int = 1) -> Any:
    if c is None:
        return None
    if not isinstance(c, dict) or len(c) != 1:
        problems.append(f"{where}: a condition is one of visited / role / game / patch / not / all / any"
                        + (" / harmable / special_present / min_population / min_children"
                           if version >= VERSION_V6 else ""))
        return None
    (op, arg), = c.items()
    if op in V6_CONDS:
        if version < VERSION_V6:
            problems.append(f"{where}: the condition {op} needs format version {VERSION_V6}")
            return None
        if op == "harmable" and not isinstance(arg, str):
            problems.append(f"{where}: harmable names one role")
            return None
        if op == "special_present" and arg not in PRESENT_CODES:
            problems.append(f"{where}: special_present is golden_child or tribal_chief")
            return None
        if op in COUNT_FACTS and not _int_in(arg, 1, 255):
            problems.append(f"{where}: {op} is 1..255")
            return None
        if op in ONE_ROLE_FACTS and not isinstance(arg, str):
            problems.append(f"{where}: {op} names one role")
            return None
        if op == "age":
            if isinstance(arg, dict) and arg.get("max", 0) is None:
                arg = {k: v for k, v in arg.items() if k != "max"}     # the normalized "no upper bound" reads back
            if not isinstance(arg, dict) or set(arg) - {"role", "min", "max"} or not isinstance(arg.get("role"), str) \
                    or ("min" not in arg and "max" not in arg) \
                    or not _int_in(arg.get("min", 0), 0, 120) or not _int_in(arg.get("max", 120), 1, 120) \
                    or arg.get("min", 0) > arg.get("max", 120):
                problems.append(f"{where}: age is {{\"role\": r, \"min\": years, \"max\": years}} (0..120)")
                return None
            return {op: {"role": arg["role"], "min": arg.get("min", 0), "max": arg.get("max")}}
        if op == "skill_at_least":
            if not isinstance(arg, dict) or set(arg) != {"role", "skill", "min"} or not isinstance(arg["role"], str) \
                    or not isinstance(arg["skill"], str) or not _int_in(arg["min"], 1, 100):
                problems.append(f"{where}: skill_at_least is {{\"role\": r, \"skill\": name, \"min\": 1..100}}")
                return None
            return {op: dict(arg)}
        if op == "has_supply":
            if not isinstance(arg, dict) or set(arg) != {"item", "min"} or arg["item"] not in GOODS \
                    or not _int_in(arg["min"], 0, GOOD_MAX):
                problems.append(f"{where}: has_supply is {{\"item\": a good ({', '.join(GOODS)}), \"min\": "
                                f"0..{GOOD_MAX} (0: the game keeps it now)}}")
                return None
            return {op: {"item": arg["item"], "min": arg["min"]}}
        if op == "drew":
            if not isinstance(arg, dict) or set(arg) - {"pool", "instance", "item"} \
                    or not isinstance(arg.get("pool"), str) or not isinstance(arg.get("item"), str) \
                    or not _int_in(arg.get("instance", 1), 1, MAX_INSTANCE):
                problems.append(f"{where}: drew is {{\"pool\": name, \"instance\": 1..{MAX_INSTANCE}, \"item\": text}}")
                return None
            return {op: {"pool": arg["pool"], "instance": arg.get("instance", 1), "item": arg["item"]}}
        return {op: arg}
    if op in ("visited", "role", "patch"):
        if not isinstance(arg, str):
            problems.append(f"{where}: {op} names one id")
            return None
        return {op: arg}
    if op == "game":
        games = arg if isinstance(arg, list) else [arg]
        if not games or any(not isinstance(g, int) or g not in GAMES for g in games):
            problems.append(f"{where}: game is 1..5 or a list of them")
            return None
        return {"game": sorted(set(games))}
    if op == "not":
        inner = _norm_cond(arg, where, problems, version)
        return None if inner is None else {"not": inner}
    if op in ("all", "any"):
        if not isinstance(arg, list) or not arg or len(arg) > 255:
            problems.append(f"{where}: {op} takes 1..255 conditions")
            return None
        parts = [_norm_cond(x, where, problems, version) for x in arg]
        return None if any(p is None for p in parts) else {op: parts}
    problems.append(f"{where}: unknown condition {op!r}")
    return None


def _int_in(v: Any, lo: int, hi: int) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def effect_amount(e: dict, game: int):
    """A food / tech effect's amount in `game`: an int, or (min, max) for a range -- its own for the game when it
    lists one (version 5 per_game), else the effect's."""
    per = (e.get("per_game") or {}).get(str(game))
    if per is not None:
        return per[0] if per[0] == per[1] else (per[0], per[1])
    return (e["amount"], e["max"]) if e.get("max") is not None else e["amount"]


def per_game_text(per: dict) -> str:
    """The .cieg's string for a per_game: "<game>:<min>-<max>;..." (the companion's story_graph.inc cg_per_game)."""
    return ";".join(f"{k}:{v[0]}-{v[1]}" for k, v in sorted(per.items()))


def per_game_parse(text: str) -> dict:
    out = {}
    for part in text.split(";"):
        k, _, r = part.partition(":")
        lo, _, hi = r[1:].partition("-") if r.startswith("-") else r.partition("-")
        lo = -int(lo) if r.startswith("-") else int(lo)
        out[k] = [lo, int(hi)]
    return out


_EFFECTS_V1_5 = ("food", "tech", "pay_award", "kill", "vanish", "status", "health", "preference", "skill", "sick")


def _norm_effect(e: Any, where: str, problems: list[str], version: int = 1, games: list[int] | None = None,
                 default_role: str = "subject") -> dict | None:
    """One effect normalized (_norm_effect_fields), or None with a problem.  A field of the wrong type (a list or a
    dict where a word or a number goes, a string where a number goes) is a problem, never a crash (Codex on #912)."""
    try:
        return _norm_effect_fields(e, where, problems, version, games, default_role)
    except (TypeError, AttributeError, KeyError, ValueError):
        problems.append(f"{where}: an effect's field has the wrong kind of value (a word, number or list where "
                        f"another goes)")
        return None


def _norm_effect_fields(e: Any, where: str, problems: list[str], version: int = 1, games: list[int] | None = None,
                        default_role: str = "subject") -> dict | None:
    v6 = version >= VERSION_V6
    dos = _EFFECTS_V1_5 + (V6_EFFECTS if v6 else ())
    if not isinstance(e, dict) or e.get("do") not in dos:
        if isinstance(e, dict) and e.get("do") in V6_EFFECTS:
            problems.append(f"{where}: {e['do']} needs format version {VERSION_V6}")
        else:
            problems.append(f"{where}: an effect is {{\"do\": one of {', '.join(dos)}}}")
        return None
    do = e["do"]
    known = {"do"} | ({"src"} if v6 else set())
    out: dict[str, Any] = {"do": do}
    if v6 and do in ("food", "tech") and "size" in e:
        # Version 6: a size word (design A3), expanded here into each game's own range (a version 5 per_game).
        known |= {"size", "loss", "scaled", "defer"}
        size, loss = e.get("size"), e.get("loss", False)
        if size not in SIZES or not isinstance(loss, bool):
            problems.append(f"{where}: size is one of {', '.join(SIZES)}; loss is true or false")
            size, loss = "normal", False
        for k in ("amount", "max", "per_game"):
            if k in e:
                problems.append(f"{where}: give a size or an amount, not both")
                break
        per: dict[str, list[int]] = {}
        for gn in games or []:
            lo, hi = size_range(do, size, gn)
            per[str(gn)] = [-hi, -lo] if loss else [lo, hi]
        first = per[str(games[0])] if games else [1, 1]
        out.update(amount=first[0], scaled=bool(e.get("scaled", False)), defer=bool(e.get("defer", False)))
        if first[0] != first[1]:
            out["max"] = first[1]
        out["per_game"] = per
        if out["defer"] and loss:
            problems.append(f"{where}: an award (defer) is a gain")
        if "src" in e:
            out["src"] = e["src"]
        extra = set(e) - known
        if extra:
            problems.append(f"{where}: {do} does not take {', '.join(sorted(extra))}")
        return out
    if do in ("food", "tech"):
        known |= {"amount", "max", "scaled", "defer", "per_game"}
        amount = e.get("amount")
        if not _int_in(amount, -MAX_AMOUNT, MAX_AMOUNT) or amount == 0:
            problems.append(f"{where}: {do} amount is a whole number, not 0, at most {MAX_AMOUNT} either way")
        out.update(amount=amount, scaled=bool(e.get("scaled", False)), defer=bool(e.get("defer", False)))
        if "max" in e:
            # Version 3: a range -- amount .. max, each equally likely, rolled with its page's walk (the
            # "Island Events Scale" patches then scale the roll, as they scale a fixed amount).
            hi = e["max"]
            if version < 3:
                problems.append(f"{where}: an amount range needs format version 3")
            elif not _int_in(hi, -MAX_AMOUNT, MAX_AMOUNT) or not isinstance(amount, int) or hi <= amount \
                    or (hi > 0) != (amount > 0):
                problems.append(f"{where}: {do} range: its top is above its amount, on the same side of 0")
            out["max"] = hi
        if "per_game" in e:
            per = e["per_game"]
            if version < VERSION_PER_GAME:
                problems.append(f"{where}: amounts per game need format version {VERSION_PER_GAME}")
            if not isinstance(per, dict) or not per:
                problems.append(f"{where}: per_game is {{\"<game>\": [min, max], ...}}")
                per = {}
            norm: dict[str, list[int]] = {}
            for key in sorted(per, key=str):
                pair = per[key]
                if str(key) not in {str(n) for n in range(1, 6)} or not isinstance(pair, (list, tuple)) \
                        or len(pair) != 2 or not all(_int_in(v, -MAX_AMOUNT, MAX_AMOUNT) for v in pair) \
                        or pair[0] == 0 or pair[1] < pair[0] or (pair[0] > 0) != (pair[1] > 0):
                    problems.append(f"{where}: {do} amount for game {key}: [min, max], not 0, min at most max, "
                                    "on one side of 0")
                    continue
                norm[str(key)] = [pair[0], pair[1]]
            out["per_game"] = norm
            if out["defer"] and any(lo < 0 for lo, _hi in norm.values()):
                problems.append(f"{where}: an award (defer) is a gain")
        if out["defer"] and isinstance(amount, int) and amount < 0:
            problems.append(f"{where}: an award (defer) is a gain")
    elif do == "pay_award":
        pass
    elif do == "vanish" and v6 and "line" in e:
        known |= {"role", "line"}
        out["role"] = e.get("role", default_role)
        if e["line"] != LINE_WORDS["vanish"]:
            problems.append(f"{where}: a vanish's line is \"leaves\" (or left out)")
        out["line"] = e["line"]
    elif do == "celebrate":
        known.add("who")
        who = e.get("who", "all")
        if not isinstance(who, str):
            problems.append(f"{where}: celebrate's who is all or a role")
            who = "all"
        out["who"] = who
    elif do == "damage":
        known |= {"structures", "min", "max", "size"}
        if "size" in e:
            # G9: a size word, expanded to its percent range.
            if e["size"] not in DAMAGE_SIZES or "min" in e or "max" in e:
                problems.append(f"{where}: damage size is one of {', '.join(DAMAGE_SIZES)} (and no min or max)")
            e = dict(e, min=DAMAGE_SIZES.get(e["size"], (10, 30))[0], max=DAMAGE_SIZES.get(e["size"], (10, 30))[1])
        st = e.get("structures", DAMAGE_ANY)
        if st != DAMAGE_ANY and (not isinstance(st, list) or not st or any(
                not isinstance(x, str) or not x or not x.isascii() or "," in x for x in st)
                or len(set(st)) != len(st)):
            problems.append(f"{where}: damage structures is \"any\" or a list of the game's structure names")
            st = DAMAGE_ANY
        lo, hi = e.get("min"), e.get("max")
        if not (_int_in(lo, 1, 100) and _int_in(hi, 1, 100) and lo <= hi):
            problems.append(f"{where}: damage is 1..100 percent, min <= max")
        out.update(structures=st if st == DAMAGE_ANY else list(st), min=lo, max=hi)
    elif do == "repair":
        # Code 36: the damaged structures repaired, "any" or a list (as damage's).
        known.add("structures")
        st = e.get("structures", DAMAGE_ANY)
        if st != DAMAGE_ANY and (not isinstance(st, list) or not st or any(
                not isinstance(x, str) or not x or not x.isascii() or "," in x for x in st)
                or len(set(st)) != len(st)):
            problems.append(f"{where}: repair structures is \"any\" or a list of the game's structure names")
            st = DAMAGE_ANY
        out["structures"] = st if st == DAMAGE_ANY else list(st)
    elif do == "new_villager":
        # Section 31, code 27: a random new villager, or (copy_of) one with that role's villager's looks.
        known |= {"copy_of", "age", "sex", "child_of_newest"}
        sex = e.get("sex", "random")
        if sex not in NEW_VILLAGER_SEX:
            problems.append(f"{where}: new_villager sex is random, male or female")
        elif sex != "random":
            out["sex"] = sex
        if e.get("child_of_newest", False) not in (True, False):
            problems.append(f"{where}: child_of_newest is true or false")
        elif e.get("child_of_newest"):
            out["child_of_newest"] = True
        if "copy_of" in e:
            if not isinstance(e["copy_of"], str):
                problems.append(f"{where}: new_villager copy_of names a villager role")
            out["copy_of"] = e["copy_of"]
        age = e.get("age", "any")
        if age not in NEW_VILLAGER_AGES:
            problems.append(f"{where}: new_villager age is one of {', '.join(NEW_VILLAGER_AGES)}")
            age = "any"
        if age != "any":
            out["age"] = age
    elif do == "supply":
        # Section 38: the village's cutting tools, soap or cloth bolts (The Tree of Life), min..max a gain or a loss.
        # Section 39: any game's goods (GOODS), min..max a gain or a loss (1..9999; The Tree of Life's three 1..99).
        known |= {"item", "min", "max"}
        item = e.get("item")
        if item not in GOODS:
            problems.append(f"{where}: supply item is one of {', '.join(GOODS)}")
        top = SUPPLY_MAX if item in SUPPLY_ITEMS else GOOD_MAX
        lo, hi = e.get("min"), e.get("max")
        if not (_int_in(lo, -top, top) and _int_in(hi, -top, top) and lo <= hi and (lo >= 1 or hi <= -1)):
            problems.append(f"{where}: supply min..max is a gain (1..{top}) or a loss (-{top}..-1), min <= max")
        if games is not None and item in SUPPLY_ITEMS and SUPPLY_GAME not in games:
            problems.append(f"{where}: supply changes The Tree of Life's supplies: the event must list game 4")
        elif games is not None and item in GOODS and not set(games) & set(GOODS[item]):
            problems.append(f"{where}: no game of the event keeps {item} (games {GOODS[item]})")
        out.update(item=item, min=lo, max=hi)
    elif do == "trade":
        # Section 39: give n of one good, get m of another, all or nothing.
        known |= {"give", "give_amount", "get", "get_amount"}
        for k in ("give", "get"):
            if e.get(k) not in GOODS:
                problems.append(f"{where}: trade {k} is one of {', '.join(GOODS)}")
            elif games is not None and not set(games) & set(GOODS[e[k]]):
                problems.append(f"{where}: no game of the event keeps {e[k]} (games {GOODS[e[k]]})")
        if e.get("give") == e.get("get"):
            problems.append(f"{where}: a trade gives one good and gets another")
        for k in ("give_amount", "get_amount"):
            if not _int_in(e.get(k), 1, GOOD_MAX):
                problems.append(f"{where}: trade {k} is 1..{GOOD_MAX}")
        out.update(give=e.get("give"), give_amount=e.get("give_amount"), get=e.get("get"),
                   get_amount=e.get("get_amount"))
    elif do == "group":
        # Section 40: the whole village (or one villager) takes the kind's action; sickness / cure.
        known |= {"kind", "who", "percent"}
        kind, who = e.get("kind"), e.get("who", "all")
        if kind not in GROUP_KINDS:
            problems.append(f"{where}: group kind is one of {', '.join(GROUP_KINDS)}")
        if not isinstance(who, str):
            problems.append(f"{where}: group's who is all or a role")
            who = "all"
        if kind in GROUP_WHOLE_ONLY and who != "all":
            problems.append(f"{where}: group {kind} is the whole village's (who: all)")
        if kind == "sick":
            if not _int_in(e.get("percent"), 1, 100):
                problems.append(f"{where}: group sick takes a percent 1..100")
            out["percent"] = e.get("percent")
        elif "percent" in e:
            problems.append(f"{where}: only group sick takes a percent")
        if kind == "work":
            # 42: the skill's workers work, everyone else is busy with no skill
            known.add("skill")
            if e.get("skill") not in WORK_SKILLS:
                problems.append(f"{where}: group work takes a skill, one of {', '.join(WORK_SKILLS)}")
            out["skill"] = e.get("skill")
        if kind == "effect":
            # 42: a temporary effect through the game's own setter
            known.add("effect")
            eff = e.get("effect")
            if eff in TEMP_WORDS_ONLY:
                problems.append(f"{where}: {eff} is never an event's effect: words only (potions, baths, gunk and "
                                "meditation are near puzzles)")
            elif eff not in TEMP_EFFECTS:
                problems.append(f"{where}: group effect is one of {', '.join(TEMP_EFFECTS)}")
            elif games is not None and TEMP_EFFECTS[eff] not in games:
                problems.append(f"{where}: {eff} is a game {TEMP_EFFECTS[eff]} effect: the event must list it")
            out["effect"] = eff
        out.update(kind=kind, who=who)
    elif do == "village":
        # Section 41: the next island event, a tech level, a construction, the weather.
        what = e.get("what")
        known.add("what")
        if what not in VILLAGE_WHAT:
            problems.append(f"{where}: village what is one of {', '.join(VILLAGE_WHAT)}")
        out["what"] = what
        if what in ("event_timer", "construction"):
            known |= {"min", "max"}
            lo, hi = e.get("min"), e.get("max")
            if what == "event_timer":
                ok = _int_in(lo, -EVENT_TIMER_HOURS, EVENT_TIMER_HOURS) and _int_in(hi, -EVENT_TIMER_HOURS,
                                                                                    EVENT_TIMER_HOURS) \
                    and lo <= hi and (lo >= 1 or hi <= -1)
                if not ok:
                    problems.append(f"{where}: event_timer is hours sooner (-{EVENT_TIMER_HOURS}..-1) or later "
                                    f"(1..{EVENT_TIMER_HOURS}), min <= max")
            elif not (_int_in(lo, 1, CONSTRUCTION_MAX) and _int_in(hi, 1, CONSTRUCTION_MAX) and lo <= hi):
                problems.append(f"{where}: construction is 1..{CONSTRUCTION_MAX} points, min <= max")
            out.update(min=lo, max=hi)
        elif what == "tech_level":
            known |= {"area", "step"}
            area, step = e.get("area"), e.get("step")
            if step not in (1, -1):
                problems.append(f"{where}: tech_level step is 1 or -1")
            if area is not None and (not isinstance(area, str) or (games is not None and not any(
                    area in TECH_AREAS[gn] for gn in games if gn in TECH_AREAS))):
                problems.append(f"{where}: tech_level area {area!r} is no area of the event's games")
            out.update(step=step)
            if area is not None:
                out["area"] = area
        elif what == "weather":
            known.add("weather")
            w = e.get("weather")
            if w not in WEATHER:
                problems.append(f"{where}: weather is one of {', '.join(WEATHER)}")
            elif games is not None and not set(games) & set(WEATHER[w]):
                problems.append(f"{where}: no game of the event has {w} weather (A New Home and The Lost Children "
                                "have none)")
            out["weather"] = w
    else:
        known.add("role")
        out["role"] = e.get("role", default_role)
        if do in ("pregnant", "nursing"):
            # Section 31, codes 28 / 29: the carrier (born female, 18+, unless any_birth_sex) and its partner.
            known |= {"partner", "any_birth_sex", "babies", "partner_may_carry"}
            if "babies" in e:
                if e["babies"] not in BABIES_FLAGS or isinstance(e["babies"], bool):
                    problems.append(f"{where}: {do} babies is \"roll\", 2 or 3 (left out: one)")
                else:
                    out["babies"] = e["babies"]
            if "partner" in e:
                if not isinstance(e["partner"], str) or e["partner"] == out["role"]:
                    problems.append(f"{where}: {do} partner names another villager role")
                out["partner"] = e["partner"]
            if e.get("any_birth_sex", False) not in (True, False):
                problems.append(f"{where}: any_birth_sex is true or false")
            if e.get("any_birth_sex") is True:
                out["any_birth_sex"] = True
            if e.get("partner_may_carry", False) not in (True, False):
                problems.append(f"{where}: partner_may_carry is true or false")
            elif e.get("partner_may_carry") is True:
                if "partner" not in e:
                    problems.append(f"{where}: partner_may_carry needs a partner (the partner is who may carry)")
                out["partner_may_carry"] = True
        elif do == "change_age":
            # Section 31, code 34: to an age class, or by a number (or a range) of years.
            known |= {"to", "years"}
            if ("to" in e) == ("years" in e):
                problems.append(f"{where}: change_age gives to or years, one of them")
            if "to" in e:
                if e["to"] not in CHANGE_AGE_TO:
                    problems.append(f"{where}: change_age to is one of {', '.join(CHANGE_AGE_TO)}")
                out["to"] = e["to"]
            elif "years" in e:
                y = e["years"]
                lo, hi = (y, y) if isinstance(y, int) and not isinstance(y, bool) else \
                    (tuple(y) if isinstance(y, list) and len(y) == 2 else (None, None))
                m = CHANGE_AGE_YEARS_MAX
                if not (_int_in(lo, -m, m) and _int_in(hi, -m, m) and lo <= hi and (lo, hi) != (0, 0)):
                    problems.append(f"{where}: change_age years is N or [a, b] in -{m}..{m}, a <= b, not 0")
                out["years"] = [lo, hi]
            if "max_age" in e:
                # The age cap (the last H): never past it ("never past elder": 75).
                known.add("max_age")
                if not _int_in(e["max_age"], 1, CHANGE_AGE_YEARS_MAX):
                    problems.append(f"{where}: change_age max_age is 1..{CHANGE_AGE_YEARS_MAX} years")
                out["max_age"] = e["max_age"]
        elif do == "body_swap":
            known.add("with")
            if not isinstance(e.get("with"), str) or e.get("with") == out["role"]:
                problems.append(f"{where}: body_swap with names another villager role")
            out["with"] = e.get("with")
        elif do == "change_name" and "name_of" in e:
            # Code 33, value a = the role's index + 1: the name drawn for that named stranger (cie-v6-binary.md 16,
            # 28 -- a REL event's "(Chosen)"), the same on the page and in the game (the owner, 2026-11-19).
            known.add("name_of")
            if not isinstance(e["name_of"], str) or "name" in e:
                problems.append(f"{where}: change_name name_of names a named stranger role (and gives no name)")
            out["name_of"] = e["name_of"]
        elif do == "change_name" and "name" in e:
            # Code 33: a fixed name (the effect's string; story_graph.inc refuses any other); left out: a random one.
            known.add("name")
            name = e["name"]
            if not isinstance(name, str) or not CHANGE_NAME_RE.match(name):
                problems.append(f"{where}: change_name name is 1..{CHANGE_NAME_MAX} letters, spaces, apostrophes, "
                                "hyphens or full stops, starting with a letter, no space at the end")
            out["name"] = name
        elif do == "clone" and "count" in e:
            # Code 30: one double (the default) or two (value a).
            known.add("count")
            if e["count"] not in CLONE_COUNTS or isinstance(e["count"], bool):
                problems.append(f"{where}: clone count is 1 or 2")
            if e["count"] == 2:
                out["count"] = 2      # one is the default (left out, as decompile gives it)
        if do == "action":
            known.add("action")
            act = e.get("action")
            if not isinstance(act, str) or not act or not act.isascii():
                problems.append(f"{where}: action names the game's own action words")
            out["action"] = ENCAMPMENT_LEGACY.get(act, act) if isinstance(act, str) else act
        elif do == "mood":
            known.add("mood")
            if e.get("mood") not in ("good", "bad"):
                problems.append(f"{where}: mood is good or bad")
            out["mood"] = e.get("mood")
        elif do == "health_change":
            known |= {"min", "max", "restore"}
            lo, hi = e.get("min"), e.get("max")
            if e.get("restore") is not None:
                # 14 "restore" (cie-v6-binary.md 25a): a gain of min..max PERCENT of what this villager's earlier
                # health_change on the run really took (clamped at 1); none taken, no gain.  One cast villager.
                if e["restore"] is not True or not (_int_in(lo, 1, 100) and _int_in(hi, 1, 100) and lo <= hi):
                    problems.append(f"{where}: health_change \"restore\": true takes min..max percent, 1..100")
                elif e.get("target") is not None or e.get("role") in NEW_ROLES:
                    problems.append(f"{where}: health_change \"restore\" is for one cast villager (a role)")
                out.update(min=lo, max=hi, restore=True)
            else:
                if not (_int_in(lo, -99, 99) and _int_in(hi, -99, 99) and lo <= hi) or lo == hi == 0:
                    problems.append(f"{where}: health_change is -99..99, min <= max, not 0")
                out.update(min=lo, max=hi)
        elif do == "deliver_early":
            # Section 30: the newborn's health loss beyond the early birth's own deficit (both left out: none).
            known |= {"min", "max"}
            if "min" in e or "max" in e:
                lo, hi = e.get("min"), e.get("max")
                if not (_int_in(lo, -99, -1) and _int_in(hi, -99, -1) and lo <= hi):
                    problems.append(f"{where}: deliver_early min and max are -99..-1, min <= max (or both left out)")
                out.update(min=lo, max=hi)
        elif do == "skill" and v6 and "set" in e:
            known |= {"skills", "set", "best"}
            if e.get("best") is True:
                e = dict(e, skills=["best"])
                out["best"] = True
            skills = e.get("skills")
            if not isinstance(skills, list) or not skills or not all(isinstance(s, str) for s in skills) \
                    or len(set(skills)) != len(skills):
                problems.append(f"{where}: skill lists one or more different skills")
                skills = []
            if not _int_in(e.get("set"), 0, SKILL_ADD_MAX):
                problems.append(f"{where}: skill set is 0..{SKILL_ADD_MAX}")
            if "min" in e or "max" in e:
                problems.append(f"{where}: a skill set takes no min or max")
            out.update(skills=list(skills), set=e.get("set"))
        elif do == "appearance":
            # Section 22: a head and / or body row, or "random" (any other row); fixed rows checked per game later.
            known |= {"head", "body"}
            for part in ("head", "body"):
                v = e.get(part)
                if v is None:
                    continue
                if v != "random" and not _int_in(v, 0, max(HEAD_ROWS.values()) - 1):
                    problems.append(f"{where}: appearance {part} is a row number or \"random\"")
                    continue
                out[part] = v
            if "head" not in e and "body" not in e:
                problems.append(f"{where}: appearance changes the head, the body or both")
        elif do == "presentation":
            # Section 31: the other sex's look (on, the default) or the villager's own again (off).
            known.add("on")
            on = e.get("on", True)
            if not isinstance(on, bool):
                problems.append(f"{where}: presentation on is true (the other sex's look) or false (their own)")
                on = True
            out["on"] = on
        elif do == "faith":
            # 33c / 48, code 38 (New Believers): Faith raised by 1..35 through the game's FAITH_ADD (a Heathen whose
            # Faith ends above 0 joins, the game's rule), or lowered by 1..35 (-35..-1) without ever changing sides
            # (a believer stops at 1, a Heathen at the ordinary Heathens' lowest, -67).  Elsewhere nothing.
            known.add("amount")
            n = e.get("amount")
            if not (_int_in(n, 1, FAITH_STEP_MAX) or _int_in(n, -FAITH_STEP_MAX, -1)):
                problems.append(f"{where}: faith amount is 1..{FAITH_STEP_MAX} (a rise) or "
                                f"-{FAITH_STEP_MAX}..-1 (a loss)")
                n = 1                  # reported: a safe number for the later checks (Codex on #912)
            out["amount"] = n
        if do == "die_unrecovered":
            # The owner's rule: a death with no body is ALWAYS "Unknown causes"; an author cannot word it.
            known.add("cause")
            if e.get("cause", "unknown") != "unknown":
                problems.append(f"{where}: die_unrecovered is always \"Unknown causes\" (cause is unknown or left out)")
            out["cause"] = "unknown"
        elif do in ("kill", "birth_then_die"):
            known.add("cause")
            if do == "kill" and v6 and "line" in e:
                known.add("line")
                if e["line"] != LINE_WORDS["kill"]:
                    problems.append(f"{where}: a kill's line is \"injuries\" (or left out)")
                out["line"] = e["line"]
            cause = e.get("cause", "custom" if do == "kill" else "unknown")
            cap = cause_cap()
            if not isinstance(cause, str) or not cause or len(cause) > cap or not all(
                    text_char_ok(ch) and ch != "\n" for ch in cause):
                problems.append(f"{where}: {do} cause is custom, unknown or up to {cap} allowed characters"
                                + _without_scrolling())
            out["cause"] = cause
        elif do == "status":
            known.add("status")
            if e.get("status") not in STATUS_CODES:
                problems.append(f"{where}: status is one of {', '.join(STATUS_CODES)}")
            out["status"] = e.get("status")
        elif do == "health":
            known |= {"min", "max", "value"}
            lo, hi = (e.get("value"), e.get("value")) if "value" in e else (e.get("min"), e.get("max"))
            if not (_int_in(lo, 1, HEALTH_MAX) and _int_in(hi, 1, HEALTH_MAX) and lo <= hi):
                problems.append(f"{where}: health is 1..{HEALTH_MAX} (0 is kill), min <= max")
            out.update(min=lo, max=hi)
        elif do == "preference":
            known |= {"list", "preference"} | ({"like", "dislike"} if v6 else set())
            lst, word = e.get("list"), e.get("preference")
            sugar = [k for k in ("like", "dislike") if k in e] if v6 else []
            if sugar:
                # 24: "like": w / "dislike": w is "list" + "preference"
                if len(sugar) > 1 or lst is not None or word is not None:
                    problems.append(f"{where}: a preference is \"like\" or \"dislike\" (or list + preference), "
                                    "one of them")
                lst, word = sugar[0] + "s", e[sugar[0]]
            if lst not in ("likes", "dislikes"):
                problems.append(f"{where}: preference list is likes or dislikes")
            if not isinstance(word, str):
                problems.append(f"{where}: preference names the game's own word")
            elif word == PREF_RANDOM and not v6:
                problems.append(f"{where}: a random preference needs format version {VERSION_V6}")
            out.update(list=lst, preference=word)
            if v6 and "remove" in e:
                # 24a: "remove": true takes the like / dislike away (flags bit 16; random: one the villager holds)
                known.add("remove")
                if e["remove"] not in (True, False):
                    problems.append(f"{where}: preference remove is true or false")
                if e["remove"] is True:
                    out["remove"] = True
        elif do == "skill" and "set" not in out:
            known |= {"skills", "min", "max"} | ({"best"} if v6 else set())
            if v6 and e.get("best") is True:
                e = dict(e, skills=["best"])
                out["best"] = True
            if v6 and "size" in e:
                # A size word: small 5-10, normal 10-20, large 20-40, huge 30-60 ("loss": the same, taken away).
                known |= {"size", "loss"}
                lo, hi = SKILL_SIZES.get(e["size"], (5, 10))
                if e["size"] not in SKILL_SIZES or "min" in e or "max" in e or not isinstance(e.get("loss", False), bool):
                    problems.append(f"{where}: skill size is one of {', '.join(SKILL_SIZES)} (and no min or max)")
                e = dict(e, min=-hi if e.get("loss") else lo, max=-lo if e.get("loss") else hi)
            skills = e.get("skills")
            if not isinstance(skills, list) or not skills or not all(isinstance(s, str) for s in skills) \
                    or len(set(skills)) != len(skills):
                problems.append(f"{where}: skill lists one or more different skills")
                skills = []
            lo, hi = e.get("min"), e.get("max")
            ok = _int_in(lo, 1, SKILL_ADD_MAX) and _int_in(hi, 1, SKILL_ADD_MAX) and lo <= hi
            if v6 and not ok:
                # Version 6: a loss too (both below 0), which makes the role harm-capable.
                ok = _int_in(lo, -SKILL_ADD_MAX, -1) and _int_in(hi, -SKILL_ADD_MAX, -1) and lo <= hi
            if not ok:
                problems.append(f"{where}: skill adds 1..{SKILL_ADD_MAX}"
                                + (f" (or takes -{SKILL_ADD_MAX}..-1)" if v6 else "") + ", min <= max")
            out.update(skills=list(skills), min=lo, max=hi)
    if v6 and "target" in e:
        # A group target (role byte 254): {"all": true}, {"skill": "<name>"} (50 or more) or {"random": n}.
        known.add("target")
        tg = e["target"]
        # 47 (E10): {"heathens": "all"} every ordinary Heathen, {"heathens": n} n of them at random (New Believers with
        # the row "Heathens can be selected in Island Events/Heathen-Exclusive Events"; never roles 12-17, never sick).
        hv = tg.get("heathens") if isinstance(tg, dict) else None
        ok = isinstance(tg, dict) and len(tg) == 1 and (
            tg.get("all") is True or (isinstance(tg.get("skill"), str) and tg["skill"])
            or (isinstance(tg.get("random"), int) and not isinstance(tg.get("random"), bool)
                and 1 <= tg["random"] <= 255)
            or hv == "all" or (isinstance(hv, int) and not isinstance(hv, bool) and 1 <= hv <= 255))
        if do not in TARGET_EFFECTS:
            problems.append(f"{where}: {do} takes no group target")
        elif not ok:
            problems.append(f"{where}: target is {{\"all\": true}}, {{\"skill\": name}}, {{\"random\": 1..255}}, "
                            f"{{\"heathens\": \"all\"}} or {{\"heathens\": 1..255}}")
        elif do == "preference" and out.get("preference") == PREF_RANDOM:
            problems.append(f"{where}: a group target's preference names a word (not random)")
        if "role" in e or (do == "celebrate" and "who" in e):
            problems.append(f"{where}: a group target names no role")
        out.pop("role", None)
        out.pop("who", None)
        out["target"] = dict(tg) if isinstance(tg, dict) else tg
    if v6 and "src" in e:
        out["src"] = e["src"]
    extra = set(e) - known
    if extra:
        problems.append(f"{where}: {do} does not take {', '.join(sorted(extra))}")
    return out


def normalize(data: Any, shared_pools: Any = None) -> tuple[dict, list[str]]:
    """The graph with every default filled in, and the shape problems found.  Version 6 sugar is expanded here: a
    size word into per_game, a game word's "*" into each game, include_pools into pools (from `shared_pools`, a
    dict or a path, default SHARED_POOLS), and every inline pick into its canonical form."""
    problems: list[str] = []
    if not isinstance(data, dict):
        return {}, ["the file is not a JSON object"]
    if data.get("format") != FORMAT:
        problems.append(f"format is not {FORMAT!r}")
    version = data.get("version")
    if version not in VERSIONS:
        problems.append(f"version {version!r} is not one this patcher reads ({', '.join(map(str, VERSIONS))})")
        version = VERSION
    v6 = version >= VERSION_V6
    if not v6:
        for key in ("words", "pools", "include_pools", "collection", "grammar_fixes"):
            if key in data:
                problems.append(f"{key} needs format version {VERSION_V6}")
    g: dict[str, Any] = {"format": FORMAT, "version": version}
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        problems.append("title is missing")
        title = ""
    g["title"] = title
    games = data.get("games", sorted(GAMES))
    if not isinstance(games, list) or not games or any(not isinstance(x, int) or x not in GAMES for x in games):
        problems.append("games is a list of 1..5")
        games = []
    g["games"] = sorted(set(games))
    patches = data.get("patches", [])
    if not isinstance(patches, list) or any(not isinstance(p, str) or not PATCH_RE.match(p) for p in patches):
        problems.append("patches is a list of patch ids (a-z, 0-9, _)")
        patches = []
    if len(patches) > 8:
        problems.append("at most 8 patches may be named")
    g["patches"] = list(dict.fromkeys(patches))
    tvs = data.get("title_variants")
    if tvs is not None:
        # Version 6 (cie-v6-binary.md 18): the event's title in a game or with a patch; the first whose condition
        # holds replaces "title" everywhere the title shows (the popups, the log, Pick Island Event, the library).
        if not v6:
            problems.append(f"title_variants needs format version {VERSION_V6}")
        elif not isinstance(tvs, list) or not tvs:
            problems.append("title_variants is a list of {\"if\": condition, \"title\": \"...\"}")
        else:
            fixed_tv = []
            for i, tv in enumerate(tvs):
                where = f"title variant {i + 1}"
                if not isinstance(tv, dict) or set(tv) != {"if", "title"} or not isinstance(tv["title"], str) \
                        or not tv["title"].strip():
                    problems.append(f"{where} is {{\"if\": condition, \"title\": \"...\"}}")
                    continue
                c = _norm_cond(tv["if"], where, problems, version)
                if c is None or _cond_ops(c) - set(TITLE_CONDS):
                    problems.append(f"{where}: its if may use only " + ", ".join(TITLE_CONDS))
                    continue
                fixed_tv.append({"if": c, "title": tv["title"]})
            if fixed_tv:
                g["title_variants"] = fixed_tv
    req = data.get("requirement", {})
    min_el = req.get("min_eligible", 0) if isinstance(req, dict) else None
    version = g["version"]
    if not _int_in(min_el, 0, 255):
        problems.append("requirement.min_eligible is 0..255")
        min_el = 0
    g["requirement"] = {"min_eligible": min_el}
    puzzles = req.get("puzzles") if isinstance(req, dict) else None
    if puzzles is not None:
        # Version 3: "only after a puzzle is solved", per game: {"1": ["The Cave"], ...}.  Custom Island Events
        # keep this part of the requirement: the purchase is refused until every listed puzzle of the game being
        # played is solved.
        fixed: dict[str, list[str]] = {}
        if version < 3:
            problems.append("needing a puzzle solved needs format version 3")
        elif not isinstance(puzzles, dict):
            problems.append("the puzzles needed are listed per game")
        else:
            for key, names in puzzles.items():
                gn = int(key) if isinstance(key, (int, str)) and str(key).isdigit() else None
                if gn not in GAMES or gn not in g["games"]:
                    problems.append(f"puzzles needed: {key!r} is not one of the event's games")
                    continue
                if not isinstance(names, list) or not names or any(n not in PUZZLES[gn] for n in names):
                    problems.append(f"puzzles needed: {GAMES[gn].name}'s puzzles are "
                                    + ", ".join(PUZZLES[gn]))
                    continue
                fixed[str(gn)] = list(dict.fromkeys(names))
        if fixed:
            g["requirement"]["puzzles"] = {k: fixed[k] for k in sorted(fixed)}
    if isinstance(req, dict):
        extra = set(req) - {"min_eligible", "puzzles"} - ({"if"} if v6 else set())
        if extra and v6:
            problems.append(f"requirement: unknown fields {', '.join(sorted(extra))}")
        if v6 and req.get("if") is not None:
            # Version 6: the natural roll's and Pick Island Event's condition (Custom Island Events ignore it).
            c = _norm_cond(req["if"], "requirement", problems, version)
            if c is not None:
                if _cond_ops(c) & {"visited", "harmable", "drew", *ROLE_FACTS}:
                    problems.append("requirement: its condition cannot use visited, harmable, drew, age, "
                                    "skill_at_least or has_living_child")
                g["requirement"]["if"] = c

    roles_in = data.get("roles")
    roles: dict[str, dict] = {}
    if not isinstance(roles_in, dict) or (not roles_in and not (v6 and roles_in == {})):   # v6: no roles at all
        problems.append("roles is missing")
        roles_in = {}
    kinds = ("villager", "stranger", "alias", "other") if v6 else ("villager", "stranger")
    for rid, r in roles_in.items():
        where = f"role {rid}"
        if not ID_RE.match(rid):
            problems.append(f"{where}: an id is 1..32 letters, digits or _")
        if not isinstance(r, dict) or r.get("kind") not in kinds:
            problems.append(f"{where}: kind is villager, stranger, alias or other" if v6
                            else f"{where}: kind is villager or stranger")
            continue
        if v6 and rid.lower() in KEYWORDS:
            problems.append(f"{where}: a role id cannot be {rid.lower()} (a placeholder word)")
        if r["kind"] == "other":
            # G2: the member of a two-member alias that the alias did not draw.
            extra = set(r) - {"kind", "of"}
            if not isinstance(r.get("of"), str):
                problems.append(f"{where}: an other role is \"of\": the alias role it follows")
            roles[rid] = {"kind": "other", "of": r.get("of") if isinstance(r.get("of"), str) else ""}
        elif r["kind"] == "alias":
            # Version 6: one of the listed villager roles, drawn at the start of the run.
            extra = set(r) - {"kind", "of"}
            of = r.get("of")
            if not isinstance(of, list) or not of or len(of) > 16 or any(not isinstance(x, str) for x in of) \
                    or len(set(of)) != len(of):
                problems.append(f"{where}: an alias is \"of\": a list of other villager roles")
                of = []
            roles[rid] = {"kind": "alias", "of": list(of)}
        elif r["kind"] == "stranger":
            extra = set(r) - {"kind", "sex"} - ({"named", "new_name_for", "last_name"} if v6 else set())
            new_for = r.get("new_name_for") if v6 else None
            sex = r.get("sex", "same" if new_for is not None else "random")
            if new_for is not None:
                # Section 28: a new name for a villager role -- a first name from the game's lists and, with Last
                # Names in the game, a last name; nobody is renamed.
                if sex not in ("same", "other", "random", "male", "female"):
                    problems.append(f"{where}: a new name's sex is same, other, random, male or female")
                last = r.get("last_name", "same")
                if last not in LAST_NAME_CODES:
                    problems.append(f"{where}: last_name is same, different or random")
                if not isinstance(new_for, str):
                    problems.append(f"{where}: new_name_for is a villager role")
                    new_for = ""
                if r.get("named") not in (None, True):
                    problems.append(f"{where}: a new name is named")
                roles[rid] = {"kind": "stranger", "sex": sex, "named": True, "new_name_for": new_for,
                              "last_name": last}
                if extra:
                    problems.append(f"{where}: unknown fields {', '.join(sorted(extra))}")
                continue
            if r.get("last_name") is not None:
                problems.append(f"{where}: last_name is for a new name (new_name_for) only")
            if sex not in ("random", "male", "female"):
                problems.append(f"{where}: a stranger's sex is random, male or female")
            roles[rid] = {"kind": "stranger", "sex": sex}
            if v6 and r.get("named") is not None:
                # Section 16: a first name from the game's own lists, drawn at bind time.
                if not isinstance(r["named"], bool):
                    problems.append(f"{where}: named is true or false")
                elif r["named"]:
                    roles[rid]["named"] = True
        else:
            extra = set(r) - {"kind", "optional", "sex", "min_age", "exclude_nursing", "exclude_special",
                              "believers_only", "max_age_gap"}
            sex = r.get("sex", "any")
            if sex not in ("any", "male", "female"):
                problems.append(f"{where}: a villager's sex is any, male or female")
            min_age = r.get("min_age", NURSING_PARENT_MIN_AGE if r.get("special") == "nursing_parent" else 14)
            if not _int_in(min_age, 0, 80):
                problems.append(f"{where}: min_age is 0..80 years")
            if v6:
                extra -= {"max_age", "skill", "special", "protected", "relation", "speaks", "heathen_ok", "prefer",
                          "heathens"}
                roles[rid] = _norm_role_v6(r, where, problems, sex, min_age)
                if r.get("heathens") is not None:
                    # 45: the row's Heathens ("allowed" / "kin" / "only"; "never" is the default and is dropped)
                    if not isinstance(r["heathens"], str) or r["heathens"] not in HEATHENS_MODES:
                        problems.append(f"{where}: heathens is never, allowed, kin or only")
                    elif r.get("heathen_ok"):
                        problems.append(f"{where}: give heathens or heathen_ok, not both")
                    elif r["heathens"] != "never":
                        roles[rid]["heathens"] = r["heathens"]
                if r.get("prefer") is not None:
                    # 35: the role prefers the Golden Child / the Tribal Chief (any game; cast when they may be)
                    if r["prefer"] not in PREFER_CODES:
                        problems.append(f"{where}: prefer is golden_child, tribal_chief or oldest")
                    elif r.get("special") is not None:
                        problems.append(f"{where}: give special or prefer, not both")
                    else:
                        roles[rid]["prefer"] = r["prefer"]
                for flag in ("speaks", "heathen_ok"):
                    # 32 / 33c: "speaks": true (the role's words have them speak; never a story-mute villager),
                    # "heathen_ok": true (New Believers: an Isolan's role, cast only among the Heathens)
                    if flag in r:
                        if not isinstance(r[flag], bool):
                            problems.append(f"{where}: {flag} is true or false")
                        elif r[flag]:
                            roles[rid][flag] = True
                rel = r.get("relation")
                if rel is not None:
                    # Section 21: one kinship relation to another villager role the event needs.
                    if not isinstance(rel, dict) or len(rel) != 1 or next(iter(rel)) not in RELATION_CODES \
                            or not isinstance(next(iter(rel.values())), str):
                        problems.append(f"{where}: relation is {{one of {', '.join(RELATION_CODES)}: a role}}")
                    else:
                        roles[rid]["relation"] = dict(rel)
            else:
                roles[rid] = {"kind": "villager", "optional": bool(r.get("optional", False)), "sex": sex,
                              "min_age": min_age, "exclude_nursing": bool(r.get("exclude_nursing", True)),
                              "exclude_special": bool(r.get("exclude_special", True)),
                              "believers_only": bool(r.get("believers_only", True))}
            gap = r.get("max_age_gap")
            if gap is not None:
                # Version 3: at most `years` apart from another villager role (both bound: the purchase is refused
                # when no pair fits, as when no villager fits a role).
                if version < 3:
                    problems.append(f"{where}: an age gap needs format version 3")
                elif not isinstance(gap, dict) or set(gap) != {"role", "years"} or not isinstance(gap["role"], str) \
                        or not _int_in(gap["years"], 0, MAX_AGE_GAP):
                    problems.append(f"{where}: an age gap is 0..{MAX_AGE_GAP} years from another role")
                else:
                    roles[rid]["max_age_gap"] = {"role": gap["role"], "years": gap["years"]}
        if extra:
            problems.append(f"{where}: unknown fields {', '.join(sorted(extra))}")
    if v6:
        # Version 6: any id; the first role is a villager the event needs or a stranger (G7; an unprefixed
        # placeholder names "subject" when there is one, else the first role, as the companion's cg_parse_ph does).
        first = next(iter(roles.values()), None)
        if first is not None and first["kind"] != "stranger" and (first["kind"] != "villager" or first["optional"]):
            problems.append("the first role is a villager the event needs (not optional) or a stranger")
        lower = [r.lower() for r in roles]
        if len(set(lower)) != len(lower):
            problems.append("two role ids differ only in capitals")
        for rid, r in roles.items():
            if r["kind"] == "alias":
                for m in r["of"]:
                    if m == rid or roles.get(m, {}).get("kind") != "villager":
                        problems.append(f"role {rid}: an alias's members are other villager roles ({m!r} is not)")
                # Members in role order: the .cieg keeps them as a mask, and the draw takes them in that order.
                r["of"] = [m for m in roles if m in r["of"]] + [m for m in r["of"] if m not in roles]
            elif r["kind"] == "other":
                alias = roles.get(r["of"])
                if alias is None or alias["kind"] != "alias" or len(alias["of"]) != 2:
                    problems.append(f"role {rid}: an other role follows an alias of exactly two villager roles")
            elif r["kind"] == "stranger" and r.get("new_name_for") is not None:
                of = roles.get(r["new_name_for"])
                if of is None or of["kind"] != "villager" or of.get("optional"):
                    problems.append(f"role {rid}: a new name is for a villager role the event needs (not optional)")
            elif r["kind"] == "villager" and r.get("special") and \
                    any(gn not in SPECIAL_GAMES[r["special"]] for gn in g["games"]):
                problems.append(f"role {rid}: {r['special']} is only in "
                                + ", ".join(GAMES[x].name for x in SPECIAL_GAMES[r["special"]]))
    else:
        if roles and next(iter(roles)) != "subject":
            problems.append("the first role is subject")
    if "subject" in roles and (roles["subject"]["kind"] != "villager" or roles["subject"].get("optional")) \
            and not (v6 and roles["subject"]["kind"] == "stranger"):
        problems.append("subject is a villager the event needs (not optional)")
    if len(roles) > 16:
        problems.append("at most 16 roles")
    for rid, r in roles.items():
        gap = r.get("max_age_gap")
        if gap is None:
            continue
        other = roles.get(gap["role"])
        if gap["role"] == rid or other is None or other["kind"] != "villager":
            problems.append(f"role {rid}: the age gap names another villager role")
        elif other.get("max_age_gap", {}).get("role") == rid:
            problems.append(f"role {rid}: give the age gap on one of the two roles only")
    for rid, r in roles.items():
        rel = r.get("relation")
        if rel is None:
            continue
        (kind, to), = rel.items()
        other = roles.get(to)
        if to == rid or other is None or other["kind"] != "villager" or other.get("optional"):
            problems.append(f"role {rid}: {kind} names another villager role the event needs (not optional)")
    g["roles"] = roles

    start = data.get("start")
    g["start"] = start if isinstance(start, str) else ""
    nodes_in = data.get("nodes")
    if not isinstance(nodes_in, dict) or not nodes_in:
        problems.append("nodes is missing")
        nodes_in = {}
    if len(nodes_in) > MAX_NODES:
        problems.append(f"at most {MAX_NODES} nodes")
    nodes: dict[str, dict] = {}
    node_keys = {"type", "popup", "join", "text", "variants", "effects", "children", "choices", "else", "summary",
                 "outcome", "name", "solidarity"} | ({"src", "text_only_reason", "title", "auto_text", "new_page"} if v6
                                                    else set())
    pool_names = pool_names_of(data) if v6 else set()
    canon = (lambda s: _canon_text(s, pool_names)) if v6 else (lambda s: s)
    default_role = default_role_of(roles) if v6 else "subject"
    for nid, n in nodes_in.items():
        where = f"node {nid}"
        if not ID_RE.match(nid):
            problems.append(f"{where}: an id is 1..32 letters, digits or _")
        if not isinstance(n, dict):
            problems.append(f"{where}: not an object")
            continue
        extra = set(n) - node_keys
        if extra:
            problems.append(f"{where}: unknown fields {', '.join(sorted(extra))}")
        t = n.get("type", "popup")
        if t not in NODE_TYPES:
            problems.append(f"{where}: type is popup, question or branch")
            t = "popup"
        popup = n.get("popup", "new")
        join = n.get("join", "space")
        if popup not in ("new", "append") or join not in ("space", "paragraph"):
            problems.append(f"{where}: popup is new or append; join is space or paragraph")
        text = n.get("text", "")
        if not isinstance(text, str):
            problems.append(f"{where}: text is a string")
            text = ""
        text = canon(text)
        variants = []
        vkeys = {"if", "text"} | ({"src"} if v6 else set())
        for i, v in enumerate(n.get("variants", []) or []):
            if not isinstance(v, dict) or not isinstance(v.get("text"), str) or "if" not in v or set(v) - vkeys:
                problems.append(f"{where}: variant {i + 1} is {{\"if\": condition, \"text\": \"...\"}}")
                continue
            variants.append({"if": _norm_cond(v["if"], f"{where} variant {i + 1}", problems, version),
                             "text": canon(v["text"])})
            if v6 and "src" in v:
                variants[-1]["src"] = v["src"]
        effects = [x for x in (_norm_effect(e, f"{where} effect {i + 1}", problems, version, g["games"], default_role)
                               for i, e in enumerate(n.get("effects", []) or [])) if x is not None]
        children = []
        for i, c in enumerate(n.get("children", []) or []):
            cw = f"{where} child {i + 1}"
            if not isinstance(c, dict) or not isinstance(c.get("next"), str) or set(c) - {"next", "weight", "if", "else"}:
                problems.append(f"{cw}: a child is {{\"next\": id, \"weight\": n, \"if\": condition, \"else\": id}}")
                continue
            w = c.get("weight", 1)
            if not _int_in(w, 1, MAX_WEIGHT):
                problems.append(f"{cw}: weight is a whole number 1..{MAX_WEIGHT}")
            els = c.get("else")
            if els is not None and not isinstance(els, str):
                problems.append(f"{cw}: else names a node")
                els = None
            if els is not None and "if" not in c:
                problems.append(f"{cw}: an else needs an if")
            children.append({"next": c["next"], "weight": w, "if": _norm_cond(c.get("if"), cw, problems, version),
                             "else": els})
        choices = []
        ckeys = {"label", "next"} | ({"if", "src"} if v6 else set())
        for i, c in enumerate(n.get("choices", []) or []):
            if not isinstance(c, dict) or not isinstance(c.get("label"), str) or not isinstance(c.get("next"), str) \
                    or set(c) - ckeys:
                problems.append(f"{where} choice {i + 1}: a choice is {{\"label\": \"...\", \"next\": id}}"
                                + (" (and \"if\")" if v6 else ""))
                continue
            choices.append({"label": canon(c["label"]), "next": c["next"]})
            if v6:
                # Version 6: a choice shown only when its (static) condition holds.
                cif = _norm_cond(c.get("if"), f"{where} choice {i + 1}", problems, version)
                if cif is not None and _cond_ops(cif) - set(STATIC_CONDS):
                    problems.append(f"{where} choice {i + 1}: a choice's if uses only game, patch, role and "
                                    "special_present (with not, all, any)")
                choices[-1]["if"] = cif
                if "src" in c:
                    choices[-1]["src"] = c["src"]
        els = n.get("else")
        if els is not None and not isinstance(els, str):
            problems.append(f"{where}: else names a node")
            els = None
        name = n.get("name", "")
        if name != "" and name_problem(name):
            problems.append(f"{where}: its name {name_problem(name)}")
            name = ""
        summary, outcome = n.get("summary", ""), n.get("outcome", "")
        if not isinstance(summary, str) or not isinstance(outcome, str) or not (summary + outcome).isascii():
            problems.append(f"{where}: summary and outcome are plain ASCII words")
            summary, outcome = "", ""
        if t == "question":
            top = MAX_ANSWERS if v6 else MAX_ANSWERS_V4
            if version >= VERSION_ANSWERS and not MIN_ANSWERS <= len(choices) <= top:
                problems.append(f"{where}: a question has {MIN_ANSWERS} to {top} answers"
                                + ("" if v6 or len(choices) < MIN_ANSWERS or len(choices) > MAX_ANSWERS
                                   else f" (five to seven need format version {VERSION_V6})"))
            elif version < VERSION_ANSWERS and len(choices) != 2:
                problems.append(f"{where}: a question has exactly two choices" + (
                    " (three or four answers need format version 4)" if 2 < len(choices) <= MAX_ANSWERS_V4 else ""))
            if children or els is not None or popup != "new":
                problems.append(f"{where}: a question has choices only (no children, else or append)")
            if version >= 2 and n.get("effects"):
                problems.append(f"{where}: a question makes no changes (put them on the page before it, or on an "
                                "answer's page)")
        elif choices:
            problems.append(f"{where}: only a question has choices")
        if t == "branch" and (text or variants):
            problems.append(f"{where}: a branch has no text")
        if t in ("popup", "question") and not text.strip():
            problems.append(f"{where}: a {t} needs text")
        nodes[nid] = {"type": t, "popup": popup if t == "popup" else "new", "join": join, "text": text,
                      "variants": variants, "effects": effects, "children": children, "choices": choices,
                      "else": els, "summary": summary, "outcome": outcome}
        if name:
            nodes[nid]["name"] = name   # only when given: a graph without names normalizes as before
        sol = n.get("solidarity")
        if sol is not None:
            # Village Solidarity (any version): the page raises, lowers or leaves the village's score; kept only
            # when given, so an untagged graph normalizes and compiles exactly as before.
            if not isinstance(sol, str) or sol not in SOLIDARITY_CODES:   # a list or object is a problem, never a crash
                problems.append(f"{where}: solidarity is raise, lower or neutral")
            elif t == "branch":
                problems.append(f"{where}: a branch shows no page, so it has no solidarity tag")
            else:
                nodes[nid]["solidarity"] = sol
        if v6:
            for k in ("src", "text_only_reason"):
                if k in n:
                    if not isinstance(n[k], str):
                        problems.append(f"{where}: {k} is a string")
                    nodes[nid][k] = n[k]
            ntitle = n.get("title")
            if ntitle is not None:
                # Per-node popup title (cie-v6-binary.md 14): in force from this node's page on.
                if not isinstance(ntitle, str) or not ntitle.strip():
                    problems.append(f"{where}: its popup title is a string (leave it out for none)")
                elif t == "branch":
                    problems.append(f"{where}: a branch shows no text, so it has no popup title")
                else:
                    nodes[nid]["title"] = ntitle
            auto = n.get("auto_text")
            if auto is not None:
                # 25: the node's effects told in automatic lines after its text (kept only when on).
                if not isinstance(auto, bool):
                    problems.append(f"{where}: auto_text is true or false")
                elif auto and t != "popup":
                    problems.append(f"{where}: auto_text is only on a popup node")
                elif auto:
                    nodes[nid]["auto_text"] = True
            fresh = n.get("new_page")
            if fresh is not None:
                # 19a: with Scrolling Popups, a popup that starts the event's one popup afresh (a scroll page of its
                # own, as after a question), so no popup's text passes what the game's popup holds.
                if not isinstance(fresh, bool):
                    problems.append(f"{where}: new_page is true or false")
                elif fresh and (t != "popup" or n.get("popup", "new") != "new"):
                    problems.append(f"{where}: new_page is only on a popup node that opens a new popup")
                elif fresh:
                    nodes[nid]["new_page"] = True
    g["nodes"] = nodes
    if v6:
        _normalize_v6_extras(data, g, problems, shared_pools)
    return g, problems


# ---- Version 6: roles, words, pools, the collection block, inline picks -------------------------------------------


def default_role_of(roles: dict) -> str:
    """The role an unprefixed placeholder or effect names: "subject" when there is one, else the first role."""
    return "subject" if "subject" in roles else next(iter(roles), "subject")


def _cond_ops(c: Any) -> set[str]:
    if c is None:
        return set()
    (op, arg), = c.items()
    if op == "not":
        return {op} | _cond_ops(arg)
    if op in ("all", "any"):
        out = {op}
        for x in arg:
            out |= _cond_ops(x)
        return out
    return {op}


def _norm_role_v6(r: dict, where: str, problems: list[str], sex: str, min_age: Any) -> dict:
    """A version 6 villager role: requirements (sex, ages, skill, special) and safety (protected, believers_only).
    exclude_nursing / exclude_special normalise into protected (either false: "allow")."""
    protected = r.get("protected")
    if protected is None:
        protected = "allow" if r.get("exclude_nursing", True) is False or r.get("exclude_special", True) is False \
            else "auto"
    elif "exclude_nursing" in r or "exclude_special" in r:
        problems.append(f"{where}: give protected, not exclude_nursing or exclude_special")
    if protected not in PROTECTED_MODES:
        problems.append(f"{where}: protected is auto, exclude or allow")
        protected = "auto"
    max_age = r.get("max_age")
    if max_age is not None and (not _int_in(max_age, 1, 80) or (_int_in(min_age, 0, 80) and max_age < min_age)):
        problems.append(f"{where}: max_age is 1..80 years, at least min_age")
    skill = r.get("skill")
    if skill is not None:
        names = skill.get("names") if isinstance(skill, dict) else None
        smin = skill.get("min", 1) if isinstance(skill, dict) else None
        pick = skill.get("pick", "random") if isinstance(skill, dict) else None
        known_skills = {s for gm in GAMES.values() for s in gm.skills}
        if not isinstance(skill, dict) or set(skill) - {"names", "min", "pick"} or not isinstance(names, list) \
                or not names or any(n not in known_skills for n in names) or len(set(names)) != len(names) \
                or not _int_in(smin, 0, 100) or pick not in PICK_CODES:
            problems.append(f"{where}: skill is {{\"names\": [skills], \"min\": 0..100, \"pick\": random or "
                            f"highest}} (skills: {', '.join(sorted(known_skills))})")
            skill = None
        else:
            skill = {"names": list(names), "min": smin, "pick": pick}
    special = r.get("special")
    if special is not None and special not in SPECIAL_CODES:
        problems.append(f"{where}: special is golden_child, tribal_chief or nursing_parent")
        special = None
    if special == "nursing_parent" and _int_in(min_age, 0, 80) and min_age < NURSING_PARENT_MIN_AGE:
        # Children never carry in events (the owner, 2026-11-15); the engine never casts one either
        # (story_graph.inc CG_NURSING_MIN_AGE).  baby_lost acts only on such a role.
        problems.append(f"{where}: a nursing_parent role has min_age {NURSING_PARENT_MIN_AGE} or more")
    return {"kind": "villager", "optional": bool(r.get("optional", False)), "sex": sex, "min_age": min_age,
            "max_age": max_age, "skill": skill, "special": special, "protected": protected,
            "believers_only": bool(r.get("believers_only", True))}


_INLINE_WEIGHT = re.compile(r"^(\d+):(.*)$", re.S)
_TOKEN_V6 = re.compile(r"\\.|\([^()\n]*\)|\{(?:[^{}\n]|\{@[A-Za-z0-9_]+\})*\}")   # a game word may sit in a pick
TRIBE_WORDS = ("tribe", "Tribe")          # G5: built-in game words, filled at run time with the save's tribe name
TRIBE_ROOM = {1: 31, 2: 31, 3: 19, 4: 19, 5: 19}   # the longest tribe name each game makes (src/vv_tribe_rename.py)
NO_TRIBE = {"tribe": "the village", "Tribe": "The village"}
DAMAGE_SIZES = {"small": (10, 30), "normal": (25, 50), "large": (50, 75), "huge": (75, 100)}    # G9
SKILL_SIZES = {"small": (5, 10), "normal": (10, 20), "large": (20, 40), "huge": (30, 60)}
_POOL_TOKEN = re.compile(r"^([A-Za-z0-9_@][A-Za-z0-9_]{0,32})(?:\.([1-9]))?$")


# Count tokens (engine 0853e8327, cie-v6-binary.md 33): {#babies:A|B|C} / {#made:A|B|C} in body text only; A for a
# count of 1 (or 0 / unknown), B for 2, C for 3 or more; 1-3 options of 1-40 bytes of plain text.
COUNT_KINDS = ("babies", "made")
COUNT_OPTION_RE = re.compile(r"[A-Za-z0-9 ,:\-'\";/&%]*")    # the option's text outside its placeholders
COUNT_OPTION_MAX = 160                                          # bytes (engine 5ee2b3dc0)


def parse_count(inner: str) -> tuple:
    """'#babies:a baby|twins|triplets' -> ("count", "babies", [options]); ("bad", why) when malformed."""
    kind, _, rest = inner[1:].partition(":")
    opts = rest.split("|") if rest else []
    def ok(o: str) -> bool:
        outside = re.sub(r"\([^()\n]*\)", "", o)
        return 1 <= len(o.encode("utf-8")) <= COUNT_OPTION_MAX and bool(COUNT_OPTION_RE.fullmatch(outside))
    if kind not in COUNT_KINDS or not 1 <= len(opts) <= 3 or not all(ok(o) for o in opts):
        return ("bad", f"a count is {{#babies:A|B|C}} or {{#made:A|B|C}}: 1-3 options of 1-{COUNT_OPTION_MAX} "
                       "bytes of letters, digits, spaces, , : - ' \" ; / & % and placeholders (no braces, line "
                       "breaks or . ! ?)")
    return ("count", kind, opts)


def count_option(opts: list[str], n: int) -> str:
    """The option a count of n shows: A for 1 (or 0 / unknown), B for 2, C for 3 or more (the last one there is)."""
    i = 0 if n <= 1 else 1 if n == 2 else 2
    return opts[min(i, len(opts) - 1)]


def parse_inline(inner: str) -> list[tuple[int, str]] | None:
    """'3:red|1:blue' -> [(3, 'red'), (1, 'blue')]; None when it is not an inline pick of two or more."""
    if "|" not in inner or inner.startswith("#"):       # a count token is never a pick
        return None
    out = []
    for alt in inner.split("|"):
        m = _INLINE_WEIGHT.match(alt)
        w, t = (int(m.group(1)), m.group(2)) if m else (1, alt)
        out.append((w, t))
    return out


def inline_text(alts: list[tuple[int, str]]) -> str:
    """The canonical inline pick: "{a|b}" with equal weights of 1, else every weight written."""
    if all(w == 1 for w, _ in alts):
        return "{" + "|".join(t for _, t in alts) + "}"
    return "{" + "|".join(f"{w}:{t}" for w, t in alts) + "}"


def _canon_text(text: str, pools: Iterable[str] | None = None) -> str:
    """Version 6 text with each inline pick in its canonical form.  With `pools` (the event's pool names), a
    one-option brace {x} whose x cannot be a list or game-word name (a space, or a character outside a name) is
    just its text (G4); an identifier-shaped {x} stays, and the checks refuse it unless it names a list."""
    names = set(pools) if pools is not None else None

    def one(m: re.Match) -> str:
        raw = m.group(0)
        if raw[0] != "{":
            return raw
        inner = raw[1:-1]
        alts = parse_inline(inner)
        if alts is not None:
            return inline_text(alts)
        if names is None or inner.startswith(("@", "#")):
            return raw
        tok = _POOL_TOKEN.match(inner)
        return raw if tok else inner          # identifier-shaped: a list (checked), never text (G4)
    return _TOKEN_V6.sub(one, text) if isinstance(text, str) else text


# ---- Sentence case (the owner, 2026-11-14: "the entire event text is shown in sentence case") ----------------------
# docs/event-collection/cie-v6-binary.md 20; story_graph.inc cg_sentence_case is the same rule, byte for byte.
# The source writes some lines and labels in ALL CAPS ("TELL (NAME1) TO STOP BEFORE ANYONE IS HURT."); they are SHOWN
# in sentence case ("Tell Ana to stop before anyone is hurt."); the data is never changed.  Capitals that mean
# something are kept: emphasis, speech and shouting.  On version 6 text, before anything in it is filled in:
#   * a WORD is a run of letters (A-Z, a-z, and the Latin-1 letters 0xC0-0xFF but x 0xD7 and / 0xF7), with an
#     apostrophe between two letters inside it; it has a lower-case letter or not.  Placeholders "(...)", picks
#     "{...}", escapes "\\x", digits and punctuation are not words;
#   * a SENTENCE ends after a run of . ! ? and at a line's end;
#   * QUOTED text is inside " ... " or the cp1252 curly quotes 0x93 ... 0x94, or ' ... ' (a ' opens when the unit
#     before it is not a letter, digit, placeholder or pick and one follows it; it closes when no letter or digit
#     follows it); a line break ends a quotation;
#   * shown in sentence case: outside quotations, a LABEL (a button) with no lower-case letter in it
#     and a word of two or more letters; and, outside quotations, a story SENTENCE with no lower-case letter, a word of
#     two or more letters and no "!" (a shouted "CLOSE IT!" or "WHAT?!" stays).  Anything else is kept as written:
#     "it was HUGE", "I said DO NOT TOUCH the pot", any speech in quotation marks;
#   * in sentence case every letter is made lower case, and a placeholder's letters too (so "(NAME1)" shows the name
#     in its own case, "(HE)" "he"); then the first letter of a word or placeholder that starts a sentence (the text's
#     or a line's start, after . ! or ?, past spaces and quotation marks) is made a capital, and the
#     word "I" (also in "I'm", "I'll", "I've", "I'd") and the island's name ("Isola", "Isolan", with "'s" too) keep
#     a capital.  Villagers' names keep their own capitals: they are filled in afterwards.
#   * A pool's item is cased on its own the same way, its start not a sentence's start.
# A TITLE in capitals (no lower-case letter, one word of two or more letters) is shown in title case: each word's
# first letter a capital, the rest lower case ("THE PARENT'S LESSON" -> "The Parent's Lesson").

def _is_upper(c: str) -> bool:
    o = ord(c)
    return 0x41 <= o <= 0x5A or (0xC0 <= o <= 0xDE and o != 0xD7)


def _is_lower(c: str) -> bool:
    o = ord(c)
    return 0x61 <= o <= 0x7A or (0xDF <= o <= 0xFF and o != 0xF7)


def _is_letter(c: str) -> bool:
    return _is_upper(c) or _is_lower(c)


def _to_lower(c: str) -> str:
    return chr(ord(c) + 0x20) if _is_upper(c) else c


def _to_upper(c: str) -> str:
    o = ord(c)
    return chr(o - 0x20) if (0x61 <= o <= 0x7A or (0xE0 <= o <= 0xFE and o != 0xF7)) else c


_SENTENCE_QUOTES = " \"'\x93\x94"
_SENTENCE_MARKS = ".!?"
_PROPER_NAMES = ("isola", "isolan")         # the island's name keeps its capital ("Isola's" too)


def _units(text: str) -> list[tuple[str, str]]:
    """`text` as units: ("c", one character) for plain text, ("ph" / "brace" / "esc", raw) for a token."""
    out: list[tuple[str, str]] = []
    for kind, raw in text_tokens(text):
        if kind == "lit":
            out.extend(("c", ch) for ch in raw)
        else:
            out.append((kind, raw))
    return out


def _ph_word_at(raw: str) -> int:
    """Where a placeholder's word starts (its capital goes there): after its last "." before any "|"."""
    inner = raw[1:-1].partition("|")[0]
    return 1 + inner.rfind(".") + 1


def _sentence_start(units: list[tuple[str, str]], at: int, item: bool) -> bool:
    k = at - 1
    while k >= 0 and units[k][0] == "c" and units[k][1] in _SENTENCE_QUOTES:
        k -= 1
    if k < 0:
        return not item
    kind, ch = units[k]
    return kind == "c" and ch in ".!?\n"


def _alnum(unit: tuple[str, str]) -> bool:
    return unit[0] == "c" and (_is_letter(unit[1]) or "0" <= unit[1] <= "9")


def sentence_case(text: str, item: bool = False, label: bool = False) -> str:
    """Version 6 text with its capitals shown in sentence case where they mean nothing (the rule above).  `item`: a
    pool's item (its start is not a sentence's start); `label`: a button's label (decided as a whole)."""
    if not isinstance(text, str) or not any(_is_upper(c) for c in text):
        return text
    return _sentence_case(text, bool(item), bool(label))


@lru_cache(maxsize=1 << 16)
def _sentence_case(text: str, item: bool, label: bool) -> str:
    """sentence_case's work, kept per text (a pure function of its arguments: a big event's walk asks for the same
    pool items' worst cases on every history)."""
    units = _units(text)
    n = len(units)
    # The words: (first unit, last unit + 1, letters, has a lower-case letter).
    words: list[list] = []
    k = 0
    while k < n:
        kind, ch = units[k]
        if kind == "c" and _is_letter(ch):
            start = k
            while k < n and units[k][0] == "c" and (_is_letter(units[k][1]) or (
                    units[k][1] == "'" and k > start and k + 1 < n and units[k + 1][0] == "c"
                    and _is_letter(units[k + 1][1]))):
                k += 1
            chars = [units[j][1] for j in range(start, k)]
            words.append([start, k, sum(1 for c in chars if _is_letter(c)), any(_is_lower(c) for c in chars)])
            continue
        k += 1
    # Quotations, sentences (each: a lower-case letter, a word of two or more letters, a "!") and each unit's.
    quoted = [False] * n
    sent = [0] * n
    sentences: list[list[bool]] = [[False, False, False]]
    q = 0                                   # 0 none, 1 in " ... " (or 0x93 ... 0x94), 2 in ' ... '
    for k in range(n):
        kind, ch = units[k]
        if k > 0 and (units[k - 1] == ("c", "\n") or (
                units[k - 1][0] == "c" and units[k - 1][1] in _SENTENCE_MARKS
                and not (kind == "c" and ch in _SENTENCE_MARKS))):
            sentences.append([False, False, False])
        sent[k] = len(sentences) - 1
        if kind == "c":
            if ch == "\n":
                q = 0
            elif q == 0 and ch in "\"\x93":
                q = 1
            elif q == 1 and ch in "\"\x94":
                q = 0
            elif ch == "'":
                if q == 0 and (k == 0 or (units[k - 1][0] == "c" and not _alnum(units[k - 1]))) and k + 1 < n \
                        and units[k + 1] not in (("c", " "), ("c", "\n")):
                    q = 2
                elif q == 2 and (k + 1 >= n or not _alnum(units[k + 1])):
                    q = 0
            elif ch == "!":
                sentences[-1][2] = True
        quoted[k] = q != 0
    for w in words:
        sentences[sent[w[0]]][0] |= w[3]
        sentences[sent[w[0]]][1] |= w[2] >= 2
    label_caps = label and not any(w[3] for w in words) and any(w[2] >= 2 for w in words)
    conv = [not quoted[k] and (label_caps if label else (
        not sentences[sent[k]][0] and sentences[sent[k]][1] and not sentences[sent[k]][2])) for k in range(n)]
    out = list(units)
    for u in range(n):
        kind, raw = out[u]
        if conv[u] and kind == "c":
            out[u] = ("c", _to_lower(raw))
        elif conv[u] and kind == "ph":
            out[u] = ("ph", "".join(_to_lower(c) for c in raw))
    for u in range(n):
        kind, raw = out[u]
        if conv[u] and kind == "ph" and len(raw) > 2 and _sentence_start(out, u, item):
            at = _ph_word_at(raw)
            out[u] = ("ph", raw[:at] + _to_upper(raw[at]) + raw[at + 1:])
    for s, e, _letters, _lower in words:
        if not conv[s]:
            continue
        if _sentence_start(out, s, item):
            out[s] = ("c", _to_upper(out[s][1]))
        if out[s][1] in "iI" and (e - s == 1 or out[s + 1][1] == "'"):
            out[s] = ("c", "I")
        if "".join(ch for _kind, ch in out[s:e]).partition("'")[0] in _PROPER_NAMES:
            out[s] = ("c", _to_upper(out[s][1]))
    return "".join(raw for _kind, raw in out)


def title_case(title: str) -> str:
    """A title written in capitals in title case (the rule above); any other title as written."""
    if not isinstance(title, str):
        return title
    units = _units(title)
    if any(kind == "c" and _is_lower(ch) for kind, ch in units):
        return title
    plain = "".join(ch if kind == "c" else " " for kind, ch in units)
    if not any(sum(1 for c in word if _is_letter(c)) >= 2 for word in re.split(r"[^A-Za-zÀ-ÿ']+", plain)):
        return title
    out = []
    begin = True
    for kind, raw in units:
        if kind == "ph" and len(raw) > 2:
            low = "".join(_to_lower(c) for c in raw)
            at = _ph_word_at(low)
            out.append(low[:at] + _to_upper(low[at]) + low[at + 1:])   # "(NAME)": "(Name)", the name as written
            begin = False
            continue
        if kind != "c":
            out.append(raw)
            begin = True
            continue
        if _is_letter(raw):
            out.append(_to_upper(raw) if begin else _to_lower(raw))
            begin = False
        else:
            out.append(raw)
            begin = raw != "'"
    return "".join(out)


def text_tokens(text: str) -> list[tuple[str, str]]:
    """Version 6 text as (kind, raw) pieces: "lit" (plain characters), "esc" (\\( or \\)), "ph" ((...)), "brace"
    ({...}).  Stray markup characters stay inside "lit" pieces (the checks refuse them)."""
    out: list[tuple[str, str]] = []
    pos = 0
    for m in _TOKEN_V6.finditer(text):
        if m.start() > pos:
            out.append(("lit", text[pos:m.start()]))
        raw = m.group(0)
        out.append(("esc" if raw[0] == "\\" else "ph" if raw[0] == "(" else "brace", raw))
        pos = m.end()
    if pos < len(text):
        out.append(("lit", text[pos:]))
    return out


def parse_brace(inner: str) -> tuple:
    """A brace token's inside: ("word", key) for @key, ("pool", name, instance) for NAME / NAME.k, ("inline",
    [(w, text), ...]) for a|b; ("bad", why) otherwise."""
    if inner.startswith("@"):
        return ("word", inner[1:]) if ID_RE.match(inner[1:]) else ("bad", "a game word is {@word}")
    if inner.startswith("#"):
        return parse_count(inner)
    alts = parse_inline(inner)
    if alts is not None:
        return ("inline", alts)
    m = _POOL_TOKEN.match(inner)
    if not m:
        return ("bad", "a pool is {NAME} or {NAME.k}")
    k = int(m.group(2) or 1)
    if k > MAX_INSTANCE:
        return ("bad", f"a pool's instance is 1..{MAX_INSTANCE}")
    return ("pool", m.group(1), k)


def _load_shared_pools(shared_pools: Any) -> tuple[dict, str | None]:
    if isinstance(shared_pools, dict):
        return shared_pools.get("pools", shared_pools), None
    path = Path(shared_pools) if shared_pools is not None else SHARED_POOLS
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {}, f"include_pools: the shared pools cannot be read ({e})"
    return data.get("pools", {}) if isinstance(data, dict) else {}, None


def pool_names_of(data: dict) -> set[str]:
    """The pool names a version 6 graph's text may name: its own pools and the shared ones it includes."""
    names = set(data.get("pools") or {}) if isinstance(data.get("pools"), dict) else set()
    include = data.get("include_pools") or []
    return names | ({x for x in include if isinstance(x, str)} if isinstance(include, list) else set())


def _norm_pool(name: str, p: Any, where: str, problems: list[str], version: int,
               names: set[str] | None = None) -> dict:
    if not isinstance(p, dict) or set(p) - {"items", "distinct", "src", "distinct_from"} \
            or not isinstance(p.get("items"), list) or not p["items"]:
        problems.append(f"{where}: a pool is {{\"items\": [text or {{\"text\", \"weight\", \"if\"}}, ...], "
                        "\"distinct\": bool}")
        return {"items": [], "distinct": False}
    items = []
    for i, it in enumerate(p["items"]):
        iw = f"{where} item {i + 1}"
        if isinstance(it, str):
            it = {"text": it}
        if not isinstance(it, dict) or not isinstance(it.get("text"), str) or set(it) - {"text", "weight", "if", "src"}:
            problems.append(f"{iw}: an item is text or {{\"text\": \"...\", \"weight\": n, \"if\": condition}}")
            continue
        w = it.get("weight", 1)
        if not _int_in(w, 1, MAX_WEIGHT):
            problems.append(f"{iw}: weight is a whole number 1..{MAX_WEIGHT}")
        item = {"text": _canon_text(it["text"], names), "weight": w,
                "if": _norm_cond(it.get("if"), iw, problems, version)}
        if "src" in it:
            item["src"] = it["src"]
        items.append(item)
    out = {"items": items, "distinct": bool(p.get("distinct", False))}
    frm = p.get("distinct_from")
    if frm is not None:
        # G3: never an item whose text another listed pool's instance has already drawn.
        if not isinstance(frm, list) or any(not isinstance(x, str) for x in frm) or len(set(frm)) != len(frm):
            problems.append(f"{where}: distinct_from is a list of pool names")
        elif frm:
            out["distinct_from"] = list(frm)
    if "src" in p:
        out["src"] = p["src"]
    return out


def _normalize_v6_extras(data: dict, g: dict, problems: list[str], shared_pools: Any) -> None:
    """words, pools (and include_pools), collection and grammar_fixes of a version 6 graph, into `g`."""
    version = g["version"]
    names = pool_names_of(data)
    words_in = data.get("words", {})
    words: dict[str, dict[str, str]] = {}
    if not isinstance(words_in, dict):
        problems.append("words is {\"word\": {\"<game>\" or \"*\": \"text\"}}")
        words_in = {}
    for key, per in words_in.items():
        where = f"word {key}"
        if key in TRIBE_WORDS:
            problems.append(f"{where}: {{@{key}}} is built in (the save's tribe name); choose another word")
            continue
        if not ID_RE.match(str(key)) or not isinstance(per, dict) or not per \
                or any(not isinstance(v, str) for v in per.values()):
            problems.append(f"{where}: a game word is {{\"<game>\" or \"*\": \"text\"}}")
            continue
        out = {}
        for gn in g["games"]:
            text = per.get(str(gn), per.get("*"))
            if text is None:
                problems.append(f"{where}: no word for {GAMES[gn].name} (give it, or \"*\")")
                continue
            out[str(gn)] = text
        for k in per:
            if k != "*" and k not in {str(x) for x in g["games"]}:
                problems.append(f"{where}: {k!r} is not one of the event's games")
        words[key] = out
    g["words"] = words

    pools: dict[str, dict] = {}
    pools_in = data.get("pools", {})
    if not isinstance(pools_in, dict):
        problems.append("pools is {\"NAME\": pool}")
        pools_in = {}
    for name, p in pools_in.items():
        if not POOL_RE.match(str(name)):
            problems.append(f"pool {name}: a pool name is 1..32 letters, digits or _, starting with a letter or digit")
            continue
        pools[name] = _norm_pool(name, p, f"pool {name}", problems, version, names)
    include = data.get("include_pools", [])
    if include:
        if not isinstance(include, list) or any(not isinstance(x, str) for x in include):
            problems.append("include_pools is a list of shared pool names")
            include = []
        shared, why = _load_shared_pools(shared_pools)
        if why:
            problems.append(why)
        for name in include:
            if name in pools:
                problems.append(f"include_pools: {name} is also one of the event's own pools")
            elif name not in shared:
                problems.append(f"include_pools: {name} is not a shared pool")
            elif not POOL_RE.match(name):
                problems.append(f"include_pools: {name} is not a pool name")
            else:
                pools[name] = _norm_pool(name, shared[name], f"shared pool {name}", problems, version, names)
    g["pools"] = pools

    col = data.get("collection")
    if col is not None:
        keys = ("id", "source", "lines", "section", "credit", "draw_weight", "series")
        if not isinstance(col, dict) or set(col) - set(keys):
            problems.append("collection: its fields are " + ", ".join(keys))
            col = {}
        out = {"id": col.get("id"), "source": col.get("source", ""), "lines": col.get("lines"),
               "section": col.get("section", ""), "credit": col.get("credit", ""),
               "draw_weight": col.get("draw_weight", 1), "series": col.get("series")}
        if not isinstance(out["id"], str) or not COLLECTION_ID_RE.match(out["id"]):
            problems.append("collection: id is 1..64 of a-z, 0-9 and _")
        lines = out["lines"]
        if not (isinstance(lines, list) and len(lines) == 2 and all(_int_in(x, 1, 10 ** 7) for x in lines)
                and lines[0] <= lines[1]):
            problems.append("collection: lines is [first, last]")
        for k in ("source", "section", "credit"):
            if not isinstance(out[k], str):
                problems.append(f"collection: {k} is text")
        if not _int_in(out["draw_weight"], 1, MAX_WEIGHT):
            problems.append(f"collection: draw_weight is 1..{MAX_WEIGHT}")
        if out["series"] is not None and (not isinstance(out["series"], str)
                                          or not COLLECTION_ID_RE.match(out["series"])):
            problems.append("collection: series is null or 1..64 of a-z, 0-9 and _")
        g["collection"] = out
    if "grammar_fixes" in data:
        if not isinstance(data["grammar_fixes"], list):
            problems.append("grammar_fixes is a list")
        g["grammar_fixes"] = data["grammar_fixes"]


# ---- Placeholders --------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Placeholder:
    role: str | None      # None for award / award_unit
    what: str             # "name", a PRONOUNS key, "award", "award_unit"
    capital: bool
    upper: bool = False   # version 6: written in capitals, (NAME1) (HE/SHE): the word in capitals
    hint: str | None = None   # version 6 labels: a name's pronoun fallback form, (ACCUSED|HE/SHE) (section 15)


def parse_placeholder(token: str) -> Placeholder | None:
    """'(friend.His/Her)' -> Placeholder('friend', 'his/her', True); None when it is not one."""
    role, _, word = token.rpartition(".")
    role = role or None
    low = word.lower()
    if low in ("award", "award_unit"):
        return None if role else Placeholder(None, low, False)
    if low in _NAME_ALIASES:
        return None if role else Placeholder(_NAME_ALIASES[low], "name", word[0].isupper())
    if low == "name" or low in PRONOUNS:
        if word[0].isupper() != (word.split("/")[0][0].isupper()):
            return None
        return Placeholder(role or "subject", low, word[0].isupper())
    return None


def placeholders(text: str) -> list[tuple[str, Placeholder | None]]:
    return [(m.group(0), parse_placeholder(m.group(1))) for m in PLACEHOLDER_RE.finditer(text)]


@dataclass
class Binding:
    """Who a role is in one run: a name (villagers) and a sex ("m" / "f")."""
    name: str
    sex: str


def expand(text: str, bindings: dict[str, Binding], award: tuple[str, int] | None = None) -> str:
    """The text as the player reads it: placeholders filled.  award = (kind, amount actually given)."""
    def one(m: re.Match) -> str:
        if m.group(0) == AUTO_LINES["no_effect"]:
            return m.group(0)       # 45, 46: the engine's own "(no effect)" (hv_ lines, with_no_effect): as it is
        p = parse_placeholder(m.group(1))
        if p is None:
            raise KeyError(f"not a placeholder: {m.group(0)}")
        if p.what == "award":
            return str(award[1]) if award else ""
        if p.what == "award_unit":
            return UNITS[award[0]] if award else ""
        b = bindings[p.role]
        word = b.name if p.what == "name" else PRONOUNS[p.what][0 if b.sex == "m" else 1]
        return word[0].upper() + word[1:] if p.capital and word else word
    return PLACEHOLDER_RE.sub(one, text)


def worst_case(text: str, game: Game, award: tuple[str, int, bool] | None) -> str:
    """The text at its widest in `game`: the longest names, the longer pronouns, the widest award."""
    def one(m: re.Match) -> str:
        p = parse_placeholder(m.group(1))
        if p is None:
            return m.group(0)
        if p.what == "award":
            if award is None:
                return ""
            widest = max(abs(x) for x in award[1]) if isinstance(award[1], tuple) else abs(award[1])
            return "9" * (AWARD_WIDEST if award[2] else len(str(widest)))
        if p.what == "award_unit":
            return UNITS[award[0]] if award else UNITS["tech"]
        if p.what == "name":
            return "W" * game.name_room
        return max(PRONOUNS[p.what], key=len)
    return PLACEHOLDER_RE.sub(one, text)


# ---- Version 6 text: placeholders, pools, game words, escapes (cie-v6-binary.md sections 5 and 6) -------------------


def parse_placeholder_v6(token: str, roles: dict) -> Placeholder | None:
    """A version 6 placeholder's inside: v5's, the four new pronouns, and the role shorthand (gardener1) /
    (Gardener1) -- that role's name, the id matched ignoring capitals.  A keyword always wins.  All in capitals
    ((NAME1), (HIM/HER), (FRIEND.HE/SHE), (GARDENER1)): the same word in capitals, the role prefix matched ignoring
    capitals.  A name may end in a pronoun hint, (ACCUSED|HE/SHE): its label fallback's form (section 15)."""
    if "|" in token:
        base, _bar, hint = token.partition("|")
        p = parse_placeholder_v6(base, roles)
        if p is None or p.what != "name" or hint.lower() not in HINT_PRONOUNS:
            return None
        return replace(p, hint=hint.lower())
    role, dot, word = token.rpartition(".")
    if dot and not role:
        return None
    low = word.lower()
    if not word:
        return None
    upper = sum(c.isalpha() for c in token) >= 2 and not any(c.islower() for c in token)
    if upper and role and role not in roles:
        role = next((r for r in roles if r.lower() == role.lower()), role)
    if low in ("award", "award_unit", "award2"):
        return None if role else Placeholder(None, low, False, upper)
    if low in MADE_PLACEHOLDERS:
        return None if role else Placeholder(None, low, word[0].isupper(), upper)
    if low in _NAME_ALIASES:
        target = _NAME_ALIASES[low]
        return None if role or target not in roles else Placeholder(target, "name", word[0].isupper(), upper)
    if low == "name" or low in PRONOUNS_V6:
        if word[0].isupper() != (word.split("/")[0][0].isupper()):
            return None
        rid = role or default_role_of(roles)
        return Placeholder(rid, low, word[0].isupper(), upper) if rid in roles else None
    if role:
        return None
    for rid in roles:
        if rid.lower() == low:
            return Placeholder(rid, "name", word[0].isupper(), upper)
    return None


def _role_of_ph(p: Placeholder, roles: dict) -> dict | None:
    return roles.get(p.role) if p.role else None


# An inserted pool item (an inline pick's included) whose text ends in one of these drops the template's "." right
# after its token (cie-v6-binary.md section 6, step 5): "{Yikes!|Oh no!}." reads "Yikes!", never "Yikes!.".
ITEM_END_MARKS = ("!", "?")


def expand_v6(text: str, g: dict, bindings: dict[str, Binding], picks: dict[tuple[str, int], int] | None = None,
              award: tuple[str, int] | None = None, game: int | None = None, unicode: bool = False,
              aliases: dict[str, str] | None = None, _depth: int = 0, tribe: str | None = None,
              pronoun_names: bool = False, label: bool = False, counts: dict[str, int] | None = None,
              award2: int | None = None, occurrences: list | None = None, _ctx: tuple | None = None) -> str:
    """Version 6 text as the player reads it.  `g` is a lowered graph (lower()); `picks` maps (pool, instance) to
    the item drawn; `aliases` maps an alias (or other) role to the member drawn; `tribe` is the save's tribe name
    ({@tribe}; None: "the village"); `award2` the (award2) amount (None: nothing -- simulate fills each node's
    own before its text joins a popup, fill_award2); `occurrences` (consumed in order) holds, for each pool / game
    word token of the text, the (award, award2 amount) of the node that shows it, filled into a copy of its drawn
    item (story_graph.inc inlines each node's items in its award pass, so one item shown by two nodes takes each
    node's own amounts; `_ctx` is the token's, for the item's own tokens).  The glyph fallback is applied last."""
    picks = picks or {}
    aliases = aliases or {}
    out = []
    drop_dot = False
    text = sentence_case(text, item=_depth > 0, label=label)   # section 20: capitals shown in sentence case
    for kind, raw in text_tokens(text):
        if drop_dot and kind == "lit" and raw.startswith("."):
            raw = raw[1:]                       # section 6 step 5: no "!." / "?." after a pool's item
        drop_dot = False
        if kind == "lit":
            out.append(raw)
        elif kind == "esc":
            out.append(raw[1])
        elif kind == "ph":
            p = parse_placeholder_v6(raw[1:-1], g["roles"])
            if p is None:
                raise KeyError(f"not a placeholder: {raw}")
            if p.what == "award":
                out.append(str(award[1]) if award else "")
                continue
            if p.what == "award2":
                out.append(str(award2) if award2 is not None else "")
                continue
            if p.what == "award_unit":
                unit = UNITS[award[0]] if award else ""
                out.append(unit.upper() if p.upper else unit)
                continue
            if p.what in MADE_PLACEHOLDERS:
                made = bindings.get(MADE_PLACEHOLDERS[p.what])
                fixed = next((e.get("name") for n in g["nodes"].values() for e in n.get("effects", [])
                              if e.get("do") == "change_name" and e.get("name")), None)
                word = made.name if made else (fixed or "Renamed") if p.what == "renamed" else "Newcomer"
                out.append(word.upper() if p.upper else word)
                continue
            b = bindings[aliases.get(p.role, p.role)]
            if p.what == "name" and pronoun_names:      # section 15: a label too wide shows pronouns
                word = PRONOUNS_V6[p.hint or HINT_DEFAULT][0 if b.sex == "m" else 1]
            else:
                word = b.name if p.what == "name" else PRONOUNS_V6[p.what][0 if b.sex == "m" else 1]
            out.append(word.upper() if p.upper else word[0].upper() + word[1:] if p.capital and word else word)
        else:
            tok = parse_brace(raw[1:-1])
            if tok[0] == "count":
                out.append(expand_v6(count_option(tok[2], (counts or {}).get(tok[1], 1)), g, bindings, picks, award,
                                     game, True, aliases, _depth + 1, tribe, label=label, counts=counts,
                                     award2=award2, _ctx=_ctx))
                continue
            # this token's node amounts (pool_refs counts exactly these tokens: game words and pools)
            ctx = (occurrences.pop(0) if occurrences else None) if _depth == 0 else _ctx
            if tok[0] == "word" and tok[1] in TRIBE_WORDS:
                # G5: the save's tribe name, filled at run time.
                name = tribe if tribe else NO_TRIBE[tok[1]]
                out.append(name[0].upper() + name[1:] if tok[1] == "Tribe" and tribe else name)
                continue
            name, k = ("@" + tok[1], 1) if tok[0] == "word" else (tok[1], tok[2])
            idx = picks.get((name, k))
            if idx is None or _depth >= MAX_POOL_DEPTH:
                continue
            raw_item = g["pools"][name]["items"][idx]["text"]
            if ctx is not None:
                raw_item = fill_award(raw_item, ctx[0])          # a copy: the node's own amounts
                if ctx[1] is not None:
                    raw_item = fill_award2(raw_item, ctx[1])
            item = expand_v6(raw_item, g, bindings, picks, award, game, True,
                             aliases, _depth + 1, tribe, label=label, counts=counts, award2=award2, _ctx=ctx)
            out.append(item)
            drop_dot = item.endswith(ITEM_END_MARKS)
    text = "".join(out)
    return text if _depth or game is None else glyph_fallback(text, game, unicode)


def worst_v6(text: str, g: dict, game: Game, award: tuple | None, holds=None, _depth: int = 0,
             pronoun_names: bool = False, label: bool = False, award2: int = 0, _sub=None) -> str:
    """Version 6 text at its widest in `game` (`g` lowered): the longest names, the longer pronouns, the widest
    award (and `award2` digits for (award2): award2_width), each pool instance as its longest eligible item (after
    its own worst case; the first on a tie), then the glyph fallback (VV1/VV2).  `holds(cond)` says whether an
    item's condition can hold (default: always).  `_sub(text, depth)`: works out an option's or item's own worst
    case in place of calling worst_v6 again with the same arguments (_WorstMemo keeps them)."""
    if _sub is None:
        def _sub(t: str, depth: int) -> str:
            return worst_v6(t, g, game, award, holds, depth, label=label, award2=award2)
    out = []
    text = sentence_case(text, item=_depth > 0, label=label)   # section 20
    tokens = list(text_tokens(text))
    drop_dot = False
    for at, (kind, raw) in enumerate(tokens):
        if drop_dot and kind == "lit" and raw.startswith("."):
            raw = raw[1:]                       # section 6 step 5: no "!." / "?." after a pool's item
        drop_dot = False
        if kind == "lit":
            out.append(raw)
        elif kind == "esc":
            out.append(raw[1])
        elif kind == "ph":
            p = parse_placeholder_v6(raw[1:-1], g["roles"])
            if p is None:
                out.append(raw)
            elif p.what == "award":
                if award is not None:
                    widest = max(abs(x) for x in award[1]) if isinstance(award[1], tuple) else abs(award[1])
                    out.append("9" * (AWARD_WIDEST if award[2] else len(str(widest))))
            elif p.what == "award2":
                out.append("9" * award2)
            elif p.what == "award_unit":
                unit = UNITS[award[0]] if award else UNITS["tech"]
                out.append(unit.upper() if p.upper else unit)
            elif p.what in MADE_PLACEHOLDERS:
                out.append("W" * game.name_room)            # 5ee2b3dc0: measured as a full name
            elif p.what == "name" and pronoun_names:      # section 15: the label's pronoun fallback
                word = max(PRONOUNS_V6[p.hint or HINT_DEFAULT], key=len)
                out.append(word.upper() if p.upper else word.capitalize() if p.capital else word)
            elif p.what == "name" and g["roles"].get(p.role, {}).get("kind") == "stranger":
                # 16: the longest name in the game's lists; 27: a new name's with the longest last name
                out.append("W" * role_name_room(g["roles"][p.role], game.number))
            elif p.what == "name":
                out.append("W" * game.name_room)
            else:
                word = max(PRONOUNS_V6[p.what], key=len)
                out.append(word.upper() if p.upper else word.capitalize() if p.capital else word)
        else:
            tok = parse_brace(raw[1:-1])
            if tok[0] == "count":
                # 33: measured by its widest option, placeholders at their widest (5ee2b3dc0)
                out.append(max((_sub(o, _depth + 1) for o in tok[2]), key=len))
                continue
            if tok[0] == "word" and tok[1] in TRIBE_WORDS:
                out.append("W" * TRIBE_ROOM[game.number])           # G5: the longest tribe name the game makes
                continue
            name = "@" + tok[1] if tok[0] == "word" else tok[1] if tok[0] == "pool" else None
            pool = g["pools"].get(name) if name else None
            if pool is None or _depth >= MAX_POOL_DEPTH:
                continue
            # A "." right after the token is dropped behind an item ending in "!" or "?" (step 5), so each item
            # is measured with the "." it keeps: the longest item and full stop together wins (the first on a tie).
            dot = at + 1 < len(tokens) and tokens[at + 1][0] == "lit" and tokens[at + 1][1].startswith(".")
            best, best_len = "", 0
            for it in pool["items"]:
                if holds is not None and not holds(it["if"]):
                    continue
                w = _sub(it["text"], _depth + 1)
                size = len(w) + (1 if dot and not w.endswith(ITEM_END_MARKS) else 0)
                if size > best_len:
                    best, best_len = w, size
            out.append(best)
            drop_dot = best.endswith(ITEM_END_MARKS)
    text = "".join(out)
    return text if _depth else glyph_fallback(text, game.number)


def pool_refs(text: str) -> list[tuple[str, int]]:
    """The (pool, instance) tokens of lowered version 6 text, in order (game words as ("@word", 1))."""
    out = []
    for kind, raw in text_tokens(text):
        if kind == "brace":
            tok = parse_brace(raw[1:-1])
            if tok[0] == "word":
                out.append(("@" + tok[1], 1))
            elif tok[0] == "pool":
                out.append((tok[1], tok[2]))
    return out


def placeholders_v6(text: str, roles: dict) -> list[tuple[str, Placeholder | None]]:
    """The placeholders of version 6 text (escapes and braces skipped; those inside inline picks included)."""
    out = []
    for kind, raw in text_tokens(text):
        if kind == "ph":
            out.append((raw, parse_placeholder_v6(raw[1:-1], roles)))
        elif kind == "brace":
            tok = parse_brace(raw[1:-1])
            if tok[0] == "inline":
                for _w, alt in tok[1]:
                    out.extend(placeholders_v6(alt, roles))
            elif tok[0] == "count":
                for alt in tok[2]:
                    out.extend(placeholders_v6(alt, roles))
    return out


# ---- Version 6 lowering: what the .cieg holds (inline picks and game words as pools; the harm guards) -------------


def _harmful(e: dict, games: Iterable[int]) -> bool:
    """An effect that can harm its villager (cie-v6-binary.md section 7)."""
    do = e["do"]
    if do in ("kill", "vanish", "sick", "die_unrecovered", "baby_lost", "birth_then_die", "deliver_early",
              "apostasy"):
        return True
    if do == "health":
        return e["max"] < HEALTH_MAX
    if do == "health_change":
        return e["min"] < 0
    if do == "preference":
        return (e["list"] == "dislikes") != bool(e.get("remove"))   # a new dislike, or a like taken away
    if do == "skill":
        return "set" not in e and e["min"] < 0
    if do == "mood":
        return e["mood"] == "bad"
    if do == "faith":
        return e["amount"] < 0          # 48: Faith lowered (story_graph.inc cg_effect_harmful)
    if do == "action":
        for gn in games:
            a = actions(gn).get(e["action"])
            if a is not None and (a["group"] == "MOOD" or a["unsafe"]):
                return True
    return False


def village_args(e: dict) -> tuple[int, int, str]:
    """Section 41: a "village" effect's a, b and string (the .cieg's)."""
    what = e["what"]
    if what in ("event_timer", "construction"):
        return e["min"], e["max"], what
    if what == "tech_level":
        return e["step"], e["step"], f"tech_level:{e['area']}" if e.get("area") else "tech_level"
    if what == "spawn":
        return 0, 0, "spawn"
    return 0, 0, f"weather:{e['weather']}"


def group_word(e: dict) -> str:
    """Section 40/42: a "group" effect's string ("work:Farming", "effect:hiccups", or the kind)."""
    if e["kind"] == "work":
        return f"work:{e['skill']}"
    if e["kind"] == "effect":
        return f"effect:{e['effect']}"
    return e["kind"]


def group_from(words: str) -> dict:
    """group_word reversed."""
    if words.startswith("work:"):
        return {"kind": "work", "skill": words[5:]}
    if words.startswith("effect:"):
        return {"kind": "effect", "effect": words[7:]}
    return {"kind": words}


def village_from(words: str, a: int, b: int) -> dict:
    """The JSON of a "village" effect from its string and a, b (village_args reversed)."""
    if words in ("event_timer", "construction"):
        return {"what": words, "min": a, "max": b}
    if words == "spawn":
        return {"what": "spawn"}
    if words.startswith("tech_level"):
        out: dict[str, Any] = {"what": "tech_level", "step": a}
        if ":" in words:
            out["area"] = words.split(":", 1)[1]
        return out
    return {"what": "weather", "weather": words.split(":", 1)[1]}


def effect_role(e: dict) -> str | None:
    """The role an effect acts on, or None (food, tech, an award, damage, a celebration of everyone)."""
    if e.get("target"):
        return None                           # a group target (role byte 254)
    if e["do"] in ("celebrate", "group"):
        return None if e["who"] == "all" else e["who"]
    if e.get("target"):
        return None                           # a group target (role byte 254)
    if e["do"] == "new_villager":
        return e.get("copy_of")               # 31: the role byte names the villager copied (none: 0xFF)
    return e.get("role") if e["do"] in VILLAGER_EFFECTS_V6 else None


def harm_capable(g: dict) -> set[str]:
    """Version 6: the roles a harmful effect can reach (an alias harmed makes each of its members harm-capable)."""
    out: set[str] = set()
    roles = g.get("roles", {})
    for n in g.get("nodes", {}).values():
        for e in n["effects"]:
            r = effect_role(e)
            if r is None or r not in roles or not _harmful(e, g["games"]):
                continue
            out.add(r)
            out.update(members_of(roles, r))
    return out


# The casualty limit below 61 villagers (the owner, 2026-11-27; native/vvfp_story_upgrades/story_collection.inc
# sc_graph_gone, the engine's count, which tests/test_casualty_limit.py keeps equal to this one): the effects that take
# a villager for good, and the count of a group with no fixed size ("every villager").  A lost pregnancy takes none.
GONE_EFFECTS = ("kill", "vanish", "die_unrecovered", "birth_then_die")
GONE_MANY = 255
GONE_LIMIT = 2                                # SC_MAX_GONE: below 61 villagers, more than this in one ending stays out


def _gone_own(node: dict) -> tuple[frozenset, int]:
    """The roles one page's effects take, and the villagers counted apart (made by the event, or a group's size)."""
    roles: set[str] = set()
    extra = 0
    for e in node.get("effects") or ():
        if e.get("do") not in GONE_EFFECTS:
            continue
        target = e.get("target")
        if target:
            n = target.get("random") if "random" in target else target.get("heathens")
            extra += n if isinstance(n, int) and not isinstance(n, bool) and n >= 1 else GONE_MANY
        elif e.get("role") in NEW_ROLES:
            extra += 1                        # a villager the event made: each time
        else:
            roles.add(e.get("role"))
    return frozenset(roles), min(extra, GONE_MANY)


def gone(g: dict) -> int:
    """The most villagers ONE ending of the graph `g` (a normalized or decompiled graph) can take: one path from its
    first node to an end, every node's effects on it -- its distinct roles killed, made to disappear, dead with the
    body never found or dead after giving birth, plus each villager the event made, plus a group's size -- the
    largest over every path (GONE_MANY when a group has no fixed size)."""
    nodes = g["nodes"]
    order: list[str] = []
    seen: set[str] = set()
    stack: list[tuple[str, bool]] = [(g["start"], False)]
    while stack:                              # post-order: every node after the nodes it leads to
        nid, done = stack.pop()
        if done:
            order.append(nid)
            continue
        if nid in seen:
            continue
        seen.add(nid)
        stack.append((nid, True))
        stack.extend((nxt, False) for nxt in _edges(nodes[nid]) if nxt not in seen)
    ends: dict[str, list[tuple[frozenset, int]]] = {}
    for nid in order:
        roles, extra = _gone_own(nodes[nid])
        nexts = _edges(nodes[nid])
        cands = [(roles, extra)] if not nexts else \
            [(roles | r, min(extra + x, GONE_MANY)) for nxt in nexts for r, x in ends[nxt]]
        kept: list[tuple[frozenset, int]] = []
        for r, x in sorted(set(cands), key=lambda c: (-len(c[0]) - c[1], sorted(map(str, c[0])))):
            if not any(r <= r2 and x <= x2 for r2, x2 in kept):
                kept.append((r, x))
        ends[nid] = kept
    return min(GONE_MANY, max(len(r) + x for r, x in ends[g["start"]]))


def too_deadly_below_61(g: dict) -> bool:
    """Whether the natural draw leaves `g` out while the village has fewer than 61 villagers."""
    return gone(g) > GONE_LIMIT


def members_of(roles: dict, rid: str) -> list[str]:
    """The villager roles an alias, or an other role (G2: its alias's), can stand for; [] for the rest."""
    r = roles.get(rid, {})
    if r.get("kind") == "alias":
        return list(r["of"])
    if r.get("kind") == "other":
        return list(roles.get(r["of"], {}).get("of", []))
    return []


def protect_excluded(g: dict, rid: str, harm: set[str] | None = None) -> bool:
    """Whether role `rid` keeps protected villagers out (flag 32)."""
    r = g["roles"][rid]
    if r["kind"] != "villager":
        return False
    if r["protected"] == "exclude":
        return True
    return r["protected"] == "auto" and rid in (harm if harm is not None else harm_capable(g))


def _guard_for(g: dict, node: dict, harm: set[str]) -> Any:
    """The harm guard of a child edge into `node`: harmable(r) for each protected-excluding role it harms."""
    rs: list[str] = []
    for e in node["effects"]:
        r = effect_role(e)
        if r is None or r not in g["roles"] or not _harmful(e, g["games"]):
            continue
        role = g["roles"][r]
        guarded = any(protect_excluded(g, m, harm) for m in members_of(g["roles"], r)) \
            if role["kind"] in ("alias", "other") else protect_excluded(g, r, harm)
        if guarded and r not in rs:
            rs.append(r)
    if not rs:
        return None
    return {"harmable": rs[0]} if len(rs) == 1 else {"all": [{"harmable": r} for r in rs]}


def _graph_texts(g: dict) -> Iterable[str]:
    """Every text of a normalized graph a game word may stand in: pages, variants, labels, pool items."""
    for n in g.get("nodes", {}).values():
        yield n.get("text") or ""
        for v in n.get("variants") or []:
            yield v.get("text") or ""
        for c in n.get("choices") or []:
            yield c.get("label") or ""
    for p in g.get("pools", {}).values():
        for it in p.get("items") or []:
            yield it["text"] if isinstance(it, dict) else it


def is_chief_word(word: str) -> bool:
    """35: a game word that is the chief's title (CHIEF_WORDS, or a label's title-case copy of one, w_tc / w_tcN)."""
    return re.sub(r"_tc\d*$", "", word) in CHIEF_WORDS


def chief_role_of(g: dict) -> str | None:
    """35: the event's chief: the villager role that is or prefers The Secret City's Tribal Chief (the first one)."""
    for rid, r in (g.get("roles") or {}).items():
        if r.get("kind") == "villager" and ("tribal_chief" in (r.get("special"), r.get("prefer"))):
            return rid
    return None


def _cased_title(title: str, noun: str, role: str | None, case: str) -> str:
    """A chief's title in `case`: "upper" ("COUNCIL HEAD"), "title" ("Council Head": a label's word, or a word that
    is the capital noun alone), "first" ("Council head": the noun opens the word) or "lower"."""
    if title == "headman":
        return {"upper": f"({str(role).upper()}.HEADMAN/HEADWOMAN)", "title": f"({role}.Headman/Headwoman)",
                "first": f"({role}.Headman/Headwoman)"}.get(case, f"({role}.headman/headwoman)")
    if case == "upper":
        return title.upper()
    if case == "title":
        return " ".join(w.capitalize() for w in title.split())
    return title.capitalize() if case == "first" else title


def chief_title_items(g: dict, word: str, per: dict[str, str], elder: bool) -> list[dict] | None:
    """35: the linked pool's items of chief word `word` (per game: its text): first one item per text with its games
    (the author's words, as every game word -- lift reads them back), then each other title of CHIEF_TITLES for each
    of those texts, with the same games, every one of them equally likely; with a chief role, the real Tribal Chief
    cast in it keeps the author's VV3 word (the other titles need {"not": {"is_special": role}}).  "elder" only when
    `elder` (no "a {@w}" in the event's texts); "headman" only with a chief role.  None when a text has no chief or
    leader noun (the word is then an ordinary game word)."""
    role = chief_role_of(g)
    texts: dict[str, list[int]] = {}
    for gn, text in per.items():
        texts.setdefault(text, []).append(int(gn))
    items = []
    owns = []
    for t, gs in texts.items():
        m = _CHIEF_NOUN.search(t)
        if m is None:
            return None
        owns.append((t, gs, m, "chief" if "chief" in m.group(0).lower() else "leader"))
        items.append({"text": t, "weight": 1, "if": {"game": sorted(gs)}, "slot": owns[-1][3]})
    for t, gs, m, own in owns:
        for title in CHIEF_TITLES:
            if title == own or (title == "elder" and not elder) or (title == "headman" and role is None):
                continue
            before = t[:m.start()]
            art = re.search(r"\b([Aa])n? $", before)
            if art:
                vowel = title[0] in "aeiou"
                before = before[:art.start()] + art.group(1) + ("n " if vowel else " ")
            noun = m.group(0).split()[-1]
            case = "upper" if noun.isupper() and len(noun) > 1 else "lower" if not noun[:1].isupper() \
                else "title" if (word != re.sub(r"_tc\d*$", "", word) or t.strip() == m.group(0)) \
                else "first" if m.start() == 0 else "lower"
            text = before + _cased_title(title, noun, role, case) + t[m.end():]
            cond: dict = {"all": [{"game": sorted(gs)}]}
            if role is not None:
                cond["all"].append({"not": {"is_special": role}})
            items.append({"text": text, "weight": 1, "if": cond, "slot": title})
    return items


def lower(g: dict) -> dict:
    """A normalized version 6 graph as the .cieg holds it: each inline pick its own pool _iN (the text says
    {_iN}), each game word the pool @word (one item per text, its condition the games using it; a chief's title word
    every title, linked: cie-v6-binary.md 37), every pool's items as {"text", "weight", "if"}, and each child's harm
    guard ("guard")."""
    out = without_names(g)
    pools: dict[str, dict] = {}
    for name, p in out.get("pools", {}).items():
        pools[name] = {"items": [{"text": it["text"], "weight": it["weight"], "if": it["if"]} for it in p["items"]],
                       "distinct": p["distinct"], **({"distinct_from": list(p["distinct_from"])}
                                                     if p.get("distinct_from") else {})}
    chief_words = [w for w in out.get("words", {}) if is_chief_word(w)]
    elder = not any(re.search(r"\b[Aa]n?\s+\{@" + re.escape(w) + r"\}", t)
                    for w in chief_words for t in _graph_texts(out))
    linked: dict[str, list[dict]] = {}
    for word in chief_words:
        items = chief_title_items(out, word, out["words"][word], elder)
        if items is not None:
            linked[word] = items
    # Linked pools draw by item number: every one must hold the same titles for the same games in the same order.
    shapes = {json.dumps([(it["if"], it["slot"]) for it in items]) for items in linked.values()}
    if len(shapes) > 1:
        linked = {}
    for items in linked.values():
        for it in items:
            del it["slot"]
    for word, per in out.get("words", {}).items():
        if word in linked:
            pools["@" + word] = {"items": linked[word], "distinct": False, "linked": True}
            continue
        texts: dict[str, list[int]] = {}
        for gn, text in per.items():
            texts.setdefault(text, []).append(int(gn))
        pools["@" + word] = {"items": [{"text": t, "weight": 1, "if": {"game": sorted(gs)}}
                                       for t, gs in texts.items()], "distinct": False}
    inline: dict[str, dict] = {}

    def sub(text: str) -> str:
        def one(m: re.Match) -> str:
            raw = m.group(0)
            if raw[0] != "{":
                return raw
            alts = parse_inline(raw[1:-1])
            if alts is None:
                return raw
            name = f"_i{len(inline) + 1}"
            inline[name] = {"items": [{"text": t, "weight": w, "if": None} for w, t in alts], "distinct": False}
            return "{" + name + "}"
        return _TOKEN_V6.sub(one, text)

    for n in out["nodes"].values():
        n["text"] = sub(n["text"])
        for v in n["variants"]:
            v["text"] = sub(v["text"])
    for name in list(pools):
        if not name.startswith("@"):
            for it in pools[name]["items"]:
                it["text"] = sub(it["text"])
    pools.update(inline)
    out["pools"] = pools
    harm = harm_capable(g)
    for n in out["nodes"].values():
        for c in n["children"]:
            c["guard"] = _guard_for(g, out["nodes"][c["next"]], harm) if c["next"] in out["nodes"] else None
    out["harm"] = sorted(harm)
    return out


def lift(lg: dict) -> dict:
    """lower()'s inverse: the normalized graph (without its authoring keys) of a lowered one."""
    out = copy.deepcopy(lg)
    out.pop("harm", None)
    pools = out.pop("pools", {})
    words: dict[str, dict[str, str]] = {}
    named: dict[str, dict] = {}
    for name, p in pools.items():
        if name.startswith("@"):
            per: dict[str, str] = {}
            for it in p["items"]:
                if set(it["if"] or {}) != {"game"}:
                    continue                   # 35: a chief's other titles (lower writes them; the words do not)
                for gn in it["if"]["game"]:
                    per[str(gn)] = it["text"]
            words[name[1:]] = {k: per[k] for k in sorted(per, key=int)}
        elif not name.startswith("_"):
            named[name] = p

    def sub(text: str) -> str:
        def one(m: re.Match) -> str:
            raw = m.group(0)
            if raw[0] == "{" and raw[1:3] == "_i" and raw[1:-1] in pools:
                return inline_text([(it["weight"], it["text"]) for it in pools[raw[1:-1]]["items"]])
            return raw
        return _TOKEN_V6.sub(one, text)

    for n in out["nodes"].values():
        n["text"] = sub(n["text"])
        for v in n["variants"]:
            v["text"] = sub(v["text"])
        for c in n["children"]:
            c.pop("guard", None)
    for p in named.values():
        for it in p["items"]:
            it["text"] = sub(it["text"])
    out["words"] = words
    out["pools"] = named
    if "collection" in out:
        out["collection"] = out.pop("collection")       # after words and pools, as normalize orders it
    return out


# ---- Line layout (story_custom.inc ce_wrap) and pages ------------------------------------------------------------


def wrap(text: str, width: int) -> list[str]:
    """The lines ce_wrap makes of `text` at `width` characters (the player's line breaks kept)."""
    if not text:
        return []
    lines = [""]
    i = 0
    while i < len(text):
        c = text[i]
        if c == "\r":
            i += 1
            continue
        if c == "\n":
            lines.append("")
            i += 1
            continue
        if c == " ":
            if 0 < len(lines[-1]) < width:
                lines[-1] += " "
            i += 1
            continue
        j = i
        while j < len(text) and text[j] not in " \n\r":
            j += 1
        if lines[-1] and len(lines[-1]) + (j - i) > width:
            if lines[-1].endswith(" "):
                lines[-1] = lines[-1][:-1]
            lines.append("")
        for ch in text[i:j]:
            if len(lines[-1]) >= width:
                lines.append("")
            lines[-1] += ch
        i = j
    return lines


def popup_lines(layout: Layout, title: str, text: str) -> int:
    """The panel lines the popup takes (ce_lines_used_in): the title and four breaks first when it leads the text."""
    return len(wrap(title + "\n\n\n\n" + text if layout.with_title else text, layout.width))


_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def paginate(layout: Layout, title: str, text: str, reserve: int = 0) -> tuple[list[str], str | None]:
    """The pages the popup is shown in without scrolling (whole paragraphs where they fit, else whole sentences),
    and why it cannot be (a sentence taller than a page), else None."""
    limit = layout.lines - reserve
    pages: list[str] = []
    page = ""

    def fits(t: str) -> bool:
        return popup_lines(layout, title, t) <= limit

    def put(piece: str, sep: str) -> str | None:
        nonlocal page
        trial = page + sep + piece if page else piece
        if fits(trial):
            page = trial
            return None
        if page:
            pages.append(page)
            page = ""
        if fits(piece):
            page = piece
            return None
        return piece

    for para in text.split("\n"):
        left = put(para, "\n")
        if left is None:
            continue
        for sentence in _SENTENCE_RE.split(left):
            if put(sentence, " ") is not None:
                return pages, f"a sentence is taller than the popup ({sentence[:40]}...)"
    if page:
        pages.append(page)
    return pages, None


# ---- The walk: every history, in every context ---------------------------------------------------------------------


@dataclass(frozen=True)
class Context:
    game: int
    patches: frozenset[str]
    roles: frozenset[str]      # the roles bound in this run
    facts: frozenset[str] = frozenset()      # version 6: "harmable:<role>", "special_present:<kind>",
                                             # "min_population:<n>", "min_children:<n>" that hold
    aliases: frozenset[tuple[str, str]] = frozenset()   # version 6: (alias, member drawn)


def cond_holds(c: Any, ctx: Context, visited: Iterable[str]) -> bool:
    if c is None:
        return True
    (op, arg), = c.items()
    if op == "harmable":
        member = dict(ctx.aliases).get(arg, arg)
        return member in ctx.roles and f"harmable:{member}" in ctx.facts
    if op in ("special_present", "drew", "has_supply") + COUNT_FACTS:
        return fact_of(op, arg) in ctx.facts
    if op in ROLE_FACTS:
        return fact_role(op, arg) in ctx.roles and fact_of(op, arg) in ctx.facts
    if op == "visited":
        return arg in visited
    if op == "role":
        return arg in ctx.roles
    if op == "game":
        return ctx.game in arg
    if op == "patch":
        return arg in ctx.patches
    if op == "not":
        return not cond_holds(arg, ctx, visited)
    if op == "all":
        return all(cond_holds(x, ctx, visited) for x in arg)
    return any(cond_holds(x, ctx, visited) for x in arg)


def event_title(g: dict, game: int, patches: Iterable[str] = ()) -> str:
    """The event's title in `game` with `patches` on (cie-v6-binary.md 18): the first title variant whose condition
    holds, else "title".  A title variant's condition uses only game and patch conditions."""
    ctx = Context(game, frozenset(patches), frozenset())
    for tv in g.get("title_variants", []) or []:
        if cond_holds(tv["if"], ctx, ()):
            return tv["title"]
    return g["title"]


def with_aliases(g: dict, bound: Iterable[str]) -> frozenset[str]:
    """`bound` (villager and stranger roles) with each alias bound when one of its members is, and each other role
    (G2) when both of its alias's members are."""
    rset = {r for r in bound if g["roles"].get(r, {}).get("kind") not in ("alias", "other")}
    out = set(rset)
    for a, v in g["roles"].items():
        if v["kind"] == "alias" and any(m in rset for m in v["of"]):
            out.add(a)
        elif v["kind"] == "other":
            ms = members_of(g["roles"], a)
            if ms and all(m in rset for m in ms):
                out.add(a)
    return frozenset(out)


def contexts(g: dict, games: Iterable[int] | None = None) -> list[Context]:
    """Every game x every patch on or off x every optional role bound or not."""
    optional = [r for r, v in g["roles"].items() if v.get("optional")]
    always = frozenset(r for r in g["roles"] if r not in optional and g["roles"][r]["kind"] not in ("alias", "other"))
    v6 = g.get("version", 1) >= VERSION_V6
    out = []
    for game in (games if games is not None else g["games"]):
        for pbits in product((False, True), repeat=len(g["patches"])):
            pset = frozenset(p for p, on in zip(g["patches"], pbits) if on)
            for rbits in product((False, True), repeat=len(optional)):
                rset = always | {r for r, on in zip(optional, rbits) if on}
                if not v6:
                    out.append(Context(game, pset, frozenset(rset)))
                    continue
                rset = with_aliases(g, rset)
                req_if = (g.get("requirement") or {}).get("if")
                for facts in _fact_sets(g, rset):
                    ctx = Context(game, pset, frozenset(rset), facts)
                    # a context the event's own requirement refuses never runs (the content filters' skip groups,
                    # src/vv_event_content.py): nothing of it is checked
                    if req_if is not None and not cond_holds(req_if, ctx, ()):
                        continue
                    out.append(ctx)
    return out


def _all_conds(g: dict) -> Iterable[Any]:
    for n in g["nodes"].values():
        for v in n["variants"]:
            yield v["if"]
        for c in n["children"]:
            yield c["if"]
        for c in n["choices"]:
            yield c.get("if")
    for p in g.get("pools", {}).values():
        for it in p["items"]:
            yield it["if"]


def _cond_leaves(c: Any, out: list) -> None:
    if c is None:
        return
    (op, arg), = c.items()
    if op == "not":
        _cond_leaves(arg, out)
    elif op in ("all", "any"):
        for x in arg:
            _cond_leaves(x, out)
    else:
        out.append((op, arg))


def _fact_sets(g: dict, bound: frozenset[str]) -> list[frozenset[str]]:
    """Version 6: every combination of the run-time facts the graph's conditions ask about.  A role that keeps
    protected villagers out is always harmable when bound (it is cast unprotected); other roles' harmable, and
    each special present, may go either way; the population and children thresholds rise together."""
    harm = harm_capable(g)
    base = {f"harmable:{r}" for r in bound if g["roles"][r]["kind"] == "villager" and protect_excluded(g, r, harm)}
    leaves: list = []
    for c in _all_conds(g):
        _cond_leaves(c, leaves)
    req_if = (g.get("requirement") or {}).get("if")
    if req_if is not None:
        _cond_leaves(req_if, leaves)   # the requirement's own facts (min_population ...): its contexts exist too
    free = sorted({f"harmable:{a}" for op, a in leaves if op == "harmable" and a in bound
                   and g["roles"].get(a, {}).get("kind") == "villager" and f"harmable:{a}" not in base}
                  | {f"special_present:{a}" for op, a in leaves if op == "special_present"}
                  | {fact_of(op, a) for op, a in leaves if op in ("drew", "has_supply")}
                  | {fact_of(op, a) for op, a in leaves if op in ROLE_FACTS and fact_role(op, a) in bound})
    pops = sorted({a for op, a in leaves if op == "min_population"})
    kids = sorted({a for op, a in leaves if op == "min_children"})
    graves = sorted({a for op, a in leaves if op == "min_graves"})     # 47
    out = []
    for bits in product((False, True), repeat=len(free)):
        on = {f for f, b in zip(free, bits) if b}
        for i in range(len(pops) + 1):
            for j in range(len(kids) + 1):
                for k in range(len(graves) + 1):
                    out.append(frozenset(base | on | {f"min_population:{n}" for n in pops[:i]}
                                         | {f"min_children:{n}" for n in kids[:j]}
                                         | {f"min_graves:{n}" for n in graves[:k]}))
    return out


def default_facts(g: dict, bound: Iterable[str]) -> frozenset[str]:
    """The facts a chances table assumes: every bound villager harmable, every threshold met, no special present."""
    leaves: list = []
    for c in _all_conds(g):
        _cond_leaves(c, leaves)
    return frozenset({f"harmable:{r}" for r in bound if g["roles"].get(r, {}).get("kind") == "villager"}
                     | {f"{op}:{a}" for op, a in leaves if op in COUNT_FACTS})


@dataclass
class Popup:
    layout: str                         # "plain", "question", "result"
    text: str = ""                      # the raw text, as the nodes join it
    worst: str = ""                     # at its widest in the game
    effects: bool = False               # carries villager effects (refusal lines)
    nodes: list[str] = field(default_factory=list)
    room: int = 0                       # lines kept for a question's third and fourth buttons (answer_room)
    answers: int = 0                    # a question's buttons shown (version 6: its answer's page room)
    titles: list[str] = field(default_factory=list)   # the titles in force on it ("" = the event's), in order
    chosen: str = ""                    # a question's: the choice this history takes, as its row shows it at its
                                        # widest (one_popup puts it first in the answer's text)
    new_page: bool = False              # 19a: its first node starts the event's one popup afresh


@dataclass
class History:
    """One history from the start to an ending."""
    choice: int | None                  # the first question's button (0, 1), None without a question
    nodes: tuple[str, ...]
    chance: Fraction
    popups: list[Popup]
    award: tuple | None                       # the award deferred or paid: (kind, amount or (min, max), scaled)
    paid: bool
    effects: list[tuple[str, dict]]           # (node, effect) in order
    ctx: Context
    answers: tuple[tuple[str, int], ...] = ()  # every question on the way and the button answered, in order

    @property
    def end(self) -> str:
        return self.nodes[-1]


def node_text(node: dict, ctx: Context, visited: Iterable[str]) -> str:
    for v in node["variants"]:
        if cond_holds(v["if"], ctx, visited):
            return v["text"]
    return node["text"]


def _resolved_children(node: dict, ctx: Context, visited: tuple[str, ...]) -> list[tuple[str, int]]:
    out = []
    for c in node["children"]:
        # Version 6: a child's harm guard (lower()) must hold too.
        if cond_holds(c["if"], ctx, visited) and cond_holds(c.get("guard"), ctx, visited):
            out.append((c["next"], c["weight"]))
        elif c["else"] is not None:
            out.append((c["else"], c["weight"]))
    if not out and node["else"] is not None:
        out.append((node["else"], 1))
    return out


# ---- Automatic outcome lines (cie-v6-binary.md 25) ------------------------------------------------------------------
#
# <R> is the effect's role's name placeholder, <P> its his/her (a possessive: "shakes <P> head"), <H> its he/she (a
# subject: "what <H> does best" -- never <P> there, live v1.35.97: "in what his does best"; a group's line says "what
# they do best"), <S> the skill's name and <W> the preference word as the
# game lists them.  The keys and lines are pinned equal to story_graph.inc CG_AUTO_LINES (tests/test_cie_graph_v6.py).
#
# New Believers with Guardians of Isola Rewrite: these lines say "an Isolan" for "a Heathen" (story_graph.inc
# cg_auto_guardians, CG_GUARDIANS_BECOMES; docs/event-collection/guardians-wording.md, "The branching engine's own
# words").  Pinned by tests/test_guardians_wording_switches.py.
GUARDIANS_AUTO_LINES = {"status": "<R> becomes an Isolan.", "apostasy": "<R> becomes an Isolan."}

AUTO_LINES = {
    "food+": "The village gains <N> food.",
    "food-": "The village loses <N> food.",
    "tech+": "The village gains <N> tech points.",
    "tech-": "The village loses <N> tech points.",
    "kill": "<R> dies.",
    "kill_injuries": "<R> suffers fatal injuries.",
    "vanish": "<R> disappears from the village.",
    "vanish_leaves": "<R> leaves the village.",
    "status": "<R> becomes a Heathen.",
    "health": "<R>'s health is now <N>.",
    "like": "<R> now likes <W>.",
    "dislike": "<R> now dislikes <W>.",
    "unlike": "<R> no longer likes <W>.",
    "undislike": "<R> no longer dislikes <W>.",
    "skill+": "<R> gains <N> <S> skill.",
    "skill-": "<R> loses <N> <S> skill.",
    "sick": "<R> becomes sick.",
    "celebrate_all": "Everyone celebrates.",
    "celebrate": "<R> celebrates.",
    "mood+": "<R> celebrates.",
    "mood-": "<R> shakes <P> head.",
    "health_change+": "<R> gains <N> health.",
    "health_change-": "<R> loses <N> health.",
    "set100": "<R> masters <S>.",
    "set0": "<R> loses all <S> skill.",
    "set": "<R>'s <S> skill is now <N>.",
    "damage": "A building loses <N>% of its construction.",
    "head": "<R>'s head changes.",
    "clothes": "<R>'s clothes change.",
    "die_unrecovered": "<R> dies. The body is not recovered.",
    "baby_lost": "<R>'s baby is lost.",
    "old_look": "<R> looks older.",
    "sex_male": "<R> is now male.",
    "sex_female": "<R> is now female.",
    # the engine's newer effects (cure 35, young look 37, repair 36, a skill gain to the villager's best skill)
    "cure": "<R> is cured.",
    "young_look": "<R> looks younger.",
    "repair": "The damaged buildings are being repaired.",
    "skill_best": "<R> gains <N> skill in what <H> does best.",
    # the people effects (codes 28-33)
    "pregnant": "<R> is expecting a baby.",
    "nursing": "<R> is caring for a baby.",
    "clone": "A double of <R> appears.",
    "body_swap": "<R> and <Q> swap bodies.",
    "lose_name": "<R> forgets <P> name.",
    "change_name": "<R> is now called <W>.",
    "change_age": "<R> is now <N> years old.",
    # New Believers' Faith (faith 38, join 39, apostasy 40)
    "faith": "<R>'s Faith rises by <N>.",
    "faith-": "<R>'s Faith falls by <N>.",      # 48: a loss
    "join": "<R> joins the tribe.",
    "apostasy": "<R> becomes a Heathen.",
    "presentation": "<R>'s gender presentation changes.",
    # Village Solidarity (its companion): the change a tagged page made, after the 0..100 clamp
    "solidarity+": "Village Solidarity rises by <N>.",
    "solidarity-": "Village Solidarity falls by <N>.",
    # The village effects (cie-v6-binary.md 39-41): written as each is made, with what it made (village.inc)
    "supply+": "The village gains <N> <W>.",
    "supply-": "The village loses <N> <W>.",
    "trade_give": "The village gives <N> <W>.",
    "trade_get": "The village gets <N> <W>.",
    "group_song": "The village sings together.",
    "group_chant": "The village chants together.",
    "group_speech": "The village gathers for a speech.",
    "group_dance": "The village dances.",
    "group_pray": "The village prays.",
    "group_relax": "The village relaxes.",
    "group_swim": "The village goes swimming.",
    "group_pond": "The village gathers at the water.",
    "group_play": "The children play.",
    "group_stories": "The elders tell stories.",
    "group_celebrate": "Everyone celebrates.",
    "group1_song": "<W> sings.",
    "group1_chant": "<W> chants.",
    "group1_speech": "<W> gives a speech.",
    "group1_dance": "<W> dances.",
    "group1_pray": "<W> prays.",
    "group1_relax": "<W> relaxes.",
    "group1_swim": "<W> goes swimming.",
    "group1_pond": "<W> goes to the water.",
    "group1_play": "<W> plays.",
    "group1_stories": "<W> tells a story.",
    "group1_celebrate": "<W> celebrates.",
    "group_sick": "<N> villagers become sick.",
    "group_sick1": "One villager becomes sick.",
    "group_cure": "Every villager is cured.",
    "group_work": "The village works on <W>.",
    "timer_later": "The next island event will come <N> hours later.",
    "timer_later1": "The next island event will come 1 hour later.",
    "timer_soon": "The next island event will come in about a minute.",
    "level_up": "The village's <W> technology rises to level <N>.",
    "level_down": "The village's <W> technology falls to level <N>.",
    "weather_clear": "The sky clears.",
    "weather_sun": "The sun comes out.",
    "weather_rain": "It starts to rain.",
    "weather_storm": "A storm rolls in.",
    "weather_fog": "Fog rolls in.",
    # The owner (2026-11-19): every amount exact, singular and plural.  A group's change is written as it is made
    # (cg_group_effect): <C> how many villagers it changed, <N> the change (<L> to <N> when they differ), <W> the one
    # villager's name.  Added at the end: the lines above keep their places (their translation keys).
    "tech1+": "The village gains 1 tech point.",
    "tech1-": "The village loses 1 tech point.",
    "skill_best-": "<R> loses <N> skill in what <H> does best.",
    "group_skill+": "<C> villagers each gain <N> <S> skill.",
    "group_skill-": "<C> villagers each lose <N> <S> skill.",
    "group_skill+r": "<C> villagers gain <L> to <N> <S> skill.",
    "group_skill-r": "<C> villagers lose <L> to <N> <S> skill.",
    "group1_skill+": "<W> gains <N> <S> skill.",
    "group1_skill-": "<W> loses <N> <S> skill.",
    "group_best+": "<C> villagers each gain <N> skill in what they do best.",
    "group_best-": "<C> villagers each lose <N> skill in what they do best.",
    "group_best+r": "<C> villagers gain <L> to <N> skill in what they do best.",
    "group_best-r": "<C> villagers lose <L> to <N> skill in what they do best.",
    "group1_best+": "<W> gains <N> <S> skill.",
    "group1_best-": "<W> loses <N> <S> skill.",
    "group_health_change+": "<C> villagers each gain <N> health.",
    "group_health_change-": "<C> villagers each lose <N> health.",
    "group_health_change+r": "<C> villagers gain <L> to <N> health.",
    "group_health_change-r": "<C> villagers lose <L> to <N> health.",
    "group1_health_change+": "<W> gains <N> health.",
    "group1_health_change-": "<W> loses <N> health.",
    "group_faith+": "The Faith of <C> villagers rises by <N> each.",
    "group_faith+r": "The Faith of <C> villagers rises by <L> to <N>.",
    "group1_faith+": "<W>'s Faith rises by <N>.",
    "group_set": "The <S> skill of <C> villagers is now <N>.",
    "group_set_best": "The best skill of <C> villagers is now <N>.",
    "group1_set": "<W>'s <S> skill is now <N>.",
    "group_health": "The health of <C> villagers is now <N>.",
    "group1_health": "<W>'s health is now <N>.",
    # 45 (the owner, 2026-11-23): the Heathens' own cast -- the tribe's effects are the Heathens' village's ("village,
    # NOT camp") and change nothing, so each ends "(no effect)" (story_graph.inc cg_flavor_only).  Guardians of Isola:
    # "the Isolans' village" (GUARDIANS_AUTO_LINES).
    "hv_food+": "The Heathens' village gains <N> food. (no effect)",
    "hv_food-": "The Heathens' village loses <N> food. (no effect)",
    "hv_tech+": "The Heathens' village gains <N> tech points. (no effect)",
    "hv_tech-": "The Heathens' village loses <N> tech points. (no effect)",
    "hv_tech1+": "The Heathens' village gains 1 tech point. (no effect)",
    "hv_tech1-": "The Heathens' village loses 1 tech point. (no effect)",
    "hv_damage": "A building in the Heathens' village loses <N>% of its construction. (no effect)",
    "hv_repair": "The Heathens' village's damaged buildings are being repaired. (no effect)",
    "hv_supply+": "The Heathens' village gains <N> <W>. (no effect)",
    "hv_supply-": "The Heathens' village loses <N> <W>. (no effect)",
    "hv_trade": "The Heathens' village makes a trade. (no effect)",
    "hv_level": "The Heathens' village's technology changes. (no effect)",
    "hv_group": "The Heathens' village gathers together. (no effect)",
    "hv_celebrate_all": "Everyone in the Heathens' village celebrates. (no effect)",
    # 45 (the owner, 2026-11-23): "Puzzle heathens are EXEMPT from any actual effects AT ALL TIMES" -- a puzzle's
    # Heathen (roles 12-17) cast with the row: the page may tell anything of them, nothing is made, and this line says
    # so once (story_graph.inc cg_puzzle_effect).
    "pz_flavor": "Nothing really happens to <W>. (no effect)",
    # The owner (2026-11-23): an outcome that changes nothing ends with this line (with_no_effect).  Last, in the
    # engine's order (story_graph.inc CG_AUTO_LINES; tests/test_exact_result_amounts.py).
    "no_effect": "(no effect)",
}
GUARDIANS_AUTO_LINES.update({k: v.replace("Heathens'", "Isolans'") for k, v in AUTO_LINES.items()
                             if k.startswith("hv_")})


# ---- "(no effect)" (the owner, 2026-11-23, in capitals: "ANYTHING FLAVOR OR NO EFFECT outcome in an island event
# MUST HAVE (no effect) at the end.") ---------------------------------------------------------------------------------
#
# An OUTCOME is the part of a run from an answer (or, with no question, from the start) to the event's end -- never
# a part that leads to a question.  It changes nothing when none of its nodes (branches too) has an effect of any
# kind, a line or a hidden one (an action, a trait, a like, a mood), and none carries a Village Solidarity raise or
# lower tag while that companion is started (a neutral tag never moves the score).  Its last popup then ends with the
# line "(no effect)", after its words and automatic lines, unless its words already end with it.  The effects
# authored decide it, never what a roll made of them.  story_graph.inc cg_part_changes / cg_no_effect_mark.
NO_EFFECT_LINE = "(no effect)"


HEATHEN_FLAVOR_EFFECTS = ("food", "tech", "pay_award", "damage", "repair", "supply", "trade", "new_villager")


def flavor_only(e: dict) -> bool:
    """45: with the Heathens' own cast (New Believers, the row, every villager cast a Heathen), whether effect `e` is
    the Heathens' village's -- the tribe's food, tech, award, buildings, goods, a newcomer, research, everyone at
    once -- and so changes nothing (story_graph.inc cg_flavor_only)."""
    do = e["do"]
    if do in HEATHEN_FLAVOR_EFFECTS:
        return True
    if do == "village":
        return e.get("what") == "tech_level"
    if do == "trait":
        return False
    every = effect_role(e) is None and not e.get("target")   # the role byte 0xFF: every living, listed villager
    return every if do == "group" else every or bool(e.get("target"))


def outcome_changes_nothing(nodes: Iterable[dict], solidarity: bool = False, heathen_cast: bool = False) -> bool:
    """Whether an outcome made of `nodes` (lowered nodes, the answer's first to the end) changes nothing; with
    `solidarity` (the Village Solidarity companion started) a raise or lower tag is a change.  `heathen_cast`: the
    Heathens' own cast (45), whose tribe-wide effects (flavor_only) and solidarity tags change nothing."""
    for n in nodes:
        if any(not (heathen_cast and flavor_only(e)) for e in n.get("effects") or ()):
            return False
        if solidarity and not heathen_cast and n.get("solidarity") in ("raise", "lower"):
            return False
    return True


def ends_no_effect(text: str) -> bool:
    """Whether `text` already ends with "(no effect)" (any case, its parentheses written \\( \\) or not; spaces, line
    breaks and a full stop after it)."""
    return text.rstrip(" \n\r\t.").replace("\\", "").lower().endswith(NO_EFFECT_LINE)


def with_no_effect(text: str, escaped: bool = False, game: int | None = None) -> str:
    """`text` with the "(no effect)" line after it (story_graph.inc cg_no_effect_mark); as it is when it ends so.
    `escaped`: `text` is a version 6 graph's words before they are filled, where a parenthesis is written \\( \\)
    (their glyph fallback comes with the filling).  `game`: words before version 6 shown in that game, which no
    glyph fallback reaches -- the line takes its own (A New Home, The Lost Children: "-no effect-", without the
    Unicode Text companion; Codex, #853)."""
    if ends_no_effect(text):
        return text
    line = AUTO_LINES["no_effect"]
    if escaped:
        line = line.replace("(", "\\(").replace(")", "\\)")
    elif game is not None:
        line = glyph_fallback(line, game)
    return text + "\n" + line if text else line


# A good's words for one of it and for many (story_graph_village.inc cg_good_words); other goods as they are.
GOOD_WORDS = {"tech": ("tech point", "tech points"), "collectible": ("collectible", "collectibles"),
              "cutting_tools": ("cutting tool", "cutting tools"), "berries": ("berry", "berries"),
              "coconuts": ("coconut", "coconuts"), "blackberries": ("blackberry", "blackberries")}


def good_words(word: str, number: int) -> str:
    """`word`'s words for `number` of it (a good's singular or plural; underscores as spaces)."""
    one, many = GOOD_WORDS.get(word, (word, word))
    return (one if abs(number) == 1 else many).replace("_", " ")
# The widest a scaled food / tech amount can grow (the "Island Events Scale ..." patches): the fit takes this many
# times the amount when no roll is given (with Scrolling Popups only the bytes count).
AUTO_SCALE_ROOM = 100
# The widest a scaled food / tech amount can grow (the "Island Events Scale ..." patches): the fit takes this many
# digits when no roll is given (with Scrolling Popups only the bytes count).
AUTO_SCALE_ROOM = 100


def _auto_fill(key: str, role: str | None, skill: str = "", word: str = "", number: int | None = None,
               other: str | None = None) -> str:
    """One line of AUTO_LINES with its role's placeholders, its words and its number put in (the names not yet
    filled).  <N> is the amount as a plain number, never signed (the line's verb says gain or loss); <Q> the other
    role's name (a body swap).  One tech point is "1 tech point" (story_graph.inc cg_amount_key)."""
    if key in ("tech+", "tech-") and abs(number or 0) == 1:
        key = "tech1" + key[-1]
    line = AUTO_LINES[key]
    if role is not None:
        line = (line.replace("<R>", f"({role}.Name)").replace("<P>", f"({role}.his/her)")
                .replace("<H>", f"({role}.he/she)"))
    if other is not None:
        line = line.replace("<Q>", f"({other}.Name)")
    return line.replace("<S>", skill).replace("<W>", word).replace("<N>", str(abs(number or 0)))


def _sign_keys(stem: str, lo: int, hi: int) -> list[tuple[str, int]]:
    """The keys a lo..hi change can give, each with its widest number."""
    return ([(stem + "-", lo)] if lo < 0 else []) + ([(stem + "+", hi)] if hi > 0 else [])


def auto_line_options(e: dict, game: int, award: tuple | None = None, fx: list[int] | None = None,
                      sex: str | None = None) -> list[str]:
    """The lines effect `e` can give in `game` (raw text: placeholders kept), or with `fx` (its walk roll [a, b])
    the one it gives (a list of one, or none).  `award`: the award pay_award pays, (kind, amount or (min, max), ...).
    `sex`: the role's sex before a sex_change ("m" / "f"; None: both lines can be given)."""
    gm = GAMES[game]
    do = e["do"]
    r = effect_role(e)
    if do in ("food", "tech"):
        if e.get("defer"):
            return []                                   # its pay_award tells it
        amount = effect_amount(e, game)
        if fx is not None:
            lo = hi = fx[0]
        else:
            lo, hi = amount if isinstance(amount, tuple) else (amount, amount)
            if e.get("scaled"):
                lo, hi = lo * AUTO_SCALE_ROOM, hi * AUTO_SCALE_ROOM
        return [_auto_fill(k, None, number=n) for k, n in _sign_keys(do, lo, hi)]
    if do == "pay_award":
        if award is None:
            return []
        amount = award[1]
        lo, hi = amount if isinstance(amount, tuple) else (amount, amount)
        return [_auto_fill(k, None, number=n) for k, n in _sign_keys(award[0], lo, hi)]
    if e.get("target"):
        # a group's change: written as it is made (story_graph.inc cg_group_line), so a simulated run has none; the
        # fit takes the widest it can give
        return [] if fx is not None else _group_lines(e, gm)
    if r in NEW_ROLES:
        return []                                       # a new villager: the engine's own lines
    if do in ("kill", "vanish"):
        return [_auto_fill(do + ("_" + e["line"] if e.get("line") else ""), r)]
    if do == "health":
        return [_auto_fill("health", r, number=fx[0] if fx is not None else e["max"])]
    if do == "faith":
        # 33c / 48: the Faith really changed (a villager at its limit has no line: story_graph.inc cg_auto_add)
        n = e["amount"]
        return [_auto_fill("faith" if n > 0 else "faith-", r, number=n)]
    if do in ("status", "sick", "die_unrecovered", "baby_lost", "old_look", "presentation", "cure", "young_look",
              "pregnant", "nursing", "clone", "lose_name", "join", "apostasy"):
        return [_auto_fill(do, r)]
    if do == "body_swap":
        return [_auto_fill("body_swap", r, other=e["with"])]
    if do == "change_name" and e.get("name_of"):
        return [_auto_fill("change_name", r, word=f"({e['name_of']})")]   # the stranger's drawn name
    if do == "change_name":
        # a random name: drawn when the page is laid out (the engine's cg_pre), the widest the game's room holds
        name = e.get("name") or ("W" * gm.name_room if fx is None else None)
        return [_auto_fill("change_name", r, word=name)] if name else []
    if do == "change_age":
        # the age it becomes, drawn when the page is laid out (the engine's cg_pre): the widest 3 digits
        return [_auto_fill("change_age", r, number=CHANGE_AGE_YEARS_MAX)] if fx is None else []
    if do == "sex_change":
        keys = ["sex_female"] if sex == "m" else ["sex_male"] if sex == "f" else ["sex_female", "sex_male"]
        return [_auto_fill(k, r) for k in keys]
    if do == "damage":
        return [_auto_fill("damage", None, number=fx[0] if fx is not None else e["max"])]
    if do == "repair":
        return [_auto_fill("repair", None)]
    if do == "skill" and e.get("best"):
        if "set" in e:
            return [_auto_fill("skill_best", r, number=e["set"])]
        lo, hi = (fx[1], fx[1]) if fx is not None else (e["min"], e["max"])
        return ([_auto_fill("skill_best-", r, number=lo)] if lo < 0 else []) + \
            ([_auto_fill("skill_best", r, number=hi)] if hi > 0 else [])
    if do == "celebrate":
        return [_auto_fill("celebrate_all", None)] if r is None else [_auto_fill("celebrate", r)]
    if do == "mood":
        return [_auto_fill("mood+" if e["mood"] == "good" else "mood-", r)]
    if do == "health_change":
        lo, hi = (fx[0], fx[0]) if fx is not None else (e["min"], e["max"])
        return [_auto_fill(k, r, number=n) for k, n in _sign_keys("health_change", lo, hi)]
    if do == "appearance":
        return ([_auto_fill("head", r)] if e.get("head") is not None else []) + \
            ([_auto_fill("clothes", r)] if e.get("body") is not None else [])
    if do == "preference":
        key = ("un" if e.get("remove") else "") + ("dislike" if e["list"] == "dislikes" else "like")
        if e["preference"] != PREF_RANDOM:
            return [_auto_fill(key, r, word=e["preference"])]
        if fx is not None:
            return [_auto_fill(key, r, word=gm.preferences[fx[0]])] if 0 <= fx[0] < len(gm.preferences) else []
        return [_auto_fill(key, r, word=w) for w in gm.preferences]
    if do == "skill":
        if fx is not None:
            skills = [gm.skills[fx[0]]] if 0 <= fx[0] < len(gm.skills) else []
        else:
            skills = [s for s in e["skills"] if s in gm.skills]
        if "set" in e:
            key = "set100" if e["set"] == 100 else "set0" if e["set"] == 0 else "set"
            return [_auto_fill(key, r, skill=s, number=e["set"]) for s in skills]
        lo, hi = (fx[1], fx[1]) if fx is not None else (e["min"], e["max"])
        return [_auto_fill(k, r, skill=s, number=n) for s in skills for k, n in _sign_keys("skill", lo, hi)]
    if do in ("supply", "trade", "group", "village"):
        # 39-41: written as each is made (village.inc cg_after_line), so a simulated run has none; the fit takes the
        # widest it can give
        return [] if fx is not None else _village_lines(e, gm)
    return []                                           # action, new villager, age: no line (their own logs)


def _group_line(key: str, count: int = 0, low: int = 0, number: int = 0, skill: str = "", word: str = "") -> str:
    """One group line of AUTO_LINES with its numbers and words put in (story_graph.inc cg_group_line)."""
    return (AUTO_LINES[key].replace("<C>", str(count)).replace("<L>", str(abs(low))).replace("<S>", skill)
            .replace("<W>", word).replace("<N>", str(abs(number))))


def _group_lines(e: dict, gm: "Game") -> list[str]:
    """The lines a group's skill or health change can write as it is made, at their widest (a range, every
    villager of the largest village, the widest skill)."""
    do = e["do"]
    many = 256
    if do == "skill":
        if "set" in e:
            skill = max((s for s in e.get("skills", []) if s in gm.skills), key=len, default="")
            return [_group_line("group_set_best" if e.get("best") else "group_set", many, 0, e["set"], skill)]
        stem = "best" if e.get("best") else "skill"
        skill = "" if e.get("best") else max((s for s in e["skills"] if s in gm.skills), key=len, default="")
        lines = []
        for sign, n in (("-", e["min"]), ("+", e["max"])):
            if (n < 0) == (sign == "-") and n != 0:
                lines.append(_group_line(f"group_{stem}{sign}r", many, 100, n, skill))
        return lines
    if do == "health_change":
        return [_group_line(f"group_health_change{sign}r", many, 100, n)
                for sign, n in (("-", e["min"]), ("+", e["max"])) if n != 0 and (n < 0) == (sign == "-")]
    if do == "health":
        return [_group_line("group_health", many, 0, e["max"])]
    return []


def _village_lines(e: dict, gm: "Game") -> list[str]:
    """The lines a village effect can write as it is made (story_graph_village.inc), at their widest."""
    def good(word: str, number: int = 2) -> str:
        return good_words(word, number)

    do = e["do"]
    big = 99999
    if do == "supply":
        return [_auto_fill("supply+" if e["max"] > 0 else "supply-", None, word=good(e["item"]), number=big)]
    if do == "trade":
        return [_auto_fill("trade_give", None, word=good(e["give"], e["give_amount"]), number=e["give_amount"]),
                _auto_fill("trade_get", None, word=good(e["get"], e["get_amount"]), number=e["get_amount"])]
    if do == "group":
        kind = e["kind"]
        if kind == "sick":
            return [_auto_fill("group_sick", None, number=big)]
        if kind == "cure":
            return [_auto_fill("group_cure", None)]
        if kind == "work":
            return [_auto_fill("group_work", None, word=e["skill"])]
        if kind == "effect":
            return []
        if e.get("who", "all") == "all":
            return [_auto_fill("group_" + kind, None)]
        return [_auto_fill("group1_" + kind, None, word="W" * gm.name_room)]
    what = e["what"]
    if what == "event_timer":
        return [_auto_fill("timer_later", None, number=EVENT_TIMER_HOURS)] if e["max"] > 0 else \
            [_auto_fill("timer_soon", None)]
    if what == "tech_level":
        area = max(TECH_AREAS.get(gm.number, ("",)), key=len)
        return [_auto_fill("level_up" if e["step"] > 0 else "level_down", None, word=area, number=3)]
    if what == "weather":
        return [_auto_fill("weather_" + e["weather"], None)]
    return []


def widest_auto_line(lg: dict, e: dict, game: "Game", award: tuple | None) -> str:
    """Effect `e`'s line at its widest in `game` (its worst case the longest; the first on a tie), or ""."""
    best, most = "", -1
    for line in auto_line_options(e, game.number, award):
        size = len(worst_v6(line, lg, game, award))
        if size > most:
            best, most = line, size
    return best


def says_award(text: str | None) -> bool:
    """Whether a node's own words say the award's amount ("(award)", any case): its pay_award then has no automatic
    line -- the text states the amount paid, so the line would say it twice (The Cooking Contest, v1.35.97: "Your
    village gains 590 food." then "The village gains 590 food.").  The engine's own test: story_graph.inc
    cg_says_award."""
    return "(award)" in (text or "").lower()


def says_award2(text: str | None) -> bool:
    """Whether a node's own words say "(award2)" (any case): the amount of its own food / tech change (award2_effect),
    which then has no automatic line -- the text states it (the owner, 2026-11-22: a node that tells two kinds, "Your
    village loses (award2) food. Your villagers gain (award) tech points.").  The engine's: cg_says_word."""
    return "(award2)" in (text or "").lower()


def award2_effect(effects: list[dict]) -> int | None:
    """The index in a node's effects of the change its (award2) states: its first food or tech effect that is not
    the award (no "defer"); None when it has none.  story_graph.inc cg_award2_effect."""
    return next((k for k, e in enumerate(effects) if e["do"] in ("food", "tech") and not e.get("defer")), None)


def award2_width(e: dict, game: "Game") -> int:
    """(award2)'s widest amount in digits for effect `e` (never signed: the author's verb says which way), as
    (award)'s: AWARD_WIDEST for a scaled amount."""
    amount = effect_amount(e, game.number)
    widest = max(abs(x) for x in amount) if isinstance(amount, tuple) else abs(amount)
    return AWARD_WIDEST if e.get("scaled") else len(str(widest))


def fill_award(text: str, award: tuple[str, int] | None) -> str:
    """`text` with each (award) and (award_unit) (any case) filled with `award` = (kind, amount), the award as it
    stands at the node (None: none deferred yet -- both nothing) -- story_graph.inc cg_group's CG_EXPAND_AWARD pass
    over each node's own words, before the text joins its popup.  (AWARD_UNIT) in capitals: the unit in capitals."""
    def one(m: re.Match) -> str:
        if m.group(1).lower() == "award":
            return str(award[1]) if award else ""
        unit = UNITS[award[0]] if award else ""
        return unit.upper() if not any(c.islower() for c in m.group(1)) else unit
    return re.sub(r"(?<!\\)\((award|award_unit)\)", one, text, flags=re.IGNORECASE)


def fill_award2(text: str, amount: int) -> str:
    """`text` with each (award2) (any case) filled with `amount`, never signed -- story_graph.inc cg_expand's
    CG_PH_AWARD2 with the node's own change, before the text joins its popup."""
    return re.sub(r"\(award2\)", str(abs(amount)), text, flags=re.IGNORECASE)


def with_auto_lines(text: str, lines: Iterable[str]) -> str:
    """A node's text followed by its automatic lines, each after a line break (none: the text as it is)."""
    lines = [x for x in lines if x]
    return "\n".join(([text] if text else []) + lines)


def walk(g: dict, ctx: Context, problems: list[str] | None = None, memo: dict | None = None) -> list[History]:
    """Every history of the graph in `ctx`, with its chance (each question button counts as 1).  Problems on a
    history (an unbound role, an award never deferred, a dead end, ...) are added to `problems`.  Version 6: the
    walk runs over the lowered graph (lower()); each alias's member is a chance split at the start.

    `memo`: a dict the walks of ONE graph `g` may share (validate passes one for all its contexts).  It keeps what
    the walk would otherwise work out again on every history: each popup text's worst case (worst_v6) and each
    text's placeholders and pool tokens.  The results are exactly the same as without it: a worst case is reused
    only where every condition it can ask about has the same answer (_WorstMemo)."""
    v6 = g.get("version", 1) >= VERSION_V6
    lg = lower(g) if v6 else g
    nodes = lg["nodes"]
    game = GAMES[ctx.game]
    found: list[History] = []
    seen: set[str] = set()
    ctx0 = ctx
    memo = {} if memo is None else memo
    worst_memo = memo.setdefault("worst", _WorstMemo())
    text_memo = memo.setdefault("texts", {})
    auto_memo = memo.setdefault("auto lines", {})
    checked: set = set()               # this walk's text checks made (_walk_text_v6): say() keeps one walk's messages
    award2_widths: dict[str, int | None] = {}

    def award2_wide(nid: str) -> int | None:
        """award2_width of node `nid`'s own food or tech change in this walk's game; None when it has none."""
        if nid not in award2_widths:
            fx = nodes[nid]["effects"]
            k = award2_effect(fx)
            award2_widths[nid] = None if k is None else award2_width(fx[k], game)
        return award2_widths[nid]

    def widest_line(nid: str, k: int, e: dict, award) -> str:
        """widest_auto_line(lg, e, game, award) for node `nid`'s effect `k` (a pure function of them; the lowered
        graphs of one graph's walks are the same)."""
        key = (game.number, nid, k, repr(award))
        out = auto_memo.get(key)
        if out is None:
            out = auto_memo[key] = widest_auto_line(lg, e, game, award)
        return out

    def say(msg: str) -> None:
        if problems is not None and msg not in seen:
            seen.add(msg)
            problems.append(msg)

    where = f"{game.name}" + (f" with {', '.join(sorted(ctx.patches))}" if ctx.patches else "") + \
        ("" if all(r in ctx.roles for r in g["roles"]) else
         f" without {', '.join(r for r in g['roles'] if r not in ctx.roles)}")

    v2 = g.get("version", 1) >= 2
    max_popups = MAX_POPUPS_PER_RUN_V2 if v2 else MAX_POPUPS_PER_RUN

    # seg: (a question has been answered on the way, a page was shown since the last question (or the start),
    #       a node with changes was reached since then) -- the companion shows each answer's own page first, and a
    #       change needs a page to come with (version 2).
    def visit(nid: str, choice, path: tuple, chance: Fraction, popups: list[Popup], award, paid: bool,
              gone: frozenset, effects: list, answers: tuple = (), seg: tuple = (False, False, False),
              title: str = "") -> None:
        if len(found) >= MAX_PATHS:
            say(f"more than {MAX_PATHS} histories: the graph is too big")
            return
        node = nodes[nid]
        path = path + (nid,)
        # This history's own popups: a visit changes only the last one (or one it appends), so only that is copied;
        # the earlier ones, never changed again, are the same objects in every history that shares them.
        if popups:
            p = popups[-1]
            popups = popups[:-1] + [Popup(p.layout, p.text, p.worst, p.effects, list(p.nodes), p.room, p.answers,
                                          list(p.titles), p.chosen, p.new_page)]
        else:
            popups = []
        ntitle = node.get("title", "") if node["type"] != "branch" else ""   # cie-v6-binary.md 14
        effects = list(effects)
        # Effects first: an award deferred here is the (award) of this node's own text.
        for e in node["effects"]:
            do = e["do"]
            cap = EFFECT_CAPS[do]
            if cap and not game.caps & cap:
                say(f"node {nid}: {do} is not offered in {game.name}'s Custom Island Event")
            if do in ("food", "tech") and e["defer"]:
                if award is not None and not paid:
                    say(f"node {nid} ({where}): an award is deferred while another is still unpaid")
                amount = effect_amount(e, game.number)
                award, paid = (do, amount, e["scaled"]), False
            elif do == "pay_award":
                if award is None or paid:
                    say(f"node {nid} ({where}): pay_award with no award deferred on the way here")
                paid = True
            if v6:
                if "set" in e and not game.caps & CAP_SKILLS:
                    say(f"node {nid}: skill is not offered in {game.name}'s Custom Island Event")
                r = effect_role(e)
                if r is not None and r not in NEW_ROLES:
                    kind = g["roles"].get(r, {}).get("kind")
                    member = dict(ctx.aliases).get(r, r)
                    if kind not in ("villager", "alias", "other"):
                        say(f"node {nid}: {do} acts on {r!r}, which is not a villager role")
                    elif r not in ctx.roles:
                        say(f"node {nid} ({where}): {do} acts on {r}, who may not be bound here")
                    elif member in gone:
                        say(f"node {nid} ({where}): {do} acts on {r}, who is already gone")
                    if do in GONE_EFFECTS_V6:
                        gone = gone | {member}
                    if do == "status" and e.get("status") not in game.statuses:
                        say(f"node {nid}: status {e.get('status')} is not in {game.name}")
                    if do == "preference" and e.get("preference") not in game.preferences + (PREF_RANDOM,):
                        say(f"node {nid}: {e.get('preference')!r} is not one of {game.name}'s preferences")
                for key in ("partner", "with"):
                    # the second villager (a pregnancy's partner, a body swap's other): a role too, never a crash
                    # when it is not one (Codex on #912)
                    o = e.get(key)
                    if isinstance(o, str) and o not in NEW_ROLES and o != "@default" and \
                            g["roles"].get(o, {}).get("kind") not in ("villager", "alias", "other"):
                        say(f"node {nid}: {do}'s {key} {o!r} is not a villager role")
                effects.append((nid, e))
                continue
            if do in VILLAGER_EFFECTS:
                r = e["role"]
                if r not in g["roles"] or g["roles"][r]["kind"] != "villager":
                    say(f"node {nid}: {do} acts on {r!r}, which is not a villager role")
                elif r not in ctx.roles:
                    say(f"node {nid} ({where}): {do} acts on {r}, who may not be bound here")
                elif r in gone:
                    say(f"node {nid} ({where}): {do} acts on {r}, who is already gone")
                if do in GONE_EFFECTS:
                    gone = gone | {r}
                if do == "status" and e.get("status") not in game.statuses:
                    say(f"node {nid}: status {e.get('status')} is not in {game.name}")
                if do == "preference" and e.get("preference") not in game.preferences:
                    say(f"node {nid}: {e.get('preference')!r} is not one of {game.name}'s preferences")
                if do == "skill":
                    for s in e["skills"]:
                        if s not in game.skills:
                            say(f"node {nid}: {s!r} is not one of {game.name}'s skills")
            effects.append((nid, e))

        asked, paged, changed = seg
        changed = changed or bool(node["effects"])
        text = node_text(node, ctx, path) if node["type"] != "branch" else ""
        a2 = award2_effect(node["effects"])
        if v6 and node.get("auto_text"):
            # 25: each effect's line at its widest (the engine's lines are never longer).
            # A pay_award whose amount the text says ("(award)") has none (says_award); nor has the change the
            # text's (award2) states (says_award2).
            text = with_auto_lines(text, [widest_line(nid, k, e, award) for k, e in enumerate(node["effects"])
                                          if not (e["do"] == "pay_award" and says_award(text))
                                          and not (k == a2 and says_award2(text))])
        if node["type"] == "question":
            if nid != g["start"] and not v2:
                say(f"node {nid}: a question can only be the start node in a version 1 event (version 2 asks "
                    "anywhere)")
            if v2 and not paged and (asked or changed):
                say(f"node {nid} ({where}): " + ("an answer must show a page of its own before the next question"
                                                 if asked else "the changes before this question need a page"))
            if len(answers) >= MAX_QUESTIONS_PER_RUN:
                say(f"the history {' > '.join(path)} asks more than {MAX_QUESTIONS_PER_RUN} questions")
            if v6:
                shown = [i for i, c in enumerate(node["choices"]) if cond_holds(c.get("if"), ctx, path)]
                if len(shown) < MIN_ANSWERS:
                    say(f"node {nid} ({where}): only {len(shown)} of its answers are shown; at least {MIN_ANSWERS}")
                room = answer_room(len(shown), game.question)
            else:
                shown = node["choices"]
                room = answer_room(len(node["choices"]))
            popups.append(Popup("question", text, nodes=[nid], room=room, answers=len(shown),
                                titles=[ntitle or title]))
        elif node["type"] == "popup":
            paged = True
            if node["popup"] == "append":
                if not popups or popups[-1].layout == "question":
                    say(f"node {nid} ({where}): append with no popup open to append to")
                    popups.append(Popup("result"))
                last = popups[-1]
                sep = " " if node["join"] == "space" else "\n"
                last.text = last.text + sep + text if last.text else text
                last.nodes.append(nid)
                if ntitle:
                    last.titles.append(ntitle)
            else:
                # An answer's first page is shown in the question's own popup, keeping room for its buttons (two to
                # four).  G1: after five or more buttons it starts a fresh popup -- the island-event notice the
                # engine shows it through, whose layout is the plain popup's (story_graph.inc cg_notice_layout:
                # New Believers 14 lines, not the result's 17), with no room for buttons.
                after = popups and popups[-1].layout == "question"
                room = 0
                kind = "plain" if not popups else "result"
                if after:
                    if not v6:
                        room = popups[-1].room
                    elif popups[-1].answers <= MAX_ANSWERS_V4:
                        room = answer_room(popups[-1].answers, game.result)
                    else:
                        kind = "plain"
                # 14: a page shown in the question's own popup keeps that popup's title.
                in_question = after and (not v6 or popups[-1].answers <= MAX_ANSWERS_V4)
                titles = [title] + ([ntitle] if ntitle else []) if in_question else [ntitle or title]
                popups.append(Popup(kind, text, nodes=[nid], room=room, titles=titles,
                                    new_page=bool(node.get("new_page"))))
        title = ntitle or title
        if node["type"] != "branch" and v6:
            labels = [c["label"] for c in node["choices"] if cond_holds(c.get("if"), ctx, path)]
            # The same check again in this walk says only what it said before, which say() drops: it is made once
            # for each node, text, labels, context, award-or-none and answer of every "visited" condition it can ask.
            on_path = frozenset(path)
            check = (nid, text, tuple(labels), ctx, award is None,
                     frozenset().union(*(worst_memo.reach(t, lg["pools"]) & on_path for t in [text] + labels)))
            if check not in checked:
                checked.add(check)
                _walk_text_v6(lg, nid, text, ctx, path, award, where, say, labels, text_memo)
        elif node["type"] != "branch":
            for raw, p in placeholders(text):
                if p is None:
                    say(f"node {nid}: {raw} is not a placeholder (parentheses are only placeholders)")
                elif p.role is not None:
                    role = g["roles"].get(p.role)
                    if role is None:
                        say(f"node {nid}: {raw} names no role")
                    elif p.what == "name" and role["kind"] != "villager":
                        say(f"node {nid}: {raw}: a stranger has no name")
                    elif p.role not in ctx.roles:
                        say(f"node {nid} ({where}): {raw} is shown while {p.role} may not be bound")
                elif p.what not in MADE_PLACEHOLDERS and award is None:
                    say(f"node {nid} ({where}): {raw} is shown with no award on the way here")
        villager_fx = VILLAGER_EFFECTS_V6 + ("celebrate",) if v6 else VILLAGER_EFFECTS
        if any(e["do"] in villager_fx for e in node["effects"]) and popups and node["type"] != "question":
            popups[-1].effects = True
        if node["type"] != "branch" and popups:
            if v6:
                # (award2): the widest of the popup's nodes' own changes (each node's text states its own)
                wide2 = max([w for w in (award2_wide(x) for x in popups[-1].nodes) if w is not None] or [0])
                popups[-1].worst = worst_memo.worst(popups[-1].text, lg, game, award, ctx, path, wide2)
            else:
                popups[-1].worst = worst_case(popups[-1].text, game, award)

        if node["type"] == "question":
            for i, c in enumerate(node["choices"]):
                if v6 and not cond_holds(c.get("if"), ctx, path):
                    continue
                if c["next"] in nodes:
                    # One popup (cie-v6-binary.md 19): the answer's text starts with this choice's row.
                    asked_pop = popups[-1]
                    asked_pop.chosen = chosen_label(c["label"], lg, game, v6)
                    visit(c["next"], i if choice is None else choice, path, chance, popups, award, paid, gone,
                          effects, answers + ((nid, i),), (True, False, False), title)
            return
        kctx = ctx
        if v6 and gone:
            kctx = replace(ctx, facts=frozenset(
                f for f in ctx.facts - {f"harmable:{x}" for x in gone}
                if not (f.split(":")[0] in ROLE_FACTS and f.split(":")[1] in gone)))   # a gone villager's facts
        kids = _resolved_children(node, kctx, path)
        if not kids:
            if node["children"]:
                say(f"node {nid} ({where}): no child applies on the history {' > '.join(path)}, and no else")
            if v2 and not paged and (asked or changed or not popups):
                say(f"node {nid} ({where}): " + ("an answer must show a page of its own before the event ends"
                                                 if asked else "the event must show a page"))
            if not changed and popups and popups[-1].layout != "question":
                # The owner (2026-11-23): an outcome that changes nothing ends with "(no effect)" (story_graph.inc
                # cg_group).  A Village Solidarity tag is taken as no change here: the longest text.
                popups[-1].text = with_no_effect(popups[-1].text, escaped=v6, game=None if v6 else game.number)
                popups[-1].worst = with_no_effect(popups[-1].worst)
            n_new = len(popups)
            if n_new > max_popups:
                say(f"the history {' > '.join(path)} shows {n_new} popups; at most {max_popups}")
            found.append(History(choice, path, chance, popups, award, paid, effects, ctx, answers))
            return
        total = sum(w for _, w in kids)
        for nxt, w in kids:
            if nxt in nodes:
                visit(nxt, choice, path, chance * Fraction(w, total), popups, award, paid, gone, effects, answers,
                      (asked, paged, changed), title)

    if g["start"] not in nodes:
        return found
    if not v6:
        visit(g["start"], None, (), Fraction(1), [], None, False, frozenset(), [])
        return found
    # Version 6: each alias is drawn at the start among its bound members, equally.
    aliases = [(a, [m for m in r["of"] if m in ctx0.roles]) for a, r in g["roles"].items()
               if r["kind"] == "alias"]
    aliases = [(a, ms) for a, ms in aliases if ms]
    combos = list(product(*[ms for _a, ms in aliases])) if aliases else [()]
    for combo in combos:
        drawn = dict((a, m) for (a, _ms), m in zip(aliases, combo))
        drawn.update(others_drawn(g["roles"], drawn, ctx0.roles))
        ctx = replace(ctx0, aliases=frozenset(drawn.items()))
        visit(g["start"], None, (), Fraction(1, len(combos)), [], None, False, frozenset(), [])
    return found


def others_drawn(roles: dict, drawn: dict[str, str], bound: Iterable[str]) -> dict[str, str]:
    """G2: each other role -> its alias's member the alias did not draw (bound only)."""
    bound = set(bound)
    out = {}
    for o, v in roles.items():
        if v["kind"] == "other" and v["of"] in drawn:
            rest = [m for m in members_of(roles, o) if m != drawn[v["of"]] and m in bound]
            if rest:
                out[o] = rest[0]
    return out


def _visited_args(c: Any, out: set) -> None:
    """The nodes a condition's "visited" leaves name (cond_holds: the only answers it takes from the path)."""
    if not isinstance(c, dict):
        return
    for op, arg in c.items():
        if op == "visited":
            out.add(arg)
        elif op == "not":
            _visited_args(arg, out)
        elif op in ("all", "any"):
            for x in arg:
                _visited_args(x, out)


def _text_pools(text: str, out: set) -> None:
    """The pools worst_v6 can read for `text`: its {POOL} / {POOL.k} tokens, its {@word}s ("@word") and those of
    its {#...} count options."""
    for kind, raw in text_tokens(text):
        if kind != "brace":
            continue
        tok = parse_brace(raw[1:-1])
        if tok[0] == "count":
            for o in tok[2]:
                _text_pools(o, out)
        elif tok[0] == "word":
            out.add("@" + tok[1])
        elif tok[0] == "pool":
            out.add(tok[1])


class _WorstMemo:
    """worst_v6 of a walk's popup texts -- and of every pool item and count option inside them -- each worked out
    once (walk's `memo`, shared by one graph's walks, whose lowered graphs are the same).

    worst_v6(text, lg, game, award, holds, depth, award2=...) is a pure function of its arguments and of the answers
    `holds` gives, and it asks `holds` only about the items of the pools it reads: the text's own, and theirs in
    turn (_text_pools; sentence_case leaves the tokens as they are).  Here holds(c) is cond_holds(c, ctx, path), whose
    answer depends on the context and, through "visited" alone, on which of the nodes it names are on the path.  So
    for one text the context, the path's nodes among those its pools' items name ("visited" ones: reach), the award
    and award2 decide every answer, and with the depth they decide the result: the key it is kept under.  (The game is
    the context's; reach may take in more nodes than are ever asked about, which only keeps more results apart.)"""

    def __init__(self) -> None:
        self.contexts: dict[Context, int] = {}
        self.kept: dict[tuple, str] = {}
        self.reaches: dict[str, frozenset] = {}

    def reach(self, text: str, pools: dict) -> frozenset:
        """The nodes any "visited" condition of an item of a pool `text` can read names (pools of items, too)."""
        hit = self.reaches.get(text)
        if hit is not None:
            return hit
        names: set = set()
        _text_pools(text, names)
        todo, done, nodes = list(names), set(), set()
        while todo:
            name = todo.pop()
            if name in done or name not in pools:
                continue
            done.add(name)
            for it in pools[name]["items"]:
                _visited_args(it.get("if"), nodes)
                more: set = set()
                _text_pools(it["text"], more)
                todo.extend(more - done)
        hit = self.reaches[text] = frozenset(nodes)
        return hit

    def worst(self, text: str, lg: dict, game: Game, award: tuple | None, ctx: Context, path: tuple,
              award2: int) -> str:
        """worst_v6(text, lg, game, award, lambda c: cond_holds(c, ctx, path), award2=award2)."""
        key = (self.contexts.setdefault(ctx, len(self.contexts)), game.number, repr(award), award2)
        kept, pools = self.kept, lg.get("pools", {})
        on_path = frozenset(path)

        def holds(c: Any) -> bool:
            return cond_holds(c, ctx, path)

        def sub(t: str, d: int) -> str:
            k = (key, t, d, self.reach(t, pools) & on_path)
            out = kept.get(k)
            if out is None:
                out = kept[k] = worst_v6(t, lg, game, award, holds, d, award2=award2, _sub=sub)
            return out

        return sub(text, 0)


def _walk_text_v6(lg: dict, nid: str, text: str, ctx: Context, path: tuple, award, where: str, say,
                  labels: list[str], memo: dict | None = None) -> None:
    """A version 6 node's text (and its shown labels) on one history: every placeholder's role bound, every pool
    used with an item that can be drawn here, the award on the way.  `memo` (walk's): each text's placeholders
    and pool tokens, read once (pure functions of the text and the graph's roles)."""
    roles = lg["roles"]
    texts = [text] + labels
    done: set[str] = set()
    memo = {} if memo is None else memo
    k = 0
    while k < len(texts):
        t = texts[k]
        k += 1
        parsed = memo.get(t)
        if parsed is None:
            parsed = memo[t] = (placeholders_v6(t, roles), pool_refs(t))
        phs, refs = parsed
        for raw, p in phs:
            if p is None:
                say(f"node {nid}: {raw} is not a placeholder (write \\( \\) for a parenthesis)")
            elif p.role is not None:
                role = roles.get(p.role)
                if role is None:
                    say(f"node {nid}: {raw} names no role")
                elif p.what == "name" and role["kind"] == "stranger" and not role.get("named"):
                    say(f"node {nid}: {raw}: a stranger has no name")
                elif p.role not in ctx.roles:
                    say(f"node {nid} ({where}): {raw} is shown while {p.role} may not be bound")
            elif p.what == "award2":
                if award2_effect(lg["nodes"][nid]["effects"]) is None:
                    say(f"node {nid}: {raw} is shown, but the node has no food or tech change of its own")
            elif p.what not in MADE_PLACEHOLDERS and award is None:
                say(f"node {nid} ({where}): {raw} is shown with no award on the way here")
        for name, _inst in refs:
            pool = lg["pools"].get(name)
            if pool is None or name in done:
                continue
            done.add(name)
            items = [it for it in pool["items"] if cond_holds(it["if"], ctx, path)]
            if not items:
                say(f"node {nid} ({where}): " + (f"no word {name[1:]} for this game" if name.startswith("@")
                                                 else f"pool {name} has no item that can be drawn here"))
            texts.extend(it["text"] for it in items)


# ---- Validation ----------------------------------------------------------------------------------------------------


def _edges(node: dict) -> list[str]:
    out = [c["next"] for c in node["children"]] + [c["else"] for c in node["children"] if c["else"]]
    out += [c["next"] for c in node["choices"]]
    if node["else"]:
        out.append(node["else"])
    return out


def _cond_refs(c: Any, out: list[tuple[str, str]]) -> None:
    if c is None:
        return
    (op, arg), = c.items()
    if op in ("visited", "role", "patch", "harmable"):
        out.append((op, arg))
    elif op in ROLE_FACTS:
        out.append(("fact_role", fact_role(op, arg)))
        if op == "skill_at_least":
            out.append(("skill", arg["skill"]))
    elif op == "drew":
        out.append(("drew", arg))
    elif op == "not":
        _cond_refs(arg, out)
    elif op in ("all", "any"):
        for x in arg:
            _cond_refs(x, out)


def _check_refs(g: dict, where: str, refs: list[tuple[str, str]], problems: list[str]) -> None:
    for op, ref in refs:
        if op == "visited" and ref not in g["nodes"]:
            problems.append(f"{where}: visited {ref!r} names no node")
        if op in ("role", "harmable") and ref not in g["roles"]:
            problems.append(f"{where}: {op} {ref!r} names no role")
        if op == "patch" and ref not in g["patches"]:
            problems.append(f"{where}: patch {ref!r} is not in patches")
        if op == "fact_role" and g["roles"].get(ref, {}).get("kind") not in ("villager", "alias", "other"):
            problems.append(f"{where}: {ref!r} names no villager role")
        if op == "skill" and not any(ref in GAMES[gn].skills for gn in g["games"]):
            problems.append(f"{where}: {ref!r} is not a skill of the event's games")
        if op == "drew":
            pool = g.get("pools", {}).get(ref["pool"])
            if pool is None:
                problems.append(f"{where}: drew names no list ({ref['pool']})")
            elif sum(1 for it in pool["items"] if it["text"] == ref["item"]) != 1:
                problems.append(f"{where}: drew: {ref['item']!r} is not exactly one item of {ref['pool']}")
            elif "|" in ref["item"]:
                problems.append(f"{where}: drew: an item holding an inline pick cannot be named")


def _check_text_v6(where: str, text: str, problems: list[str], g: dict, label: bool = False,
                   uses: dict | None = None) -> None:
    """Version 6 text: the character set, every placeholder, escape and brace token (cie-v6-binary.md 5).  `uses`
    collects each pool's highest instance."""
    if len(text.encode("ascii", "replace")) > text_cap():
        problems.append(f"{where}: text is longer than {text_cap()} characters" + _without_scrolling())
    bad: set[str] = set()
    for kind, raw in text_tokens(text):
        if kind == "lit":
            bad |= {c for c in raw if not text_char_ok(c, VERSION_V6) or c in "(){}\\|@"}
        elif kind == "esc":
            if raw not in ("\\(", "\\)"):
                problems.append(f"{where}: {raw} is not \\( or \\)")
        elif kind == "ph":
            ph = parse_placeholder_v6(raw[1:-1], g["roles"])
            if ph is None:
                problems.append(f"{where}: {raw} is not a placeholder (write \\( \\) for a parenthesis)")
            elif ph.hint and not label:
                problems.append(f"{where}: {raw}: a pronoun hint is only for button labels")
        else:
            tok = parse_brace(raw[1:-1])
            if tok[0] == "bad":
                problems.append(f"{where}: {raw}: {tok[1]}")
            elif tok[0] == "word":
                if tok[1] not in g.get("words", {}) and tok[1] not in TRIBE_WORDS:
                    problems.append(f"{where}: {raw} names no game word")
            elif tok[0] == "count" and (label or where.startswith("title")):
                problems.append(f"{where}: a count token ({raw}) stands only in body text, not a label or title")
            elif tok[0] == "count":
                pass                                  # 33: kept as written; the engine shows the count's option
            elif label:
                problems.append(f"{where}: a label shows game words only, not {raw}")
            elif tok[0] == "pool":
                if tok[1] not in g.get("pools", {}):
                    problems.append(f"{where}: {raw}: unknown list {tok[1]} (names no pool)")
                elif uses is not None:
                    uses[tok[1]] = max(uses.get(tok[1], 0), tok[2])
            else:
                for w, alt in tok[1]:
                    if not _int_in(w, 1, MAX_WEIGHT) or not alt.strip():
                        problems.append(f"{where}: {raw}: each choice is text, weight 1..{MAX_WEIGHT}")
                        break
                for alt_kind, alt_raw in text_tokens("".join(a for _w, a in tok[1])):
                    if alt_kind == "lit":
                        bad |= {c for c in alt_raw if not text_char_ok(c, VERSION_V6) or c in "(){}\\|@\n"}
                    elif alt_kind == "ph" and parse_placeholder_v6(alt_raw[1:-1], g["roles"]) is None:
                        problems.append(f"{where}: {alt_raw} is not a placeholder")
                    elif alt_kind == "brace":
                        inner = parse_brace(alt_raw[1:-1])
                        if inner[0] != "word" or (inner[1] not in g.get("words", {}) and inner[1] not in TRIBE_WORDS):
                            problems.append(f"{where}: {raw}: inside a pick only a game word may stand ({alt_raw}); "
                                            "use a named list")
    if bad:
        problems.append(f"{where}: characters the game cannot show: {' '.join(repr(c) for c in sorted(bad))} "
                        "(letters, digits, space and . , ! ? : - ' \" ; / & % only; markup ( ) { } | @ \\ only "
                        "as placeholders, pools, game words and \\( \\))")


def _pool_depth(g: dict, name: str, stack: tuple = ()) -> int:
    """How deep pool `name` nests (1 = its items hold no pool); MAX_POOL_DEPTH + 1 on a loop."""
    if name in stack or len(stack) > MAX_POOL_DEPTH:
        return MAX_POOL_DEPTH + 1
    deepest = 0
    for it in g["pools"][name]["items"]:
        for kind, raw in text_tokens(it["text"]):
            if kind == "brace":
                tok = parse_brace(raw[1:-1])
                if tok[0] == "pool" and tok[1] in g["pools"]:
                    deepest = max(deepest, _pool_depth(g, tok[1], stack + (name,)))
    return 1 + deepest


def _validate_v6(g: dict, problems: list[str]) -> None:
    """Version 6's own checks: pools, game words, roles' requirements and safety, the new effects' words."""
    uses: dict[str, int] = {}
    titles = [("the title", g.get("title") or "")] + \
        [("a title variant", v.get("title") or "") for v in g.get("title_variants") or [] if isinstance(v, dict)] + \
        [(f"node {nid} title", n.get("title") or "") for nid, n in g["nodes"].items()]
    for where, text in titles:
        if "{#" in text:
            problems.append(f"{where}: a count token stands only in body text, not a title")
        if any(p and p.what in MADE_PLACEHOLDERS for _r, p in placeholders_v6(text, g["roles"])):
            problems.append(f"{where}: (made1), (made2) and (renamed) stand only in body text, not a title")
    for nid, n in g["nodes"].items():
        if n["type"] != "branch":
            _check_text_v6(f"node {nid}", n["text"], [], g, uses=uses)
            for v in n["variants"]:
                _check_text_v6(f"node {nid}", v["text"], [], g, uses=uses)
    for name, p in g["pools"].items():
        refs: list[tuple[str, str]] = []
        for i, it in enumerate(p["items"]):
            _check_text_v6(f"pool {name} item {i + 1}", it["text"], problems, g, uses=uses)
            if not it["text"].strip():
                problems.append(f"pool {name} item {i + 1}: an item has text")
            _cond_refs(it["if"], refs)
        _check_refs(g, f"pool {name}", refs, problems)
        if _pool_depth(g, name) > MAX_POOL_DEPTH:
            problems.append(f"pool {name}: its items nest pools more than {MAX_POOL_DEPTH} deep, or name "
                            "themselves")
    for name, p in g["pools"].items():
        for other in p.get("distinct_from", []):
            if other not in g["pools"] and other != name:
                problems.append(f"pool {name}: distinct_from names no pool ({other})")
    for name, k in uses.items():
        p = g["pools"].get(name)
        if p is not None and p["distinct"] and k > len(p["items"]):
            problems.append(f"pool {name}: {k} different items are used; it has {len(p['items'])}")
    for word, per in g["words"].items():
        for gn, text in per.items():
            _check_text_v6(f"word {word}", text, problems, g)
            for kind, raw in text_tokens(text):
                if kind == "brace":
                    problems.append(f"word {word}: a game word holds no pools or words")
    refs = []
    _cond_refs(g["requirement"].get("if"), refs)
    _check_refs(g, "requirement", refs, problems)
    for i, tv in enumerate(g.get("title_variants", [])):
        refs = []
        _cond_refs(tv["if"], refs)
        _check_refs(g, f"title variant {i + 1}", refs, problems)
    lg = lower(g)
    if len(lg["pools"]) > MAX_POOLS or sum(len(p["items"]) for p in lg["pools"].values()) > MAX_ITEMS:
        problems.append(f"at most {MAX_POOLS} pools and {MAX_ITEMS} items (game words and inline picks included)")
    harm = harm_capable(g)
    collection = "collection" in g
    for rid, r in g["roles"].items():
        if r["kind"] != "villager":
            continue
        # The owner's protection model (2026-11-14; cie-v6-binary.md 7): "allow" on a harmed role is the author's
        # choice, in a collection event too (collection_check --allow-report lists each for the owner).  A special
        # role (it MUST be that villager) that can be harmed needs it, or its own villager is kept out.
        if rid in harm and r["special"] and r["protected"] != "allow":
            problems.append(f"role {rid}: a {r['special']} role that can be harmed needs protected allow (with "
                            f"{r['protected']} its own villager is kept out)")
        _ = collection
        if r["skill"] and not any(s in GAMES[gn].skills for s in r["skill"]["names"] for gn in g["games"]):
            problems.append(f"role {rid}: none of its skills is in the event's games")
    all_skills = {s for gm in GAMES.values() for s in gm.skills}
    # 47: the grave count is New Believers' own (the game's routine 0x464E90): an event asking for it is VV5 only
    leaves: list = []
    for c in list(_all_conds(g)) + [g["requirement"].get("if")]:
        _cond_leaves(c, leaves)
    if any(op == "min_graves" for op, _a in leaves) and set(g["games"]) - set(GRAVES_GAMES):
        problems.append("min_graves is New Believers' own (the game's grave count): the event's games are [5]")
    for nid, n in g["nodes"].items():
        for i, e in enumerate(n["effects"]):
            where = f"node {nid} effect {i + 1}"
            if e["do"] == "action" and isinstance(e["action"], str) and e["action"] in ENCAMPMENT_ACTIONS \
                    and set(g["games"]) - {5}:
                problems.append(f"{where}: {action_label(e['action'])!r} (at the encampment) is New Believers' own: "
                                "the event's games are [5]")
            if (e.get("target") or {}).get("heathens") is not None and set(g["games"]) - {5}:
                problems.append(f"{where}: a Heathens group is New Believers' own: the event's games are [5]")
            if e["do"] == "celebrate" and e.get("who", "all") not in ("all",) + tuple(NEW_ROLES) and \
                    g["roles"].get(e["who"], {}).get("kind") not in ("villager", "alias", "other"):
                problems.append(f"{where}: celebrate's who is all or a villager role")
            if (e.get("target") or {}).get("skill") is not None and e["target"]["skill"] not in all_skills:
                problems.append(f"{where}: target skill {e['target']['skill']!r} is not a skill in any game")
            if e["do"] == "group" and e["who"] != "all" and \
                    g["roles"].get(e["who"], {}).get("kind") not in ("villager", "alias", "other"):
                problems.append(f"{where}: group's who is all or a villager role")
            if e["do"] == "action" and isinstance(e["action"], str) and e["action"] not in ENCAMPMENT_ACTIONS and \
                    not any(e["action"] in actions(gn) for gn in g["games"]):
                problems.append(f"{where}: {e['action']!r} is not an action of the event's games")
            if e["do"] == "skill" and not e.get("best"):
                for s in e["skills"]:
                    if s not in all_skills:
                        problems.append(f"{where}: {s!r} is not a skill in any game")
            if e["do"] == "appearance":
                for part, rows in (("head", HEAD_ROWS), ("body", BODY_ROWS)):
                    v = e.get(part)
                    if isinstance(v, int) and any(v >= rows[gn] for gn in g["games"]):
                        problems.append(f"{where}: {part} {v} is not a row in every game of the event (0.."
                                        f"{min(rows[gn] for gn in g['games']) - 1})")
            if e["do"] in ("baby_lost", "birth_then_die", "deliver_early"):
                role = g["roles"].get(e["role"], {})
                if role.get("kind") != "villager" or role.get("special") != "nursing_parent":
                    problems.append(f"{where}: {e['do']} acts on a role with special nursing_parent")


def _check_text(where: str, text: str, problems: list[str], version: int = 1, g: dict | None = None,
                label: bool = False) -> None:
    if version >= VERSION_V6 and g is not None:
        _check_text_v6(where, text, problems, g, label)
        return
    if len(text.encode("ascii", "replace")) > text_cap():
        problems.append(f"{where}: text is longer than {text_cap()} characters" + _without_scrolling())
    for raw, p in placeholders(text):
        if p is None:
            problems.append(f"{where}: {raw} is not a placeholder (parentheses are only placeholders)")
    bare = PLACEHOLDER_RE.sub("", text)
    bad = sorted({c for c in bare if not text_char_ok(c, version)})
    if bad:
        problems.append(f"{where}: characters the game cannot show: {' '.join(repr(c) for c in bad)} (letters, "
                        "digits, space and . , ! ? : - ' only" + (', and "' if version >= 2 else '') + ")")


ONE_POPUP_JOIN = "\n\n"        # what joins two parts of one popup's text that were once popups of their own
ONE_POPUP_TEXT_MAX_12 = 8000  # one popup's bytes in A New Home and The Lost Children (their dialog holds 9,999;
                              # story_graph.inc CG_TEXT_MAX_12); the later games' popups hold POPUP_TEXT_MAX


def chosen_label(label: str, lg: dict, game: Game, v6: bool) -> str:
    """A choice's label as its row shows it at its widest (section 15: the names, or the pronouns when the names do
    not fit the screen) -- what one popup puts first in the answer's text."""
    if not v6:
        return worst_case(label, game, None)
    shown = worst_v6(label, lg, game, None, label=True)
    return shown if label_fits(game.number, shown) else worst_v6(label, lg, game, None, pronoun_names=True,
                                                                  label=True)


def one_popup(popups: list[Popup]) -> list[Popup]:
    """The popups of one history as ONE popup per island event shows them (the owner, 2026-11-14; scrolling only,
    native/shared/one_popup.h, story_graph.inc cg_group): the text from the start (or from an answer) up to and
    including the next question, or the ending, is one text -- what were popups of their own joined by a blank line
    (ONE_POPUP_JOIN), the question's words last, its choices after them.  Each is shown in the event's one popup,
    replacing the one before.  An answer's text starts with the choice picked, as its row shows it, a blank line
    after it (story_graph.inc cg_op_lead; "Honesty\n\n..."): in `worst`, which the bytes are checked on."""
    out: list[Popup] = []
    for pop in popups:
        if out and out[-1].layout != "question" and not pop.new_page:
            last = out[-1]
            last.text = last.text + ONE_POPUP_JOIN + pop.text if last.text else pop.text
            last.worst = last.worst + ONE_POPUP_JOIN + pop.worst if last.worst else pop.worst
            last.effects = last.effects or pop.effects
            last.nodes = last.nodes + pop.nodes
            last.titles = last.titles + [t for t in pop.titles if t not in last.titles]
            if pop.layout == "question":
                last.layout = "question"
                last.room = pop.room
                last.answers = pop.answers
                last.chosen = pop.chosen
            continue
        worst = pop.worst
        if out and out[-1].chosen:
            worst = out[-1].chosen + ONE_POPUP_JOIN + worst if worst else out[-1].chosen
        out.append(Popup(pop.layout, pop.text, worst, pop.effects, list(pop.nodes), pop.room, pop.answers,
                         list(pop.titles), pop.chosen, pop.new_page))
    return out


def fit_problems(g: dict, paths: list[History], scrolling: bool) -> list[str]:
    """The popups of `paths` (one context's) against the game's popups.  With scrolling each island event is ONE
    popup (one_popup): only the bytes the game's popup holds count, for each text it shows."""
    problems: list[str] = []
    done: set[tuple] = set()
    for p in paths:
        game = GAMES[p.ctx.game]
        total = sum(len(pop.worst.encode("ascii", "replace")) + 1
                    for pop in (one_popup(p.popups) if scrolling else p.popups))
        if total > DISPLAY_BYTES:
            nodes = "+".join(n for pop in p.popups for n in pop.nodes)
            why = (f"{game.name}: the popups of one run ({nodes[:120]}) hold {total:,} bytes with the longest names; "
                   f"the game keeps at most {DISPLAY_BYTES:,} for one event")
            if why not in problems:
                problems.append(why)
        for pop in (one_popup(p.popups) if scrolling else p.popups):
            key = (game.number, pop.layout, pop.worst, pop.effects, pop.room, tuple(pop.titles))
            if key in done:
                continue
            done.add(key)
            layout = getattr(game, pop.layout)
            nodes = "+".join(pop.nodes)
            cap = LONG_TEXT_MAX if scrolling else POPUP_TEXT_MAX
            if len(pop.worst.encode("ascii", "replace")) > cap:
                problems.append(f"{game.name}: the popup of {nodes} is longer than {cap} bytes "
                                "with the longest names" + ("" if scrolling else _without_scrolling()))
                continue
            if scrolling:
                continue
            pages, why = paginate(layout, widest_title(g, pop.titles, layout, game), pop.worst,
                                  (REFUSAL_LINES if pop.effects else 0) + pop.room)
            if why:
                problems.append(f"{game.name}: the popup of {nodes} runs off the screen without scrolling: {why}")
            elif len(pages) > MAX_PAGES:
                problems.append(f"{game.name}: the popup of {nodes} takes {len(pages)} pages; at most {MAX_PAGES}")
    return problems


def title_problems(g: dict, title: str, what: str) -> list[str]:
    """A title's problems (the event's, or a node's popup title, cie-v6-binary.md 5 and 14) in every game of `g`."""
    v6 = g["version"] >= VERSION_V6
    out: list[str] = []
    if not v6:
        if len(title) > TITLE_BYTES:
            out.append(f"{what} is longer than {TITLE_BYTES} characters")
        if PLACEHOLDER_RE.search(title):
            out.append(f"{what} has no placeholders")
        if not all(text_char_ok(c) and c != "\n" for c in title):
            out.append(f"{what} has characters the game cannot show")
        for gn in g["games"]:
            if len(title) > GAMES[gn].title_width:
                out.append(f"{GAMES[gn].name}: {what} is longer than its {GAMES[gn].title_width} characters")
        return out
    # Version 6 (sections 5, 14, 17): placeholders allowed; the rest as before.
    bad = False
    for kind, raw in text_tokens(title):
        if kind == "lit":
            bad = bad or not all((text_char_ok(c) or c == "\"") and c not in "\n(){}\\|@" for c in raw)
        elif kind != "ph":
            out.append(f"{what} holds placeholders only, not {raw}")
        else:
            p = parse_placeholder_v6(raw[1:-1], g["roles"])
            if p is None or p.role is None:
                out.append(f"{what}: {raw} is not a placeholder a title can show")
            elif any(g["roles"].get(m, {}).get("optional") for m in [p.role] + members_of(g["roles"], p.role)):
                out.append(f"{what}: {raw} names {p.role}, who may not be bound")
            elif p.what == "name" and g["roles"][p.role]["kind"] == "stranger" and not g["roles"][p.role].get("named"):
                out.append(f"{what}: {raw}: a stranger has no name")
    if bad:
        out.append(f"{what} has characters the game cannot show")
    raw_cap = LONG_LINE_BYTES if scroll_caps() else LABEL_BYTES_V6
    if len(title) > raw_cap:
        out.append(f"{what} is longer than {raw_cap} characters as written"   # the .cieg's raw title
                   + _without_scrolling())
    if out:
        return out
    for gn in g["games"]:
        game = GAMES[gn]
        worst = worst_v6(title_case(title), g, game, None)                # section 20
        if scroll_caps() and len(worst) <= LONG_LINE_BYTES:
            # With Scrolling Popups a long title wraps (one_popup.h; A New Home's and The Lost Children's text leads
            # with it, its rest after the picture's gap, cg_title_wrap): only its length is free -- a single word
            # wider than the title box still cannot wrap.
            if gn in TITLE_BOX_PX:
                wide, word = widest_word(worst, lambda w: title_px(gn, w))
                if wide > TITLE_BOX_PX[gn]:
                    out.append(f"{game.name}: {what} has a word ({word[:24]!r}) {wide} pixels wide with the longest "
                               f"names; its popup's title box shows {TITLE_BOX_PX[gn]}")
            continue
        if title_fits(gn, worst) or title_fits(gn, worst_v6(title_case(title), g, game, None, pronoun_names=True)):
            continue
        if scroll_caps():
            out.append(f"{what} is longer than {LONG_LINE_BYTES} characters with the longest names")
        elif len(worst) > TITLE_BYTES:
            out.append(f"{what} is longer than {TITLE_BYTES} characters" + (" with the longest names"
                                                                            if worst != title else "")
                       + _without_scrolling())
        elif gn in TITLE_BOX_PX:
            out.append(f"{game.name}: {what} is {title_px(gn, worst)} pixels wide; its popup shows "
                       f"{TITLE_BOX_PX[gn]}")
        else:
            out.append(f"{game.name}: {what} is longer than its {game.title_width} characters")
    return out


def title_fits(game: int, text: str) -> bool:
    """A version 6 title as shown fits the game (cie-v6-binary.md 5 and 17)."""
    if len(text) > TITLE_BYTES:
        return False
    return title_px(game, text) <= TITLE_BOX_PX[game] if game in TITLE_BOX_PX else len(text) <= GAMES[game].title_width


def title_worst(g: dict, title: str, game: "Game") -> str:
    """A title at its widest as the game shows it: with the longest names when that fits, else with the names as
    pronouns (section 17)."""
    if g["version"] < VERSION_V6:
        return title
    title = title_case(title)                             # section 20: a title in capitals in title case
    worst = worst_v6(title, g, game, None)
    return worst if title_fits(game.number, worst) else worst_v6(title, g, game, None, pronoun_names=True)


def title_shown(g: dict, title: str, game: int, bindings: dict, aliases: dict | None = None,
                unicode: bool = False) -> str:
    """A title as the player reads it (section 17): the real names, else -- when that does not fit -- pronouns."""
    title = title_case(title)                             # section 20
    real = expand_v6(title, g, bindings, None, None, game, unicode, aliases)
    if title_fits(game, real):
        return real
    return expand_v6(title, g, bindings, None, None, game, unicode, aliases, pronoun_names=True)


_READ_PRONOUN = {k: k.replace("/", " or ") for k in PRONOUNS_V6}     # the pair as written


def readable_title(title: str) -> str:
    """A title's readable form (section 17) for the log, Pick Island Event and the library: each name as
    "someone", each pronoun as "he or she" ..., in the case written; at most TITLE_BYTES."""
    def one(m: re.Match) -> str:
        token = m.group(1).partition("|")[0]
        word = token.rpartition(".")[2]
        out = _READ_PRONOUN.get(word.lower(), "someone")
        upper = sum(c.isalpha() for c in token) >= 2 and not any(c.islower() for c in token)
        if upper:
            return out.upper()
        return out[0].upper() + out[1:] if word[:1].isupper() else out
    return PLACEHOLDER_RE.sub(one, title_case(title))[:TITLE_BYTES]   # 20: a title in capitals in title case


def widest_title(g: dict, titles: Iterable[str], layout: "Layout", game: "Game") -> str:
    """Of the titles in force on a popup ("" = the event's own), the one whose worst case wraps into the most
    lines at the layout's width (the first on a tie): the popup is paged with it (cie-v6-binary.md 14)."""
    best, most = g["title"], -1
    own = [g["title"]] + [tv["title"] for tv in g.get("title_variants", []) or []]   # 18: any of them may show
    for t in [x for t in titles or [""] for x in ([t] if t else own)]:
        t = title_worst(g, t, game)     # 17: at its widest as shown
        n = len(wrap(t, layout.width))
        if n > most:
            best, most = t, n
    return best


def widest_word(text: str, px) -> tuple[int, str]:
    """The widest of `text`'s words (parted by spaces and line breaks) by `px(word)`, and that word."""
    best, word = 0, ""
    for w in text.replace("\n", " ").split(" "):
        if w:
            n = px(w)
            if n > best:
                best, word = n, w
    return best, word


def _without_scrolling() -> str:
    """What a too-long text's problem adds without Scrolling Popups (the long caps need it)."""
    return "" if scroll_caps() else " (with the Scrolling Popups patch on, texts can be practically unlimited)"


def validate(data: Any, scrolling: bool = False, shared_pools: Any = None) -> tuple[dict, list[str]]:
    """(the normalized graph, every problem).  No problems = the graph may be compiled and played.  With
    `scrolling` (Scrolling Popups installed) the long caps apply (LONG_TEXT_MAX, LONG_LINE_BYTES)."""
    token = _SCROLL_CAPS.set(bool(scrolling))
    try:
        return _validate(data, scrolling, shared_pools)
    except (TypeError, AttributeError, KeyError, ValueError):
        # A later check met a value the normalizer already reported as wrong (a missing or non-number amount, a
        # target that is not {...}): those problems are the answer, never a crash (Codex on #912).  Nothing
        # reported: a real fault, raised.
        g, problems = normalize(data, shared_pools)
        if problems:
            return g, problems
        raise
    finally:
        _SCROLL_CAPS.reset(token)


VALIDATE_WORKERS = 8            # validate_all's most worker processes
_WORKER_ARGS: tuple = (False, None)


def _validate_worker_init(scrolling: bool, shared_pools: Any) -> None:
    global _WORKER_ARGS
    _WORKER_ARGS = (scrolling, shared_pools)


def _validate_worker(data: Any) -> tuple[dict, list[str]]:
    return validate(data, *_WORKER_ARGS)


def validate_all(graphs: list, scrolling: bool = False, shared_pools: Any = None,
                 workers: int | None = None) -> list[tuple[dict, list[str]]]:
    """[validate(g, scrolling, shared_pools) for g in graphs], in order -- with many graphs, in worker processes
    (validate is a pure function of its arguments and changes none of them, so each result is the one it would be
    here).  A big collection's build (scripts/build_event_collection_features.py) validates thousands of events, one
    of them alone some 20 seconds.  `workers`: at most this many processes (default VALIDATE_WORKERS, never more than
    the CPUs); 1: here, one after another."""
    import os
    n = min(len(graphs), workers or VALIDATE_WORKERS, os.cpu_count() or 1)
    if n <= 1 or len(graphs) < 2 * n:
        return [validate(g, scrolling, shared_pools) for g in graphs]
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(n, initializer=_validate_worker_init, initargs=(scrolling, shared_pools)) as pool:
        return list(pool.map(_validate_worker, graphs, chunksize=1))


def _validate(data: Any, scrolling: bool, shared_pools: Any) -> tuple[dict, list[str]]:
    g, problems = normalize(data, shared_pools)
    if problems and not g.get("nodes"):
        return g, problems
    v6 = g["version"] >= VERSION_V6
    nodes = g["nodes"]
    if g["start"] not in nodes:
        problems.append(f"start {g['start']!r} names no node")
    for nid, n in nodes.items():
        for t in _edges(n):
            if t not in nodes:
                problems.append(f"node {nid}: {t!r} names no node")
        refs: list[tuple[str, str]] = []
        for v in n["variants"]:
            _cond_refs(v["if"], refs)
            if "drew" in _cond_ops(v["if"]):
                problems.append(f"node {nid}: a variant's if cannot use drew (use a child's or a list item's)")
        for c in n["children"]:
            _cond_refs(c["if"], refs)
        for c in n["choices"] if v6 else ():
            _cond_refs(c.get("if"), refs)
        _check_refs(g, f"node {nid}", refs, problems)
        if n["type"] != "branch":
            _check_text(f"node {nid}", n["text"], problems, g["version"], g)
            for i, v in enumerate(n["variants"]):
                _check_text(f"node {nid} variant {i + 1}", v["text"], problems, g["version"], g)
        # 25a: a restore shares in its villager's loss made earlier on its OWN node (the engine keeps nothing longer),
        # with no other health_change that may reach that villager in between: a group's (it may include them -- the
        # engine then keeps the group's loss, cg_effect_on) or another one of theirs (the engine keeps the latest)
        losses: set = set()
        for e in n.get("effects") or ():
            if e.get("do") != "health_change":
                continue
            r = effect_role(e)
            if e.get("target") is not None or r is None or r in NEW_ROLES:
                losses.clear()                 # a group's change: any villager's loss before it no longer counts
                continue
            if e.get("restore"):
                if r not in losses:
                    problems.append(f"node {nid}: a health_change \"restore\" needs a health loss of {r} right before "
                                    "it on the same node (no group health_change between them)")
                losses.discard(r)
            elif e.get("min", 0) < 0:
                losses.add(r)
            else:
                losses.discard(r)              # a gain: the engine keeps no loss for them
    if v6:
        _validate_v6(g, problems)
    if problems:
        return g, problems

    # No cycle (a DAG): depth first, grey = on the stack.
    colour: dict[str, int] = {}

    def dfs(nid: str, stack: list[str]) -> None:
        colour[nid] = 1
        for t in _edges(nodes[nid]):
            if colour.get(t) == 1:
                cyc = stack[stack.index(t):] + [nid, t] if t in stack else [nid, t]
                problems.append(f"a cycle: {' > '.join(cyc)}")
            elif t not in colour:
                dfs(t, stack + [nid])
        colour[nid] = 2

    dfs(g["start"], [])
    for nid in nodes:
        if nid not in colour:
            problems.append(f"node {nid} is never reached from start")
    if problems:
        return g, problems

    # The title and the labels, in every game.
    lg_labels = lower(g) if v6 else None
    problems.extend(title_problems(g, g["title"], "the title"))
    for i, tv in enumerate(g.get("title_variants", [])):
        problems.extend(title_problems(g, tv["title"], f"title variant {i + 1}"))
    for nid, n in nodes.items():
        if n.get("title"):
            problems.extend(title_problems(g, n["title"], f"node {nid}: its popup title"))
    for gn in g["games"]:
        game = GAMES[gn]
        for nid, n in nodes.items():
            for c in n["choices"]:
                if v6:
                    label = worst_v6(c["label"], lg_labels, game, None, label=True)
                    if scroll_caps():
                        # A choice's row grows to as many lines as its label needs (one_popup.h): only the sanity
                        # cap counts, never the screen's width.
                        if len(label) > LONG_LINE_BYTES:
                            problems.append(f"{game.name}: the label {c['label']!r} is {len(label)} characters "
                                            f"with the longest names; at most {LONG_LINE_BYTES}")
                            continue
                        # Only its length is free: a single word wider than the screen cannot wrap.
                        wide, word = widest_word(label, lambda w: label_px(gn, w))
                        if wide > label_max_px(gn):
                            problems.append(f"{game.name}: the label {c['label']!r} has a word ({word[:24]!r}) that "
                                            f"runs off the screen with the longest names ({wide} of "
                                            f"{label_max_px(gn)} pixels)")
                        continue
                    if not label_fits(gn, label):
                        # Section 15: the engine shows the names as pronouns when they do not fit.
                        fallback = worst_v6(c["label"], lg_labels, game, None, pronoun_names=True, label=True)
                        if label_fits(gn, fallback):
                            continue
                    if len(label) > LABEL_BYTES_V6:
                        problems.append(f"{game.name}: the label {c['label']!r} is {len(label)} characters with "
                                        f"the longest names; at most {LABEL_BYTES_V6}" + _without_scrolling())
                    elif label_px(gn, label) > label_max_px(gn):
                        problems.append(f"{game.name}: the label {c['label']!r} runs off the screen with the "
                                        f"longest names ({label_px(gn, label)} of {label_max_px(gn)} pixels)")
                    continue
                label = worst_case(c["label"], game, None)
                if len(label) > min(game.label_width, BUTTON_BYTES):
                    problems.append(f"{game.name}: the label {c['label']!r} is {len(label)} characters with the "
                                    f"longest names; at most {min(game.label_width, BUTTON_BYTES)}")
                elif label_px(gn, label) > label_max_px(gn):
                    problems.append(f"{game.name}: the label {c['label']!r} runs off the screen with the longest "
                                    f"names ({label_px(gn, label)} of {label_max_px(gn)} pixels)")
    for nid, n in nodes.items():
        for c in n["choices"]:
            _check_text(f"node {nid} label", c["label"], problems, g["version"], g, label=True)
            if "\n" in c["label"]:
                problems.append(f"node {nid}: a label is one line")
            phs = placeholders_v6(c["label"], g["roles"]) if v6 else placeholders(c["label"])
            for raw, p in phs:
                if p is None or p.what in ("award", "award_unit", "award2") or p.what in MADE_PLACEHOLDERS or \
                        (p.role and p.role not in g["roles"]):
                    problems.append(f"node {nid}: the label's {raw} is not a placeholder a label can show")
                elif g["roles"][p.role].get("optional"):
                    problems.append(f"node {nid}: the label's {raw} names {p.role}, who may not be bound")

    # 45: a Heathens-only role never takes what never happens to a Heathen (it could never be cast: the engine's
    # loader refuses it too, story_graph.inc cg_heathen_never_effect).
    only = {rid for rid, r in g["roles"].items() if r.get("heathens") == "only"}

    def maybe_heathen(rid, seen=frozenset()) -> bool:
        """Whether role `rid` may stand for a Heathen: a villager's own "heathens", an alias's any member (an alias
        of an alias too, Codex on #912), an "other" role as the alias it follows (one of that alias's members)."""
        r = g["roles"].get(rid)
        if r is None or rid in seen:
            return False
        if r["kind"] == "alias":
            return any(maybe_heathen(m, seen | {rid}) for m in r["of"])
        if r["kind"] == "other":
            return maybe_heathen(r["of"], seen | {rid})
        # "heathens": allowed / only / kin, "heathen_ok": true (33c: an Isolan's role, cast among the Heathens), or
        # "believers_only": false (any faith: the engine casts a Heathen there too, story_graph.inc cg_eligible)
        return r["kind"] == "villager" and (r.get("heathens", "never") != "never" or bool(r.get("heathen_ok"))
                                            or r.get("believers_only", True) is False)

    def heathen_ok_effect(e) -> bool:
        """33c: what a "heathen_ok" role may have -- vanilla's own list, as the engine's loader refuses everything
        else (story_graph.inc cg_heathen_effect_ok): join, action, sick, trait, a Faith rise, health_change from
        -30 up."""
        do = e.get("do")
        if do in ("join", "action", "sick", "trait"):
            return True
        if do == "faith":
            return isinstance(e.get("amount"), int) and e["amount"] > 0
        if do == "health_change":
            return isinstance(e.get("min"), int) and e["min"] >= -30
        return False

    for nid, n in nodes.items():
        for e in n.get("effects") or []:
            if g["roles"].get(e.get("role"), {}).get("heathen_ok") and not heathen_ok_effect(e):
                problems.append(f"node {nid}: {e.get('do')} is not one a Heathen's role (heathen_ok) may have: "
                                f"join, action, sick, trait, a Faith rise, health_change from -30")
            if e.get("do") in HEATHEN_BARRED_EFFECTS and ({e.get("role"), e.get("partner"), e.get("copy_of")} & only):
                problems.append(f"node {nid}: {e['do']} never happens to a Heathen, so a role with heathens only "
                                f"may not take it")
            # 48: join only ever acts on a Heathen, so a role that is never a Heathen may not take it (it would
            # always do nothing, and the page would promise a change that never comes).
            if e.get("do") == "join" and not maybe_heathen(e.get("role")):
                problems.append(f"node {nid}: join only happens to a Heathen, so a role that is never a Heathen "
                                f"may not take it")

    # Every history in every context.
    memo: dict = {}                    # one graph's walks share their worked-out texts (walk)
    for ctx in contexts(g):
        paths = walk(g, ctx, problems, memo)
        problems.extend(x for x in fit_problems(g, paths, scrolling) if x not in problems)
    if not problems:
        # The file the game reads: at most MAX_FILE_BYTES (the library's scan refuses a larger one).
        size = len(compile_graph(g))
        if size > MAX_FILE_BYTES:
            problems.append(f"the event's file would be {size:,} bytes; the game reads at most {MAX_FILE_BYTES:,} "
                            "(shorten some texts or split the event)")
    return g, problems


def load(path_or_data: Any, scrolling: bool = False, shared_pools: Any = None) -> dict:
    """The normalized graph from a file (or parsed JSON); GraphError when it does not pass."""
    data = path_or_data
    if isinstance(path_or_data, (str, Path)):
        data = json.loads(Path(path_or_data).read_text(encoding="utf-8"))
    g, problems = validate(data, scrolling, shared_pools)
    if problems:
        raise GraphError(problems)
    return g


# ---- The binary .cieg ----------------------------------------------------------------------------------------------

_HEADER = struct.Struct("<4sHHIII HHH HHHHHHHH H IIIIIIII I")
_ROLE = struct.Struct("<BBBBHH")
_NODE = struct.Struct("<BBBBHHHHHHHHHHHH")
_CHILD = struct.Struct("<HHHHHH")
_EFFECT = struct.Struct("<BBBBiiHH")
_COND = struct.Struct("<BBHHH")
_VARIANT = struct.Struct("<HH")
_PATCH = struct.Struct("<H")
assert _HEADER.size == 80 and _ROLE.size == 8 and _NODE.size == 28 and _CHILD.size == 12
assert _EFFECT.size == 16 and _COND.size == 8 and _VARIANT.size == 4


def _solidarity_flags(node: dict) -> int:
    """A node's Village Solidarity tag in its flags byte (0 untagged: the bytes as before)."""
    return SOLIDARITY_CODES.get(node.get("solidarity"), 0) << NODE_SOLIDARITY_SHIFT


def _solidarity_from_flags(node: dict, flags: int) -> None:
    code = (flags & NODE_SOLIDARITY_MASK) >> NODE_SOLIDARITY_SHIFT
    if code:
        node["solidarity"] = {v: k for k, v in SOLIDARITY_CODES.items()}[code]


_HEADER6 = struct.Struct("<4sHHIII HHH HHHHHHHH H IIIIIIII II HH HH HH")   # 18: + title variants first, count
_ROLE6 = struct.Struct("<BBBBHBB BBHBBH")
_POOL = struct.Struct("<HHHBBHH")       # G3: + the distinct_from string, + 0
_ITEM = struct.Struct("<HHHH")
_HEADER_REL = struct.Struct("<IHH")    # 21: + the relations' offset, count, 0 (a 104-byte header)
_RELATION = struct.Struct("<BBBB")     # role, kind, other role, 0
assert _HEADER6.size == HEADER_BYTES_V6 and _ROLE6.size == 16 and _POOL.size == 12 and _ITEM.size == 8
assert _HEADER6.size + _HEADER_REL.size == HEADER_BYTES_REL
ROLE_FLAG_SAID_EXCLUDE = 64   # the author wrote protected "exclude" (decompiling only; the engine reads 32)
ROLE_FLAG_SAID_ALLOW = 128    # the author wrote protected "allow"


def _compile_v6(g: dict) -> bytes:
    """A version 6 graph's .cieg (docs/event-collection/cie-v6-binary.md)."""
    lg = lower(g)
    harm = set(lg["harm"])
    strings: list[str] = []
    sidx: dict[str, int] = {}

    def s(text: str | None) -> int:
        if text is None or text == "":
            return NONE
        if text not in sidx:
            text.encode("ascii")
            sidx[text] = len(strings)
            strings.append(text)
        return sidx[text]

    role_ids = list(lg["roles"])
    node_ids = list(lg["nodes"])
    nidx = {n: i for i, n in enumerate(node_ids)}
    ridx = {r: i for i, r in enumerate(role_ids)}
    pidx = {p: i for i, p in enumerate(lg["patches"])}
    conds: list[bytes | None] = []

    def cond(c: Any) -> int:
        if c is None:
            return NONE
        at = len(conds)
        conds.append(None)
        _fill(at, c)
        return at

    def _fill(at: int, c: Any) -> None:
        (op, arg), = c.items()
        code = COND_CODES[op]
        if op == "visited":
            conds[at] = _COND.pack(code, 0, nidx[arg], 0, 0)
        elif op in ("role", "harmable"):
            conds[at] = _COND.pack(code, 0, ridx[arg], 0, 0)
        elif op == "game":
            conds[at] = _COND.pack(code, 0, sum(1 << (x - 1) for x in arg), 0, 0)
        elif op == "patch":
            conds[at] = _COND.pack(code, 0, pidx[arg], 0, 0)
        elif op == "special_present":
            conds[at] = _COND.pack(code, 0, PRESENT_CODES[arg], 0, 0)
        elif op in COUNT_FACTS:
            conds[at] = _COND.pack(code, 0, arg, 0, 0)
        elif op == "age":
            conds[at] = _COND.pack(code, 0, ridx[arg["role"]], arg["min"], arg["max"] or 0)
        elif op == "skill_at_least":
            conds[at] = _COND.pack(code, 0, ridx[arg["role"]], arg["min"], s(arg["skill"]))
        elif op in ONE_ROLE_FACTS:
            conds[at] = _COND.pack(code, 0, ridx[arg], 0, 0)
        elif op == "has_supply":
            conds[at] = _COND.pack(code, 0, s(arg["item"]), arg["min"], 0)
        elif op == "drew":
            item = [it["text"] for it in g["pools"][arg["pool"]]["items"]].index(arg["item"])
            conds[at] = _COND.pack(code, 0, list(lg["pools"]).index(arg["pool"]), arg["instance"], item)
        elif op == "not":
            conds[at] = _COND.pack(code, 1, cond(arg), 0, 0)
        else:
            first = len(conds)
            conds.extend([None] * len(arg))
            conds[at] = _COND.pack(code, len(arg), first, 0, 0)
            for k, x in enumerate(arg):
                _fill(first + k, x)

    roles = b""
    for r in role_ids:
        v = lg["roles"][r]
        if v["kind"] == "stranger" and v.get("new_name_for"):
            # 28: a new name -- flags named + new name, byte 3 the last name, the mask the villager role
            roles += _ROLE6.pack(1, 1 | NEW_NAME_FLAG, SEX_CODES[v["sex"]], LAST_NAME_CODES[v["last_name"]], s(r),
                                 0, 0, 0, 0, NONE, 0, 0, 1 << ridx[v["new_name_for"]])
        elif v["kind"] == "stranger":
            roles += _ROLE6.pack(1, 1 if v.get("named") else 0, SEX_CODES[v["sex"]], 0, s(r), 0, 0, 0, 0, NONE, 0,
                                 0, 0)
        elif v["kind"] == "alias":
            mask = sum(1 << ridx[m] for m in v["of"])
            roles += _ROLE6.pack(2, ROLE_FLAG_HARM if r in harm else 0, 0, 0, s(r), 0, 0, 0, 0, NONE, 0, 0, mask)
        elif v["kind"] == "other":
            roles += _ROLE6.pack(3, ROLE_FLAG_HARM if r in harm else 0, 0, 0, s(r), 0, 0, 0, 0, NONE, 0, 0,
                                 1 << ridx[v["of"]])
        else:
            protect = protect_excluded(g, r, harm)
            flags = (1 if v["optional"] else 0) | (6 if protect else 0) | (8 if v["believers_only"] else 0) \
                | (ROLE_FLAG_HARM if r in harm else 0) | (ROLE_FLAG_PROTECT if protect else 0) \
                | {"auto": 0, "exclude": ROLE_FLAG_SAID_EXCLUDE, "allow": ROLE_FLAG_SAID_ALLOW}[v["protected"]]
            gap = v.get("max_age_gap")
            sk = v["skill"]
            roles += _ROLE6.pack(0, flags, SEX_CODES[v["sex"]], v["min_age"], s(r),
                                 ridx[gap["role"]] + 1 if gap else 0, gap["years"] if gap else 0,
                                 v["max_age"] or 0,
                                 SPECIAL_CODES.get(v["special"], 0) or PREFER_CODES.get(v.get("prefer"), 0),
                                 s(",".join(sk["names"])) if sk else NONE, sk["min"] if sk else 0,
                                 (PICK_CODES[sk["pick"]] if sk else 0) | (ROLE_SPEAKS if v.get("speaks") else 0)
                                 | (ROLE_HEATHEN if v.get("heathen_ok") else 0)
                                 | HEATHENS_MODES[v.get("heathens", "never")], 0)
    nodes = children = effects = variants = b""
    n_child = n_effect = n_variant = 0
    for nid in node_ids:
        n = lg["nodes"][nid]
        v_first, c_first, e_first = n_variant, n_child, n_effect
        for v in n["variants"]:
            variants += _VARIANT.pack(cond(v["if"]), s(v["text"]))
            n_variant += 1
        for c in n["choices"]:
            children += _CHILD.pack(nidx[c["next"]], 1, cond(c.get("if")), NONE, s(c["label"]), NONE)
            n_child += 1
        for c in n["children"]:
            children += _CHILD.pack(nidx[c["next"]], c["weight"], cond(c["if"]),
                                    nidx[c["else"]] if c["else"] else NONE, NONE, cond(c.get("guard")))
            n_child += 1
        for e in n["effects"]:
            do = e["do"]
            code = EFFECT_CODES["skill_set" if do == "skill" and "set" in e else do]
            r = e["role"] if do == "trait" else effect_role(e)
            rx = lambda name: NEW_ROLES[name] if name in NEW_ROLES else ridx[name]  # noqa: E731
            role = rx(r) if r is not None else 0xFF
            flags, a, b, st = 0, 0, 0, NONE
            sel, last = 0, 0                     # byte 3, the last H (group targets, change_age's cap)
            tg = e.get("target")
            if tg:
                role = TARGET_ROLE
                if tg.get("all"):
                    sel = TARGET_ALL
                elif "skill" in tg:
                    sel, last = TARGET_SKILL, s(tg["skill"])
                elif tg.get("heathens") == "all":
                    sel = TARGET_HEATHENS                  # 47
                elif "heathens" in tg:
                    sel, last = TARGET_HEATHENS_RANDOM, tg["heathens"]
                else:
                    sel, last = TARGET_RANDOM, tg["random"]
            if do in ("food", "tech"):
                flags, a = (1 if e["scaled"] else 0) | (2 if e["defer"] else 0), e["amount"]
                b = e.get("max") or 0
                if e.get("per_game"):
                    st = s(per_game_text(e["per_game"]))
            elif do == "kill":
                st = s(e["cause"])
                flags = LINE_FLAG if e.get("line") else 0
            elif do == "vanish":
                flags = LINE_FLAG if e.get("line") else 0
            elif do == "status":
                a = STATUS_CODES[e["status"]]
            elif do in ("health", "health_change", "damage"):
                a, b = e["min"], e["max"]
                if do == "health_change" and e.get("restore"):
                    flags = HEALTH_RESTORE_FLAG
                if do == "damage":
                    st = s(DAMAGE_ANY if e["structures"] == DAMAGE_ANY else ",".join(e["structures"]))
            elif do == "supply":
                a, b, st = e["min"], e["max"], s(e["item"])
            elif do == "trade":
                a, b, st = e["give_amount"], e["get_amount"], s(f"{e['give']},{e['get']}")
            elif do == "group":
                a, st = e.get("percent") or 0, s(group_word(e))
            elif do == "village":
                a, b, st = village_args(e)
                st = s(st)
            elif do == "preference":
                flags = (4 if e["list"] == "dislikes" else 0) | (PREF_RANDOM_FLAG if e["preference"] == PREF_RANDOM
                                                                 else 0) | (PREF_REMOVE_FLAG if e.get("remove") else 0)
                st = NONE if e["preference"] == PREF_RANDOM else s(e["preference"])
            elif do == "skill" and "set" in e:
                a, st = e["set"], s(",".join(e["skills"]))
                flags |= SKILL_BEST_FLAG if e.get("best") else 0
            elif do == "skill":
                a, b, st = e["min"], e["max"], s(",".join(e["skills"]))
                flags |= SKILL_BEST_FLAG if e.get("best") else 0
            elif do == "action":
                st = s(e["action"])
            elif do == "mood":
                a = 1 if e["mood"] == "good" else -1
            elif do == "faith":
                a = e["amount"]                    # 38: the Faith change, -35..-1 or 1..35
            elif do == "repair":
                st = s(DAMAGE_ANY if e["structures"] == DAMAGE_ANY else ",".join(e["structures"]))
            elif do == "appearance":
                a, b = (LOOK_KEEP if e.get(p) is None else LOOK_RANDOM if e[p] == "random" else e[p]
                        for p in ("head", "body"))
            elif do in ("die_unrecovered", "birth_then_die"):
                st = s(e["cause"])
            elif do == "deliver_early" and "min" in e:
                a, b = e["min"], e["max"]
            elif do == "trait":
                a = TRAIT_CODES[e["trait"]]
            elif do == "new_villager":
                a = NEW_VILLAGER_AGES[e.get("age", "any")]
                b = NEW_VILLAGER_SEX[e.get("sex", "random")]
                flags = CHILD_OF_NEWEST_FLAG if e.get("child_of_newest") else 0
            elif do in ("pregnant", "nursing"):
                flags = (ANY_BIRTH_SEX_FLAG if e.get("any_birth_sex") else 0) | BABIES_FLAGS.get(e.get("babies"), 0) \
                    | (PARTNER_MAY_CARRY_FLAG if e.get("partner_may_carry") else 0)
                a = rx(e["partner"]) if e.get("partner") else 0xFF
            elif do == "body_swap":
                a = rx(e["with"])
            elif do == "change_name" and e.get("name_of"):
                a = rx(e["name_of"]) + 1
            elif do == "change_name" and e.get("name"):
                st = s(e["name"])
            elif do == "clone" and e.get("count") == 2:
                a = 2
            elif do == "change_age":
                if "to" in e:
                    flags = CHANGE_AGE_TO[e["to"]]
                else:
                    flags, (a, b) = CHANGE_AGE_ADD, e["years"]
                last = e.get("max_age", 0)
            elif do == "presentation":
                a = 1 if e["on"] else 0
            effects += _EFFECT.pack(code, role, flags, sel, a, b, st, last)
            n_effect += 1
        nodes += _NODE.pack(NODE_TYPES.index(n["type"]), 1 if n["popup"] == "append" else 0,
                            1 if n["join"] == "paragraph" else 0,
                            (NODE_AUTO_TEXT if n.get("auto_text") else 0) | (NODE_NEW_PAGE if n.get("new_page") else 0)
                            | _solidarity_flags(n),
                            s(nid), s(n["text"]),
                            v_first if n["variants"] else NONE, len(n["variants"]),
                            c_first, n_child - c_first, nidx[n["else"]] if n["else"] else NONE,
                            e_first if n["effects"] else NONE, len(n["effects"]), s(n["summary"]),
                            s(n["outcome"]), s(n.get("title")))
    patches = b"".join(_PATCH.pack(s(p)) for p in lg["patches"])
    pools = items = b""
    n_item = 0
    for name, p in lg["pools"].items():
        pools += _POOL.pack(s(name), n_item, len(p["items"]),
                            (1 if p["distinct"] else 0) | (POOL_LINKED if p.get("linked") else 0), 0,
                            s(",".join(p.get("distinct_from") or [])), 0)
        for it in p["items"]:
            items += _ITEM.pack(s(it["text"]), it["weight"], cond(it["if"]), 0)
            n_item += 1
    title = s(lg["title"])
    tv_first, tv_count = 0, 0
    if lg.get("title_variants"):
        # 18: after every node's variants, in the variants table; the header's last two H (0, 0 = none)
        tv_first = n_variant
        for tv in lg["title_variants"]:
            variants += _VARIANT.pack(cond(tv["if"]), s(tv["title"]))
            n_variant += 1
        tv_count = len(lg["title_variants"])
    req_puzzles = [(int(gn), name) for gn, names in lg["requirement"].get("puzzles", {}).items() for name in names]
    req_if = lg["requirement"].get("if")
    requirement = NONE
    if req_puzzles or req_if is not None:
        requirement = len(conds)
        count = len(req_puzzles) + (1 if req_if is not None else 0)
        conds.append(_COND.pack(COND_CODES["all"], count, requirement + 1, 0, 0))
        conds.extend([None] * count)
        for k, (gn, name) in enumerate(req_puzzles):
            conds[requirement + 1 + k] = _COND.pack(COND_PUZZLE, 0, s(name), gn, 0)
        if req_if is not None:
            _fill(requirement + 1 + len(req_puzzles), req_if)
    col = NONE
    if "collection" in lg:
        col = s(json.dumps(lg["collection"], ensure_ascii=True, separators=(",", ":")))
    blob = b""
    offsets = []
    for t in strings:
        offsets.append(len(blob))
        blob += t.encode("ascii") + b"\0"
    for count in (len(role_ids), len(node_ids), n_child, n_effect, len(conds), n_variant, len(strings),
                  len(lg["pools"]), n_item):
        if count >= NONE:
            raise GraphError(["the graph is too big for the .cieg format"])
    # 21: the kinship relations, one record per role with one (the header grows to 104 bytes only then).
    relations = b"".join(_RELATION.pack(ridx[r], RELATION_CODES[k], ridx[t], 0) for r in role_ids
                         for k, t in (lg["roles"][r].get("relation") or {}).items())
    sections = [roles, nodes, children, effects, b"".join(conds), variants, patches, pools, items, relations,
                b"".join(struct.pack("<I", o) for o in offsets) + blob]
    hsize = HEADER_BYTES_REL if relations else _HEADER6.size
    at = hsize
    offs = []
    for sec in sections:
        offs.append(at)
        at += len(sec)
    head = _HEADER6.pack(BINARY_MAGIC, VERSION_V6, hsize, at, 0,
                         sum(1 << (x - 1) for x in lg["games"]), title, nidx[lg["start"]],
                         lg["requirement"]["min_eligible"], len(role_ids), len(node_ids), n_child, n_effect,
                         len(conds), n_variant, len(strings), len(lg["patches"]), requirement,
                         offs[0], offs[1], offs[2], offs[3], offs[4], offs[5], offs[6], offs[10],
                         offs[7], offs[8], len(lg["pools"]), n_item, 1, col, tv_first, tv_count)
    if relations:
        head += _HEADER_REL.pack(offs[9], len(relations) // _RELATION.size, 0)
    data = bytearray(head + b"".join(sections))
    struct.pack_into("<I", data, 12, zlib.crc32(bytes(data)))
    return bytes(data)


def _decompile_v6(data: bytes) -> dict:
    h = _HEADER6.unpack_from(data, 0)
    (_magic, version, _hsize, _fsize, _crc, games_mask, title, start, min_el, n_role, n_node, n_child, n_effect,
     _n_cond, n_variant, n_string, n_patch, req_cond, o_role, o_node, o_child, o_effect, o_cond, o_variant, o_patch,
     o_string, o_pool, o_item, n_pool, _n_item, _flags, col, tv_first, tv_count) = h
    offs = [struct.unpack_from("<I", data, o_string + 4 * i)[0] for i in range(n_string)]
    base = o_string + 4 * n_string

    def s(i: int) -> str:
        if i == NONE:
            return ""
        start_ = base + offs[i]
        return data[start_:data.index(b"\0", start_)].decode("ascii")

    roles_raw = [_ROLE6.unpack_from(data, o_role + i * _ROLE6.size) for i in range(n_role)]
    role_ids = [s(r[4]) for r in roles_raw]
    nodes_raw = [_NODE.unpack_from(data, o_node + i * _NODE.size) for i in range(n_node)]
    node_ids = [s(n[4]) for n in nodes_raw]
    patches = [s(_PATCH.unpack_from(data, o_patch + i * 2)[0]) for i in range(n_patch)]
    sex_names = {v: k for k, v in SEX_CODES.items()}
    code_cond = {v: k for k, v in COND_CODES.items()}
    code_effect = {v: k for k, v in EFFECT_CODES.items()}
    code_status = {v: k for k, v in STATUS_CODES.items()}
    code_special = {v: k for k, v in SPECIAL_CODES.items()}
    code_prefer = {v: k for k, v in PREFER_CODES.items()}
    code_present = {v: k for k, v in PRESENT_CODES.items()}
    code_pick = {v: k for k, v in PICK_CODES.items()}

    def cond(i: int) -> Any:
        if i == NONE:
            return None
        op, count, a, b, c3 = _COND.unpack_from(data, o_cond + i * _COND.size)
        name = code_cond[op]
        if name == "visited":
            return {name: node_ids[a]}
        if name in ("role", "harmable", *ONE_ROLE_FACTS):
            return {name: role_ids[a]}
        if name == "age":
            return {name: {"role": role_ids[a], "min": b, "max": c3 or None}}
        if name == "skill_at_least":
            return {name: {"role": role_ids[a], "skill": s(c3), "min": b}}
        if name == "has_supply":
            return {name: {"item": s(a), "min": b}}
        if name == "drew":
            pname, pfirst = _POOL.unpack_from(data, o_pool + a * _POOL.size)[:2]
            it = _ITEM.unpack_from(data, o_item + (pfirst + c3) * _ITEM.size)[0]
            return {name: {"pool": s(pname), "instance": b, "item": s(it)}}
        if name == "game":
            return {name: [x for x in range(1, 6) if a & (1 << (x - 1))]}
        if name == "patch":
            return {name: patches[a]}
        if name == "special_present":
            return {name: code_present[a]}
        if name in COUNT_FACTS:
            return {name: a}
        if name == "not":
            return {name: cond(a)}
        return {name: [cond(a + k) for k in range(count)]}

    roles: dict[str, dict] = {}
    for rid, raw in zip(role_ids, roles_raw):
        kind, flags, sex, min_age, _sid, gap_role, gap_years, max_age, special, skills, smin, pick, mask = raw
        speaks, heathen, pick = bool(pick & ROLE_SPEAKS), bool(pick & ROLE_HEATHEN), pick & ~(ROLE_SPEAKS | ROLE_HEATHEN)
        heathens = {v: k for k, v in HEATHENS_MODES.items()}.get(pick & HEATHENS_BITS, "never")
        pick &= ~HEATHENS_BITS
        if kind == 1:
            roles[rid] = {"kind": "stranger", "sex": sex_names[sex]}
            if flags & 1:
                roles[rid]["named"] = True
            if flags & NEW_NAME_FLAG:      # 28: a new name for a villager role
                roles[rid]["new_name_for"] = next(role_ids[k] for k in range(n_role) if mask & (1 << k))
                roles[rid]["last_name"] = {v: k for k, v in LAST_NAME_CODES.items()}[min_age]
        elif kind == 2:
            roles[rid] = {"kind": "alias", "of": [role_ids[k] for k in range(n_role) if mask & (1 << k)]}
        elif kind == 3:
            roles[rid] = {"kind": "other", "of": next(role_ids[k] for k in range(n_role) if mask & (1 << k))}
        else:
            said = "exclude" if flags & ROLE_FLAG_SAID_EXCLUDE else "allow" if flags & ROLE_FLAG_SAID_ALLOW \
                else "auto"
            roles[rid] = {"kind": "villager", "optional": bool(flags & 1), "sex": sex_names[sex], "min_age": min_age,
                          "max_age": max_age or None,
                          "skill": {"names": s(skills).split(","), "min": smin, "pick": code_pick[pick]}
                          if skills != NONE else None,
                          "special": code_special.get(special), "protected": said,
                          "believers_only": bool(flags & 8)}
            if special in code_prefer:
                roles[rid]["prefer"] = code_prefer[special]     # 35
            if gap_role:
                roles[rid]["max_age_gap"] = {"role": role_ids[gap_role - 1], "years": gap_years}
            if speaks:
                roles[rid]["speaks"] = True
            if heathen:
                roles[rid]["heathen_ok"] = True
            if heathens != "never":
                roles[rid]["heathens"] = heathens       # 44
    if _hsize == HEADER_BYTES_REL:
        o_rel, n_rel, _z = _HEADER_REL.unpack_from(data, _HEADER6.size)
        code_relation = {v: k for k, v in RELATION_CODES.items()}
        for i in range(n_rel):
            who, kind, to, _ = _RELATION.unpack_from(data, o_rel + i * _RELATION.size)
            roles[role_ids[who]]["relation"] = {code_relation[kind]: role_ids[to]}
    nodes = {}
    for nid, n in zip(node_ids, nodes_raw):
        (t, popup, join, nflags, _id, text, v_first, v_count, c_first, c_count, els, e_first, e_count, summary,
         outcome, ntitle) = n
        typ = NODE_TYPES[t]
        variants = []
        for k in range(v_count):
            vc, vt = _VARIANT.unpack_from(data, o_variant + (v_first + k) * _VARIANT.size)
            variants.append({"if": cond(vc), "text": s(vt)})
        kids, choices = [], []
        for k in range(c_count):
            nxt, w, cc, ce, label, _guard = _CHILD.unpack_from(data, o_child + (c_first + k) * _CHILD.size)
            if typ == "question":
                choices.append({"label": s(label), "next": node_ids[nxt], "if": cond(cc)})
            else:
                kids.append({"next": node_ids[nxt], "weight": w, "if": cond(cc),
                             "else": node_ids[ce] if ce != NONE else None})
        effects = []
        for k in range(e_count):
            code, role, flags, sel, a, b, st, last = _EFFECT.unpack_from(data, o_effect + (e_first + k) * _EFFECT.size)
            do = code_effect[code]
            e: dict[str, Any] = {"do": "skill" if do == "skill_set" else do}
            rn = lambda i: NEW_ROLE_NAMES[i] if i in NEW_ROLE_NAMES else role_ids[i]  # noqa: E731
            target = None
            if role == TARGET_ROLE:
                target = {"all": True} if sel == TARGET_ALL else {"skill": s(last)} if sel == TARGET_SKILL \
                    else {"heathens": "all"} if sel == TARGET_HEATHENS \
                    else {"heathens": last} if sel == TARGET_HEATHENS_RANDOM else {"random": last}
            if do in ("food", "tech"):
                e.update(amount=a, scaled=bool(flags & 1), defer=bool(flags & 2))
                if b:
                    e["max"] = b
                if st != NONE:
                    e["per_game"] = per_game_parse(s(st))
            elif do == "celebrate":
                if target is None:
                    e["who"] = "all" if role == 0xFF else rn(role)
            elif do == "damage":
                words = s(st)
                e.update(structures=DAMAGE_ANY if words == DAMAGE_ANY else words.split(","), min=a, max=b)
            elif do == "repair":
                words = s(st)
                e["structures"] = DAMAGE_ANY if words == DAMAGE_ANY else words.split(",")
            elif do == "new_villager":
                if role != 0xFF:
                    e["copy_of"] = rn(role)
                age = {v: k for k, v in NEW_VILLAGER_AGES.items()}[a]
                if age != "any":
                    e["age"] = age
                sex = {v: k for k, v in NEW_VILLAGER_SEX.items()}[b]
                if sex != "random":
                    e["sex"] = sex
                if flags & CHILD_OF_NEWEST_FLAG:
                    e["child_of_newest"] = True
            elif do == "supply":
                e.update(item=s(st), min=a, max=b)
            elif do == "trade":
                give, get = s(st).split(",", 1)
                e.update(give=give, give_amount=a, get=get, get_amount=b)
            elif do == "group":
                e.update(group_from(s(st)), who="all" if role == 0xFF else role_ids[role])
                if s(st) == "sick":
                    e["percent"] = a
            elif do == "village":
                e.update(village_from(s(st), a, b))
            elif do != "pay_award":
                if target is None:
                    e["role"] = rn(role)
                if do in LINE_WORDS and flags & LINE_FLAG:
                    e["line"] = LINE_WORDS[do]
                if do == "kill":
                    e["cause"] = s(st)
                elif do == "status":
                    e["status"] = code_status[a]
                elif do in ("health", "health_change"):
                    e.update(min=a, max=b)
                    if do == "health_change" and flags & HEALTH_RESTORE_FLAG:
                        e["restore"] = True
                elif do == "preference":
                    e.update(list="dislikes" if flags & 4 else "likes",
                             preference=PREF_RANDOM if flags & PREF_RANDOM_FLAG else s(st))
                    if flags & PREF_REMOVE_FLAG:
                        e["remove"] = True
                elif do == "skill":
                    e.update(skills=s(st).split(","), min=a, max=b)
                    if flags & SKILL_BEST_FLAG:
                        e["best"] = True
                elif do == "skill_set":
                    e.update(skills=s(st).split(","), set=a)
                    if flags & SKILL_BEST_FLAG:
                        e["best"] = True
                elif do == "action":
                    e["action"] = s(st)
                elif do == "mood":
                    e["mood"] = "good" if a > 0 else "bad"
                elif do == "faith":
                    e["amount"] = a
                elif do == "appearance":
                    for part, v in (("head", a), ("body", b)):
                        if v != LOOK_KEEP:
                            e[part] = "random" if v == LOOK_RANDOM else v
                elif do in ("die_unrecovered", "birth_then_die"):
                    e["cause"] = s(st)
                elif do == "trait":
                    e["trait"] = {v: k for k, v in TRAIT_CODES.items()}[a]
                elif do == "deliver_early" and (a or b):
                    e.update(min=a, max=b)
                elif do in ("pregnant", "nursing"):
                    if a != 0xFF:
                        e["partner"] = rn(a)
                    if flags & ANY_BIRTH_SEX_FLAG:
                        e["any_birth_sex"] = True
                    if flags & 6:
                        e["babies"] = BABIES_NAMES[flags & 6]
                    if flags & PARTNER_MAY_CARRY_FLAG:
                        e["partner_may_carry"] = True
                elif do == "body_swap":
                    e["with"] = rn(a)
                elif do == "change_name" and a > 0:
                    e["name_of"] = rn(a - 1)
                elif do == "change_name" and st != NONE and s(st):
                    e["name"] = s(st)
                elif do == "clone" and a == 2:
                    e["count"] = 2
                elif do == "change_age":
                    if flags == CHANGE_AGE_ADD:
                        e["years"] = [a, b]
                    else:
                        e["to"] = {v: k for k, v in CHANGE_AGE_TO.items()}[flags]
                    if last:
                        e["max_age"] = last
                elif do == "presentation":
                    e["on"] = a == 1
            if target is not None:
                e["target"] = target
            effects.append(e)
        nodes[nid] = {"type": typ, "popup": "append" if popup else "new", "join": "paragraph" if join else "space",
                      "text": s(text), "variants": variants, "effects": effects, "children": kids,
                      "choices": choices, "else": node_ids[els] if els != NONE else None, "summary": s(summary),
                      "outcome": s(outcome)}
        if ntitle != NONE:
            nodes[nid]["title"] = s(ntitle)
        if nflags & NODE_AUTO_TEXT:
            nodes[nid]["auto_text"] = True
        if nflags & NODE_NEW_PAGE:
            nodes[nid]["new_page"] = True
        _solidarity_from_flags(nodes[nid], nflags)
    requirement: dict[str, Any] = {"min_eligible": min_el}
    if req_cond != NONE:
        _op, count, first, _b, _ = _COND.unpack_from(data, o_cond + req_cond * _COND.size)
        puzzles: dict[str, list[str]] = {}
        req_if = None
        for k in range(count):
            op, _c, name, gn, _ = _COND.unpack_from(data, o_cond + (first + k) * _COND.size)
            if op == COND_PUZZLE:
                puzzles.setdefault(str(gn), []).append(s(name))
            else:
                req_if = cond(first + k)
        if puzzles:
            requirement["puzzles"] = {k: puzzles[k] for k in sorted(puzzles)}
        if req_if is not None:
            requirement["if"] = req_if
    pools: dict[str, dict] = {}
    for i in range(n_pool):
        name, first, count, pflags, _, frm, _z = _POOL.unpack_from(data, o_pool + i * _POOL.size)
        its = []
        for k in range(count):
            it, w, c, _ = _ITEM.unpack_from(data, o_item + (first + k) * _ITEM.size)
            its.append({"text": s(it), "weight": w, "if": cond(c)})
        pools[s(name)] = {"items": its, "distinct": bool(pflags & 1)}
        if pflags & POOL_LINKED:
            pools[s(name)]["linked"] = True        # 35: a chief's title word (the compiler's, never an author's)
        if frm != NONE:
            pools[s(name)]["distinct_from"] = s(frm).split(",")
    lg = {"format": FORMAT, "version": version, "title": s(title),
          "games": [x for x in range(1, 6) if games_mask & (1 << (x - 1))], "patches": patches,
          "requirement": requirement, "roles": roles, "start": node_ids[start], "nodes": nodes, "pools": pools}
    if tv_count:
        tvs = []
        for k in range(tv_count):
            vc, vt = _VARIANT.unpack_from(data, o_variant + (tv_first + k) * _VARIANT.size)
            tvs.append({"if": cond(vc), "title": s(vt)})
        lg["title_variants"] = tvs
    if col != NONE:
        lg["collection"] = json.loads(s(col))
    return lift(lg)


def compile_graph(g: dict) -> bytes:
    """The .cieg of a normalized, validated graph (load())."""
    if g.get("version", 1) >= VERSION_V6:
        return _compile_v6(g)
    strings: list[str] = []
    sidx: dict[str, int] = {}

    def s(text: str | None) -> int:
        if text is None or text == "":
            return NONE
        if text not in sidx:
            text.encode("ascii")
            sidx[text] = len(strings)
            strings.append(text)
        return sidx[text]

    role_ids = list(g["roles"])
    node_ids = list(g["nodes"])
    nidx = {n: i for i, n in enumerate(node_ids)}
    ridx = {r: i for i, r in enumerate(role_ids)}
    pidx = {p: i for i, p in enumerate(g["patches"])}
    conds: list[bytes | None] = []

    def cond(c: Any) -> int:
        if c is None:
            return NONE
        at = len(conds)
        conds.append(None)
        _fill(at, c)
        return at

    def _fill(at: int, c: Any) -> None:
        (op, arg), = c.items()
        code = COND_CODES[op]
        if op == "visited":
            conds[at] = _COND.pack(code, 0, nidx[arg], 0, 0)
        elif op == "role":
            conds[at] = _COND.pack(code, 0, ridx[arg], 0, 0)
        elif op == "game":
            conds[at] = _COND.pack(code, 0, sum(1 << (x - 1) for x in arg), 0, 0)
        elif op == "patch":
            conds[at] = _COND.pack(code, 0, pidx[arg], 0, 0)
        elif op == "not":
            conds[at] = _COND.pack(code, 1, cond(arg), 0, 0)
        else:
            first = len(conds)
            conds.extend([None] * len(arg))             # the operands, consecutive
            conds[at] = _COND.pack(code, len(arg), first, 0, 0)
            for k, x in enumerate(arg):
                _fill(first + k, x)

    roles = b""
    for r in role_ids:
        v = g["roles"][r]
        if v["kind"] == "stranger":
            roles += _ROLE.pack(1, 0, SEX_CODES[v["sex"]], 0, s(r), 0)
        else:
            flags = (1 if v["optional"] else 0) | (2 if v["exclude_nursing"] else 0) | \
                (4 if v["exclude_special"] else 0) | (8 if v["believers_only"] else 0)
            gap = v.get("max_age_gap")
            extra = (ridx[gap["role"]] + 1) | (gap["years"] << 8) if gap else 0
            roles += _ROLE.pack(0, flags, SEX_CODES[v["sex"]], v["min_age"], s(r), extra)
    nodes = children = effects = variants = b""
    n_child = n_effect = n_variant = 0
    for nid in node_ids:
        n = g["nodes"][nid]
        v_first, c_first, e_first = n_variant, n_child, n_effect
        for v in n["variants"]:
            variants += _VARIANT.pack(cond(v["if"]), s(v["text"]))
            n_variant += 1
        for c in n["choices"]:
            children += _CHILD.pack(nidx[c["next"]], 1, NONE, NONE, s(c["label"]), 0)
            n_child += 1
        for c in n["children"]:
            children += _CHILD.pack(nidx[c["next"]], c["weight"], cond(c["if"]),
                                    nidx[c["else"]] if c["else"] else NONE, NONE, 0)
            n_child += 1
        for e in n["effects"]:
            do = e["do"]
            role = ridx.get(e.get("role", ""), 0xFF) if do in VILLAGER_EFFECTS else 0xFF
            flags, a, b, st = 0, 0, 0, NONE
            if do in ("food", "tech"):
                flags, a = (1 if e["scaled"] else 0) | (2 if e["defer"] else 0), e["amount"]
                b = e.get("max") or 0       # version 3: a range's top (0: the amount alone)
                if e.get("per_game"):
                    st = s(per_game_text(e["per_game"]))     # version 5: each game's own amount or range
            elif do == "kill":
                st = s(e["cause"])
                flags = LINE_FLAG if e.get("line") else 0
            elif do == "vanish":
                flags = LINE_FLAG if e.get("line") else 0
            elif do == "status":
                a = STATUS_CODES[e["status"]]
            elif do == "health":
                a, b = e["min"], e["max"]
            elif do == "preference":
                flags, st = (4 if e["list"] == "dislikes" else 0), s(e["preference"])
            elif do == "skill":
                a, b, st = e["min"], e["max"], s(",".join(e["skills"]))
            effects += _EFFECT.pack(EFFECT_CODES[do], role, flags, 0, a, b, st, 0)
            n_effect += 1
        nodes += _NODE.pack(NODE_TYPES.index(n["type"]), 1 if n["popup"] == "append" else 0,
                            1 if n["join"] == "paragraph" else 0, _solidarity_flags(n), s(nid), s(n["text"]),
                            v_first if n["variants"] else NONE, len(n["variants"]),
                            c_first, n_child - c_first, nidx[n["else"]] if n["else"] else NONE,
                            e_first if n["effects"] else NONE, len(n["effects"]), s(n["summary"]),
                            s(n["outcome"]), 0)
    patches = b"".join(_PATCH.pack(s(p)) for p in g["patches"])
    title = s(g["title"])
    # Version 3: the requirement's puzzles, one ALL condition over puzzle conditions (a = the name, b = the game).
    requirement = NONE if g.get("version", 1) >= 3 else 0
    req_puzzles = [(int(gn), name) for gn, names in g["requirement"].get("puzzles", {}).items() for name in names]
    if req_puzzles:
        requirement = len(conds)
        conds.append(_COND.pack(COND_CODES["all"], len(req_puzzles), requirement + 1, 0, 0))
        for gn, name in req_puzzles:
            conds.append(_COND.pack(COND_PUZZLE, 0, s(name), gn, 0))
    blob = b""
    offsets = []
    for t in strings:
        offsets.append(len(blob))
        blob += t.encode("ascii") + b"\0"
    for count in (len(role_ids), len(node_ids), n_child, n_effect, len(conds), n_variant, len(strings)):
        if count >= NONE:
            raise GraphError(["the graph is too big for the .cieg format"])
    sections = [roles, nodes, children, effects, b"".join(conds), variants, patches,
                b"".join(struct.pack("<I", o) for o in offsets) + blob]
    at = _HEADER.size
    offs = []
    for sec in sections:
        offs.append(at)
        at += len(sec)
    version = g.get("version", 1)          # each version's own number (1 and 2 byte for byte as before)
    head = _HEADER.pack(BINARY_MAGIC, version, _HEADER.size, at, 0,
                        sum(1 << (x - 1) for x in g["games"]), title, nidx[g["start"]],
                        g["requirement"]["min_eligible"], len(role_ids), len(node_ids), n_child, n_effect,
                        len(conds), n_variant, len(strings), len(g["patches"]), requirement, *offs, 0)
    data = bytearray(head + b"".join(sections))
    struct.pack_into("<I", data, 12, zlib.crc32(bytes(data)))
    return bytes(data)


def without_names(g: dict) -> dict:
    """`g` without its parts' names: what a .cieg holds of it (the names are the editor's, never compiled)."""
    out = copy.deepcopy(g)
    out.pop("grammar_fixes", None)
    for n in out.get("nodes", {}).values():
        for k in AUTHORING_KEYS:
            n.pop(k, None)
        for x in n.get("variants", []) + n.get("choices", []) + n.get("effects", []):
            x.pop("src", None)
    for p in out.get("pools", {}).values():
        p.pop("src", None)
        for it in p["items"]:
            it.pop("src", None)
    return out


def decompile_graph(data: bytes) -> dict:
    """The normalized graph a .cieg holds (what compile_graph was given, without its parts' names); GraphError when
    the file is damaged."""
    if len(data) < _HEADER.size:
        raise GraphError(["the file is shorter than a .cieg header"])
    h = _HEADER.unpack_from(data, 0)
    (magic, version, hsize, fsize, crc, games_mask, title, start, min_el, n_role, n_node, n_child, n_effect, n_cond,
     n_variant, n_string, n_patch, req_cond, o_role, o_node, o_child, o_effect, o_cond, o_variant, o_patch, o_string,
     _z2) = h
    want = (HEADER_BYTES_V6, HEADER_BYTES_REL) if version >= VERSION_V6 else (_HEADER.size,)
    if magic != BINARY_MAGIC or version not in VERSIONS or hsize not in want or fsize != len(data) \
            or len(data) < hsize:
        raise GraphError(["not a version 1 to 6 .cieg file"])
    check = bytearray(data)
    struct.pack_into("<I", check, 12, 0)
    if zlib.crc32(bytes(check)) != crc:
        raise GraphError(["the .cieg file is damaged (checksum)"])
    if version >= VERSION_V6:
        return _decompile_v6(data)
    offs = [struct.unpack_from("<I", data, o_string + 4 * i)[0] for i in range(n_string)]
    base = o_string + 4 * n_string

    def s(i: int) -> str:
        if i == NONE:
            return ""
        start_ = base + offs[i]
        return data[start_:data.index(b"\0", start_)].decode("ascii")

    roles_raw = [_ROLE.unpack_from(data, o_role + i * _ROLE.size) for i in range(n_role)]
    role_ids = [s(r[4]) for r in roles_raw]
    nodes_raw = [_NODE.unpack_from(data, o_node + i * _NODE.size) for i in range(n_node)]
    node_ids = [s(n[4]) for n in nodes_raw]
    patches = [s(_PATCH.unpack_from(data, o_patch + i * 2)[0]) for i in range(n_patch)]
    sex_names = {v: k for k, v in SEX_CODES.items()}
    code_cond = {v: k for k, v in COND_CODES.items()}
    code_effect = {v: k for k, v in EFFECT_CODES.items()}
    code_status = {v: k for k, v in STATUS_CODES.items()}

    def cond(i: int) -> Any:
        if i == NONE:
            return None
        op, count, a, _b, _ = _COND.unpack_from(data, o_cond + i * _COND.size)
        name = code_cond[op]
        if name == "visited":
            return {name: node_ids[a]}
        if name == "role":
            return {name: role_ids[a]}
        if name == "game":
            return {name: [x for x in range(1, 6) if a & (1 << (x - 1))]}
        if name == "patch":
            return {name: patches[a]}
        if name == "not":
            return {name: cond(a)}
        return {name: [cond(a + k) for k in range(count)]}

    roles = {}
    for rid, (kind, flags, sex, min_age, _sid, extra) in zip(role_ids, roles_raw):
        if kind == 1:
            roles[rid] = {"kind": "stranger", "sex": sex_names[sex]}
        else:
            roles[rid] = {"kind": "villager", "optional": bool(flags & 1), "sex": sex_names[sex], "min_age": min_age,
                          "exclude_nursing": bool(flags & 2), "exclude_special": bool(flags & 4),
                          "believers_only": bool(flags & 8)}
            if version >= 3 and extra & 0xFF:
                roles[rid]["max_age_gap"] = {"role": role_ids[(extra & 0xFF) - 1], "years": extra >> 8}
    nodes = {}
    for nid, n in zip(node_ids, nodes_raw):
        (t, popup, join, nflags, _id, text, v_first, v_count, c_first, c_count, els, e_first, e_count, summary,
         outcome, _z4) = n
        typ = NODE_TYPES[t]
        variants = []
        for k in range(v_count):
            vc, vt = _VARIANT.unpack_from(data, o_variant + (v_first + k) * _VARIANT.size)
            variants.append({"if": cond(vc), "text": s(vt)})
        kids, choices = [], []
        for k in range(c_count):
            nxt, w, cc, ce, label, _ = _CHILD.unpack_from(data, o_child + (c_first + k) * _CHILD.size)
            if typ == "question":
                choices.append({"label": s(label), "next": node_ids[nxt]})
            else:
                kids.append({"next": node_ids[nxt], "weight": w, "if": cond(cc),
                             "else": node_ids[ce] if ce != NONE else None})
        effects = []
        for k in range(e_count):
            code, role, flags, _q, a, b, st, _ = _EFFECT.unpack_from(data, o_effect + (e_first + k) * _EFFECT.size)
            do = code_effect[code]
            e: dict[str, Any] = {"do": do}
            if do in ("food", "tech"):
                e.update(amount=a, scaled=bool(flags & 1), defer=bool(flags & 2))
                if b:
                    e["max"] = b
                if st != NONE:
                    e["per_game"] = per_game_parse(s(st))
            elif do in VILLAGER_EFFECTS:
                e["role"] = role_ids[role]
                if do in LINE_WORDS and flags & LINE_FLAG:
                    e["line"] = LINE_WORDS[do]
                if do == "kill":
                    e["cause"] = s(st)
                elif do == "status":
                    e["status"] = code_status[a]
                elif do == "health":
                    e.update(min=a, max=b)
                elif do == "preference":
                    e.update(list="dislikes" if flags & 4 else "likes", preference=s(st))
                elif do == "skill":
                    e.update(skills=s(st).split(","), min=a, max=b)
            effects.append(e)
        nodes[nid] = {"type": typ, "popup": "append" if popup else "new", "join": "paragraph" if join else "space",
                      "text": s(text), "variants": variants, "effects": effects, "children": kids,
                      "choices": choices, "else": node_ids[els] if els != NONE else None, "summary": s(summary),
                      "outcome": s(outcome)}
        _solidarity_from_flags(nodes[nid], nflags)
    requirement: dict[str, Any] = {"min_eligible": min_el}
    if version >= 3 and req_cond != NONE:
        op, count, first, _b, _ = _COND.unpack_from(data, o_cond + req_cond * _COND.size)
        puzzles: dict[str, list[str]] = {}
        for k in range(count):
            _op, _c, name, gn, _ = _COND.unpack_from(data, o_cond + (first + k) * _COND.size)
            puzzles.setdefault(str(gn), []).append(s(name))
        requirement["puzzles"] = {k: puzzles[k] for k in sorted(puzzles)}
    return {"format": FORMAT, "version": version, "title": s(title),
            "games": [x for x in range(1, 6) if games_mask & (1 << (x - 1))], "patches": patches,
            "requirement": requirement, "roles": roles, "start": node_ids[start], "nodes": nodes}


# ---- Version 6: the engine's walk, roll for roll (cie-v6-binary.md section 6) --------------------------------------


def partner_carry_pairs(g: dict, aliases: dict[str, str] | None = None) -> list[tuple[str, str]]:
    """The (carrier role, partner role) pairs the companion decides when the run starts (story_graph.inc
    cg_partner_carry_decide; the owner, 2026-11-18), in its order: each pregnant / nursing effect with
    partner_may_carry and a partner role, in the order the effects are compiled, an alias role as its member drawn
    (`aliases`, as simulate draws them), a role already in a pair skipped.
    For each, the cast made and the aliases drawn, before any page: when the carrier passes the carrier's checks and the partner
    is 18 or more and not expecting, one roll of the player's partner_carry_percent (none at 0 or 100) decides; on a
    yes the two roles' villagers change places for the whole run (partner_carry_swap), so every page names who
    carries and the effect makes that villager carry."""
    lg = lower(g)
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for n in lg["nodes"].values():
        for e in n.get("effects", []) or []:
            if e.get("do") not in ("pregnant", "nursing") or not e.get("partner_may_carry"):
                continue
            c, p = e.get("role", "subject"), e.get("partner")
            c, p = (aliases or {}).get(c, c), (aliases or {}).get(p, p)
            if p is None or p in NEW_ROLES or c in NEW_ROLES or c == p or c in seen or p in seen:
                continue
            seen |= {c, p}
            out.append((c, p))
    return out


def partner_carry_swap(bindings: dict[str, Any], swaps: Iterable[tuple[str, str]]) -> dict[str, Any]:
    """The bindings once the partners who carry have changed places with their carriers (simulate takes the
    bindings as the cast leaves them, this decision made)."""
    out = dict(bindings)
    for c, p in swaps:
        out[c], out[p] = out.get(p), out.get(c)
    return out


def simulate(g: dict, game: int, rolls: Iterable[int], bindings: dict[str, Binding], answers: Iterable[int] = (),
             patches: Iterable[str] = (), facts: frozenset[str] | None = None, unicode: bool = False,
             tribe: str | None = None, solidarity: bool = False, heathen_cast: bool = False) -> dict:
    """One run of a version 6 graph as the companion makes it, given the random stream `rolls` (each roll taken
    `% n`; none is taken for n <= 1, as ce_random_below), the villagers bound (`bindings`: role -> Binding; a
    villager role not listed is unbound; a stranger's Binding gives its sex) and the answer clicked at each
    question (its choice index).  The facts (default_facts) are taken to stay as they are for the whole run.
    `solidarity`: the Village Solidarity companion is started (a raise or lower tag is then a change:
    outcome_changes_nothing).

    Returns {"nodes", "fx" ([a, b] per effect made, as cg_roll_effect), "picks" ([pool, instance, item] in draw
    order; item None when nothing could be drawn), "aliases" ({alias: member}), "popups" (each popup's text as the
    player reads it, before paging), "rolls_used"}.  Scaling ("Island Events Scale ...") is not applied."""
    lg = lower(g)
    gm = GAMES[game]
    stream = list(rolls)
    used = [0]

    def below(n: int) -> int:
        if n <= 1:
            return 0
        if used[0] >= len(stream):
            raise IndexError("the random stream ran out")
        v = stream[used[0]]
        used[0] += 1
        return v % n

    def roll_index(weights: list[int], roll: int) -> int:
        for i, w in enumerate(weights[:-1]):
            if roll < w:
                return i
            roll -= w
        return len(weights) - 1

    roles = lg["roles"]
    bound = {r for r, v in roles.items() if v["kind"] == "stranger" or (v["kind"] == "villager" and r in bindings)}
    aliases: dict[str, str] = {}
    for a, v in roles.items():
        if v["kind"] == "alias":
            ms = [m for m in v["of"] if m in bound]
            if ms:
                aliases[a] = ms[below(len(ms))]
                bound.add(a)
    others = others_drawn(roles, aliases, bound)
    aliases.update(others)
    bound |= set(others)
    ctx = Context(game, frozenset(patches), frozenset(bound),
                  default_facts(g, bound) if facts is None else frozenset(facts),
                  frozenset(aliases.items()))
    base_ctx = ctx
    named_pools = g.get("pools", {})

    def cx(pk: list) -> Context:
        """The context with the drew facts (item 9) of the picks so far."""
        drawn = {f"drew:{p[0]}:{p[1]}:{named_pools[p[0]]['items'][p[2]]['text']}" for p in pk
                 if p[2] is not None and p[0] in named_pools}
        return replace(base_ctx, facts=base_ctx.facts | drawn) if drawn else base_ctx

    def roll_effect(e: dict) -> list[int]:
        do = e["do"]
        if do in ("food", "tech"):
            lo, hi = e["amount"], e.get("max") or 0
            per = (e.get("per_game") or {}).get(str(game))
            if per is not None:
                lo, hi = per
                if hi == lo:
                    hi = 0
            if hi != 0:
                lo += below(hi - lo + 1)
            return [lo, 0]
        if do in ("health", "health_change", "damage", "supply") or (do == "deliver_early" and "min" in e):
            return [e["min"] + below(e["max"] - e["min"] + 1), 0]
        if do == "village":
            lo, hi, _w = village_args(e)              # 35: a fixed step or the weather (lo == hi) takes no roll
            return [lo + below(hi - lo + 1), 0]
        if do == "skill":
            # the villager's own highest skill: chosen when the effect is made, -2 and no roll (cg_roll_effect)
            have = [] if e.get("best") else [s for s in e["skills"] if s in gm.skills]
            va = -2 if e.get("best") else gm.skills.index(have[below(len(have))]) if have else -1
            if "set" in e:
                return [va, e["set"]]
            return [va, e["min"] + below(e["max"] - e["min"] + 1)]
        if do == "appearance":
            # 22: a fixed row is itself, "kept" -1; "random" the roll k in 0..rows-2 (k + 1 from the current row up
            # when the effect is made).  The head's first.
            out = []
            for part, rows in (("head", HEAD_ROWS), ("body", BODY_ROWS)):
                v = e.get(part)
                out.append(-1 if v is None else below(rows[game] - 1) if v == "random" else v)
            return out
        if do == "preference" and e["preference"] == PREF_RANDOM:
            # 24: k over the game's list, then candidate k % count of the words in neither of the villager's lists
            # (facts "likes:<role>:<word>", "dislikes:<role>:<word>"), -1 with none.
            k = below(len(gm.preferences))
            who = aliases.get(e["role"], e["role"])
            held = {f.split(":", 2)[2] for f in ctx.facts
                    if f.startswith((f"likes:{who}:", f"dislikes:{who}:"))}
            left = [i for i, w in enumerate(gm.preferences) if w not in held]
            return [left[k % len(left)] if left else -1, 0]
        return [0, 0]

    def scan(text: str, visited: tuple, picks: list, depth: int = 0) -> None:
        for name, k in pool_refs(text):
            if any(p[0] == name and p[1] == k for p in picks) or name not in lg["pools"]:
                continue
            pool = lg["pools"][name]
            if pool.get("linked"):
                # 35: the item number the first linked pool drawn drew: no roll, no condition asked again
                first = next((p[2] for p in picks if lg["pools"].get(p[0], {}).get("linked") and p[2] is not None),
                             None)
                if first is not None and first < len(pool["items"]):
                    picks.append([name, k, first])
                    if depth + 1 < MAX_POOL_DEPTH + 1:
                        scan(pool["items"][first]["text"], visited, picks, depth + 1)
                    continue
            eligible = [i for i, it in enumerate(pool["items"]) if cond_holds(it["if"], cx(picks), visited)]
            left = eligible
            if pool["distinct"]:
                taken = {p[2] for p in picks if p[0] == name}
                left = [i for i in left if i not in taken]
            if pool.get("distinct_from"):
                # G3: never a text an instance of a listed pool has already drawn.
                seen = {lg["pools"][p[0]]["items"][p[2]]["text"] for p in picks
                        if p[0] in pool["distinct_from"] and p[2] is not None}
                left = [i for i in left if pool["items"][i]["text"] not in seen]
            eligible = left or eligible
            if not eligible:
                picks.append([name, k, None])
                continue
            weights = [pool["items"][i]["weight"] for i in eligible]
            idx = eligible[roll_index(weights, below(sum(weights)))]
            picks.append([name, k, idx])
            if depth + 1 < MAX_POOL_DEPTH + 1:
                scan(pool["items"][idx]["text"], visited, picks, depth + 1)

    def segment(start: str, path: list, picks: list) -> dict:
        h = {"nodes": [], "fx": [], "picks": [], "texts": []}
        nid: str | None = start
        while nid is not None:
            n = lg["nodes"][nid]
            h["nodes"].append(nid)
            visited = tuple(path + h["nodes"])
            if n["type"] != "question":
                for e in n["effects"]:
                    h["fx"].append(roll_effect(e))
            text = ""
            if n["type"] != "branch":
                state = picks + h["picks"]
                text = node_text(n, ctx, visited)            # (a variant's if never uses drew)
                scan(text, visited, state)
                for c in n["choices"]:
                    if cond_holds(c.get("if"), ctx, visited):
                        scan(c["label"], visited, state)
                h["picks"] = state[len(picks):]
            h["texts"].append(text)
            if n["type"] == "question":
                break
            now = cx(picks + h["picks"])
            targets, weights = [], []
            for c in n["children"]:
                if cond_holds(c["if"], now, visited) and cond_holds(c.get("guard"), now, visited):
                    targets.append(c["next"])
                elif c["else"] is not None:
                    targets.append(c["else"])
                else:
                    continue
                weights.append(c["weight"])
            if not targets:
                nid = n["else"]
                continue
            nid = targets[roll_index(weights, below(sum(weights)))]
        return h

    path: list[str] = []
    path_texts: list[str] = []
    fx: list[list[int]] = []
    picks: list[list] = []
    seg = segment(lg["start"], path, picks)
    answers = list(answers)
    qi = 0
    chosen: dict[int, int] = {}        # each question's place on the path -> the choice picked
    while True:
        path += seg["nodes"]
        path_texts += seg["texts"]
        fx += seg["fx"]
        picks += seg["picks"]
        last = lg["nodes"][path[-1]]
        if last["type"] != "question":
            break
        visited = tuple(path)
        shown = [i for i, c in enumerate(last["choices"]) if cond_holds(c.get("if"), ctx, visited)]
        segs = {i: segment(last["choices"][i]["next"], path, picks) for i in shown}
        pick = answers[qi]
        qi += 1
        if pick not in segs:
            raise ValueError(f"answer {pick} is not shown at {path[-1]}")
        chosen[len(path) - 1] = pick
        seg = segs[pick]

    # The popups, joined as walk() joins them, then read as the player reads them.
    award = None
    k = 0
    for nid in path:
        for e in lg["nodes"][nid]["effects"] if lg["nodes"][nid]["type"] != "question" else ():
            if e["do"] in ("food", "tech") and e["defer"]:
                award = (e["do"], fx[k][0])
            k += 1
    # 25: each auto_text node's lines after its text, from the rolls (the award its pay_award pays as it stands).
    # Each node's own (award) / (award_unit) is the award as it stands at that node (story_graph.inc cg_group fills
    # each node's text with CG_EXPAND_AWARD as its effects leave the award): fill_award, before the texts join.
    k = 0
    paying = None
    early = {(p[0], p[1]): p[2] for p in picks if p[2] is not None}
    occurrences: list[tuple] = []      # each pool token of the joined texts, in order: its node's amounts

    def note_pools(text: str, ctx: tuple) -> None:
        # the node's drawn pool items take its award and own change (story_graph.inc inlines them per node)
        occurrences.extend(ctx for _key in pool_refs(text))

    def drawn_words(text: str, depth: int = 0) -> str:
        # the node's words with its drawn pool items' (what the engine's award pass inlines): what says_award reads
        out = [text]
        for key in pool_refs(text):
            idx = early.get(key)
            if idx is not None and depth < MAX_POOL_DEPTH and key[0] in lg["pools"]:
                out.append(drawn_words(lg["pools"][key[0]]["items"][idx]["text"], depth + 1))
        return "\n".join(out)

    for at, nid in enumerate(path):
        n = lg["nodes"][nid]
        if n["type"] == "question":
            note_pools(path_texts[at], (paying, None))
            path_texts[at] = fill_award(path_texts[at], paying)
            continue
        lines = []
        said = drawn_words(path_texts[at])
        a2, amount2 = award2_effect(n["effects"]), None
        # 25a: each role's health its last health_change on THIS node took (the roll: no clamp here); the engine
        # keeps nothing from an earlier node (cg_make_effects resets cg_lost for each node)
        lost: dict[str, int] = {}
        for i, e in enumerate(n["effects"]):
            if e["do"] in ("food", "tech") and e["defer"]:
                paying = (e["do"], fx[k][0])
            if i == a2:
                amount2 = fx[k][0]
            who = bindings.get(aliases.get(e.get("role"), e.get("role"))) if e["do"] == "sex_change" else None
            roll = fx[k]
            if e["do"] == "health_change" and roll:
                r = aliases.get(e.get("role"), e.get("role"))
                if e.get("target") is not None or effect_role(e) is None or effect_role(e) in NEW_ROLES:
                    lost.clear()               # a group's change may reach anyone: the engine keeps ITS loss then
                elif e.get("restore"):
                    roll = [restored(lost.pop(r, 0), roll[0])] + list(roll[1:])
                else:
                    lost[r] = -roll[0] if roll[0] < 0 else 0
            # the text says it: the award (says_award), or this node's own change (says_award2)
            if not (e["do"] == "pay_award" and says_award(said)) and not (i == a2 and says_award2(said)):
                lines += auto_line_options(e, game, paying, roll, who.sex if who is not None else None)
            k += 1
        note_pools(path_texts[at], (paying, amount2))                  # its pool items: the same
        path_texts[at] = fill_award(path_texts[at], paying)            # (award): the award as it stands here
        if amount2 is not None:
            path_texts[at] = fill_award2(path_texts[at], amount2)      # (award2): this node's own change
        if n.get("auto_text"):
            path_texts[at] = with_auto_lines(path_texts[at], lines)
    texts: list[str] = []
    titles: list[str] = []             # 14: the title each popup's first page shows
    title = event_title(lg, game, patches)   # 18
    room_after = False                 # the last popup was a question showing 2 to 4 buttons
    seen: tuple = ()
    # The owner (2026-11-16, story_graph.inc cg_choice_title): after a choice the popups that follow take its label
    # as their title until the next choice, unless the node after it has a title of its own; a title node of that
    # part keeps its own.
    choice_title, before = None, None

    def shown_title(t):
        # a chosen label is read as a button reads it (its game words, its names): ("label", raw)
        return ("label", choice_title) if choice_title is not None and t == before else t

    for at, nid in enumerate(path):
        n = lg["nodes"][nid]
        seen = seen + (nid,)
        if at > 0 and lg["nodes"][path[at - 1]]["type"] == "question":
            q = lg["nodes"][path[at - 1]]
            # the choice picked (several may lead to the same node: its own label)
            picked = chosen.get(at - 1)
            label = (q["choices"][picked]["label"] if picked is not None and picked < len(q["choices"])
                     else next((c["label"] for c in q["choices"] if c["next"] == nid), None))
            choice_title = label if label is not None and not n.get("title") else None
            before = title
        if n["type"] == "branch":
            continue
        t = path_texts[at]
        if n["type"] == "popup" and n["popup"] == "append" and texts:
            texts[-1] = texts[-1] + (" " if n["join"] == "space" else "\n") + t if texts[-1] else t
            title = n.get("title") or title
        else:
            texts.append(t)
            if room_after and n["type"] == "popup":
                titles.append(shown_title(title))   # shown in the question's own popup: its title
                title = n.get("title") or title
            else:
                title = n.get("title") or title
                titles.append(shown_title(title))
        room_after = n["type"] == "question" and \
            sum(1 for c in n["choices"] if cond_holds(c.get("if"), ctx, seen)) <= MAX_ANSWERS_V4
    # The owner (2026-11-23): the outcome -- after the last answer (or the whole run, with no question) -- that
    # changes nothing ends with "(no effect)" (story_graph.inc cg_group, cg_part_changes).
    after = max([i + 1 for i, x in enumerate(path) if lg["nodes"][x]["type"] == "question"] or [0])
    if texts and outcome_changes_nothing((lg["nodes"][x] for x in path[after:]), solidarity, heathen_cast):
        texts[-1] = with_no_effect(texts[-1], escaped=True)
    pick_map ={(p[0], p[1]): p[2] for p in picks if p[2] is not None}
    # 33: a count token shows the count's option (1 unless the facts give "count:babies:<n>" / "count:made:<n>")
    counts = {f.split(":")[1]: int(f.split(":")[2]) for f in (facts or ())
              if f.startswith("count:") and f.count(":") == 2 and f.split(":")[2].isdigit()}
    popups = [expand_v6(t, lg, bindings, pick_map, award, game, unicode, aliases, tribe=tribe, counts=counts,
                        occurrences=occurrences)
              for t in texts]

    def choice_shown(label: str) -> str:
        # story_graph.inc cg_title_expand: the label in title case, its names (or pronouns when they do not fit)
        t = title_case(label)
        real = expand_v6(t, lg, bindings, pick_map, None, game, unicode, aliases, tribe=tribe, label=True)
        if title_fits(game, real):
            return real
        return expand_v6(t, lg, bindings, pick_map, None, game, unicode, aliases, tribe=tribe, pronoun_names=True,
                         label=True)

    titles = [choice_shown(t[1]) if isinstance(t, tuple)
              else title_shown(lg, t, game, bindings, aliases, unicode) for t in titles]     # 17
    for i, t in enumerate(titles):
        # story_graph.inc cg_title_wrap: a title wider than the title area is cut at a space where it fits; its rest
        # is the page's first line
        if t and not title_fits(game, t):
            cut = -1
            for k in range(1, len(t)):
                if t[k] == " ":
                    if not title_fits(game, t[:k]):
                        break
                    cut = k
            if cut <= 0:
                cut = len(t) - 1
                while cut > 1 and not title_fits(game, t[:cut]):
                    cut -= 1
                rest = t[cut:]
            else:
                rest = t[cut + 1:]
            titles[i] = t[:cut]
            if i < len(popups):
                popups[i] = rest + "\n" + popups[i]
    labels = []                        # 15: each question's shown buttons, as read
    seen = ()
    for nid in path:
        seen = seen + (nid,)
        n = lg["nodes"][nid]
        if n["type"] == "question":
            labels.append([label_shown(c["label"], lg, bindings, game, aliases, tribe, unicode, pick_map)
                           for c in n["choices"] if cond_holds(c.get("if"), ctx, seen)])
    return {"nodes": path, "fx": fx, "picks": picks, "aliases": aliases, "popups": popups, "titles": titles,
            "labels": labels, "rolls_used": used[0]}


# ---- The chances of every outcome ----------------------------------------------------------------------------------


def default_outcome(effects: list[tuple[str, dict]]) -> str:
    for _, e in effects:
        if e.get("role") == "subject":
            if e["do"] == "kill":
                return "dies"
            if e["do"] == "vanish":
                return "disappears"
            if e["do"] == "die_unrecovered":
                return "dies (body not recovered)"
            if e["do"] == "birth_then_die":
                return "dies (the baby is born)"
            if e["do"] == "status":
                return "becomes a Heathen"
    return "lives"


def award_words(p: History) -> str:
    if p.award is None or not p.paid:
        return "nothing"
    kind, amount, _ = p.award
    if isinstance(amount, tuple):
        return f"+{amount[0]:,} to {amount[1]:,} {UNITS[kind]}"
    return f"+{amount:,} {UNITS[kind]}"


@dataclass
class Row:
    key: str
    words: str
    chance: Fraction
    by_award: dict[str, Fraction]


def chances(g: dict, game: int, patches: Iterable[str] = (), roles: Iterable[str] | None = None,
            facts: frozenset[str] | None = None) -> dict[int | None, dict[str, list[Row]]]:
    """For each question button (None without a question) -- or, when a question is asked after the start
    (version 2), each run of answers ((question, button), ...) -- "ends": each ending's chance out of every time
    those answers are given -- and "outcomes", the "In all" groups, each split by the award paid."""
    bound = frozenset(roles) if roles is not None else frozenset(g["roles"])
    ctx = Context(game, frozenset(patches), bound)
    if g.get("version", 1) >= VERSION_V6:
        bound = with_aliases(g, bound)
        ctx = Context(game, frozenset(patches), bound, default_facts(g, bound) if facts is None else facts)
    out: dict[int | None, dict[str, list[Row]]] = {}
    ends: dict[int | None, dict[str, Row]] = {}
    groups: dict[int | None, dict[str, Row]] = {}
    paths = walk(g, ctx)
    by_answers = any(q != g["start"] for p in paths for q, _b in p.answers)
    for p in paths:
        node = g["nodes"][p.end]
        aw = award_words(p)
        key = (p.answers or None) if by_answers else p.choice
        e = ends.setdefault(key, {}).setdefault(p.end, Row(p.end, node["summary"], Fraction(0), {}))
        e.chance += p.chance
        e.by_award[aw] = e.by_award.get(aw, Fraction(0)) + p.chance
        name = node["outcome"] or default_outcome(p.effects)
        o = groups.setdefault(key, {}).setdefault(name, Row(name, name, Fraction(0), {}))
        o.chance += p.chance
        o.by_award[aw] = o.by_award.get(aw, Fraction(0)) + p.chance
    for choice in ends:
        # Out of every time these answers are given (a later question is reached only on some draws: its keys' rows
        # are taken out of the draws that reach it).  Version 1's buttons already add up to 1.
        total = sum(r.chance for r in ends[choice].values())
        for r in list(ends[choice].values()) + list(groups[choice].values()):
            r.chance /= total
            r.by_award = {k: v / total for k, v in r.by_award.items()}
        out[choice] = {"ends": list(ends[choice].values()), "outcomes": list(groups[choice].values())}
    return out


def percent(f: Fraction) -> str:
    """As the owner writes a chance: 12.5%, 8.33%, 90%, 0.56%."""
    text = f"{float(f * 100):.2f}".rstrip("0").rstrip(".")
    return f"{text}%"


def part_name(g: dict, nid: str) -> str:
    """A part as the author sees it: its name, else its id (a graph saved before parts had names)."""
    n = g.get("nodes", {}).get(nid)
    return (n.get("name") if isinstance(n, dict) else None) or nid


def chances_table(g: dict, game: int, patches: Iterable[str] = (), roles: Iterable[str] | None = None) -> str:
    """The "chances of every outcome" table, as the owner's design file sets it out."""
    lines = [f"{g['title']}: {GAMES[game].name}" + (f", with {', '.join(patches)}" if patches else "")]
    start = g["nodes"][g["start"]]

    def lab(c: dict) -> str:
        """A label with its game words as the game shows them (version 6)."""
        if g.get("version", 1) < VERSION_V6:
            return c["label"]
        return re.sub(r"\{@([A-Za-z0-9_]+)\}", lambda m: g["words"].get(m.group(1), {}).get(str(game), m.group(0)),
                      c["label"])

    for choice, rows in chances(g, game, patches, roles).items():
        lines.append("")
        if choice is None:
            lines.append("THE EVENT")
            out_of = "out of every time the event happens"
        elif isinstance(choice, tuple):
            words = " > ".join(f"{part_name(g, q)} {answer_letter(b)}: {lab(g['nodes'][q]['choices'][b]).upper()}"
                               for q, b in choice)
            lines.append(f"CHOICES {words}")
            out_of = "out of every time these choices are picked"
        else:
            label = lab(start["choices"][choice])
            lines.append(f"CHOICE {answer_letter(choice)}: {label.upper()}")
            out_of = "out of every time this choice is picked"
        lines.append(f"Each ending, {out_of}:")
        for r in rows["ends"]:
            key = part_name(g, r.key)
            name = f"{key} ({r.words})" if r.words else key
            split = ""
            if len(r.by_award) > 1:
                split = "  (" + ", ".join(f"{percent(v)} {k}" for k, v in r.by_award.items()) + ")"
            lines.append(f"  {name} {'.' * max(3, 46 - len(name))} {percent(r.chance)}{split}")
        lines.append("In all:")
        for r in rows["outcomes"]:
            lines.append(f"  {r.words} {'.' * max(3, 46 - len(r.words))} {percent(r.chance)}")
            if len(r.by_award) > 1:
                for k, v in r.by_award.items():
                    words = f"with {k}"
                    lines.append(f"     {words} {'.' * max(3, 43 - len(words))} {percent(v)}")
    return "\n".join(lines)


# ---- The library (the owner, 2026-11-12: the editor lives in the patcher) ------------------------------------------
#
# The patcher's "Custom Island Event Library" window keeps each event as two files, side by side, in the game's save
# folder (not a slot's: an event is played in any village of that game):
#
#     <save folder>\Virtual Villagers Fun Patcher\Custom Island Events\
#         <name>.json   the event as written (this format): what the player edits, keeps and shares
#         <name>.cieg   compiled from it at each save: what the game's companion reads to queue it
#
# A .json is only ever compiled after it passes validate(); a .cieg whose .json is missing, newer, or does not pass
# is never offered in the game.  The in-game editor stays for simple events.

LIBRARY_FOLDER = ("Virtual Villagers Fun Patcher", "Custom Island Events")
GRAPH_SUFFIX = ".json"
BINARY_SUFFIX = ".cieg"


def library_folder(save_folder: str | Path) -> Path:
    return Path(save_folder).joinpath(*LIBRARY_FOLDER)


def library_stem(title: str) -> str:
    """A file name for an event's title: letters, digits, space, - and _ (Windows-safe), at most 64."""
    stem = re.sub(r"[^A-Za-z0-9 _-]+", "", readable_title(title)).strip()[:64].strip()
    return stem or "Custom Island Event"


def save_to_library(g: dict, save_folder: str | Path, stem: str | None = None) -> tuple[Path, Path]:
    """Write a validated graph and its .cieg into the library (each through a .tmp moved over the old file)."""
    folder = library_folder(save_folder)
    folder.mkdir(parents=True, exist_ok=True)
    stem = stem or library_stem(g["title"])
    out = []
    for suffix, payload in ((GRAPH_SUFFIX, (json.dumps(g, indent=2) + "\n").encode("utf-8")),
                            (BINARY_SUFFIX, compile_graph(g))):
        path = folder / (stem + suffix)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(payload)
        tmp.replace(path)
        out.append(path)
    return out[0], out[1]


def read_library(save_folder: str | Path, scrolling: bool = False) -> dict[str, tuple[dict | None, list[str]]]:
    """Every event in the library: stem -> (the graph, or None, and its problems)."""
    out: dict[str, tuple[dict | None, list[str]]] = {}
    folder = library_folder(save_folder)
    for path in sorted(folder.glob("*" + GRAPH_SUFFIX)) if folder.is_dir() else []:
        try:
            g, problems = validate(json.loads(path.read_text(encoding="utf-8")), scrolling)
        except (OSError, ValueError) as e:
            out[path.stem] = (None, [f"cannot be read: {e}"])
            continue
        out[path.stem] = (None if problems else g, problems)
    return out


# ---- Command line --------------------------------------------------------------------------------------------------


def main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Check, compile or show the chances of a branching Custom Island Event.")
    ap.add_argument("command", choices=("validate", "compile", "chances"))
    ap.add_argument("graph")
    ap.add_argument("--out", help="compile: the .cieg to write")
    ap.add_argument("--game", type=int, default=None, help="chances: 1..5 (default: every game the graph lists)")
    ap.add_argument("--scrolling", action="store_true", help="the popups scroll (v1.35.97)")
    a = ap.parse_args(argv)
    try:
        g = load(a.graph, a.scrolling)
    except GraphError as e:
        print("\n".join(e.problems))
        return 1
    if a.command == "validate":
        print("OK")
    elif a.command == "compile":
        out = Path(a.out or Path(a.graph).with_suffix(".cieg"))
        out.write_bytes(compile_graph(g))
        print(out)
    else:
        for game in ([a.game] if a.game else g["games"]):
            print(chances_table(g, game))
            print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
