"""Every sha256 pin in data/ that names a file in the repository matches that file.

A feature's JSON pins each companion DLL it copies ("source" + "sha256", and "restore_source" +
"restore_sha256").  The patcher checks a pin only when the feature is applied, so a stale pin on a
feature no test applies went unseen: data/vv3_expanded_time_warp.json has pinned the 2026-08-15 build of
"VVFP VV5 Task9 Origins Icons.dll" since it landed.  This walks every JSON under data/ instead.

ARCHIVAL lists the only pins allowed to differ: frozen records of VV3 routes that were retired, whose
whole text is itself certified in src/vv_fun_patcher.py (so re-pinning them would break that
certification and claim a pairing nobody tested).  None can be applied: none is in the catalog, and
the copy refuses a hash mismatch.  Each entry must still be stale, so the list cannot outlive its reason.
"""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

PAIRS = (("source", "sha256"), ("restore_source", "restore_sha256"))

TASK9 = "data/candidates/VVFP VV5 Task9 Origins Icons.dll"
VV3_FULL_MASTERY = "data/candidates/VVFP VV3 Full Mastery Candidate.dll"
VV3_SAFE_UPGRADES = "data/candidates/VVFP VV3 Safe Upgrades.dll"
ARCHIVAL = {
    # VV3 Expanded Time Warp: "authenticated archival evidence" (_certified_expanded_time_warp_records);
    # its page was certified against the 2026-08-15 Task9 DLL (blob fb029bb, commits 4a61d613f/5ce564afb).
    ("data/vv3_expanded_time_warp.json", "source", TASK9): "vv3_expanded_time_warp",
    ("data/candidates/vv3_expanded_time_warp_map.json", "source", TASK9): "vv3_expanded_time_warp",
    # VV3 standalone Full Mastery / Full Heal: VV3_FULL_MASTERY_ENABLED is False ("historical evidence").
    ("data/candidates/vv3_full_heal_cure_all_candidate.json", "restore_source", VV3_FULL_MASTERY):
        "vv3_full_heal_cure_all_candidate",
    ("data/candidates/vv3_full_heal_cure_all_candidate_map.json", "restore_source", VV3_FULL_MASTERY):
        "vv3_full_heal_cure_all_candidate",
    ("data/candidates/vv3_individual_full_mastery_candidate.json", "source", VV3_SAFE_UPGRADES):
        "vv3_individual_full_mastery_candidate",
    ("data/candidates/vv3_individual_full_mastery_candidate_map.json", "source", VV3_SAFE_UPGRADES):
        "vv3_individual_full_mastery_candidate",
}


def _pins(node, out: list[tuple[str, str, str]]) -> None:
    if isinstance(node, dict):
        for name_key, hash_key in PAIRS:
            name, pinned = node.get(name_key), node.get(hash_key)
            if isinstance(name, str) and isinstance(pinned, str) and len(pinned) == 64:
                out.append((name_key, name, pinned.upper()))
        for value in node.values():
            _pins(value, out)
    elif isinstance(node, list):
        for value in node:
            _pins(value, out)


def _all_pins() -> list[tuple[str, str, str, str]]:
    """(json, key, file, pinned) for every pin naming a file that exists in the repository."""
    found = []
    for path in sorted((ROOT / "data").rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (ValueError, OSError):
            continue
        pins: list[tuple[str, str, str]] = []
        _pins(data, pins)
        where = path.relative_to(ROOT).as_posix()
        found += [(where, key, name, pinned) for key, name, pinned in pins if (ROOT / name).is_file()]
    return found


class DataPinsMatchFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.pins = _all_pins()
        cls.real: dict[str, str] = {}
        for _where, _key, name, _pinned in cls.pins:
            if name not in cls.real:
                cls.real[name] = hashlib.sha256((ROOT / name).read_bytes()).hexdigest().upper()

    def test_every_pin_matches_its_file(self) -> None:
        self.assertGreater(len(self.pins), 1000, "the walk found the companion pins")
        stale = [f"{where}: {name} pinned {pinned[:12]}, file is {self.real[name][:12]}"
                 for where, key, name, pinned in self.pins
                 if pinned != self.real[name] and (where, key, name) not in ARCHIVAL]
        self.assertEqual(stale, [], "rebuild with the repo build script, or re-pin the JSON")

    def test_the_archival_exceptions_are_still_needed(self) -> None:
        seen = {(where, key, name) for where, key, name, pinned in self.pins if pinned != self.real[name]}
        self.assertEqual(sorted(set(ARCHIVAL) - seen), [], "no longer stale: drop it from ARCHIVAL")

    def test_no_archival_record_can_be_applied(self) -> None:
        import vv_fun_patcher as patcher
        catalog = {patch.id for patch in patcher.load_fun_patches()}
        self.assertEqual(sorted(set(ARCHIVAL.values()) & catalog), [], "an archival record is in the catalog")
        self.assertFalse(patcher.VV3_FULL_MASTERY_ENABLED)


if __name__ == "__main__":
    unittest.main()
