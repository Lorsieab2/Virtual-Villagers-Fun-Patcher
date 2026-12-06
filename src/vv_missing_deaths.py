"""Repair Saves & Logs: a Death or Disappeared record for every villager the Village History shows gone with none
written (all five games; believers, Heathens and puzzle Heathens alike).

The owner (2026-12-06): "every villager heathen of believer needs to be logged so Revive works!!!!!! all 5 games",
and (2026-11-26): "repair logs/saves should also retroactively make revival files for any deceased/disappeared
villagers. anything that has villager data. for saves made before the patch".  Revive Buried/Disappeared Villagers
lists only the Deaths log's "Death <n>" and "Disappeared" records (native/vvfp_story_upgrades/story_revive.inc), so
a villager who left with no record -- a death the companion never saw (before it was installed, while the game
caught up on time away or a Time Warp, a Heathen's death an older build did not log) -- could never come back.

THE PROOF.  The Village History log lists every villager at every save.  A villager in one snapshot whom the next
one does not hold -- not under their name and looks, nor renamed, nor with new looks, nor in any later snapshot of
the same life (a later one no younger) -- left the village between those two saves.  Their record is added when the
village's Death and Disappeared records hold none that can be that departure: one of the same name whose looks are
theirs or unknown, whose age is between the age they were last seen at and the most the village aged by the next
snapshot, or unknown.  A "Left the tribe" record is not one (that villager is still in the village, a Heathen).

WHAT THE RECORD SAYS (each field marked: a "Details" line says which are exact, inferred or unknown):
  * a grave of theirs still in the save (the same name, an age at death between the two snapshots' and, in The
    Tree of Life and New Believers, the same head and body), or at New Believers' Shrine to the Ancestors: a
    "Death <n>" record with the grave's own age, cause, grave line and epitaph (exact), numbered on from the game's
    highest -- the same name and age the grave backfill ("VVFP Parentage Export.dll" RecordGravesMissingFromLog)
    keys a grave's record by, so it never files that grave a second one;
  * no grave: a "Disappeared" record (died or vanished: the logs do not say which), the age they were last seen at
    (inferred: no more than they were then), "What happened" saying how it was found.
  Name, sex, head, body, likes, dislikes, custom title, special title, mask and New Believers' faction are the last
  snapshot's (exact as of then).  Laid out as "VVFP Parentage Export.dll" WriteVillageRecord writes a Death or
  Disappeared record, appended to the slot's own Deaths log.

THE REVIVE SNAPSHOT.  Made by Repair Saves & Logs' revival backfill (src/vv_revive_backfill.py), which runs after the
records are in: the newest entry of the villager the save's stale copies, its older generations and the backups
hold -- now that the record names them.  `dry_run` shows both without writing anything.

NEW BELIEVERS' SHRINE TO THE ANCESTORS.  A Heathen with no grave, in a village whose Shrine to the Ancestors is in
use ("VVFP Heathen Mausoleum.dll" keeps its file), is asked about: the record only (the default), or the record and a
grave at the Shrine ("VVFP Heathen Mausoleum.dll"'s file, appended in the stock Roster of the Dead layout; the cause
unknown, no epitaph) -- a grave says they were buried, which the logs cannot prove, so it is the player's word.

NEVER: a save is only read; a log is appended to through Repair Saves & Logs' own writer (copied first); running it
again adds nothing (the records it added cover those departures).  A record already written always stands.
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

import vv_log_tools as tools
import vv_save_layout as layout

KIND_ID = "missing_deaths"
LABEL = "Death or Disappeared records of villagers gone from the Village History with none written"
CHECKED = ("the villagers each Village History snapshot holds against the next ones (under their name and looks, "
           "renamed or with new looks), the Death and Disappeared records, the save's graves and the Shrine to the "
           "Ancestors")
ADDED = "Missing Death or Disappeared record added"

RECORD_ONLY = "Add the record only (no grave)"
WITH_SHRINE = "Add the record and a grave at the Shrine to the Ancestors"
RANK = 1000                             # after the other kinds' records appended at the same place

GONE = "Gone from the village with no record written (died or vanished: the logs do not say which)"
SHRINE_PREFIX = "the Shrine to the Ancestors"
SHRINE_MAGIC = 0x314D4856               # 'VHM1' (native/shared/heathen_evo.h)
SHRINE_HEADER = 20
SHRINE_ENTRY = 0x5C
SHRINE_MAX = 500
SHRINE_FOLDER = "Heathen Mausoleum"
CHILD_AGE = 280                         # the grave's child byte: under 14 years


# ---------------------------------------------------------------------------------------------------
# The Village History
# ---------------------------------------------------------------------------------------------------

@dataclass
class Seen:
    """One villager in one Village History snapshot."""
    block: object
    snapshot: int
    date: str
    name: str
    sex: str | None
    head: int
    body: int
    likes: tuple
    dislikes: tuple
    age: int

    def key(self, level: int) -> tuple:
        if level == 0:
            return (self.name, self.sex, self.head, self.body, self.likes, self.dislikes)
        if level == 1:
            return (self.name, self.sex, self.likes, self.dislikes)                  # new looks
        if level == 2:
            return (self.sex, self.head, self.body, self.likes, self.dislikes)       # renamed
        if level == 3:
            return (self.name, self.head, self.body, self.likes, self.dislikes)      # sex changed
        return (self.name, self.sex, self.head, self.body)                           # likes changed


LEVELS = 5


def _seen(b, snapshot: int) -> Seen | None:
    name, head, body = b.identity
    age = b.int_value("Age")
    if not name or head is None or body is None or age is None:
        return None
    return Seen(b, snapshot, b.date or "", name, b.value("Sex"), head, body,
                tools.preference_words(b.value("Likes")), tools.preference_words(b.value("Dislikes")), age)


def snapshots(folder: Path, game: int, slot: int) -> list[list[Seen]]:
    """The slot's village's Village History snapshots, oldest first (the files as one history), each its
    villagers.  A snapshot starts at its "=== ... ===" date line (a new date, or "Villager 1" again)."""
    import vv_log_additions as additions
    checker = tools.load_checker()
    villages = additions.current_villages(folder, game, slot)
    out: list[list[Seen]] = []
    last = None
    for path in checker.history_files(Path(folder), slot):
        try:
            found = additions.blocks(path)
        except OSError:
            continue
        for b in found:
            if not b.of(slot, game, villages) or not re.fullmatch(r"Villager \d+", b.heading):
                continue
            here = (path, b.date)
            if here != last or b.heading == "Villager 1":
                out.append([])
                last = here
            s = _seen(b, len(out) - 1)
            if s is not None:
                out[-1].append(s)
    return [snap for snap in out if snap]


@dataclass
class Departure:
    seen: Seen                          # their last snapshot entry
    gone_by: str                        # the date of the first snapshot without them
    most: int | None                    # the oldest they can have been when they left (None: not known)


def _aged(before: list[Seen], after: list[Seen]) -> int | None:
    """How much the village aged between two snapshots: the most any villager in both (by their whole identity,
    one of that identity in each) grew older.  None when nobody is in both."""
    count_a: dict[tuple, list[Seen]] = {}
    count_b: dict[tuple, list[Seen]] = {}
    for s in before:
        count_a.setdefault(s.key(0), []).append(s)
    for s in after:
        count_b.setdefault(s.key(0), []).append(s)
    grew = [count_b[k][0].age - v[0].age for k, v in count_a.items()
            if len(v) == 1 and len(count_b.get(k, ())) == 1 and count_b[k][0].age >= v[0].age]
    return max(grew) if grew else None


def departures(folder: Path, game: int, slot: int, snaps: list[list[Seen]] | None = None) -> list[Departure]:
    """Every villager a snapshot holds whom the next one does not (under their whole identity at any age, or a looser
    one that aged as the village did), and no later snapshot holds again in the same life."""
    snaps = snapshots(folder, game, slot) if snaps is None else snaps
    out: list[Departure] = []
    later: dict[tuple, list[tuple[int, int]]] = {}       # whole identity -> (snapshot, age), every snapshot
    for k, snap in enumerate(snaps):
        for s in snap:
            later.setdefault(s.key(0), []).append((k, s.age))
    for i in range(len(snaps) - 1):
        before, after = snaps[i], snaps[i + 1]
        aged = _aged(before, after)
        left = sorted(before, key=lambda s: -s.age)
        free = list(after)
        for level in range(LEVELS):
            by_key: dict[tuple, list[Seen]] = {}
            for s in free:
                by_key.setdefault(s.key(level), []).append(s)
            still = []
            for s in left:
                # The whole identity is the same villager whatever the age: an event or a story outcome can make a
                # living villager younger (story_tables.h: an age set to 250 or 80, five years taken off; Codex, PR
                # #944), and one Revive brought back already has a record of their death (Revive lists only those).
                # A looser match (a new name, new looks...) must also have aged as the village did.
                fits = [t for t in by_key.get(s.key(level), ())
                        if level == 0 or (t.age >= s.age and (aged is None or t.age <= s.age + aged))]
                if not fits:
                    still.append(s)
                    continue
                t = min(fits, key=lambda t: (t.age < s.age, abs(t.age - s.age)))
                by_key[s.key(level)].remove(t)
                free.remove(t)
            left = still
        if len(left) == len(before):
            # Nobody of one snapshot is in the next: not the same village (a Start Over under the same name), or
            # it cannot be told -- never a whole village's records.
            continue
        for s in left:
            # A later snapshot of the same life (no younger than now): only missing from one snapshot.
            if any(k > i + 1 and age >= s.age for k, age in later.get(s.key(0), ())):
                continue
            out.append(Departure(s, snaps[i + 1][0].date if snaps[i + 1] else "",
                                 s.age + aged if aged is not None else None))
    return out


# ---------------------------------------------------------------------------------------------------
# The records already there, and the graves
# ---------------------------------------------------------------------------------------------------

def _records(folder: Path, game: int, slot: int) -> list:
    """The village's Death and Disappeared records (a "Left the tribe" record is not a departure)."""
    import vv_log_additions as additions
    out = []
    for b in additions.person_blocks(folder, slot, game):
        if b.heading.startswith("Death ") or additions.DISAPPEARED_HEADING.match(b.heading):
            if b.value("What happened") in additions.LEFT_RECORDS:
                continue
            out.append(b)
    return out


def _age_of(b) -> int | None:
    raw = b.value("Age at death") or b.value("Age")
    try:
        return int(raw) if raw is not None else None
    except ValueError:
        return None


def _covers(b, d: Departure) -> bool:
    s = d.seen
    name, head, body = b.identity
    if name != s.name:
        return False
    if (head is not None and head != s.head) or (body is not None and body != s.body):
        return False
    sex = b.value("Sex")
    if sex in ("Male", "Female") and s.sex in ("Male", "Female") and sex != s.sex:
        return False
    age = _age_of(b)
    return age is None or (age >= s.age and (d.most is None or age <= d.most))


@dataclass
class Grave:
    name: str
    age: int
    grave: str
    cause: str
    epitaph: str
    head: int | None
    body: int | None
    shrine: bool


def _shrine_path(folder: Path, slot: int) -> Path:
    return layout.route(Path(folder), f"{layout.DATA}\\{SHRINE_FOLDER}\\Heathen Mausoleum - Save {slot}.dat")


def _shrine_table(folder: Path, slot: int) -> tuple[Path, bytes] | None:
    """The Shrine to the Ancestors' file when it is a whole valid one for this slot (the DLL's own checks), else
    None: never read further, never written."""
    path = _shrine_path(folder, slot)
    try:
        data = path.read_bytes()
    except OSError:
        return None
    return (path, data) if _valid_table(data, slot) else None


def _valid_table(data: bytes, slot: int) -> bool:
    """native/vvfp_heathen_mausoleum valid_file: the header ('VHM1', version 1, game 5, a count of at most 500, this
    slot), the length, and every entry valid."""
    if len(data) < SHRINE_HEADER:
        return False
    magic, version, game, count, file_slot = struct.unpack_from("<5I", data)
    if (magic != SHRINE_MAGIC or version != 1 or game != 5 or file_slot != slot or count > SHRINE_MAX
            or len(data) != SHRINE_HEADER + count * SHRINE_ENTRY):
        return False
    return all(_entry_valid(data[SHRINE_HEADER + k * SHRINE_ENTRY: SHRINE_HEADER + (k + 1) * SHRINE_ENTRY])
               for k in range(count))


def _entry_valid(e: bytes) -> bool:
    """native/vvfp_heathen_mausoleum entry_valid: a printable name ended within 0x19 bytes, age > 0, profession
    -1..5, cause -1..4."""
    end = e.find(b"\0", 0, 0x19)
    if end < 0 or any(c < 0x20 for c in e[:end]):
        return False
    age = struct.unpack_from("<i", e, 0x1C)[0]
    job = struct.unpack_from("<i", e, 0x28)[0]
    cause = struct.unpack_from("<i", e, 0x34)[0]
    return age > 0 and -1 <= job <= 5 and -1 <= cause <= 4


def graves(folder: Path, game: int, slot: int) -> list[Grave]:
    """The save's graves and New Believers' Shrine to the Ancestors' (read only)."""
    import vv_graves
    import vv_last_names as ln
    from vv_game_text import GAME_TEXT
    out = []
    try:
        data = ln.save_path(Path(folder), game, slot).read_bytes()
        found = vv_graves.read_graves(game, data)
    except (OSError, vv_graves.GraveError, ln.LastNamesError):
        found = []
    for g in found:
        v = g.values
        out.append(Grave(v["name"], v["age"], v["grave"], v.get("cause", "Unknown causes"), v.get("epitaph") or "",
                         v.get("head"), v.get("body"), False))
    table = _shrine_table(folder, slot) if game == 5 else None
    if table is not None:
        _path, raw = table
        for k in range(struct.unpack_from("<I", raw, 12)[0]):
            e = raw[SHRINE_HEADER + k * SHRINE_ENTRY: SHRINE_HEADER + (k + 1) * SHRINE_ENTRY]
            age, head, body, job, value = struct.unpack_from("<5i", e, 0x1C)
            cause = struct.unpack_from("<i", e, 0x34)[0]
            out.append(Grave(e[:0x19].split(b"\0", 1)[0].decode(GAME_TEXT), age,
                             f"{SHRINE_PREFIX} ({vv_graves.grave_line(5, job, value, age)})",
                             vv_graves.CAUSE_WORDS.get(cause, f"(cause {cause})"),
                             e[0x38:0x58].split(b"\0", 1)[0].decode(GAME_TEXT), head, body, True))
    return out


# ---------------------------------------------------------------------------------------------------
# The records to add
# ---------------------------------------------------------------------------------------------------

def _prefs(words: tuple) -> str:
    return ", ".join(words) if words else "(none)"


def _titles(s: Seen) -> list[str]:
    """The lines under the name, in the exporter's order: Custom title, Special villager, Mask, then New Believers'
    Faction for a Heathen (a believer's record has none)."""
    import vv_log_additions as additions
    out = [f"  {label}: {s.block.value(label)}" for label in ("Custom title", "Special villager", "Mask")
           if s.block.value(label)]
    faction = s.block.value("Faction")
    if additions.is_heathen_faction(faction):
        out.append(f"  Faction: {faction.strip()}")
    return out


def _where(d: Departure) -> str:
    return (f"in the Village History snapshot of {d.seen.date}, aged {d.seen.age}; not in the one of {d.gone_by} "
            "or any after it")


def _looks(s: Seen) -> list[str]:
    return [f"  Head: {s.head}", f"  Body: {s.body}", f"  Likes: {_prefs(s.likes)}",
            f"  Dislikes: {_prefs(s.dislikes)}"]


def _known(d: Departure) -> str:
    extra = [word for label, word in (("Custom title", "custom title"), ("Special villager", "special title"),
                                      ("Mask", "mask")) if d.seen.block.value(label)]
    extra += ["faction"] if any(line.startswith("  Faction:") for line in _titles(d.seen)) else []
    return f"name, sex, head, body, likes, dislikes{''.join(', ' + w for w in extra)} exact (as last seen, {d.seen.date})"


def disappeared_record(d: Departure) -> str:
    s = d.seen
    most = (f"no older than {d.most} when they left" if d.most is not None and d.most > s.age
            else "gone by the next save" if d.most is not None else "how much later they left is not known")
    return "\n".join(["Disappeared", f"  Name: {s.name}", *_titles(s), f"  Age: {s.age}",
                      f"  Sex: {s.sex or '(unknown)'}", f"  What happened: {GONE}", *_looks(s),
                      f"  Note: Recorded afterwards ({_where(d)})",
                      f"  Details: {_known(d)}; age inferred (the age last seen; {most}); "
                      "how they left unknown"])


def death_record(d: Departure, number: int, g: Grave, where: str = "their grave is in the save",
                 details: str = "age at death, cause, grave and epitaph exact (the grave)") -> str:
    s = d.seen
    return "\n".join([f"Death {number}", f"  Name: {s.name}", *_titles(s), f"  Age at death: {g.age}",
                      f"  Cause of death: {g.cause}", f"  Grave: {g.grave}", f"  Epitaph: {g.epitaph or '(none)'}",
                      f"  Sex: {s.sex or '(unknown)'}", *_looks(s),
                      f"  Note: Recorded afterwards ({_where(d)}; {where})",
                      f"  Details: {_known(d)}; {details}"])


def _highest_death(folder: Path, game: int) -> int:
    """The game's highest "Death <n>": every folder of the game is one sequence (src/vv_save_layout.py)."""
    import vv_log_additions as additions
    checker = tools.load_checker()
    highest = 0
    for path in checker.game_logs(Path(folder), layout.DEATHS_LOGS, f"Virtual Villagers {game} Deaths Log"):
        try:
            found = additions.blocks(path)
        except OSError:
            continue
        for b in found:
            m = re.fullmatch(r"Death (\d+)", b.heading)
            if m and (b.game is None or b.game == game):
                highest = max(highest, int(m.group(1)))
    return highest


@dataclass
class Missing:
    departure: Departure
    grave: Grave | None = None
    shrine: bool = False                # asked: a grave at the Shrine to the Ancestors may be added


@dataclass
class Found:
    missing: list[Missing] = field(default_factory=list)
    covered: int = 0                    # departures a record already covers
    in_save: int = 0                    # ...still in the save (an unburied body, or living)
    snapshots: int = 0


def in_save(folder: Path, game: int, slot: int) -> list[tuple]:
    """(name, sex, head, body, age) of every villager the save loads, its unburied bodies included; [] when the
    save cannot be read."""
    import vv_last_names as ln
    try:
        return [(p.name, p.sex, p.head, p.body, p.age) for p in ln.living(Path(folder), game, slot, bodies=True)]
    except (OSError, ln.LastNamesError, ValueError, KeyError, IndexError, struct.error):
        return []


def find(folder: Path, game: int, slot: int) -> Found:
    """Every departure the Village History proves with no Death or Disappeared record (reads only)."""
    folder = Path(folder)
    snaps = snapshots(folder, game, slot)
    result = Found(snapshots=len(snaps))
    if len(snaps) < 2:
        return result
    records = _records(folder, game, slot)
    used: set[int] = set()
    every = graves(folder, game, slot)
    record_keys = [(b.value("Name"), _age_of(b)) for b in records if b.heading.startswith("Death ")]
    taken_graves: set[int] = set()
    for k, g in enumerate(every):            # a grave a Death record already names is that record's
        if (g.name, g.age) in record_keys:
            record_keys.remove((g.name, g.age))
            taken_graves.add(k)
    table = _shrine_table(folder, slot) if game == 5 else None
    room = SHRINE_MAX - struct.unpack_from("<I", table[1], 12)[0] if table is not None else 0
    import vv_log_additions as additions
    present = in_save(folder, game, slot)
    for d in departures(folder, game, slot, snaps):
        hit = next((k for k, b in enumerate(records) if k not in used and _covers(b, d)), None)
        if hit is not None:
            used.add(hit)
            result.covered += 1
            continue
        s = d.seen
        # A body keeps the age it died at: no more than the most the village aged by the next save (younger is
        # possible: an event can make a villager younger before they die; Codex, PR #944).
        body = next((k for k, p in enumerate(present) if p[:4] == (s.name, s.sex, s.head, s.body)
                     and (d.most is None or p[4] <= d.most)), None)
        if body is not None:
            # Still in the save -- a body not yet buried (the Village History lists the living only), or living:
            # the companion records them at the burial (or when the body is gone), so nothing is added now.
            present.pop(body)
            result.in_save += 1
            continue
        grave = None
        for k, g in enumerate(every):
            if k in taken_graves or g.name != s.name or g.age < s.age or (d.most is not None and g.age > d.most):
                continue
            if (g.head is not None and g.head != s.head) or (g.body is not None and g.body != s.body):
                continue
            grave = k
            break
        if grave is not None:
            taken_graves.add(grave)
        # A Heathen with no grave may be given one at the Shrine to the Ancestors (asked), while it has room, and only
        # a grave the Heathen Mausoleum accepts (shrine_entry: an age above 0, a name that fits; Codex, PR #944).
        ask = (grave is None and room > 0 and additions.is_heathen_faction(s.block.value("Faction"))
               and shrine_entry(s) is not None)
        room -= 1 if ask else 0
        result.missing.append(Missing(d, every[grave] if grave is not None else None, ask))
    return result


def plan_kind(folder: Path, game: int, slot: int):
    """The Repair Saves & Logs checklist row: each missing record appended to the slot's own Deaths log (decided),
    and for a Heathen of a village whose Shrine to the Ancestors is in use, a question: the record only, or with a
    grave there."""
    import vv_log_additions as additions
    kind = additions.Kind(KIND_ID, LABEL)
    try:
        found = find(folder, game, slot)
    except (OSError, ValueError, KeyError, IndexError, struct.error) as exc:
        kind.notes.append(f"the Village History could not be read for departures with no record ({exc})")
        return kind
    if not found.missing:
        return kind
    folder = Path(folder)
    villages = additions.current_villages(folder, game, slot)
    stem = f"Virtual Villagers {game} Deaths Log"
    target = layout.append_target(folder, layout.DEATHS_LOGS, stem, slot, "Death ")
    header = found.missing[0].departure.seen.block.village
    if header is None:
        return kind
    anchor, lead = additions._append_point(target, slot, game, villages, header)
    number = _highest_death(folder, game)
    shrine_graves: dict[str, bytes] = {}
    for n, m in enumerate(found.missing):
        d, s = m.departure, m.departure.seen
        # The village's header leads every record (the first one kept carries it; the rest drop it at apply).
        if m.grave is not None:
            number += 1
            kind.inserts.append(additions.Insert(target, anchor, RANK + n, line=lead + death_record(d, number, m.grave)
                                                 + "\n"))
            continue
        text = lead + disappeared_record(d) + "\n"
        if not m.shrine:
            kind.inserts.append(additions.Insert(target, anchor, RANK + n, line=text))
            continue
        number += 1
        entry, grave = shrine_entry(s)
        key = f"{KIND_ID}|shrine|{s.name}|{s.head}|{s.body}|{s.age}"
        kind.questions[key] = additions.Question(
            key, f"{s.name} (head {s.head}, body {s.body}), a Heathen, is gone from the village with no record "
                 f"written ({_where(d)}). The record is added either way; give them a grave at the Shrine to the "
                 "Ancestors too? (Nothing shows they were buried.)",
            [RECORD_ONLY, WITH_SHRINE], RECORD_ONLY, "Shrine grave", ((s.name, s.head, s.body),))
        kind.inserts.append(additions.Insert(
            target, anchor, RANK + n, question=key,
            by_answer={RECORD_ONLY: text, WITH_SHRINE: lead + death_record(
                d, number, grave, where="the grave was added at the Shrine to the Ancestors by Repair Saves & Logs, "
                                        "as the player chose",
                details="age at death inferred (the age last seen); cause unknown; the grave added afterwards")
                + "\n"}))
        shrine_graves[key] = entry
    if lead:
        kind.context["leads"] = {target: lead}
    if shrine_graves:
        kind.context["shrine"] = {"path": _shrine_path(folder, slot), "slot": slot, "entries": shrine_graves}
    return kind


def shrine_entry(s: Seen) -> tuple[bytes, Grave] | None:
    """A grave at the Shrine to the Ancestors for `s`, in the stock Roster of the Dead layout as the game's writer
    0x464C70 fills one: the name, the age last seen, the looks, the best skill as the job (vv_graves.stock_job),
    the child and male bytes; the cause unknown (-1) and no epitaph.  None when these cannot make an entry the Heathen
    Mausoleum accepts (its entry_valid: an age of 0, a name that does not fit or is not printable): never one it would
    refuse, which would make it set the whole file aside (Codex, PR #944)."""
    import vv_graves
    from vv_game_text import GAME_TEXT
    skills = s.block.skills
    job, value = vv_graves.stock_job(5, skills) if len(skills) == 6 else (-1, 0)
    e = bytearray(SHRINE_ENTRY)
    try:
        name = s.name.encode(GAME_TEXT)
    except UnicodeEncodeError:
        return None
    if not name or len(name) > 0x18 or s.age <= 0:
        return None
    e[:len(name)] = name
    struct.pack_into("<5i", e, 0x1C, s.age, s.head, s.body, job, value)
    e[0x32] = 1 if s.age < CHILD_AGE else 0
    e[0x33] = 1 if s.sex == "Male" else 0
    struct.pack_into("<i", e, 0x34, -1)
    if not _entry_valid(bytes(e)):
        return None
    line = f"{SHRINE_PREFIX} ({vv_graves.grave_line(5, job, value, s.age)})"
    return bytes(e), Grave(s.name, s.age, line, vv_graves.CAUSE_WORDS[-1], "", s.head, s.body, True)


def write_shrine(folder: Path, kind, answers: dict[str, str]) -> tuple[int, str]:
    """The Shrine to the Ancestors' graves the player chose, appended to its file (copied first, written through a
    temporary file): (how many, the copy's name).  Only a file that is still a whole valid one with room is written
    (the plan asked only while there was room)."""
    import vv_log_additions as additions
    plan = kind.context.get("shrine") or {}
    wanted = [entry for key, entry in plan.get("entries", {}).items() if answers.get(key) == WITH_SHRINE]
    if not wanted:
        return 0, ""
    table = _shrine_table(folder, plan["slot"])
    if table is None:
        raise tools.LogToolError("The Shrine to the Ancestors' graves file is not one this tool can write, so no "
                                 "grave was added there (the records were).")
    path, data = table
    count = struct.unpack_from("<I", data, 12)[0]
    if count + len(wanted) > SHRINE_MAX:
        raise tools.LogToolError("The Shrine to the Ancestors is full, so no grave was added there (the records "
                                 "were).")
    updated = bytearray(data[:SHRINE_HEADER]) + data[SHRINE_HEADER:] + b"".join(wanted)
    struct.pack_into("<I", updated, 12, count + len(wanted))
    # The whole file as the DLL will check it (valid_file: the header and every entry), before anything is written:
    # one entry it refuses would set every grave there aside (Codex, PR #944).
    if not _valid_table(bytes(updated), plan["slot"]):
        raise tools.LogToolError("The graves for the Shrine to the Ancestors would not make a file the game reads, so "
                                 "none was added there (the records were).")
    backup = tools._word_backup(Path(folder), path)
    try:
        additions._replace_file(path, bytes(updated), backup)
    except OSError as exc:
        raise tools.LogToolError(f"No grave was added at the Shrine to the Ancestors ({exc}); the records were.") \
            from exc
    return len(wanted), backup.name


# ---------------------------------------------------------------------------------------------------
# A dry run: what a Repair would add, nothing written
# ---------------------------------------------------------------------------------------------------

@dataclass
class DryRun:
    records: list[str]
    snapshots: list[str]                 # "<name>: <source>" (src/vv_revive_backfill.py)
    not_found: list[str]
    covered: int
    in_save: int                         # gone from the Village History, still in the save (a body)
    history: int


def dry_run(folder: Path, game: int, slot: int) -> DryRun:
    """The records this would add (the default answers) and the revival snapshots the backfill would then make for
    them, from the save, its older generations and the backups.  Reads only."""
    import vv_revive_backfill as rb
    found = find(folder, game, slot)
    kind = plan_kind(folder, game, slot)
    records = [ins.line or ins.by_answer.get(RECORD_ONLY, "") for ins in kind.inserts]
    extra = [rb.departed_from_record(game, text) for text in records]
    _snaps, result = rb.plan(Path(folder), game, slot, extra=[p for p in extra if p is not None])
    return DryRun(records, result.made, result.not_found, found.covered, found.in_save, found.snapshots)
