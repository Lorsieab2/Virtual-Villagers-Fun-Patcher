"""Repair Saves & Logs: the skill changes the Village History shows between two saves, for the saves made before the
Daily changes records were written (all five games).

The owner (2026-12-06): "everything is important and must be logged for everything in all vv and vf games", asked
whether everyday skill and health changes should be logged too: "yes", and "retroactively fill old logs when you can
too".  "VVFP Cause of Death.dll" writes a "Daily changes" record per villager per game day from now on
(native/vvfp_cause_of_death/cod_daily.inc); this gives the older saves what can still be known.

THE PROOF.  The Village History log lists every villager at every save with their skills.  The same villager in two
snapshots one after the other -- under their name and looks, or renamed, with new looks, a new sex or new likes, and
aged as the village did (the same matching as src/vv_missing_deaths.py) -- whose skills differ gets ONE "Changes
between saves" record for that pair of saves: each skill that changed, old -> new, by the snapshot's own word for it.
Only the skills: the snapshots keep no health or sickness, so none is recovered (nothing is ever guessed).

NEVER:
  * New Believers' Devotion (faith: logged on its own);
  * a pair where every skill is 100 in the later snapshot and one of them rose to it: an Origins mastery, which its
    own records tell;
  * a pair from the earliest Daily changes record of the village on: the companion's records tell those;
  * a pair a "Changes between saves" record already tells (the same name, From and To): running it again adds
    nothing.
A save is only read; the slot's own Births and Conceptions log is appended to through Repair Saves & Logs' own writer
(copied first); a record already written always stands.

THE RECORD, laid out as "VVFP Parentage Export.dll" lays out a Daily changes record:

    Changes between saves
      Name: <name>
      <Custom title, Special villager, Mask, Faction lines>
      From: <the earlier snapshot's date>
      To: <the later snapshot's date>
      Head / Body / Likes / Dislikes      (the later snapshot's)
      <skill>: <old> -> <new>
      Note: Recorded afterwards (recovered from the Village History: the snapshots of <from> and <to>)
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass
from pathlib import Path

import vv_log_tools as tools
import vv_save_layout as layout

KIND_ID = "skill_changes"
LABEL = "Skill changes between saves, recovered from the Village History (saves before the Daily changes records)"
CHECKED = ("each villager's skills in every Village History snapshot against the next one (under their name and "
           "looks, renamed or with new looks), and the Daily changes and Changes between saves records already "
           "written")
ADDED = "Changes between saves record added"
HEADING = "Changes between saves"
DAILY = "Daily changes"
RANK = 1200                             # after the other kinds' records appended at the same place
MASTERY = 100
FAITH = "Devotion"                      # New Believers' sixth skill: faith, logged on its own
_SKILL_LINE = re.compile(r"^    (\S+)\s+(-?\d+)\s*$")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")


def skills_of(block, game: int) -> list[tuple[str, int]]:
    """The snapshot's Skills block as (its own word, value), New Believers' Devotion left out."""
    out: list[tuple[str, int]] = []
    inside = False
    for line in block.lines:
        if line.startswith("  Skills:"):
            inside = True
            continue
        if inside:
            m = _SKILL_LINE.match(line)
            if not m:
                break
            if game == 5 and m.group(1) == FAITH:
                continue
            out.append((m.group(1), int(m.group(2))))
    return out


@dataclass
class Change:
    before: object                      # vv_missing_deaths.Seen, the earlier snapshot's
    after: object                       # ...the later one's
    lines: list[tuple[str, int, int]]   # (skill, old, new)


def pairs(before: list, after: list) -> list[tuple]:
    """Each villager of `before` and the same villager in `after` (vv_missing_deaths.departures' matching: the whole
    identity at any age, else a looser one that aged as the village did)."""
    import vv_missing_deaths as md
    aged = md._aged(before, after)
    left = sorted(before, key=lambda s: -s.age)
    free = list(after)
    out = []
    for level in range(md.LEVELS):
        by_key: dict[tuple, list] = {}
        for s in free:
            by_key.setdefault(s.key(level), []).append(s)
        still = []
        for s in left:
            fits = [t for t in by_key.get(s.key(level), ())
                    if level == 0 or (t.age >= s.age and (aged is None or t.age <= s.age + aged))]
            if not fits:
                still.append(s)
                continue
            t = min(fits, key=lambda t: (t.age < s.age, abs(t.age - s.age)))
            by_key[s.key(level)].remove(t)
            free.remove(t)
            out.append((s, t))
        left = still
    return out


def _written(folder: Path, game: int, slot: int) -> tuple[set[tuple], str | None]:
    """The (name, from, to) of every Changes between saves record of the village, and the earliest day a Daily
    changes record of it begins (None: none yet)."""
    import vv_log_additions as additions
    checker = tools.load_checker()
    villages = additions.current_villages(folder, game, slot)
    told: set[tuple] = set()
    first: str | None = None
    for path in checker.log_files(Path(folder)):
        try:
            found = additions.blocks(path)
        except OSError:
            continue
        for b in found:
            if not b.of(slot, game, villages):
                continue
            if b.heading == HEADING:
                told.add((b.value("Name"), b.value("From"), b.value("To")))
            elif b.heading == DAILY:
                m = _DATE.search(b.value("From") or "")
                if m and (first is None or m.group(0) < first):
                    first = m.group(0)
    return told, first


def find(folder: Path, game: int, slot: int) -> list[Change]:
    """Every pair of saves in which a villager's skills changed and no record tells it (reads only)."""
    import vv_missing_deaths as md
    folder = Path(folder)
    snaps = md.snapshots(folder, game, slot)
    if len(snaps) < 2:
        return []
    told, first = _written(folder, game, slot)
    out: list[Change] = []
    for i in range(len(snaps) - 1):
        before, after = snaps[i], snaps[i + 1]
        if not before or not after:
            continue
        if first is not None and before[0].date >= first:
            break                       # the companion's own records tell the days from its first one on
        for s, t in pairs(before, after):
            old = dict(skills_of(s.block, game))
            new = skills_of(t.block, game)
            lines = [(word, old[word], value) for word, value in new if word in old and old[word] != value]
            if not lines:
                continue
            if all(value == MASTERY for _w, value in new) and any(n == MASTERY for _w, _o, n in lines):
                continue                # an Origins mastery: its own records tell it
            if (t.name, s.date, t.date) in told:
                continue
            out.append(Change(s, t, lines))
    return out


def record(c: Change) -> str:
    import vv_missing_deaths as md
    t = c.after
    return "\n".join([HEADING, f"  Name: {t.name}", *md._titles(t), f"  From: {c.before.date}", f"  To: {t.date}",
                      *md._looks(t), *(f"  {word}: {old} -> {new}" for word, old, new in c.lines),
                      f"  Note: Recorded afterwards (recovered from the Village History: the snapshots of "
                      f"{c.before.date} and {t.date})"])


def plan_kind(folder: Path, game: int, slot: int):
    """The Repair Saves & Logs checklist row: each record appended to the slot's own Births and Conceptions log
    (decided: nothing to ask)."""
    import vv_log_additions as additions
    kind = additions.Kind(KIND_ID, LABEL)
    try:
        found = find(folder, game, slot)
    except (OSError, ValueError, KeyError, IndexError, struct.error) as exc:
        kind.notes.append(f"the Village History could not be read for skill changes ({exc})")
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
