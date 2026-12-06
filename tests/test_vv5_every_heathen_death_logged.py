"""New Believers: every Heathen who dies is logged, laid in the Shrine to the Ancestors and kept for Revive.

The owner, 2026-12-06: "every villager heathen of believer needs to be logged so Revive works!!!!!! all 5 games".

THE INCIDENT.  The 12-05 preview (Owner's Defaults: Heathen Tribe Expansion and Evolution, which folds in All Heathens
Leave Skeletons) let the Heathen Chief Poi Kaikala, 1380 units old, die of old age.  "VVFP Heathen Aging.dll" made his
body with the game's own SetHealth (health 0, cause 2 Old age) and his replacement Chief at once; the save of
00:33:33 still holds his body (its "Villagers at Last Save" roster: record 21, present, health 0, cause 2, faction 1).
His Death record, Revive snapshot and Shrine entry are written when that body is buried (a Heathen buries it at the
Shrine, the believers as the fallback) or removed unburied -- never before, as for every believer in the later
three games.  Two gaps were left on that road, both closed in "VVFP Cause of Death.dll" (cod_vv345.inc
v345_enshrine) and proved here on the stock executable's own writer (0x464C70) and hooks:

  * a Heathen body the game removed unburied got "no grave (never buried ...)" and no Shrine entry;
  * a Heathen who died with no body at all (no skeleton row covers them) got "no grave (died among the Heathens:
    nothing was left)" -- the 2026-11-22 rule the Shrine (2026-11-26) replaced.

Both are now laid in the Shrine by the game's own writer, called on the Heathens' table as the Heathen Mausoleum
companion's burial splice calls it; without the Shrine the old words stay, and a believer is never given a grave the
stock game would not make.  The Heathen Mausoleum companion is stood in for as in test_vv5_mud_hut_graves_logged.py,
with its table export too.
"""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

try:
    from test_cause_of_death import DEATH, STOCK, TEST_DLL, later
    HAVE = STOCK["vv5"].is_file() and TEST_DLL.is_file()
except Exception:  # pragma: no cover - environment dependent
    HAVE = False

FAKE_MAUSOLEUM = 0x0B500000
TABLE_BYTES = 0xBB84
ENTRY = 0x5C
FACTION = 0x1CEC
ROLE = 0x1CFC
CAUSE = 0x1C44
ROSTER = 0x5481A8
ROSTER_IMM = 0x473FA5            # the burial's `mov ecx, 0x5481A8` (0x473FA4): the Mausoleum's routing
CHIEF = 13                       # the Heathen Chief's role

SHRINE = "the Shrine to the Ancestors (Untrained)"
SHRINE_FULL = "no grave (the Shrine to the Ancestors was full)"
NEVER_BURIED = "no grave (never buried: the game removed the body)"
NOTHING_LEFT = "no grave (died among the Heathens: nothing was left)"


class Shrine:
    """A New Believers village with the Cause of Death test build installed and the Heathen Mausoleum stood in for:
    its table (VvfpHeathenMausoleumTable), Installed and IsHeathenGrave exports."""

    def __init__(self, *, installed: int = 1, table_export: bool = True):
        self.g, self.w = later("vv5")
        p = self.g.p
        self.table = p.alloc(TABLE_BYTES)
        self.installed = installed
        self.names: dict[int, str] = {}
        p.mu.mem_map(FAKE_MAUSOLEUM, 0x1000)
        stubs = {"VvfpHeathenMausoleumIsHeathenGrave": FAKE_MAUSOLEUM,
                 "VvfpHeathenMausoleumInstalled": FAKE_MAUSOLEUM + 0x10}
        if table_export:
            stubs["VvfpHeathenMausoleumTable"] = FAKE_MAUSOLEUM + 0x20
        p.stub(FAKE_MAUSOLEUM, lambda proc: (int(self.table <= proc.arg(0) < self.table + 500 * ENTRY
                                                  and (proc.arg(0) - self.table) % ENTRY == 0), 4))
        p.stub(FAKE_MAUSOLEUM + 0x10, lambda proc: (self.installed, 0))
        p.stub(FAKE_MAUSOLEUM + 0x20, lambda proc: (self.table if self.installed else 0, 0))
        p.api_handlers["GetModuleHandleA"] = (
            lambda proc: ((0x400000 if proc.arg(0) == 0
                           else FAKE_MAUSOLEUM if proc.cstring(proc.arg(0)) == "VVFP Heathen Mausoleum.dll"
                           else 0), 4))
        get_proc = p.api_handlers["GetProcAddress"]

        def proc_address(proc):
            if proc.arg(0) == FAKE_MAUSOLEUM:
                return stubs.get(proc.cstring(proc.arg(1)), 0), 8
            return get_proc(proc)
        p.api_handlers["GetProcAddress"] = proc_address

    def villager(self, index: int, name: str, age: int, health: int, *, heathen: bool, role: int = 0,
                 cause: int = -1) -> int:
        r = self.w.villager(index, name, age, health, cause)
        self.names[r] = name
        self.g.p.write(r + FACTION, b"\x01" if heathen else b"\x00")
        self.g.p.put32(r + ROLE, role)
        return r

    def deaths(self) -> list[tuple[str, str, str]]:
        return [(self.names.get(e["record"]), e["Grave"], e["Cause of death"]) for e in self.g.of_kind(DEATH)]

    def shrine(self) -> list[tuple[str, int, int]]:
        """The Shrine's graves: name, age, cause."""
        p, out = self.g.p, []
        for k in range(500):
            at = self.table + k * ENTRY
            if p.u32(at + 0x1C) == 0:
                break
            out.append((p.cstring(at), p.u32(at + 0x1C), struct.unpack("<i", p.read(at + 0x34, 4))[0]))
        return out

    def snapshots(self) -> int:
        """Revive snapshots noted since the last save (VvfpCauseReviveSnapshots)."""
        return self.g.p.export("VvfpCauseReviveSnapshots", 5, 1, 0, 0)

    def died_among_heathens(self, index: int, cause: int) -> None:
        """"VVFP Heathen Aging.dll"'s death with no body: presence cleared, health untouched, then the report."""
        r = self.w.record(index)
        self.g.tick()
        self.g.p.write(r + self.w.l["present"], b"\x00")
        self.g.p.export("VvfpCauseDiedAmongHeathens", 5, index, cause)


@unittest.skipIf(not HAVE, "the stock executable or the Cause of Death test build is missing")
class EveryHeathenDeathLogged(unittest.TestCase):
    def test_poi_replay_the_chiefs_body_lies_until_buried_then_everything_is_written(self):
        s = Shrine()
        # 00:31:29: the Chief alive at 1380.  His old-age death (Heathen Aging's SetHealth, cause 2) leaves his body.
        s.villager(21, "Poi Kaikala", 1380, 100, heathen=True, role=CHIEF)
        s.g.tick()
        r = s.w.record(21)
        s.g.p.put32(r + s.w.l["health"], 0)
        s.g.p.put32(r + CAUSE, 2)
        s.g.p.put32(r + ROLE, 0)                 # (his body loses the role, so the new Chief is found)
        s.g.tick()
        # 00:33:33, the save: the body still lies in the camp -- nothing is written yet, as for any body.
        self.assertEqual(s.deaths(), [])
        self.assertEqual(s.snapshots(), 0)
        # A Heathen buries him at the Shrine: the Death record, his grave there and his Revive snapshot.
        s.g.p.put32(ROSTER_IMM, s.table)
        s.w.bury(21)
        self.assertEqual(s.deaths(), [("Poi Kaikala", SHRINE, "Old age")])
        self.assertEqual(s.shrine(), [("Poi Kaikala", 1380, 2)])
        self.assertEqual(s.snapshots(), 1)
        self.assertEqual(s.g.p.u32(ROSTER + 0x1C), 0, "nothing in the believers' roster")

    def test_poi_replay_left_unburied_he_still_goes_to_the_shrine(self):
        s = Shrine()
        s.villager(21, "Poi Kaikala", 1380, 0, heathen=True, cause=2)
        s.w.decay(21)
        self.assertEqual(s.deaths(), [("Poi Kaikala", SHRINE, "Old age")])
        self.assertEqual(s.shrine(), [("Poi Kaikala", 1380, 2)])
        self.assertEqual(s.snapshots(), 1)
        self.assertEqual(s.g.p.u32(ROSTER + 0x1C), 0, "nothing in the believers' roster")

    def test_a_believers_unburied_body_keeps_the_stock_no_grave(self):
        s = Shrine()
        s.villager(4, "Mele", 900, 0, heathen=False, cause=2)
        s.w.decay(4)
        self.assertEqual(s.deaths(), [("Mele", NEVER_BURIED, "Old age")])
        self.assertEqual(s.shrine(), [])
        self.assertEqual(s.g.p.u32(ROSTER + 0x1C), 0, "the stock game makes no grave for it, nor do we")
        self.assertEqual(s.snapshots(), 1)

    def test_a_heathen_who_left_no_body_goes_to_the_shrine_for_every_cause(self):
        # Heathen Aging's causes: 0 disease, 1 starvation, 2 old age; an island event's death is told as 5.
        for cause, words, kept in ((2, "Old age", 2), (0, "Disease", 0), (1, "Starvation", 1),
                                   (5, None, -1)):
            with self.subTest(cause=cause):
                s = Shrine()
                s.villager(7, "Kai", 900, 80, heathen=True)
                s.died_among_heathens(7, cause)
                (name, grave, said), = s.deaths()
                self.assertEqual((name, grave), ("Kai", SHRINE))
                if words is not None:
                    self.assertEqual(said, words)
                self.assertEqual(s.shrine(), [("Kai", 900, kept)], "the grave keeps a cause the game's load takes")
                self.assertEqual(s.snapshots(), 1)

    def test_the_puzzle_chief_with_no_body_goes_to_the_shrine_too(self):
        s = Shrine()
        s.villager(21, "Poi Kaikala", 1380, 100, heathen=True, role=CHIEF)
        s.died_among_heathens(21, 2)
        self.assertEqual(s.deaths(), [("Poi Kaikala", SHRINE, "Old age")])
        self.assertEqual(s.shrine(), [("Poi Kaikala", 1380, 2)])
        self.assertEqual(s.snapshots(), 1)

    def test_a_full_shrine_still_logs_and_keeps_the_snapshot(self):
        for decayed in (False, True):
            with self.subTest(decayed=decayed):
                s = Shrine()
                for i in range(500):
                    s.g.p.put32(s.table + i * ENTRY + 0x1C, 100)
                if decayed:
                    s.villager(3, "Late", 700, 0, heathen=True, cause=2)
                    s.w.decay(3)
                else:
                    s.villager(3, "Late", 700, 50, heathen=True)
                    s.died_among_heathens(3, 2)
                self.assertEqual(s.deaths(), [("Late", SHRINE_FULL, "Old age")])
                self.assertEqual(s.snapshots(), 1)

    def test_without_the_shrine_the_old_words_stay(self):
        for installed, table_export in ((0, True), (1, False)):
            with self.subTest(installed=installed, table_export=table_export):
                s = Shrine(installed=installed, table_export=table_export)
                s.villager(5, "Ana", 600, 90, heathen=True)
                s.died_among_heathens(5, 2)
                s.villager(6, "Ben", 650, 0, heathen=True, cause=2)
                s.w.decay(6)
                self.assertEqual(s.deaths(), [("Ana", NOTHING_LEFT, "Old age"), ("Ben", NEVER_BURIED, "Old age")])
                self.assertEqual(s.shrine(), [])
                self.assertEqual(s.g.p.u32(ROSTER + 0x1C), 0)
                self.assertEqual(s.snapshots(), 2)


if __name__ == "__main__":
    unittest.main()
