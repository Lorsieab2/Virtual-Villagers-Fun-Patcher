"""Game Mechanics: the village's people and its clocks, for all five games (src/vv_game_mechanics.py).

Four groups every game's page gains, built here from what each game's module reads (a `Context`):

  Vital statistics       first on the page: food, sources, tech points, collectibles, mushrooms, the next island
                         event and birth, population against its limit, the game's speed, difficulty and time away,
                         and the food estimates (marked as estimates, their inputs as sub-bullets).
  Nursing and pregnancy  each mother carrying babies, how many, and when they are born.
  Villager timers        children growing up, the elderly and the old-age rolls, the sick, A New Home's Golden
                         Child, New Believers' faith.
  Village timers         puzzles under way, the next natural island event and what decides it, the patcher's own
                         timers kept beside the save.

THE VILLAGERS (each game's saved entry, offsets relative to the villager's name; vv_last_names and the checker
find the entries the game loads; Cheat Engine's tables in docs/villager-record-reference.md and the island-event
companion's field tables, native/vvfp_island_events/island_event_games.inc):

  game  age     processed  health  sick          conceived  babies   expected father  other
  1     -0x28   -0x24      -0x2C   -0x1C dword   -0x18      -0x14    (not kept)       family -0x04
  2     -0x34   -0x30      -0x38   -0x28 dword   -0x24      -0x20    +0x5C
  3     -0x10   +0xA0      +0xA4   +0xB5 byte    +0xB8      +0xBC    +0x74            Tribal Chief +0xAC byte
  4     -0x10   +0xA0      +0xA4   +0xAC byte    +0xB0      +0xB4    +0x74
  5     -0x10   +0xA0      +0xA4   +0xAC byte    +0xB0      +0xB4    +0x74            faction -0x1F byte, faith -0x18

  The "processed" age is the age the life tick has stepped up to (time away raises the age at once and the
  processed age catches up).  Conceiving stores the processed age (VV1 0x43BBFA, VV2 0x44BA00, VV4 0x45E830);
  the babies come when the processed age passes it by 40 (VV1 0x42EF27, VV2 0x43BE18), on the 41st age unit.
  The Details screen's "Nursing for: N min" is (conceived + 41 - processed) x the speed in The Secret City to New
  Believers (0x46DBC3, 0x447C0F, 0x44B123) and (conceived + 40 - processed) x the speed in A New Home
  (0x449352).  Babies: A New Home and The Lost Children write 2 or 3 for twins or triplets and nothing for one
  (0 = one); the later games write 1, 2 or 3.  "Pregnant" and "nursing" are one state in every game.
  New Believers: a villager whose faction byte (record +0x1CEC) is not 0 is a Heathen outside the tribe -- the
  test the patcher's Village Statistics uses (native/statistics_export village_elders.c).  Such Heathens are
  left out of every count and total here (the owner: Heathens never count unless they are in the tribe).

Nothing here writes anything.
"""
from __future__ import annotations

import math
import struct
import threading
from dataclasses import dataclass, field
from pathlib import Path

import vv_game_mechanics as gm

VITALS = "Vital statistics"
NURSING = "Nursing and pregnancy"
VILLAGER_TIMERS = "Villager timers"
VILLAGE_TIMERS = "Village timers"

YEAR = 20                                    # age units a year
BIRTH_UNITS = 41                             # the babies come on the 41st age unit after conceiving
DETAILS_UNITS = {1: 40, 3: 41, 4: 41, 5: 41}  # the Details screen's "Nursing for" (VV1 0x449375; VV3-5 add 0x29)
# The whole catch-up runs inside one update: each game's life loop repeats until no villager's processed age is
# behind its age (VV1 0x42F15C -> 0x42EC55, VV2 0x43C0B5 -> 0x43BA70, VV3 0x4605CE -> 0x45FFF0, VV4 0x468B09 ->
# 0x468440, VV5 0x47336A -> 0x472CA0), so a lag is worked off the moment the village is next played.
CATCH_UP_STEP = 0                            # real seconds a counted age unit takes to work off
DIFFICULTY = {0: "Easy", 1: "Medium", 2: "Hard"}


def difficulty_words(level: int | None) -> str:
    """The save's difficulty in words; a value the game's menus never write says so (a damaged save)."""
    if level is None:
        return "not in this save (the file ends before it)"
    return DIFFICULTY.get(level, f"{level}, a value the game's menus never set (a damaged save)")
GOLDEN_IDS = {n: f"vv{n}_super_secret_golden_mushroom" for n in range(1, 6)}

# The difficulty: the dword each game's own menus set to 0, 1 or 2 (Easy, Medium, Hard; the exes' strings) and
# its eating, starving and sickness code reads -- VV1 manager +0xA30C (0x42ECE1), VV2 +0x2EAEC (0x43BB0E), VV3
# +0x12F08 (0x455C53), VV4 +0x170F4 (0x45E938), VV5 +0x17D54 (0x465F58).  File offsets: +4 for the first three
# games (their saves start the manager 4 bytes in), +0x10 for the last two.
DIFFICULTY_AT = {1: 0xA30C + 4, 2: 0x2EAEC + 4, 3: 0x12F08 + 4, 4: 0x170F4 + 0x10, 5: 0x17D54 + 0x10}


def difficulty(game: int, data: bytes) -> int | None:
    at = DIFFICULTY_AT[game]
    if at + 4 > len(data):
        return None
    value = struct.unpack_from("<i", data, at)[0]
    return value if value in DIFFICULTY else None


@dataclass(frozen=True)
class Layout:
    age: int
    processed: int
    health: int
    sick: int
    sick_byte: bool
    conceived: int
    babies: int
    father: int | None
    singles_unwritten: bool               # one baby is written as 0 (A New Home, The Lost Children)


LAYOUTS = {
    1: Layout(-0x28, -0x24, -0x2C, -0x1C, False, -0x18, -0x14, None, True),
    2: Layout(-0x34, -0x30, -0x38, -0x28, False, -0x24, -0x20, 0x5C, True),
    3: Layout(-0x10, 0xA0, 0xA4, 0xB5, True, 0xB8, 0xBC, 0x74, False),
    4: Layout(-0x10, 0xA0, 0xA4, 0xAC, True, 0xB0, 0xB4, 0x74, False),
    5: Layout(-0x10, 0xA0, 0xA4, 0xAC, True, 0xB0, 0xB4, 0x74, False),
}
GOLDEN_FAMILY = 199                          # A New Home's Golden Child (vv_game_mechanics_vv1 HIDDEN_LINES)
VV1_FAMILY = -0x04
VV3_CHIEF = 0xAC
VV5_FACTION, VV5_FAITH = -0x1F, -0x18


@dataclass
class Person:
    name: str
    sex: str
    age: int
    processed: int
    health: int
    sick: bool
    conceived: int                           # the processed age at conception; 0 = not carrying
    babies: int                              # 1 to 3 while carrying
    father: str = ""
    heathen: bool = False                    # New Believers: outside the tribe
    faith: int | None = None
    golden: bool = False                     # A New Home's Golden Child
    chief: bool = False                      # The Secret City's Tribal Chief
    skills: tuple[float, ...] = ()           # the game's skill order (vv_corrupt_skills.SKILL_NAMES); () unread
    ticked: str | None = None                # the job ticked on the Details screen; None = none ticked or unread
    at: int = -1                             # the name's offset in the save (the Villagers group reads the rest)

    def skill(self, name: str, game: int) -> float | None:
        """This villager's `name` skill (Farming, Devotion, ...), or None when it was not read."""
        import vv_corrupt_skills as cs
        names = cs.SKILL_NAMES[game]
        return self.skills[names.index(name)] if name in names and len(self.skills) == len(names) else None

    @property
    def works(self) -> bool:
        """Gets job turns while catching up: aged 14 or more (by the age shown), not sick, not carrying."""
        return self.years >= 14 and not self.sick and not self.carrying

    @property
    def carrying(self) -> bool:
        return self.conceived != 0

    @property
    def years(self) -> int:
        return self.age // YEAR


def _i32(data: bytes, at: int) -> int:
    return struct.unpack_from("<i", data, at)[0]


def people(village: gm.Village) -> list[Person] | None:
    """Every living villager the game loads from this save (statues and bodies left out), or None when the
    villager table cannot be read.  New Believers' Heathens are returned marked; every count leaves them out."""
    try:
        import vv_last_names as ln
        entries = ln._entries(village.game, village.data)
    except Exception:  # noqa: BLE001 -- an unreadable table gives no people lines
        return None
    lay = LAYOUTS[village.game]
    f = ln.FIELDS[village.game]
    data = village.data
    out = []
    for at in entries:
        try:
            sick = data[at + lay.sick] != 0 if lay.sick_byte else _i32(data, at + lay.sick) != 0
            conceived = _i32(data, at + lay.conceived)
            raw = _i32(data, at + lay.babies)
            babies = (raw if raw in (2, 3) else 1) if lay.singles_unwritten else (raw if raw in (1, 2, 3) else 1)
            p = Person(ln._cstr(data, at, f.name_cap), "Male" if _i32(data, at + f.sex) == f.male else "Female",
                       _i32(data, at + lay.age), _i32(data, at + lay.processed), _i32(data, at + lay.health), sick,
                       conceived, babies, at=at)
            if lay.father is not None and conceived:
                p.father = ln._cstr(data, at + lay.father, 0x18)
            if village.game == 1:
                p.golden = _i32(data, at + VV1_FAMILY) == GOLDEN_FAMILY
            if village.game == 3:
                p.chief = data[at + VV3_CHIEF] != 0
            if village.game == 5:
                p.heathen = data[at + VV5_FACTION] != 0
                p.faith = _i32(data, at + VV5_FAITH)
            p.skills = _skills(village.game, data, at)
            p.ticked = TICKED_JOBS[village.game].get(_i32(data, at + TICKED_AT[village.game]))
        except (struct.error, IndexError):
            continue
        out.append(p)
    return out


# The job ticked on the Details screen: the dword right after the skills in the saved entry (from the name; the
# Work First table in native/vvfp_work_first: A New Home record +0x3D0, The Tree of Life +0x1C70, New Believers
# +0x1C74), with each game's job numbers.  Any other value reads as none ticked.
TICKED_AT = {1: 0x60, 2: 0x294, 3: 0xEC, 4: 0xD4, 5: 0xD8}
TICKED_JOBS = {
    1: {1: "Farming", 2: "Parenting", 5: "Healing", 3: "Research", 4: "Building"},
    2: {1: "Farming", 2: "Parenting", 3: "Healing", 4: "Research", 5: "Building"},
    3: {0: "Farming", 1: "Parenting", 2: "Healing", 3: "Research", 4: "Building"},
    4: {0: "Farming", 1: "Parenting", 2: "Healing", 3: "Research", 4: "Building"},
    5: {0: "Farming", 1: "Parenting", 2: "Healing", 3: "Research", 4: "Building", 5: "Devotion"},
}
# A tie for the highest skill goes to the skill the Village screen's Action bar shows under "Skill" (the work rush's
# rule, src/vv_game_mechanics_collection.py WORK_TIE): A New Home and The Lost Children the first of this order, The
# Secret City the first of its own order; The Tree of Life and New Believers go through their order, a skill taking
# over when it is above the best so far with that best's fraction dropped.
TIE_ORDER = {1: ("Parenting", "Building", "Healing", "Farming", "Research"),
             2: ("Parenting", "Building", "Healing", "Farming", "Research"),
             3: ("Farming", "Parenting", "Healing", "Research", "Building"),
             4: ("Farming", "Parenting", "Healing", "Research", "Building"),
             5: ("Farming", "Parenting", "Healing", "Research", "Building", "Devotion")}
PROFESSIONS = (("Farming", "farmers"), ("Parenting", "parents"), ("Healing", "healers"), ("Research", "researchers"),
               ("Building", "builders"), ("Devotion", "devotees"))


def highest_skill(p: "Person", game: int) -> str | None:
    """The skill the Village screen's Action bar shows under "Skill" for this villager, or None when unread."""
    import math
    best_name, best = None, None
    for name in TIE_ORDER[game]:
        value = p.skill(name, game)
        if value is None:
            return None
        if best is None:
            best_name, best = name, value
        elif game in (4, 5):
            if value > math.floor(best):
                best_name, best = name, value
        elif value > best:
            best_name, best = name, value
    return best_name


def profession_line(game: int, everyone: list["Person"]) -> str | None:
    """How many adults (14 or more) follow each job: the job ticked, or with none ticked the highest skill (the
    owner, 2026-11-19: "how many villagers are of each profession ... highest skill + checked preference")."""
    adults = [p for p in tribe(everyone) if p.years >= 14]
    counts: dict[str, list[int]] = {skill: [0, 0] for skill, _ in PROFESSIONS}
    unread = 0
    for p in adults:
        job = p.ticked or highest_skill(p, game)
        if job is None or job not in counts:
            unread += 1
            continue
        counts[job][0] += 1
        counts[job][1] += p.ticked is not None
    parts = [f"{counts[skill][0]} {word if counts[skill][0] != 1 else word[:-1]} ({counts[skill][1]} ticked)"
             for skill, word in PROFESSIONS if skill in TIE_ORDER[game]]
    return (f"Professions of the {len(adults)} adult{'s' if len(adults) != 1 else ''} (14 or more; the job ticked, "
            "else the highest skill): "
            + ", ".join(parts) + (f"; {unread} not read" if unread else "") + ".")


def _skills(game: int, data: bytes, at: int) -> tuple[float, ...]:
    """A villager's skills from its saved entry (vv_corrupt_skills.SKILLS), each kept to 0..100; () when a value
    is not a number (Repair Saves & Logs resets those)."""
    import math
    import vv_corrupt_skills as cs
    base, is_float = cs.SKILLS[game]
    out = []
    for k in range(len(cs.SKILL_NAMES[game])):
        value = struct.unpack_from("<f" if is_float else "<i", data, at + base + 4 * k)[0]
        if is_float and not math.isfinite(value):
            return ()
        out.append(float(min(100, max(0, value))))
    return tuple(out)


def tribe(everyone: list[Person]) -> list[Person]:
    """The villagers who count: in New Believers only the tribe (faction 0); everyone in the other games."""
    return [p for p in everyone if not p.heathen]


# ---------------------------------------------------------------------------
# What each game's module hands over
# ---------------------------------------------------------------------------


@dataclass
class Source:
    """A food source: its amount now, what it adds back for each age unit on average (its refill shared out over
    the time between refills, in food), its cap, and its next refill (a real moment) when it has one."""
    name: str
    amount: int | None
    cap: int | None = None
    per_unit: float = 0.0
    next_refill: float | None = None
    refill_words: str = ""
    unlimited: bool = False                  # the sea: limited only by the farmers
    verified: bool | str = False
    # The game's own refill steps, for the time to fill up: what one refill adds (in the source's units; a refill
    # "to" the cap is a step of the cap), the real seconds between refills at the save's speed, the next refill's
    # real moment (also when it is past: due when next played), or, saved paused, the seconds of play to it.
    step: float = 0.0
    interval: float = 0.0
    next_at: float | None = None
    first_in: float | None = None
    first_step: float | None = None          # the next refill's own gain, when it is not `step` (The Secret City)
    rule: bool | str = False                 # what stands behind its refill rule (its game's Refills line)
    capped_words: str = ""                   # a source that never runs out but feeds only so many (The Cooking Pit)


@dataclass
class Context:
    village: gm.Village
    speed_value: int
    last: float                              # the save's last moment (real), where time away counts from
    food: int
    low_food: int                            # at or below this, meals are skipped and health is lost
    extra_from: int                          # on Medium, from this much food 2 more 76% of the time
    sources: list[Source] = field(default_factory=list)
    tech: int | None = None
    tech_words: str = ""
    brown: int = 6
    red: int = 35
    red_share: float = 0.08
    mushrooms_an_hour: float | None = None   # random mushrooms appearing an hour while playing, at most
    mushroom_words: str = ""
    mastery: float = 1.0                     # Food Mastery's multiplier on food gained
    golden: bool = False
    event_next: float | None = None          # the save's next island event (real), None while paused
    event_paused_left: float | None = None   # saved paused: real seconds of play to it
    event_rule: str = ""
    event_running: str = ""                  # paused, catch-up, time away, Time Warp
    medicine: int | None = None
    elderly_from: dict[int, int] = field(default_factory=dict)   # Medicine level -> years
    old_age_from: dict[int, int] = field(default_factory=dict)   # Medicine level -> years
    parents_from: int = 18                   # years
    sick_loss: tuple[float, float] = (0.61, 0.19)    # the chance of -1 health an age unit above / at 20 health
    sick_end: str = ""
    collectibles: list[tuple[str, bool | str]] = field(default_factory=list)
    limit: tuple[str, bool | str] | None = None
    puzzles: list[tuple[str, int, int]] = field(default_factory=list)   # (name, progress, needed): under way
    village_extra: list[gm.Fact] = field(default_factory=list)
    villager_extra: list[gm.Fact] = field(default_factory=list)
    vitals_extra: list[gm.Fact] = field(default_factory=list)
    food_words: str = ""                     # how the game feeds its villagers, for the estimates
    farmer_words: str = ""
    # (a farming trip, the food it brings, the start of the names of the sources it draws on)
    trips: list[tuple[str, float | tuple[float, float], str]] = field(default_factory=list)  # (live, catch-up): patched
    # Food the game itself adds each counted catch-up age unit from the villagers who work, whatever their job (The
    # Tree of Life's Cooking Pit): members -> (food each counted age unit, the line that explains it), or None.
    catch_up_bonus: object = None
    # More Food estimates lines from the save (New Believers' Hand of Bloom): (ctx, members) -> [text], or None.
    food_extra: object = None
    # One store shared by a source and the catch-up bonus (The Tree of Life's limited yellow fruit tree): (ctx,
    # members, counted seconds, food credited on the sources, bonus food) -> the two again, from that one store.
    closed_budget: object = None
    created: float | None = None             # the village's start (real), when the save has it
    # Fishing as a food source (the owner, 2026-11-19: "once unlimited fishing is unlocked in all 5 games, the game
    # mechanics screen should also show how many farmers/fishing catches it takes to sustain the village too, and
    # fishing should be counted as a food source too"): the `trips` key of the fishing trip, counted once a source
    # its prefix names never runs out, and what opens unlimited fishing, said while it is not open.
    fishing_trip: str = ""
    fishing_unlock: str = ""
    # The fishing trip's average food a paying catch (live, while catching up) before Food Mastery, when it is not
    # the game's own plain catch (The Secret City's Tribal Chief directing the sea), and what it counts.
    fishing_food: tuple[float, float] | None = None
    fishing_food_words: str = ""
    # Expert fishers, where the game gives them crabs: (the Farming shown, the average food a paying catch live and
    # while catching up before Food Mastery, crabs included, the words for it).
    fishing_expert: tuple[int, float, float, str] | None = None

    @property
    def game(self) -> int:
        return self.village.game

    @property
    def meals(self) -> int:
        """Hungrier Villagers' multiplier on every meal (1 without it), read once."""
        if not hasattr(self, "_meals"):
            self._meals = meal_multiplier(self.village)
        return self._meals

    @property
    def speed(self) -> int:
        return gm.speed_base(self.speed_value)

    @property
    def paused(self) -> bool:
        return self.speed_value >= gm.PAUSED

    @property
    def unit(self) -> float:
        """An age unit in real seconds at the save's speed (60 x 3, 6 or 10)."""
        return 60.0 * self.speed

    @property
    def difficulty(self) -> int | None:
        return difficulty(self.game, self.village.data)


# ---------------------------------------------------------------------------
# Time
# ---------------------------------------------------------------------------


def full_away(ctx: Context) -> float:
    """The most time away the game counts in full at the save's speed (the verified clamp)."""
    limits = gm.AWAY_LIMITS[ctx.game]
    return min(limits["full"].get(ctx.speed, limits["full"][gm.NORMAL]), limits["band"])


def resumed(stored: float, speed_value: int) -> float:
    """A timer's time left, saved paused, once the game is unpaused: A New Home's and The Lost Children's regrowth
    and New Believers' crops are rescaled to Normal speed when the game pauses and back to the speed under the pause
    when it unpauses (VV1 0x42E830, VV2 0x43B5A0, VV5 0x426260; src/vv_save_clock.py), so what the save holds is
    the time left at Normal speed.  Running saves are not rescaled."""
    if speed_value < gm.PAUSED:
        return stored
    return stored * gm.speed_base(speed_value) / gm.NORMAL


def every_real(game_seconds: float, speed_value: int) -> str:
    """gm.every with its unit named: "every 4 hours of real-life time on Normal speed"."""
    return gm.every(game_seconds, speed_value).replace(" on ", " of real-life time on ", 1)


def by_age(ctx: Context, units: float) -> tuple[float | None, str]:
    """When `units` more age units will have passed: time away adds to the age at once (counted in full up to the
    verified limit), so a moment within that limit is a real moment even with the game closed; past it, the rest
    needs play.  (moment or None, words)."""
    seconds = max(0.0, units) * ctx.unit
    if ctx.paused:
        return None, (f"after {gm.duration(seconds)} of real-life play on {gm.speed_name(ctx.speed)} speed once it is "
                      "unpaused")
    if seconds <= full_away(ctx):
        moment = ctx.last + seconds
        if moment <= ctx.village.now:
            return moment, f"as soon as the village is next played (due {gm.when(moment)})"
        return moment, f"on {gm.when(moment)}"
    counted = gm.counted_away(ctx.game, ctx.village.now - ctx.last, ctx.speed) or 0.0
    if seconds <= counted:
        return None, "as soon as the village is next played (the time away counted covers it)"
    return None, (f"after {gm.about(seconds - counted)} more of real-life play on {gm.speed_name(ctx.speed)} speed "
                  "once the time away counted is used")


def by_processed(ctx: Context, p: Person, units: float) -> tuple[float | None, str]:
    """When the processed age will have stepped `units` more: what time away has already added to the age is worked
    off in the first update after the village loads (CATCH_UP_STEP), then it runs at the speed."""
    lag = max(0, p.age - p.processed)
    if units <= lag:
        return None, ("as soon as the village is next played: the catch-up works off the time away already counted "
                      "in its first update")
    return by_age(ctx, units - lag)


# ---------------------------------------------------------------------------
# Nursing and pregnancy
# ---------------------------------------------------------------------------


def _babies_words(n: int) -> str:
    return {1: "1 baby", 2: "twins", 3: "triplets"}.get(n, f"{n} babies")


def birth_wait(ctx: Context, p: Person) -> float:
    """Seconds of play from now until `p`'s babies are born, as by_processed times it: what time away has already
    added (her lag, and the time away counted if the village were played now) is worked off at once in the first
    update (CATCH_UP_STEP), the rest at the speed's age unit."""
    left = max(0, p.conceived + BIRTH_UNITS - p.processed)
    if left == 0:
        return 0.0
    lag = max(0, p.age - p.processed)
    if left <= lag:
        return left * CATCH_UP_STEP
    rest = (left - lag) * ctx.unit
    counted = 0.0 if ctx.paused else (gm.counted_away(ctx.game, ctx.village.now - ctx.last, ctx.speed) or 0.0)
    if rest <= counted:
        return (lag + rest / ctx.unit) * CATCH_UP_STEP
    return (lag + counted / ctx.unit) * CATCH_UP_STEP + rest - counted


def nursing_lines(ctx: Context, everyone: list[Person]) -> tuple[list[gm.Fact], tuple[float | None, str] | None]:
    """Each mother carrying babies, and (the soonest birth's moment, its words)."""
    out: list[gm.Fact] = []
    mothers = [p for p in tribe(everyone) if p.carrying]
    outside = [p for p in everyone if p.heathen and p.carrying]
    add = lambda text, ok=False, sub=False, due=None, kind=None: out.append(  # noqa: E731
        gm.Fact(NURSING, text, ok, sub, due, kind))
    add("Pregnant and nursing are one state in every Virtual Villagers game: from the embrace that conceives, the "
        "mother carries her baby or babies (\"Nursing\" on the Details screen) until they are born on the 41st age "
        "unit after conceiving (counted on her processed age, the hidden age that catches up after time away).",
        gm.OWNER)
    if ctx.game == 1:
        add("A New Home's Details screen counts one age unit fewer than the birth takes (\"Nursing for\" is 40 age "
            "units from conceiving, the birth comes on the 41st).", gm.RUNNING)
    if not mothers:
        add("Nobody is carrying a baby now.", gm.SAVE)
    soonest: tuple[float | None, str] | None = None
    best = None
    # In order of birth by the same catch-up-aware timing the lines give (not by units left alone: a mother further
    # from her birth but with time away still to work off can be born first).
    for p in sorted(mothers, key=lambda m: birth_wait(ctx, m)):
        left = max(0, p.conceived + BIRTH_UNITS - p.processed)
        if left == 0:
            moment, words = None, "at the next age unit (they are due)"
        else:
            moment, words = by_processed(ctx, p, left)
        father = f" by {p.father}" if p.father else ""
        # Built from the save, the verified 41-unit rule, the time-away clamp and the one-update catch-up.
        ok = gm.RUNNING
        add(f"{p.name}{father}: {_babies_words(p.babies)}; {left} age unit{'s' if left != 1 else ''} to go, born "
            f"{words}.", ok, due=moment, kind="due" if moment is not None else None)
        if ctx.game in DETAILS_UNITS:            # the Details screen's own sum (The Lost Children's is not traced)
            shown = max(0, p.conceived + DETAILS_UNITS[ctx.game] - p.processed) * ctx.speed
            out.append(gm.Fact(NURSING, f"The game's Details screen shows \"Nursing for: {shown} min\".", gm.RUNNING,
                               True))
        if best is None:
            best = (moment, f"{p.name}: {_babies_words(p.babies)}, born {words}")
    if best is not None:
        soonest = best
    if mothers:
        add("Then the babies are born as villagers of their own and the mother is free to conceive again. Her babies "
            "already count in the population while she carries them; if she dies or vanishes first, they are lost "
            "with her and leave no grave.", gm.OWNER)
        if ctx.game == 1:
            add("A New Home keeps no expected father on the mother's record.", gm.RUNNING)
    if outside:
        add(f"Outside the tribe (Heathens, not counted): {len(outside)} carrying.", gm.SAVE)
    return out, soonest


# ---------------------------------------------------------------------------
# Villager timers
# ---------------------------------------------------------------------------


def villager_lines(ctx: Context, everyone: list[Person]) -> list[gm.Fact]:
    out: list[gm.Fact] = []
    add = lambda text, ok=False, sub=False, due=None, kind=None: out.append(  # noqa: E731
        gm.Fact(VILLAGER_TIMERS, text, ok, sub, due, kind))
    people_ = [p for p in tribe(everyone) if not p.golden]
    on = gm.speed_name(ctx.speed)
    add(f"An age unit is {gm.duration(ctx.unit)} of real-life play on {on} speed and a villager year (20 age units) "
        f"{gm.duration(YEAR * ctx.unit)}; "
        "time away adds to the ages at once, as far as it counts.", gm.RUNNING)

    # Growing up.
    adult = 14 * YEAR
    children = sorted((p for p in people_ if p.age < adult), key=lambda p: -p.age)
    def growing(group: list[Person], at_years: int) -> None:
        """One sub-bullet for each age unit the villagers reach `at_years` in (namesakes of an age together)."""
        rows: dict[int, list[Person]] = {}
        for p in group:
            rows.setdefault(at_years * YEAR - p.age, []).append(p)
        for units in sorted(rows):
            moment, words = by_age(ctx, units)
            names = [p.name for p in rows[units]]
            who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
            verb = "turns" if len(names) == 1 else "turn"
            out.append(gm.Fact(VILLAGER_TIMERS, f"{who}, {rows[units][0].years}: {verb} {at_years} villager years {words}.", gm.OWNER,
                               True, moment, "due" if moment else None))

    if children:
        add(f"Children ({len(children)}): each works from 14 villager years and can have children from {ctx.parents_from}.",
            gm.OWNER)        # the owner: 14 working age, 18 breeding age
        growing(children, 14)
    teens = sorted((p for p in people_ if adult <= p.age < ctx.parents_from * YEAR), key=lambda p: -p.age)
    if teens and ctx.parents_from > 14:
        add(f"Old enough to work, not yet to have children ({len(teens)}):", gm.OWNER)        # the owner: 14 working age, 18 breeding age
        growing(teens, ctx.parents_from)

    # Old age.
    if ctx.old_age_from:
        med = ctx.medicine
        if med in ctx.old_age_from:
            start = ctx.old_age_from[med]
            rolling = [p for p in people_ if p.processed >= start * YEAR]
            # A roll's chance is 10% a year past `start`, so the first that can kill is at start + 1 (as Death and
            # graves says it).
            words = (f"Old-age rolls come at each birthday past {start} villager years, the first (10%) at {start + 1} "
                     f"(Medicine level {med}; ages below in villager years): "
                     + (", ".join(f"{p.name} ({p.years})" for p in sorted(rolling, key=lambda q: -q.age))
                        + " roll each year" if rolling else "nobody is that old yet") + ".")
            add(words, gm.SAVE if not rolling else gm.RUNNING)
            nxt = sorted((p for p in people_ if p.processed < start * YEAR), key=lambda q: -q.processed)[:1]
            for p in nxt:
                moment, when_words = by_processed(ctx, p, start * YEAR - p.processed)
                out.append(gm.Fact(VILLAGER_TIMERS, f"Next to reach it: {p.name}, {when_words}.", False, True,
                                   moment, "starts" if moment else None))
        else:
            add("Old-age rolls start at " + ", ".join(f"{y} villager years at Medicine {m}" for m, y in ctx.old_age_from.items())
                + ("; the game's Tech screen shows which Medicine level the village has" if ctx.medicine is None
                   else f"; this save's Medicine level reads {ctx.medicine}, which the game never writes (a damaged "
                        "save), so all three are given") + ".", gm.RUNNING)
    if ctx.elderly_from and ctx.medicine in ctx.elderly_from:
        start = ctx.elderly_from[ctx.medicine]
        elders = [p for p in people_ if p.age >= start * YEAR]
        add(f"Elderly from {start} villager years (Medicine level {ctx.medicine}): {len(elders)} villager"
            f"{'s' if len(elders) != 1 else ''}; they regain health a fifth as often and fall sick more"
            + (" often (both exactly under Chances)." if ctx.game == 5 else "."), gm.RUNNING)

    # The sick.
    sick = [p for p in people_ if p.sick]
    if sick:
        high, low = ctx.sick_loss
        add(f"Sick ({len(sick)}): each loses 1 health on {high:.0%} of age units above 20 health and {low:.0%} at 20 or "
            "less, so if nobody cures them health lasts about the time below on average (an estimate)."
            + (f" {ctx.sick_end}" if ctx.sick_end else ""), gm.RUNNING)
        for p in sorted(sick, key=lambda q: q.health):
            units = max(0, p.health - 20) / high + min(p.health, 20) / low
            moment, words = by_processed(ctx, p, units)
            out.append(gm.Fact(VILLAGER_TIMERS, f"{p.name}: {p.health} health; at 0 {words} (an estimate).", False, True,
                               moment, "ends" if moment else None))
    else:
        add("Nobody is sick now.", gm.SAVE)

    # A New Home's Golden Child.
    for p in (q for q in everyone if q.golden):
        add(f"{p.name} is the Golden Child: always 5 villager years old (100 age units) and never older; never eats, starves, "
            "falls sick or dies of old age.", gm.RUNNING)

    # New Believers: faith.
    if ctx.game == 5:
        believers = tribe(everyone)
        heathens = [p for p in everyone if p.heathen]
        low = sorted((p for p in believers if p.faith is not None and p.faith <= 10), key=lambda q: q.faith)
        # The drift 0x468040 reads food, sickness, the believers' count, the Tribute Statue (its stage 0x51D950 and
        # puzzle 14; the statue is the idol) and Spirituality -- one statue, not two.  "Heathen at Faith 0 or less":
        # 0x4669E0.
        add("Faith: a believer becomes a Heathen at Faith 0 or less. Each age unit Faith moves with food, sickness, "
            "the number of believers, the Tribute Statue and Spirituality (see Faith and Heathens).",
            gm.RUNNING)
        if low:
            add("Believers at Faith 10 or less: " + ", ".join(f"{p.name} ({p.faith})" for p in low) + ".", gm.SAVE)
        else:
            add("No believer is at Faith 10 or less.", gm.SAVE)
        if heathens:
            top = sorted(heathens, key=lambda q: -(q.faith or -1000))[:5]
            add(f"Heathens outside the tribe: {len(heathens)}, never counted on this page. Highest Faith (preaching "
                "adds 3 to 5, then that Heathen waits 2 real-life hours, real time; each one's wait is under "
                "Villagers): " + ", ".join(f"{p.name} ({p.faith})" for p in top) + ".", gm.SAVE)
    out.extend(ctx.villager_extra)
    return out


# ---------------------------------------------------------------------------
# Village timers
# ---------------------------------------------------------------------------


STORY_FILE = "Virtual Villagers {game} Story Purchases - Save {slot}.dat"
STORY_MAGIC = 0x31515356                     # 'V' 'S' 'Q' '1' (native/vvfp_story_upgrades/story_queue.inc)
STORY_ROSTER = 16 + 16                       # magic, version, game, slot, layout[4], then roster[256]
STORY_HAVE = STORY_ROSTER + 4 * 256          # then `have`
STORY_WHEN = STORY_HAVE + 8                  # then when[4], FILETIMEs (8-aligned after `have`)
SQ_PICK, SQ_CUSTOM, SQ_GONG, SQ_SKIP = 1, 2, 4, 8
SQ_BITS = (SQ_PICK, SQ_CUSTOM, SQ_GONG, SQ_SKIP)   # their when[] index, as sq_bit_index
FILETIME_UNIX = 11_644_473_600               # seconds from 1601 to 1970


def title_identity(game: int, data: bytes, at: int) -> int:
    """native/shared/custom_titles.h vv_title_identity of the saved villager whose name is at `at`: FNV-1a of the
    name to its NUL, 0xFF, then the likes' and the dislikes' bytes -- the roster key the queue file keeps."""
    import vv_last_names as ln
    f = ln.FIELDS[game]
    h = 2166136261
    for b in data[at:at + f.name_cap]:
        if b == 0:
            break
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    h = ((h ^ 0xFF) * 16777619) & 0xFFFFFFFF
    h = h or 1
    for b in data[at + f.likes:at + f.likes + 4 * f.slots] + data[at + f.dislikes:at + f.dislikes + 4 * f.slots]:
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h or 1


def story_queue(village: gm.Village) -> tuple[int, Path] | None:
    """The patcher's queued Story / Cheat purchases that the companion would deliver into this save (Pick Island
    Event, Custom Island Event, Pick Gong of Wonder Outcome, Choose Time Skip Amount): (the SQ_* bits still in
    force, the file), or None when there is no such file.  As story_queue.inc's restore decides it: the file is
    this game's and slot's; its roster shares a strict majority with the save's villagers (sq_same_village; another
    village's file -- an older save or another village restored into the slot -- counts for nothing); and an item
    bought after the save was last written was never paid for in it (sq_restore) and is dropped.  Read only."""
    try:
        import vv_last_names as ln
        import vv_save_layout as layout
        path = layout.route(Path(village.folder), f"{layout.DATA}\\Paid Purchases\\"
                            + STORY_FILE.format(game=village.game, slot=village.slot))
        data = path.read_bytes()
        saved = village.save.stat().st_mtime
    except (OSError, ValueError, AttributeError):
        return None
    if len(data) < STORY_WHEN + 8 * len(SQ_BITS):
        return None
    magic, _version, game, slot = struct.unpack_from("<4I", data, 0)
    if magic != STORY_MAGIC or game != village.game or slot != village.slot:
        return None
    try:
        now = {title_identity(game, village.data, at) for at in ln._entries(game, village.data, bodies=True)}
    except Exception:  # noqa: BLE001 -- no villagers to match: not this village's queue
        return 0, path
    was = [v for v in struct.unpack_from("<256I", data, STORY_ROSTER) if v]
    if not was or sum(1 for v in was if v in now) * 2 <= len(was):
        return 0, path
    have = struct.unpack_from("<I", data, STORY_HAVE)[0]
    saved_ft = int((saved + FILETIME_UNIX) * 10_000_000)
    for k, bit in enumerate(SQ_BITS):
        if have & bit and struct.unpack_from("<Q", data, STORY_WHEN + 8 * k)[0] > saved_ft:
            have &= ~bit                       # newer than the save: never paid for there
    return have, path


def village_lines(ctx: Context) -> tuple[list[gm.Fact], tuple[float | None, str]]:
    out: list[gm.Fact] = []
    add = lambda text, ok=False, sub=False, due=None, kind=None: out.append(  # noqa: E731
        gm.Fact(VILLAGE_TIMERS, text, ok, sub, due, kind))
    # The next natural island event.
    queue = story_queue(ctx.village)
    blocked = queue is not None and queue[0] & (SQ_PICK | SQ_CUSTOM)
    if queue is not None:
        ctx.village.notes.append(f"Read: {queue[1]}.")
    if ctx.paused and ctx.event_paused_left is not None:
        event = (None, f"after {gm.duration(ctx.event_paused_left)} of real-life play once unpaused, the same at "
                       "every speed")
    elif ctx.event_next is not None:
        event = (ctx.event_next, gm.when(ctx.event_next) + (" (when the village is next played)"
                                                             if ctx.event_next <= ctx.village.now else ""))
    else:
        event = (None, "not in this save (its timer is missing); the game sets a new one when the village is played")
    if blocked:
        # The owner: a Custom or Picked island event is never listed here, only that one delays the natural one.
        add("A purchased island event is pending and delays the natural one, which is timed afresh after it.",
            gm.SAVE)
        event = (None, "after a pending purchased event, timed afresh then")
    else:
        add(f"Next natural island event: {event[1]}.", gm.SAVE, due=event[0], kind="next" if event[0] else None)
    if ctx.event_rule:
        out.append(gm.Fact(VILLAGE_TIMERS, ctx.event_rule, gm.RUNNING, True))
    if ctx.event_running:
        out.append(gm.Fact(VILLAGE_TIMERS, ctx.event_running, False, True))
    if queue is not None and queue[0] & SQ_SKIP:
        add("A Choose Time Skip Amount purchase is still under way (the patcher's queued purchases file).", gm.SAVE)

    # Puzzles under way.
    if ctx.puzzles:
        add("Puzzles under way: " + "; ".join(f"{name} {got} of {need}" for name, got, need in ctx.puzzles) + ".",
            gm.SAVE)
    out.extend(ctx.village_extra)
    return out, event


# ---------------------------------------------------------------------------
# Vital statistics
# ---------------------------------------------------------------------------


def _boost(amount: float, mastery: float) -> float:
    import vv_game_mechanics_farmers as farmers
    return farmers.boosted(amount, mastery)


def meal_multiplier(village: gm.Village) -> int | float:
    """Hungrier Villagers' (0.1-10x Meals) multiplier in the game: k when both of the row's meal sites
    (data/vv<N>_hungrier_villagers_feature.json) hold -2 x k (whole food: 0.5 to 64 in halves); when they hold the
    normal -2, the number in "VVFP Meal Scale.txt" beside the meal companion if it is one the companion acts on (2 x N
    not whole food, e.g. 0.3: 0.6 food a meal on average); else 1 -- also when the row is not known to be in the
    game or its executable is not found or holds no consistent multiplier."""
    import json
    from pathlib import Path
    game = village.game
    exe = getattr(village, "exe", None)
    if village.has(f"vv{game}_hungrier_villagers") is not True or exe is None:
        return 1
    try:
        manifest = json.loads((Path(__file__).resolve().parents[1] / "data"
                               / f"vv{game}_hungrier_villagers_feature.json").read_text(encoding="utf-8"))
        data = Path(exe).read_bytes()
        values = {struct.unpack_from("<b", data, int(site["offset"], 16))[0] for site in manifest["patches"]}
    except (OSError, ValueError, KeyError, TypeError, struct.error):
        return 1
    if len(values) != 1:
        return 1
    value = next(iter(values))
    if value == -2:
        # The bytes are the normal meal: the companion's number, if it is one the companion acts on.
        import patcher_files
        try:
            raw = (Path(exe).parent / patcher_files.PATCHER_FILES_FOLDER / "VVFP Meal Scale.txt").read_bytes()[:15]
            whole, _, tenth = raw.decode("ascii").strip().partition(".")
            tenths = min(int(whole or "0") * 10 + (int(tenth[:1]) if tenth[:1] else 0), 100)
        except (OSError, UnicodeDecodeError, ValueError):
            return 1
        return tenths / 10 if tenths >= 1 and tenths % 5 else 1
    # 0.5 to 10 in halves (the slider goes to 10; the owner, 2026-11-17).
    if value >= 0:
        return 1
    return -value // 2 if -value % 2 == 0 else -value / 2


def eat_per_unit(ctx: Context, food: int | None = None, level: int | None = -1) -> float:
    """Food one villager eats an age unit on average at the save's difficulty (or `level`) and food store, times
    Hungrier Villagers' multiplier when the game has it (both the meal and the difficulty's extra)."""
    food = ctx.food if food is None else food
    level = ctx.difficulty if level == -1 else level
    extra = 0.0
    if level == 2 or (level == 1 and food >= ctx.extra_from):
        extra = 0.76 * 2
    return (2.0 + extra) * ctx.meals




def vitals_lines(ctx: Context, everyone: list[Person] | None, soonest, event) -> list[gm.Fact]:
    out: list[gm.Fact] = []
    add = lambda text, ok=False, sub=False, due=None, kind=None: out.append(  # noqa: E731
        gm.Fact(VITALS, text, ok, sub, due, kind))
    sub = lambda text, ok=False, due=None, kind=None: add(text, ok, True, due, kind)  # noqa: E731
    on = gm.speed_name(ctx.speed)
    level = ctx.difficulty
    level_words = difficulty_words(level)

    # At a glance, first (the owner, 2026-11-12: "the most essential data players should know. simple sweet and to the
    # point"): one short line each -- next refills, villagers at 100% health, mushrooms, food eaten, next technology.
    if everyone is not None:
        for text in glance_lines(ctx, everyone):
            sub(text, True)

    # 0. Time and units (the owner, 2026-10-24: every time says whether it is real-life or in-game time).
    # The owner, 2026-10-27: game time vs real time, the page's clock key (gm.time_units_lines, also on general pages).
    out.extend(gm.time_units_lines(gm.TIME_UNITS, ctx.speed))

    # 1. The game's speed, difficulty and time away -- every figure below uses them.
    away = max(0.0, ctx.village.now - ctx.last)
    counted = 0.0 if ctx.paused else (gm.counted_away(ctx.game, away, ctx.speed) or 0.0)
    add(f"Speed {on}" + (" (saved paused)" if ctx.paused else "") + f", difficulty {level_words}. Every figure below "
        "is at this speed and difficulty.", gm.SAVE)
    # The owner, 2026-11-19: "the number of hours since the save was played should be shown in vital statistics" --
    # its own line, answer first, so Minimal Detail keeps it too.
    # The owner, 2026-11-19: "vital statistics should show how many hours since the save was created. both save
    # created and save played should show hours, then days, years etc."
    if ctx.created is not None and ctx.created <= ctx.village.now:
        add(f"Time since save was created: {gm.hours_days_years(ctx.village.now - ctx.created)} (real time; created "
            f"{gm.when(ctx.created)}).", gm.SAVE)
    add(f"Time since save was last played: {gm.hours_days_years(away)} (real time; last saved {gm.when(ctx.last)}). "
        f"{gm.duration(counted)} of that would count if it were played now.", gm.SAVE)
    if everyone is not None:
        line = profession_line(ctx.game, everyone)
        if line:
            add(line, gm.SAVE)

    # 2. Food and its sources.
    add(f"Food in storage: {ctx.food:,}.", gm.SAVE)
    for s in ctx.sources:
        amount = "" if s.amount is None else f"{s.amount:,}" + (f" of {s.cap:,}" if s.cap else "")
        text = f"{s.name}: {amount}" if amount else s.name
        if s.refill_words:
            text += f"; {s.refill_words}"
        if s.next_refill is not None:
            text += f"; next refill {gm.when(s.next_refill)}"
        moment, fill = fill_time(ctx, s)
        # A time worked out from the refill rule is no plain save value: it carries the label.
        ok = s.verified if moment is None and not fill.startswith("full after") else (
            s.rule if s.verified in gm.TRUSTED else False)
        due = s.next_refill if s.next_refill is not None and s.next_refill > ctx.village.now else (
            moment if moment is not None and moment > ctx.village.now else None)
        if moment is not None and due != moment and moment > ctx.village.now:
            fill = fill.replace(" (", f", in {gm.duration(moment - ctx.village.now)} (", 1)   # its own countdown
        text += f"; {fill}"
        sub(text + ".", ok, due=due, kind="refill" if due else None)

    # 3. Tech points and collectibles.
    if ctx.tech is not None:
        add(f"Tech points: {ctx.tech:,}." + (f" {ctx.tech_words}" if ctx.tech_words else ""), gm.SAVE)
        import vv_game_mechanics_tech_time as tech_time
        out.extend(tech_time.lines(ctx, everyone))
    for text, ok in ctx.collectibles:
        add(text, ok)

    # 4. Mushrooms.
    avg = (1 - ctx.red_share) * ctx.brown + ctx.red_share * ctx.red
    # A patch is named only where it changes a figure shown, the normal game's value first (the owner, 2026-10-24).
    golden = (f" With the patcher's \"{gm.feature_name(GOLDEN_IDS[ctx.game])}\" (in this game): also 1 in 1,000,000 of "
              f"them a Golden Mushroom worth {_boost(100, ctx.mastery):g}." if ctx.golden else "")
    add(f"Mushrooms: {'Normal game: ' if ctx.golden else ''}brown worth {_boost(ctx.brown, ctx.mastery):g} food, red (rare) "
        f"{_boost(ctx.red, ctx.mastery):g}, {ctx.red_share:.0%} of them red.{golden}"
        + (f" {ctx.mushroom_words}" if ctx.mushroom_words else ""), gm.RUNNING)

    # 5. The soonest birth (the next natural island event is under Village timers only: it stood here too).
    if soonest is not None:
        add(f"Soonest birth: {soonest[1]}.", False, due=soonest[0], kind="due" if soonest[0] else None)
    elif everyone is not None:
        add("Soonest birth: nobody is carrying a baby.", gm.SAVE)

    # 6. Population and its limit.
    if everyone is None:
        add("Population: the villager table could not be read.", gm.SAVE)
        return out + list(ctx.vitals_extra)
    members = tribe(everyone)
    babies = sum(p.babies for p in members if p.carrying)
    heathens = len(everyone) - len(members)
    words = f"Population: {len(members)} villager{'s' if len(members) != 1 else ''}"
    if babies:
        words += f" and {babies} bab{'ies' if babies != 1 else 'y'} on the way ({len(members) + babies} in all, as the game counts it)"
    add(words + ".", gm.SAVE)
    if ctx.limit is not None:
        sub(ctx.limit[0][0].upper() + ctx.limit[0][1:] + ".", ctx.limit[1])
    if heathens:
        sub(f"Heathens outside the tribe: {heathens}, left out of every count and total on this page and never "
            "counted in the patcher's Village Statistics.", gm.SAVE)
    out.extend(ctx.vitals_extra)

    # 7. Food sustainability (estimates).
    out.extend(food_estimates(ctx, members))
    return out


def _next_refill_words(ctx: Context, s: Source) -> str | None:
    """A limited source's next refill in real time; None for one that does not refill or never runs out."""
    if s.unlimited or not s.step or not s.interval:
        return None
    if ctx.paused:
        return f"{s.name} after {gm.duration(s.first_in if s.first_in is not None else s.interval)} of play once you unpause"
    moment = s.next_refill if s.next_refill is not None else s.next_at
    if moment is None:
        if s.first_in is not None:
            return f"{s.name} after {gm.duration(s.first_in)} more of play"
        return f"{s.name} within {gm.duration(s.interval)} of play"
    if moment <= ctx.village.now:
        return f"{s.name} as soon as you play the village"
    return f"{s.name} at {gm.when(moment)} (in {gm.duration(moment - ctx.village.now)})"


def shortfall_hour(ctx: Context, eaters: int) -> tuple[float, float, float]:
    """The one shortfall both At a glance and the Food estimates give: (food the villagers who eat eat a real-life
    hour, food the sources refill a real-life hour, the first less the second), at the save's speed.  The eating is
    the game's eating step (eat_per_unit); the refills follow refills(): a source that is full now adds nothing until
    it is picked (the owner, 2026-10-24), Food Mastery applied."""
    units_hour = 3600.0 / ctx.unit
    eaten = eaters * eat_per_unit(ctx) * units_hour
    refilled = refills(ctx)[1]
    return eaten, refilled, eaten - refilled


def on_refills(ctx: Context) -> float:
    """The villagers the refills alone keep fed, At a glance's and the Food estimates' one figure: what refills()
    refills an age unit (a source that is full now adds nothing until it is picked, the owner, 2026-10-24; Food
    Mastery applied) over what one villager eats an age unit (eat_per_unit); 0 when no one eats."""
    per_unit = eat_per_unit(ctx)
    return refills(ctx)[0] / per_unit if per_unit else 0.0


def food_eaters(members: list[Person]) -> int:
    """The population the food figures plan for: every villager who eats AND every nursing baby, as if each ate (the
    owner, 2026-12-04: "for planning ahead: in game mechanics please account for the current population number for
    villagers who eat. even if some of that is taken by nursing babies, the food needed to sustain the village should
    be calculated as if all the villagers ate food.").  The game's own eating step feeds only villagers (VV1
    0x42ECCC and the later games' life ticks), so this plans for the babies before they eat."""
    return sum(1 for p in members if not p.golden) + sum(p.babies for p in members if p.carrying)


def glance_lines(ctx: Context, everyone: list[Person]) -> list[str]:
    """Vital statistics' short summary, from the same figures as the Food estimates below (real-life time, the
    save's speed)."""
    members = tribe(everyone)
    on = gm.speed_name(ctx.speed)
    eaters = food_eaters(members)
    per_unit = eat_per_unit(ctx)
    units_hour = 3600.0 / ctx.unit
    per_hour = eaters * per_unit * units_hour
    # The refills as refills() counts them, as in the Food estimates: a full source adds nothing until it is picked.
    _, refill_hour, on_sources = refills(ctx)
    gap = shortfall_hour(ctx, eaters)[2]
    nexts = [w for w in (_next_refill_words(ctx, s) for s in ctx.sources) if w]
    out = [f"At a glance (estimates, in real-life time at {on} speed):",
           "Next refills (real time): " + ("; ".join(nexts) if nexts else "no food source here runs out and refills") + "."]
    if per_unit:
        day = max(0.0, ctx.food - (ctx.low_food + 1) + on_sources + refill_hour * 24) / (per_unit * units_hour * 24)
        out.append(f"Villagers the food can keep at 100% health: about {on_refills(ctx):,.1f} on the "
                   f"refills alone; about {day:,.1f} for the next 24 real-life hours on {on} speed, counting the food in storage and on the "
                   f"sources too. You have {eaters} to feed (nursing babies do not eat; they are counted only to plan ahead)"
                   + (" (fishing can feed more, as far as your farmers bring it in)"
                      if any(s.unlimited for s in ctx.sources) and fishing_supply(ctx, eaters * per_unit) is None
                      else "") + ".")
    out.extend(fishing_lines(ctx, eaters, per_unit, short=True))
    if gap > 0:
        brown, red = _boost(ctx.brown, ctx.mastery), _boost(ctx.red, ctx.mastery)
        fish = fishing_supply(ctx, gap / units_hour)
        live = fishing_catches(ctx, fish, gap / units_hour)[0] if fish is not None else None
        out.append(f"Mushrooms to make up the shortfall: your villagers eat about {gap:,.0f} more food a real-life hour on {on} speed "
                   f"than the refills bring, so about {gap / brown:,.1f} brown or {gap / red:,.1f} red mushrooms a "
                   f"real-life hour" + (f", or {gap / _boost(100, ctx.mastery):,.1f} golden" if ctx.golden else "")
                   + (f"; or fishing: about {live:,.1f} catches a real-life hour ({_plural(fish.live_needed)} live)"
                      if live is not None else "") + ".")
    else:
        out.append("Mushrooms to make up the shortfall: none needed, the refills bring more than your villagers eat.")
    out.append(f"Food your villagers eat: about {per_hour * 8:,.0f} in 8 real-life hours and {per_hour * 24:,.0f} in 24, on {on} speed.")
    if ctx.tech is not None:
        import vv_game_mechanics_tech_time as tech_time
        tech = tech_time.glance(ctx, everyone)
        if tech:
            out.append(tech)
    return out


def food_estimates(ctx: Context, members: list[Person]) -> list[gm.Fact]:
    out: list[gm.Fact] = []
    add = lambda text, sub=False, ok=False: out.append(gm.Fact(VITALS, text, ok, sub))  # noqa: E731
    on = gm.speed_name(ctx.speed)
    mothers = [p for p in members if p.carrying]
    eaters_now = [p for p in members if not p.golden]
    # The game's own eating step feeds only villagers (VV1 0x42ECCC and the later games' life ticks), but the figures
    # plan for every nursing baby as if it ate too (food_eaters, the owner, 2026-12-04).
    eaters = food_eaters(members)
    babies = eaters - len(eaters_now)
    per_unit = eat_per_unit(ctx)
    units_hour = 3600.0 / ctx.unit
    per_hour = eaters * per_unit * units_hour
    level = ctx.difficulty
    add(f"Food estimates (estimates, not the game's own figures), on {on} speed at difficulty "
        f"{difficulty_words(level)}:")
    add(f"Population for food: {eaters} ({len(eaters_now)} villager{'s' if len(eaters_now) != 1 else ''} who eat and "
        f"{babies} nursing bab{'ies' if babies != 1 else 'y'}; nursing babies do not eat, they are counted only to plan "
        f"ahead for when they are born; {len(mothers)} nursing mother{'s' if len(mothers) != 1 else ''})"
        + ("; the Golden Child never eats" if any(p.golden for p in members) else "")
        + ("; Heathens outside the tribe never eat" if ctx.game == 5 else "") + ".", True, gm.SAVE)
    add(f"Eating: {ctx.food_words}"
        + (f" With the patcher's \"Hungrier Villagers (0.1-10x Meals)\" at x{ctx.meals} in this game, every meal and "
           "extra takes that many times the food." if ctx.meals != 1 else "")
        + f" That is {per_unit:g} food a villager each age unit now, "
        f"{per_unit * units_hour:g} per real-life hour on {on} speed.", True, gm.RUNNING)
    # The refills (the owner, 2026-10-24: "count the amount of food refilled from the food sources that refill"):
    # every source's refill an age unit, at the save's speed, Nature level, difficulty and patches as its game's
    # module worked it out (Source.per_unit), times Food Mastery.  A source that is full now adds nothing until it is
    # picked; the others are taken to be picked as their food lands, so it counts once picked.
    refill_unit, refill_hour, on_sources = refills(ctx)
    net_hour = refill_hour - per_hour
    add(f"Food eaten: about {per_hour:,.0f} per real-life hour; refilled on the sources about {refill_hour:,.0f} per "
        f"real-life hour; net change about {net_hour:+,.0f} per real-life hour. All on {on} speed: eating and "
        "refills follow the game's clock.", True)
    add("The refills land on the sources, not in storage: they count here once farmers pick them, as these figures "
        "take it; a full source adds nothing until it is picked.", True)
    stay = ctx.low_food + 1
    for hours in (8, 24):
        gross = per_hour * hours + stay
        net_need = max(0.0, gross - refill_hour * hours - on_sources)
        add(f"Food needed for 100% health over {hours} real-life hours of play on {on} speed: about {net_need:,.0f} "
            f"from storage, which holds {ctx.food:,} ("
            + ("enough" if ctx.food >= net_need else f"short by {net_need - ctx.food:,.0f}") + "). "
            f"That is about {gross:,.0f} in all (the eating, plus staying above {ctx.low_food:,}), less the "
            f"{refill_hour * hours:,.0f} the sources refill in that time and the {on_sources:,} already on them.", True)
    add(f"100% health needs: more than {ctx.low_food:,} food at every age unit (at or below it meals are skipped and "
        "health is lost), no sickness, and time: a healthy villager regains 1 health on about half the age units.",
        True, gm.RUNNING)

    add(f"Refills: about {refill_hour:,.0f} food per real-life hour on {on} speed back on the sources"
        + (f" (Food Mastery x{ctx.mastery:g})" if ctx.mastery != 1 else "") + "; "
        + ("; ".join(f"{s.name} {_source_hour(ctx, s):,.0f}" + (" (full now)" if _full(s) else "")
                     for s in ctx.sources if s.per_unit) or "none refill") + ".", True)
    if per_hour > 0:
        hours_store = ctx.food / per_hour
        add(f"Storage alone, with nothing picked, lasts {gm.about(hours_store * 3600)} of real-life play on {on} speed"
            + (f", to about {gm.when(ctx.village.now + hours_store * 3600)} if played from now" if not ctx.paused and hours_store * 3600 < gm.TEN_YEARS else gm.never_note(hours_store * 3600))
            + ".", True)
        total = ctx.food + on_sources
        if net_hour < 0:
            lasts = total / -net_hour * 3600
            add(f"Storage, the food on the sources ({on_sources:,}) and their refills, all picked: "
                f"{gm.about(lasts)} of real-life play on {on} speed"
                + (f", to about {gm.when(ctx.village.now + lasts)} if played from now" if not ctx.paused and lasts < gm.TEN_YEARS else gm.never_note(lasts))
                + ".", True)
        else:
            add(f"Storage, the food on the sources ({on_sources:,}) and their refills, all picked: the refills keep up "
                "with the eating, so it lasts while farmers bring it in.", True)
    per_villager_unit = per_unit
    if per_villager_unit:
        add(f"Sustainable population on the refills alone: about {on_refills(ctx):,.1f} villagers "
            f"(refills {refill_unit:,.2f} food per age unit, each villager eats {per_villager_unit:g})"
            + ("; fishing adds without limit, as far as the farmers bring it"
               if any(s.unlimited and not s.capped_words for s in ctx.sources) else "")
            + "".join(f"; {s.capped_words}" for s in ctx.sources if s.unlimited and s.capped_words) + ".", True)
    # Fishing counted as a food source: the farmers and catches that feed the village on it alone (or, before it is
    # open, what opens it).
    for text in fishing_lines(ctx, eaters, per_unit):
        add(text, True, gm.RUNNING)
    gap = shortfall_hour(ctx, eaters)[2]
    if gap > 0:
        brown, red = _boost(ctx.brown, ctx.mastery), _boost(ctx.red, ctx.mastery)
        line =(f"To fill the gap of about {gap:,.0f} food per real-life hour on {on} speed: {gap / brown:,.0f} brown or {gap / red:,.0f} "
                f"red mushrooms per real-life hour ({gap * 24 / brown:,.0f} or {gap * 24 / red:,.0f} per real-life day)")
        if ctx.golden:
            line += f", or {gap / _boost(100, ctx.mastery):,.1f} Golden Mushrooms"
        if ctx.mushrooms_an_hour is not None:
            supply = ctx.mushrooms_an_hour * ((1 - ctx.red_share) * brown + ctx.red_share * red)
            line += (f"; random mushrooms bring at most about {supply:,.0f} per real-life hour while playing, which "
                     + ("covers it" if supply >= gap else "does not cover it"))
        fish = fishing_supply(ctx, gap / units_hour)
        if fish is not None:
            live, caught = fishing_catches(ctx, fish, gap / units_hour)
            line += ("; or fishing: " + "; ".join(
                ([f"live about {live:,.1f} catches per real-life hour ({_plural(fish.live_needed)})"]
                 if live is not None else [])
                + ([f"while catching up about {caught:,.1f} catches for each real-life hour of time away counted "
                    f"({_plural(fish.catch_up_needed)})"] if caught is not None else [])))
        add(line + ".", True)
    else:
        add("The refills cover the eating: no mushrooms are needed.", True)
    bonus = ctx.catch_up_bonus(members) if callable(ctx.catch_up_bonus) else None
    if bonus is not None:
        add(bonus[1], True, gm.RUNNING)
    if callable(ctx.food_extra):
        for text in ctx.food_extra(ctx, members):
            add(text, True, gm.RUNNING)
    out.extend(farmer_lines(ctx, eaters, per_unit, bonus[0] if bonus else 0.0))
    if ctx.farmer_words:
        add(ctx.farmer_words, True)
    add("How many villagers farm now is not kept in the save.", True, gm.SAVE)

    # Time away: the closed-game estimates.
    if ctx.paused:
        add("Saved paused: no time away is counted, so nothing is eaten while the game is closed.", True, gm.RUNNING)
    else:
        for hours in (8, 24):
            counted = gm.counted_away(ctx.game, hours * 3600, ctx.speed) or 0.0
            eaten = eaters * per_unit * counted / ctx.unit
            credited = closed_refills(ctx, hours * 3600)
            # The bonus comes with the job turns: every counted unit but the last 2.
            added = bonus[0] * max(0.0, counted / ctx.unit - 2) if bonus else 0.0
            if callable(ctx.closed_budget):
                credited, added = ctx.closed_budget(ctx, members, counted, credited, added)
            add(f"Closed for {hours} real-life hours: net change about {credited + added - eaten:+,.0f} food once the "
                f"refills are picked. Of that time {gm.duration(counted)} counts as time away on {on} speed, so about "
                f"{eaten:,.0f} food is eaten while catching up; the refills missed while closed add about "
                f"{credited:,.0f} on the sources (each stops at its limit)"
                + (f"; the Cooking Pit adds about {added:,.0f} straight to storage" if bonus else "") + ".", True)
    return out


def _farmed(ctx: Context, prefix: str) -> tuple[list[Source], bool, float, float]:
    """The sources a farming trip draws on (their names start with `prefix`): (them, never runs out, what they
    regrow an age unit, what is on them now), in the source's own units (a berry, a noni, a crop: a trip takes as
    many as the food it brings before Food Mastery)."""
    group = [s for s in ctx.sources if prefix and s.name.startswith(prefix)]
    return (group, any(s.unlimited for s in group), sum(s.per_unit for s in group),
            sum(max(0, s.amount or 0) for s in group))


def _shared(rows: list[tuple[str, float, float]], eaten: float) -> tuple[list[tuple[str, float]], float]:
    """Farmers spread over the sources for the fewest in all: the sources that bring the most food per farmer
    first, each only as far as it regrows.  rows: (name, food one farmer brings, most the source gives), in the
    same time span as `eaten`.  ((name, farmers) for each used, the food still short)."""
    left, used = eaten, []
    for name, brought, most in sorted(rows, key=lambda row: -row[1]):
        if left <= 1e-9 or brought <= 0 or most <= 0:
            continue
        take = min(left, most)
        used.append((name, take / brought))
        left -= take
    return used, max(0.0, left)


def _spread(used: list[tuple[str, float]]) -> str:
    return ", ".join(f"about {n:,.1f} on {name}" for name, n in used)


def _plural(n: int) -> str:
    return f"{n:,} farmer" + ("" if n == 1 else "s")


def fishing_foods(ctx: Context, expert: bool = False) -> dict[str, tuple[float, float]] | None:
    """The fishing trip's average food a paying catch (live, while catching up), before Food Mastery, where the
    game's module gives one: The Secret City's Tribal Chief directing the sea (`fishing_food`), or an expert fisher's
    crabs (`fishing_expert`)."""
    if expert:
        return {ctx.fishing_trip: ctx.fishing_expert[1:3]} if ctx.fishing_expert else None
    return {ctx.fishing_trip: ctx.fishing_food} if ctx.fishing_food else None


def fishing_supply(ctx: Context, eaten_unit: float, expert: bool = False):
    """Unlimited fishing as a food source: what one farmer with Farming farmers.FARMING_SHOWN (`expert`: the
    expert fisher's Farming, crabs included) brings at it (a vv_game_mechanics_farmers.Supply, Food Mastery applied),
    or None while it is not open in this save (no source its trip draws on never runs out, or the trip brings
    nothing)."""
    import vv_game_mechanics_farmers as farmers
    entry = next((row for row in ctx.trips if ctx.fishing_trip and row[0] == ctx.fishing_trip), None)
    if entry is None or eaten_unit <= 0 or (expert and not ctx.fishing_expert):
        return None
    key, food, prefix = entry
    if not _farmed(ctx, prefix)[1]:
        return None
    _, found = farmers.supplies(ctx.game, {key: food}, ctx.speed, ctx.unit, ctx.mastery, ctx.food, eaten_unit,
                                **({"farming": ctx.fishing_expert[0]} if expert else {}),
                                foods=fishing_foods(ctx, expert))
    found = [s for s in found if s.catch_up_unit > 0 or s.live_hour]
    return found[0] if found else None


def fishing_catches(ctx: Context, s, eaten_unit: float) -> tuple[float | None, float | None]:
    """Catches that bring food per real-life hour to feed `eaten_unit` an age unit on fishing alone: (live play,
    each real-life hour of time away counted while catching up), at the save's speed; None where none come."""
    hour = 3600.0 / ctx.unit
    live = eaten_unit * hour / s.live_food if s.live_hour and s.live_food else None
    caught = eaten_unit * hour / s.catch_up_food if s.catch_up_unit > 0 and s.catch_up_food else None
    return live, caught


# The Origins Food Point Doubler and fishing, as each game's doubler is built in v1.35.97 (PR #805's whitelists,
# docs/doubler-composition-audit.md): every game doubles each catch -- A New Home fish 0x43AF41, The Lost Children
# fish 0x463317 and the big catch 0x463369, The Secret City fish 0x458EEA and crab 0x458FE6, The Tree of Life fish
# 0x4645B5 and Golden Fish 0x464600, New Believers lake fish 0x46D7A1.
DOUBLES_FISHING = {1: True, 2: True, 3: True, 4: True, 5: True}


def _doubler_note(ctx: Context) -> str:
    """The Origins Food Point Doubler and fishing, with its patch in this game."""
    if ctx.village.has(f"vv{ctx.game}_enable_origins_exclusive_features") is not True:
        return ""
    if not DOUBLES_FISHING[ctx.game]:
        return " The Origins Food Point Doubler does not double fishing in this game."
    return (" An owned Origins Food Point Doubler doubles each catch's food, so half as many catches and farmers "
            "would do; whether this save owns one is not read here.")


def _fishing_parts(ctx: Context, s, eaten_unit: float) -> list[str]:
    live, caught = fishing_catches(ctx, s, eaten_unit)
    parts = []
    if live is not None:
        parts.append(f"live, {_plural(s.live_needed)} bringing about {live:,.1f} catches per real-life hour "
                     f"({s.live_food:,.4g} food a catch)")
    if caught is not None:
        parts.append(f"while catching up, {_plural(s.catch_up_needed)} bringing about {caught:,.1f} catches for each "
                     f"real-life hour of time away counted ({s.catch_up_food:,.4g} food a catch)")
    return parts


def fishing_lines(ctx: Context, eaters: int, per_unit: float, short: bool = False) -> list[str]:
    """Fishing as a food source, the answer first: the farmers and catches per real-life hour that feed every
    villager who eats on fishing alone, live and while catching up, and the same for expert fishers where crabs come
    (A New Home, The Secret City); while it is not open, that it is not counted and what opens it.  `short`: At a
    glance's version, without how it is worked out."""
    eaten_unit = eaters * per_unit
    s = fishing_supply(ctx, eaten_unit)
    if s is None:
        return ([f"Fishing is not counted as a food source yet: {ctx.fishing_unlock}"]
                if ctx.fishing_unlock and eaten_unit > 0 else [])
    import vv_game_mechanics_farmers as farmers
    on = gm.speed_name(ctx.speed)
    head = (f"Fishing never runs out: to feed all {eaters} who eat on fishing alone ({eaten_unit * 3600.0 / ctx.unit:,.0f} "
            f"food per real-life hour on {on} speed) takes " + "; ".join(_fishing_parts(ctx, s, eaten_unit)) + ".")
    out = [head if short else
           head + f" The farmers have Farming {farmers.FARMING_SHOWN} and the catches are the ones whose Farming "
           "check passes" + (f" (Food Mastery x{ctx.mastery:g} included)" if ctx.mastery != 1 else "")
           + (f"; {ctx.fishing_food_words}" if ctx.fishing_food_words else "") + "." + _doubler_note(ctx)]
    expert = fishing_supply(ctx, eaten_unit, expert=True)
    if expert is not None:
        out.append(f"Expert fishers (Farming {ctx.fishing_expert[0]}; {ctx.fishing_expert[3]}), to feed the same "
                   f"village on {on} speed: "
                   + "; ".join(_fishing_parts(ctx, expert, eaten_unit)) + ".")
    return out


def farmer_lines(ctx: Context, eaters: int, per_unit: float, bonus_unit: float = 0.0) -> list[gm.Fact]:
    """The Farmers needed lines: for each food source, the farmers a village living on it alone needs, with what
    the source regrows, while catching up (the game's job turns) and in live play (the measured trips); then all the
    sources together.  From src/vv_game_mechanics_farmers.py.  Mushrooms are left out (the owner, 2026-11-06)."""
    import vv_game_mechanics_farmers as farmers
    out: list[gm.Fact] = []
    add = lambda text, ok=gm.RUNNING: out.append(gm.Fact(VITALS, text, ok, True))  # noqa: E731
    eaten_unit = eaters * per_unit
    if eaten_unit <= 0:
        return out
    trips = {key: food for key, food, _ in ctx.trips}
    prefixes = {key: prefix for key, _, prefix in ctx.trips}
    turns, supply = farmers.supplies(ctx.game, trips, ctx.speed, ctx.unit, ctx.mastery, ctx.food, eaten_unit,
                                     foods=fishing_foods(ctx))
    # A source farmed live only (The Tree of Life's fruit: no job turn goes to it while catching up) stays, for live
    # play; the food the game adds by itself while catching up (its Cooking Pit) is taken off what farmers must bring.
    supply = [s for s in supply if s.catch_up_unit > 0 or s.live_hour]
    if not supply:
        return out
    caught_unit = max(0.0, eaten_unit - bonus_unit)
    on = gm.speed_name(ctx.speed)
    hour = 3600.0 / ctx.unit
    eaten_hour = eaten_unit * hour
    add(f"Farmers needed, each with Farming {farmers.FARMING_SHOWN} and set to one food source: the village eats "
        f"{eaten_unit:,.1f} food each counted age unit, {eaten_hour:,.0f} per real-life hour of play on {on} speed. "
        "Each source is shown as if the village lived on it alone, counting what it regrows, then all of them "
        "together. Mushrooms are left out: only children pick them, and only in live play when dropped on them."
        + (" The Lost Children's farmers cannot be kept on one source: the game picks one for each trip by itself "
           "(Chances: Which food a farmer gathers), so a source's count here is of farmers whose every trip goes to "
           "it, and it takes more farmers than that when the game sends some of them elsewhere." if ctx.game == 2 else ""))
    catch_rows, live_rows = [], []
    fish_name = None
    for s in supply:
        prefix = prefixes.get(s.trip.key, "")
        group, endless, units, units_on = _farmed(ctx, prefix)
        # Food Mastery boosts the food a trip credits, rounded as the game does, not what it takes from the source:
        # each unit taken is worth the boosted food ÷ the food before it (New Believers' 7-crop harvest: 10 food at
        # level 2), while catching up and live each with their own trip size.
        base, base_caught = farmers.trip_food(trips[s.trip.key])
        raw = (base_caught if base_caught is not None else
               s.trip.catch_up_food if s.trip.catch_up_food is not None else base)
        worth = s.catch_up_food / raw if raw else 1.0
        live_raw = float((s.trip.live_food or {}).get(ctx.speed, base))
        live_worth = s.live_food / live_raw if live_raw else 1.0
        regrow, on_it = units * worth, units_on * worth
        # The source's own name without its notes ("Fish: no limit, ...", "Fishing (Farming level 3, ...)").
        name = (group[0].name.split(":")[0].split(" (")[0] if len(group) == 1 else
                f"{prefix.strip()}s ({len(group)})" if group else s.trip.key[0].upper() + s.trip.key[1:])
        share = "" if s.share == 1 else f" x {s.share:.3g} reaching the food bin"
        workers = (s.trip.max_workers or {}).get(ctx.speed)
        # The answer first (the farmers needed), then whether the source can feed the village alone, then how one
        # farmer's food is worked out, then the live cap on how many can work it at once.
        if s.catch_up_unit > 0:
            words = f"{name} alone: while catching up, {_plural(s.catch_up_needed)}"
        else:
            words = (f"{name} alone: while catching up no farmer is sent to it (the game adds the Cooking Pit's food "
                     "by itself instead, above)")
        if s.live_hour:
            words += f"; live, {_plural(s.live_needed)}"
        if endless or not group:
            words += ". It never runs out"
            most = float("inf")
            if endless and s.trip.key == ctx.fishing_trip:
                fish_name = name
                live, caught = fishing_catches(ctx, s, eaten_unit)
                words += ": " + " and ".join(
                    ([f"about {live:,.1f} catches per real-life hour live"] if live is not None else [])
                    + ([f"about {caught:,.1f} for each real-life hour of time away counted while catching up"]
                       if caught is not None else [])) + " feed the village"
                expert = fishing_supply(ctx, eaten_unit, expert=True)
                if expert is not None:
                    live, caught = fishing_catches(ctx, expert, eaten_unit)
                    words += (f"; expert fishers (Farming {ctx.fishing_expert[0]}, crabs included): "
                              + "; ".join(([f"live, {_plural(expert.live_needed)} and about {live:,.1f} catches per "
                                            "real-life hour"] if live is not None else [])
                                          + ([f"while catching up, {_plural(expert.catch_up_needed)} and about "
                                              f"{caught:,.1f} catches for each real-life hour of time away counted"]
                                             if caught is not None else [])))
        elif regrow >= eaten_unit:
            words += (f". It regrows {regrow:,.1f} food each age unit ({regrow * hour:,.0f} per real-life hour on {on} "
                      "speed), as much as the village eats or more: it can feed the village alone")
            most = regrow
        else:
            most = regrow
            grows = (f"it regrows only {regrow:,.1f} food each age unit ({regrow * hour:,.0f} per real-life hour on "
                     f"{on} speed)" if regrow else "it never grows back")
            # In the answer's own sentence, so Minimal Detail (first sentence only) never shows the farmer count
            # without it (Codex on #796).
            words += f", but it cannot feed the village alone: {grows} against {eaten_unit:,.1f} eaten"
            if on_it:
                lasts = on_it / (eaten_unit - regrow) * ctx.unit
                words += (f"; the {on_it:,.0f} food on it now lasts {gm.about(lasts)} of counted catch-up "
                          f"time or live play on {on} speed")
            if regrow:
                words += f", then it feeds about {regrow / per_unit:,.1f} villagers"
        brings = []
        if s.catch_up_unit > 0:
            brings.append(f"{s.catch_up_unit:,.1f} food each counted age unit while catching up ({turns} job turns x "
                          f"{s.turn_trips:.3f} trips a turn x {s.pays:.0%} passing the Farming check{share} x "
                          f"{s.catch_up_food:g} food)")
        if s.live_hour:
            brings.append(f"{s.live_hour:,.0f} food per real-life hour live on {on} speed (food once every "
                          f"{s.cycle:g} real-life seconds, {s.live_food:g} each)")
        if brings:
            words += ". One farmer brings " + " and ".join(brings)
        if s.live_hour and workers:
            cap_hour = workers * s.live_hour
            words += (f". Only about {workers:g} villagers can work it at once on {on} speed (an estimate: its 4 fruit "
                      f"spots each free themselves after 45 seconds on the game's clock), so it brings at most about "
                      f"{cap_hour:,.0f} food per real-life hour, enough for about {cap_hour / (per_unit * hour):,.1f} "
                      "villagers" + (" (not enough for this village alone)" if cap_hour < eaten_hour else ""))
        add(words + ".")
        if s.catch_up_unit > 0:
            catch_rows.append((name, s.catch_up_unit, most))
        if s.live_hour:
            live_most = most if endless or not group else units * live_worth * hour
            if workers:
                live_most = min(live_most, workers * s.live_hour)
            live_rows.append((name, s.live_hour, live_most))
    used, short = _shared(catch_rows, caught_unit)
    words = (f"All food sources together: while catching up, {_plural(math.ceil(sum(n for _, n in used) - 1e-9))} "
             f"({_spread(used)}"
             + (f"; the Cooking Pit's {bonus_unit:,.1f} food each counted age unit taken off first" if bonus_unit else "")
             + ")")
    if live_rows:
        live_used, _ = _shared(live_rows, eaten_hour)
        words += f"; live, {_plural(math.ceil(sum(n for _, n in live_used) - 1e-9))} ({_spread(live_used)})"
    if short > 1e-9:
        # In the answer's own sentence, so Minimal Detail keeps the shortage beside the farmer count (Codex on #796).
        words += (f", but even with every source the village is short by about {short:,.1f} food each age unit, "
                  f"which the {ctx.food:,} in storage covers for {gm.about(ctx.food / short * ctx.unit)} on {on} "
                  "speed")
    words += (". Farmers go first to the sources that bring the most food per farmer, each only as far as it "
              "regrows; a source that never runs out takes the rest")
    if fish_name is not None:
        # Fishing's share of what the village eats, with all the sources together (the food its farmers bring).
        def fished(rows, spread):
            brought = {row[0]: row[1] for row in rows}
            return sum(n * brought[name] for name, n in spread if name == fish_name)
        shares = [f"{fished(catch_rows, used) / eaten_unit:.0%} while catching up"]
        if live_rows:
            shares.append(f"{fished(live_rows, live_used) / eaten_hour:.0%} live")
        words += f". Fishing brings about {' and '.join(shares)} of the food the village eats"
    add(words + ".")
    # The difficulty changes only the eating here (each game's eating step reads it; see DIFFICULTY_AT).
    by_level = []
    for level, level_name in DIFFICULTY.items():
        eats = eaters * eat_per_unit(ctx, level=level)
        catch = _shared(catch_rows, max(0.0, eats - bonus_unit))
        text = (f"{level_name} ({eat_per_unit(ctx, level=level):g} food a villager each age unit): "
                f"{_plural(math.ceil(sum(n for _, n in catch[0]) - 1e-9))} while catching up")
        if live_rows:
            live = _shared(live_rows, eats * hour)
            text += f", {math.ceil(sum(n for _, n in live[0]) - 1e-9):,} live"
        by_level.append(text + (" (short of food even so)" if catch[1] > 1e-9 else ""))
    add(f"Difficulty: it changes what each villager eats, and so the farmers needed with all food sources together "
        f"({ctx.food:,} food in storage): " + "; ".join(by_level) + ". This save is on "
        + difficulty_words(ctx.difficulty)
        + ". The trips, their Farming check, the regrowth and the food a trip brings are the same at every difficulty.")
    add("How it is worked out: farmers needed = the food eaten ÷ the food one farmer brings, rounded up. While "
        f"catching up each counted age unit runs at once: every villager who eats has its meal ({per_unit:g} food on "
        f"average now) and every working adult gets {turns} job turns, each a whole trip with no walking. So one "
        "farmer brings: job turns x the share of turns that farm its source x the share that pass the Farming check x "
        "the food a trip. Every regrowth missed while the game was closed is added when it is next played (each "
        "source stopping at its limit), so a source feeds the village on its own only if it regrows at least what "
        "the village eats.")
    add("Live, one farmer brings food once every so many real-life seconds, measured by running the game's villager "
        "update and choices frame by frame (failed checks, rests and other jobs included). The trips take the same "
        "real-life time at every speed, but the eating and the regrowth follow the speed (an age unit is "
        f"{gm.duration(ctx.unit)} of real-life play on {on} speed), so Slow needs fewer farmers live and Fast more. "
        "The trips, their times and the catch-up rules are under Food earned.")
    add("Only working adults farm: aged 14 or more, not sick, pregnant or nursing, with 20 health or more; while "
        "catching up the job turns stop for the last 2 counted age units, the eating does not.")
    return out


def fill_time(ctx: Context, s: Source) -> tuple[float | None, str]:
    """When `s` is full if nobody picks from it, by the game's own refill steps: the number of refills still needed
    (its room divided by one refill, rounded up) taken from the next due refill, one interval apart.  (moment or
    None, words)."""
    if s.unlimited:
        return None, "no store that fills up, so no time to full"
    if not s.step or not s.interval:
        return None, "does not refill"
    if s.cap is None:
        return None, "has no limit, so it never fills up"
    if s.amount is not None and s.amount >= s.cap:
        return None, "full now"
    room = s.cap - max(0, s.amount or 0)
    first = s.step if s.first_step is None else max(0.0, s.first_step)
    steps = 1 + (math.ceil((room - first) / s.step) if room > first else 0)
    rest = (steps - 1) * s.interval
    words = _refills(steps)
    if ctx.paused:
        first = s.first_in if s.first_in is not None else s.interval
        return None, f"full after {gm.duration(first + rest)} of real-life play once unpaused ({words}), with nobody picking"
    if s.next_at is None:
        # Not dated: the play still needed to the next refill when the save gives it, never a whole interval
        # (the owner, 2026-11-17: "full after about 6 hours 40 minutes ... (1 refill)" was wrong).
        if s.first_in is not None:
            return None, f"full after {gm.duration(s.first_in + rest)} of real-life play ({words}), with nobody picking"
        return None, f"full after {gm.about(s.interval + rest)} of real-life play ({words}), with nobody picking"
    moment = s.next_at + rest
    if moment <= ctx.village.now:
        return moment, f"full by {gm.when(moment)} ({words}), when the village is next played, with nobody picking"
    return moment, f"full on {gm.when(moment)} ({words}), with nobody picking"


def _refills(n: int) -> str:
    return f"{n:,} refill{'s' if n != 1 else ''}"


def empty_to_full(s: Source) -> float | None:
    """Real seconds from empty to full at the save's speed: every refill step one interval apart."""
    if s.unlimited or not s.step or not s.interval or s.cap is None:
        return None
    return math.ceil(s.cap / s.step) * s.interval


def fill_lines(ctx: Context) -> list[gm.Fact]:
    """The Refills group's time to fill each source, and the general time from empty to full."""
    out = []
    for s in ctx.sources:
        moment, words = fill_time(ctx, s)
        live = moment is not None and moment > ctx.village.now
        # The save's amounts and timers with the game's own refill steps: as sure as the refill rule itself (the
        # owner, 2026-10-24: no label on what live code or the save proves).
        ok = gm.SAVE if words == "full now" else (s.verified if s.unlimited else s.rule)
        # The owner, 2026-11-17: every refillable source that is not full gives the time left to its next refill.
        nxt = None if words == "full now" else _next_refill_words(ctx, s)
        if nxt:
            at = s.next_refill if s.next_refill is not None else s.next_at
            ahead = at is not None and at > ctx.village.now and not ctx.paused
            # A future moment: the live renderer places its date and its one countdown (gm.DUE), never a second,
            # static "(in ...)" beside it (Codex on #791).
            when_words = f"at {gm.DUE}" if ahead else nxt[len(s.name) + 1:]
            out.append(gm.Fact("Refills", f"{s.name}, next refill: {when_words}.", s.rule,
                               due=at if ahead else None, due_kind="refill" if ahead else None))
        out.append(gm.Fact("Refills", f"{s.name}, time to full: {words}.", ok,
                           due=moment if live else None, due_kind="refill" if live else None))
        whole = empty_to_full(s)
        if whole is not None:
            out.append(gm.Fact("Refills", f"From empty to full: {gm.duration(whole)} of real-life time on {gm.speed_name(ctx.speed)} "
                                          f"speed ({_refills(math.ceil(s.cap / s.step))}).", s.rule, True))
    return out


def _full(s: Source) -> bool:
    return s.cap is not None and s.amount is not None and s.amount >= s.cap


def _source_hour(ctx: Context, s: Source) -> float:
    """A source's refill an hour of play, in food (Food Mastery applied); nothing while it is full."""
    return 0.0 if _full(s) else s.per_unit * 3600.0 / ctx.unit * ctx.mastery


def refills(ctx: Context) -> tuple[float, float, int]:
    """(food refilled an age unit, an hour, the food on the sources now), Food Mastery applied; a full source adds
    nothing."""
    unit = sum(s.per_unit for s in ctx.sources if not _full(s)) * ctx.mastery
    on = int(sum(max(0, s.amount or 0) for s in ctx.sources if not s.unlimited) * ctx.mastery)
    return unit, unit * 3600.0 / ctx.unit, on


def closed_refills(ctx: Context, seconds: float) -> float:
    """The food the sources gain over `seconds` closed: every refill missed is added when the village is next
    played, at the save's speed, each source stopping at its limit (nobody picks while it is closed)."""
    total = 0.0
    for s in ctx.sources:
        if not s.per_unit or s.unlimited:
            continue
        gain = s.per_unit * seconds / ctx.unit
        if s.cap is not None and s.amount is not None:
            gain = min(gain, max(0, s.cap - s.amount))
        total += gain
    return total * ctx.mastery


# ---------------------------------------------------------------------------
# The population limit and the collectibles
# ---------------------------------------------------------------------------

# Each game's room check (its population predicate), read from the stock exes (research/stock-executables;
# docs/max-population-research.md):
#   VV1 0x43A1A0: the population below 90 (cmp eax, 0x5A at 0x43A1AE); A New Home has no collections.  Then the
#       huts: 15, 25 and 50 people need the first, second and third (0x43A1B7..0x43A1F7).
#   VV2 0x44B310: 90 plus 5 for each complete collection (0x426120 with 0, 12, 24, 36: all 12 found bytes), 20 made
#       25 (0x44B378: all four).
#   VV3 0x45FE30: the same with 0x42DE40 (ids 0x34, 0x40, 0x4C, 0x58: 0x42D720 counts all 12 pieces of the set),
#       20 made 25 (0x45FE8C), and 10 more at Magic (tech 6) level 3 or more (0x45FE96..0x45FEA7).
#   VV4 0x468350: the same with 0x4143F0 (ids 0x46, 0x52, 0x5E, 0x6A: all 12 pieces), 20 made 25 (0x4683AA).
#   VV5 0x472BD0: 90 plus 5 for each complete set of 24 (0x414690 with 0x68, the first set, and 0x50, the second:
#       0x413F50 counts all 24 pieces), 10 made 15 (0x472C04); it counts believers and the babies they carry
#       (0x4713F0).
# The collectible block (COLLECTIBLES_AT) starts at the lowest id (VV3 0x34: 0x42D460 copies from +0xE0, which
# 0x42D720 reads as +0x10 + id x 4; VV4 0x46; VV5 0x50: 0x413B80 copies from +0x770 = +0x630 + 0x50 x 4), so a
# set's counts are its 12 (or 24) dwords in id order.
ROOM_CHECK = {1: 0x43A1A0, 2: 0x44B310, 3: 0x45FE30, 4: 0x468350, 5: 0x472BD0}
STOCK_BASE = 90
NORMAL_RULE = {
    1: "90 (A New Home has no collections)",
    2: "90, plus 5 for each complete collection, 25 with all four",
    3: "90, plus 5 for each complete collection, 25 with all four, and 10 more at Magic level 3",
    4: "90, plus 5 for each complete collection, 25 with all four",
    5: "90, plus 5 for each complete collectible set, 15 with both",
}
# The patcher's population modes (data/builds.json patch_modes and each game's variants; the 256 Villagers
# builds' mode_rows in data/vv<N>_population_256_feature.json).  Collection Progression's base, to which the
# same collection (and VV3 Magic) bonus is added: in the 150-villager builds VV2 231 (0x4B3F2: add edi, 0xE7),
# VV3 115 (0x45FEE3: 0x5A made 0x73), VV4 125 (0x4683F1: 0x5A made 0x7D), VV5 135 (the cave 0x94500: add esi,
# 0x87); in the 256 builds VV3 221 and VV4 231 (cp_add in the .vv256 code page: add esi, 0xDD / 0xE7) and VV5 241
# (the cave 0x94500: add esi, 0xF1).  Immediate Fixed sets the bonus to 60 (150) or 166 (256) before the +90.
# A New Home's two modes are the same bytes: a flat 256.
MODE_NAMES = {"stock": "No Population Increase", "collection_progression": "Collection Progression Max Pop",
              "immediate_fixed": "Immediate Fixed Max Pop"}
PROGRESSION_BASE = {2: 231, 3: 115, 4: 125, 5: 135}
PROGRESSION_BASE_256 = {3: 221, 4: 231, 5: 241}
POP_256 = {3: "vv3_population_256", 4: "vv4_population_256", 5: "vv5_population_256"}
EITHER = "either"                 # Collection Progression or Immediate Fixed: the same bytes (A New Home)


def _data_json(name: str) -> dict:
    import json
    return json.loads((Path(__file__).resolve().parents[1] / "data" / name).read_text(encoding="utf-8"))


def _sections(exe: bytes) -> tuple[int, list[tuple[str, int, int, int, int]]] | None:
    """(image base, [(name, rva, virtual size, file offset, file size)]) of a PE file, or None."""
    try:
        pe = struct.unpack_from("<I", exe, 0x3C)[0]
        if exe[pe:pe + 4] != b"PE\0\0":
            return None
        count, = struct.unpack_from("<H", exe, pe + 6)
        optional, = struct.unpack_from("<H", exe, pe + 20)
        base, = struct.unpack_from("<I", exe, pe + 24 + 28)
        table = pe + 24 + optional
        out = []
        for n in range(count):
            at = table + 40 * n
            name = exe[at:at + 8].rstrip(b"\0").decode("ascii", "replace")     # a PE section name, not game text
            vsize, rva, rsize, raw = struct.unpack_from("<IIII", exe, at + 8)
            out.append((name, rva, vsize, raw, rsize))
        return base, out
    except struct.error:
        return None


def _matches(exe: bytes, rows: list[dict], key: str) -> bool:
    for row in rows:
        at, want = int(row["offset"], 16), bytes.fromhex(row[key])
        if exe[at:at + len(want)] != want:
            return False
    return True


def exe_population_mode(exe: bytes, game: int) -> tuple[str | None, bool]:
    """(the population mode, whether it is a 256 Villagers build), read from the exe's own bytes.  The mode is
    "stock" (No Population Increase, or an exe the patcher never changed), "collection_progression",
    "immediate_fixed", EITHER (A New Home, whose two are the same bytes), or None when the bytes match none.

    A 256 Villagers build is the one with the .vv256 section; its cap code is the feature's own mode_rows (the
    150-villager modes' bytes in data/builds.json are not in it: Immediate Fixed writes 166, not 60, and Collection
    Progression calls cp_add in the .vv256 code page instead of changing the add), and Collection Progression's
    code page is checked where it differs from the stock page."""
    sections = _sections(exe)
    names = {s[0] for s in sections[1]} if sections else set()
    big = POP_256.get(game)
    if big:
        spec = _data_json(f"vv{game}_population_256_feature.json")["population_256"]
        if spec["layout"]["section_name"] in names:
            rows = {mode: list(spec["mode_rows"].get(mode) or []) for mode in ("collection_progression",
                                                                             "immediate_fixed")}
            stock_page = bytes.fromhex(spec["code_pages"]["stock"]["hex"])
            page_va = int(spec["layout"]["code_page_va"], 16)
            for mode in rows:
                page = bytes.fromhex(spec["code_pages"][mode]["hex"])
                differ = [n for n in range(len(page)) if page[n] != stock_page[n]]
                if differ and sections:
                    page_rva = page_va + differ[0] - sections[0]          # code_page_va is a VA (cp_add's call)
                    at = next((raw + page_rva - rva for _, rva, vsize, raw, rsize in sections[1]
                               if rva <= page_rva < rva + min(vsize, rsize)), None)
                    if at is None:
                        return None, True
                    chunk = page[differ[0]:differ[-1] + 1].hex()
                    rows[mode].append({"offset": hex(at), "before": stock_page[differ[0]:differ[-1] + 1].hex(),
                                       "after": chunk})
            found = [mode for mode in ("immediate_fixed", "collection_progression") if _matches(exe, rows[mode], "after")]
            if len(found) == 1:
                return found[0], True
            if not found and all(_matches(exe, rows[mode], "before") for mode in rows):
                return "stock", True
            return None, True
    try:
        variants = next(g for g in _data_json("builds.json")["games"] if g["id"] == f"vv{game}")["variants"]
    except (StopIteration, KeyError):
        return None, False
    rows = {mode: variants.get(mode, {}).get("patches") or [] for mode in ("collection_progression", "immediate_fixed")}
    found = [mode for mode in ("immediate_fixed", "collection_progression") if rows[mode] and _matches(exe, rows[mode], "after")]
    if len(found) == 2:
        return (EITHER, False) if rows["immediate_fixed"] == rows["collection_progression"] else (None, False)
    if found:
        return found[0], False
    if all(_matches(exe, rows[mode], "before") for mode in rows):
        return "stock", False
    return None, False


def population_mode(village: gm.Village) -> tuple[str | None, bool | None]:
    """exe_population_mode for the village's game exe; (None, whether 256 Villagers is listed as in the game, or
    None) when its exe was not found or could not be read."""
    if village.exe is not None:
        try:
            return exe_population_mode(Path(village.exe).read_bytes(), village.game)
        except (OSError, ValueError, KeyError):
            pass
    big = POP_256.get(village.game)
    return None, (village.has(big) if big else False)


def collection_bonus(complete: int, sets: int) -> int:
    """5 for each complete collection, and 5 more with all of them (25 with four, 15 with two)."""
    return 5 * complete + (5 if sets and complete == sets else 0)


def later_sets(village: gm.Village) -> list[tuple[str | None, int, int]] | None:
    """The Secret City's, The Tree of Life's and New Believers' collections as (name, pieces owned, pieces), in
    the room check's terms (see ROOM_CHECK); None on the general page or when the counts are not read."""
    counts = None if village.general else collectible_counts(village)
    if counts is None:
        return None
    owned = lambda part: sum(1 for c in part if c > 0)  # noqa: E731
    if village.game == 5:
        return [("the first set", owned(counts[24:48]), 24), ("the second set", owned(counts[0:24]), 24)]
    names = VV4_SETS if village.game == 4 else (None,) * 4
    return [(name, owned(counts[12 * k:12 * k + 12]), 12) for k, name in enumerate(names)]


def _count_words(n: int, sets: int) -> str:
    return "none" if n == 0 else ("all four" if sets == 4 else "both") if n == sets else str(n)


def limit_words(village: gm.Village, sets: list[tuple[str | None, int, int]] | None, magic: int | None = None,
                extra: str = "") -> tuple[str, bool | str]:
    """The Population limit line: the limit this game's exe gives the village (its population mode, read from the
    exe's bytes, and 256 Villagers), then the normal game's rule with this village's collections.  `sets`: each
    collection as (name or None, pieces owned, pieces), [] for none, None when not read; `magic`: The Secret City's
    Magic level (None when not read); `extra`: a last sentence."""
    game = village.game
    rule = NORMAL_RULE[game]
    tail = f" {extra}" if extra else ""
    if village.general:
        return f"Population limit: in the normal game {rule}.{tail}".rstrip("."), gm.CODE
    # The village's own collections, as the room check counts them.
    bonus, state = None, ""
    if sets is not None:
        complete = sum(1 for _, owned, size in sets if owned >= size)
        if game != 3 or magic is not None:
            bonus = collection_bonus(complete, len(sets)) + (10 if game == 3 and magic >= 3 else 0)
        if sets:
            if all(name for name, _, _ in sets):
                pieces = ", ".join(f"{name} {owned}" for name, owned, _ in sets) + f" of {sets[0][2]}"
            else:
                pieces = ", ".join(str(owned) for _, owned, _ in sets[:-1]) + f" and {sets[-1][1]} of {sets[0][2]} pieces"
            state = f"; this village has {_count_words(complete, len(sets))} complete ({pieces})"
            if game == 3:
                state += (f" and Magic at level {magic}" if magic is not None else
                          " and Magic is Both Factions' second faction, whose level the save does not hold")
            if bonus is not None:
                state += f", so {STOCK_BASE + bonus}"
    normal_words = f"{rule}{state}"
    mode, big = population_mode(village)
    with_big = " with 256 Villagers" if big else ""
    if mode is None:
        why = ("which of the patcher's population modes this game's exe has could not be read" if village.exe
               is not None else f"this game's exe was not found, so its population mode is not known; "
               f"{gm.BROWSE_HINT}")
        return (f"Population limit: not known ({why}). In the normal game it would be {normal_words}.{tail}"
                .rstrip("."), False)
    if mode == "stock":
        what = (f"No Population Increase with 256 Villagers, which keeps the normal game's limit and only makes the "
                f"villager table larger" if big else "the normal game's; this game's exe does not change it")
        if bonus is None:
            words = f"{rule} ({what}){state}"
        elif state:
            words = f"{STOCK_BASE + bonus} ({what}). The rule: {normal_words}"
        else:                                     # A New Home: no collections
            words = f"{STOCK_BASE + bonus} ({what}; A New Home has no collections)"
        return f"Population limit: {words}.{tail}".rstrip("."), gm.CODE
    top = 256 if big or game <= 2 else 150
    if mode in (EITHER, "immediate_fixed") or game == 1:
        name = ("Collection Progression or Immediate Fixed Max Pop, which are the same in A New Home"
                if game == 1 else MODE_NAMES["immediate_fixed"] + with_big)
        head = f"{top} ({name})"
    else:
        base = (PROGRESSION_BASE_256 if big else PROGRESSION_BASE)[game]
        bonus_name = "collection and Magic bonus" if game == 3 else "collection bonus"
        head = (f"{base + bonus} ({MODE_NAMES[mode]}{with_big}: {base} plus the {bonus_name}, {top} at most)"
                if bonus is not None else f"{base} plus the {bonus_name}, {top} at most ({MODE_NAMES[mode]}{with_big})")
    if game == 5:
        head += (". In this mode the check counts every villager record in use, Heathens and bodies not yet buried "
                 "included, plus the babies being carried")
    return (f"Population limit: {head}. In the normal game it would be {normal_words}.{tail}".rstrip("."), gm.CODE)


def room_words(village: gm.Village) -> str | None:
    """The room checks' line for this game's exe when a patcher mode changes the limit (the Island events' Room
    for new villagers), or None for the normal game's limit, an unknown mode and the general page."""
    if village.general:
        return None
    mode, big = population_mode(village)
    if mode in (None, "stock"):
        return None
    game = village.game
    top = 256 if big or game <= 2 else 150
    if mode in ("immediate_fixed", EITHER):
        limit = f"{top}"
    else:
        base = (PROGRESSION_BASE_256 if big else PROGRESSION_BASE)[game]
        limit = (f"{base} plus the same collection{' and Magic' if game == 3 else ''} bonus, {top} at most")
    counted = ("; the check then counts every villager record in use, Heathens and bodies not yet buried included, "
               "plus the babies being carried" if game == 5 else "")
    name = MODE_NAMES.get(mode, "Collection Progression or Immediate Fixed Max Pop")
    return (f"In this game's exe ({name}{' with 256 Villagers' if big else ''}) the limit is instead {limit}"
            f"{counted}; the huts are the same as in the normal game.")


# The later games' collectibles: the item manager's 51 dwords the save writer copies first (VV3 0x42D460, VV4
# 0x4137C0, VV5 0x413B80), 48 of them how many of each piece were found, duplicates included (the owner's saves:
# counts of 1 to 35).  The Tree of Life's four sets of 12 in this order (the owner's Cheat Engine work,
# native/vv4_origins_icons: "Fish Scales, Lab Pieces, Mausoleum, Wind Flutes"); the other games' order of the
# pieces is not worked out, so they are given as totals.  File offsets of the block.
COLLECTIBLES_AT = {3: 0x370 + 12, 4: 0x6DC + 0x10, 5: 0x640 + 0x10}
VV4_SETS = ("Fish Scale", "Lab Equipment", "Mausoleum Mural", "Wind Flute")
# What a piece found again pays, by rarity (each game's pay table; the per-game modules cite it).
COLLECTIBLE_PAY = {3: "100, 250 or 1,500 tech points", 4: "100, 250 or 1,500 tech points",
                   5: "10, 50 or 150 Divine Energy (the first set) or 100, 250 or 1,500 tech points (the second)"}
# A save's page gives the collectibles once, under Village counts (src/vv_game_mechanics_counts.py); Vital
# statistics points there.  The general page (no save, no Village counts) keeps the full lines.
COLLECTIBLES_POINTER = ("Collectibles: how many were found, the pieces owned, the pieces found again and what they "
                        "pay are under Village counts.")


def collectible_counts(village: gm.Village) -> list[int] | None:
    at = COLLECTIBLES_AT.get(village.game)
    if at is None or at + 48 * 4 > len(village.data):
        return None
    counts = list(struct.unpack_from("<48i", village.data, at))
    return counts if all(0 <= c < 1_000_000 for c in counts) else None


def collectible_lines(village: gm.Village, duplicate_words: str,
                      full: bool | None = None) -> tuple[list[tuple[str, bool | str]], int | None]:
    """The collectibles' lines and the complete sets (The Tree of Life only; None otherwise).  `full`: the
    whole lines (Village counts, or the general page's Vital statistics); otherwise Vital statistics' pointer.
    None: full only on the general page."""
    full = village.general if full is None else full
    counts = collectible_counts(village)
    if not full:
        complete = None
        if village.game == 4 and counts is not None:
            complete = sum(1 for k in range(4) if all(c > 0 for c in counts[12 * k:12 * k + 12]))
        return [(COLLECTIBLES_POINTER, gm.SAVE)], complete
    if counts is None:
        # COLLECTIBLES_AT is traced for every game that keeps these counts; None means the file ends before them or
        # holds counts the game never writes (a damaged save).
        return [("Collectibles owned: not in this save (the file ends before the collection counts, or they are "
                 "damaged); the game's Collections screen shows them.", gm.SAVE)], None
    owned = sum(1 for c in counts if c > 0)
    found = sum(counts)
    lines = [(f"Collectibles: {owned} of 48 pieces owned; {found:,} found in all, {found - owned:,} of them "
              f"duplicates, which pay {duplicate_words} by rarity.", gm.SAVE)]
    complete = None
    if village.game == 4:
        sets = [counts[12 * k:12 * k + 12] for k in range(4)]
        complete = sum(1 for s in sets if all(c > 0 for c in s))
        lines.append(("By set: " + "; ".join(f"{name} {sum(1 for c in s if c > 0)} of 12 ({sum(s) - sum(1 for c in s if c > 0)} "
                                             "duplicates)" for name, s in zip(VV4_SETS, sets)) + ".", gm.OWNER))
    return lines, complete


# ---------------------------------------------------------------------------
# The claims export's shape of a line (scripts/export_game_mechanics_claims.py): villagers' names left out
# ---------------------------------------------------------------------------

import re as _re

_NAME_LISTS = _re.compile(r"(?<=: )[^:;()]+? \(-?[\d,]+\)(?:, [^:;()]+? \(-?[\d,]+\))*")
_STARTS = (
    (_re.compile(r"^(Soonest birth: )[^:]+?(?=: (?:1 baby|twins|triplets))"), r"\1<villager>"),
    (_re.compile(r"^[^:]+? by [^:]+?(?=: (?:1 baby|twins|triplets);)"), "<villager> by <villager>"),
    (_re.compile(r"^[^:]+?(?=: (?:1 baby|twins|triplets);)"), "<villager>"),
    (_re.compile(r"^[^:]+?(?=: (?:1 baby|twins|triplets)\.$)"), "<villager>"),     # Babies being carried
    (_re.compile(r"^(Untrained now: [\d,]+ of the [\d,]+ (?:villagers|believers): ).+$"), r"\1<villagers>."),
    (_re.compile(r"^[^:]+?, (\d+): turns? "), r"<villagers>, \1: turn(s) "),
    (_re.compile(r"^[^:]+?(?=: -?\d+ health; )"), "<villager>"),
    (_re.compile(r"^.+?(?= is the Golden Child: )"), "<villager>"),
    (_re.compile(r"^(Next to reach it: )[^,]+?(?=, )"), r"\1<villager>"),
    # The Villagers group (src/vv_game_mechanics_villagers.py): each villager's own line and its details.
    (_re.compile(r"^[^:]+?(?=: (?:Male|Female), \d)"), "<villager>"),
    (_re.compile(r"^Likes: .*$"), "Likes: <words>. Dislikes: <words>."),
    (_re.compile(r"^Parents: father .*$"), "Parents: father <villager>, mother <villager>."),
    (_re.compile(r"^Titles: .*$"), "Titles: <titles> (the patcher's Custom Titles file and logs)."),
    (_re.compile(r"(?<=^Pregnant / nursing: )(1 baby|twins|triplets) by [^;]+"), r"\1 by <villager>"),
    (_re.compile(r"(?<=; ticked job: )[A-Za-z]+(?=\.$)"), "<job>"),
)


def claim_template(text: str) -> str:
    """`text` with the villagers' names this module writes replaced by <villager> / <villagers>."""
    for pattern, place in _STARTS:
        new = pattern.sub(place, text, count=1)
        if new != text:
            text = new
            break
    # A source's own name and a count's plural are no claim of their own: The Secret City's trees by fruit, and
    # "1 refill" / "11 refills", share one shape.
    text = _re.sub(r"\bTree (\d+) \((?:Banana|Mango|Papaya)\)", r"Tree \1 (<fruit>)", text)
    text = _re.sub(r"\b(\d[\d,]*) refills?\b", r"\1 refill(s)", text)
    return _NAME_LISTS.sub("<villagers>", text)


# ---------------------------------------------------------------------------
# The groups
# ---------------------------------------------------------------------------


# save_context's catch (one per thread): each game's module builds its Context and hands it to sections() last.
_CATCH = threading.local()


def save_context(village: gm.Village) -> Context | None:
    """The Context the game's own module builds for this save -- its food, tech points, speed and last moment, read
    by the same code as the Game Mechanics page -- without building the page; None when the module could not read
    the save.  Read-only (Backups..., src/vv_backup_details.py)."""
    import importlib
    module = importlib.import_module(f"vv_game_mechanics_vv{village.game}")
    _CATCH.found = found = []
    try:
        module.facts(village)
    finally:
        _CATCH.found = None
    return found[0] if found else None


def sections(ctx: Context) -> list[gm.Fact]:
    """The four groups for one save; nothing for a game's general page (no save)."""
    found = getattr(_CATCH, "found", None)
    if found is not None:                  # save_context: the Context is all that is wanted
        found.append(ctx)
        return []
    if ctx.village.general:
        return []
    everyone = people(ctx.village)
    out: list[gm.Fact] = []
    soonest = None
    if everyone is not None:
        nursing, soonest = nursing_lines(ctx, everyone)
        out += nursing
        out += villager_lines(ctx, everyone)
        import vv_game_mechanics_villagers as villagers      # the Villagers group: each villager, one by one
        out += villagers.lines(ctx, everyone)
    else:
        out.append(gm.Fact(NURSING, "The villager table could not be read.", gm.SAVE))
    village, event = village_lines(ctx)
    out += village
    out = vitals_lines(ctx, everyone, soonest, event) + out + fill_lines(ctx)
    return out
