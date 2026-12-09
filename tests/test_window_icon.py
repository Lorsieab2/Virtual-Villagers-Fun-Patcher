"""The game window's title-bar icon (src/vv_window_icon.py): each game's heading shows its own icon.

A New Home ships The Lost Children's picture as its icon.bmp (the file the game hands SDL_SetWindowIcon), so a patched
A New Home gets one made from its own EXE icon.  Here: the BMP maker on a synthetic program (always runs); with the
stock executables (research/stock-executables), that each game's heading icon source is that game's own -- A New
Home's made picture is A New Home's EXE icon, not The Lost Children's, and the other four keep the file they ship --
and that a real patch of A New Home publishes it.
"""
from __future__ import annotations

import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import patcher_files  # noqa: E402
import vv_window_icon as wi  # noqa: E402

STOCK = ROOT / "research" / "stock-executables"
GAMES = {"vv1": "A New Home", "vv2": "The Lost Children", "vv3": "The Secret City", "vv4": "The Tree of Life",
         "vv5": "New Believers"}


def stock_exe(build_id: str) -> Path:
    return STOCK / f"Virtual Villagers - {GAMES[build_id]}.exe"


def icon_dib(colour: int) -> bytes:
    """A 32x32 8-bit icon image as an EXE stores it: header (height 64), 256 colors, pixels, then the AND mask."""
    header = struct.pack("<IiiHHIIiiII", 40, 32, 64, 1, 8, 0, 0, 0, 0, 0, 0)
    palette = b"".join(struct.pack("<BBBB", n, 255 - n, n // 2, 0) for n in range(256))
    return header + palette + bytes([colour]) * 1024 + b"\0" * 128


def synthetic_exe(dibs: dict[int, tuple[int, int, int, bytes]]) -> bytes:
    """A minimal PE32 with one .rsrc section: RT_ICON images (id -> (width, height, bits, dib)) and group 1."""
    group = struct.pack("<HHH", 0, 1, len(dibs)) + b"".join(
        struct.pack("<BBBBHHIH", w, h, 0, 0, 1, bits, len(dib), ident) for ident, (w, h, bits, dib) in dibs.items())
    leaves = {(3, ident): dib for ident, (_w, _h, _b, dib) in dibs.items()}
    leaves[(14, 1)] = group
    rva = 0x1000
    types = sorted({kind for kind, _ in leaves})
    # Layout: root dir, type dirs, name dirs, language dirs, data entries, data.
    def directory(count: int) -> int:
        return 16 + 8 * count
    root = 0
    cursor = directory(len(types))
    type_at, name_at, lang_at, entry_at = {}, {}, {}, {}
    for kind in types:
        type_at[kind] = cursor
        cursor += directory(len([1 for k, _ in leaves if k == kind]))
    for key in leaves:
        name_at[key] = cursor
        cursor += directory(1)
    for key in leaves:
        entry_at[key] = cursor
        cursor += 16
    data_at = {}
    for key, blob in leaves.items():
        data_at[key] = cursor
        cursor += (len(blob) + 3) // 4 * 4
    section = bytearray(cursor)
    struct.pack_into("<IIHHHH", section, root, 0, 0, 0, 0, 0, len(types))
    for index, kind in enumerate(types):
        struct.pack_into("<II", section, root + 16 + index * 8, kind, 0x80000000 | type_at[kind])
        ids = sorted(i for k, i in leaves if k == kind)
        struct.pack_into("<IIHHHH", section, type_at[kind], 0, 0, 0, 0, 0, len(ids))
        for j, ident in enumerate(ids):
            struct.pack_into("<II", section, type_at[kind] + 16 + j * 8, ident, 0x80000000 | name_at[(kind, ident)])
    for key, blob in leaves.items():
        struct.pack_into("<IIHHHH", section, name_at[key], 0, 0, 0, 0, 0, 1)
        struct.pack_into("<II", section, name_at[key] + 16, 0x409, entry_at[key])
        struct.pack_into("<IIII", section, entry_at[key], rva + data_at[key], len(blob), 0, 0)
        section[data_at[key]:data_at[key] + len(blob)] = blob
    raw = 0x200
    headers = bytearray(raw)
    headers[:2] = b"MZ"
    struct.pack_into("<I", headers, 0x3C, 0x80)
    headers[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HH", headers, 0x84, 0x14C, 1)
    struct.pack_into("<H", headers, 0x94, 0xE0)
    optional = 0x98
    struct.pack_into("<H", headers, optional, 0x10B)
    struct.pack_into("<II", headers, optional + 96 + 2 * 8, rva, len(section))
    entry = optional + 0xE0
    headers[entry:entry + 8] = b".rsrc\0\0\0"
    struct.pack_into("<IIII", headers, entry + 8, len(section), rva, len(section), raw)
    return bytes(headers) + bytes(section)


class SyntheticTests(unittest.TestCase):
    def test_the_bmp_is_the_icons_own_32x32_picture(self):
        exe = synthetic_exe({1: (32, 32, 4, b"\x89PNG-not-used"), 2: (16, 16, 8, icon_dib(9)), 3: (32, 32, 8, icon_dib(7))})
        bmp = wi.icon_bmp(exe)
        self.assertEqual(len(bmp), 2102)                       # the size of the files the games ship
        self.assertEqual(bmp[:2], b"BM")
        self.assertEqual(struct.unpack_from("<IiiHHI", bmp, 14), (40, 32, 32, 1, 8, 0))
        self.assertEqual(struct.unpack_from("<I", bmp, 10)[0], 14 + 40 + 1024)
        self.assertEqual(bmp[54:54 + 1024], icon_dib(7)[40:40 + 1024])   # its colors
        self.assertEqual(bmp[-1024:], bytes([7]) * 1024)                  # its pixels, no mask

    def test_a_program_without_a_32x32_icon_is_refused(self):
        with self.assertRaises(wi.IconError):
            wi.icon_bmp(synthetic_exe({1: (16, 16, 8, icon_dib(1))}))
        with self.assertRaises(wi.IconError):
            wi.icon_bmp(b"not a program")

    def test_only_a_new_home_gets_a_made_icon(self):
        self.assertEqual(set(wi.WRONG_STOCK_ICON), {"vv1"})
        exe_bytes = synthetic_exe({1: (32, 32, 8, icon_dib(3))})
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            exe = folder / "game.exe"
            exe.write_bytes(exe_bytes)
            for build_id in ("vv2", "vv3", "vv4", "vv5"):
                (folder / "icon.bmp").write_bytes(b"stock")
                self.assertFalse(wi.write_window_icon(folder, build_id, exe))
                self.assertEqual((folder / "icon.bmp").read_bytes(), b"stock")
            self.assertTrue(wi.write_window_icon(folder, "vv1", exe))
            self.assertEqual((folder / "icon.bmp").read_bytes(), wi.icon_bmp(exe_bytes))

    def test_icon_bmp_is_classified_as_a_file_the_game_reads_in_place(self):
        self.assertTrue(patcher_files.stays_in_place("icon.bmp"))


@unittest.skipUnless(all(stock_exe(b).is_file() for b in GAMES), "needs research/stock-executables")
class StockTests(unittest.TestCase):
    def test_each_games_heading_icon_source_is_that_games_own(self):
        """vv1 -> A New Home ... vv5 -> New Believers: A New Home's heading picture is made from A New Home's EXE (and
        is not The Lost Children's); every game's own EXE yields a picture distinct from every other game's."""
        made = {b: wi.icon_bmp(stock_exe(b).read_bytes()) for b in GAMES}
        self.assertEqual(len(set(made.values())), 5)
        self.assertEqual(made["vv1"][-1024:], wi.icon_dib(stock_exe("vv1").read_bytes())[1064:1064 + 1024])
        self.assertNotEqual(made["vv1"], made["vv2"])
        with tempfile.TemporaryDirectory() as temp:
            for build_id in GAMES:
                folder = Path(temp) / build_id
                folder.mkdir()
                (folder / "icon.bmp").write_bytes(b"shipped")
                wi.write_window_icon(folder, build_id, stock_exe(build_id))
                expected = made["vv1"] if build_id == "vv1" else b"shipped"
                self.assertEqual((folder / "icon.bmp").read_bytes(), expected, build_id)

    def test_a_patched_new_home_publishes_its_own_icon(self):
        import vv_fun_patcher as fp
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp) / "Virtual Villagers - A New Home"
            game.mkdir()
            shutil.copy2(stock_exe("vv1"), game)
            (game / "icon.bmp").write_bytes(b"The Lost Children's picture")
            exe, _log = fp.apply_patch(game / stock_exe("vv1").name, output_root=Path(temp) / "out")
            self.assertEqual((exe.parent / "icon.bmp").read_bytes(), wi.icon_bmp(stock_exe("vv1").read_bytes()))
            self.assertEqual((game / "icon.bmp").read_bytes(), b"The Lost Children's picture")   # source untouched


if __name__ == "__main__":
    unittest.main()
