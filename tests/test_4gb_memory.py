"""The 4 GB of memory a game with the picture patch (HD Graphics) gets (all five games).

New Believers with 4x HD Graphics and Skin Tones closed itself while it started (2026-12-30): Windows gives a 32-bit
program 2 GB of memory unless its PE header has the large-address-aware flag, the game reached 2,010 MB, a picture could
not be loaded, and the game divided by that picture's width of 0.
"""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_fun_patcher as patcher  # noqa: E402

STOCK_FOLDER = ROOT / "research" / "stock-executables"
OWNER = "automatic:4gb_memory"


def characteristics(data: bytes) -> int:
    return struct.unpack_from("<H", data, struct.unpack_from("<I", data, 0x3C)[0] + 22)[0]


def tiny_pe(flags: int) -> bytearray:
    data = bytearray(0x200)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", data, 0x80 + 22, flags)
    struct.pack_into("<H", data, 0x80 + 24, 0x10B)
    return data


class FourGigabytes(unittest.TestCase):
    def test_the_ids_are_the_picture_rows(self) -> None:
        rows = {p.id for p in patcher.load_fun_patches() if p.id.endswith("_sharp_picture")}
        self.assertEqual(rows, set(patcher.SHARP_PICTURE_IDS))

    def test_only_the_flag_is_added(self) -> None:
        for flags in (0x0103, 0x010F, 0x0122):
            data = tiny_pe(flags)
            before = bytes(data)
            row = patcher._allow_4gb_memory(data)
            self.assertEqual(characteristics(data), flags | 0x20)
            offset = int(row["offset"], 0)
            self.assertEqual(bytes.fromhex(row["before"]), before[offset : offset + 2])
            self.assertEqual(bytes.fromhex(row["after"]), bytes(data[offset : offset + 2]))
            data[offset : offset + 2] = bytes.fromhex(row["before"])
            self.assertEqual(bytes(data), before)

    def test_not_a_program(self) -> None:
        with self.assertRaises(patcher.PatcherError):
            patcher._allow_4gb_memory(bytearray(0x200))

    def test_every_game(self) -> None:
        checked = 0
        for build in patcher.load_builds():
            source = STOCK_FOLDER / build.input_name
            if not source.is_file():
                continue
            checked += 1
            row = f"{build.id}_sharp_picture"
            for mode in (patcher.DEFAULT_PATCH_MODE,):
                with self.subTest(game=build.id, mode=mode):
                    plain, applied = patcher.render_patched_bytes(source, build, mode)
                    self.assertEqual(characteristics(plain), characteristics(source.read_bytes()))
                    self.assertNotIn(OWNER, [r["owner"] for r in applied])
                    data, applied = patcher.render_patched_bytes(
                        source, build, mode, patcher.resolve_fun_patch_ids([row], game_id=build.id))
                    self.assertTrue(characteristics(data) & 0x20)
                    self.assertEqual([r["owner"] for r in applied].count(OWNER), 1)
                    at, _ = patcher._pe_checksum_layout(data)
                    stored = struct.unpack_from("<I", data, at)[0]
                    self.assertEqual(stored, patcher.pe_checksum(bytearray(data)))
        if not checked:
            self.skipTest("requires a stock executable")


if __name__ == "__main__":
    unittest.main()
