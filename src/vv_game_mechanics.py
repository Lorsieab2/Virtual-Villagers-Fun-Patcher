"""Game Mechanics (the Tools tab's window, src/vv_game_mechanics_window.py): one save's hidden rules.

For the curious, and read-only: for the tribe chosen in the window, each game's own module
(src/vv_game_mechanics_vv<N>.py) reads the slot's save -- and the patcher's per-save files that
change a rule -- and returns plain-words lines, each a fact of this village (an amount now, the next
time something happens) together with its rule (a rate or an interval at the save's game speed and
techs, and the patcher's patches in the game that change it).  The lines are grouped as GROUPS.

Nothing here writes anything: no save, log, data file or backup is created or changed, so the page
may be read with the game running (it then shows the save as it was last written).

TIME.  Every time is real time.  The games count their own clock in game seconds; at Normal speed a
game second is a real second, at Fast two pass each real second and at Slow 0.6 (the games' speed
value -- 3 Fast, 6 Normal, 10 Slow -- is real seconds per 6 game seconds).  A game rule of N game
seconds therefore takes N * speed / 6 real seconds.  Paused (the speed plus 999) stops the clock.
Every duration, rate and timer on the page names its clock (the owner, 2026-10-27; THE TWO CLOCKS below): the game's
clock (it follows the speed; said "on the game's clock" or as a real-life length at a named speed, never "game time",
which the owner's wording rule of 2026-10-22 bans) or real time (the computer's clock, the same at every speed), and
whether it runs while paused or closed where that matters; the "Time and units" group explains both on every tab.

A GAME'S MODULE is found by name (vv_game_mechanics_vv<N>) and has
    facts(village: Village) -> list[Fact]
It raises nothing for a save it cannot read: it returns a Fact saying what could not be read.

LIVE COUNTDOWNS (the owner, 2026-10-24; docs/game-mechanics-window.md).  A Fact whose moment is a
real time still to come -- a refill, a crop ready, an event that ends -- may carry
    due:      that moment, absolute real time in Unix seconds (work it out from village.now and the
              save's clock), or None;
    due_kind: what happens then, in one word: "refill", "ready", "ends", "due", ... (DUE_KINDS).
The page then shows the moment's date and time and, right after it on the same bullet, a live
countdown -- "24 October 2026, 3:14 PM (in 12 min 03 s)" -- that the window ticks every second from
ONE shared timer, without reading any file again.  At zero it reads "..., due now (refresh to see
the new state)": the game's own state is only known again from the save.  Where the date goes:
  * the text holds DUE ("{due}"): the date and countdown go there, e.g.
        Fact("Refills", f"Honey: 40 of 100; the next refill is {gm.DUE}.", SAVE, due=t, due_kind="refill");
  * otherwise, when the text already holds when(due), the countdown goes right after it;
  * otherwise "<Kind>: <date> (countdown)." is added at the end ("Next refill: ...", "Ready: ...").
A fact whose clock is stopped (the save was written paused, a frozen clock) passes due=None and
keeps its own words ("once unpaused"); it gets no countdown.  render(facts) gives the text as it
reads at `now`; render_live(facts, now) also gives each countdown's place (Countdown) for the window.
A fact with a due is left out of a game's general rules (general()), which have no village.
"""
from __future__ import annotations

import dataclasses
import importlib
import math
import re
import struct
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import patcher_files

TITLE = "Game Mechanics"
# Vital statistics first (the owner, 2026-10-24), then where the page's facts come from, then the village's people
# and clocks (src/vv_game_mechanics_life.py), then the rules.
# Time away (catch-up) right after the sources (the owner, 2026-10-24: the most important topic, near the top).
GROUPS = ("Vital statistics", "Village counts", "Time and units", "Sources", "Time away (catch-up)", "Nursing and pregnancy", "Villager timers", "Village timers", "Food sources", "Refills", "Mushrooms", "Collectibles", "Tech points and effects",
          "Technologies, items and buildings",
          "God powers", "Faith and Heathens", "Food earned", "Tribal Chief: Directing work", "Island events", "Death and graves", "Puzzles",
          "Golden Child", "Hidden villager stats", "Hidden keys, clicks and cheats", "Chance and timers", "Other")
DEATH = "Death and graves"            # src/vv_game_mechanics_death.py
PUZZLES = "Puzzles"
GOLDEN_CHILD = "Golden Child"                 # A New Home only: vv_game_mechanics_vv1.golden_child_facts
# Every fact is a bullet under its heading; a sub-fact (a tree's planting, its fruit, ...) an indented dash under
# the fact before it (the owner, 2026-10-23: "bullet point everything ... for easier legibility").
BULLET, SUB_BULLET = "• ", "    – "
# The label every unverified line carries, in capitals, right beside it (the owner, 2026-10-23), and the
# line at the top of the window that explains it.
UNCONFIRMED = "UNCONFIRMED"
LABEL_NOTE = ("UNCONFIRMED marks anything not yet confirmed by the owner in a game, or verified from the "
              "game's own code as the game itself runs it. Lines without it are values read straight from the "
              "save, or confirmed that way.")
# What lets a line go without the label (the owner, 2026-10-23, binding): a value read straight from the save,
# a rule the owner confirmed in a game, or the time-away clamp and Time Warp verified on the games' own aging
# path.  A rule only emulated in isolation by the research (a spec's VERIFIED) is NOT enough: it is shown
# UNCONFIRMED until its reach from the game's own call paths is shown.
# RUNNING: emulated AND traced from the game's own call paths with inputs the game supplies (a research
# spec's reachability re-check, e.g. The Secret City's addendum 3).
SAVE, OWNER, CLAMP, RUNNING = "save", "owner", "clamp", "running"
# CODE: read from the stock game's own reachable code (the owner, 2026-10-24: "the game's own live, reachable,
# non-dead code" verifies a line), each address cited beside it in the module that writes the line.
CODE = "code"
TRUSTED = frozenset({SAVE, OWNER, CLAMP, RUNNING, CODE})

# The games' speed values (src/vv_save_backup.py, "GAME SPEED"): real seconds per 6 game seconds.
FAST, NORMAL, SLOW = 3, 6, 10
PAUSED = 999
SPEED_NAMES = {FAST: "Fast", NORMAL: "Normal", SLOW: "Slow"}

# The game folder's transparency report lists each patch in the game:
# "- Optional feature: <name> [<id>]" (src/transparency.py); src/vv_move_old_names.py reads the same file.
TRANSPARENCY = ("Virtual Villagers Fun Patcher Files\\VVFP Transparency Log.txt", "VVFP Transparency Log.txt")
_FEATURE = re.compile(r"^- Optional feature: .* \[([a-z0-9_]+)\]\s*$", re.M)

_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December")


@dataclass(frozen=True)
class Fact:
    """One line of the page.  `verified` says what stands behind it: SAVE, OWNER or CLAMP (see TRUSTED) let it
    go without the label; True (a research spec's isolated emulation) or False does not -- it is shown with
    UNCONFIRMED.  A line is unconfirmed unless it says otherwise.  `sub`: shown as a sub-bullet of the fact
    before it.  `due` / `due_kind`: a real moment still to come and what happens then, for the live countdown
    (see LIVE COUNTDOWNS in the module docstring); None when the clock is stopped or there is none."""
    group: str
    text: str
    verified: bool | str = False
    sub: bool = False
    due: float | None = None
    due_kind: str | None = None

    @property
    def confirmed(self) -> bool:
        return self.verified in TRUSTED


@dataclass
class Village:
    """One save slot, read once.  `installed` is the set of the patcher's feature ids in the game
    that writes this save folder, or None when that game's folder (and its report) was not found."""
    folder: Path
    game: int
    slot: int
    save: Path
    data: bytes
    installed: frozenset[str] | None
    now: float                      # the real time the section is shown at (Unix seconds)
    notes: list[str] = field(default_factory=list)
    certain: bool = True            # a patch missing from installed is known to be out (False: only not seen)
    exe: Path | None = None         # the game's executable as found (patch_source), when one was
    general: bool = False           # a game's general rules page (no save): nothing read from a save is shown

    def has(self, feature: str) -> bool | None:
        if self.installed is None:
            return None
        return True if feature in self.installed else (False if self.certain else None)


# ---------------------------------------------------------------------------
# Words
# ---------------------------------------------------------------------------


def when(seconds: float) -> str:
    """A real moment as the owner reads it: "22 October 2026, 3:14 PM" (local time).  A moment past what the
    computer's calendar can show (a village with billions of food lasting millennia) reads "far in the future"
    rather than stopping the page (the owner's New Believers save, 2026-11-08: 1,410,065,491 food)."""
    import time
    if seconds - time.time() >= TEN_YEARS:
        return "10+ years from now"
    try:
        moment = datetime.fromtimestamp(seconds)
    except (OverflowError, OSError, ValueError):
        return "far in the future" if seconds > 0 else "long ago"
    hour = moment.hour % 12 or 12
    return f"{moment.day} {_MONTHS[moment.month - 1]} {moment.year}, {hour}:{moment.minute:02d} " \
           f"{'AM' if moment.hour < 12 else 'PM'}"


# Past this, an estimate says so instead of an exact length or date (the owner, 2026-11-08: "If the food or tech
# points is so high that it's practically never gonna run out in more than ten years, say so instead of giving an
# exact date").
TEN_YEARS = 10 * 365 * 24 * 3600


def duration(seconds: float, exact: bool = False) -> str:
    """A real length of time in words: "3 hours", "1 hour 30 minutes", "45 minutes", "20 seconds" --
    to the minute, or `exact` to the second (a rule like "8 hours 36 minutes 40 seconds"); "10+ years" past
    ten years (the owner: "10+ years")."""
    if seconds >= TEN_YEARS:
        return "10+ years"
    seconds = int(round(seconds))
    if seconds < 60:
        return _plural(seconds, "second")
    if exact and seconds % 60:
        return f"{duration(seconds - seconds % 60)} {_plural(seconds % 60, 'second')}"
    minutes = (seconds + 30) // 60
    days, rest = divmod(minutes, 24 * 60) if minutes > 24 * 60 else (0, minutes)
    hours, minutes = divmod(rest, 60)
    parts = [_plural(n, unit) for n, unit in ((days, "day"), (hours, "hour"), (minutes, "minute")) if n]
    return " ".join(parts)


def about(seconds: float) -> str:
    """"about 3 hours", or "10+ years" past ten years (the sentence then ends with NEVER_NOTE)."""
    return "10+ years" if seconds >= TEN_YEARS else f"about {duration(seconds)}"


def never_note(seconds: float) -> str:
    """" (practically never runs out)" for a supply that lasts 10+ years, else ""."""
    return " (practically never runs out)" if seconds >= TEN_YEARS else ""


def _plural(n: int, unit: str) -> str:
    return f"{n} {unit}" if n == 1 else f"{n} {unit}s"


def speed_base(value: int) -> int:
    """The speed a save runs at once unpaused (the value less 999 while paused)."""
    return value - PAUSED if value >= PAUSED else value


def speed_name(value: int) -> str:
    return SPEED_NAMES.get(speed_base(value), f"speed {speed_base(value)}")


def real_seconds(game_seconds: float, speed: int) -> float:
    """How long `game_seconds` of the game's clock take in real time at `speed` (3, 6 or 10)."""
    return game_seconds * speed_base(speed) / NORMAL


def every(game_seconds: float, speed_value: int) -> str:
    """"every 3 hours on Normal speed" -- or, for a save written paused, "... once unpaused" (the owner,
    2026-10-22: real time only; a game's module also says once that a paused save waits, PAUSED_NOTE)."""
    base = speed_base(speed_value)
    text = f"every {duration(real_seconds(game_seconds, base))} on {speed_name(base)} speed"
    return f"{text} once unpaused" if speed_value >= PAUSED else text


PAUSED_NOTE = "The game was saved paused: nothing refills or grows until it is unpaused."

# THE TWO CLOCKS (the owner, 2026-10-27: "specify game time vs real time").  Every duration, rate, timer, cooldown
# and countdown on the page names its clock, in these words:
#   * game time -- it runs with the game's own clock, so it scales with the speed: its real-life length is given at
#     each speed ("3, 6 or 10 real-life minutes on Fast, Normal or Slow"), or the line points to Time and units
#     (AGES) for ages and age units.  It stands still while the game is paused, and while the game is closed it
#     counts only as far as the line says (time away for ages; some refills catch up in full).
#   * real time -- the computer's clock (time(), GetTickCount): "real-life minutes, the same at every speed", and
#     the line says whether it runs while paused and while the game is closed where that matters.
# tests/test_game_mechanics_time_units.py renders every tab and fails on a line with a time amount and no clock.
# (The page never says "game time": the owner's rule of 2026-10-22 bans "game" + a time unit, so a timer on the
# game's clock is said that way -- "on the game's clock" -- or as a real-life length at a named speed.)
# The clock key has a group of its own, third on every tab (the owner, 2026-10-27), on a save's page and a general one.
TIME_UNITS = "Time and units"
GAME_TIME, REAL_TIME = "the game's clock", "real time"
AGES = "Ages run on the game's clock (see Time and units)."
SAME_EVERY_SPEED = "the same at every speed"
# What names a line's clock (the test pins the same phrasings): game time; a real-life length at a named speed (the
# page's form for game time); real time; or the pointer to Time and units.
CLOCK_WORDS = re.compile(
    r"\bthe game's (?:own )?clock\b|\breal time\b|see Time and units|\bon (Fast|Normal|Slow) speed\b"
    r"|\breal-life\b.*\b(on (Fast|Normal|Slow)\b|Fast, Normal\b|Fast or Normal\b|at (every|any) speed\b"
    r"|whatever the speed\b)"
    r"|\b(on (Fast|Normal|Slow)\b|Fast, Normal\b|Fast or Normal\b|at (every|any) speed\b).*\breal-life\b",
    re.S)
# A villager age or an age-unit count (game time by definition: an age unit is 60 x the speed value real seconds).
AGE_AMOUNT = re.compile(r"\b\d[\d,.]*(?: to \d[\d,.]*)? (?:villager )?years?\b|\bage units?\b|\b\d[\d,.]*-year-olds?\b"
                        r"|\bvillager years?\b")


def with_clock(fact: "Fact") -> "Fact":
    """A line that gives villager ages or age units and names no clock gets the pointer to Time and units (AGES):
    ages and age units are game time on every tab.  Any other time amount names its clock in its own words."""
    text = fact.text
    if not AGE_AMOUNT.search(text) or CLOCK_WORDS.search(text):
        return fact
    text = text.rstrip()
    joined = f"{text} {AGES}" if text.endswith((".", "!", "?", ".\"", "!\"", "?\"")) else f"{text}. {AGES}"
    return dataclasses.replace(fact, text=joined)


def at_speeds(game_seconds: float, exact: bool = False) -> str:
    """A game-time length at each speed: "1 hour 30 minutes on Fast, 3 hours on Normal or 5 hours on Slow"."""
    return (f"{duration(real_seconds(game_seconds, FAST), exact)} on Fast, "
            f"{duration(real_seconds(game_seconds, NORMAL), exact)} on Normal or "
            f"{duration(real_seconds(game_seconds, SLOW), exact)} on Slow")


def game_time(game_seconds: float, exact: bool = False) -> str:
    """The game's-clock tag for a length given at one speed: "(on the game's clock: 1 hour 30 minutes on Fast, 3
    hours on Normal or 5 hours on Slow of real-life play)"."""
    return f"(on the game's clock: {at_speeds(game_seconds, exact)} of real-life play)"


def time_units_lines(group: str, speed_value: int, verified_clocks: bool | str = CLAMP,
                     verified_units: bool | str = OWNER) -> list["Fact"]:
    """The page's clock key, on every tab (a save's Vital statistics, a general page's): what real time and game
    time mean, then the villagers' own units at the save's speed."""
    speed = speed_base(speed_value)
    unit = real_seconds(360, speed)
    return [
        Fact(group, (
            "Time and units: every date and countdown on this page is real-life time (the clock on the wall), and "
            "each timer names the clock it runs on. A timer on the game's clock follows the speed (Fast runs it "
            "twice as fast as Normal, Slow at 0.6 times); it stands still while the game is paused, and while the "
            "game is closed it counts only as far as time away counts (see Time away (catch-up)) unless the line "
            f"says otherwise. Real time is the computer's clock: real-life minutes, {SAME_EVERY_SPEED}; each such "
            "line says whether it runs while the game is paused or closed."),
            verified_clocks),
        Fact(group, (
            f"Age units: the villagers' ages count in age units, on the game's clock: an age unit is 3, 6 or 10 "
            f"real-life minutes on Fast, Normal or Slow speed ({duration(unit)} now, on {speed_name(speed)}). A "
            f"villager year is 20 age units: 1 hour, 2 hours or 3 hours 20 minutes of real-life play on Fast, Normal "
            f"or Slow ({duration(20 * unit)} now). Every age, villager year and age unit on this page runs on the "
            "game's clock. Villagers work from 14 villager years (280 age units) and can have children from 18 "
            "(360)."), verified_units, sub=True)]
# The owner (2026-10-24), The Lost Children to New Believers: the fire burns down while the game is closed when the
# save was left unpaused, and not when it was saved paused.
FIRE_CLOSED = ("While the game is closed the fire keeps burning down if the save was left unpaused; saved paused, "
               "it does not burn down until the game is unpaused.")
# The owner (2026-10-24), the same four games: the fire runs out only when its timer expires; rain and the weather
# never touch it (an earlier line said rain and the Omen stopped it being lit: false).
FIRE_OUT = "The fire goes out when its timer runs out; rain and the weather do not affect it."

# The autosave (the owner, 2026-10-25: "Games autosave"), read in each stock exe (2026-10-25): the same
# 600-second check in all five, (check -> the save writer, the field the next autosave time is kept in):
#   VV1 0x41BFC0 -> 0x41BF70, [0xADEC]; VV2 0x424C40 -> 0x424C00, [0x305AC]; VV3 0x427DD0 -> 0x427D90,
#   [0x12FD0]; VV4 0x41F1A0 -> 0x41F160, [0x171C0]; VV5 0x424660 -> 0x424620, [0x17E34].
# The check: when time() (VV1 0x401E10, VV2 0x401EA0, VV3 0x401ED0, VV4 0x402150, VV5 0x402100 -- the C
# library's time(), the computer's clock in whole seconds) has reached the kept time, it sets it to time() + 600
# (0x258) and runs the save writer.  The program's start-up sets the first one 600 seconds on (VV1 0x41D484,
# VV2 0x426610, VV3 0x428B1B, VV4 0x41FE26, VV5 0x425913).  The check is the last step of the game object's
# per-frame update (its vtable slot 0x1C: VV1 0x41B350 at 0x41B8BD, VV2 0x423D70 at 0x424394, VV3 0x427720 at
# 0x427B40, VV4 0x41E640 at 0x41EB52, VV5 0x423AF0 at 0x424002), which the main loop (VV1 0x402690) runs
# with the frame's drawing on every pass while the program is open; VV3 to VV5 skip it only while the start-up
# loading screen is still on its first six steps.  No speed or pause test: real-life time.  The writer is the
# one the menus' quit paths call (VV1 0x413635, 0x41418D): the slot list (slot 0), then, with a slot chosen,
# the slot's save and its slot + 20 copy.  (An earlier VV1 line said the check came only at a screen switch:
# the function is the per-frame update, not a screen switch.)


def autosave_line(game: int) -> str:
    """The autosave, the same in all five games (`game` kept for the callers), in each Chance and timers group.  The
    files are named by their endings: the start of each name is the game's title (src/vv_tribe_rename.py)."""
    return ("Autosave: while the game is open it checks the computer's clock on every frame, and once 10 real-life "
            "minutes have passed since the program started or since its last autosave it saves: the slot list (the "
            "save file ending \"0.ldw\") and, once a village has been chosen, that village's save (ending "
            "\"<slot>.ldw\") and its second copy (ending \"2<slot>.ldw\"). The 10 minutes are real-life time at every "
            "speed, so they "
            "count while the game is paused too. Quitting normally saves the same files; closing the game any other "
            "way (a crash, ending the program) loses only what happened since the last autosave.")


SAVES_WHEN = ("when it is closed normally and every 10 real-life minutes by its autosave (real time, the same at every "
              "speed, paused too; see Chance and timers)")

# Every patcher Time Warp (the Origins upgrade, and each step of Choose Time Skip Amount) moves the game's clock
# on by moving the clock's start (its epoch) back by the warp's real-life seconds (native/vv1_origins_icons
# vv1_time_warp_apply, vv2_origins_icons, vv3_full_mastery_candidate, vv4_origins_icons, vv5_task9_origins).
# Every moment the save keeps on that clock (the village's start, a puzzle's completion, a timer) is dated from
# the clock's start, so one kept BEFORE a warp comes out earlier than its real moment by every warp made after
# it, and the save keeps no count of the warps (no field, no log), so the real moment cannot be worked back.
# What is dated after the last warp, the last save, and timers still to come are right.
WARP_IDS = {game: (f"vv{game}_enable_origins_exclusive_features", f"vv{game}_story_cheat_upgrades")
            for game in range(1, 6)}


def warp_dates_note(village: "Village", group: str, what: str) -> "Fact | None":
    """What `what` (the start date, the puzzle dates) means when the patcher's Time Warp may be in the game; None
    when it is known not to be (then every date is real)."""
    states = [village.has(feature) for feature in WARP_IDS.get(village.game, ())]
    if village.general or not states or all(state is False for state in states):
        return None
    which = ("This game has the patcher's Time Warp" if any(state is True for state in states)
             else f"If this game has the patcher's Time Warp (whether it does could not be told; {BROWSE_HINT})")
    # Each warp moves the clock on by moving the clock's start (its epoch) back (WARP_IDS above).
    return Fact(group, (
        f"{which}: {what} counted from the start of the save's clock, and each Time Warp (and each step of Choose "
        "Time Skip Amount) moves that start back by its real-life length (12 hours on Fast or Normal, 10 on Slow). "
        "So a date from "
        "before a Time Warp reads earlier than it really was, by the total length of the Time Warps made after it; "
        "the save keeps no count of them, so the real date cannot be worked out. Dates after the last Time Warp, "
        "the last save and the timers still to come are real."), CODE)


# ---------------------------------------------------------------------------
# Time away (catch-up)
# ---------------------------------------------------------------------------

# How much time away each game counts, per game -- ONLY figures verified by emulating the game's own
# clamp (the coordinator's clamp verification; the research specs disagreed): {"full": {speed: real
# seconds counted in full}, "band_end": real seconds, "band": counted in the band, "over": counted past
# it}.  A game not listed here shows that its limits are not yet confirmed, never a guessed figure.
#
# VERIFIED (2026-10-23, the coordinator's emulation of each game's own clamp, identical in all five):
# pending += away; over 86,400 s it becomes 86,400 and the speed band is skipped; otherwise Fast keeps
# up to 38,200 s else 31,000, Normal at most 31,000, Slow up to 23,800 s else 31,000; paused gives 0.
_VERIFIED_AWAY = {"full": {FAST: 38_200, NORMAL: 31_000, SLOW: 23_800}, "band_end": 86_400, "band": 31_000,
                  "over": 86_400}
AWAY_LIMITS: dict[int, dict] = {game: _VERIFIED_AWAY for game in range(1, 6)}
TIME_AWAY = "Time away (catch-up)"            # its game lines: src/vv_game_mechanics_catchup.py
# The Origins Time Warp (every game, verified the same way): years credited per warp, by speed.  The
# patcher's Expanded warps differ and are not shown until the owner settles them.
TIME_WARP_YEARS = {FAST: 12, NORMAL: 6, SLOW: 3}


def time_warp_line(speed_value: int) -> Fact:
    speed = speed_base(speed_value)
    return Fact(TIME_AWAY, (
        f"Time Warp (the Origins upgrade): each one gives the villagers {TIME_WARP_YEARS[speed]} years on "
        f"{speed_name(speed)} speed (12 on Fast, 6 on Normal, 3 on Slow), past the time-away limits; not while "
        "paused."), CLAMP)


def old_age_line(thresholds: str, hundred: str, extra: str = "", who: str = "villager") -> Fact:
    """The verified old-age rule (2026-10-23, all five games, emulated and checked against the owner's logs):
    a death roll at each whole year past the threshold in the hidden processed age.  The processed age is stepped
    up to the age inside one update (each game's life loop repeats until no one is behind: VV1 0x42F15C, VV2
    0x43C0B5, VV3 0x4605CE, VV4 0x468B09, VV5 0x47336A; src/vv_game_mechanics_catchup.py).  The one full copy:
    Chances points here (the roll's rand(100) sites, VV1 0x42EEBC, VV2 0x43BDA5, VV3 0x4602F9, VV4 0x46873F, VV5
    0x47300A, stay in each game's chances table).  `hundred`: the ages the chance reaches 100%."""
    import vv_game_mechanics_chances as chances
    odds = "; ".join(f"{years} year{'s' if years > 1 else ''} over {chances.chance(chances.below(100, 10 * years))}"
                     for years in (1, 2, 5, 7))
    return Fact(DEATH, (
        f"Old age: on each birthday past {thresholds}, a death roll: the {who} dies when a roll of 0 to 99 is under "
        f"10 x the years over, so the chance is 10% for each year over ({odds}; 100% from 10 years over, at "
        f"{hundred}). A birthday comes every 20 age units: 1 real-life hour on Fast, 2 on Normal, 3 real-life hours "
        "20 minutes on Slow. After time away every missed birthday still gets its roll: the age shown in the game, "
        "logs and graves jumps at once, and a hidden second age (the processed age, which the roll follows) catches "
        "up to it one age unit at a time in that same update, before the village is drawn again."
        + (f" {extra}" if extra else "")), RUNNING)


HIDDEN = "Hidden villager stats"
# How a villager gets its head and body (src/vv_game_mechanics_genetics.py, the owner 2026-10-24), shown right
# after the hidden villager stats.
GENETICS = "Genetics"
GROUPS = GROUPS[:GROUPS.index(HIDDEN) + 1] + (GENETICS,) + GROUPS[GROUPS.index(HIDDEN) + 1:]


def genetics_facts(village: "Village") -> list[Fact]:
    """The Genetics group for `village` (found by name, as each game's module is)."""
    return list(importlib.import_module("vv_game_mechanics_genetics").facts(village))


# Every random roll with its exact odds (src/vv_game_mechanics_chances.py, the owner 2026-10-24), shown just before
# the general "Chance and timers".
CHANCES_GROUPS = ("Chances", "Births and gender")
GROUPS = GROUPS[:GROUPS.index("Chance and timers")] + CHANCES_GROUPS + GROUPS[GROUPS.index("Chance and timers"):]


# What the babies being carried count toward (src/vv_game_mechanics_carried.py, the owner 2026-11-18), right after
# the mothers themselves.
CARRIED = "Babies being carried"
GROUPS = GROUPS[:GROUPS.index("Nursing and pregnancy") + 1] + (CARRIED,) + GROUPS[GROUPS.index("Nursing and pregnancy") + 1:]


def carried_facts(village: "Village") -> list[Fact]:
    """The Babies being carried group for `village` (found by name)."""
    return list(importlib.import_module("vv_game_mechanics_carried").facts(village))


# How a villager picks a job and The Tree of Life's / New Believers' "untrained" mark
# (src/vv_game_mechanics_training.py, the owner 2026-11-18), just before the hidden villager stats.
TRAINING = "Jobs and training"
GROUPS = GROUPS[:GROUPS.index(HIDDEN)] + (TRAINING,) + GROUPS[GROUPS.index(HIDDEN):]


# Every villager one by one -- health in every game; New Believers' Faith, and each Heathen as fully as a believer
# with their mask, role and preaching wait (src/vv_game_mechanics_villagers.py, the owner 2026-11-26) -- right after
# the villager timers.
VILLAGERS = "Villagers"
GROUPS = GROUPS[:GROUPS.index("Villager timers") + 1] + (VILLAGERS,) + GROUPS[GROUPS.index("Villager timers") + 1:]


def training_facts(village: "Village") -> list[Fact]:
    """The Jobs and training group for `village` (found by name)."""
    return list(importlib.import_module("vv_game_mechanics_training").facts(village))


def chances_facts(village: "Village") -> list[Fact]:
    """The Chances and Births and gender groups for `village` (found by name)."""
    return list(importlib.import_module("vv_game_mechanics_chances").facts(village))


def farmers_facts(village: "Village") -> list[Fact]:
    """The measured farming trips (src/vv_game_mechanics_farmers.py), in the Food earned group."""
    farmers = importlib.import_module("vv_game_mechanics_farmers")
    return [Fact(farmers.GROUP, text, basis, sub) for text, basis, sub in farmers.rule_facts(village.game)]


def catchup_facts(village: "Village") -> list[Fact]:
    """The game's own Time away (catch-up) lines (src/vv_game_mechanics_catchup.py, found by name)."""
    return list(importlib.import_module("vv_game_mechanics_catchup").facts(village))


def starvation_lines(village: "Village", delta: int, basis: str, totem_colour: bool = False) -> list[Fact]:
    """Each living villager's hidden starvation number (a value the game rolls at creation and keeps in the
    save, `delta` bytes before the villager's name in its record) and what it means for them: a multiple of
    6 loses health on every age unit without food, any other escapes 24% of them (never on Hard); an odd one
    at 20 health or less regains 1 after the loss 31% of the time.  Read only."""
    try:
        import vv_last_names
        roster = vv_last_names.living(village.folder, village.game, village.slot)
    except Exception:  # noqa: BLE001 -- a villager table that cannot be read gives no per-villager lines
        return []
    out = []
    for villager in roster:
        if not 0 <= villager.at - delta <= len(village.data) - 4:
            continue
        number = struct.unpack_from("<i", village.data, villager.at - delta)[0]
        words = ("loses 1 health every age unit" if number % 6 == 0 else
                 "escapes the 1-health loss on 24% of age units (never on Hard)")
        if number % 2:
            words += "; at 20 health or less, regains 1 after a loss 31% of the time"
        colour = f" (totem colour {number % 8})" if totem_colour else ""
        out.append(Fact(HIDDEN, f"{villager.name}: hidden number {number}{colour}. With no food it {words}.", basis))
    return out


def counted_away(game: int, seconds: float, speed: int) -> float | None:
    """How much of `seconds` away `game` counts at `speed`, or None while its limits are not confirmed."""
    limits = AWAY_LIMITS.get(game)
    if limits is None:
        return None
    seconds = max(0.0, seconds)
    if seconds <= limits["full"].get(speed, limits["full"][NORMAL]):
        return seconds
    return limits["band"] if seconds <= limits["band_end"] else limits["over"]


def hours_days_years(seconds: float) -> str:
    """A real-time span as hours, then days, then years (the owner, 2026-11-19: "hours, then days, years etc."):
    "547.6 hours = 22.8 days", and "= 1.2 years" once it is a year or more."""
    seconds = max(0.0, seconds)
    hours = seconds / 3600
    days = hours / 24
    text = f"{hours:,.1f} hours = {days:,.1f} days"
    if days >= 365.25:
        text += f" = {days / 365.25:,.1f} years"
    return text


def time_away(village: "Village", last: float, speed_value: int, paused_words: str,
              unit_seconds: float | None = None) -> list[Fact]:
    """The time-away lines every game shares: when the save was last played, its speed or pause, how much
    of the time since then would count if it were opened now, and the rule -- the rule only from
    AWAY_LIMITS.  `unit_seconds`: a year's real length at this speed, to say the counted time in years."""
    speed = speed_base(speed_value)
    paused = speed_value >= PAUSED
    out = [Fact(TIME_AWAY, f"Last saved: {when(last)}, " + ("paused." if paused else f"on {speed_name(speed)} speed."),
                SAVE)]
    limits = AWAY_LIMITS.get(village.game)
    if paused:
        out.append(Fact(TIME_AWAY, paused_words))
    else:
        away = max(0.0, village.now - last)
        counted = counted_away(village.game, away, speed)
        if counted is None:
            out.append(Fact(TIME_AWAY, f"Time since then: {duration(away)} of real time. How much of it the game counts when the "
                                       "village is next played is not yet confirmed."))
        else:
            years = f" ({counted / unit_seconds:.1f} years of the villagers' lives)" if unit_seconds and counted else ""
            out.append(Fact(TIME_AWAY, f"If it were played now: {duration(away)} of real time away, of which {duration(counted)} "
                                       f"counts{years}.", CLAMP))
    if limits is None:
        return out
    full = limits["full"].get(speed, limits["full"][NORMAL])
    band, band_end, over = limits["band"], limits["band_end"], limits["over"]
    if full == band:
        rule = f"from then up to {duration(band_end)} it counts as that"
    else:
        rule = (f"from then up to {duration(band_end)} it counts as {duration(band, exact=True)}"
                + (" (more than the time away, while that is under it)" if band > full else ""))
    out.append(Fact(TIME_AWAY, (
        f"Time away limits on {speed_name(speed)} speed: up to {duration(full, exact=True)} closed counts in full; "
        f"{rule}; longer counts as {duration(over)}"
        + (f" ({over / unit_seconds:g} villager years on {speed_name(speed)} speed)" if unit_seconds else "")
        + ", however long the game was closed. A save left paused gets none."), CLAMP))
    return out


# ---------------------------------------------------------------------------
# The later games' game clock, and dating its past times
# ---------------------------------------------------------------------------


@dataclass
class GameClock:
    """The game clock of The Secret City, The Tree of Life and New Believers (VV3 0x5825D4, VV4 0x4D6F18, VV5
    0x51D490; each saved with the village): the rate (the speed; 0 while paused), the speed before a pause, the
    wall base and the game base.  Its "now" is game base + (wall now - wall base) * 6 / rate, so a game second
    G from the game base on is the real moment
        epoch + wall base + (G - game base) * speed / 6.
    The base is reset at every speed change or pause (VV3 0x426630); the save keeps only the last one, so a
    game second BEFORE it cannot be dated: the speeds, pauses and closed spells between are not kept.  What
    the save does establish is how far into the village it was -- a new village starts the clock at game
    second 0 (VV3 0x4264F0 from 0x427FE2, VV4 0x41DA70 from 0x41F252, VV5 0x41EC90 from 0x424747) -- and that
    it was before the base.  `created`: the village's start (Unix seconds), or None when the save has none."""
    rate: int
    before: int
    wall: int
    base: int
    epoch: int                      # the clock's wall origin (Unix seconds)
    speed: int                      # the save's speed value (3/6/10, +999 paused)
    created: float | None = None

    @property
    def paused(self) -> bool:
        return self.speed >= PAUSED

    @property
    def frozen(self) -> bool:
        """Saved stopped (paused, or a rate of 0): no time passes while the game is closed."""
        return self.rate == 0 or self.paused

    @property
    def runs_at(self) -> int:
        for value in (speed_base(self.speed), self.rate, self.before):
            if value in SPEED_NAMES:
                return value
        return NORMAL

    def real(self, game_seconds: int) -> float:
        """The real moment of a game second at or after the base (later ones at the save's speed)."""
        return self.epoch + self.wall + (game_seconds - self.base) * self.runs_at / NORMAL

    def game_now(self, now: float) -> int:
        if self.frozen:
            return self.base
        return self.base + int(max(0.0, now - self.epoch - self.wall) * NORMAL / self.runs_at)

    @property
    def restarted(self) -> float:
        """The real moment of the base: the earliest one the save can date."""
        return self.epoch + self.wall

    def dated(self, game_seconds: int) -> bool:
        return game_seconds >= self.base

    def moment(self, game_seconds: int, at: bool = False) -> str:
        """A game second in words: its real date ("at ..." with `at`) when the save can date it, otherwise how
        far into the village it was and that it was before the base -- never a date worked back."""
        if self.dated(game_seconds):
            return ("at " if at else "") + when(self.real(game_seconds))
        # Real time only (the owner, 2026-10-22): the clock's count, as the Ash Key line gives it, on Normal speed.
        started = f"started {when(self.created)}; " if self.created is not None else ""
        return (f"{'when ' if at else ''}the village was {duration(max(0, game_seconds), exact=True)} old, counted on "
                f"Normal speed ({started}the save keeps no real date before {when(self.restarted)})")


def later_clock(data: bytes, at: int, epoch: int, speed: int, created_wall: int | None) -> GameClock:
    """The saved clock at `at` (four int32: rate, before, wall base, game base), with the village's start
    `created_wall` (wall seconds from `epoch`, the statistics block's first field) when it is one."""
    rate, before, wall, base = struct.unpack_from("<4i", data, at)
    # (A new village's start is written just after its clock starts, so it may be a little after the wall base.)
    created = epoch + created_wall if created_wall is not None and created_wall > 0 else None
    return GameClock(rate, before, wall, base, epoch, speed, created)


def started_line(created: float | None) -> Fact:
    """The village's start, read from the save (the statistics block's first field, which the game sets when the
    village is made and its Real Hours Played counts from)."""
    if created is None:
        return Fact("Other", "When the village was started is not in this save.", SAVE)
    return Fact("Other", f"The village was started at {when(created)}.", SAVE)


def later_puzzle_lines(names: dict[int, str], entry, threshold: dict[int, int], clock: GameClock,
                       total: str = "") -> list[Fact]:
    """One line for each named puzzle of a later game: solved, and when (the time the game's own Advance stamps,
    on the game clock), or not yet solved.  `entry(id)` -> (progress, solve time); solved is the game's own test,
    progress >= the threshold the puzzle registers with."""
    out = []
    solved = 0
    for pid, name in names.items():
        progress, stamp = entry(pid)
        if progress >= threshold[pid]:
            solved += 1
            if stamp <= 0:
                when_words = "solved (the game kept no time for it)"
            elif stamp > clock.base + MAX_AHEAD:     # far past the clock's base: not a time it wrote
                when_words = f"solved (the time the save holds for it, {stamp:,}, is not one the game's clock reached)"
            else:
                when_words = f"solved {clock.moment(stamp, at=True)}"
            out.append(Fact(PUZZLES, f"{name}: {when_words}.", SAVE))
        else:
            out.append(Fact(PUZZLES, f"{name}: not yet solved.", SAVE))
    out.insert(0, Fact(PUZZLES, f"Puzzles solved: {solved} of {len(names)}{total}.", SAVE))
    return out


MAX_HOURS = 24 * 365 * 100                 # a century of play: any recorded time past it is not a real one
MAX_AHEAD = 2 * 366 * 86_400               # a year on Fast past the clock's base: a stamp later is not a real one


def hours_puzzle_lines(names: list[str], solved, hours, created: float | None,
                       verified: bool | str = False) -> list[Fact]:
    """A New Home's and The Lost Children's puzzles: a solved flag and the whole hours since the village was
    started that its completion writes (the Puzzles screen's "Completed in N hours"; at least 1 in The Lost
    Children), so the moment is known to within the hour.  `verified`: what stands behind a solved puzzle's line (A New
    Home passes CODE: its completion stamps were read in the stock exe)."""
    out = []
    count = 0
    for n, name in enumerate(names):
        if not solved(n):
            out.append(Fact(PUZZLES, f"{name}: not yet solved.", SAVE))
            continue
        count += 1
        h = hours(n)
        if h <= 0:
            words = "solved (the game kept no time for it)"
        elif h > MAX_HOURS:                  # a value no completion writes: shown, never turned into a date
            words = f"solved (the hours the save holds for it, {h:,}, are not a possible time)"
        elif h == 1:                     # 0 and 1 whole hours are both written as 1
            words = "solved within 2 hours of the village's start" + (
                f", by {when(created + 7200)}" if created is not None else "")
        elif created is None:
            words = f"solved {h} hours after the village was started"
        else:
            words = (f"solved {h} hours after the village was started: between {when(created + h * 3600)} "
                     f"and {when(created + (h + 1) * 3600)}")
        if 0 < h <= MAX_HOURS:
            # VV1 0x402F70 and VV2 0x403200 count the computer's seconds from the save's base (time()), so the hours
            # are real time and run on while the game is paused or closed.
            words += " (real time: whole real-life hours, the same at every speed, counted while paused or closed too)"
        out.append(Fact(PUZZLES, f"{name}: {words}.", verified))
    out.insert(0, Fact(PUZZLES, f"Puzzles solved: {count} of {len(names)}.", SAVE))
    return out


# ---------------------------------------------------------------------------
# The patches in the game
# ---------------------------------------------------------------------------


def feature_name(feature: str) -> str:
    """A patch's name as the patcher shows it (data/builds.json, then the feature manifests
    data/*_feature.json), or its id when it is in neither."""
    global _NAMES
    if _NAMES is None:
        import json
        data_folder = Path(__file__).resolve().parents[1] / "data"
        names: dict[str, str] = {}
        for path in sorted(data_folder.glob("*_feature.json")) + [data_folder / "builds.json"]:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            entries = data.get("fun_patches", []) if path.name == "builds.json" else [data]
            names.update({entry["id"]: entry["name"] for entry in entries
                          if isinstance(entry, dict) and "id" in entry and "name" in entry})
        _NAMES = names
    return _NAMES.get(feature, feature)


_NAMES: dict[str, str] | None = None


# The 0.1x-10x sliders (src/vv_fun_patcher.py RUNTIME_SLIDERS; the owner, 2026-11-17): where each one's line goes,
# its row suffix, its number's file beside its companion, and what N does in plain words.
SLIDER_LINES = (
    ("Mushrooms", "_collectible_frequency", "VVFP Collectible Frequency.txt",
     "mushrooms{collectibles} appear on their own {n} times as often as in the normal game: each of the game's "
     "appearance rolls passes {n} times as often (every time, once that reaches it)"),
    ("Food sources", "_food_gain", "VVFP Food Gain.txt",
     "each food source gives {n} times its normal food (on average: the rest of a whole food is a chance); what the "
     "source itself loses, island events, rewards and purchases are the game's own (the Golden Child's gift and the "
     "chief's food grant are food sources here)"),
    ("Tech points and effects", "_tech_gain", "VVFP Tech Gain.txt",
     "research brings {n} times its normal tech points (on average: the rest of a whole point is a chance), with "
     "every research bonus counted first; island events, duplicate collectibles and rewards are the game's own"),
    ("Tech points and effects", "_skill_success", "VVFP Skill Success.txt",
     "each skill check at work passes {n} times as often as in the normal game (every time, once that reaches it); "
     "what a pass gives is the game's own"),
    ("Nursing and pregnancy", "_age_speed", "VVFP Age Speed.txt",
     "villagers' age clock runs {n} times as fast: growing up, old age, pregnancy, nursing, eating, health and "
     "sickness all come {n} times as soon in real time (the ages are the game's own); the countdowns on this page "
     "count at the normal speed"),
    # The owner, 2026-11-25 (v1.35.101): The Secret City, The Tree of Life and New Believers only.
    ("Village timers", "_weather_frequency", "VVFP Weather Frequency.txt",
     "the weather changes on its own {n} times as often: every natural spell of weather lasts its normal length "
     "divided by {n} (never under 1 second), so the weather lengths given on this page are divided by {n} too; "
     "weather an island event or a God Power brings lasts as in the normal game, which kind comes next is the "
     "game's own, and rain and storms still build up their strength 5 points every 6 seconds"),
    # The owner, 2026-11-25 (v1.35.101): New Believers only.
    ("Tech points and effects", "_divine_energy_gain", "VVFP Divine Energy Gain.txt",
     "the believers earn {n} times their normal Divine Energy (on average: the rest of a whole point is a chance): "
     "each believer's every age unit and Honoring's, with Devotion counted first; the cap, the God Powers' costs, a "
     "new village's 50, relics found again and island events are the game's own"),
)


def slider_number(village: "Village", file_name: str) -> int | float | None:
    """The N a 0.1x-10x slider's file holds (beside its companion, in the patcher's folder next to the game's exe),
    read as the companion reads it (native/shared/multiplier_choice.h): 0.1 to 10 in tenths, 1 with no number; an
    int when whole; None when the exe is not known or the file cannot be read."""
    exe = getattr(village, "exe", None)
    if exe is None:
        return None
    try:
        raw = (Path(exe).parent / patcher_files.PATCHER_FILES_FOLDER / file_name).read_bytes()[:15]
    except OSError:
        return None
    text = raw.decode("ascii", "replace").lstrip(" \t")
    digits = ""
    for ch in text:
        if not ("0" <= ch <= "9"):
            break
        digits += ch
    rest = text[len(digits):]
    tenth = rest[1] if rest[:1] == "." and rest[1:2].isdigit() and rest[1:2].isascii() else ""
    if not digits and not tenth:
        return 1
    tenths = max(1, min(100, int(digits[:6] or "0") * 10 + int(tenth or "0")))
    return tenths // 10 if tenths % 10 == 0 else tenths / 10


def slider_facts(village: "Village") -> list[Fact]:
    """One line for each 0.1x-10x slider whose row is in the game: the number it is set to, then what it does."""
    out = []
    for group, suffix, file_name, words in SLIDER_LINES:
        feature = f"vv{village.game}{suffix}"
        if not village.has(feature):
            continue
        n = slider_number(village, file_name)
        collectibles = "" if village.game == 1 else " and collectibles"
        if n is None:
            effect = (words.format(n="N", collectibles=collectibles)
                      + ", N the number set on its slider (0.1 to 10)")
        elif n == 1:
            effect = "its slider is at 1, the middle, so the game is the normal game here"
        else:
            # The slider's label (the owner, 2026-11-17: "-10 to 10"): below 1, minus what it divides by.
            divisor = round(1 / n, 1)
            label = n if n >= 1 else "-" + (str(int(divisor)) if divisor == int(divisor) else f"{divisor:g}")
            effect = f"its slider is at {label}: " + words.format(n=n, collectibles=collectibles)
        out.append(Fact(group, patch_words(village, feature, effect)))
    return out


def feature_ids(prefix: str) -> list[str]:
    """Every patch id the patcher knows that starts with `prefix` (for example "vv3_")."""
    feature_name("")
    return sorted(fid for fid in (_NAMES or {}) if fid.startswith(prefix))


def golden_line(feature: str, wait: str) -> str:
    """The Super-Secret Golden Mushroom's facts, for the Game Mechanics page only and only when the patch is in
    the game (the owner, 2026-10-23; everywhere else it stays a secret).  From the patch itself: the kind roll
    (native/vvfp_golden_mushroom kind_roll; The Lost Children's own row) is two draws of the game's raw C rand,
    each a multiple of 1000 out of 0..31999 -- 1 in 1,000,000 -- made only on the random mushroom spawn, and the
    pickup gives 100 food through the game's own mushroom award (tests/test_super_secret_golden_mushroom.py)."""
    return (f"The patcher's \"{feature_name(feature)}\" is in the game: 1 in 1,000,000 of the random brown or red "
            "mushrooms is a gold Golden Mushroom instead, worth 100 food. It never comes from anything else, and it "
            f"counts as a mushroom. At this game's mushroom rate one appears on average once in {wait}.")


GOLDEN_ODDS = 1_000_000                    # 1 in 1,000,000 random brown or red mushrooms (golden_line)
PLAYTHROUGH_DAYS = 7                       # the owner's full playthrough: 7 real-life days of play (2026-10-24)
REAL_YEAR_HOURS = 365.25 * 24


def golden_wait(per_hour: float) -> dict[str, float]:
    """The Golden Mushroom's expected wait at `per_hour` random mushrooms an hour of real-life play: the hours and
    years on average, the playthroughs (of PLAYTHROUGH_DAYS real-life days of play) on average, and the playthroughs
    for a 50% and a 95% chance of having seen at least one (ln 2 and ln 20 times the average: the chance of none in
    n playthroughs is exp(-n / average))."""
    hours = GOLDEN_ODDS / per_hour
    average = hours / (PLAYTHROUGH_DAYS * 24)
    return {"hours": hours, "years": hours / REAL_YEAR_HOURS, "playthroughs": average,
            "half": math.log(2) * average, "most": math.log(20) * average}


def rounded(value: float) -> str:
    """A count rounded sensibly: one decimal under 10, whole numbers to 1,000, three significant figures past it."""
    if value < 10:
        return f"{value:.1f}"
    if value < 1000:
        return f"{round(value):,}"
    digits = len(str(int(value))) - 3
    return f"{int(round(value, -digits)):,}"


def golden_lines(feature: str, per_hour: float, speed_value: int, rate_words: str, group: str = "Mushrooms",
                 even_paused: bool = False) -> list[Fact]:
    """The Super-Secret Golden Mushroom's facts (golden_line), then -- as estimates, since they depend on how long the
    game is played -- how long one takes to appear in real-life time at this game's mushroom rate (`per_hour` random
    mushrooms an hour of real-life play; `rate_words` says where it comes from) and how many playthroughs that is.
    `even_paused`: the game's mushrooms appear while it is paused too (A New Home)."""
    wait = golden_wait(per_hour)
    speed = speed_name(speed_value)
    if even_paused:
        playing = "the game open, paused or not: this game's mushrooms appear even while paused"
        paused = ""
    else:
        playing = "the game open and running, not paused"
        paused = " (the save was written paused; this is once it is unpaused)" if speed_value >= PAUSED else ""
    rule = golden_line(feature, f"{wait['years']:.1f} real-life years of playing").split(" At this game's")[0]
    return [
        Fact(group, rule, RUNNING),
        Fact(group, (f"Estimate: one Golden Mushroom appears on average once in about {wait['years']:.1f} real-life "
                     f"years of playing (about {rounded(wait['hours'])} real-life hours, {playing}), at {speed} "
                     f"speed{paused}. This game's mushroom rate: about {per_hour:g} random mushrooms an hour of "
                     f"real-life play: {rate_words}."), False, sub=True),
        Fact(group, (f"Estimate: if a full game playthrough takes {PLAYTHROUGH_DAYS} real-life days of play "
                     f"({PLAYTHROUGH_DAYS * 24} real-life hours with the game running), it takes around "
                     f"{rounded(wait['playthroughs'])} playthroughs on average to see one Golden Mushroom; "
                     f"{rounded(wait['half'])} playthroughs give a 50% chance and {rounded(wait['most'])} a 95% chance "
                     "of having seen at least one."), False, sub=True)]


# What the player can do when the game's patch list could not be told (the owner, 2026-11-18: nothing withheld; a note
# is kept only for what truly cannot be known, with what the player can do about it).
BROWSE_HINT = "pick the game with Browse... on the Game Mechanics window to find out"
UNTOLD = f"whether the game has it could not be told; {BROWSE_HINT}"


def patch_words(village: "Village", feature: str, effect: str) -> str:
    """One sentence on a patch that changes a rule: whether it is in the game and what it does."""
    name = f"\"{feature_name(feature)}\""
    has = village.has(feature)
    if has is None:
        return f"With the patcher's {name}: {effect} ({UNTOLD})."
    return f"The patcher's {name} is {'in' if has else 'not in'} the game" + (f": {effect}." if has else ".")


def flat_pick_mastery(village: "Village", feature: str, has: bool | None, levels) -> str:
    """The Food Mastery line's patched pick (The Tree of Life's blackberries, New Believers' noni) with "Food Gains
    are Flat, like VV1-3 (Harder Games)": 7, 3 or 2 on Fast, Normal or Slow and 4 while catching up, each at Food
    Mastery level 1 -> 2 -> 3 (`levels`); the stock pick comes first in the line.  "" when it is not in the game."""
    if has is False:
        return ""
    where = "" if has else f" ({UNTOLD})"
    return (f" With \"{feature_name(feature)}\"{where}: a pick {levels(7)} on Fast, {levels(3)} on Normal, "
            f"{levels(2)} on Slow and {levels(4)} while catching up.")


@dataclass
class PatchSource:
    """Which of the patcher's patches are in the game, and where that was read (the owner, 2026-10-23: from the
    game's executable as it is now, or the patcher's log of the run that made it -- never from the save).
    `installed`: the ids known to be in it, or None when nothing can be told; `certain`: whether an id missing
    from `installed` is known to be out (a log matching the exe) or only not seen (read from the exe's bytes)."""
    installed: frozenset[str] | None
    certain: bool
    exe: Path | None
    words: str                                  # the source, for the top of the page
    problems: list[str] = field(default_factory=list)


_MODIFIED = re.compile(r"^Modified EXE: .*\| SHA-256 ([0-9a-fA-F]{64})\s*$", re.M)
_TIMESTAMP = re.compile(r"^Timestamp \(UTC\): (.+?)\s*$", re.M)
PATCH_LOG_SUFFIX = ".patch-log.json"
PATCHER_SIGNATURE = "Virtual Villagers Fun Patcher"


def _sha256(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _game_exes(save_folder: Path, game_folders: list[Path]) -> list[Path]:
    """The executables of the game that saves into `save_folder`: each of `game_folders` named like the save
    folder (<save root>\\LDW\\<exe name up to its first dot>) and holding "<name>.exe", or an executable whose name
    the engine cuts to it (the repair window's _game_folders_for)."""
    import vv_save_folder
    name = Path(save_folder).name
    found: list[Path] = []
    for folder in game_folders:
        folder = Path(folder)
        if folder.name.casefold() != name.casefold():
            continue
        exes = [folder / f"{name}.exe"]
        try:
            exes += sorted(p for p in folder.glob("*.exe") if vv_save_folder.exe_stem(p).casefold() == name.casefold())
        except OSError:
            pass
        for exe in exes:
            if exe.is_file() and all(exe.resolve() != other.resolve() for other in found):
                found.append(exe)
    return found


def _from_logs(exe: Path, digest: str) -> tuple[frozenset[str] | None, str, list[str]]:
    """The patch list from the patcher's own logs of the run that wrote `exe` -- its patch log
    ("VVFP Patch Log.json", or an older patcher's "<exe stem>.patch-log.json") or its transparency report --
    only when the log's output hash is this exe's.  Read through long_path: a log deeper than MAX_PATH is
    read like any other."""
    import json
    problems: list[str] = []
    data = None
    log_name = ""
    for candidate in patcher_files.patch_log_candidates(exe):
        try:
            data = json.loads(patcher_files.long_path(candidate).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
            continue
        log_name = candidate.name
        break
    if isinstance(data, dict) and data.get("patcher") == PATCHER_SIGNATURE:
        if str(data.get("output_sha256", "")).lower() == digest:
            ids = frozenset(str(x) for x in data.get("fun_patches", []) if isinstance(x, str))
            return ids, f"the patcher's log of the run that made it ({data.get('created_utc', 'no date')} UTC)", []
        problems.append(f"The patcher's log {log_name} is for a different {exe.name} (made "
                        f"{data.get('created_utc', 'on an unknown date')} UTC): the game was patched again or replaced "
                        "since, so the log is not used.")
    for report in TRANSPARENCY:
        try:
            text = patcher_files.long_path(exe.parent / report).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        stamp = _TIMESTAMP.search(text)
        when_words = f" ({stamp.group(1)} UTC)" if stamp else ""
        recorded = _MODIFIED.search(text)
        if recorded and recorded.group(1).lower() == digest:
            return frozenset(_FEATURE.findall(text)), f"the patcher's transparency log{when_words}", problems
        problems.append(f"The patcher's transparency log{when_words} "
                        + ("records a different " + exe.name if recorded else "records no hash for the game")
                        + ", so it is not used.")
        break
    return None, "", problems


def _from_exe(exe: Path, game: int) -> frozenset[str] | None:
    """The patches whose every byte edit is in `exe` at its recorded place (the patcher's own check,
    vv_fun_patcher._patches_present), read only.  A patch whose code the patcher places elsewhere is not seen,
    so a missing id means only "not seen"."""
    try:
        import vv_fun_patcher as fp
        data = exe.read_bytes()
        found = set()
        for feature in fp.load_fun_patches():
            if feature.raw.get("game_id") not in (game, f"vv{game}") and not feature.id.startswith(f"vv{game}_"):
                continue
            edits = feature.raw.get("patches") or []
            if edits and fp._patches_present(data, edits):
                found.add(feature.id)
        # 0.1-10x Tech Cost writes each price as its stock value x the player's multiplier, not the manifest's x 3
        # bytes: it is in the exe when every price site holds one multiplier from 0.1 to 10 other than 1 (at 1 the
        # bytes are the normal game's, and nothing tells the row apart).
        import vv_game_mechanics_tech_time as tech_time
        if tech_time.multiplier_in_bytes(game, data) not in (None, 1):
            found.add(tech_time.multiplier_feature(game))
        return frozenset(found)
    except Exception:  # noqa: BLE001 -- a catalog or exe that cannot be read tells nothing
        return None


def patch_source(save_folder: Path, game_folders: list[Path], game: int = 0,
                 exe: Path | None = None) -> PatchSource:
    """Which patches the game that saves into `save_folder` has now (see PatchSource): its exe found among
    `game_folders` -- or `exe`, the one the player chose with the window's Browse... -- the patcher's log of the
    run that made it when that log's hash is the exe's; otherwise the exe's own bytes.  Never the save."""
    chosen: list[str] = []
    if exe is not None and Path(exe).is_file():
        exes = [Path(exe)]
    else:
        exes = _game_exes(save_folder, game_folders)
        if exe is not None:
            chosen = [f"The game chosen for this save folder, {exe}, was not found; the game was looked for as "
                      "usual."]
    if chosen:
        found = patch_source(save_folder, game_folders, game)
        found.problems[:0] = chosen
        return found
    name = Path(save_folder).name
    if not exes:
        return PatchSource(None, False, None, "", [f"Could not tell which patches this game has: no game folder "
                                                   f"holding {name}.exe was found."])
    digests = {}
    for exe in exes:
        try:
            digests[exe] = _sha256(exe)
        except OSError:
            continue
    if not digests:
        return PatchSource(None, False, exes[0], "", [f"Could not tell which patches this game has: {exes[0]} could "
                                                      "not be read."])
    if len(set(digests.values())) > 1:
        return PatchSource(None, False, None, "", ["Could not tell which patches this game has: several different "
                                                   f"{name}.exe were found (" + "; ".join(str(e) for e in digests)
                                                   + ")."])
    exe = next(iter(digests))
    ids, words, problems = _from_logs(exe, digests[exe])
    if ids is not None:
        return PatchSource(ids, True, exe, f"{exe}, as listed by {words}", problems)
    ids = _from_exe(exe, game) if game else None
    if ids is None:
        return PatchSource(None, False, exe, "", problems + [f"Could not tell which patches this game has: no "
                                                             f"patcher log matches {exe}, and its bytes could not be "
                                                             "read."])
    return PatchSource(ids, False, exe, f"{exe}, read from its own bytes (no patcher log matches it); a patch the "
                                        "exe does not show is given as not known", problems)


SOURCES = "Sources"


def sources_lines(save: Path, patches: PatchSource, notes: list[str], game: int = 0) -> list[Fact]:
    """Where the page's facts come from (the owner, 2026-10-23): the save and when it was last written (a game saves
    on a clean quit and by its 10-minute autosave, so while it runs the save can be behind it), the game's exe and
    where its patch list was read, the patcher's per-save files the page read, and every disagreement between
    them.  Every game autosaves (the owner, 2026-10-25; autosave_line)."""
    out = []
    try:
        written = when(save.stat().st_mtime)
        out.append(Fact(SOURCES, f"The save: {save}, last written {written}. The game writes it {SAVES_WHEN}, so "
                                 "while it is being played the values here can be behind it.", SAVE))
    except OSError:
        out.append(Fact(SOURCES, f"The save: {save}.", SAVE))
    if patches.words:
        out.append(Fact(SOURCES, f"The patches in the game: {patches.words}.", SAVE))
    out += [Fact(SOURCES, problem, SAVE) for problem in patches.problems]
    out += [Fact(SOURCES, note, SAVE) for note in notes]
    return out


def installed_features(save_folder: Path, game_folders: list[Path]) -> frozenset[str] | None:
    """The patch ids known to be in the game (patch_source), or None."""
    return patch_source(save_folder, game_folders).installed


# ---------------------------------------------------------------------------
# The section
# ---------------------------------------------------------------------------


def save_path(folder: Path, game: int, slot: int) -> Path:
    """The slot's own save, named as every other repair tool names it (src/vv_tribe_rename.py)."""
    import vv_tribe_rename
    saves = next(item for item in vv_tribe_rename.GAMES if item.number == game)
    return saves.save_path(Path(folder), slot)


# Every technology, puzzle, building, item and patcher upgrade of each game, its own entry (the owner, 2026-10-27:
# "Elaborate on what every store item and upgrade and research and everything does!!!"):
# src/vv_game_mechanics_items_vv<N>.py.  One group on every game's tab.
ITEMS = "Technologies, items and buildings"


def items_facts(village: "Village") -> list[Fact]:
    """The game's item entries (src/vv_game_mechanics_items_vv<N>.py), all under the one ITEMS group."""
    try:
        module = importlib.import_module(f"vv_game_mechanics_items_vv{village.game}")
    except ImportError:
        return []
    try:
        found = list(module.item_facts(village))
    except TypeError:                          # a module whose entries take no village
        found = list(module.item_facts())
    # The Golden Mushroom is named only when its patch is in this game (the owner, 2026-10-23: without it, nothing
    # about it at all); each module gives it one line of its own.
    if village.has(f"vv{village.game}_super_secret_golden_mushroom") is not True:
        found = [fact for fact in found if "golden mushroom" not in fact.text.lower()]
    # 0.1-10x Tech Cost: each technology level's price, stock then multiplied (src/vv_game_mechanics_tech_time.py).
    found = importlib.import_module("vv_game_mechanics_tech_time").multiplied_item_facts(village, found)
    # The same topics on every tab (the owner, 2026-10-27: "Same between the virtual villagers games"): a topic another
    # game has and this one does not gets one "Not in" line (src/vv_game_mechanics_parity.py).
    found += importlib.import_module("vv_game_mechanics_parity").parity_facts(village)
    return [dataclasses.replace(fact, group=ITEMS) if fact.group != ITEMS else fact for fact in found]


# Every key, cheat code, hidden click spot and game tip of each game, and the patcher's own keys (the owner,
# 2026-10-27): src/vv_game_mechanics_hidden_vv<N>.py.  One group on every game's tab.
KEYS = "Hidden keys, clicks and cheats"


def hidden_facts(village: "Village") -> list[Fact]:
    """The game's hidden keys, clicks, cheats and tips (src/vv_game_mechanics_hidden_vv<N>.py)."""
    try:
        module = importlib.import_module(f"vv_game_mechanics_hidden_vv{village.game}")
    except ImportError:
        return []
    return list(module.hidden_facts(village))


def read(folder: Path, game: int, slot: int, game_folders: list[Path] | None = None,
         now: float | None = None, exe: Path | None = None) -> list[Fact]:
    """Every line of the section for one save slot, in GROUPS order.  Reads only, and reads every source again
    at each call (the window's Refresh).  `exe`: the game the player chose for this save folder, if any."""
    import time
    path = save_path(folder, game, slot)
    try:
        data = path.read_bytes()
    except OSError as exc:
        return [Fact("Other", f"The save {path.name} could not be read ({exc.strerror or exc}).")]
    patches = patch_source(Path(folder), game_folders or [], game, exe)
    village = Village(Path(folder), game, slot, path, data, patches.installed,
                      time.time() if now is None else now, certain=patches.certain, exe=patches.exe)
    try:
        module = importlib.import_module(f"vv_game_mechanics_vv{game}")
    except ImportError:
        return [Fact("Other", "Nothing is shown for this game yet.")]
    facts = list(module.facts(village))
    if any(fact.group != "Other" for fact in facts):     # not for a save the game's module could not read
        facts += catchup_facts(village) + farmers_facts(village) + genetics_facts(village)
        facts += chances_facts(village) + items_facts(village) + hidden_facts(village) + carried_facts(village)
        facts += training_facts(village)
    import vv_game_mechanics_counts as counts      # the Village counts group (src/vv_game_mechanics_counts.py)
    facts += counts.facts(village, facts)
    if not facts:
        facts = [Fact("Other", "Nothing is shown for this game yet.")]
    facts = sources_lines(path, patches, village.notes, game) + [with_clock(fact) for fact in facts]
    order = {name: n for n, name in enumerate(GROUPS)}
    return sorted(facts, key=lambda fact: order.get(fact.group, len(GROUPS)))


# A new, empty village's save for each game, to show the general rules when no save is found: (header size,
# where the buffer's length is, the buffer's length, where the speed is, where the clock's epoch is and its
# width) -- the layouts vv_save_backup reads (its "GAME SPEED" notes).
_BLANK = {1: (12, 8, 0x0ABDC, 12 + 0xA310), 2: (12, 8, 0x30370, 12 + 0x2EB00), 3: (12, 8, 0x12F1C, 12 + 0x12F18),
          4: (24, 16, 0x1710C, 24 + 0x17108), 5: (24, 16, 0x17D78, 24 + 0x17D74)}
GENERAL_NOTE = ("No save was found for this game, so these are its general rules at Normal speed; everything "
                "read from a save is left out.")


def blank_save(game: int, now: float) -> bytes:
    header, length_at, length, speed_at = _BLANK[game]
    data = bytearray(header + length)
    data[:4] = b"ldwg"
    struct.pack_into("<I", data, length_at, length)
    if header == 24:
        struct.pack_into("<q", data, 8, int(now))
    else:
        struct.pack_into("<I", data, 4, int(now))
    struct.pack_into("<i", data, speed_at, NORMAL)
    if game == 3:                              # the clock running at Normal, and the puzzles' mark
        struct.pack_into("<4i", data, 12 + 0x57C, NORMAL, 0, 0, 0)
        struct.pack_into("<I", data, 12 + 0x11ECC, 0x2AD)
    return bytes(data)


def general(game: int, now: float | None = None) -> list[Fact]:
    """A game's general rules, for when no save is found: its page for a new, empty village at Normal speed,
    without anything read from a save (the values, the dates and the time-away figures of that save)."""
    import time
    now = time.time() if now is None else now
    village = Village(Path("."), game, 1, Path(f"{game}.ldw"), blank_save(game, now), None, now, general=True)
    module = importlib.import_module(f"vv_game_mechanics_vv{game}")
    keep = []
    items = items_facts(village)               # the reference entries: kept whole, never filtered as save values
    for fact in list(module.facts(village)) + catchup_facts(village) + farmers_facts(village) + genetics_facts(village) \
            + chances_facts(village) + carried_facts(village) + training_facts(village):
        if fact.due is not None:
            continue                           # a moment of the empty save's village
        if fact.verified == SAVE or fact.text.startswith(("If it were played now", "Time since then", "Next ",
                                                          "Saved paused", "Fruit trees: none")):
            continue
        if re.search(r"\b(19[67]\d|20\d\d)\b", fact.text) or "could not be read" in fact.text:
            continue                           # a date from the empty save
        if re.match(r"^[A-Z][A-Za-z' ]{0,30}: -?[\d,]+\b", fact.text) or "would bring 0" in fact.text \
                or fact.text.startswith("The birds:"):
            continue                           # an amount from the empty save ("Crop field: 0 of 800")
        keep.append(fact)
    keep += [fact for fact in items + hidden_facts(village) if fact.due is None]
    # The page's clock key (the owner, 2026-10-27): game time vs real time, at Normal speed like the rest.
    keep = time_units_lines(TIME_UNITS, NORMAL) + [with_clock(fact) for fact in keep]
    order = {name: n for n, name in enumerate(GROUPS)}
    return sorted(keep, key=lambda fact: order.get(fact.group, len(GROUPS)))


def with_due(facts: list[Fact], start: str, moment: float | None, kind: str) -> None:
    """Give the facts whose text starts with `start` an upcoming moment for the window's countdown (in place).  A
    moment of None (saved paused, not read) leaves them as they are."""
    if moment is None:
        return
    import dataclasses
    for n, fact in enumerate(facts):
        if fact.text.startswith(start) and fact.due is None:
            facts[n] = dataclasses.replace(fact, due=float(moment), due_kind=kind)


DUE = "{due}"
# A due fact's kind, as the words before its date when its text does not place the date itself.
DUE_KINDS = {"refill": "Next refill", "ready": "Ready", "ends": "Ends", "due": "Due", "starts": "Starts",
             "next": "Next"}
DUE_NOW = "due now (refresh to see the new state)"


def countdown(due: float, now: float) -> str:
    """The time left until `due` at `now`: "in 12 min 03 s", "in 2 h 05 min 00 s", "in 3 d 4 h 05 min 06 s",
    "in 9 s" -- whole seconds rounded up, so it reads "in 1 s" until the very moment -- or DUE_NOW from then on."""
    left = math.ceil(due - now - 1e-9)
    if left <= 0:
        return DUE_NOW
    days, rest = divmod(left, 86_400)
    hours, rest = divmod(rest, 3600)
    minutes, seconds = divmod(rest, 60)
    if days:
        return f"in {days} d {hours} h {minutes:02d} min {seconds:02d} s"
    if hours:
        return f"in {hours} h {minutes:02d} min {seconds:02d} s"
    if minutes:
        return f"in {minutes} min {seconds:02d} s"
    return f"in {seconds} s"


def countdown_span(due: float, now: float) -> str:
    """The live words right after a due fact's date: " (in 12 min 03 s)", or ", due now (refresh ...)"."""
    words = countdown(due, now)
    return f", {words}" if words == DUE_NOW else f" ({words})"


@dataclass(frozen=True)
class Countdown:
    """Where a live countdown is on the rendered page: its line (1-based, as Tk counts), its first column and
    its length, as rendered, and the moment it counts down to."""
    line: int
    column: int
    length: int
    due: float


def _due_line(text: str, due: float, kind: str | None, now: float) -> tuple[str, int, int]:
    """`text` with the due's date and countdown placed (see LIVE COUNTDOWNS); the countdown's start and length."""
    date = when(due)
    span = countdown_span(due, now)
    if DUE in text:
        head, tail = text.split(DUE, 1)
        return head + date + span + tail.replace(DUE, date), len(head) + len(date), len(span)
    at = text.find(date)
    if at >= 0:
        at += len(date)
        return text[:at] + span + text[at:], at, len(span)
    label = DUE_KINDS.get(kind or "due", (kind or "due").capitalize())
    head = text.rstrip()
    if head and head[-1] not in ".!?":
        head += "."
    head = f"{head} {label}: {date}" if head else f"{label}: {date}"
    return head + span + ".", len(head), len(span)


def render_live(facts: list[Fact], now: float | None = None) -> tuple[str, list[Countdown]]:
    """The section as text as it reads at `now` (each group's heading, then its lines), and every live
    countdown's place on it for the window to tick."""
    import time
    now = time.time() if now is None else now
    out: list[str] = []
    spans: list[Countdown] = []
    group = None
    for fact in facts:
        if fact.group != group:
            if out:
                out.append("")
            out.append(fact.group)
            group = fact.group
        mark = SUB_BULLET if fact.sub else BULLET
        lead = mark if fact.confirmed else f"{mark}{UNCONFIRMED}  "
        body = tidy(fact.text)
        if fact.due is not None:
            body, column, length = _due_line(body, fact.due, fact.due_kind, now)
            spans.append(Countdown(len(out) + 1, len(lead) + column, length, fact.due))
        out.append(lead + body)
    return "\n".join(out), spans


def render(facts: list[Fact], now: float | None = None) -> str:
    """The section as text: each group's heading, then its lines (a countdown as it reads at `now`)."""
    return render_live(facts, now)[0]


# MINIMUM DETAIL (the owner, 2026-11-17: "a toggle to game mechanics for 'Minimum Detail': only gives vital stats and
# numbers, hides all the explanations and stuff").  The page's lines are written answer-first, so a line keeps only
# its first sentence -- the answer -- and a line is left out when that answer holds no number (an explanation), when
# it is one of the page's explanations (_EXPLAINS: how a figure is worked out, the stock rule a patch replaces, code
# that never runs, and what one of the patcher's patches does), or when it is in a group that only explains the page
# or lists the game's keys and tips (MINIMUM_HIDDEN_GROUPS; Sources keeps one short line, sources_brief).  The Vital
# statistics keep every line (their first sentence).  A left-out line whose sub-lines are kept shows its heading
# instead -- the words before its first colon -- so the numbers under it still say what they count.
# The label is "Minimal Detail" (the owner, 2026-11-18).
MINIMUM_DETAIL = "Minimal Detail"
MINIMUM_HIDDEN_GROUPS = frozenset({"Time and units", "Sources", "Hidden keys, clicks and cheats"})
# "Not counted" is no longer an explanation (the owner, 2026-11-18, "nothing withheld"): what a figure leaves out is
# now given with its value, and such a line keeps its place in Minimal Detail.
_EXPLAINS = re.compile(r"^(?:How |Normally|DEAD)|\b[Ww]ith the patcher\b|\b[Tt]he patcher's\b"
                       r"|\bthe patcher \(")
# The owner, 2026-11-19: "tutorial and random tips should not be shown in minimal detail on".
_TIPS = re.compile(r"\b[Tt]utorial\b|\b[Rr]andom tips?\b|\b[Tt]ip pop-ups?\b|\b[Ll]oading-screen tips?\b")
# Minimal Detail keeps one short Sources line (the owner, 2026-11-18): the exe read and how its patch list was read,
# or a warning when the patch list could not be told (sources_lines / patch_source's own words).
_PATCHES_LEAD = "The patches in the game: "
_UNTOLD_LEAD = "Could not tell which patches this game has"


def sources_brief(facts: list[Fact]) -> Fact | None:
    """Minimal Detail's one Sources line: "Sources: <exe>; its patch list read from <the patcher's log | its own
    bytes>.", or a warning when the patches could not be told; None for a page with no Sources (the general page)."""
    for fact in facts:
        if fact.group != SOURCES:
            continue
        if fact.text.startswith(_PATCHES_LEAD):
            words = fact.text[len(_PATCHES_LEAD):]
            for marker, how in ((", as listed by ", "the patcher's log of the run that made it"),
                                (", read from its own bytes", "its own bytes (no patcher log matches it)")):
                if marker in words:
                    exe = Path(words.split(marker, 1)[0]).name
                    return dataclasses.replace(fact, text=f"Sources: {exe}; its patch list read from {how}.",
                                               sub=False)
        if fact.text.startswith(_UNTOLD_LEAD):
            return dataclasses.replace(fact, text=f"Warning: {first_sentence(fact.text)} The numbers below are for "
                                                  f"the normal game; {BROWSE_HINT}.", sub=False)
    return None
_SENTENCE_END = re.compile(r"[.!?][\"”)]?(?=\s+[A-Z\"(])")


def first_sentence(text: str) -> str:
    """The answer a Game Mechanics line starts with: its text up to the end of the first sentence (never inside the
    game's own words in quotation marks)."""
    for end in _SENTENCE_END.finditer(text):
        if text.count('"', 0, end.end()) % 2 == 0:
            return text[:end.end()]
    return text


def minimum(facts: list[Fact]) -> list[Fact]:
    """The page in Minimum Detail (see MINIMUM DETAIL above): the vital statistics and the numbers, each line cut to
    its answer; the explanations left out."""
    def short(fact: Fact) -> str | None:
        if fact.group in MINIMUM_HIDDEN_GROUPS:
            return None
        answer = first_sentence(fact.text)
        if _EXPLAINS.search(answer) or _TIPS.search(fact.text):
            return None
        if fact.group == GROUPS[0] or fact.due is not None or re.search(r"\d", answer):
            return answer
        return None

    out: list[Fact] = []
    heading: Fact | None = None        # a left-out parent line, shown as a heading if a sub-line under it is kept
    orphan = False                     # the parent was left out with no heading: its kept sub-lines become bullets
    brief = sources_brief(facts)       # the one Sources line kept, in the Sources group's place
    for fact in facts:
        if brief is not None and fact.group == SOURCES:
            out.append(brief)
            brief = None
        text = short(fact)
        if not fact.sub:
            heading, orphan = None, False
            if text is None:
                orphan = True
                answer = first_sentence(fact.text)
                lead = answer.split(":", 1)[0]
                if lead == answer and " -- " in answer:
                    # A "name -- condition" header (an island event's, say): its name heads the numbers kept under
                    # it, so two events' "Eat a bit" lines still say whose they are (Codex on #796).
                    lead = answer.split(" -- ", 1)[0]
                if (lead != answer and fact.group not in MINIMUM_HIDDEN_GROUPS and not _EXPLAINS.search(lead)
                        and not _TIPS.search(fact.text)):
                    heading = dataclasses.replace(fact, text=lead + ":", due=None, due_kind=None)
                continue
        if text is None:
            continue
        if heading is not None:
            out.append(heading)
            heading, orphan = None, False
        out.append(dataclasses.replace(fact, text=text, sub=fact.sub and not orphan))
    return out


def tidy(text: str) -> str:
    """A line with an empty marker left in it read cleanly: no space before a stop, no double space."""
    text = re.sub(r"\(\s*\)", "", text)
    text = re.sub(r"\s+([.;,)])", r"\1", text)
    return re.sub(r"  +", " ", text).strip()
