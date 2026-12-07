"""Repair Saves & Logs: the Origins changes the Village History shows between two saves, for the saves made before
the Origins upgrades wrote their own records (all five games).

The owner (2026-12-06): "everything is important and must be logged for everything in all vv and vf games", and
"retroactively fill old logs when you can too".  From v1.35.103 every Origins upgrade writes what it changed in
each villager ("Age changed", "Skills changed", "Likes and dislikes changed": "VVFP Parentage Export.dll"
VillagerChangesEnd); this gives the older saves what the Village History can still prove.

THE PROOF.  The Village History log lists every villager at every save with their age, skills, likes and dislikes.
The same villager in two snapshots one after the other -- the only one of their name, sex, head, body, likes and
dislikes in both, or, for a change of likes, the only one of their name, sex, head and body, who aged as the
village did -- gets a PARTIAL record of one of three kinds:

  * Age changed: their age went DOWN (Grant Youth, Set Age to 18), or went up to exactly 18 years (360) by a step
    other than the one most of the village took (Set Age to 18, All Villagers are Exactly 18).  Only when one step
    is the village's most common one: with a tie, or nobody else in both, nothing is known and nothing is added.
  * Skills changed: every skill is 100 in the later snapshot and at least one of them rose to it (Grant Full
    Mastery; src/vv_skill_changes.py leaves exactly these pairs to this module).  New Believers' Devotion is faith,
    logged on its own, and is left out as there.
  * Likes and dislikes changed: their likes or dislikes differ (Grant Running, Clear All Skill Preferences, Check
    Highest Skill).

What cannot be known is left out: which upgrade (or anything else) made the change, what it cost, and when between
the two saves it happened.  The ages, skills, likes and dislikes are the snapshots' own, at each save.  Health,
sickness, jobs and Time Warp are never recovered: the snapshots keep no health, sickness or job, and a warp ages
everybody alike.

NEVER: a pair a recovered record already tells (the same heading, name, From and To: running it again adds nothing);
a change an Origins upgrade's own record already tells (the same villager and the same new value, within those two
saves); a pair from the save the companions' own days began at on (vv_skill_changes.companion_start: the Daily
Changes file or the earliest Daily changes record; their own records tell those).  A save is only read; the slot's
own Births and Conceptions log is appended to through Repair Saves & Logs' own writer (copied first); a record
already written always stands.

THE RECORD, laid out as "VVFP Parentage Export.dll" lays out its own:

    Age changed                                  (or Skills changed, Likes and dislikes changed)
      Name: <name>
      <Custom title, Special villager, Mask, Faction lines>
      Sex: <sex>
      From: <the earlier snapshot's date>
      To: <the later snapshot's date>
      Age: <old> -> <new>                        (or each skill, or Likes / Dislikes, old -> new)
      Head / Body / Likes / Dislikes             (the later snapshot's)
      Note: Recorded afterwards (recovered from the Village History between the saves of <from> and <to>: ...)
"""
from __future__ import annotations

import re
import struct
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import vv_log_tools as tools
import vv_save_layout as layout

KIND_ID = "origins_changes"
LABEL = ("Origins changes between saves, recovered from the Village History (ages, full mastery, likes and "
         "dislikes; saves before the Origins upgrades' own records)")
CHECKED = ("each villager's age, skills, likes and dislikes in every Village History snapshot against the next one "
           "(the only one of their name and looks in both), and the Age changed, Skills changed and Likes and "
           "dislikes changed records already written")
ADDED = "Origins change record added"
AGE = "Age changed"
SKILLS = "Skills changed"
PREFS = "Likes and dislikes changed"
HEADINGS = (AGE, SKILLS, PREFS)
DAILY = "Daily changes"
RECOVERED = "Recorded afterwards"
RANK = 1300                             # after the other kinds' records appended at the same place
EIGHTEEN = 360                          # 18 years, in the game's age units (Set Age to 18)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")
_CHANGE = re.compile(r"^  (.+?): (.*) -> (.*?)\s*$")


@dataclass
class Change:
    heading: str
    before: object                      # vv_missing_deaths.Seen, the earlier snapshot's
    after: object                       # ...the later one's
    lines: list[tuple[str, str, str]]   # (label, old, new)


def _unique(pool: list, level: int) -> dict[tuple, object]:
    count = Counter(s.key(level) for s in pool)
    return {s.key(level): s for s in pool if count[s.key(level)] == 1}


def _step(before: list, after: list) -> int | None:
    """The age step most of the village took between the two saves (the villagers alone of their whole identity in
    both); None when no one step is the most common (a tie, or nobody in both): then no age is known to be odd."""
    a, b = _unique(before, 0), _unique(after, 0)
    steps = Counter(b[k].age - s.age for k, s in a.items() if k in b)
    top = steps.most_common(2)
    if not top or (len(top) == 2 and top[0][1] == top[1][1]):
        return None
    return top[0][0]


def matches(before: list, after: list) -> list[tuple]:
    """(earlier, later, level) for each villager surely the same one in both: the only one of their whole identity
    in each (level 0, at any age), else the only one of name, sex, head and body in each who aged no more than the
    village did (level 4: their likes changed).  Anyone else is ambiguous and left out."""
    import vv_missing_deaths as md
    aged = md._aged(before, after)
    out = []
    a, b = _unique(before, 0), _unique(after, 0)
    used_a, used_b = set(), set()
    for k, s in a.items():
        if k in b:
            out.append((s, b[k], 0))
            used_a.add(id(s))
            used_b.add(id(b[k]))
    if aged is None:
        return out
    rest_a = [s for s in before if id(s) not in used_a]
    rest_b = [t for t in after if id(t) not in used_b]
    # Unique among everyone in the snapshot, not only the unmatched: a lookalike anywhere makes it ambiguous.
    a4, b4 = _unique(before, 4), _unique(after, 4)
    for s in rest_a:
        t = b4.get(s.key(4))
        if t is None or a4.get(s.key(4)) is not s or id(t) in used_b or t not in rest_b:
            continue
        if not 0 <= t.age - s.age <= aged:
            continue
        out.append((s, t, 4))
        used_b.add(id(t))
    return out


def _told(folder: Path, game: int, slot: int) -> tuple[set[tuple], dict[tuple, list[tuple]], str | None]:
    """What the village's logs already tell: the (heading, name, from, to) of every recovered record; for each
    (heading, name) the (label, old, new) lines of the upgrades' own records; and the earliest day a Daily changes
    record begins (None: none yet)."""
    import vv_log_additions as additions
    checker = tools.load_checker()
    villages = additions.current_villages(folder, game, slot)
    recovered: set[tuple] = set()
    live: dict[tuple, list[tuple]] = {}
    first: str | None = None
    for path in checker.log_files(Path(folder)):
        try:
            found = additions.blocks(path)
        except OSError:
            continue
        for b in found:
            if not b.of(slot, game, villages):
                continue
            if b.heading in HEADINGS:
                if any(line.startswith(f"  Note: {RECOVERED}") for line in b.lines):
                    recovered.add((b.heading, b.value("Name"), b.value("From"), b.value("To")))
                    continue
                for line in b.lines[1:]:
                    m = _CHANGE.match(line)
                    if m:
                        live.setdefault((b.heading, b.value("Name")), []).append(m.groups())
            elif b.heading == DAILY:
                m = _DATE.search(b.value("From") or "")
                if m and (first is None or m.group(0) < first):
                    first = m.group(0)
    return recovered, live, first


def _prefs(words: tuple) -> str:
    return ", ".join(words) if words else "(none)"


def _live_tells(live: dict, c: Change) -> bool:
    """An upgrade's own record of this villager tells this change: the same new value (an age: one the later save's
    age grew to from, no older than the earlier save's)."""
    told = live.get((c.heading, c.after.name), ())
    if c.heading == AGE:
        for label, old, new in told:
            if label == "Age" and new.strip().lstrip("-").isdigit() and old.strip().lstrip("-").isdigit():
                if int(new) <= c.after.age and int(old) >= c.before.age:
                    return True
        return False
    wanted = {(label, new) for label, _old, new in c.lines}
    return bool(wanted) and wanted <= {(label, new.strip()) for label, _old, new in told}


def find(folder: Path, game: int, slot: int) -> list[Change]:
    """Every change an Origins upgrade could have made that the Village History proves and no record tells (reads
    only)."""
    import vv_missing_deaths as md
    import vv_skill_changes as sc
    folder = Path(folder)
    snaps = md.snapshots(folder, game, slot)
    if len(snaps) < 2:
        return []
    recovered, live, first = _told(folder, game, slot)
    begun, start = sc.companion_start(folder, game, slot, first)
    out: list[Change] = []
    for i in range(len(snaps) - 1):
        before, after = snaps[i], snaps[i + 1]
        if not before or not after:
            continue
        if sc.told_by_companion(begun, start, before[0].date):
            break                       # from the companions' first save on, their own records tell it
        step = _step(before, after)
        for s, t, level in matches(before, after):
            found: list[Change] = []
            grew = t.age - s.age
            if level == 0 and step is not None and grew != step and (
                    grew < 0 or (t.age == EIGHTEEN and s.age != EIGHTEEN)):
                found.append(Change(AGE, s, t, [("Age", str(s.age), str(t.age))]))
            old = dict(sc.skills_of(s.block, game))
            new = sc.skills_of(t.block, game)
            rose = [(word, str(old[word]), str(value)) for word, value in new if word in old and old[word] != value]
            if new and all(value == sc.MASTERY for _w, value in new) and any(n == str(sc.MASTERY)
                                                                              for _w, _o, n in rose):
                found.append(Change(SKILLS, s, t, rose))
            if s.likes != t.likes or s.dislikes != t.dislikes:
                lines = []
                if s.likes != t.likes:
                    lines.append(("Likes", _prefs(s.likes), _prefs(t.likes)))
                if s.dislikes != t.dislikes:
                    lines.append(("Dislikes", _prefs(s.dislikes), _prefs(t.dislikes)))
                found.append(Change(PREFS, s, t, lines))
            for c in found:
                if (c.heading, t.name, s.date, t.date) in recovered or _live_tells(live, c):
                    continue
                out.append(c)
    return out


def record(c: Change) -> str:
    import vv_missing_deaths as md
    t = c.after
    sex = [f"  Sex: {t.sex}"] if t.sex else []
    return "\n".join([c.heading, f"  Name: {t.name}", *md._titles(t), *sex, f"  From: {c.before.date}",
                      f"  To: {t.date}", *(f"  {label}: {old} -> {new}" for label, old, new in c.lines),
                      *md._looks(t),
                      f"  Note: {RECOVERED} (recovered from the Village History between the saves of "
                      f"{c.before.date} and {t.date}: the values are the two saves' own; what changed it, what it "
                      "cost and exactly when are not known)"])


def plan_kind(folder: Path, game: int, slot: int):
    """The Repair Saves & Logs checklist row: each record appended to the slot's own Births and Conceptions log
    (decided: nothing to ask)."""
    import vv_log_additions as additions
    kind = additions.Kind(KIND_ID, LABEL)
    try:
        found = find(folder, game, slot)
    except (OSError, ValueError, KeyError, IndexError, struct.error) as exc:
        kind.notes.append(f"the Village History could not be read for Origins changes ({exc})")
        return kind
    if not found:
        return kind
    folder = Path(folder)
    header = found[0].after.block.village
    if header is None:
        return kind
    villages = additions.current_villages(folder, game, slot)
    target = layout.append_target(folder, "Births and Conceptions",
                                  f"Virtual Villagers {game} Births and Conceptions Log", slot, "Conception ")
    anchor, lead = additions._append_point(target, slot, game, villages, header)
    for n, c in enumerate(found):
        kind.inserts.append(additions.Insert(target, anchor, RANK + n, line=lead + record(c) + "\n"))
    if lead:
        kind.context["leads"] = {target: lead}
    return kind
