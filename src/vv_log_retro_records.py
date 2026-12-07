"""Repair Saves & Logs: records the logs never had, recovered from what the logs themselves prove (all five games).

The owner (2026-12-06): "everything is important and must be logged for everything in all vv and vf games" and
"retroactively fill old logs when you can too".  A patcher build before these records existed wrote nothing for:

  * A RENAME IN PLAY (The Lost Children to New Believers; A New Home's parentage companion has written one since
    v1.35.63).  The Village History lists every villager at every save.  A villager of one snapshot who is in the
    next one under another name -- the same sex, head, body, likes, dislikes and parents, aged on by no more than the
    village did -- and nobody else in either snapshot fits, was renamed between those two saves.  A "Name changed"
    record is added, laid out as "VVFP Parentage Export.dll" WriteVillageRecord writes one (Name, the titles, Old
    name, Age, Head, Body, Likes, Dislikes), saying it was recovered between the two snapshots; the age is
    "(unknown)", never guessed.  A rename that more than one villager could be, or that a "Name changed" record
    already follows (src/vv_last_names.py logged_renames: a chain of records from the old name and looks), is
    never added.

NEVER: a save is only read; a log is appended to through Repair Saves & Logs' own writer (copied first, the slot's
own log, never the shared one an older build wrote); running it again adds nothing (the records it added are the
ones it looks for); a record already written always stands.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import vv_save_layout as layout

RENAME_ID = "logged_renames"
RENAME_LABEL = "Name changed records for villagers renamed between two saves with none written"
RENAME_CHECKED = ("the villagers each Village History snapshot holds against the next one (the same sex, head, body, "
                  "likes, dislikes and parents under a new name, one villager only) and the Name changed records "
                  "already in the Births and Conceptions log")
RENAME_ADDED = "Name changed record added"
RANK = 1100                             # after the other kinds' records appended at the same place


# ---------------------------------------------------------------------------------------------------
# Who is who from one Village History snapshot to the next
# ---------------------------------------------------------------------------------------------------

def _parents(s) -> tuple:
    """The parents a snapshot entry names (its "Parents:" block), or (None, None)."""
    return (s.block.value("Father", "    "), s.block.value("Mother", "    "))


@dataclass
class Pair:
    """One villager in two consecutive snapshots."""
    before: object                      # vv_missing_deaths.Seen
    after: object
    renamed: bool


def _same_name_pairs(before: list, after: list, aged: int | None) -> tuple[list[Pair], list, list]:
    """The villagers of `before` found in `after` under the same name (the whole identity at any age, then new looks,
    a sex change or new likes, aged on as the village did), as vv_missing_deaths.departures matches them; and those of
    each side left over."""
    pairs: list[Pair] = []
    left = sorted(before, key=lambda s: -s.age)
    free = list(after)
    for level in (0, 1, 3, 4):              # level 2 (a new name) is _renames' own, unique, match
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
            pairs.append(Pair(s, t, False))
        left = still
    return pairs, left, free


def _renames(before: list, after: list, aged: int | None, left: list, free: list) -> list[Pair]:
    """The villagers of `left` (in `before`, not in `after` under their name) who are in `free` (in `after`, not in
    `before` under theirs) under a new name: the same sex, head, body, likes, dislikes and parents, aged on by no
    more than the village did -- exactly one each way (ambiguous is never a rename)."""
    def fits(s, t) -> bool:
        return (t.name != s.name and s.key(2) == t.key(2) and _parents(s) == _parents(t) and t.age >= s.age
                and (aged is None or t.age <= s.age + aged))
    out = []
    for s in left:
        found = [t for t in free if fits(s, t)]
        if len(found) != 1:
            continue
        t = found[0]
        if sum(1 for o in left if fits(o, t)) != 1:
            continue
        out.append(Pair(s, t, True))
    return out


def pairs(folder: Path, game: int, slot: int, snaps: list | None = None) -> list[list[Pair]]:
    """For each two consecutive Village History snapshots of the slot's village, every villager found in both (the
    renamed ones marked).  Two snapshots that share nobody are not the same village: no pairs."""
    import vv_missing_deaths as md
    snaps = md.snapshots(folder, game, slot) if snaps is None else snaps
    out: list[list[Pair]] = []
    for i in range(len(snaps) - 1):
        before, after = snaps[i], snaps[i + 1]
        aged = md._aged(before, after)
        same, left, free = _same_name_pairs(before, after, aged)
        if not same:
            out.append([])
            continue
        out.append(same + _renames(before, after, aged, left, free))
    return out


# ---------------------------------------------------------------------------------------------------
# Name changed
# ---------------------------------------------------------------------------------------------------

def rename_record(p: Pair) -> str:
    import vv_missing_deaths as md
    s, t = p.before, p.after
    return "\n".join(["Name changed", f"  Name: {t.name}", *md._titles(t), f"  Old name: {s.name}",
                      "  Age: (unknown)", *md._looks(t),
                      f"  Note: Recorded afterwards ({s.name} in the Village History snapshot of {s.date}, aged "
                      f"{s.age}; {t.name} in the next one, of {t.date}, aged {t.age}: the same sex, head, body, "
                      "likes, dislikes and parents)",
                      "  Details: name, old name, head, body, likes, dislikes exact (the two snapshots); when the "
                      "name changed unknown (between the two saves), so the age is unknown"])


def find_renames(folder: Path, game: int, slot: int) -> list[Pair]:
    """Every rename the Village History proves that no "Name changed" record follows yet (reads only)."""
    import vv_last_names as ln
    logged = ln.logged_renames(Path(folder), game, slot)
    out = []
    seen: set[tuple] = set()
    for snap_pairs in pairs(folder, game, slot):
        for p in snap_pairs:
            if not p.renamed:
                continue
            key = (p.before.name, p.before.head, p.before.body)
            if key in logged or (key, p.after.name) in seen:
                continue
            seen.add((key, p.after.name))
            out.append(p)
    return out


def plan_renames(folder: Path, game: int, slot: int):
    """The Repair Saves & Logs checklist row: each rename appended to the slot's own Births and Conceptions log."""
    import vv_log_additions as additions
    kind = additions.Kind(RENAME_ID, RENAME_LABEL)
    try:
        found = find_renames(folder, game, slot)
    except (OSError, ValueError, KeyError, IndexError) as exc:
        kind.notes.append(f"the Village History could not be read for renames with no record ({exc})")
        return kind
    if not found:
        return kind
    folder = Path(folder)
    villages = additions.current_villages(folder, game, slot)
    header = found[0].after.block.village
    if header is None:
        return kind
    target = layout.append_target(folder, "Births and Conceptions",
                                  f"Virtual Villagers {game} Births and Conceptions Log", slot, "Conception ")
    anchor, lead = additions._append_point(target, slot, game, villages, header)
    for n, p in enumerate(found):
        kind.inserts.append(additions.Insert(target, anchor, RANK + n, line=lead + rename_record(p) + "\n"))
    if lead:
        kind.context["leads"] = {target: lead}
    return kind
