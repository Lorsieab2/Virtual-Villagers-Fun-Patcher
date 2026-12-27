"""The Heathen Tribe page (New Believers; the owner, 2026-12-27: "yes build the heathen page"; gap 8 of
docs/wip/heathen-tribe-plan.md): the camp's size, couples, eldest, masters, generations, births and deaths.

Reads only, and writes nothing.  The living are the save's own Heathens (the faction byte); who is related to whom is
the Family Tree Maker's village (vv_genealogy); the couples are "VVFP Heathen Aging.dll"'s Heathen Couples file; and
everything that happened is counted from the log records themselves.  Heathens never count in the Village Statistics
(the owner), so nothing here is added to them.

WHO COUNTS.  A record is the camp's only when it is marked a Heathen's by its own Faction line
(vv_log_additions.is_heathen_record), so every special way a villager comes or goes is told apart:
  - the camp's own babies, twins and triplets too, are one Birth record each, marked by their mother's faction;
  - an arrival, a replacement and a child made in a grown one's place are Arrived records of the camp
    (vv_isolan_words.is_heathen_arrival), never births;
  - a Heathen who converts is "Joined your tribe" (an Arrived record of YOUR tribe), one of your villagers who leaves
    is "Came from your tribe" (a Disappeared record of theirs): neither is a birth, an arrival or a death;
  - a former villager who died a Heathen is one of the camp's dead; a converted Heathen who died a believer is not;
  - a Conception or Birth the saved village never held (vv_not_kept) is nobody's.
Logs from before the patcher marked Heathens (2026-11-22) carry no mark, and those records are not guessed at.
"""
from __future__ import annotations

import struct
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import vv_genealogy as gen
import vv_last_names as ln
import vv_log_additions as additions
import vv_log_tools as tools
from vv_isolan_words import CONVERTED_HOWS, is_heathen_arrival

GAME = 5
GROWN_YEARS = 14                # a Heathen child joins the camp's adults at 14 (Heathen Tribe Expansion and Evolution)
# native/shared/heathen_evo.h section 5: magic, version, game, count, slot, then count x (first, second, formed, state).
COUPLES_MAGIC, COUPLES_VERSION, COUPLES_HEADER, COUPLES_ENTRY, COUPLES_MAX = b"VHC1", 1, 20, 16, 128
COUPLE_ACTIVE = 0


@dataclass
class Counts:
    births: int = 0
    arrivals: int = 0
    deaths: int = 0
    disappeared: int = 0
    joined_yours: int = 0       # Heathens who converted
    came_from_yours: int = 0    # your villagers who became Heathens
    couples_formed: int = 0


@dataclass
class Dead:
    name: str
    age: int | None
    cause: str


@dataclass
class Tribe:
    name: str
    slot: int
    living: list[gen.Person]                                    # the oldest first
    people: dict[int, gen.Person]
    generation: dict[int, int]
    couples: list[tuple[gen.Person, gen.Person]] = field(default_factory=list)
    counts: Counts = field(default_factory=Counts)
    dead: list[Dead] = field(default_factory=list)              # as the logs give them, the newest last

    @property
    def grown(self) -> list[gen.Person]:
        return [p for p in self.living if (p.years or 0) >= GROWN_YEARS]

    @property
    def children(self) -> list[gen.Person]:
        return [p for p in self.living if (p.years or 0) < GROWN_YEARS]

    def children_of(self, *parents: gen.Person) -> list[gen.Person]:
        """Everyone the records name whose parents are all of `parents`."""
        ids = {p.id for p in parents}
        return [p for p in self.people.values() if not p.upcoming and ids <= {p.father, p.mother}]


def ever_heathen(p: gen.Person) -> bool:
    return p.heathen or "Heathen" in p.statuses


def generations(people: dict[int, gen.Person]) -> dict[int, int]:
    """The camp's own generations: a Heathen with no recorded Heathen parent is of the first, a child is one after
    the later of the parents who are or ever were Heathens.  (The Family Tree's generations are the whole
    village's, and place an arrival by YOUR families.)"""
    done: dict[int, int] = {}

    def of(pid: int, path: frozenset) -> int:
        if pid not in done:
            p = people[pid]
            above = [q for q in (p.father, p.mother)
                     if q in people and q != pid and q not in path and ever_heathen(people[q])]
            done[pid] = 1 + max((of(q, path | {pid}) for q in above), default=0)
        return done[pid]

    for pid, p in people.items():
        if ever_heathen(p):
            of(pid, frozenset())
    return done


def couple_identities(raw: bytes, slot: int) -> list[tuple[int, int]]:
    """The couples a Heathen Couples file holds, by title identity.  A file that is not exactly one the game's
    companion writes for this save gives none."""
    if len(raw) < COUPLES_HEADER or raw[:4] != COUPLES_MAGIC:
        return []
    version, game, count, held = struct.unpack_from("<4I", raw, 4)
    if (version, game, held) != (COUPLES_VERSION, GAME, slot) or count > COUPLES_MAX \
            or len(raw) != COUPLES_HEADER + count * COUPLES_ENTRY:
        return []
    entries = struct.iter_unpack("<4I", raw[COUPLES_HEADER:])
    return [(first, second) for first, second, _formed, state in entries if state == COUPLE_ACTIVE]


def _couples(folder: Path, slot: int, data: bytes, living: list[gen.Person]) -> list[tuple]:
    try:
        raw = ln._data_file(folder, "Heathen Couples", f"Heathen Couples - Save {slot}.dat").read_bytes()
    except OSError:
        return []                   # no couple yet, or the patch is not in this game
    who: dict[int, list[gen.Person]] = {}
    for p in living:
        if p.save_at is not None:
            who.setdefault(ln._title_identity(data, p.save_at, ln.FIELDS[GAME]), []).append(p)
    out = []
    for pair in couple_identities(raw, slot):
        # Two Heathens of one name and the same likes and dislikes share an identity: never guessed between.
        found = [who.get(identity, []) for identity in pair]
        if all(len(one) == 1 for one in found) and found[0][0] is not found[1][0]:
            out.append((found[0][0], found[1][0]))
    return out


def _records(folder: Path, slot: int) -> list:
    """Every record of the slot's current village, each once: an upgrade may leave a record word for word in an older
    log folder ("Deaths", "Tribe Parental Records") and the newer one, and that is one record (as the checker's
    deaths_records counts it).  Two alike in ONE folder are two."""
    villages = additions.current_villages(folder, GAME, slot)
    out, kept = [], Counter()               # kept: how many of each text have been taken, over every folder
    here: dict[Path, Counter] = {}          # ...and how many this folder has shown so far
    for path in tools.load_checker().log_files(folder):
        shown = here.setdefault(path.parent, Counter())
        for b in additions.blocks(path):
            if not b.of(slot, GAME, villages) or b.not_kept:
                continue
            text = "\n".join(line.rstrip() for line in b.lines)
            shown[text] += 1
            if shown[text] > kept[text]:
                kept[text] += 1
                out.append(b)
    return out


def _count_logs(folder: Path, slot: int) -> tuple[Counts, list[Dead]]:
    counts, dead = Counts(), []
    for b in _records(folder, slot):
        heathen = additions.is_heathen_record(b)
        if b.heading.startswith("Arrived"):
            how = (b.value("How") or "").strip()
            counts.joined_yours += how in CONVERTED_HOWS
            counts.arrivals += is_heathen_arrival(how)
        elif b.heading.startswith("Disappeared"):
            left = (b.value("What happened") or "").strip() in gen.LEFT_RECORDS
            counts.came_from_yours += left
            counts.disappeared += heathen and not left
        elif heathen and additions.is_birth(b.heading):
            counts.births += 1
        elif heathen and b.heading == "Couple formed":
            counts.couples_formed += 1
        elif heathen and b.heading.startswith("Death"):
            counts.deaths += 1
            cause = (b.value("Cause of death") or "").strip()
            dead.append(Dead(b.value("Name") or "(no name)", b.int_value("Age at death"),
                             "" if cause.startswith("(") else cause))
    return counts, dead


def load(folder: Path, slot: int) -> Tribe:
    """The camp of one New Believers save.  Raises vv_genealogy.GenealogyError when the save cannot be read."""
    folder = Path(folder)
    path = ln.save_path(folder, GAME, slot)
    for _attempt in range(2):
        try:
            data = path.read_bytes()
            village = gen.load_village(folder, GAME, slot)
            if path.read_bytes() == data:
                break
        except OSError as exc:
            raise gen.GenealogyError(f"The save {path.name} could not be read: {exc}") from exc
    else:
        raise gen.GenealogyError("The game saved the village while it was being read. Please try again.")
    living = sorted((p for p in village.living() if p.heathen), key=lambda p: (-(p.age or 0), p.name))
    counts, dead = _count_logs(folder, slot)
    return Tribe(village.tribe, slot, living, village.people, generations(village.people),
                 _couples(folder, slot, data, living), counts, dead)


# ---------------------------------------------------------------------------
# The page's words
# ---------------------------------------------------------------------------

def _years(age: int | None) -> str:
    return "age unknown" if age is None else f"{age // gen.UNITS_PER_YEAR} years old"


def _count(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"


def _who(p: gen.Person) -> str:
    return f"{p.name} ({_years(p.age)})"


def page(tribe: Tribe) -> str:
    """The page as the window shows it."""
    lines = [f"Village: {tribe.name} (Save {tribe.slot})" if tribe.name else f"Save {tribe.slot}", ""]
    c, living, grown = tribe.counts, tribe.living, tribe.grown
    lines.append("== The tribe now ==")
    if living:
        men = sum(p.sex == "Male" for p in grown)
        lines += [f"Living Heathens: {len(living)}",
                  f"  Men: {men}",
                  f"  Women: {len(grown) - men}",
                  f"  Children under {GROWN_YEARS}: {len(tribe.children)}"]
        expecting = sum(p.expecting for p in living)
        if expecting:
            lines.append(f"  Expecting or nursing a baby: {expecting}")
        former = sum(gen.joined_the_tribe_first(p) for p in living)
        if former:
            lines.append(f"  Once in your tribe: {former}")
        lines.append(f"Eldest: {_who(living[0])}")
        lines.append(f"Generations living: {len({tribe.generation[p.id] for p in living})}")
    else:
        lines.append("No Heathen lives at the camp.")
    lines += ["", "== Couples =="]
    for first, second in tribe.couples:
        kids = len(tribe.children_of(first, second))
        lines.append(f"{_who(first)} and {_who(second)}"
                     + (f", {_count(kids, 'child', 'children')} together" if kids else ""))
    if not tribe.couples:
        lines.append("No couples right now.")
    lines += ["", "== Masters =="]
    masters = [p for p in living if p.masters]
    lines += [f"{p.name}: Master {', Master '.join(p.masters)}" for p in masters] or ["No Heathen has mastered a skill."]
    lines += ["", "== What the logs have recorded ==",
              f"Births: {c.births}",
              f"New Heathens who arrived: {c.arrivals}",
              f"Couples formed: {c.couples_formed}",
              f"Deaths: {c.deaths}"]
    if c.disappeared:
        lines.append(f"Disappeared: {c.disappeared}")
    lines += [f"Joined your tribe: {c.joined_yours}",
              f"Came from your tribe: {c.came_from_yours}"]
    by_generation: dict[int, list[gen.Person]] = {}
    for p in living:
        by_generation.setdefault(tribe.generation[p.id], []).append(p)
    for number in sorted(by_generation):
        lines += ["", f"== Generation {gen.roman(number)}: {len(by_generation[number])} living =="]
        for p in by_generation[number]:
            parents = [tribe.people[q].name for q in (p.mother, p.father)
                       if q is not None and not tribe.people[q].placeholder]
            lines.append(f"{p.name}, {p.sex or 'sex unknown'}, {_years(p.age)}"
                         + (f", child of {' and '.join(parents)}" if parents else ""))
    if tribe.dead:
        lines += ["", "== The dead =="]
        for d in tribe.dead:
            age = "age unknown" if d.age is None else f"died at {d.age // gen.UNITS_PER_YEAR}"
            lines.append(f"{d.name}, {age}" + (f", {d.cause}" if d.cause else ""))
    return "\n".join(lines) + "\n"
