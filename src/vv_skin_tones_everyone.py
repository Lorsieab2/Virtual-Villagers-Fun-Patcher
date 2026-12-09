"""The Skin Tones window: a skin tone for everyone who ever lived in the village (all five games).

The owner, 2026-12-08, asked "Are there settings to give everyone who ever existed in the village skin tones?" and
said yes to a window like Virtual Families' Skin Tones window; "everyone gets whatever skin tone they're set to",
"babies born with the default tone should have the default tone as babies", "Yes everyone gets skin tones"
(Heathens too).

WHO IS LISTED.  Everyone the Family Tree knows (vv_genealogy.load_village, the names as the save and the logs write
them): the living (New Believers' Heathens too: they are records of the same villager table), and the dead, the
departed and the disappeared the save's graves, the Revive snapshots and the Village History, Births and Deaths logs
name.  Each by generation (the Family Tree's: 1 is the founders).

WHERE A TONE IS KEPT -- always where "VVFP Skin Tones.dll" finds that person, and only in the patcher's own Skin
Tones files (src/vv_skin_tones.py):
  * the living: the save's "Skin Tones - Save <S>.dat", by the Head Looks' store's identity (name, sex and the
    parents' names; A New Home: name, sex and family; vv_last_names._store_identity): an entry the DLL keeps for
    them is changed in place, and one it has not made yet is made the way the DLL makes it (the identity, the tone,
    the tone as the birth tone), at an empty place of the table; the DLL moves it to their record when it loads
    the village.  Someone whose looks changed is still found: the identity holds no looks.
  * everyone else: "Skin Tones - Save <S> - Departed.dat", by name, head, body and age at death, the way the DLL
    looks up a grave, a parent's figure, Show Parents and Revive (vv_skin_tones.departed_tone).  It wins over the
    tone a Revive snapshot keeps, and the Family Tree reads it too.

NEVER GUESSED.  Anyone who can not be matched safely is shown grayed out with the reason: two living villagers of one
identity, two entries for one person, someone else of the same name and looks, looks not known, a name longer than
the game keeps, the file of another village or none yet (the Skin Tones patch has not seen the village).

THE WHOLE GENERATION.  Set gives everyone of the generation one tone, Random each their own; a tone the player chose
for one person by hand in the window is never changed by either.

APPLY.  Nothing is written until Apply: the game must be closed, the files must be as the window read them, the save
folder is backed up "(before skin tones)", each file is swapped in and read back, and each change is an "Appearance
changed" record in the slot's Births and Conceptions log ("Changed by: Skin Tones window"; a first tone's old tone
"(none)")."""
from __future__ import annotations

import os
import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import vv_skin_tones as st
from vv_game_text import GAME_TEXT

BACKUP_LABEL = "(before skin tones)"
CHANGED_BY = "Skin Tones window"
NONE_LOGGED = "(none)"
RANDOM = -1                                     # plan_generation's "each their own random tone"

NOT_KEPT_YET = ("The Skin Tones patch has not kept this village's tones yet. Play this save once with the Skin "
                "Tones patch on, then come back.")
OTHER_VILLAGE = "The Skin Tones file in this save's folder belongs to another village."
SHARED_IDENTITY = ("Another living villager has the same name, sex and parents, so the Skin Tones patch can not "
                   "tell them apart.")
TWO_ENTRIES = "The Skin Tones file holds two tones for them, so which one is theirs can not be told."
FILE_FULL = "The Skin Tones file has no room left for another villager."
SAME_LOOKS = "Someone else has the same name and looks, so the game can not tell them apart."
LOOKS_UNKNOWN = "Their head and body are not known from the save or the logs."
NAME_TOO_LONG = "Their name is longer than the game keeps, so the game's own copy of it is not known."
DEPARTED_FULL = "The file of the departed has no room left."


class SkinTonesError(Exception):
    """Nothing was changed; the message says why."""


class FilesChanged(SkinTonesError):
    """The Skin Tones files changed after the window read them."""


@dataclass
class Entry:
    """One person of the window."""
    pid: int
    name: str
    sex: str
    generation: int
    status: str                         # "Living", "Living (Heathen)", "Died", "Disappeared", "Left", "Gone"
    tone: int                           # the tone kept now: 0 none yet, 1..TONE_COUNT, TONE_GAMES_OWN
    living: bool
    reason: str = ""                    # why they can not be given a tone ("" they can)
    identity: int = 0                   # living: the store's identity
    index: int = -1                     # living: the place in the Skin Tones file (-1: none)
    created: bool = False               # living: the place is an empty one, made for them
    key: tuple = ()                     # departed: (name bytes, age, head, body)
    head: int | None = None
    body: int | None = None
    birth: int = 0                      # the birth tone kept (0 none)
    sex_code: int = 0

    @property
    def settable(self) -> bool:
        return not self.reason


@dataclass
class People:
    """Everyone of one save, and the files as read (Apply refuses when either changed)."""
    folder: Path
    game: int
    slot: int
    tribe: str
    entries: list[Entry]
    main: bytes | None                  # "Skin Tones - Save <S>.dat" as read (None: not there)
    departed: bytes | None              # "... - Departed.dat" as read (None: not there)
    notes: list[str] = field(default_factory=list)

    def generations(self) -> list[int]:
        return sorted({e.generation for e in self.entries})

    def of_generation(self, generation: int) -> list[Entry]:
        return [e for e in self.entries if e.generation == generation]

    def by_pid(self) -> dict[int, Entry]:
        return {e.pid: e for e in self.entries}


def main_path(folder: Path, slot: int) -> Path:
    import vv_last_names as ln
    return ln._data_file(Path(folder), st.FOLDER, f"{st.FOLDER} - Save {slot}.dat")


def departed_path(folder: Path, slot: int) -> Path:
    import vv_last_names as ln
    return ln._data_file(Path(folder), st.FOLDER, st.departed_name(slot))


def _read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _status(p) -> str:
    if p.alive:
        return "Living (Heathen)" if getattr(p, "heathen", False) else "Living"
    return {"died": "Died", "disappeared": "Disappeared", "left": "Left"}.get(p.gone, "Gone")


def _same_village(roster, mine: list[int]) -> bool:
    """head_look_store.inc hl_same_village: a STRICT majority of the smaller roster shared."""
    filed = [x for x in roster if x]
    living = set(mine)
    need = min(len(filed), len(mine))
    return need > 0 and sum(1 for x in filed if x in living) >= need // 2 + 1


def load(folder: Path, game: int, slot: int) -> People:
    """Everyone of the save in slot `slot`, read only."""
    import vv_genealogy as gen
    import vv_last_names as ln
    folder = Path(folder)
    village = gen.load_village(folder, game, slot, full_names=False)
    data = ln.save_path(folder, game, slot).read_bytes()
    f = ln.FIELDS[game]
    main = _read(main_path(folder, slot))
    departed = _read(departed_path(folder, slot))
    notes: list[str] = []
    people = [p for p in village.villagers()]
    living = [p for p in people if p.alive and getattr(p, "save_at", None) is not None]
    identity = {p.id: ln._store_identity(game, data, p.save_at, f) for p in living}
    shared: dict[int, int] = {}
    for ident in identity.values():
        shared[ident] = shared.get(ident, 0) + 1
    table = None
    living_reason = NOT_KEPT_YET
    if main is not None:
        try:
            file_game, roster, ids, values, births = st.unpack(main)
        except ValueError:
            living_reason = NOT_KEPT_YET
        else:
            if file_game != game:
                living_reason = OTHER_VILLAGE
            elif not _same_village(roster, list(identity.values())):
                living_reason = OTHER_VILLAGE
            else:
                table = (roster, ids, values, births)
                living_reason = ""
    gone_entries: list[st.Departed] = []
    if departed is not None:
        try:
            file_game, gone_entries = st.unpack_departed(departed)
            if file_game != game:
                gone_entries = []
                notes.append("The file of the departed's tones is another game's; it is left as it is and replaced "
                             "on Apply.")
        except ValueError:
            gone_entries = []
            notes.append("The file of the departed's tones could not be read; it is replaced on Apply.")
    looks: dict[tuple, int] = {}
    for p in people:
        looks[(p.name, p.head, p.body)] = looks.get((p.name, p.head, p.body), 0) + 1
    cap = f.name_cap - 1
    taken: set[int] = set()
    out: list[Entry] = []
    for p in sorted(people, key=lambda q: (q.generation, q.order_key())):
        sex = p.sex or "Unknown"
        e = Entry(p.id, p.name, sex, p.generation, _status(p), 0, p.alive, head=p.head, body=p.body,
                  sex_code={"Male": 1, "Female": 2}.get(p.sex or "", 0))
        out.append(e)
        if p.alive:
            if p.id not in identity:
                e.reason = "Their record in the save could not be found."
                continue
            e.identity = identity[p.id]
            if living_reason:
                e.reason = living_reason
                continue
            if shared[e.identity] > 1:
                e.reason = SHARED_IDENTITY
                continue
            roster, ids, values, births = table
            kept = [k for k in range(len(ids)) if ids[k] == e.identity and values[k] != 0]
            if len(kept) > 1:
                e.reason = TWO_ENTRIES
                continue
            if kept:
                e.index = kept[0]
                e.tone = values[e.index] & 0x0F
                e.birth = births[e.index]
            else:
                free = [k for k in range(len(ids)) if roster[k] == e.identity and values[k] == 0 and k not in taken]
                free = free or [k for k in range(len(ids)) if roster[k] == 0 and ids[k] == 0 and values[k] == 0
                                and births[k] == 0 and k not in taken]
                if not free:
                    e.reason = FILE_FULL
                    continue
                e.index, e.created = free[0], True
            taken.add(e.index)
            continue
        try:
            name = p.name.encode(GAME_TEXT)
        except UnicodeEncodeError:
            name = b""
        if p.head is None or p.body is None:
            e.reason = LOOKS_UNKNOWN
        elif not name or len(name) > cap:
            e.reason = NAME_TOO_LONG
        elif looks[(p.name, p.head, p.body)] > 1:
            e.reason = SAME_LOOKS
        if e.reason:
            e.tone = p.skin_tone if st.is_tone(p.skin_tone) else 0
            continue
        age = p.age if p.gone == "died" and p.age is not None and p.age > 0 else -1
        e.key = (name, age, p.head, p.body)
        found = st.departed_tone(gone_entries, name, age, p.head, p.body)
        e.tone = found or (p.skin_tone if st.is_tone(p.skin_tone) else 0)
        mine = [g for g in gone_entries if (g.name, g.age, g.head, g.body) == e.key]
        e.birth = mine[-1].birth if mine else 0
    return People(folder, game, slot, village.tribe, out, main, departed, notes)


def plan_generation(people: People, generation: int, tone: int, hand_set: set[int],
                    rng: random.Random | None = None) -> dict[int, int]:
    """The tones a whole-generation Set (`tone`) or Random (RANDOM) gives: {pid: tone} for everyone of the
    generation who can be given one, but never anyone in `hand_set` (chosen by hand in the window)."""
    if tone != RANDOM and not st.is_tone(tone):
        raise ValueError(f"not a tone: {tone!r}")
    rng = rng or random.Random()
    out = {}
    for e in people.of_generation(generation):
        if e.settable and e.pid not in hand_set:
            out[e.pid] = st.tone_at(people.game, rng.randrange(st.SCALE) + 1) if tone == RANDOM else tone
    return out


def random_tone(game: int, rng: random.Random | None = None) -> int:
    """Any of the game's eleven tones, each as likely (a person's own Random button)."""
    return st.tone_at(game, (rng or random.Random()).randrange(st.SCALE) + 1)


@dataclass
class Applied:
    changed: list[tuple[Entry, int, int]]       # (who, old tone, new tone)
    backup: Path | None
    log: Path | None


def _write(path: Path, data: bytes) -> None:
    """Through a temporary file, put in place, read back."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex[:12]}.vvfp-tmp")
    with open(temporary, "xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)
    if path.read_bytes() != data:
        raise OSError(f"{path.name} did not read back as written")


def new_files(people: People, changes: dict[int, int]) -> tuple[bytes | None, bytes | None]:
    """The two files' bytes after `changes` ({pid: tone}); None for a file left as it is."""
    by = people.by_pid()
    main = departed = None
    living = [(by[pid], tone) for pid, tone in changes.items() if by[pid].living]
    gone = [(by[pid], tone) for pid, tone in changes.items() if not by[pid].living]
    for e, tone in living + gone:
        if not e.settable or not st.is_tone(tone):
            raise SkinTonesError(f"{e.name} can not be given that tone. Nothing was changed.")
    if living:
        game, roster, ids, values, births = st.unpack(people.main)
        roster, ids, values, births = list(roster), list(ids), list(values), list(births)
        for e, tone in living:
            k = e.index
            if e.created:
                if values[k] != 0 or (ids[k] not in (0, e.identity)):
                    raise FilesChanged("The Skin Tones file changed after this window read it. Nothing was changed.")
                ids[k] = e.identity
                births[k] = tone if 1 <= tone <= st.TONE_COUNT else 0
                values[k] = tone
            else:
                values[k] = (values[k] & 0xF0) | tone
                if births[k] == 0 and 1 <= tone <= st.TONE_COUNT:
                    births[k] = tone        # as the DLL's st_keep: a first tone is the birth tone too
        main = st.pack(game, roster, ids, values, births)
    if gone:
        entries: list[st.Departed] = []
        if people.departed is not None:
            try:
                file_game, entries = st.unpack_departed(people.departed)
                if file_game != people.game:
                    entries = []
            except ValueError:
                entries = []
        for e, tone in gone:
            name, age, head, body = e.key
            birth = e.birth or (tone if 1 <= tone <= st.TONE_COUNT else 0)
            entries = [g for g in entries if (g.name, g.age, g.head, g.body) != e.key]
            entries.append(st.Departed(name, age, head, body, tone, birth, e.sex_code))
        if len(entries) > st.DEPARTED_MAX:
            raise SkinTonesError(DEPARTED_FULL + " Nothing was changed.")
        departed = st.pack_departed(people.game, entries)
    return main, departed


def _log_kind(people: People, changed: list[tuple[Entry, int, int]]):
    """The "Appearance changed" records, one per change, at the end of the slot's own Births and Conceptions
    log (vv_log_additions.plan_appearance's place and shape)."""
    import vv_log_additions as additions
    import vv_save_layout as layout
    checker = additions.tools.load_checker()
    folder, game, slot = people.folder, people.game, people.slot
    villages = additions.current_villages(folder, game, slot)
    current = additions.births_files(folder, game)
    older = [path for path in checker.log_files(folder) if "Births and Conceptions" in path.name
             and path not in current and f"Virtual Villagers {game} " in path.name]
    every = []
    for path in older + current:
        every += [b for b in additions.blocks(path) if b.of(slot, game, villages)]
    header = every[-1].village if every else f"Village: {people.tribe or 'Tribe'} (Save {slot})"
    target = layout.append_target(folder, "Births and Conceptions",
                                  f"Virtual Villagers {game} Births and Conceptions Log", slot, "Conception ")
    anchor, lead = additions._append_point(target, slot, game, villages, header)
    kind = additions.Kind("skin_tones_window", "Skin Tones window")
    for n, (e, was, now) in enumerate(changed):
        head = "" if e.head is None else e.head
        body = "" if e.body is None else e.body
        old = st.logged_name(was) or NONE_LOGGED
        record = "\n".join(["Appearance changed", f"  Name: {e.name}", f"  Old head: {head}", f"  Old body: {body}",
                            f"  New head: {head}", f"  New body: {body}", f"  Old {st.LOG_WORD}: {old}",
                            f"  New {st.LOG_WORD}: {st.logged_name(now)}", f"  Changed by: {CHANGED_BY}"]) + "\n"
        kind.inserts.append(additions.Insert(target, anchor, n, line=(lead if n == 0 else "") + record))
    return kind, target


def apply(people: People, changes: dict[int, int], processes=None, now: datetime | None = None) -> Applied:
    """Keep `changes` ({pid: tone}): only a real change is kept; see the module's APPLY."""
    import vv_last_names as ln
    import vv_log_additions as additions
    import vv_save_backup
    by = people.by_pid()
    changed = [(by[pid], by[pid].tone, tone) for pid, tone in sorted(changes.items(), key=lambda kv: kv[0])
               if tone != by[pid].tone]
    if not changed:
        return Applied([], None, None)
    controller = processes if processes is not None else vv_save_backup.WindowsProcesses()
    try:
        ln.tools._refuse_if_running(people.folder, controller)
    except ln.tools.GameRunning as exc:
        raise SkinTonesError(str(exc).replace("Repair Saves & Logs never", "The Skin Tones window never")) from exc
    except ln.tools.LogToolError as exc:
        raise SkinTonesError(str(exc)) from exc
    if _read(main_path(people.folder, people.slot)) != people.main \
            or _read(departed_path(people.folder, people.slot)) != people.departed:
        raise FilesChanged("The Skin Tones files changed after this window read them (was the game played?). "
                           "Nothing was changed. Close this window and open it again.")
    main, departed = new_files(people, {e.pid: now_ for e, _was, now_ in changed})
    kind, target = _log_kind(people, changed)
    try:
        backup = vv_save_backup.copy_save_folder(people.folder, now or datetime.now(), suffix=BACKUP_LABEL)
    except (OSError, vv_save_backup.BackupError) as exc:
        raise SkinTonesError(f"The save folder could not be backed up first ({exc}). Nothing was changed.") from exc
    written: list[tuple[Path, bytes | None]] = []
    try:
        for path, data, was in ((main_path(people.folder, people.slot), main, people.main),
                                (departed_path(people.folder, people.slot), departed, people.departed)):
            if data is not None:
                written.append((path, was))
                _write(path, data)
    except OSError as exc:
        for path, was in written:
            try:
                if was is None:
                    path.unlink(missing_ok=True)
                else:
                    _write(path, was)
            except OSError:
                pass
        raise SkinTonesError(f"The Skin Tones files could not be written ({exc}). They were put back; nothing was "
                             "changed.") from exc
    additions.apply(people.folder, [kind], {kind.id}, {})
    for e, _was, tone in changed:
        e.tone = tone
    return Applied(changed, backup.backup_folder, target)
