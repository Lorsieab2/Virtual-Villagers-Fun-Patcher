"""Repair Saves & Logs: what older log records lack, and adding it (all five games).

The owner (2026-10-06): Check Saves & Logs and Repair Saves & Logs ask the player whether to
add, retroactively, what records written by an older patcher lack -- the Sex
line, the Special villager title, the Custom title, the Mask, Twin / Triplet
(and, since, New Believers' Faction line) -- and "CHECK ALL SAVES, DAT FILES AND EXES. IF EVER UNSURE, ASK THE PLAYER".

So every kind is planned from what the save, the patcher's own files and the
logs themselves settle, and whatever they cannot settle becomes a Question the
player answers in the Repair Saves & Logs window; an unanswered question ("Don't
know") adds nothing.  Planning only reads.  Applying backs every log up
beside itself first (never replacing a backup), rewrites it through a
temporary file and lists what it added in the Repairs log.

Where the current truth comes from: the slot's Village Population page, which
the game rewrites at every save with each living villager's Custom title,
Special villager title and Mask (a page an older patcher wrote has no Mask
lines: then no mask is known until the village has been saved once with this
build), the save, and each record's own lines (its skills, its grave).  Older
History snapshots are dated, so a title or mask a villager has now is asked
about from a date: the player picks the first snapshot it belongs in.
"""
from __future__ import annotations

import os
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

import vv_log_tools as tools
import vv_save_layout as layout
from vv_game_text import GAME_TEXT  # the games' bytes: Windows-1252, every byte kept
from vv_not_kept import is_not_kept

DONT_KNOW = "Don't know (add nothing)"

# What each kind checked, for its Repairs log record (src/vv_log_tools.py note_word_repair).
CHECKED = {
    "sex": "the villagers in older records with no Sex line, against the save, the logs, the game's own "
           "name lists and the player's answers",
    "special": "the older records with no Special villager line, against each record's skills and grave, "
               "the Village Population page and the player's answers",
    "custom": "the older Village History snapshots of villagers with a Custom title, from the date the "
              "player chose",
    "mask": "the older Village History snapshots of villagers who wear a mask, from the date the player chose",
    "born_as": "the older Birth records, against the mother's Conception record and the player's answers",
    "golden": "the Golden Child's Arrived records, against the pregnancies with no Birth and the player's answers",
    "appearance": "the villagers whose look changed with no Appearance changed record, against the save, the "
                  "logs and the player's answers",
    "faction": "New Believers' older Village History and Village Population records with no Faction line, "
               "against each record's own title, the latest Village Population page, the conversions and "
               "departures to the Heathens the logs record, and the player's answers",
    "birth_numbers": "the Birth records an older patcher wrote without a number, in the order they appear in "
                     "every Births and Conceptions log file, after any numbered ones before them",
    "lost": "the Conceptions with no Birth whose mother has a Death or Disappeared record, against her age, "
            "the village now and the player's answers",
    "left_tribe": "New Believers' Heathens on the latest Village Population page against their Birth, Arrived, "
                  "conversion and \"Left the tribe\" records, and the player's answers",
    "contradictions": "the records that contradict each other (one villager born and arrived, or arrived twice; "
                      "a Death or Repair number used twice), against the save, the logs and the player's answers",
    "reconcile": "the read-only reconciliation's contradictions between the save, its older generations, the "
                 "logs and the patcher's files, and the player's answers",
    "born_arrived": "the backfilled \"How: unknown\" Arrived records of villagers the log already records "
                    "(a Birth record, or an Arrived record that says how they came), and the player's answers",
    "answered": "the player's answers to Repair Saves & Logs' questions, kept so they are not asked again "
                "(Answered questions: changed or cleared there)",
    "false_unaccounted": "the Unaccounted records the logs and the save contradict by who the villager is (the "
                         "same villager Left and Arrived in one check, still in the village in the Village History, "
                         "already there before, or a Death, Disappeared, Birth or Arrived record), and the "
                         "player's answers",
    "looks_numbers": "the villagers numbered only because their own looks or title changed (no other villager of "
                     "the name, living, dead, gone or in any record), and the player's answers",
    "misfiled": "the records written before a village was saved, against every save slot's village (its save, "
                "the save's older generations, its Village History and Village Population), and the "
                "player's answers",
    "apprentice": "the Death and Epitaph changed records' Grave (Job) lines against what the game's exe draws: "
                  "\"Apprentice <job>\" on a child's grave, and the skill preference a villager had checked when "
                  "they died (Checked Skill Preferences are listed as Jobs on Graves), where the save still holds it; A New Home's Golden Child: \"Golden Child\", and the child "
                  "epitaph his grave holds where his record has none",
    "esteemed": "the records with skills and no Special villager line, and each grave against its villager's record still in the save, for three or more skills at the game's Master level (Esteemed Elders in Every Game)",
    # src/vv_parents_follow_sex.py CHECKED, word for word (the owner, 2026-11-27).
    "parents_sex": "the parents of every child in the save and the Birth, History, Population and Unaccounted "
                   "records, against the sex the save and the logs record for each parent, and the player's answers",
    # src/vv_missing_deaths.py CHECKED, word for word (the owner, 2026-12-06).
    "missing_deaths": "the villagers each Village History snapshot holds against the next ones (under their name and "
                      "looks, renamed or with new looks), the Death and Disappeared records, the save's graves and "
                      "the Shrine to the Ancestors",
    # src/vv_skill_changes.py CHECKED, word for word (the owner, 2026-12-06).
    "skill_changes": "each villager's skills in every Village History snapshot against the next one (under their "
                     "name and looks, renamed or with new looks), and the Daily changes and Changes between saves "
                     "records already written",
    # src/vv_origins_changes_backfill.py CHECKED, word for word (the owner, 2026-12-06).
    "origins_changes": ("each villager's age, skills, likes and dislikes in every Village History snapshot against the "
                        "next one (the only one of their name and looks in both), and the Age changed, Skills changed "
                        "and Likes and dislikes changed records already written"),
    # src/vv_log_retro_records.py RENAME_CHECKED, word for word (the owner, 2026-12-06).
    "logged_renames": "the villagers each Village History snapshot holds against the next one (the same sex, head, "
                      "body, likes, dislikes and parents under a new name, one villager only) and the Name changed "
                      "records already in the Births and Conceptions log",
    # src/vv_log_retro_records.py TITLE_CHECKED, GRAVE_CHECKED and COUPLE_CHECKED, word for word.
    "logged_titles": "the \"Special villager: Esteemed Elder\" line of each villager in each Village History snapshot "
                     "against the one before, and the Title earned records already in the Births and Conceptions log",
    "logged_graves_removed": "each Arrived record that says \"How: Returned from the dead\" against the Death, "
                             "Disappeared and Grave removed records of that name",
    "logged_couples_ended": ("each Couple formed record against the Death, Arrived (converted), Disappeared and "
                             "Couple ended records of its two Heathens"),
}
ADDED = {"sex": "Sex added", "special": "Special villager added", "custom": "Custom title added",
         "mask": "Mask added", "born_as": "Born as added", "golden": "Golden Child's Birth added",
         "appearance": "Appearance changed record added",
         "faction": "Faction added", "birth_numbers": "Birth number added",
         "lost": "Lost before birth added",
         "left_tribe": "Left the tribe record added",
         "contradictions": "Contradicting records taken out or renumbered",
         "born_arrived": "Duplicate backfilled Arrived record removed",
         "false_unaccounted": "False Unaccounted record removed",
         "looks_numbers": "Number taken off",
         "misfiled": "Record moved to its own save's log",
         "apprentice": "Grave line rewritten as the game draws it",
         "esteemed": "Esteemed Elder title given",
         "parents_sex": "Parents put by their sex",
         "missing_deaths": "Missing Death or Disappeared record added",
         "skill_changes": "Changes between saves record added",
         "origins_changes": "Origins change record added",
         "logged_renames": "Name changed record added",
         "logged_titles": "Title earned record added",
         "logged_graves_removed": "Grave removed record added",
         "logged_couples_ended": "Couple ended record added",
         "reconcile": "Answered"}
REMOVE_IT = "Remove"
KEEP_IT = "Keep it"
# The owner's question after every contradiction's verdict (src/vv_log_decisions.py): edit the old
# records now, or leave the log exactly as it is and remember the decision for the readers.
RETRO_YES = "Yes"
RETRO_NO = "No"
FROM_NOW = "Only from now on (add nothing)"

# The order the lines take under a villager's name (as the exporters print them).
RANK = {"custom": 1, "special": 2, "mask": 3}


@dataclass
class Question:
    key: str
    text: str
    options: list[str]
    default: str
    # What the question is about, the same wherever its records are written (src/vv_answered_questions.py):
    # its fact (never a line number, a file name or a count) and the villagers ((name, head, body)) it names.
    fact: str = ""
    who: tuple = ()


@dataclass
class Insert:
    path: Path
    after: int                              # the line index the new line follows
    rank: int                               # several lines after one line: their order
    line: str | None = None                 # decided
    question: str | None = None             # ...or the answer decides
    by_answer: dict[str, str] = field(default_factory=dict)
    replace: bool = False                   # `line` replaces line `after` instead of following it


@dataclass
class Remove:
    """A whole record to take out of a log (with the blank line after it), when the player's answer
    to `question` is `when` (or one of them, a tuple)."""
    path: Path
    start: int                              # its heading's line index
    count: int                              # its lines, the blank line after it included
    question: str
    when: str | tuple
    retro: str | None = None                # "Retroactively edit records?": No keeps the record
    decision: dict | None = None            # ...and remembers this (src/vv_log_decisions.py)
    also: list = field(default_factory=list)     # (question, answer): further answers it needs


@dataclass
class Kind:
    id: str
    label: str                              # the checklist's words
    inserts: list[Insert] = field(default_factory=list)
    questions: dict[str, Question] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    context: dict = field(default_factory=dict)  # birth_numbers: the game and slot it numbers again at apply
    removes: list[Remove] = field(default_factory=list)
    # (path, line index, new text[, needs]): a line put right where it is (a repeated "Death <n>"),
    # decided, or only on the answers `needs` names.
    replaces: list[tuple] = field(default_factory=list)
    # The questions the player answered before (src/vv_answered_questions.py hold_back): key -> (the
    # question, the kept answer).  Not asked; their answers are applied as given.
    remembered: dict = field(default_factory=dict)

    @property
    def decided(self) -> int:
        return (sum(1 for i in self.inserts if i.line) + sum(1 for r in self.replaces if len(r) == 3)
                + len(self.context.get("golden_marks") or ()))

    @property
    def asked(self) -> int:
        return len(self.questions)


# ---------------------------------------------------------------------------
# Reading the logs
# ---------------------------------------------------------------------------

PERSON_HEAD = re.compile(r"^(Villager \d+|Death \d+|Disappeared|Arrived \d+|Unaccounted \d+)\s*$")
SNAPSHOT = re.compile(r"^=== .* -- (.*) ===\s*$")
# A Birth record's first line: "Birth <n>" (v1.35.66, numbered like a Conception) or an older "Birth".
BIRTH_HEAD = re.compile(r"^Birth(?: (\d+))?\s*$")


def is_birth(heading: str) -> bool:
    return BIRTH_HEAD.match(heading) is not None
VILLAGE = re.compile(r"^Village: .*\(Save (\d)\)\s*$")
# The game a file's name ("Virtual Villagers 3 Deaths Log 1.txt"), a History snapshot
# ("=== Virtual Villagers 3 -- ...") or a Population page's title names.
GAME_IN_NAME = re.compile(r"^Virtual Villagers (\d) ")
GAME_IN_HEADING = re.compile(r"^(?:=== )?Virtual Villagers (\d)\b")
SPECIAL_TITLES = ("Tribal Chief", "Retired Heathen Chief", "Golden Child", "Esteemed Elder", "Scholar")


@dataclass
class Block:
    path: Path
    start: int                              # line index of the heading
    lines: list[str]
    slot: int | None                        # the "Village: ... (Save n)" it is under
    date: str | None                        # a History snapshot's date
    game: int | None = None                 # the game the file or its snapshot names
    village: str | None = None              # the whole "Village: <name> (Save n)" it is under

    def of(self, slot: int, game: int, villages: set[str] | None = None) -> bool:
        """Under this slot's village of this game (Codex, #553: two games may share a folder, and
        a slot reused after Start Over keeps the erased village's History snapshots): `villages`
        are the headers the slot's current village has had (current_villages)."""
        return (self.slot == slot and (self.game is None or self.game == game)
                and (villages is None or self.village in villages))

    @property
    def heading(self) -> str:
        return self.lines[0].strip()

    def value(self, label: str, indent: str = "  ") -> str | None:
        for line in self.lines:
            if line.startswith(f"{indent}{label}:"):
                return line.split(":", 1)[1].strip()
        return None

    def index_of(self, label: str, indent: str = "  ") -> int | None:
        for k, line in enumerate(self.lines):
            if line.startswith(f"{indent}{label}:"):
                return self.start + k
        return None

    def int_value(self, label: str) -> int | None:
        v = self.value(label)
        try:
            return int(v) if v is not None else None
        except ValueError:
            return None

    @property
    def not_kept(self) -> bool:
        """A Conception or Birth the saved village never held (src/vv_not_kept.py: the game played that
        time twice before the first save): nobody's parent, child or pregnancy to any planner."""
        return is_not_kept(self.lines)

    @property
    def identity(self) -> tuple:
        return (self.value("Name"), self.int_value("Head"), self.int_value("Body"))

    @property
    def person(self) -> tuple | None:
        """Name, Likes and Dislikes: what a Change Appearance leaves alone, so a snapshot written
        before the villager's head or body changed still finds them (Codex, #553)."""
        key = (self.value("Name"), self.value("Likes"), self.value("Dislikes"))
        return key if None not in key else None

    @property
    def skills(self) -> list[int]:
        out = []
        inside = False
        for line in self.lines:
            if line.startswith("  Skills:"):
                inside = True
                continue
            if inside:
                m = re.match(r"^    \S+\s+(-?\d+)\s*$", line)
                if not m:
                    break
                out.append(int(m.group(1)))
        return out


def read_lines(path: Path) -> list[str]:
    """A log's lines; inside vv_long_names.activate (a full-name load_village) each long name's short form
    is whole, so a villager is one person in the save and the logs."""
    import vv_long_names
    text = path.read_bytes().decode(GAME_TEXT).replace("\r\n", "\n")
    return vv_long_names.expand_line(text).split("\n")


def blocks(path: Path, lines: list[str] | None = None) -> list[Block]:
    """Every blank-line separated block, with the village slot and snapshot date above it."""
    lines = read_lines(path) if lines is None else lines
    out: list[Block] = []
    slot = date = village = None
    named = GAME_IN_NAME.search(path.name)
    game = int(named.group(1)) if named else None
    start = None
    for i, line in enumerate(lines + [""]):
        if line.strip() and start is None:
            start = i
        if not line.strip() and start is not None:
            chunk = lines[start:i]
            offset = 0
            # Headings: a History snapshot's "=== ... ===", a "Village: ... (Save n)", and a
            # file's own title line (the Village Population page's "Virtual Villagers N ...").
            while offset < len(chunk) and (SNAPSHOT.match(chunk[offset]) or VILLAGE.match(chunk[offset])
                                           or chunk[offset].startswith("Virtual Villagers ")):
                m = SNAPSHOT.match(chunk[offset])
                if m:
                    date = m.group(1).strip()
                m = GAME_IN_HEADING.match(chunk[offset])
                if m:
                    game = int(m.group(1))
                m = VILLAGE.match(chunk[offset])
                if m:
                    slot = int(m.group(1))
                    village = chunk[offset].rstrip()
                offset += 1
            if offset < len(chunk):
                out.append(Block(path, start + offset, chunk[offset:], slot, date, game, village))
            start = None
    return out


RENAMED = re.compile(r"^Tribe renamed from (.+) to (.+) on \d{4}-\d{2}-\d{2}")


def current_villages(folder: Path, game: int, slot: int) -> set[str] | None:
    """Every "Village: <name> (Save n)" header the slot's current village has had: its name in
    the save, and each name a "Tribe renamed from <old> to <new>" note says it had before (Rename
    Tribe, docs/rename-tribe.md).  A note counts only under this game's and slot's village, under a
    header of a name the chain already has (Codex, #553: another village's rename is not this
    one's).  None when the save cannot be read (then every header of the slot is taken)."""
    import vv_tribe_rename
    checker = tools.load_checker()
    games = {g.number: g for g in vv_tribe_rename.GAMES}
    try:
        data = (Path(folder) / f"{checker.SAVE_STEMS[game]}{slot}.ldw").read_bytes()
        name = vv_tribe_rename.save_name(games[game], data)
    except (OSError, KeyError, ValueError):
        return None
    if not name:
        return None
    names = {name}
    notes = []
    for path in checker.log_files(Path(folder)):
        try:
            found = blocks(path)
        except OSError:
            continue
        for b in found:
            if b.slot != slot or (b.game is not None and b.game != game):
                continue
            notes += [(*m.groups(), b.village) for m in map(RENAMED.match, b.lines) if m]
    grew = True
    while grew:
        grew = False
        for old, new, under in notes:
            known = {vv_tribe_rename.village_header(n, slot) for n in names | {old}}
            if new in names and old not in names and under in known:
                names.add(old)
                grew = True
    return {vv_tribe_rename.village_header(n, slot) for n in names}


def person_blocks(folder: Path, slot: int, game: int) -> list[Block]:
    """Every one-villager record (History / Population snapshot entries, Deaths, Disappeared,
    Arrived, Unaccounted) under this slot's village, in every log."""
    checker = tools.load_checker()
    out = []
    villages = current_villages(folder, game, slot)
    for path in checker.log_files(folder):
        for b in blocks(path):
            if b.of(slot, game, villages) and PERSON_HEAD.match(b.heading):
                out.append(b)
    return out


def family_people(folder: Path, slot: int, game: int) -> list[tuple[Block, str, object]]:
    """Every villager this slot's Birth and Conception records name with their looks: (the record, "Child" /
    "Mother" / "Father", a vv_reconcile.Seen).  Records the saved village never held (vv_not_kept) are left out."""
    import vv_reconcile
    checker = tools.load_checker()
    villages = current_villages(folder, game, slot)
    out = []
    for path in checker.log_files(folder):
        for b in blocks(path):
            if not b.heading.startswith(("Birth", "Conception")) or not b.of(slot, game, villages) or b.not_kept:
                continue
            for label in ("Child", "Mother", "Father"):
                person = vv_reconcile._sub_person(b.lines, label)
                if person is not None and person.head is not None and person.body is not None:
                    out.append((b, label, person))
    return out


class Page(dict):
    """A Village Population page: each living villager's block by (name, head, body).  Two villagers
    may share a name, head and body (fixed pools: heads are inherited, names repeat) -- one key, two
    blocks; `blocks` keeps every block of each key, and `shared` names the keys two or more share,
    whose one dict value can not be told to be either villager's (v1.35.71 v2)."""

    def __init__(self, found: list[Block] | None = None):
        super().__init__()
        self.blocks: dict[tuple, list[Block]] = {}
        for b in found or []:
            self[b.identity] = b
            self.blocks.setdefault(b.identity, []).append(b)

        self.unsure: set[tuple] = set()

    @property
    def shared(self) -> set[tuple]:
        return {key for key, found in self.blocks.items() if len(found) > 1}

    def told_apart(self, labels: tuple[str, ...] = ("Custom title", "Mask", "Special villager", "Faction")) -> "Page":
        """The page without the keys two or more villagers share whose blocks differ in any of `labels`
        (their `unsure`): which one an older record of that key is can not be told, so no line is
        added to it from either one's block -- never one villager's title written into another's
        records.  A key whose villagers agree in all of them stays (either one's block says the same)."""
        out = Page()
        for key, found in self.blocks.items():
            if len(found) > 1 and any(len({b.value(label) for b in found}) > 1 for label in labels):
                out.unsure.add(key)
                continue
            for b in found:
                out[key] = b
                out.blocks.setdefault(key, []).append(b)
        return out


def population_page(folder: Path, slot: int, game: int) -> tuple[Path | None, Page]:
    """The slot's latest Village Population page: each living villager by (name, head, body) (a Page:
    a key two villagers share is in its `shared`).  The slot's own "...Logs\\Save <slot>\\Tribe
    Population" pages, or the shared ones only while it has none (scripts/vvfp_consistency_check.py
    population_files)."""
    checker = tools.load_checker()
    for path in checker.population_files(folder, slot):
        villages = current_villages(folder, game, slot)
        found = [b for b in blocks(path) if b.of(slot, game, villages) and b.heading.startswith("Villager ")]
        if found:
            return path, Page(found)
    return None, Page()


def is_population(path: Path) -> bool:
    return path.parent.name == "Tribe Population"


# ---------------------------------------------------------------------------
# Planning each kind
# ---------------------------------------------------------------------------

def _after_name(b: Block, upto: str) -> int:
    """The line a new line of rank `upto` follows: the last of Name, Custom title, Special
    villager that precedes it."""
    labels = {"custom": ("Name",), "special": ("Name", "Custom title"),
              "mask": ("Name", "Custom title", "Special villager")}[upto]
    at = b.index_of("Name")
    for label in labels:
        k = b.index_of(label)
        if k is not None:
            at = max(at, k)
    return at


def _from_date_question(key: str, who: str, what: str, dates: list[str]) -> Question:
    options = [f"From {d}" for d in dates] + [FROM_NOW]
    return Question(key, f"{who} has {what} now. From which Village History snapshot on should "
                         f"the older records show it?", options, FROM_NOW)


def _dated_inserts(kind: Kind, rank_name: str, label: str, value: str, key: str,
                   snapshots: list[Block], identity: tuple | None = None) -> None:
    """One insert per snapshot, decided by the from-date answer."""
    dates = []
    for b in sorted(snapshots, key=lambda b: b.date or ""):
        if b.date and b.date not in dates:
            dates.append(b.date)
    if not dates:
        return
    who = snapshots[0].value("Name")
    kind.questions[key] = _from_date_question(key, who, f"the {label.lower()} \"{value}\"", dates)
    # The fact: this villager has this title (or mask) now -- whatever records are added since.
    kind.questions[key].fact = f"{label}={value}"
    kind.questions[key].who = (tuple(identity),) if identity else ()
    for b in snapshots:
        answers = {f"From {d}": f"  {label}: {value}" for d in dates if b.date and b.date >= d}
        kind.inserts.append(Insert(b.path, _after_name(b, rank_name), RANK[rank_name],
                                   question=key, by_answer=answers))


def _persons(current: dict) -> dict:
    """Each current villager's (name, likes, dislikes), by identity."""
    return {identity: now.person for identity, now in current.items() if now.person is not None}


def _now_of(b: Block, current: dict, persons: dict) -> tuple | None:
    """The current villager (an identity of `current`) a record is of: by identity, else by
    name, likes and dislikes when exactly one current villager has them.  Likes and dislikes agree
    as vv_log_tools.preferences_agree says: an older snapshot's one word (the first filled slot) is
    the first of the full list a v1.35.68 page prints."""
    if b.identity in current:
        return b.identity
    if b.identity in getattr(current, "unsure", ()):
        return None                         # a name, head and body two villagers share: not told apart
    if b.person is None:
        return None
    name, likes, dislikes = b.person
    found = [identity for identity, (n, l, d) in persons.items()
             if n == name and tools.preferences_agree(likes, l) and tools.preferences_agree(dislikes, d)]
    return found[0] if len(found) == 1 else None


def _note_unsure(kind: Kind, current: dict, what: str) -> None:
    """A note for each name, head and body two villagers on the page share with different titles,
    masks or factions (Page.told_apart): their older records are left as they are."""
    for name, head, body in sorted(getattr(current, "unsure", ()), key=str):
        kind.notes.append(f"Two or more villagers named {name} (head {head}, body {body}) are on the latest "
                          f"Village Population page with different titles, masks or factions, so which one an "
                          f"older record of that name and looks is can not be told; no {what} is added to "
                          "those records.")


def plan_custom_titles(folder: Path, slot: int, people: list[Block], current: dict) -> Kind:
    kind = Kind("custom", "Custom titles in older History snapshots")
    _note_unsure(kind, current, "custom title")
    persons = _persons(current)
    for identity, now in current.items():
        title = now.value("Custom title")
        if not title:
            continue
        older = [b for b in people if _now_of(b, current, persons) == identity and b.date
                 and not is_population(b.path) and b.value("Custom title") is None]
        _dated_inserts(kind, "custom", "Custom title", title, f"custom|{identity}", older, identity)
    return kind


def plan_masks(folder: Path, slot: int, people: list[Block], current: dict, page: Path | None) -> Kind:
    kind = Kind("mask", "Masks in older History snapshots")
    _note_unsure(kind, current, "mask")
    if not any(b.value("Mask") for b in current.values()):
        kind.notes.append("No villager wears a mask on the latest Village Population page. If some do, "
                          "play the village once with this patcher and save, then Repair Saves & Logs can add them.")
        return kind
    persons = _persons(current)
    for identity, now in current.items():
        mask = now.value("Mask")
        if not mask:
            continue
        older = [b for b in people if _now_of(b, current, persons) == identity and b.date
                 and not is_population(b.path) and b.value("Mask") is None]
        _dated_inserts(kind, "mask", "Mask", mask, f"mask|{identity}", older, identity)
    return kind


# What the patcher keeps for a villager outside the save, which the Village History and Village Population rosters
# print since v1.35.97 (native/population_export/population_export.c write_kept_values; the owner, 2026-11-17: "the
# logs need to keep track of sex and gender presentation changes ... and everything"): (kind id, the line's label,
# the checklist's words, its rank among the four).  Each is asked from a date, as a mask is: the latest Village
# Population page says what a villager has now, never since when.
KEPT_LINES = (
    ("sex_at_birth", "Sex at birth", "Sex at birth (a villager whose sex was changed) in older History snapshots", 6),
    ("presentation", "Gender presentation", "Gender presentation in older History snapshots", 7),
    ("head_look", "Head look", "Head looks (Young / Old) in older History snapshots", 8),
    ("story_traits", "Story traits", "Story traits (mute) in older History snapshots", 9),
    # The skin tone (the owner, 2026-12-03: "record skin tone in all logs ... repair logs"): "VVFP Skin Tones.dll"
    # prints it since v1.35.103.  Only for a villager whose tone the logs never record changing (_tone_changed):
    # which older snapshot had which tone can not be told for the others, and a tone is never guessed.
    ("skin_tone", "Skin tone", "Skin tones in older History snapshots (only while the Skin Tones patch was on)", 10),
)
for _id, _label, _words, _rank in KEPT_LINES:
    CHECKED[_id] = (f"the older Village History snapshots of villagers whose \"{_label}\" line the latest Village "
                    "Population page shows, from the date the player chose")
    ADDED[_id] = f"{_label} added"


def _kept_after(b: Block) -> int:
    """The line a kept value's line follows, as the exporters order them: after Sex (and New Believers' Faction),
    else after the Name, Custom title, Special villager and Mask lines."""
    at = b.index_of("Faction")
    if at is None:
        at = b.index_of("Sex")
    return at if at is not None else _after_name(b, "mask")


def _tone_changed(folder: Path, game: int, slot: int) -> set[str]:
    """The names of every villager an "Appearance changed" record of this village gives a new skin tone ("Old skin
    tone" / "New skin tone": Change Appearance, either window), in any Births and Conceptions log -- older layouts
    too.  By name alone, so a namesake is left out with them: never a guessed tone."""
    checker = tools.load_checker()
    villages = current_villages(folder, game, slot)
    current = births_files(folder, game)
    older = [path for path in checker.log_files(folder) if "Births and Conceptions" in path.name
             and path not in current and f"Virtual Villagers {game} " in path.name]
    out = set()
    for path in older + current:
        for b in blocks(path):
            if (b.heading == "Appearance changed" and b.of(slot, game, villages) and b.value("Name")
                    and (b.value("Old skin tone") is not None or b.value("New skin tone") is not None)):
                out.add(b.value("Name"))
    return out


def plan_kept(folder: Path, slot: int, people: list[Block], current: dict, kind_id: str,
              game: int | None = None) -> Kind:
    label, words, rank = next((lb, w, r) for k, lb, w, r in KEPT_LINES if k == kind_id)
    kind = Kind(kind_id, words)
    persons = _persons(current)
    blocks_of = getattr(current, "blocks", {})
    changed = _tone_changed(folder, game, slot) if kind_id == "skin_tone" and game is not None else set()
    for identity, now in current.items():
        value = now.value(label)
        if value and identity[0] in changed:
            kind.notes.append(f"{identity[0]}'s skin tone was changed in Change Appearance, so which tone each older "
                              "Village History snapshot showed can not be told; nothing is added to their records.")
            continue
        if len({b.value(label) for b in blocks_of.get(identity, [now])}) > 1:
            kind.notes.append(f"Two or more villagers named {identity[0]} (head {identity[1]}, body {identity[2]}) "
                              f"are on the latest Village Population page with a different \"{label}\" line, so "
                              "which one an older record of that name and looks is can not be told; nothing is "
                              "added to those records.")
            continue
        if not value:
            continue
        older = [b for b in people if _now_of(b, current, persons) == identity and b.date
                 and not is_population(b.path) and b.value(label) is None]
        dates = []
        for b in sorted(older, key=lambda b: b.date or ""):
            if b.date and b.date not in dates:
                dates.append(b.date)
        if not dates:
            continue
        key = f"{kind_id}|{identity}"
        kind.questions[key] = _from_date_question(key, older[0].value("Name"), f"the {label.lower()} \"{value}\"",
                                                  dates)
        kind.questions[key].fact = f"{label}={value}"
        kind.questions[key].who = (tuple(identity),)
        for b in older:
            answers = {f"From {d}": f"  {label}: {value}" for d in dates if b.date and b.date >= d}
            kind.inserts.append(Insert(b.path, _kept_after(b), rank, question=key, by_answer=answers))
    return kind


def _skill_title(game: int, skills: list[int]) -> str | None:
    if game == 4 and len(skills) >= 5 and all(s >= 88 for s in skills[:5]):
        return "Scholar"
    if game in (3, 5) and sum(s >= 88 for s in skills) >= 3:
        return "Esteemed Elder"
    return None


def plan_special(folder: Path, game: int, slot: int, people: list[Block], current: dict) -> Kind:
    """The Special villager line.  Decided: a title the record's own skills give (Scholar, an
    Esteemed Elder in The Secret City and New Believers when the villager holds no other title
    now), a grave that names a title, a Golden Child (A New Home: from birth).  Asked: a title the
    villager holds now that the records cannot date (Tribal Chief, The Lost Children's Esteemed
    Elder, New Believers' Heathen roles and former Heathens)."""
    kind = Kind("special", "Special villager titles in older records")
    _note_unsure(kind, current, "special villager title from the page")
    asked: dict[tuple, list[Block]] = {}
    persons = _persons(current)
    for b in people:
        if is_population(b.path) or b.value("Special villager") is not None or b.value("Name") is None:
            continue
        mine = _now_of(b, current, persons)
        now = current.get(mine) if mine is not None else None
        now_title = now.value("Special villager") if now is not None else None
        title = None
        if b.heading.startswith(("Death", "Disappeared")):
            grave = b.value("Grave")
            title = grave if grave in SPECIAL_TITLES else None
        elif game == 1 and now_title == "Golden Child":
            title = "Golden Child"
        elif now_title is not None and now_title != "Esteemed Elder" and game in (2, 3, 5):
            if b.date:
                asked.setdefault(mine, []).append(b)
            continue
        elif game == 2 and now_title == "Esteemed Elder":
            if b.date:
                asked.setdefault(mine, []).append(b)
            continue
        else:
            title = _skill_title(game, b.skills)
        if title:
            kind.inserts.append(Insert(b.path, _after_name(b, "special"), RANK["special"],
                                       line=f"  Special villager: {title}"))
    for identity, older in asked.items():
        title = current[identity].value("Special villager")
        _dated_inserts(kind, "special", "Special villager", title, f"special|{identity}", older, identity)
    return kind


def plan_sex(folder: Path, game: int, slot: int | None = None) -> Kind:
    """The Sex line: decided by the save, the logs or the game's name lists
    (scripts/vvfp_consistency_check.py missing_sex); a villager nothing records is asked.  Only this game's and
    this slot's records."""
    checker = tools.load_checker()
    kind = Kind("sex", "Sex in older records")
    for path, adds in checker.missing_sex(folder, game, slot):
        lines = read_lines(path)
        for after, line, _source in adds:
            if line:
                kind.inserts.append(Insert(path, after, 0, line=line))
                continue
            indent = "    " if lines[after].startswith("    ") or re.match(r"^  (Child|Mother|Father):", lines[after]) \
                else "  "
            name, head, body = _who_at(lines, after)
            key = f"sex|{name}|{head}|{body}"
            kind.questions.setdefault(key, Question(
                key, f"Is {name} male or female? (No save, record or name list says.)",
                ["Male", "Female", DONT_KNOW], DONT_KNOW, "Sex", ((name, head, body),)))
            kind.inserts.append(Insert(path, after, 0, question=key,
                                       by_answer={"Male": f"{indent}Sex: Male", "Female": f"{indent}Sex: Female"}))
    return kind


def _who_at(lines: list[str], at: int) -> tuple:
    """(name, head, body) of the villager whose lines `at` is among."""
    name = head = body = None
    start = at
    label = "Name"
    for k in range(at, max(-1, at - 12), -1):
        m = re.match(r"^\s*(Name|Child|Mother|Father|First|Second): (.*)$", lines[k])
        if m:
            label, name, start = m.group(1), m.group(2).strip(), k
            break
    # A record's own "Name:" has its Head and Body beside it; a Child / Mother / Father
    # (and a snapshot's "Parents:" Father / Mother) has them two spaces further in.
    own = re.match(r"^(\s*)", lines[start]).group(1)
    indent = own if label == "Name" else own + "  "
    for line in lines[start + 1:start + 14]:
        if not line.startswith(indent):
            break
        m = re.match(rf"^{indent}(Head|Body): (-?\d+)", line)
        if m and m.group(1) == "Head" and head is None:
            head = int(m.group(2))
        elif m and m.group(1) == "Body" and body is None:
            body = int(m.group(2))
    return name, head, body


def plan_born_as(folder: Path, game: int, slot: int) -> Kind:
    """Birth records' "Born as" line.  A delivery's Birth records are written together, one after
    another, with the mother's own lines; the Conception record before them says how many babies
    the pregnancy held.  When both agree it is decided; otherwise the player is asked."""
    checker = tools.load_checker()
    kind = Kind("born_as", "Twin / Triplet in older Birth records")
    words = {1: "Single birth", 2: "Twin", 3: "Triplet"}
    villages = current_villages(folder, game, slot)
    # Every layout the Birth records have had (native/shared/save_reset.c): an upgrade keeps the
    # older ones where they were until the game is next played (Codex, #553); then each save slot's own.
    paths = checker.births_layout_files(folder, game)
    for path in paths:
        lines = read_lines(path)
        # A record the saved village never held (src/vv_not_kept.py) is no pregnancy and no delivery.
        all_blocks = [b for b in blocks(path, lines) if b.of(slot, game, villages) and not b.not_kept]
        last_babies: dict[tuple, int] = {}
        k = 0
        while k < len(all_blocks):
            b = all_blocks[k]
            if b.heading.startswith("Conception"):
                mother = _sub_identity(b, "Mother")
                babies = _babies_value(b)
                if mother and babies and babies.isdigit():
                    last_babies[mother] = int(babies)
                k += 1
                continue
            if b.heading == LOST_HEADING:
                last_babies.pop(_sub_identity(b, "Mother"), None)    # never born: no Birth is hers
                k += 1
                continue
            if not is_birth(b.heading):
                k += 1
                continue
            mother = birth_carrier(b)           # who carried: the Conception's Mother
            group = [b]
            while k + len(group) < len(all_blocks) and is_birth(all_blocks[k + len(group)].heading) \
                    and birth_carrier(all_blocks[k + len(group)]) == mother \
                    and len(group) < 3:
                group.append(all_blocks[k + len(group)])
            k += len(group)
            todo = [g for g in group if g.value("Born as") is None]
            if not todo:
                continue
            backfilled = any((g.value("Note") or "").startswith("Recorded afterwards") for g in group)
            expected = last_babies.pop(mother, None) if mother else None
            for g in todo:
                anchor = _birth_anchor(g)
                if expected is not None and expected == len(group) and not backfilled:
                    kind.inserts.append(Insert(path, anchor, 0, line=f"  Born as: {words[expected]}"))
                else:
                    key = f"born|{checker.log_label(path)}|{group[0].start}"
                    names = ", ".join(x.value("Child", "  ") or "?" for x in group)
                    import vv_answered_questions as answered
                    kind.questions.setdefault(key, Question(
                        key, f"{mother[0] if mother else 'A mother'}'s baby/babies {names}: how many babies "
                             f"were born together?", ["Single birth", "Twin", "Triplet", DONT_KNOW], DONT_KNOW,
                        # The delivery's own records, wherever they are written and however numbered.
                        "+".join(answered.fingerprint(x.lines) for x in group),
                        tuple(w for w in [mother] + [_sub_identity(x, "Child") for x in group] if w)))
                    kind.inserts.append(Insert(path, anchor, 0, question=key,
                                               by_answer={w: f"  Born as: {w}" for w in words.values()}))
    return kind


def _golden_born(arrived: Block, every: list[Block]) -> bool:
    """Whether A New Home's Golden Child of this Arrived record already has a Birth record: one whose
    child is them -- the Arrived record's name, head and body (only the name where either record
    gives no looks) -- and that was the Golden Child's birth ("Born as: Golden Child", or no "Born
    as" line at all, as the earliest Birth records were written).  A Birth of another child of the
    same first name is not theirs (the identity audit, case 6: a namesake's Birth settled the Golden
    Child, so the pregnancy the puzzle ended was closed as "lost" without asking, and Repair never
    offered the Golden Child's own Birth)."""
    name, head, body = arrived.identity
    if not name:
        return False
    for x in every:
        if not is_birth(x.heading) or x.value("Born as") not in (None, "Golden Child"):
            continue
        child = _sub_identity(x, "Child")
        if child is None or child[0] != name:
            continue
        if None in (head, body, child[1], child[2]):
            if x.value("Born as") == "Golden Child":
                return True                     # no looks to compare: only a Golden Child's Birth
            continue
        if (child[1], child[2]) == (head, body):
            return True
    return False


def plan_golden(folder: Path, game: int, slot: int) -> Kind:
    """A New Home's Golden Child as a Birth.  The puzzle makes the Golden Child from a pregnant
    mother and ends her pregnancy, so it is a birth (the owner, 2026-10-08: "THE GOLDEN CHILD
    SHOULD BE LISTED AS A BIRTH WITH THEIR PARENTS LISTED" -- parents, age, skills, likes and
    dislikes).  An older patcher wrote it as an Arrived record with no parents.  The pregnancy
    it ended is a Conception with no Birth after it; the player picks which (the logs alone
    cannot tell), and the Birth record takes the Arrived record's place: a villager is never both
    born and arrived (the owner, 2026-10-10, on Lulu Chuchip's Arrived and Birth records; the
    Arrived record stays in the copy of the log made before the repair)."""
    kind = Kind("golden", "The Golden Child as a Birth, with its parents")
    kind.context = {"game": game, "slot": slot}     # its Birth's number (_number_births)
    if game != 1:
        return kind
    checker = tools.load_checker()
    villages = current_villages(folder, game, slot)
    paths = checker.births_layout_files(folder, game)
    every: list[Block] = []
    for path in paths:
        # A pregnancy the saved village never held (src/vv_not_kept.py) is never offered as the one the
        # puzzle ended, and a Birth it never held is no Golden Child's.
        every += [b for b in blocks(path) if b.of(slot, game, villages) and not b.not_kept]
    for k, b in enumerate(every):
        if not (b.heading.startswith("Arrived") and b.value("Special villager") == "Golden Child"):
            continue
        name = b.value("Name")
        if not name or _golden_born(b, every):
            continue
        # The pregnancies with no Birth after them, before this record, most recent first.
        open_: list[tuple[tuple, tuple]] = []
        for c in every[:k]:
            if c.heading.startswith("Conception"):
                mother, father = _sub_identity(c, "Mother"), _sub_identity(c, "Father")
                if mother and father:
                    open_ = [o for o in open_ if o[0] != mother] + [(mother, father)]
            elif is_birth(c.heading) or c.heading == LOST_HEADING:
                mother = birth_carrier(c) if is_birth(c.heading) else _sub_identity(c, "Mother")
                open_ = [o for o in open_ if o[0] != mother]
        if not open_:
            kind.notes.append(f"{name}, the Golden Child: no pregnancy in the logs could be theirs; nothing added.")
            continue
        choices = {f"{m[0]} and {f[0]}": (m, f) for m, f in reversed(open_)}
        key = f"golden|{checker.log_label(b.path)}|{b.start}"
        import vv_answered_questions as answered
        kind.questions[key] = Question(
            key, f"{name} is the Golden Child: whose pregnancy did the puzzle end? (mother and father)",
            list(choices) + [DONT_KNOW], DONT_KNOW, answered.fingerprint(b.lines), (b.identity,))
        # The Birth record goes where the Arrived record was: added after its last line, the Arrived
        # lines taken out on the same answer (the blank line after it stays as the separator).
        kind.inserts.append(Insert(b.path, b.start + len(b.lines) - 1, 9, question=key, by_answer={
            words: "\n".join(_golden_birth(b, m, f)) for words, (m, f) in choices.items()}))
        kind.removes.append(Remove(b.path, b.start, len(b.lines), key, tuple(choices)))
    return kind


def _golden_birth(arrived: Block, mother: tuple, father: tuple) -> list[str]:
    """A Birth record, as the exporter writes one, for the Golden Child's Arrived record."""
    lines = ["Birth", f"  Child: {arrived.value('Name')}"]
    for label in ("Sex", "Head", "Body", "Likes", "Dislikes"):
        if arrived.value(label) is not None:
            lines.append(f"    {label}: {arrived.value(label)}")
    inside = False
    for line in arrived.lines:
        if line.startswith("  Skills:"):
            inside = True
            lines.append(line)
            continue
        if inside:
            if not line.startswith("    "):
                break
            lines.append(line)
    for label, (name, head, body) in (("Mother", mother), ("Father", father)):
        lines += [f"  {label}: {name}", f"    Head: {head}", f"    Body: {body}"]
    lines += ["  Born as: Golden Child", "  Age at birth: 100 (5 years old)",
              "  Note: Recorded afterwards (the Golden Child's parents, from the pregnancy the player chose)"]
    return lines


def _babies_value(b: Block) -> str | None:
    """A Conception's babies: "Babies nursing" (the owner, 2026-10-10: the games' own word), or
    "Babies in pregnancy" as older logs say it."""
    value = b.value("Babies nursing")
    return value if value is not None else b.value("Babies in pregnancy")


def _sub_identity(b: Block, label: str) -> tuple | None:
    """(name, head, body) of a Birth / Conception record's Mother or Father section."""
    at = None
    for k, line in enumerate(b.lines):
        if line.startswith(f"  {label}:"):
            at = k
            break
    if at is None:
        return None
    name = b.lines[at].split(":", 1)[1].strip()
    head = body = None
    for line in b.lines[at + 1:]:
        if not line.startswith("    "):
            break
        m = re.match(r"^    (Head|Body): (-?\d+)", line)
        if m:
            if m.group(1) == "Head":
                head = int(m.group(2))
            else:
                body = int(m.group(2))
    return (name, head, body)


# A Birth record whose Father carried the baby (the parents follow their sex, the owner 2026-11-27:
# native/parentage_export CARRIED_BY_FATHER_FORMAT, src/vv_parents_follow_sex.py): the carrier -- whose Conception
# names them as its Mother -- is named here.
CARRIED_BY_FATHER = re.compile(r"^  Note: Carried by (.+), who is male \(named as the Father;")


def birth_carrier(b: Block) -> tuple | None:
    """(name, head, body) of the villager who carried a Birth record's baby: its Father when its note says the
    Father carried it, else its Mother (every game records the carrier as the Mother).

    The note is written only when the Father carried (native/parentage_export parents_follow_sex,
    src/vv_parents_follow_sex.py), so it means the Father whatever name it gives: a rename that left the note's
    name behind (an older patcher's rename, a hand edit) never turns the carrier back into the Mother -- the
    Father's own line, its name and looks, is who carried (Codex, #887)."""
    father = _sub_identity(b, "Father")
    if father is not None and any(CARRIED_BY_FATHER.match(line) for line in b.lines):
        return father
    return _sub_identity(b, "Mother")


def _birth_anchor(b: Block) -> int:
    """The line a Birth record's "Born as" follows: the Father section's last line."""
    at = None
    for k, line in enumerate(b.lines):
        if line.startswith("  Father:"):
            at = k
            continue
        if at is not None and not line.startswith("    "):
            break
        if at is not None:
            at = k
    return b.start + (at if at is not None else len(b.lines) - 1)


# "Lost before birth": a mother's babies, never born because she died or disappeared carrying or
# nursing them ("VVFP Cause of Death.dll", native/vvfp_cause_of_death/cod_lost.inc).
LOST_HEADING = "Lost before birth"
LOST_YES = "Yes: lost with her"
# The child is created 40 age units after the conception, in all five games (cod_lost.inc).
DELIVERY_UNITS = 40


def _lost_line(babies: int) -> str:
    return f"  Nursing: yes, {babies} {'baby' if babies == 1 else 'babies'} (never born: lost with their mother)"


def _lost_record(mother: tuple, father: tuple | None, babies: int, how: str) -> str:
    """A "Lost before birth" record, as the companion writes one, after the Conception it closes."""
    def number(value):
        return "(unknown)" if value is None else str(value)
    name, head, body = mother
    known = father is not None and father[0] and not father[0].startswith("(")
    fname, fhead, fbody = father if known else ("(unknown)", None, None)
    return "\n".join(["", LOST_HEADING, f"  Mother: {name}", f"    Head: {number(head)}", f"    Body: {number(body)}",
                      f"  Father: {fname}", f"    Head: {number(fhead)}", f"    Body: {number(fbody)}",
                      f"  Babies nursing: {babies}",
                      f"  What happened: the mother {how} while nursing; never born",
                      "  Note: Recorded afterwards (her Conception had no Birth, and her "
                      f"{'Death' if how == 'died' else 'Disappeared'} record follows it)"])


def _sub_value(b: Block, label: str, value: str) -> str | None:
    """A Mother / Father section's own line ("    Age at conception: 600")."""
    inside = False
    for line in b.lines:
        if line.startswith(f"  {label}:"):
            inside = True
            continue
        if inside:
            if not line.startswith("    "):
                break
            if line.startswith(f"    {value}:"):
                return line.split(":", 1)[1].strip()
    return None


def _as_int(text: str | None) -> int | None:
    return int(text) if text is not None and text.lstrip("-").isdigit() else None


def plan_lost(folder: Path, game: int, slot: int) -> Kind:
    """Babies lost with their mother (the owner, 2026-10-09: "Nursing mothers who die will only produce
    a grave for the mother (nursing child just disappears)").  Records written before the patcher logged
    it leave her last Conception open for good.  Proved when her last Conception has no Birth (or Lost
    before birth) after it, she is not in the village now, exactly one Death or Disappeared record has her
    name, head and body, and its age is no earlier than the conception and short of the delivery (40 age
    units on): then her record gets its Nursing line and the Births and Conceptions log a "Lost before
    birth" record after the Conception.  When the record's age cannot settle it -- missing, or past the
    delivery (a Birth the log may have missed), two records with her looks, or a Golden Child the puzzle
    may have made of the pregnancy (A New Home) -- the player is asked."""
    import vv_answered_questions as answered
    checker = tools.load_checker()
    kind = Kind("lost", "Babies lost with their mother (never born)")
    villages = current_villages(folder, game, slot)
    # Every layout the Births and Conceptions log has had, the older first (as plan_appearance reads them).
    current = births_files(folder, game)           # the shared folder's, then every slot's own
    older = [path for path in checker.births_layout_files(folder, game) if path not in current]
    every: list[Block] = []
    for path in older + current:
        # A Conception the saved village never held (src/vv_not_kept.py) left no baby to lose.
        every += [b for b in blocks(path) if b.of(slot, game, villages) and not b.not_kept]
    last: dict[tuple, Block | None] = {}           # mother -> her last Conception, None once closed
    for b in every:
        # A Birth closes its carrier's pregnancy: its Father when he carried (birth_carrier).
        mother = birth_carrier(b) if is_birth(b.heading) else _sub_identity(b, "Mother")
        if mother is None:
            continue
        if b.heading.startswith("Conception"):
            last[mother] = b
        elif is_birth(b.heading) or b.heading == LOST_HEADING:
            last[mother] = None
    open_ = {m: c for m, c in last.items() if c is not None and m[0] and None not in m}
    if not open_:
        return kind
    _page, living = population_page(folder, slot, game)
    gone: dict[tuple, list[Block]] = {}
    for b in person_blocks(folder, slot, game):
        if b.heading.startswith(("Death", "Disappeared")) and None not in b.identity:
            gone.setdefault(b.identity, []).append(b)
    golden_unsettled = game == 1 and any(
        b.heading.startswith("Arrived") and b.value("Special villager") == "Golden Child"
        and not _golden_born(b, every)
        for b in every)
    for mother, conception in open_.items():
        records = gone.get(mother, [])
        if not records or mother in living:
            continue
        babies = _as_int(_babies_value(conception)) or 1
        father = _sub_identity(conception, "Father")
        conceived = _as_int(_sub_value(conception, "Mother", "Age at conception"))

        def age_of(record: Block) -> int | None:
            return _as_int(record.value("Age at death" if record.heading.startswith("Death") else "Age"))
        # A namesake with her looks who was gone before this conception is not her.
        records = [r for r in records if conceived is None or age_of(r) is None or age_of(r) >= conceived]
        if not records:
            continue
        end = conception.start + len(conception.lines) - 1
        choices: dict[str, tuple[Block, str | None, str]] = {}
        for record in records:
            died = record.heading.startswith("Death")
            at = age_of(record)
            words = f"Yes: her {'Death' if died else 'Disappeared'} record" + (f", age {at}" if at is not None else "")
            while words in choices:
                words += " (another)"
            choices[words] = (record, _lost_line(babies) if record.value("Nursing") is None and record.value("Pregnant") is None else None,
                              _lost_record(mother, father, babies, "died" if died else "disappeared"))
        only = records[0]
        at = age_of(only)
        if (len(records) == 1 and conceived is not None and at is not None
                and at <= conceived + DELIVERY_UNITS and not golden_unsettled):
            record, line, lost = next(iter(choices.values()))
            if line:
                kind.inserts.append(Insert(record.path, _lost_anchor(record), 4, line=line))
            kind.inserts.append(Insert(conception.path, end, 8, line=lost))
            continue
        key = f"lost|{checker.log_label(conception.path)}|{conception.start}"
        why = ("more than one record with her name and looks says she died or disappeared" if len(records) > 1
               else "the Golden Child may have been born of it" if golden_unsettled
               else "her records do not say how old she was" if at is None or conceived is None
               else f"she was gone {at - conceived} age units after it, after the baby was due "
                    "(its Birth may be missing)")
        kind.questions[key] = Question(
            key, f"{mother[0]} (head {mother[1]}, body {mother[2]}) was expecting {babies} "
                 f"{'baby' if babies == 1 else 'babies'}, and no Birth follows; {why}. Were the babies lost "
                 f"with her, never born?", [*choices, DONT_KNOW], DONT_KNOW,
            answered.fingerprint(conception.lines), (mother,))
        for words, (record, line, _lost) in choices.items():
            if line:
                kind.inserts.append(Insert(record.path, _lost_anchor(record), 4, question=key,
                                           by_answer={words: line}))
        kind.inserts.append(Insert(conception.path, end, 8, question=key,
                                   by_answer={words: lost for words, (_r, _l, lost) in choices.items()}))
    return kind


def _lost_anchor(record: Block) -> int:
    """The line a Death record's (or a Disappeared record's) Nursing line follows, as the companion
    writes it: after its Epitaph (What happened)."""
    at = record.index_of("Epitaph" if record.heading.startswith("Death") else "What happened")
    return at if at is not None else record.start + len(record.lines) - 1


LOOK_CAUSES = ("An island event", "A Custom Island Event", "The Change Appearance upgrade")
# The Secret City: the game gives a new Tribal Chief the chief's robe (a new body) with no record of it (the owner,
# v1.35.80 update: a change of looks or title never means a villager left -- recorded as what it is).
CHIEF_ROBE = "Becoming the Tribal Chief (the chief's robe)"


def look_causes(game: int) -> tuple:
    return (CHIEF_ROBE, *LOOK_CAUSES) if game == 3 else LOOK_CAUSES


def plan_appearance(folder: Path, game: int, slot: int) -> Kind:
    """A villager whose look changed with no record of it (the tree's reader matched them by name,
    sex and recorded parents: vv_genealogy._unrecorded_looks): the player says how -- an island
    event, a Custom Island Event or the Change Appearance upgrade (the owner, 2026-10-08: "ask the
    player how a villager's appearance might have changed") -- and an "Appearance changed" record
    saying so is added at the end of the village's Births and Conceptions log, so the change is on
    record like one made today."""
    import vv_genealogy as gen
    kind = Kind("appearance", "Appearance changes with no record (how each happened)")
    checker = tools.load_checker()
    villages = current_villages(folder, game, slot)
    current = births_files(folder, game)           # the shared folder's, then every slot's own
    # Every Births and Conceptions log the tree reads, older layouts too (Codex, #577: a record kept only in
    # a retired folder was missed, so Repair could offer it -- and add it -- again); the current ones last.
    older = [path for path in checker.log_files(folder) if "Births and Conceptions" in path.name
             and path not in current and f"Virtual Villagers {game} " in path.name]
    paths = older + current
    every: list[Block] = []
    for path in paths:
        every += [b for b in blocks(path) if b.of(slot, game, villages)]
    if not every:
        return kind
    logged = set()
    for b in every:
        if b.heading == "Appearance changed":
            values = [b.value(label) for label in ("Name", "Old head", "Old body", "New head", "New body")]
            # A record of the mask alone (its look lines old = new, then "Old mask" / "New mask") records no
            # change of look.
            if all(values) and all(v.lstrip("-").isdigit() for v in values[1:]) and values[1:3] != values[3:]:
                logged.add((values[0], int(values[1]), int(values[2])))
    try:
        village = gen.load_village(folder, game, slot, full_names=False)
    except (gen.GenealogyError, OSError, ValueError):
        return kind
    # A new record goes at the end of the slot's OWN Births and Conceptions log ("...Logs\Save
    # <slot>\Births and Conceptions", made when it has none), never into the shared one an older build
    # wrote (src/vv_save_layout.py), under the village's header when that file's last record is not
    # this village's.
    target = layout.append_target(folder, "Births and Conceptions",
                                  f"Virtual Villagers {game} Births and Conceptions Log", slot, "Conception ")
    anchor, lead = _append_point(target, slot, game, villages, every[-1].village)
    for old, new in sorted(village.relooked.items(), key=lambda item: str(item)):
        if old in logged or None in old or None in new:
            continue
        name, old_head, old_body = old
        _name, new_head, new_body = new
        key = f"look|{name}|{old_head}|{old_body}|{new_head}|{new_body}"
        kind.questions[key] = Question(
            key, f"{name}'s look changed from head {old_head}, body {old_body} to head {new_head}, body "
                 f"{new_body}, and nothing recorded it. How did it change?", [*look_causes(game), DONT_KNOW], DONT_KNOW,
            f"{old_head},{old_body}->{new_head},{new_body}", ((name, old_head, old_body),))
        record = lead + "\n".join(["Appearance changed", f"  Name: {name}", f"  Old head: {old_head}",
                                   f"  Old body: {old_body}", f"  New head: {new_head}", f"  New body: {new_body}"])
        kind.inserts.append(Insert(target, anchor, len(kind.inserts), question=key, by_answer={
            cause: record + f"\n  Changed by: {cause[0].lower() + cause[1:]}"
                            "\n  Note: Recorded afterwards (how it happened, as the player said)\n"
            for cause in look_causes(game)}))
    return kind


def _append_point(target: Path, slot: int, game: int, villages: set[str] | None,
                  header: str | None) -> tuple[int, str]:
    """Where a record appended to `target` (a log of the slot's own folder) goes: (the line it follows,
    what comes before its first line) -- after the blank line that ends the file's last record, as the
    companion appends one (so every byte already there stays before it, where the file's Like and
    Dislike Words boundary counts it), under the village's `header` when the file is new or its last
    record is another village's.  A new file (`target` not there yet) starts with the header."""
    head = f"{header}\n" if header else ""
    if not target.exists():
        return 0, head
    lines = read_lines(target)
    if not any(line.strip() for line in lines):
        return 0, head                          # there, but empty: as a new file
    found = blocks(target, lines)
    if found and found[-1].of(slot, game, villages):
        head = ""
    if len(lines) >= 2 and lines[-1] == "" and lines[-2].strip() == "":
        return len(lines) - 2, head
    if lines[-1] == "":
        return len(lines) - 2, "\n" + head
    return len(lines) - 1, "\n" + head


HEATHEN_ROLES = ("Heathen Doctor", "Heathen Chief", "Heathen Master Scientist", "Heathen Master Builder",
                 "Heathen Master Farmer", "Heathen Mommy")
CONVERTED = "Converted from the Heathens"
# With Guardians of Isola Rewrite the companions write "Converted from the Isolans", the Former Isolan titles and the
# rewrite's own puzzle titles (the owner, 2026-11-23): every reader takes both (vv_isolan_words), as LEFT_RECORDS.
from vv_isolan_words import CONVERTED_HOWS, heathen_form, is_heathen_arrival   # both wordings  # noqa: E402
# A Birth record's heading is read by the shared scripts/vvfp_consistency_check.py is_birth_heading
# ("Birth <n>" or an older log's plain "Birth"); the Arrived and Disappeared records' headings,
# numbered or not, the same way.
ARRIVED_HEADING = re.compile(r"^Arrived( \d+)?$")
DISAPPEARED_HEADING = re.compile(r"^Disappeared( \d+)?$")
LEFT_FOR_THE_HEATHENS = "Left the tribe: became a Heathen"
# With Guardians of Isola Rewrite the companion writes this instead (the owner, 2026-11-22; cod_arrivals.inc):
# every reader takes both.
LEFT_FOR_THE_ISOLANS = "Left the tribe: became an Isolan"
LEFT_RECORDS = (LEFT_FOR_THE_HEATHENS, LEFT_FOR_THE_ISOLANS)

# New Believers' "  Faction:" line names a Heathen as "Heathen", or "Isolan" with Guardians of Isola
# (native/shared/heathen_word.h); a believer is "Believer" either way.  Every record of a Heathen carries it --
# the Village History and Population snapshots, the Unaccounted records, and since 2026-11-22 (the owner: the logs
# record the Heathens too) their Death, Disappeared, Arrived, Birth, Conception, Appearance and Name changed
# records -- so every reader that counts the village leaves them out: Heathens never count.
HEATHEN_FACTIONS = ("Heathen", "Isolan")


def is_heathen_faction(value: str | None) -> bool:
    """Whether a record's Faction value names a Heathen ("Heathen", or Guardians of Isola's "Isolan")."""
    return (value or "").strip() in HEATHEN_FACTIONS


def faction_side(value: str | None) -> str | None:
    """A Faction value as "Heathen" or "Believer" (Guardians of Isola's "Isolan" is a Heathen); None for none."""
    value = (value or "").strip()
    if value in HEATHEN_FACTIONS:
        return "Heathen"
    return "Believer" if value == "Believer" else None


def is_heathen_record(b) -> bool:
    """Whether a log record is a Heathen's by its own Faction line (a Death, Arrived, Birth, Conception... record;
    a snapshot).  A "Left the tribe: became a Heathen" record has none: a villager leaving the tribe."""
    return is_heathen_faction(b.value("Faction"))


def _came_as_heathen(b) -> bool:
    """Whether an Arrived record is a Heathen's coming to the camp -- "VVFP Heathen Aging.dll"'s replacements and,
    with Heathen Tribe Expansion and Evolution, the new arrivals ("Arrived at the Heathen camp [with N other(s)]",
    either wording) -- by its Faction line or its "How:".  Such a Heathen never came as a believer, so nothing of
    theirs asks for a "Left the tribe" record or a believer's faction."""
    return is_heathen_record(b) or is_heathen_arrival(b.value("How"))


def _faction_of_title(title: str | None) -> str | None:
    """What a record's own Special villager line says of its faction then: a Heathen role title is
    only ever a current Heathen's, a former Heathen's titles only a believer's
    (native/shared/special_title.h).  Either wording (vv_isolan_words)."""
    title = heathen_form(title)
    if title in HEATHEN_ROLES:
        return "Heathen"
    if title and (title.startswith("Former Heathen") or title == "Retired Heathen Chief"):
        return "Believer"
    return None


def _faction_events(folder: Path, game: int, slot: int) -> tuple[set, set, set]:
    """Who the logs say converted from the Heathens (Arrived "How: Converted from the Heathens"),
    left for the Heathens (Disappeared "Left the tribe: became a Heathen"), and came as a believer
    (a Birth's child, any other Arrived record): sets of (name, head, body)."""
    checker = tools.load_checker()
    converted, left, believer = set(), set(), set()
    villages = current_villages(folder, game, slot)
    for path in checker.log_files(folder):
        for b in blocks(path):
            if not b.of(slot, game, villages):
                continue
            if ARRIVED_HEADING.match(b.heading):
                if _came_as_heathen(b):
                    continue                  # a Heathen who joined the camp: no side to change from
                (converted if (b.value("How") or "").strip() in CONVERTED_HOWS else believer).add(b.identity)
            elif DISAPPEARED_HEADING.match(b.heading) and b.value("What happened") in LEFT_RECORDS:
                left.add(b.identity)
            elif (checker.is_birth_heading(b.heading) and not b.not_kept   # src/vv_not_kept.py
                  and not is_heathen_record(b)):                           # a Heathen baby: born a Heathen
                child = _sub_identity(b, "Child")
                if child:
                    believer.add(child)
    return converted, left, believer


def plan_faction(folder: Path, game: int, slot: int, people: list[Block], current: dict) -> Kind:
    """New Believers' Faction line ("Faction: Heathen" / "Faction: Believer", as
    native/population_export/population_export.c writes it) in older Village History and Village
    Population records.  Decided: the record's own Special villager title (a Heathen role, or a
    former Heathen's title), and a villager whose faction the latest Village Population page gives
    and whom no record shows changing sides (never converted, never left for the Heathens; a
    Heathen now who never came as a believer).  Asked: everyone else -- a faction change the logs
    cannot date, or a villager no longer in the village."""
    kind = Kind("faction", "Faction (Heathen or Believer) in older New Believers records")
    if game != 5:
        return kind
    converted, left, believer = _faction_events(folder, game, slot)
    persons = _persons(current)
    asked: dict[tuple, list[Block]] = {}
    for b in people:
        if not b.heading.startswith("Villager ") or b.value("Faction") is not None or b.value("Name") is None:
            continue
        own = _faction_of_title(b.value("Special villager"))
        mine = _now_of(b, current, persons)
        now = current.get(mine).value("Faction") if mine is not None else None
        who = mine if mine is not None else b.identity
        changed = who in converted or who in left or b.identity in converted or b.identity in left
        value = own
        if value is None and now is not None and not changed:
            if now == "Believer" or (who not in believer and b.identity not in believer):
                value = now
        if value is None:
            asked.setdefault(who, []).append(b)
            continue
        kind.inserts.append(Insert(b.path, _faction_after(b), RANK_FACTION, line=f"  Faction: {value}"))
    for who, older in asked.items():
        dates = sorted({b.date for b in older if b.date})
        name = older[0].value("Name")
        options = ["Believer in every one of them", "Heathen in every one of them"]
        options += [f"Heathen from {d}, a believer before" for d in dates[1:]]
        options += [f"Believer from {d}, a Heathen before" for d in dates[1:]]
        options.append(DONT_KNOW)
        key = f"faction|{who}"
        kind.questions[key] = Question(
            key, f"Was {name} a Heathen or a believer in the older Village History and Village Population "
                 f"records? (No record settles it.)", options, DONT_KNOW, "Faction", (tuple(who),))
        for b in older:
            answers = {"Believer in every one of them": "  Faction: Believer",
                       "Heathen in every one of them": "  Faction: Heathen"}
            for d in dates[1:]:
                before = bool(b.date) and b.date < d
                answers[f"Heathen from {d}, a believer before"] = f"  Faction: {'Believer' if before else 'Heathen'}"
                answers[f"Believer from {d}, a Heathen before"] = f"  Faction: {'Heathen' if before else 'Believer'}"
            kind.inserts.append(Insert(b.path, _faction_after(b), RANK_FACTION, question=key, by_answer=answers))
    return kind


LEFT_HEADING = "Left the tribe"
LEFT_NOTE = ("  Note: Recorded afterwards (became a Heathen with no record written: while the game caught up "
             "on time away or a Time Warp, or before this record existed)")
LEFT_YES = "Yes: add the record"
# After every record already in the file, in this order.
RANK_LEFT = 9


def _side_counts(folder: Path, game: int, slot: int, villages: set[str] | None,
                 seen: set[str] | None = None) -> dict[tuple, list[int]]:
    """Per (name, head, body): [came as a believer (a Birth's child, an Arrived record that is not a
    conversion), converted from the Heathens, left for the Heathens, any other Death or Disappeared
    record] -- how many records of each the logs hold for this slot's village."""
    checker = tools.load_checker()
    out: dict[tuple, list[int]] = {}

    def add(who, k):
        if who and None not in who:
            out.setdefault(who, [0, 0, 0, 0])[k] += 1
    for path in checker.log_files(folder):
        for b in blocks(path):
            if not b.of(slot, game, villages):
                continue
            if ARRIVED_HEADING.match(b.heading):
                if _came_as_heathen(b):
                    continue                      # joined the Heathens' camp: never came as a believer
                add(b.identity, 1 if (b.value("How") or "").strip() in CONVERTED_HOWS else 0)
            elif checker.is_birth_heading(b.heading):
                if not b.not_kept and not is_heathen_record(b):   # a Heathen baby was never a believer
                    add(_sub_identity(b, "Child"), 0)
            elif DISAPPEARED_HEADING.match(b.heading):
                what = b.value("What happened")
                if seen is not None and what in LEFT_RECORDS:
                    seen.add(what)
                add(b.identity, 2 if what in LEFT_RECORDS else 3)
            elif b.heading.startswith("Death"):
                add(b.identity, 3)
    return out


def _left_record(person: Block, what: str = LEFT_FOR_THE_HEATHENS) -> str:
    """A "Left the tribe" Disappeared record, laid out as "VVFP Parentage Export.dll" writes one
    (native/parentage_export WriteVillageRecord, detail 1), from the villager's Village Population
    entry.  When she left is not known: the age is "(unknown)", never guessed; titles and masks she
    had then are not known either, so none is written."""
    def line(label):
        value = person.value(label)
        return f"  {label}: {value if value is not None else '(unknown)'}"
    return "\n".join(["Disappeared", line("Name"), "  Age: (unknown)", line("Sex"),
                      f"  What happened: {what}", line("Head"), line("Body"),
                      line("Likes"), line("Dislikes"),
                      LEFT_NOTE if what == LEFT_FOR_THE_HEATHENS else LEFT_NOTE.replace("a Heathen", "an Isolan", 1)])


def plan_left_tribe(folder: Path, game: int, slot: int) -> Kind:
    """New Believers: a believer who became a Heathen with no "Left the tribe: became a Heathen"
    record.  Builds before v1.35.66 wrote it only when the companion's tick saw the change, so a
    believer whose faith reached 0 in the load-time catch-up or a Time Warp (the belief drift, life tick
    0x472C90) left with none (native/vvfp_cause_of_death/cod_arrivals.inc vv5_faction_set).

    A Heathen on the slot's latest Village Population page needs one leaving for each time the logs
    show them a believer: coming as one (a Birth, or an Arrived record that is not a conversion; once)
    and each "Converted from the Heathens".  One fewer leaving than that is decided: one record is
    appended to the Deaths log.  Asked instead: more than one missing (where each belongs cannot be
    told), another living villager with the same name and looks, or a Death or Disappeared record with
    them (a namesake whose records may be these) -- "Don't know" adds nothing."""
    kind = Kind("left_tribe", "\"Left the tribe\" records of believers who became Heathens with none written")
    if game != 5:
        return kind
    checker = tools.load_checker()
    page, _current = population_page(folder, slot, game)
    if page is None:
        return kind
    villages = current_villages(folder, game, slot)
    # Every entry of the page (two villagers may share a name and looks: each is its own entry).
    entries = [b for b in blocks(page) if b.of(slot, game, villages) and b.heading.startswith("Villager ")
               and None not in b.identity]
    heathens = [b for b in entries if is_heathen_faction(b.value("Faction"))]
    if not heathens:
        return kind
    stem = f"Virtual Villagers {game} Deaths Log"
    if not checker.game_logs(folder, layout.DEATHS_LOGS, stem, slot):
        return kind
    seen: set[str] = set()
    counts = _side_counts(folder, game, slot, villages, seen)
    # The companion's own words for this village: "an Isolan" once it has written one (Guardians of Isola Rewrite on).
    what = LEFT_FOR_THE_ISOLANS if LEFT_FOR_THE_ISOLANS in seen else LEFT_FOR_THE_HEATHENS
    # Appended to the slot's OWN Deaths log ("...Logs\Save <slot>\Deaths and Disappearances", made
    # when it has none; never the shared one an older build wrote, src/vv_save_layout.py), after
    # everything in the file, as the companion appends a record, with the blank line of its own.
    target = layout.append_target(folder, layout.DEATHS_LOGS, stem, slot, "Death ")
    if entries[0].village is None:
        return kind
    anchor, lead = _append_point(target, slot, game, villages, entries[0].village)
    population_count: dict[tuple, int] = {}
    for b in entries:
        population_count[b.identity] = population_count.get(b.identity, 0) + 1
    for n, person in enumerate(heathens):
        came, converted, left, gone = counts.get(person.identity, [0, 0, 0, 0])
        missing = min(came, 1) + converted - left
        if missing <= 0:
            continue
        # Under the village's own header when the file's last record is another village's: each
        # record added (whichever the player's answers keep) names it.
        text = lead + "\n\n".join([_left_record(person, what)] * missing) + "\n"
        name, head, body = person.identity
        why = ("another villager now has the same name, head and body" if population_count.get(person.identity, 0) > 1
               else "a Death or Disappeared record has the same name, head and body (a namesake's records may be "
                    "these)" if gone
               else f"the logs miss {missing} leavings, and where each belongs cannot be told" if missing > 1
               else None)
        if why is None:
            kind.inserts.append(Insert(target, anchor, RANK_LEFT + n, line=text))
            continue
        key = f"left_tribe|{name}|{head}|{body}|{n}"
        kind.questions[key] = Question(
            key, f"{name} (head {head}, body {body}) is a Heathen now, and the logs show them a believer "
                 f"with no \"{what}\" record after it; {why}. Add "
                 f"{'a record' if missing == 1 else f'{missing} records'} of their leaving the tribe "
                 "(when is not known)?", [LEFT_YES, DONT_KNOW], DONT_KNOW,
            # A Heathen now with a leaving missing: never their place on the page ("|{n}" in the key), which
            # moves whenever anyone above them is born, dies or leaves.
            "Left the tribe", (person.identity,))
        kind.inserts.append(Insert(target, anchor, RANK_LEFT + n, question=key, by_answer={LEFT_YES: text}))
    return kind


# After the Sex line (and the Sex line an older record is given, rank 0, first).
RANK_FACTION = 5


def _faction_after(b: Block) -> int:
    for label in ("Sex", "Age"):
        k = b.index_of(label)
        if k is not None:
            return k
    return _after_name(b, "mask")


def births_files(folder: Path, game: int) -> list[Path]:
    """The game's Births and Conceptions log files, in order: the files the exporter counts when it
    numbers a new Birth (native/parentage_export count_running_records) -- the shared folder's, then
    every save slot's own (numbered per GAME, src/vv_save_layout.py)."""
    checker = tools.load_checker()
    return checker.game_logs(Path(folder), "Births and Conceptions",
                             f"Virtual Villagers {game} Births and Conceptions Log")


def plan_birth_numbers(folder: Path, game: int, slot: int) -> Kind:
    """"Birth <n>" for the Birth records an older patcher wrote as just "Birth" (the owner, 2026-10-09:
    numbered "for convenience like conceptions").  The exporter numbers a new Birth by the Birth
    records already in the game's files -- every file, every village, numbered or not -- so an
    unnumbered record gets the number it would have had: one more than the record before it, in
    file order.  A numbered record keeps its number, and the count goes on from it."""
    kind = Kind("birth_numbers", "Numbers on older Birth records, as Conceptions have")
    kind.context = {"game": game, "slot": slot}
    docs = {path: _Doc(path) for path in births_files(folder, game)}
    for path, index, number in _number_births(folder, game, slot, docs):
        kind.inserts.append(Insert(path, index, 0, line=f"Birth {number}", replace=True))
    return kind


def is_backfilled_arrival(b: Block) -> bool:
    """An Arrived record that says nothing of how the villager came ("How: unknown")."""
    return b.heading.startswith("Arrived") and (b.value("How") or "").strip().lower() == "unknown"


def is_removable_backfill(b: Block) -> bool:
    """...and that the arrival backfill wrote ("Note: Recorded afterwards ...")."""
    return is_backfilled_arrival(b) and (b.value("Note") or "").startswith("Recorded afterwards")


def plan_born_arrived(folder: Path, game: int, slot: int) -> Kind:
    """A backfilled "How: unknown" Arrived record of a villager the log already records -- by a Birth
    record, or by a real Arrived record (a known How) -- of the same name, head and body: the arrival
    backfill wrote it when it could not see that record (the owner's A New Home: Cheop Bahati, born
    "Cheop" before Last Names; the Golden Child Lulu, whose Birth was added later; Hoani Chuchip,
    whose Barrel of Babies record named him "Hoani").  All five games.  Per look, only the records
    beyond what the villagers alive with it need are offered (scripts/vvfp_consistency_check.py
    redundant_backfilled_arrivals, the same rule Check Logs reports); the player is asked about each,
    and a record they choose to remove is taken out (the file copied first)."""
    checker = tools.load_checker()
    living = checker.living_looks(folder, game, slot)
    if living is None:                      # who is alive cannot be read: nothing is offered
        return Kind("born_arrived", BORN_ARRIVED_LABEL)
    return plan_backfilled_arrivals(folder, game, slot, living, current_villages(folder, game, slot))


BORN_ARRIVED_LABEL = ("Duplicate backfilled Arrived records (\"How: unknown\") of villagers the log already "
                      "records")


def plan_backfilled_arrivals(folder: Path, game: int, slot: int, living: dict[tuple, int],
                             villages: set[str] | None) -> Kind:
    """plan_born_arrived, given how many living villagers have each look and the village's headers."""
    kind = Kind("born_arrived", BORN_ARRIVED_LABEL)
    checker = tools.load_checker()
    paths = checker.game_logs(folder, "Births and Conceptions", f"Virtual Villagers {game} Births and Conceptions Log",
                              slot)
    every: list[Block] = []
    for path in paths:
        # A Birth the saved village never held (src/vv_not_kept.py) records nobody.
        every += [b for b in blocks(path) if b.of(slot, game, villages) and not b.not_kept]
    by_key: dict[tuple, list[Block]] = {}
    for b in every:
        k = _sub_identity(b, "Child") if is_birth(b.heading) else (
            b.identity if b.heading.startswith("Arrived") else None)
        if k and None not in k:
            by_key.setdefault(k, []).append(b)
    # A villager renamed in the game since their record (a "Name changed" record: the owner's Coral Tangaroa,
    # "Arrived 3 / Lupa Tangaroa", and Mahalo Makawee I, "Arrived 4 / Tamil Makawee", v1.35.80): the record
    # of the old name is theirs too.
    older: dict[tuple, list[tuple]] = {}
    for blk in every:
        if blk.heading == "Name changed" and blk.value("Name") and blk.value("Old name"):
            head, body = blk.int_value("Head"), blk.int_value("Body")
            older.setdefault((blk.value("Name"), head, body), []).append((blk.value("Old name"), head, body))

    def earlier(k: tuple) -> list[tuple]:
        out, todo = [], list(older.get(k, []))
        while todo and len(out) < 64:
            o = todo.pop()
            if o not in out and o != k:
                out.append(o)
                todo += older.get(o, [])
        return out
    offered: list[tuple[Block, str]] = []
    for k, records in by_key.items():
        records = records + [b for o in earlier(k) for b in by_key.get(o, [])]
        firm = [b for b in records if is_birth(b.heading)
                or (b.heading.startswith("Arrived") and not is_backfilled_arrival(b) and b.value("How"))]
        filled = [b for b in records if b.heading.startswith("Arrived") and is_removable_backfill(b)
                  and b.identity == k]
        if not firm or not filled:
            continue
        what = ("a Birth record" if is_birth(firm[0].heading)
                else f"{firm[0].heading} (How: {firm[0].value('How')})")
        offered += [(b, what) for b in filled[max(0, living.get(k, 0) - len(firm)):]]
    import vv_answered_questions as answered
    import vv_log_decisions as decisions
    # Already decided "remove" with the log left as it is: the readers follow that; not asked again.
    settled = decisions.decided(folder, game, slot, kind.id, "remove", villages)
    for b, what in sorted(offered, key=lambda o: (str(o[0].path), o[0].start)):
        name, head, body = b.identity
        if (name, head, body) in settled:
            continue
        key = f"born_arrived|{checker.log_label(b.path)}|{b.start}"
        kind.questions[key] = Question(
            key, f"{b.heading}: {name} (head {head}, body {body}) is already recorded by {what}, but a "
                 "backfilled \"How: unknown\" Arrived record says they arrived. Remove the backfilled record?",
            [REMOVE_IT, KEEP_IT], REMOVE_IT, answered.fingerprint(b.lines), ((name, head, body),))
        retro = key + "|retro"
        kind.questions[retro] = Question(
            retro, f"{b.heading}: {name} -- Retroactively edit records? (Yes: the record is taken out of the "
                   "log. No: the log is left as it is, and your answer is remembered for the family tree, "
                   "the Matchmaker, last names and Check Logs.)",
            [RETRO_YES, RETRO_NO], RETRO_YES, answered.fingerprint(b.lines) + "|retro", ((name, head, body),))
        lines = read_lines(b.path)
        count = len(b.lines) + (1 if b.start + len(b.lines) < len(lines)
                                and not lines[b.start + len(b.lines)].strip() else 0)
        kind.removes.append(Remove(b.path, b.start, count, key, REMOVE_IT, retro,
                                   {"kind": kind.id, "village": b.village, "name": name, "head": head,
                                    "body": body, "verdict": "remove"}))
    return kind


# ---------------------------------------------------------------------------
# "Apprentice <job>" in children's Grave lines
# ---------------------------------------------------------------------------
#
# The owner (2026-11-07): "put the "apprentice" in graves as a new Repair Saves/Logs fix" -- in the "Job" part
# of the grave, nothing else.  A grave in the save keeps the job, the best skill and the age, never the words,
# so a game with Children's Graves Say Apprentice (or The Tree of Life, which does it itself) already draws
# "Apprentice <job>" on every child's grave, old ones too.  What still says the rank is the patcher's own Deaths
# log: the Grave line of a Death record (and of the Epitaph changed records of that grave) written before the
# row was in the exe.  Those lines, and only those, are rewritten in place: the rank word becomes "Apprentice"
# for a villager who died under 14 years (280 age units, the record's own "Age at death"); "Untrained" (a best
# skill under 20), "no grave" and every other line are left as they are.

APPRENTICE_ROWS = {1: "vv1_apprentice_graves", 2: "vv2_apprentice_graves", 3: "vv3_apprentice_graves",
                   5: "vv5_apprentice_graves"}
APPRENTICE_AGE = 280
GRAVE_RANK = re.compile(r"^(  Grave: )(Trainee|Adept|Master) +(\S.*?)\s*$")


def _row_in_game(found, game: int, row: str) -> bool | None:
    if found is None or found.installed is None:
        return None
    if row in found.installed:
        return True
    return False if found.certain else None


def _patch_source(folder: Path, game: int, game_folders: list[Path] | None):
    if not game_folders:
        return None
    import vv_game_mechanics as gm
    return gm.patch_source(Path(folder), list(game_folders), game)


def apprentice_in_game(folder: Path, game: int, game_folders: list[Path] | None, found=None) -> bool | None:
    """Whether the game that saves into `folder` draws "Apprentice <job>" on a child's grave: The Tree of Life
    always; the others with their Children's Graves Say Apprentice row in the exe (src/vv_game_mechanics.py
    patch_source: the patcher's log of the run that made it, else the exe's own bytes).  None: not known."""
    if game == 4:
        return True
    if game not in APPRENTICE_ROWS:
        return None
    return _row_in_game(found if found is not None else _patch_source(folder, game, game_folders), game,
                        APPRENTICE_ROWS[game])


# Checked Skill Preferences are listed as Jobs on Graves (the owner: "repair logs/saves should account for the
# "Checked Skill preferences" and "Apprentices" patches"): with that row in the exe, an old grave whose villager
# died with a skill preference checked is given the job and value the row gives now -- in the save (the grave's
# job and value, The Secret City's gravestone value, the epitaph where it follows the job) and in the Death and
# Epitaph changed records' lines -- only where the save still holds that villager's preference at death
# (src/vv_graves.py plan_preferred).  The same pass words every line as the exe draws it: "Apprentice <job>" for a
# child where the game has that, else the rank.
PREFERRED_LABEL = "Grave (Job) lines and graves as the game draws them now (Apprentice, Checked Skill Preferences)"


# A New Home's Golden Child (the owner, 2026-11-07: "his job should be "Golden Child" and his epitaph should be
# either of the default child ones"): with Children's Graves Say Apprentice his grave's Job line is "Golden Child"
# (cod_vv12.inc cod_grave_title), so an older Death or Epitaph changed record of his grave -- his Death record names
# him "Special villager: Golden Child"; the others are his by name and age at death -- gets that Grave line.  A
# Death record with no epitaph ("(none)") under a real grave gets the child epitaph his grave holds in the Graves
# file, when it holds one (never a new pick: the grave and its record agree).  His grave itself: one buried before
# the companion marked his grave at the burial has no mark in the Graves file, so its popup shows the skill line;
# when his Death record's name and age at death match exactly one grave in the save, that grave's entry is given
# the mark (flag 2, version 3; an entry made for it carries his record's child epitaph, else "Curious and
# Playful"); otherwise nothing is marked and Check Saves & Logs says why.
GOLDEN_GRAVE = "Golden Child"
CHILD_EPITAPHS = ("Curious and Playful", "Loving and Special")


def _golden_child_graves(folder: Path, game: int, slot: int, villages) -> tuple[list, list]:
    """(the Grave lines to rewrite as "Golden Child", the Epitaph lines to fill in).  Reads only."""
    graves, epitaphs, _marks, _notes, _who = _golden_child_plan(folder, game, slot, villages)
    return graves, epitaphs


def _golden_child_plan(folder: Path, game: int, slot: int, villages) -> tuple[list, list, list, list, set]:
    """_golden_child_graves, and (the Graves file to mark his grave in: [(path, original or None, updated)], the
    notes for a grave that could not be marked, his (name, age at death)).  Reads only."""
    if game != 1:
        return [], [], [], [], set()
    import vv_graves
    import vv_last_names as ln
    every = [(path, b) for path in tools.load_checker().log_files(Path(folder)) for b in blocks(path)
             if b.of(slot, game, villages)]
    deaths = [(path, b) for path, b in every if re.match(r"^Death( \d+)?$", b.heading)]
    who = {(b.value("Name"), b.int_value("Age at death")) for _, b in deaths
           if b.value("Special villager") == GOLDEN_GRAVE}
    if not who:
        return [], [], [], [], set()
    held: dict[int, str] = {}
    path = vv_graves.graves_file(folder, game, slot)
    original = path.read_bytes() if path is not None and path.is_file() else None
    entries = vv_graves._vcd1_entries(original, game) if original is not None else []
    marks, notes = [], []
    for e in entries or ():
        if e[0] == 0 and 0 < e[9] < len(vv_graves.EPITAPHS) and vv_graves.EPITAPHS[e[9]] in CHILD_EPITAPHS:
            held[struct.unpack_from("<I", e, 4)[0]] = vv_graves.EPITAPHS[e[9]]
    # His grave's mark in the Graves file: by his name and age at death, exactly one grave in the save.
    try:
        in_save = vv_graves.read_graves(game, ln.save_path(folder, game, slot).read_bytes())
    except (OSError, vv_graves.GraveError):
        in_save = None
    touched = False
    for name, age in sorted(who, key=str):
        label = f"{name}, the Golden Child (age at death {age})"
        if path is None or in_save is None:
            notes.append(f"{label}: the save's graves could not be read, so his grave was not marked as his.")
            continue
        match = [g for g in in_save if g.name == name and g.age == age]
        if len(match) != 1:
            notes.append(f"{label}: {'no grave' if not match else f'{len(match)} graves'} in the save match his "
                         "name and age at death, so no grave was marked as his; its Job line stays the skill line.")
            continue
        if entries is None:
            notes.append(f"{label}: {path.name} could not be read, so his grave was not marked as his.")
            continue
        g = match[0]
        mine = [e for e in entries if struct.unpack_from("<HHI", e, 0) == (0, g.place, g.fingerprint)]
        if mine and mine[0][10] & vv_graves.FLAG_GOLDEN:
            continue
        if not mine:
            text = next((b.value("Epitaph") for _p, b in deaths
                         if (b.value("Name"), b.int_value("Age at death")) == (name, age)
                         and b.value("Epitaph") in CHILD_EPITAPHS), CHILD_EPITAPHS[0])
            e = bytearray(44)
            struct.pack_into("<HHIbB", e, 0, 0, g.place, g.fingerprint, vv_graves.CAUSE_NONE,
                             vv_graves.EPITAPHS.index(text))
            entries.append(e)
            held[g.fingerprint] = text
            mine = [e]
        mine[0][10] |= vv_graves.FLAG_GOLDEN
        touched = True
    if touched:
        marks.append((path, original, vv_graves._vcd1_bytes(game, entries)))
    graves, epitaphs = [], []
    for path, b in every:
        if not (re.match(r"^Death( \d+)?$", b.heading) or b.heading.startswith("Epitaph changed")):
            continue
        name, age = b.value("Name"), b.int_value("Age at death")
        at = b.index_of("Grave")
        if (name, age) not in who or at is None:
            continue
        grave = b.value("Grave") or ""
        if grave.startswith("no grave"):
            continue
        if grave != GOLDEN_GRAVE:
            graves.append((path, at, f"  Grave: {GOLDEN_GRAVE}"))
        at = b.index_of("Epitaph")
        if at is not None and b.value("Epitaph") in ("", "(none)"):
            text = held.get(ln.grave_fingerprint(name.encode(GAME_TEXT, "replace"), 0x1C, age))
            if text is not None:
                epitaphs.append((path, at, f"  Epitaph: {text}"))
    return graves, epitaphs, marks, notes, who


def plan_apprentice(folder: Path, game: int, slot: int, game_folders: list[Path] | None = None) -> Kind:
    """The Grave lines to rewrite as "Apprentice <job>" and the old graves (and their lines) to give their
    villager's checked skill preference (see above).  Reads only."""
    import vv_graves
    kind = Kind("apprentice", PREFERRED_LABEL)
    jobs = {job for job in vv_graves.LAYOUTS[game].jobs if job} if game in vv_graves.LAYOUTS else set()
    villages = current_villages(folder, game, slot)
    found = []
    for path in tools.load_checker().log_files(Path(folder)):
        for b in blocks(path):
            if not b.of(slot, game, villages):
                continue
            if not (re.match(r"^Death( \d+)?$", b.heading) or b.heading.startswith("Epitaph changed")):
                continue
            age = b.int_value("Age at death")
            at = b.index_of("Grave")
            if age is None or not 0 <= age < APPRENTICE_AGE or at is None:
                continue
            m = GRAVE_RANK.match(b.lines[at - b.start])
            if m and m.group(3) in jobs:
                found.append((path, at, f"{m.group(1)}Apprentice {m.group(3)}"))
    golden, epitaphs, marks, golden_notes, golden_who = _golden_child_plan(folder, game, slot, villages)
    kind.replaces.extend(epitaphs)
    if marks:
        kind.context["golden_marks"] = marks
    kind.notes.extend(golden_notes)
    found = [f for f in found if (f[0], f[1]) not in {(g[0], g[1]) for g in golden}]
    source = _patch_source(folder, game, game_folders)
    has = apprentice_in_game(folder, game, game_folders, source)
    lines: dict[tuple, str] = {}
    counts = {"apprentice": 0, "preferred": 0, "preferred_lines": 0, "unknown": 0}
    # The graves: only with Checked Skill Preferences are listed as Jobs on Graves in the exe.
    preferred = _row_in_game(source, game, vv_graves.PREFERRED_ROWS[game])
    if preferred is True:
        try:
            planned = vv_graves.plan_preferred(folder, game, slot, has is True)
        except (OSError, ValueError, struct.error, vv_graves.GraveError) as exc:
            planned = None
            kind.notes.append(f"The graves were not checked for skill preferences: the save could not be read "
                              f"({exc}).")
        if planned is not None and golden_who:
            # The Golden Child's grave says "Golden Child" whatever his preference (cod_vv12.inc vv1_job_line).
            planned.graves = [p for p in planned.graves if (p.grave.name, p.grave.age) not in golden_who]
        if planned is not None:
            if has is None and any(p.grave.age < APPRENTICE_AGE and p.new[1] >= 20 for p in planned.graves):
                kind.notes.append("Whether this game draws \"Apprentice\" on children's graves could not be told, "
                                  "so the Grave lines of children's graves rewritten for their preference say the "
                                  "rank.")
            if planned.graves:
                for rpath, at, text in vv_graves.record_lines(folder, game, slot, planned):
                    lines[(rpath, at)] = text
            if planned.in_save:
                kind.context["graves"] = planned
            foreign = vv_graves.foreign_epitaphs(game, planned)
            if foreign:
                kind.notes.append(f"{foreign} grave(s) given their villager's preference keep their epitaph: it is "
                                  "not one of the game's English epitaphs (a translated game wrote it), and the "
                                  "epitaph is matched in English only.")
            counts["preferred"] = len(planned.in_save)
            counts["preferred_lines"] = len(lines)
            counts["unknown"] = planned.unknown
            if planned.unknown:
                kind.notes.append(f"{planned.unknown} grave(s): the skill preference that villager had checked when "
                                  "they died is no longer in the save (its record was reused or never kept), so "
                                  "the grave and its records are left as they are.")
    elif preferred is None and game_folders is not None:
        # Said whenever the caller looked for the game, even in no place (the live test, 2026-11-23: with no game
        # folder for the save folder this row did nothing and said nothing).  None: the caller did not look.
        kind.notes.append("Whether this game has Checked Skill Preferences are listed as Jobs on Graves could not be "
                          "told (no game folder holding its exe was found, or its patches could not be read), so no "
                          "grave was given its villager's skill preference.")
    if found:
        if has is True:
            for rpath, at, text in found:
                if (rpath, at) not in lines:
                    lines[(rpath, at)] = text
                    counts["apprentice"] += 1
        elif has is None:
            kind.notes.append(f"{len(found)} child's Grave line(s) name a rank; whether this game has Children's Graves "
                              "Say Apprentice could not be told (no game folder holding its exe was found), so they "
                              "are left as they are.")
    if has is True:
        # His Job line is "Golden Child" only with Children's Graves Say Apprentice (cod_vv12.inc vv1_job_line).
        for rpath, at, text in golden:
            lines[(rpath, at)] = text
    kind.replaces.extend((rpath, at, text) for (rpath, at), text
                         in sorted(lines.items(), key=lambda item: (str(item[0][0]), item[0][1])))
    kind.context["counts"] = counts
    return kind


def write_preferred_graves(folder: Path, game: int, slot: int, kinds: list[Kind], chosen: set[str],
                           now=None) -> int:
    """The save's part of the "apprentice" kind, when it is ticked: the graves given their villager's skill
    preference (src/vv_graves.py write_preferred).  Before the logs' lines are rewritten, so a refused or failed
    write leaves every log as it was."""
    import vv_graves
    kind = next((k for k in kinds if k.id == "apprentice"), None)
    if kind is None or "apprentice" not in chosen or not kind.context.get("graves"):
        return 0
    try:
        return vv_graves.write_preferred(Path(folder), game, slot, kind.context["graves"], now)
    except vv_graves.GraveError as exc:
        raise tools.LogToolError(str(exc)) from exc


# ---------------------------------------------------------------------------
# The Esteemed Elder title, retroactively (Esteemed Elders in Every Game)
# ---------------------------------------------------------------------------
#
# The owner (2026-11-22): "a repair logs thing to retroactively give villagers and graves that title/epitaph/skill
# however it's represented on a grave", a separate option.  With "Esteemed Elders in Every Game" in the exe (A New
# Home, The Lost Children, The Tree of Life; The Secret City and New Believers give the title in the stock game, and
# the Special villager kind above already covers their older records):
#   * every older record that shows the villager's skills (History snapshots, Arrived, Disappeared...) with three or
#     more at the game's Master level (vv_graves.elder_by_skills) and no Special villager line gets "Special villager:
#     Esteemed Elder" -- never the Golden Child's;
#   * every grave whose villager died an Esteemed Elder, where the save still holds their record at death
#     (vv_graves.plan_elders), gets the title's epitaph where the burial gave the job's (the save's grave, or A New
#     Home's Graves file), and its Death record the Special villager line (and the Epitaph line that follows);
#   * a Death record with no grave whose villager's record at death is still in the save gets the line too.
# Where the skills at death are not known, nothing is given and the villager is listed.  Population pages are the
# game's own each save and are left to it.

ESTEEMED_LABEL = "Give the Esteemed Elder title retroactively (villagers who mastered three or more skills, and their graves)"
ESTEEMED_TITLE = "Esteemed Elder"


def plan_esteemed(folder: Path, game: int, slot: int, people: list[Block], current: dict,
                  game_folders: list[Path] | None = None) -> Kind:
    """The Esteemed Elder lines and graves (see above).  Reads only."""
    import vv_graves
    kind = Kind("esteemed", ESTEEMED_LABEL)
    if game not in vv_graves.ELDER_ROWS:
        return kind
    installed = _row_in_game(_patch_source(folder, game, game_folders), game, vv_graves.ELDER_ROWS[game])
    if installed is not True:
        if installed is None and game_folders is not None:   # said even when no place was looked in
            kind.notes.append("Whether this game has Esteemed Elders in Every Game could not be told (no game folder "
                              "holding its exe was found, or its patches could not be read), so no villager was "
                              "given the title.")
        return kind
    persons = _persons(current)
    preview: dict[str, set] = {}
    line = f"  Special villager: {ESTEEMED_TITLE}"
    special = _special_villagers(folder, game, slot)
    for b in people:
        if is_population(b.path) or b.value("Name") is None or b.value("Special villager") is not None \
                or re.match(r"^Death( \d+)?$", b.heading):
            continue
        if not vv_graves.elder_by_skills(game, b.skills):
            continue
        mine = _now_of(b, current, persons)
        now = current.get(mine) if mine is not None else None
        if game == 1 and now is not None and now.value("Special villager") == "Golden Child":
            continue
        # ...nor one any record of the logs names as the Golden Child -- a dead or gone one too (Codex, #839): by
        # name and looks, or by name, likes and dislikes (what a Change Appearance leaves).
        if b.identity in special or (b.person is not None and b.person in special):
            continue
        kind.inserts.append(Insert(b.path, _after_name(b, "special"), RANK["special"], line=line))
        preview.setdefault(b.value("Name"), set()).add("records")
    try:
        planned = vv_graves.plan_elders(folder, game, slot)
    except (OSError, ValueError, struct.error, vv_graves.GraveError) as exc:
        kind.notes.append(f"The graves were not checked for Esteemed Elders: the save could not be read ({exc}).")
        planned = None
    if planned is not None:
        inserts, replaces = vv_graves.elder_record_lines(folder, game, slot, planned)
        for path, after, text in inserts:
            kind.inserts.append(Insert(path, after, RANK["special"], line=text))
        kind.replaces.extend(replaces)
        for p in planned.graves:
            preview.setdefault(p.grave.name, set()).add("grave" + (" and its epitaph" if p.in_save else ""))
        if planned.in_save:
            kind.context["graves"] = planned
        for g in planned.unknown:
            kind.notes.append(f"{g.label()}: whether they died an Esteemed Elder is not known (their record at death "
                              "is no longer in the save), so the grave and its records are left as they are.")
        for g, why in planned.kept:
            kind.notes.append(f"{g.label()}: died an Esteemed Elder; the grave keeps its epitaph ({why}).")
        # Deaths with no grave: their records only, where the save still holds the villager at death.
        paired_heads = {(p.grave.name, p.grave.age) for p in planned.graves}
        for b in people:
            if not re.match(r"^Death( \d+)?$", b.heading) or b.value("Special villager") is not None:
                continue
            grave = b.value("Grave") or ""
            name, age = b.value("Name"), b.int_value("Age at death")
            if not grave.startswith("no grave") or name is None or age is None or (name, age) in paired_heads:
                continue
            state = vv_graves.elder_at_death(game, planned.save_bytes, name, age)
            if state == "yes":
                kind.inserts.append(Insert(b.path, _after_name(b, "special"), RANK["special"], line=line))
                preview.setdefault(name, set()).add("Death record")
            elif state == "unknown" and vv_graves.elder_by_skills(game, _last_skills(people, b)):
                kind.notes.append(f"{name} (no grave, age at death {age}): their last record shows three or more "
                                  "mastered skills, but their record at death is no longer in the save, so their "
                                  "Death record is left as it is.")
    kind.context["preview"] = [f"{name}: {', '.join(sorted(what))}" for name, what in sorted(preview.items())]
    kind.context["graves_count"] = len(planned.in_save) if planned is not None else 0
    return kind


# The titles that keep a villager from ever being titled Esteemed Elder by the row (esteemed_elder.h vv_elder_rule).
NEVER_ELDER_TITLES = ("Golden Child",)


def _special_villagers(folder: Path, game: int, slot: int) -> set:
    """Every villager the slot's logs ever name with a title that excludes them (A New Home's Golden Child), in any
    record -- a Birth's child, an Arrived, a snapshot, a Death or Disappeared record: their (name, head, body) and
    their (name, likes, dislikes).  Reads only."""
    out: set = set()
    villages = current_villages(folder, game, slot)
    for path in tools.load_checker().log_files(Path(folder)):
        for b in blocks(path):
            if not b.of(slot, game, villages):
                continue
            if b.value("Special villager") in NEVER_ELDER_TITLES:
                out.add(b.identity)
                if b.person is not None:
                    out.add(b.person)
            child = _sub_identity(b, "Child") if is_birth(b.heading) else None
            if child and any(line.strip() == "Special villager: Golden Child" for line in b.lines):
                out.add(child)
    return out


def _last_skills(people: list[Block], death: Block) -> list[int]:
    """The skills of the villager's latest record before the Death record, by name and looks."""
    best: list[int] = []
    for b in people:
        if b is death or b.identity != death.identity:
            continue
        if b.skills:
            best = b.skills
    return best


def write_elder_graves(folder: Path, game: int, slot: int, kinds: list[Kind], chosen: set[str], now=None) -> int:
    """The save's (or A New Home's Graves file's) part of the "esteemed" kind, when it is ticked
    (src/vv_graves.py write_elders)."""
    import vv_graves
    kind = next((k for k in kinds if k.id == "esteemed"), None)
    if kind is None or "esteemed" not in chosen or not kind.context.get("graves"):
        return 0
    planned = kind.context["graves"]
    preferred = next((k for k in kinds if k.id == "apprentice"), None)
    try:
        if preferred is not None and "apprentice" in chosen and preferred.context.get("graves"):
            # Checked Skill Preferences just rewrote graves in the same save (write_preferred_graves, first): the
            # graves are planned again from the save as it is now, so neither write undoes the other.
            planned = vv_graves.plan_elders(Path(folder), game, slot)
        return vv_graves.write_elders(Path(folder), game, slot, planned, now)
    except (vv_graves.GraveError, OSError, ValueError) as exc:
        raise tools.LogToolError(str(exc)) from exc


def _plan_missing_deaths(folder: Path, game: int, slot: int) -> Kind:
    """Every villager the Village History shows gone with no Death or Disappeared record (the owner, 2026-12-06:
    "every villager heathen of believer needs to be logged so Revive works"; src/vv_missing_deaths.py)."""
    import vv_missing_deaths
    return vv_missing_deaths.plan_kind(folder, game, slot)


def _plan_skill_changes(folder: Path, game: int, slot: int) -> Kind:
    """The skill changes the Village History shows between two saves made before the Daily changes records (the
    owner, 2026-12-06: "retroactively fill old logs when you can too"; src/vv_skill_changes.py)."""
    import vv_skill_changes
    return vv_skill_changes.plan_kind(folder, game, slot)


def _plan_origins_changes(folder: Path, game: int, slot: int) -> Kind:
    """The ages, full mastery and likes the Village History shows an Origins upgrade could have changed between two
    saves made before the upgrades' own records (the owner, 2026-12-06; src/vv_origins_changes_backfill.py)."""
    import vv_origins_changes_backfill
    return vv_origins_changes_backfill.plan_kind(folder, game, slot)
def _plan_retro_records(folder: Path, game: int, slot: int) -> list[Kind]:
    """The records the logs never had that the logs themselves prove (the owner, 2026-12-06: "retroactively fill old
    logs when you can too"; src/vv_log_retro_records.py): renames."""
    import vv_log_retro_records as retro
    return [retro.plan_renames(folder, game, slot), retro.plan_titles(folder, game, slot),
            retro.plan_graves_removed(folder, game, slot), retro.plan_couples_ended(folder, game, slot)]


def plan(folder: Path, game: int, slot: int, game_folders: list[Path] | None = None, rec=None) -> list[Kind]:
    """Everything older records of this slot's village lack, kind by kind.  Reads only.  `game_folders`:
    where the game's exe may be (the repair window's), for what depends on its patches.  `rec`: a
    reconciliation of this slot already made (src/vv_reconcile.py), so it is not made again."""
    folder = Path(folder)
    people = person_blocks(folder, slot, game)
    page, current = population_page(folder, slot, game)
    # Two villagers of one name, head and body whose titles, masks or factions differ: neither one's
    # line is added to the older records of that name and looks (v1.35.71 v2).
    current = current.told_apart()
    kinds = [
        plan_sex(folder, game, slot),
        plan_special(folder, game, slot, people, current),
        plan_custom_titles(folder, slot, people, current),
        plan_masks(folder, slot, people, current, page),
        *(plan_kept(folder, slot, people, current, kind_id, game) for kind_id, _l, _w, _r in KEPT_LINES),
        plan_born_as(folder, game, slot),
        plan_golden(folder, game, slot),
        plan_appearance(folder, game, slot),
        plan_faction(folder, game, slot, people, current),
        plan_lost(folder, game, slot),
        plan_left_tribe(folder, game, slot),
        _plan_missing_deaths(folder, game, slot),
        _plan_skill_changes(folder, game, slot),
        _plan_origins_changes(folder, game, slot),
        *_plan_retro_records(folder, game, slot),
        plan_born_arrived(folder, game, slot),
        plan_birth_numbers(folder, game, slot),
        plan_apprentice(folder, game, slot, game_folders),
        plan_esteemed(folder, game, slot, people, current, game_folders),
    ]
    # The parents by their sex (the owner, 2026-11-27; src/vv_parents_follow_sex.py): a child recorded with a man
    # as its Mother and a woman as its Father, the way every game records who carried.
    import vv_parents_follow_sex
    kinds.append(vv_parents_follow_sex.plan_kind(folder, game, slot))
    # New Believers: the mask a villager wore when they rejoined the tribe, given back once (the owner,
    # 2026-11-22; src/vv5_rejoined_masks.py) -- listed here, so the player sees who before approving.
    if game == 5:
        import vv5_rejoined_masks
        kinds.append(vv5_rejoined_masks.plan_kind(folder, slot, game_folders))
        # ...and the mask a villager who went back to the Heathens wore as a Heathen before (the owner,
        # 2026-11-22; src/vv5_heathen_masks_restore.py): Heathens, where the row above is believers.
        import vv5_heathen_masks_restore
        kinds.append(vv5_heathen_masks_restore.plan_kind(folder, slot, game_folders))
    import vv_log_contradictions
    kinds.append(vv_log_contradictions.plan(folder, game, slot))
    # Unaccounted records an older build wrote by record number, contradicted by identity (v1.35.80).
    kinds.append(vv_log_contradictions.plan_false_unaccounted(folder, game, slot))
    # Numbers a change of a villager's own looks or title gave (src/vv_number_names.py, v1.35.80 update).
    import vv_number_names
    kinds.append(vv_number_names.plan_unnumber(folder, game, slot))
    # Records an older companion wrote into this save's log though they were another save's (the owner,
    # 2026-10-31): moved to their own save's log (src/vv_misfiled_records.py).
    import vv_misfiled_records
    kinds.append(vv_misfiled_records.plan(folder, game, slot))
    # The read-only reconciliation's contradictions, asked before any repair (src/vv_reconcile.py).
    import vv_reconcile
    kinds.append(vv_reconcile.kind(folder, game, slot, rec))
    # What the player answered before is not asked again (src/vv_answered_questions.py): those questions
    # are held back, their answers applied as given.
    import vv_answered_questions
    vv_answered_questions.hold_back(folder, game, slot, kinds)
    return kinds


# ---------------------------------------------------------------------------
# Applying
# ---------------------------------------------------------------------------

def resolve(kinds: list[Kind], chosen: set[str],
            answers: dict[str, str]) -> dict[Path, list[tuple[int, int, str, str]]]:
    """The lines to add, per file: (after, rank, line, kind id), for the ticked kinds and the
    answers given.  Birth numbers are not among them: they are worked out again once the other
    kinds' lines are in (a Golden Child's Birth added in the same repair is numbered too)."""
    out: dict[Path, list[tuple[int, int, str, str]]] = {}
    for kind in kinds:
        if kind.id not in chosen or kind.id == "birth_numbers":
            continue
        for ins in kind.inserts:
            line = ins.line
            if line is None and ins.question is not None:
                line = ins.by_answer.get(answers.get(ins.question, ""))
            if line:
                out.setdefault(ins.path, []).append((ins.after, ins.rank, line, kind.id))
    # The Esteemed Elder title (plan_esteemed) never gives a record a second Special villager line: where another
    # ticked kind adds one under the same name, or it is planned twice, that one stands.
    for path, adds in out.items():
        special = {a for a, _r, text, k in adds if k != "esteemed" and text.startswith("  Special villager:")}
        kept, seen = [], set()
        for add in adds:
            if add[3] == "esteemed" and (add[0] in special or (add[0], add[2]) in seen):
                continue
            seen.add((add[0], add[2]))
            kept.append(add)
        out[path] = kept
    return out


def resolve_removes(kinds: list[Kind], chosen: set[str],
                    answers: dict[str, str]) -> dict[Path, list[tuple[int, int, str]]]:
    """The records to take out, per file: (start, count, kind id), for the ticked kinds and the
    answers given (a record is removed only on the answer that says so)."""
    out: dict[Path, list[tuple[int, int, str]]] = {}
    for kind in kinds:
        if kind.id not in chosen:
            continue
        for rem in kind.removes:
            whens = rem.when if isinstance(rem.when, tuple) else (rem.when,)
            if answers.get(rem.question, "") in whens and all(answers.get(q, "") == a for q, a in rem.also) \
                    and (rem.retro is None or answers.get(rem.retro, "") == RETRO_YES):
                out.setdefault(rem.path, []).append((rem.start, rem.count, kind.id))
    return out


def resolve_decisions(kinds: list[Kind], chosen: set[str], answers: dict[str, str]) -> list[dict]:
    """The verdicts the player gave and chose NOT to edit the old records for ("Retroactively edit
    records?" No): remembered in src/vv_log_decisions.py's file instead."""
    out = []
    for kind in kinds:
        if kind.id not in chosen:
            continue
        for rem in kind.removes:
            if rem.decision is not None and answers.get(rem.question, "") == rem.when \
                    and answers.get(rem.retro, "") == RETRO_NO:
                out.append({**rem.decision, "edited": False})
    return out


# An Arrived record's numbered heading, renumbered after a removal (the game's running count).
ARRIVED_NUMBERED = re.compile(r"^Arrived (\d+)\s*$")
# The kind id the renumbered headings are written under: not counted as records changed.
RENUMBERED = "_arrived_renumbered"


class _Doc:
    """One log file being changed: its lines as read (each keeps its own line ending), the lines
    added after them and the lines replaced -- so every byte offset of the file as read can be
    followed into the file as written (the Like and Dislike Words boundaries)."""

    def __init__(self, path: Path):
        self.path = path
        # A log of a save slot's own folder that is not there yet (a record appended to the slot's
        # own log, src/vv_save_layout.py append_target): made with the game's line endings.
        self.new = not path.exists()
        self.raw = b"" if self.new else path.read_bytes()
        self.crlf = self.new or b"\r\n" in self.raw
        parts = self.raw.decode(GAME_TEXT).split("\n")
        self.lines = [p[:-1] if p.endswith("\r") else p for p in parts]
        self.ends = ["\r" if p.endswith("\r") else "" for p in parts]
        self.inserts: dict[int, list[list]] = {}          # after -> [[rank, text, kind id]]
        self.replaced: dict[int, tuple[str, str]] = {}    # index -> (text, kind id)
        self.removed: set[int] = set()                    # line indexes taken out
        self.removes: list[tuple[int, int, str]] = []     # (start, count, kind id): the records taken out

    @property
    def changed(self) -> bool:
        return bool(self.inserts or self.replaced or self.removed)

    def _added(self, items: list[list]) -> str:
        eol = "\r\n" if self.crlf else "\n"
        return "".join(text.replace("\n", eol) + eol for _rank, text, _kind in items)

    def render(self) -> str:
        eol = "\r\n" if self.crlf else "\n"
        if self.new:
            # Every record added, in order, the village header once at the top (each record names it,
            # as one appended under another village's header would).
            out, header = [], None
            for _after, items in sorted(self.inserts.items()):
                for _rank, text, _kind in sorted(items, key=lambda item: item[0]):
                    lines = text.lstrip("\n").split("\n")
                    if lines and lines[0].startswith("Village:"):
                        if lines[0] == header:
                            lines = lines[1:]
                        header = lines[0] if lines and lines[0].startswith("Village:") else header
                    out.append(eol.join(lines) + eol)
            return "".join(out)
        out = []
        last = len(self.lines) - 1
        for i, line in enumerate(self.lines):
            items = sorted(self.inserts.get(i, []), key=lambda item: item[0])
            if i in self.removed:
                if i < last:
                    out.append(self._added(items))
                continue
            out.append(self.replaced.get(i, (line,))[0] + self.ends[i])
            if i < last:
                out.append("\n" + self._added(items))
            elif items:
                out.append("".join(eol + text.replace("\n", eol) for _rank, text, _kind in items))
        return "".join(out)

    def moved(self, boundary: int) -> int:
        """Where the byte at `boundary` of the file as read is in the file as written: every byte
        added or taken before it moves it (text added AT it is after it -- written by this build)."""
        at, shift = 0, 0
        last = len(self.lines) - 1
        for i, line in enumerate(self.lines):
            if at >= boundary:
                break
            size = len(line) + len(self.ends[i]) + (1 if i < last else 0)
            if i in self.removed:
                # A removed line takes its bytes with it; a boundary inside it lands where the next
                # kept line now starts.
                shift -= min(size, boundary - at)
            elif i in self.replaced:
                shift += len(self.replaced[i][0]) - len(line)
            at += size
            if i < last and at < boundary and i in self.inserts:
                shift += len(self._added(self.inserts[i]))
        return boundary + shift

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for items in self.inserts.values():
            for _rank, _text, kind in items:
                out[kind] = out.get(kind, 0) + 1
        added = set(out)
        # A record replaced by one added in its place (the Golden Child's Birth for its Arrived record)
        # is counted once, as added.
        for _text, kind in self.replaced.values():
            if kind != RENUMBERED and kind not in added:
                out[kind] = out.get(kind, 0) + 1
        for _start, _count, kind in self.removes:
            if kind not in added:
                out[kind] = out.get(kind, 0) + 1
        for items in self.inserts.values():          # Birth numbers given to added records
            for _rank, text, kind in items:
                if kind != "birth_numbers" and getattr(text, "numbered", 0):
                    out["birth_numbers"] = out.get("birth_numbers", 0) + text.numbered
        return out


class _Numbered(str):
    """Added text whose Birth headings were given numbers (how many, for the Repairs log)."""
    numbered = 0


def _number_births(folder: Path, game: int, slot: int, docs: dict[Path, _Doc],
                   apply: bool = False, added_only: bool = False) -> list[tuple[Path, int, int]]:
    """Every unnumbered Birth heading of this slot's village, with the number it gets: (file, line,
    number).  Counted as the exporter counts (every Birth line in the game's files, in order, any
    village); a numbered one sets the count.  With `apply`, the numbers are written into `docs`
    (their lines replaced, added records' headings numbered).

    A BIRTH NUMBER IS NEVER REPEATED (the owner, 2026-10-09).  Every number already in the game's
    files is known first; a number the count would give that is already taken -- a record added
    earlier in an already-numbered log (a Golden Child's Birth), a log with gaps or numbers out of
    order -- becomes the next unused one instead, one more than the highest, wherever the record
    sits.  Numbered records are never renumbered.

    `added_only`: number only the Birth records being added (Repair adding a Golden Child's Birth
    without "Numbers on older Birth records" ticked): into a log that has numbered Births, the next
    unused number; into one that has none, it stays "Birth" like the records around it."""
    villages = current_villages(folder, game, slot)
    found = []
    count = 0
    paths = births_files(folder, game)
    for path in paths:
        if path not in docs:
            docs[path] = _Doc(path)
    used: set[int] = set()
    for path in paths:
        doc = docs[path]
        texts = [line for i, line in enumerate(doc.lines) if i not in doc.replaced]
        texts += [text for items in doc.inserts.values() for _rank, item, _kind in items
                  for text in item.split("\n")]
        texts += [text for text, _kind in doc.replaced.values()]
        for text in texts:
            m = BIRTH_HEAD.match(text)
            if m and m.group(1) is not None:
                used.add(int(m.group(1)))

    def take(candidate: int) -> int:
        if candidate in used or candidate <= 0:
            candidate = max(used) + 1
        used.add(candidate)
        return candidate

    for path in paths:
        doc = docs[path]
        owner: dict[int, Block] = {}
        for b in blocks(path, doc.lines):
            for i in range(b.start, b.start + len(b.lines)):
                owner[i] = b
        for i, line in enumerate(doc.lines):
            ours = i in owner and owner[i].of(slot, game, villages)
            m = BIRTH_HEAD.match(line)
            if m:
                if m.group(1) is not None:
                    count = int(m.group(1))
                elif added_only or not ours:
                    count += 1
                else:
                    count = take(count + 1)
                    found.append((path, i, count))
                    if apply:
                        doc.replaced[i] = (f"Birth {count}", "birth_numbers")
            for item in sorted(doc.inserts.get(i, []), key=lambda it: it[0]):
                sub = item[1].split("\n")
                given = 0
                for k, text in enumerate(sub):
                    m = BIRTH_HEAD.match(text)
                    if not m:
                        continue
                    if m.group(1) is not None:
                        count = int(m.group(1))
                    elif not ours or (added_only and not used):
                        count += 1
                    else:
                        count = take(max(used) + 1 if added_only else count + 1)
                        if apply:
                            sub[k] = f"Birth {count}"
                            given += 1
                if given:
                    item[1] = _Numbered("\n".join(sub))
                    item[1].numbered = given
    return found


def _move_boundaries(folder: Path, doc: _Doc) -> None:
    """The file's Like and Dislike Words boundary, moved with the bytes before it
    (native/shared/log_words.h): in every boundary file that records one (both are read, and the
    smaller taken), a new last line.  No boundary recorded, or 0, needs nothing."""
    named = GAME_IN_NAME.search(doc.path.name)
    if named:
        tools.move_word_boundary(folder, doc.path, int(named.group(1)), doc.moved)


def _replace_file(path: Path, data: bytes, backup: Path | None) -> None:
    """Every file a repair here writes: the file copied to `backup` first (None: a new file, its folder made),
    `data` written through a temporary file, which is removed on a failure."""
    temporary = path.with_name(path.name + ".tmp")
    try:
        if backup is None:
            path.parent.mkdir(parents=True, exist_ok=True)
        else:
            with open(path, "rb") as source, open(backup, "xb") as copy:
                copy.write(source.read())
        temporary.write_bytes(data)
        os.replace(temporary, path)
    except OSError:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def apply(folder: Path, kinds: list[Kind], chosen: set[str],
          answers: dict[str, str]) -> dict[str, list[tools.WordFix]]:
    """Add the chosen kinds' lines, every file in one pass (the plan's line numbers are the
    file's as read), then the Birth numbers when chosen.  Each file is copied first, into
    Data\\Copies Made Before Repairs (never replacing a copy), rewritten through a temporary file,
    and its Like and Dislike Words boundary moved with the bytes added before it.  Returns, per
    kind, the files it added lines to."""
    folder = Path(folder)
    done: dict[str, list[tools.WordFix]] = {}
    docs: dict[Path, _Doc] = {}
    for path, adds in resolve(kinds, chosen, answers).items():
        doc = docs.setdefault(path, _Doc(path))
        for after, rank, line, kind_id in sorted(set(adds), key=lambda a: (a[0], a[1])):
            doc.inserts.setdefault(after, []).append([rank, line, kind_id])
    # Records MOVED to another save's log (src/vv_misfiled_records.py) each carry the separation and the
    # destination's village header: kept on the first record the player chose to move, taken off the rest
    # (Codex, #659: kept on the first one PLANNED, a declined first record left a new log with no header).
    # One lead per file across every kind that appends there (the Changes between saves and the Origins changes
    # backfills, 2026-12-06, both append to a slot's own Births and Conceptions log under one header).
    leads: dict[tuple, set[str]] = {}
    for kind in kinds:
        if kind.id in chosen:
            for target, lead in (kind.context.get("leads") or {}).items():
                if lead and target in docs:
                    leads.setdefault((target, lead), set()).add(kind.id)
    for (target, lead), ids in leads.items():
        first = True
        for after in sorted(docs[target].inserts):
            for item in sorted(docs[target].inserts[after], key=lambda it: it[0]):
                if item[2] in ids and item[1].startswith(lead):
                    if not first:
                        item[1] = item[1][len(lead):]
                    first = False
    # Records the player chose to take out (a backfilled Arrived record of a villager born here), then
    # every later "Arrived <n>" in the game's Births and Conceptions files renumbered, so the running
    # count the game continues from stays whole.
    removing = resolve_removes(kinds, chosen, answers)
    removed_by: dict[int, str] = {}
    for path, removes in removing.items():
        doc = docs.setdefault(path, _Doc(path))
        for start, count, kind_id in removes:
            doc.removes.append((start, count, kind_id))
            doc.removed.update(range(start, start + count))
            # An Unaccounted record's number is not the Arrived records' running count: taking one out
            # renumbers nothing (the exporter numbers on above the highest, native/parentage_export).
            # Nor does a record MOVED to another save's log (src/vv_misfiled_records.py): it keeps its
            # number there.
            if kind_id not in ("false_unaccounted", "misfiled") and (m := GAME_IN_NAME.search(path.name)):
                removed_by[int(m.group(1))] = kind_id
    # Lines put right where they are (a repeated "Death <n>" or "Repair <n>" heading): decided, or only
    # on the answers they name (a contradiction's resolution and "Yes").
    for kind in kinds:
        if kind.id in chosen:
            for rpath, index, new_text, *needs in kind.replaces:
                if all(answers.get(q, "") == a for q, a in (needs[0] if needs else ())):
                    docs.setdefault(rpath, _Doc(rpath)).replaced[index] = (new_text, kind.id)
    for game_number in sorted(removed_by):
        arrived = 0
        # The shared folder's only: a save slot's own folder holds numbers the game gave after every
        # folder's highest (src/vv_save_layout.py), so a gap there never makes the next number repeat
        # one, and renumbering it in sequence would mix the slots' interleaved numbers.
        for path in births_files(folder, game_number):
            if layout.is_slot_folder(path):
                continue
            doc = docs.setdefault(path, _Doc(path))
            for i, line in enumerate(doc.lines):
                if i in doc.removed or not ARRIVED_NUMBERED.match(line):
                    continue
                arrived += 1
                if line.strip() != f"Arrived {arrived}":
                    doc.replaced[i] = (f"Arrived {arrived}", RENUMBERED)
    # Birth numbers: every older record when chosen; otherwise only the Births being added (a Golden
    # Child's), which take the next unused number in a log that has numbered Births -- a Birth number
    # is never repeated.
    numbering = [k for k in kinds if k.id == "birth_numbers" and k.id in chosen and k.context]
    adding = [k for k in kinds if k.id == "golden" and k.id in chosen and k.context and k.inserts]
    if numbering:
        _number_births(folder, numbering[0].context["game"], numbering[0].context["slot"], docs, apply=True)
    elif adding:
        _number_births(folder, adding[0].context["game"], adding[0].context["slot"], docs, apply=True,
                       added_only=True)
    written = 0
    # A record MOVED to another save's log (src/vv_misfiled_records.py) is taken out of the wrong log only
    # once its new log is written: every file a move takes a record out of is written last, so a failure
    # before it leaves the record where it was (a copy in both is put right by the next Repair; one in
    # neither could not be).
    ordered = sorted(docs.items(), key=lambda item: any(kind == "misfiled" for _s, _c, kind in item[1].removes))
    for path, doc in ordered:
        if not doc.changed:
            continue
        text = doc.render()
        backup = None if doc.new else tools._word_backup(folder, path)
        try:
            _replace_file(path, text.encode(GAME_TEXT), backup)
            if backup is None:
                tools.new_log_words(folder, path)
            else:
                _move_boundaries(folder, doc)
        except OSError as exc:
            raise tools.LogToolError(f"{path.name} could not be given its added lines ({exc}). "
                                     f"{written} log file(s) were given them before it.") from exc
        written += 1
        counts = doc.counts()
        if not counts and any(kind == RENUMBERED for _text, kind in doc.replaced.values()):
            # Only renumbered: listed under the removal that caused it.
            counts = {kind_id: 0 for kind_id in sorted(set(removed_by.values()))}
        for kind_id, count in sorted(counts.items()):
            done.setdefault(kind_id, []).append(tools.WordFix(str(path.relative_to(folder)), count,
                                                              backup.name if backup else "(a new file)"))
    # The Golden Child's grave marked as his in the Graves file (plan_apprentice, _golden_child_plan): copied
    # first like every repaired file, written through a temporary file, only while it is as it was planned.
    for kind in kinds:
        if kind.id not in chosen:
            continue
        for path, original, updated in kind.context.get("golden_marks") or ():
            now = path.read_bytes() if path.is_file() else None
            if now != original:
                raise tools.LogToolError(f"{path.name} changed since it was checked, so the Golden Child's grave "
                                         f"was not marked; {written} log file(s) were repaired before it.")
            backup = None if original is None else tools._word_backup(folder, path)
            try:
                _replace_file(path, updated, backup)
            except OSError as exc:
                raise tools.LogToolError(f"{path.name} could not be given the Golden Child's mark ({exc}).") from exc
            done.setdefault(kind.id, []).append(tools.WordFix(str(path.relative_to(folder)), 1,
                                                              backup.name if backup else "(a new file)"))
    # New Believers: the graves at the Shrine to the Ancestors the player chose for Heathens gone with no record
    # (src/vv_missing_deaths.py), after their records are in.
    for kind in kinds:
        if kind.id in chosen and kind.context.get("shrine"):
            import vv_missing_deaths
            added, copy = vv_missing_deaths.write_shrine(folder, kind, answers)
            if added:
                shrine = kind.context["shrine"]["path"]
                done.setdefault(kind.id, []).append(tools.WordFix(str(Path(shrine).relative_to(folder)), added, copy))
    return done
