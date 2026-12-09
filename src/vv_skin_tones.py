"""Skin tones: the tone table, the inheritance rule and the per-save file, as the patcher's Python reads them.

One place for what every part must agree on ("VVFP Skin Tones.dll" in native/vvfp_skin_tones keeps the same
numbers; tests/test_skin_tones.py holds the two together):

THE TONES.  Tone 0 is the game's own art, called "Default/Base Game" wherever the player sees it.  Tones 1..TONE_COUNT run from light to dark:
Porcelain ... Ebony, the owner's ten (2026-11-26).  TONE_TABLE gives each tone's lit mid-skin;
scripts/skin_tone_preview.py turns it into pictures.

INHERITANCE.  "babies conceived from two parents inherit skin tones same as head rules" (the owner,
2026-11-26).  The later games' creators roll a newborn's head as (The Lost Children 0x44CBAB, The Secret
City 0x4564A7, The Tree of Life 0x45F235, New Believers 0x46853A; rand(n) is the game's rand() % n):

    if rand(100) >= 5 and a parent's value is not 0:  (father + mother) / 2 + rand(3) - 1, held to the range
    else:                                             any value, each as likely

inherit() is that rule on the tone number, held to 1..TONE_COUNT.  A New Home's own births inherit
nothing (its creator 0x43C350 rolls head and body at random), so its tones use the same rule.  A parent
whose tone is not known counts as the other parent's (a head is always known to the game; a tone is not),
and with neither known the tone is random, as the head is.  Founders and arrivals are random.  Twins and
triplets copy the first baby, as their heads do, unless the Twins and triplets sliders say otherwise (TWINS AND
TRIPLETS below).

THE FILE.  "Virtual Villagers Fun Patcher\\Save <S>\\Data\\Skin Tones\\Skin Tones - Save <S>.dat", in the
shape of the Head Looks' file (native/vvfp_head_look/head_look_store.inc) with its own magic 'VST2':

    u32 magic, u32 game (1..5), u32 count (150 or 256),
    u32 roster[count], u32 id[count], u8 value[count], u8 birth[count]

birth: the tone the villager was born with or first given (0 none, 1..TONE_COUNT); "Reset to birth tone"
puts it back.  The first layout, 'VST1', had no birth bytes (12 + count * 9 bytes) and is still read: its
villagers' birth tones are the tones they had.

value: the low four bits are the villager's tone (0 none yet, 1..TONE_COUNT, 15 the game's own art, chosen); the
high four bits are, on a mother who is carrying, her baby's tone, rolled once at the conception (0 none):
the held baby is drawn with it and the newborn is given it unchanged.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

# THE TEN TONES (the owner, 2026-11-26: "Skin tones should be similar to this", a picture of a Lost Children
# woman as the game's own and S1..S10).  Name and colour of each tone's lit mid-skin, light to dark; the colours
# are the picture's own swatches.  (scripts/build_vv2_skin_atlases.py holds an older list of ten, a little
# different: its TARGETS.)
TONE_COLOURS = (
    ("Porcelain", "#fbe3d7"),      # the owner, 2026-12-04: lighter, "but the shading can stay pink"
    ("Fair", "#e1bd9c"),
    ("Light golden", "#d4aa7f"),
    ("Light olive", "#c19b6b"),
    ("Copper", "#bf7e4e"),
    ("Warm brown", "#a46d43"),
    ("Medium brown", "#885834"),
    ("Deep brown", "#69442a"),
    ("Dark", "#4a2d1c"),
    ("Ebony", "#2b1b12"),
)


def _oklch(text: str):
    """(lightness, chroma, hue in degrees) of a "#rrggbb" colour in OKLCh."""
    import math
    lin = []
    for i in (1, 3, 5):
        c = int(text[i:i + 2], 16) / 255
        lin.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = lin
    l_ = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m_ = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s_ = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    A = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    B = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return L, math.hypot(A, B), math.degrees(math.atan2(B, A))


# (name, hex, OKLab lightness, chroma, hue in degrees) of each tone's lit mid-skin.
TONE_TABLE = tuple((name, text) + _oklch(text) for name, text in TONE_COLOURS)
TONE_COUNT = len(TONE_TABLE)
TONE_NONE = 0               # no tone kept yet: drawn with the game's own art
TONE_GAMES_OWN = 15         # the game's own art: an eleventh tone (THE SCALE below)
GAMES_OWN_NAME = "Default/Base Game"    # the owner, 2026-12-04: "Default/Base Game is my suggestion"

# THE SCALE (the owner, 2026-12-04: "Game default's skin tone is considered a tone ... it can be inherited by
# villagers too.", then "i think default should be skin tone 1, then porcelain etc."): the game's own skin is the
# first on the scale in every game, then Porcelain, Fair and the rest light to dark.
# A RANK is a place on that scale, 1..SCALE; inheritance and the random rolls work on ranks.
SCALE = 11


def is_tone(tone) -> bool:
    """1..TONE_COUNT or TONE_GAMES_OWN."""
    return not isinstance(tone, bool) and isinstance(tone, int) and (1 <= tone <= TONE_COUNT or tone == TONE_GAMES_OWN)


def base_rank(game: int) -> int:
    """The game's own skin's rank: first in every game (the owner, 2026-12-04)."""
    return 1


def rank(game: int, tone: int) -> int:
    """`tone`'s rank in `game`, or 0 when it is not a tone."""
    base = base_rank(game)
    if tone == TONE_GAMES_OWN:
        return base
    if not is_tone(tone):
        return 0
    return tone if tone < base else tone + 1


def tone_at(game: int, place: int) -> int:
    """The tone at rank `place` (held to 1..SCALE) in `game`."""
    base = base_rank(game)
    place = min(max(place, 1), SCALE)
    return TONE_GAMES_OWN if place == base else place if place < base else place - 1


def scale(game: int) -> list[int]:
    """`game`'s eleven tones, light to dark."""
    return [tone_at(game, k) for k in range(1, SCALE + 1)]

MAGIC = 0x32545356          # 'VST2'
MAGIC_ONE_BYTE = 0x31545356  # 'VST1': no birth tones; still read
FOLDER = "Skin Tones"
LOG_WORD = "skin tone"      # "Old skin tone: ..." / "New skin tone: ..." in an "Appearance changed" record
BIRTH_LINE = "Skin tone"    # "Skin tone: ..." in a Birth record


def tone_name(tone: int) -> str:
    """A tone as the windows and the logs write it: "Copper", or "Default/Base Game" for the game's own art."""
    if 1 <= tone <= TONE_COUNT:
        return TONE_TABLE[tone - 1][0]
    return GAMES_OWN_NAME


def inherit(game: int, father: int, mother: int, r100: int, r3: int, rn: int) -> int:
    """A newborn's tone in `game` by the games' head rule, on ranks.  `father`, `mother`: tones, anything else for
    not known.  r100, r3 and rn are the rolls rand(100), rand(3) and rand(SCALE).  Always a tone."""
    father, mother = rank(game, father), rank(game, mother)
    if r100 % 100 < 5 or (father == 0 and mother == 0):
        return tone_at(game, rn % SCALE + 1)
    father, mother = father or mother, mother or father
    return tone_at(game, (father + mother) // 2 + r3 % 3 - 1)


# RANDOM INHERITANCE (the owner, 2026-12-04: "random inheritance = instead of following the head rules inheritance,
# villagers get randomly assigned a random skin tone when born, including games own", with "a slider attached to it:
# chance of random skin tone"; Owner's Defaults: on, at 100% -- "for every single game").  RANDOM_FILE holds the
# chance "0".."100"; 0 or missing: off.
RANDOM_FILE = "VVFP Skin Tones Random Inheritance.txt"
RANDOM_DEFAULT = 0              # players' default: off
RANDOM_OWNERS_DEFAULT = 100


def newborn(game: int, father: int, mother: int, random_percent: int, rr: int, r100: int, r3: int, rn: int) -> int:
    """A newborn's tone with Random Inheritance's chance (skin_tone_rules.h vvfp_skin_tone_newborn)."""
    if rr % 100 < random_percent:
        return tone_at(game, rn % SCALE + 1)
    return inherit(game, father, mother, r100, r3, rn)


def random_text(percent: int) -> str:
    """RANDOM_FILE's text."""
    if isinstance(percent, bool) or not isinstance(percent, int) or not 0 <= percent <= 100:
        raise ValueError(f"the chance of a random skin tone is 0 to 100, not {percent!r}")
    return f"{percent}\n"


# TWINS AND TRIPLETS (the owner, 2026-12-08: "twins and triplets can get either the same skin tone, inherit from
# parents or random skin tone!!! (PUT A SETTING IN SKIN TONE SETTINGS!!!!!!!!) FOR OWNERS DEFAULTS  EQUAL CHANCE OF ALL
# 3 OUTCOMES", then "OH AND PUT A SLIDER SO WE CAN ADJUST THE CHANCE OF EACH OUTCOME!!!!! 0-100").  Three sliders,
# 0..100 in steps of TWINS_STEP; each multiple birth rolls ONE outcome for all its extra babies, each outcome's chance
# its slider over the sum of the three; all three 0: Same tone (skin_tone_twins.h).  TWINS_FILE
# holds "<same> <inherit> <random>".
TWINS_FILE = "VVFP Skin Tones Twins.txt"
TWINS_SAME, TWINS_INHERIT, TWINS_RANDOM = 1, 2, 3
TWINS_NAMES = ("Same tone", "Each inherits from the parents", "Each random")
TWINS_LOG_LABEL = "Twins and triplets skin tone"    # "Twins and triplets skin tone: ..." in a Birth record
TWINS_MAX = 100
TWINS_STEP = 5
TWINS_DEFAULT = (100, 0, 0)             # players' default: the rule before, nothing changes
TWINS_OWNERS_DEFAULT = (100, 100, 100)  # Owner's Defaults: each outcome equally likely


def twins_weights_ok(weights) -> bool:
    """Three whole numbers 0..100 in steps of TWINS_STEP."""
    return (isinstance(weights, (tuple, list)) and len(weights) == 3
            and all(not isinstance(w, bool) and isinstance(w, int) and 0 <= w <= TWINS_MAX and w % TWINS_STEP == 0
                    for w in weights))


def twins_outcome(same: int, inherit: int, random: int, roll: int) -> int:
    """The birth's one outcome (skin_tone_twins.h vvfp_skin_tone_twins_outcome): the weights (each held to 0..100) and
    the roll, any whole number.  TWINS_SAME, TWINS_INHERIT or TWINS_RANDOM."""
    same, inherit, random = (min(max(w, 0), TWINS_MAX) for w in (same, inherit, random))
    total = same + inherit + random
    if total == 0:
        return TWINS_SAME
    roll %= total
    if roll < same:
        return TWINS_SAME
    return TWINS_INHERIT if roll < same + inherit else TWINS_RANDOM


def twins_percentages(same: int, inherit: int, random: int) -> tuple[int, int, int]:
    """Each outcome's chance in whole percent, as the Settings window shows it: slider / sum of the three, rounded;
    all three 0: Same tone always (100, 0, 0)."""
    total = same + inherit + random
    if total <= 0:
        return 100, 0, 0
    return tuple(int(100 * w / total + 0.5) for w in (same, inherit, random))


def extra_baby(game: int, outcome: int, first: int, father: int, mother: int, random_percent: int, rr: int, r100: int,
               r3: int, rn: int) -> int:
    """A second or third baby's tone by the birth's outcome (skin_tone_twins.h vvfp_skin_tone_extra_baby)."""
    if outcome == TWINS_INHERIT:
        return newborn(game, father, mother, random_percent, rr, r100, r3, rn)
    if outcome == TWINS_RANDOM:
        return tone_at(game, rn % SCALE + 1)
    return first


def twins_text(weights) -> str:
    """TWINS_FILE's text: "<same> <inherit> <random>\\n"."""
    if not twins_weights_ok(weights):
        raise ValueError(f"the twins and triplets sliders are three numbers 0 to 100 in steps of {TWINS_STEP}, "
                         f"not {weights!r}")
    return " ".join(str(w) for w in weights) + "\n"


# THE PREFERRED SKIN TONE (the owner, 2026-11-28): the row's Settings window holds "No preference" or one of the
# tones.  The patcher writes it beside the companions as CHOICE_FILE ("0" none, else "1".."10" or "15"); with one,
# PREFERRED_PERCENT of the villagers given a random tone (founders, arrivals, event and cheat villagers, villagers
# already there with no tone and no known parents) get it and the rest one of the other tones.  Babies inherit.
CHOICE_FILE = "VVFP Skin Tones.txt"
PREFERRED_PERCENT = 80          # 4 in 5 (skin_tone_rules.h VVFP_SKIN_TONE_PREFERRED_PERCENT)
NO_PREFERENCE = 0


def random_tone(game: int, preferred: int, r100: int, rn: int) -> int:
    """A randomly made villager's tone in `game`.  `preferred`: 0 none, else a tone.  r100, rn: the rolls rand(100)
    and rand(SCALE), any whole numbers.  Always a tone."""
    want = rank(game, preferred)
    if want == 0:
        return tone_at(game, rn % SCALE + 1)
    if r100 % 100 < PREFERRED_PERCENT:
        return preferred
    other = rn % (SCALE - 1) + 1          # one of the other ten
    return tone_at(game, other + 1 if other >= want else other)


def choice_text(preferred: int) -> str:
    """CHOICE_FILE's text: "0\n" for no preference, else the tone's number."""
    if preferred != NO_PREFERENCE and not is_tone(preferred):
        raise ValueError(f"a preferred skin tone is 0 (none), 1 to {TONE_COUNT} or {TONE_GAMES_OWN}, not {preferred!r}")
    return f"{preferred}\n"


def head_rule(father: int, mother: int, r100: int, r3: int, rn: int, count: int = 30) -> int:
    """The games' own head roll (heads 0..count-1), for comparing with the stock executables."""
    if r100 < 5 or (father == 0 and mother == 0):
        return rn % count
    return min(max((father + mother) // 2 + r3 % 3 - 1, 0), count - 1)


def file_path(patcher_folder: Path, slot: int) -> Path:
    return Path(patcher_folder) / f"Save {slot}" / "Data" / FOLDER / f"{FOLDER} - Save {slot}.dat"


def pack(game: int, roster, ids, values, births) -> bytes:
    count = len(roster)
    if not (len(ids) == len(values) == len(births) == count):
        raise ValueError("roster, ids, values and births must be the same length")
    return (struct.pack("<3I", MAGIC, game, count) + struct.pack(f"<{count}I", *roster)
            + struct.pack(f"<{count}I", *ids) + bytes(values) + bytes(births))


def unpack(data: bytes):
    """(game, roster, ids, values, births) of a file's bytes, either layout; ValueError for any other shape."""
    if len(data) < 12:
        raise ValueError("too short for a Skin Tones file")
    magic, game, count = struct.unpack_from("<3I", data)
    per = {MAGIC: 10, MAGIC_ONE_BYTE: 9}.get(magic)
    if per is None or not 1 <= game <= 5 or count not in (150, 256) or len(data) != 12 + count * per:
        raise ValueError("not a Skin Tones file")
    roster = struct.unpack_from(f"<{count}I", data, 12)
    ids = struct.unpack_from(f"<{count}I", data, 12 + 4 * count)
    values = tuple(data[12 + 8 * count:12 + 9 * count])
    births = tuple(data[12 + 9 * count:]) if magic == MAGIC else tuple(tone_of(v) for v in values)
    return game, roster, ids, values, births


def tone_from_name(text) -> int:
    """The tone a log line names ("Copper" -> 5, "Default/Base Game" -> TONE_GAMES_OWN), or 0 for anything else."""
    words = str(text or "").strip()
    if words == GAMES_OWN_NAME:
        return TONE_GAMES_OWN
    return next((n for n in range(1, TONE_COUNT + 1) if tone_name(n) == words), 0)


def logged_name(tone: int) -> str:
    """The name a kept tone (1..TONE_COUNT or TONE_GAMES_OWN) is written with in the logs and shown with: "" for 0."""
    return tone_name(tone) if is_tone(tone) else ""


def tone_of(value: int) -> int:
    """The tone a kept byte draws: 0 for none yet and for the game's own, else 1..TONE_COUNT."""
    tone = value & 0x0F
    return tone if 1 <= tone <= TONE_COUNT else 0


def pending_baby_tone(value: int) -> int:
    """The tone of the baby a carrying mother's kept byte promises: 1..TONE_COUNT, TONE_GAMES_OWN (Default/Base
    Game, drawn with the game's own art), or 0 for none."""
    tone = (value >> 4) & 0x0F
    return tone if is_tone(tone) else 0


def tones_by_identity(data: bytes) -> dict[int, int]:
    """{villager identity: tone} of a file's bytes, for the Family Tree, the Picture Studio and Revive: every
    villager a tone is kept for (0 = the game's own art)."""
    _, _, ids, values, _ = unpack(data)
    return {identity: tone_of(value) for identity, value in zip(ids, values) if identity and value & 0x0F}


def birth_tones_by_identity(data: bytes) -> dict[int, int]:
    """{villager identity: birth tone 1..TONE_COUNT} of a file's bytes."""
    _, _, ids, values, births = unpack(data)
    return {identity: birth for identity, value, birth in zip(ids, values, births)
            if identity and value & 0x0F and 1 <= birth <= TONE_COUNT}


# THE DEPARTED (the owner, 2026-12-08: settings "to give everyone who ever existed in the village skin tones").  The
# file above keeps a tone for each villager the game holds now; the dead and the gone have no record, so the Skin
# Tones window keeps theirs beside it, in the same folder, read by "VVFP Skin Tones.dll" wherever it draws one of
# them (a grave, a parent in the Villager Details, A New Home's Show Parents) and when Revive brings one back, and by
# the Family Tree.  It wins over the tone their Revive snapshot keeps.
#
#     "Virtual Villagers Fun Patcher\\Save <S>\\Data\\Skin Tones\\Skin Tones - Save <S> - Departed.dat"
#     u32 magic 'VSD1', u32 game (1..5), u32 count (0..DEPARTED_MAX), then count entries of 48 bytes:
#         char name[32]   the name as the game keeps it (the game's own text, NUL-padded, at least one NUL)
#         i32 age         the age at death in game units; -1 not known (the gone, a death with no age)
#         i32 head, body  their looks at death or departure
#         u8 tone         1..TONE_COUNT, or TONE_GAMES_OWN (drawn with the game's own art)
#         u8 birth        their birth tone, 0 none
#         u8 sex          0 not known, 1 male, 2 female
#         u8 zero
#
# FINDING SOMEONE (departed_tone; native/vvfp_skin_tones st_departed_tone is the same rule): an entry is found by
# name, head and body.  With an age at death asked (a grave): the newest entry of that age, else the entries with
# no age, which must all agree.  With no age asked (a parent's figure, Revive): every entry of that name and those
# looks, which must all agree.  Two people are never guessed between: the window gives no one an entry who shares
# a name and looks with anyone else.
DEPARTED_MAGIC = 0x31445356      # 'VSD1'
DEPARTED_ENTRY = 48
DEPARTED_NAME = 32
DEPARTED_MAX = 4096
DEPARTED_HEADER = 12


def departed_path(patcher_folder: Path, slot: int) -> Path:
    return Path(patcher_folder) / f"Save {slot}" / "Data" / FOLDER / f"{FOLDER} - Save {slot} - Departed.dat"


def departed_name(slot: int) -> str:
    """The departed file's name in the Skin Tones folder."""
    return f"{FOLDER} - Save {slot} - Departed.dat"


@dataclass(frozen=True)
class Departed:
    """One entry of the departed file."""
    name: bytes                 # the game's own text, without the NUL
    age: int                    # age at death in game units, -1 not known
    head: int
    body: int
    tone: int                   # 1..TONE_COUNT or TONE_GAMES_OWN
    birth: int = 0              # 0 or 1..TONE_COUNT
    sex: int = 0                # 0 not known, 1 male, 2 female


_DEPARTED = struct.Struct(f"<{DEPARTED_NAME}s3i4B")


def pack_departed(game: int, entries) -> bytes:
    """The departed file's bytes; ValueError for anything the DLL would not read."""
    if not 1 <= game <= 5:
        raise ValueError(f"no game {game!r}")
    entries = list(entries)
    if len(entries) > DEPARTED_MAX:
        raise ValueError(f"at most {DEPARTED_MAX} departed villagers, not {len(entries)}")
    out = [struct.pack("<3I", DEPARTED_MAGIC, game, len(entries))]
    for e in entries:
        if not e.name or b"\0" in e.name or len(e.name) >= DEPARTED_NAME:
            raise ValueError(f"a departed villager's name must be 1 to {DEPARTED_NAME - 1} bytes, not {e.name!r}")
        if not is_tone(e.tone) or not (e.birth == 0 or 1 <= e.birth <= TONE_COUNT) or e.sex not in (0, 1, 2):
            raise ValueError(f"not a departed entry: {e!r}")
        out.append(_DEPARTED.pack(e.name, e.age, e.head, e.body, e.tone, e.birth, e.sex, 0))
    return b"".join(out)


def unpack_departed(data: bytes) -> tuple[int, list[Departed]]:
    """(game, entries) of a departed file's bytes; ValueError for any other shape (the DLL reads none of it)."""
    if len(data) < DEPARTED_HEADER:
        raise ValueError("too short for a departed Skin Tones file")
    magic, game, count = struct.unpack_from("<3I", data)
    if magic != DEPARTED_MAGIC or not 1 <= game <= 5 or count > DEPARTED_MAX \
            or len(data) != DEPARTED_HEADER + count * DEPARTED_ENTRY:
        raise ValueError("not a departed Skin Tones file")
    out = []
    for k in range(count):
        name, age, head, body, tone, birth, sex, _zero = _DEPARTED.unpack_from(data, DEPARTED_HEADER + k * DEPARTED_ENTRY)
        if name[-1] != 0:
            raise ValueError("not a departed Skin Tones file")
        out.append(Departed(name.split(b"\0", 1)[0], age, head, body, tone, birth, sex))
    return game, out


def departed_tone(entries, name: bytes, age: int, head: int, body: int) -> int:
    """The tone the departed file gives the person called `name` (the game's text) with those looks (-1: any) and
    age at death (-1: not asked): 1..TONE_COUNT, TONE_GAMES_OWN, or 0 when it gives none (nobody, or two who
    disagree).  native/vvfp_skin_tones st_departed_tone."""
    same = [e for e in entries if e.name == name and (head < 0 or e.head == head) and (body < 0 or e.body == body)
            and is_tone(e.tone)]
    if age >= 0:
        exact = [e for e in same if e.age == age]
        if exact:
            return exact[-1].tone
        same = [e for e in same if e.age < 0]
    tones = {e.tone for e in same}
    return tones.pop() if len(tones) == 1 else 0
