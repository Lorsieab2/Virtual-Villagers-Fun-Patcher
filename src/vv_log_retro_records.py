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

  * AN ESTEEMED ELDER'S TITLE (all five games; VVFP Cause of Death writes "Title earned" at the save since
    v1.35.103, native/vvfp_cause_of_death/cod_titles.inc).  A villager the Village History shows without the
    "Special villager: Esteemed Elder" line in one snapshot and with it in the next earned it between those saves:
    a "Title earned" record is added, the age "(unknown)".  Once a villager: one who has had it before (a snapshot
    with the line, the first one included -- when that was earned is not known) never gets one; nor one a "Title
    earned" record already names; nor one two villagers of a snapshot could be.

  * A GRAVE REVIVE TOOK AWAY ("Revive Buried/Disappeared Villagers"; the companion writes "Grave removed" since
    v1.35.103, native/vvfp_story_upgrades/story_revive.inc).  A villager's "Arrived" record that says "How: Returned
    from the dead" proves their grave went: the one "Death" record of that name (and sex, head and body where both
    say) is it, and a "Grave removed" record naming it is added to the Deaths log.  Never when the name has more than
    one such Arrived record or Death record, any Disappeared record (Revive brings those back too, with no grave), or
    a "Grave removed" record already.
  * A HEATHEN COUPLE'S END (New Believers, Heathen Tribe Expansion and Evolution; the companion writes "Couple
    ended" since v1.35.103, native/vvfp_heathen_aging/vvfp_heathen_aging.c log_couple_ended).  A "Couple formed"
    record and, for one of its two Heathens, their one Death, conversion ("Converted from the Heathens") or
    Disappeared record at an age no younger than at the pairing prove the couple ended: a "Couple ended" record on
    the partner left is added, the age "(unknown)".  Never when either is in another Couple formed record, both
    partners have such a record, the name has more than one, or a "Couple ended" record already names them.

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
TITLE_ID = "logged_titles"
TITLE_LABEL = "Title earned records for Esteemed Elders who earned the title with none written"
TITLE_CHECKED = ("the \"Special villager: Esteemed Elder\" line of each villager in each Village History snapshot "
                 "against the one before, and the Title earned records already in the Births and Conceptions log")
TITLE_ADDED = "Title earned record added"
GRAVE_ID = "logged_graves_removed"
GRAVE_LABEL = "Grave removed records for villagers Revive brought back with none written"
GRAVE_CHECKED = ("each Arrived record that says \"How: Returned from the dead\" against the Death, Disappeared and "
                 "Grave removed records of that name")
GRAVE_ADDED = "Grave removed record added"
COUPLE_ID = "logged_couples_ended"
COUPLE_LABEL = "Couple ended records for Heathen couples that ended with none written"
COUPLE_CHECKED = ("each Couple formed record against the Death, Arrived (converted), Disappeared and Couple ended "
                  "records of its two Heathens")
COUPLE_ADDED = "Couple ended record added"
RANK = 1100                             # after the other kinds' records appended at the same place
ESTEEMED = "Esteemed Elder"
RETURNED = "Returned from the dead"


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


# ---------------------------------------------------------------------------------------------------
# Title earned
# ---------------------------------------------------------------------------------------------------

# Who gives the title, as the companion's record says it (cod_titles.inc): the stock game in The Secret City and
# New Believers, "Esteemed Elders in Every Game" in A New Home and The Tree of Life, either in The Lost Children
# (the game's own elder flag -- the elder pass 0x44D4C0: three skills at 88 or more, an Elder Totem made -- or the row's
# rule) -- which one is not in the Village History.
TITLE_BY = {1: "Esteemed Elders in Every Game (three skills mastered)",
            2: ("the game (three skills at 88 or more; an Elder Totem made) or Esteemed Elders in Every Game "
                "(three skills mastered)"),
            3: "the game (three skills mastered)",
            4: "Esteemed Elders in Every Game (three skills mastered)",
            5: "the game (three skills mastered)"}


def _village_blocks(folder: Path, game: int, slot: int, headings) -> list:
    """Every block of the slot's village in every log whose heading `headings` accepts."""
    import vv_log_additions as additions
    import vv_log_tools as tools
    villages = additions.current_villages(folder, game, slot)
    out = []
    for path in tools.load_checker().log_files(Path(folder)):
        for b in additions.blocks(path):
            if b.of(slot, game, villages) and headings(b.heading):
                out.append(b)
    return out


def _esteemed(s) -> bool:
    return s.block.value("Special villager") == ESTEEMED


def find_titles(folder: Path, game: int, slot: int) -> list[Pair]:
    """Every villager the Village History shows earning the Esteemed Elder title that no "Title earned" record names
    (reads only): the pair of snapshots it was earned between."""
    import vv_missing_deaths as md
    folder = Path(folder)
    snaps = md.snapshots(folder, game, slot)
    logged = {b.identity for b in _village_blocks(folder, game, slot, lambda h: h == "Title earned")}
    had: set[tuple] = set()             # (name, sex, head, body) of everyone who has had the title
    if snaps:
        had |= {s.key(0)[:4] for s in snaps[0] if _esteemed(s)}
    out = []
    for i, snap_pairs in enumerate(pairs(folder, game, slot, snaps)):
        before, after = snaps[i], snaps[i + 1]
        once_before = {k for k in (s.key(0) for s in before) if sum(1 for o in before if o.key(0) == k) == 1}
        once_after = {k for k in (s.key(0) for s in after) if sum(1 for o in after if o.key(0) == k) == 1}
        paired = set()
        for p in snap_pairs:
            s, t = p.before, p.after
            paired.add(id(t))
            known = s.key(0)[:4] in had or _esteemed(s)
            if known:
                had.add(t.key(0)[:4])
                continue
            if not _esteemed(t):
                continue
            had.add(t.key(0)[:4])
            if (s.key(0) not in once_before or t.key(0) not in once_after
                    or (t.name, t.head, t.body) in logged):
                continue                # two could be them, or already written: never a guess, never twice
            out.append(p)
        # Someone new in this snapshot already an Esteemed Elder (an arrival): when they earned it is not known.
        had |= {t.key(0)[:4] for t in after if id(t) not in paired and _esteemed(t)}
    return out


def title_record(p: Pair, game: int) -> str:
    import vv_missing_deaths as md
    s, t = p.before, p.after
    return "\n".join(["Title earned", f"  Name: {t.name}", *md._titles(t), "  Age: (unknown)",
                      f"  Sex: {t.sex or '(unknown)'}", f"  Title: (none) -> {ESTEEMED}",
                      f"  Changed by: {TITLE_BY.get(game, TITLE_BY[3])}", *md._looks(t),
                      f"  Note: Recorded afterwards ({s.name} not an {ESTEEMED} in the Village History snapshot of "
                      f"{s.date}, aged {s.age}; one in the next one, of {t.date}, aged {t.age})",
                      "  Details: the title exact (the two snapshots); when it was earned unknown (between the two "
                      "saves), so the age is unknown"])


def plan_titles(folder: Path, game: int, slot: int):
    """The Repair Saves & Logs checklist row: each title earned appended to the slot's own Births and Conceptions
    log."""
    import vv_log_additions as additions
    kind = additions.Kind(TITLE_ID, TITLE_LABEL)
    try:
        found = find_titles(folder, game, slot)
    except (OSError, ValueError, KeyError, IndexError) as exc:
        kind.notes.append(f"the Village History could not be read for Esteemed Elders with no record ({exc})")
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
    for n, p in enumerate(found):
        kind.inserts.append(additions.Insert(target, anchor, RANK + 200 + n, line=lead + title_record(p, game) + "\n"))
    if lead:
        kind.context["leads"] = {target: lead}
    return kind


# ---------------------------------------------------------------------------------------------------
# Grave removed
# ---------------------------------------------------------------------------------------------------

@dataclass
class Revived:
    arrived: object                     # the "Arrived" block (How: Returned from the dead)
    death: object                       # the one "Death" block of that villager


def _same(a, b) -> bool:
    """`b` (a Death record) can be the villager of `a` (an Arrived record): the name, and the sex, head and body
    where both say."""
    if a.value("Name") != b.value("Name"):
        return False
    for label in ("Sex", "Head", "Body"):
        x, y = a.value(label), b.value(label)
        if x is not None and y is not None and x != y and "(unknown)" not in (x, y):
            return False
    return True


def find_graves_removed(folder: Path, game: int, slot: int) -> list[Revived]:
    """Every villager an Arrived record says came back from the dead whose grave no "Grave removed" record names
    (reads only)."""
    import re
    import vv_log_additions as additions
    folder = Path(folder)
    found = _village_blocks(folder, game, slot, lambda h: bool(re.fullmatch(r"Arrived \d+|Death \d+|Grave removed", h)
                                                                    or additions.DISAPPEARED_HEADING.match(h)))
    arrived = [b for b in found if b.heading.startswith("Arrived ") and b.value("How") == RETURNED]
    deaths = [b for b in found if b.heading.startswith("Death ")]
    gone = [b for b in found if additions.DISAPPEARED_HEADING.match(b.heading)]
    removed = {b.value("Name") for b in found if b.heading == "Grave removed"}
    out = []
    for a in arrived:
        name = a.value("Name")
        if not name or name in removed:
            continue
        if sum(1 for o in arrived if o.value("Name") == name) != 1:
            continue                    # brought back twice, or two of that name: which grave is whose is not known
        if any(b.value("Name") == name for b in gone):
            continue                    # Revive brings the disappeared back too (no grave)
        graves = [b for b in deaths if _same(a, b)]
        if len(graves) != 1 or sum(1 for b in deaths if b.value("Name") == name) != 1:
            continue
        out.append(Revived(a, graves[0]))
    return out


def grave_record(r: Revived) -> str:
    a, d = r.arrived, r.death
    grave = f"{d.heading}, age at death {d.value('Age at death') or '(unknown)'}"
    lines = ["Grave removed", f"  Name: {d.value('Name')}"]
    lines += [f"  {label}: {d.value(label)}" for label in ("Custom title", "Special villager", "Mask", "Faction")
              if d.value(label)]
    lines += ["  Age: (unknown)", f"  Sex: {d.value('Sex') or '(unknown)'}", f"  Grave: {grave} -> removed",
              "  Changed by: Revive Buried/Disappeared Villagers"]
    lines += [f"  {label}: {d.value(label)}" for label in ("Head", "Body", "Likes", "Dislikes") if d.value(label)]
    lines += [f"  Note: Recorded afterwards ({a.heading} says {d.value('Name')} returned from the dead; {d.heading} "
              "is their one Death record, so Revive took that grave away)",
              "  Details: whose grave exact (the two records); when unknown (the revival), so the age is unknown"]
    return "\n".join(lines)


def plan_graves_removed(folder: Path, game: int, slot: int):
    """The Repair Saves & Logs checklist row: each grave Revive took away appended to the slot's own Deaths log."""
    import vv_log_additions as additions
    kind = additions.Kind(GRAVE_ID, GRAVE_LABEL)
    try:
        found = find_graves_removed(folder, game, slot)
    except (OSError, ValueError, KeyError, IndexError) as exc:
        kind.notes.append(f"the logs could not be read for revived villagers' graves with no record ({exc})")
        return kind
    if not found:
        return kind
    folder = Path(folder)
    header = found[0].death.village
    if header is None:
        return kind
    villages = additions.current_villages(folder, game, slot)
    target = layout.append_target(folder, layout.DEATHS_LOGS, f"Virtual Villagers {game} Deaths Log", slot, "Death ")
    anchor, lead = additions._append_point(target, slot, game, villages, header)
    for n, r in enumerate(found):
        kind.inserts.append(additions.Insert(target, anchor, RANK + 400 + n, line=lead + grave_record(r) + "\n"))
    if lead:
        kind.context["leads"] = {target: lead}
    return kind

# ---------------------------------------------------------------------------------------------------
# Couple ended (New Believers)
# ---------------------------------------------------------------------------------------------------

@dataclass
class Ended:
    formed: object                      # the "Couple formed" block
    left: dict                          # the partner left: Name, Age, Sex, Head, Body (from the Couple formed block)
    gone: str                           # the partner whose record shows the couple's end
    why: str                            # "died", "became a believer", "is no longer in the village"
    proof: object                       # that record (Death, Arrived "Converted from the ...", Disappeared)


def _partners(b) -> list[dict]:
    """The two partners of a "Couple formed" block: "  First: <name>" / "  Second: <name>", each with its own
    "    Age:", "    Sex:", "    Head:", "    Body:" lines."""
    out: list[dict] = []
    for line in b.lines[1:]:
        if line.startswith("  First:") or line.startswith("  Second:"):
            out.append({"Name": line.split(":", 1)[1].strip()})
        elif line.startswith("    ") and out and ":" in line:
            label, value = line.strip().split(":", 1)
            out[-1].setdefault(label.strip(), value.strip())
    return out


def _int(value) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _fits(partner: dict, b) -> bool:
    """`b` can be the partner's record: the name, and the sex, head and body where both say."""
    if b.value("Name") != partner.get("Name"):
        return False
    for label in ("Sex", "Head", "Body"):
        x, y = partner.get(label), b.value(label)
        if x is not None and y is not None and x != y and "(unknown)" not in (x, y):
            return False
    return True


def find_couples_ended(folder: Path, game: int, slot: int) -> list[Ended]:
    """Every New Believers Heathen couple whose end the logs prove that no "Couple ended" record names (reads only):
    a "Couple formed" record, and for ONE of its partners exactly one later record -- a Heathen's Death, an Arrived
    "Converted from the Heathens" (or "... Isolans") or a Heathen's Disappeared -- at an age no younger than at the
    pairing.  Never when either name is in more than one Couple formed record (who paired again with whom is not
    known), when both partners have such a record (which ended it first is not known), when the name has more than
    one such record, or when a "Couple ended" record already names that partner."""
    import re
    import vv_log_additions as additions
    if game != 5:
        return []
    folder = Path(folder)
    found = _village_blocks(folder, game, slot, lambda h: bool(
        re.fullmatch(r"Couple formed|Couple ended|Death \d+|Arrived \d+", h) or additions.DISAPPEARED_HEADING.match(h)))
    formed = [b for b in found if b.heading == "Couple formed"]
    ended = {(b.value("Partner") or "").split(" -> ", 1)[0].strip() for b in found if b.heading == "Couple ended"}
    names = [p.get("Name") for b in formed for p in _partners(b)]

    def endings(partner: dict) -> list:
        out = []
        for b in found:
            if b.heading.startswith("Death ") and additions.is_heathen_faction(b.value("Faction")):
                out.append((b, "died", _int(b.value("Age at death"))))
            elif b.heading.startswith("Arrived ") and b.value("How") in additions.CONVERTED_HOWS:
                out.append((b, "became a believer", _int(b.value("Age at arrival"))))
            elif (additions.DISAPPEARED_HEADING.match(b.heading)
                  and additions.is_heathen_faction(b.value("Faction"))):
                out.append((b, "is no longer in the village", _int(b.value("Age at disappearance")
                                                                    or b.value("Age"))))
        return [e for e in out if e[0].value("Name") == partner.get("Name")]

    result = []
    for b in formed:
        two = _partners(b)
        if len(two) != 2 or any(not p.get("Name") or names.count(p["Name"]) != 1 for p in two):
            continue
        ends = [endings(p) for p in two]
        sides = [k for k in (0, 1) if ends[k]]
        if len(sides) != 1:
            continue                    # neither ended, or both did (which first is not known)
        k = sides[0]
        gone, left = two[k], two[1 - k]
        if len(ends[k]) != 1 or gone["Name"] in ended:
            continue
        proof, why, age = ends[k][0]
        paired = _int(gone.get("Age"))
        if not _fits(gone, proof) or age is None or paired is None or age < paired:
            continue                    # a namesake's record, or one from before they paired
        result.append(Ended(b, left, gone["Name"], why, proof))
    return result


def couple_record(e: Ended) -> str:
    left = e.left
    lines = ["Couple ended", f"  Name: {left['Name']}", "  Faction: Heathen", "  Age: (unknown)",
             f"  Sex: {left.get('Sex') or '(unknown)'}", f"  Partner: {e.gone} -> none ({e.gone} {e.why})",
             "  Changed by: Heathen Tribe Expansion and Evolution"]
    lines += [f"  {label}: {left[label]}" for label in ("Head", "Body") if left.get(label)]
    lines += [f"  Note: Recorded afterwards (the Couple formed record pairs {left['Name']} with {e.gone}; "
              f"{e.proof.heading} says {e.gone} {e.why}, so the couple ended then)",
              "  Details: who and why exact (the two records); when unknown, so the age is unknown"]
    return "\n".join(lines)


def plan_couples_ended(folder: Path, game: int, slot: int):
    """The Repair Saves & Logs checklist row: each Heathen couple's end appended to the slot's own Births and
    Conceptions log (where "Couple formed" and the companion's "Couple ended" go)."""
    import vv_log_additions as additions
    kind = additions.Kind(COUPLE_ID, COUPLE_LABEL)
    try:
        found = find_couples_ended(folder, game, slot)
    except (OSError, ValueError, KeyError, IndexError) as exc:
        kind.notes.append(f"the logs could not be read for Heathen couples that ended with no record ({exc})")
        return kind
    if not found:
        return kind
    folder = Path(folder)
    header = found[0].formed.village
    if header is None:
        return kind
    villages = additions.current_villages(folder, game, slot)
    target = layout.append_target(folder, "Births and Conceptions",
                                  f"Virtual Villagers {game} Births and Conceptions Log", slot, "Conception ")
    anchor, lead = additions._append_point(target, slot, game, villages, header)
    for n, e in enumerate(found):
        kind.inserts.append(additions.Insert(target, anchor, RANK + 600 + n, line=lead + couple_record(e) + "\n"))
    if lead:
        kind.context["leads"] = {target: lead}
    return kind