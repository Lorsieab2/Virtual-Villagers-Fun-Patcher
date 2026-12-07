"""VV4 Origins Barrel of Babies: the full "village is full" wording reaches the player.

The payload's Barrel capacity guard sends a short string (its string table is full) and the
companion's ShowOriginsUpgradeMessage swaps it for the full wording.  The companion looked for
"The village population is already at maximum capacity.", which the payload never sends ("...
already close to its max."), so the player only ever saw the short string: no "needs room for 3
children", no "No tech points have been deducted".
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "native" / "vv4_origins_icons" / "vv4_origins_icons.c"
BUILDER = ROOT / "scripts" / "build_vv4_origins_feature.py"
FEATURE = ROOT / "data" / "vv4_origins_feature.json"
DLL = ROOT / "assets" / "origins" / "VVFP VV4 Origins Icons.dll"
FULL = ("Village population is close to its maximum. The Barrel of Babies needs room for 3 children. "
        "No tech points have been deducted.")


def payload_capacity_string() -> str:
    match = re.search(r'\("capacity", "([^"]+)"\)', BUILDER.read_text(encoding="utf-8"))
    assert match, "the payload's capacity string is not in the builder"
    return match.group(1)


def companion_key() -> str:
    source = SOURCE.read_text(encoding="utf-8")
    body = source[source.index("int __stdcall ShowOriginsUpgradeMessage("):]
    match = re.search(r'lstrcmpA\(text,\s*"([^"]+)"\) == 0\) \{\s*out = "Village population is close', body)
    assert match, "the full-Barrel wording's key is not found"
    return match.group(1)


class Vv4BarrelFullWordingTests(unittest.TestCase):
    def test_the_companion_looks_for_what_the_payload_sends(self) -> None:
        self.assertEqual(companion_key(), payload_capacity_string())

    def test_the_shipped_payload_sends_that_string(self) -> None:
        feature = FEATURE.read_text(encoding="utf-8")
        wanted = (payload_capacity_string().encode("ascii") + b"\0").hex().upper()
        self.assertIn(wanted, json.dumps(json.loads(feature)).upper())

    def test_the_shipped_companion_has_the_key_and_the_full_wording(self) -> None:
        dll = DLL.read_bytes()
        self.assertIn(payload_capacity_string().encode("ascii") + b"\0", dll)
        self.assertIn(FULL.encode("ascii") + b"\0", dll)
        self.assertNotIn(b"The village population is already at maximum capacity.\0", dll)

    def test_the_full_wording_fits_a_message_box(self) -> None:
        """A Windows message box wraps long lines; no line is forced and nothing is cut."""
        self.assertLessEqual(len(FULL), 200)
        self.assertNotIn("\n", FULL)


if __name__ == "__main__":
    unittest.main()
