"""Every villager who left with no Death or Disappeared record can be revived too, all five games.

The owner, 2026-12-06: "every villager heathen of believer needs to be logged so Revive works!!!!!! all 5 games".

A villager the save-time reconciliation finds gone with no record ("VVFP Cause of Death.dll" cod_roster.inc) gets an
"Unaccounted <n>" record, "Left the village with no Death or Disappeared record".  Before this, that record was all:
no Revive snapshot, and Revive's list (native/vvfp_story_upgrades/story_revive.inc) read only the Deaths log, so they
could never come back.  Now:

  * the reconciliation also keeps their Revive snapshot, built from the same roster data (cod_revive.inc
    revive_note_unaccounted): source VV_RS_FROM_SAVE, only the identity exact, the time of the save they were last
    in; it is written to the slot's snapshot file at that save;
  * Revive reads the Unaccounted Villagers log after the Deaths log and lists each such villager once ("last seen
    at"), never one a Death or Disappeared record already lists, and never an "Arrived" or "Back in the village"
    record;
  * a real capture of the same person (VV_RS_CAPTURED) always beats the roster's fallback.

The Cause of Death half runs each stock executable's own save hook with the test build (tests/test_cause_of_death.py);
the Revive half runs the Story companion's test build beside each executable (tests/test_story_revive_from_graves.py).
"""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src"))

import vv_revive_backfill as rb  # noqa: E402

try:
    from test_cause_of_death import LATER, STACK, STOCK, TEST_DLL, UNACCOUNTED, V1, V2, later, vv1, vv2
    HAVE_COD = TEST_DLL.is_file()
except Exception:  # pragma: no cover - environment dependent
    HAVE_COD = False

from test_story_revive_from_graves import (  # noqa: E402
    GAMES,
    Revive,
    Snap,
    ana_death,
    death,
    emulated,
    gone,
    have_stock,
)

LEFT = "Left the village with no Death or Disappeared record"
ARRIVED = "Arrived with no Birth record or known arrival"
SAVED_AT = 134040000000000000            # the harness's GetLocalTime as a FILETIME (test_cause_of_death.Game)
LATER_SAVES = {"vv3": 0x427D71, "vv4": 0x41F13F, "vv5": 0x4245FF}


def unaccounted(number, name, age, sex, head, body, likes="ants, turnips", dislikes="the ocean", what=LEFT):
    """An Unaccounted record as cod_roster.inc roster_log and the exporter's detail 2 write it."""
    return (f"Unaccounted {number}\n  Name: {name}\n  What: {what}\n  Age: {age}\n  Sex: {sex}\n  Health: 40\n"
            f"  Head: {head}\n  Body: {body}\n  Likes: {likes}\n  Dislikes: {dislikes}\n  Record: 9\n"
            f"  Last seen: 2026-12-05 10:00:00\n  Found: 2026-12-06 10:00:00\n\n")


# ---- Cause of Death: the snapshot at the save ---------------------------------------------------------------------

class _Saves:
    """Each game's village with two villagers saved, then one of them gone with no record and saved again."""

    def __init__(self, game: str):
        self.game, self.n = game, int(game[-1])
        if game == "vv1":
            self.g, self.w = vv1()
        elif game == "vv2":
            self.g, self.w = vv2()
        else:
            self.g, self.w = later(game)
        p = self.g.p
        # The roster's local time to UTC: the harness's clock is UTC (a fixed offset would do as well).
        p.api_handlers["LocalFileTimeToFileTime"] = lambda q: (q.write(q.arg(1), q.read(q.arg(0), 8)) or 1, 8)

    def present_offset(self) -> int:
        return {"vv1": V1, "vv2": V2}.get(self.game, LATER.get(self.game, {}))["present"]

    def save(self, slot: int = 1) -> None:
        g = self.g
        if self.game == "vv1":
            esp = STACK
            for k in range(3):
                g.p.put32(esp + 4 * k, 0)
            g.p.put32(esp + 0x20C, 0x0D000000)
            g.p.put32(esp + 0x214, 0xABDC)
            g.p.put32(esp + 0x218, slot)
            g.p.set_reg("esp", esp)
            g.p.set_reg("ebx", 1)
            g.p.run(0x40322A, 0x0D000000)
        elif self.game == "vv2":
            g.saved_epilogue(0x424BF8, slot, 1)
        else:
            g.saved_epilogue(LATER_SAVES[self.game], slot, 1)

    def snapshots(self, slot: int = 1):
        tail = f"\\Virtual Villagers {self.n} Revive Snapshots - Save {slot}.dat"
        names = [n for n in self.g.files if n.endswith(tail)]
        return rb.parse(bytes(self.g.files[names[0]]), self.n) if names else None

    def pending(self, slot: int = 1) -> int:
        return self.g.p.export("VvfpCauseReviveSnapshots", self.n, slot, 0, 0)


@unittest.skipUnless(HAVE_COD, "the Cause of Death test build is not built")
class SnapshotAtTheSaveTests(unittest.TestCase):
    def games(self):
        for game in ("vv1", "vv2", "vv3", "vv4", "vv5"):
            if STOCK[game].is_file():
                yield game

    def test_one_who_left_with_no_record_gets_a_snapshot_from_the_last_save(self):
        for game in self.games():
            with self.subTest(game=game):
                s = _Saves(game)
                s.w.villager(3, "Stays", 600, 80)
                s.w.villager(4, "Leaver", 700, 80)
                s.save()                                       # the first roster: nothing to reconcile
                self.assertEqual(s.g.of_kind(UNACCOUNTED), [])
                self.assertIsNone(s.snapshots())
                record = bytes(s.g.p.read(s.w.record(4), 0x2F44 if game == "vv5" else 0x3D8 if game == "vv1"
                                          else {"vv2": 0x900, "vv3": 0x1F8C, "vv4": 0x2E3C}[game]))
                s.g.p.write(s.w.record(4) + s.present_offset(), b"\x00")   # gone, nothing reported
                s.save()
                left = [e for e in s.g.of_kind(UNACCOUNTED) if e["What"] == LEFT]
                self.assertEqual(len(left), 1)
                snaps = s.snapshots()
                self.assertIsNotNone(snaps, "the slot's snapshot file is written at that save")
                self.assertEqual(len(snaps), 1)
                snap = snaps[0]
                self.assertEqual((snap.source, snap.exact), (rb.FROM_SAVE, rb.EXACT_IDENTITY))
                self.assertEqual(snap.when, SAVED_AT)
                # Byte for byte the villager's saved windows as the last save held them.
                want = b"".join(record[off:off + size] for off, size in rb.SAVED[s.n])
                self.assertEqual(snap.data, want)
                self.assertEqual(snap.identity()[0], "Leaver")
                self.assertEqual(snap.age(), 700)
                self.assertEqual(s.pending(), 0, "written, so none still pending")

    def test_an_arrival_and_one_still_here_get_none(self):
        for game in self.games():
            with self.subTest(game=game):
                s = _Saves(game)
                s.w.villager(3, "Stays", 600, 80)
                s.save()
                s.w.villager(5, "Stranger", 600, 80)            # arrived unreported: an Unaccounted "Arrived"
                s.save()
                self.assertEqual([e["What"] for e in s.g.of_kind(UNACCOUNTED)], [ARRIVED])
                self.assertIsNone(s.snapshots())
                self.assertEqual(s.pending(), 0)


# ---- Revive: listed, once, and back from the snapshot --------------------------------------------------------------

def from_save(snap: Snap, r: Revive) -> bytes:
    """`snap`'s saved windows as revive_note_unaccounted keeps them: VV_RS_FROM_SAVE, the identity exact."""
    n = r.v.L["n"]
    data = snap.entry[rb.ENTRY_HEAD.size:rb.ENTRY_HEAD.size + sum(size for _o, size in rb.SAVED[n])]
    return rb.Snapshot(n, data, rb.FROM_SAVE, rb.EXACT_IDENTITY, SAVED_AT).pack()


def snapshot_file(r: Revive, entries: list[bytes]) -> None:
    data = struct.pack("<4I", rb.MAGIC, rb.VERSION, r.v.L["n"], len(entries)) + b"".join(entries)
    at = r.p.alloc(len(data) + 16)
    r.p.write(at, data)
    r.p.export("VvfpStoryProbeReviveSnapshotFile", at, len(data))


def same(r: Revive, made: int, snap: Snap) -> list[str]:
    rec = r.v.record(made)
    wrong = []
    for off, want in snap.kept.items():
        got = bytes(r.p.read(rec + off, len(want)))
        wrong += [hex(off + k) for k in range(len(want)) if got[k] != want[k]]
    return wrong


@emulated
class ReviveListTests(unittest.TestCase):
    def _each(self):
        for game in GAMES:
            if have_stock(game):
                yield game, Revive(game)

    def test_one_who_left_with_no_record_is_listed_and_comes_back_from_the_save(self):
        for game, r in self._each():
            with self.subTest(game=game):
                snap = Snap(r, 9, age=1300)
                snap.gone()
                snapshot_file(r, [from_save(snap, r)])
                self.assertEqual(r.load(unaccounted(4, "Ana Rua", 1300, "Female", 5, 6)), 1)
                _who, line, details = r.row(0)
                self.assertEqual(line, "Ana Rua, female, last seen at 65")
                for want in ("Age when last seen at a save: 65 years (1300 age units)", "Record: Unaccounted 4",
                             f"What: {LEFT}", "Kept from the last save they were in",
                             "Comes back as this same person at age 5."):
                    self.assertIn(want, details)
                self.assertNotIn("Repair Saves & Logs", details)
                self.assertEqual(r.state(0), (1, -1))           # listed, no grave
                self.assertEqual(r.p.export("VvfpStoryProbeReviveSnapshotOf", 0), 1)
                answer, made = r.buy(0)
                self.assertEqual((answer, r.p.export("VvfpStoryProbeReviveRestored")), (1, 1))
                self.assertEqual(same(r, made, snap), [], "persistent bytes not the villager's own")

    def test_with_no_snapshot_they_are_still_listed_from_the_log(self):
        for game, r in self._each():
            with self.subTest(game=game):
                snapshot_file(r, [])
                self.assertEqual(r.load(unaccounted(4, "Ana Rua", 1300, "Female", 5, 6)), 1)
                self.assertIn("From the logs only", r.row(0)[2])
                answer, made = r.buy(0)
                self.assertEqual(answer, 1)
                self.assertEqual(r.v.name(made), "Ana Rua")

    def test_never_listed_twice_with_a_death_or_disappeared_record(self):
        for game, r in self._each():
            with self.subTest(game=game):
                snapshot_file(r, [])
                # Died later (the Death record is newer in life than the save she was last seen in).
                self.assertEqual(r.load(ana_death(1400) + unaccounted(4, "Ana Rua", 1300, "Female", 5, 6)), 1)
                self.assertIn("Death record: Death 1", r.row(0)[2])
                # Vanished.
                text = gone("Kai Moana", 500, "Male", 11, 12) + unaccounted(
                    5, "Kai Moana", 480, "Male", 11, 12, likes="(none)", dislikes="crowds")
                self.assertEqual(r.load(text), 1)
                self.assertIn("Record: Disappeared", r.row(0)[2])
                # A namesake with other looks is someone else: both listed.
                self.assertEqual(r.load(ana_death(1400) + unaccounted(4, "Ana Rua", 1300, "Female", 7, 6)), 2)

    def test_only_departures_are_listed_each_person_once(self):
        for game, r in self._each():
            with self.subTest(game=game):
                snapshot_file(r, [])
                text = (unaccounted(1, "Newc Bahati", 300, "Male", 1, 2, what=ARRIVED)
                        + unaccounted(2, "Ana Rua", 900, "Female", 5, 6,
                                      what="Back in the village after a Death or Disappeared record (the village "
                                           "loaded again with no save between, or the record written back)"))
                self.assertEqual(r.load(text), 0)
                text = unaccounted(3, "Ana Rua", 900, "Female", 5, 6) + unaccounted(7, "Ana Rua", 1300, "Female", 5, 6)
                self.assertEqual(r.load(text), 1)
                self.assertIn("Record: Unaccounted 7", r.row(0)[2])

    def test_a_real_capture_beats_the_saves_fallback(self):
        for game, r in self._each():
            with self.subTest(game=game):
                fallback = Snap(r, 4, seed=2, age=1300)
                fallback.gone()
                captured = Snap(r, 5, seed=1, age=1400)       # kept at the departure itself, older
                captured.gone()
                snapshot_file(r, [captured.entry, from_save(fallback, r)])
                self.assertEqual(r.load(unaccounted(4, "Ana Rua", 1300, "Female", 5, 6)), 1)
                self.assertEqual(r.p.export("VvfpStoryProbeReviveSnapshotOf", 0), 1)
                self.assertIn("Every detail was kept", r.row(0)[2])
                answer, made = r.buy(0)
                self.assertEqual((answer, r.p.export("VvfpStoryProbeReviveRestored")), (1, 1))
                self.assertEqual(same(r, made, captured), [])


class SourceTests(unittest.TestCase):
    def test_the_reader_and_the_reconciliation_name_the_same_record(self):
        roster = (ROOT / "native" / "vvfp_cause_of_death" / "cod_roster.inc").read_text(encoding="utf-8")
        story = (ROOT / "native" / "vvfp_story_upgrades" / "story_revive.inc").read_text(encoding="utf-8")
        self.assertIn(f'"{LEFT}"', roster)
        self.assertIn(f'#define RV_LOST_WHAT "{LEFT}"', story)
        self.assertIn('rv_each_log(a, slot, L"Unaccounted Villagers", NULL, rv_parse_deaths);', story)
        self.assertIn("revive_note_unaccounted(slot,", roster)


if __name__ == "__main__":
    unittest.main()
