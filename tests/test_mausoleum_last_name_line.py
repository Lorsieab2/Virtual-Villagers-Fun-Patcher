"""The Mausoleum shows a grave's last name on its own line under the first name (The Tree of Life and New Believers;
Villagers Have Last Names; the owner, 2026-12-08: "Can you put the last names on a new line below the last name in
family trees? Tell vv to do the same in the mausoleum!!! (Not graves popup)", then "And vv4 t[oo]").

The shipped code (native/vvfp_last_names/vvfp_last_names.c, THE MAUSOLEUM) runs in last_names_harness.c section 18,
built and run by tests/test_last_names_own_rules.py.  Here:
  - the rule the review pictures use (scripts/render_memorial_names.py) is the shipped one: the same constants as the
    C source, and the harness's cases give the same lines;
  - the splitting rules: one word, a numeral, many words, a hyphen, no last name, very long names;
  - the layout fits: every pairing of the game's own first names and last names (with a numeral too) is two lines,
    each narrower than the grave, the block below the dead villager's feet, above the next row's stone and inside
    the list scrolled to its end -- with the games' own fonts (data/vv_font_tables.json);
  - the three sites are the stock calls of the centred draw in the grave draw, with no font of their own, in both
    games' stock executables, and the rows name them.
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import render_memorial_names as rm  # noqa: E402
import vv_pictures_text as text  # noqa: E402

SOURCE = ROOT / "native" / "vvfp_last_names" / "vvfp_last_names.c"
HARNESS = ROOT / "native" / "vvfp_last_names" / "last_names_harness.c"
STOCK = ROOT / "research" / "stock-executables"
EXES = {4: "Virtual Villagers - The Tree of Life.exe", 5: "Virtual Villagers - New Believers.exe"}
# The naming routine's pushes of its three lists (male, female, last): native/vvfp_last_names, SITES.
LISTS = {4: (0x4AAEA8, 0x4AAAB8, 0x4AA930), 5: (0x4B89C8, 0x4B85D8, 0x4B8450)}
SITES = {4: ((0x43CE9F, 0x43CECA, 0x43CEF2), 0x409BE0, 0x43CDF0),
         5: ((0x43F76F, 0x43F79A, 0x43F7C2), 0x409EB0, 0x43F6C0)}
FEET = -4                     # the dead villager stands at y - 4 (the grave draw's sprite call)
NEXT_STONE = rm.PITCH - rm.NAME_DY + 16   # the next row's stone: its first opaque row is 16 below its top


def fake_width(s: str) -> int:
    return 10 * len(s)


def define(name: str) -> int:
    m = re.search(rf"#define {name} (\d+)", SOURCE.read_text(encoding="utf-8"))
    assert m, name
    return int(m.group(1))


class TheRuleIsTheShippedOne(unittest.TestCase):
    def test_constants_match_the_c_source(self):
        self.assertEqual(rm.ROOM, define("MEMORIAL_ROOM"))
        self.assertEqual(rm.MAX_LINES, define("MEMORIAL_LINES"))
        self.assertEqual(rm.LINE_MAX, define("MEMORIAL_LINE_MAX"))
        self.assertEqual(rm.TOP_ROWS, define("MEMORIAL_TOP_ROWS"))

    def test_sites_match_the_c_source(self):
        src = SOURCE.read_text(encoding="utf-8")
        for game, (calls, centred, _grave) in SITES.items():
            row = "{ { " + ", ".join(f"0x{c:X}u" for c in calls) + f" }}, 0x{centred:X}u"
            self.assertIn(row, src, game)
        self.assertIn("install_memorial(game);", src)

    def test_the_harness_section_runs_the_same_cases(self):
        harness = HARNESS.read_text(encoding="utf-8")
        for name in CASES:
            self.assertIn(f'drawn_memorial("{name}")', harness, name)


# name -> the lines (10 pixels a letter, as the harness's fake width).
CASES = {
    "Kalani": ["Kalani"],
    "Kalani II": ["Kalani II"],
    "Soda Akikai": ["Soda", "Akikai"],
    "Soda Akikai II": ["Soda", "Akikai II"],
    "Mae Kala-Wiki": ["Mae", "Kala-Wiki"],
    "Ana Bo Kala": ["Ana", "Bo Kala"],
    "Bo Abcdefghijklmn": ["Bo", "Abcdefghijklmn"],
    "Bo Abcdefghij Klmnopq": ["Bo", "Abcdefghij", "Klmnopq"],
    "Supercalifragilisti Wikimak": ["Supercalifragilisti", "Wikimak"],
    "Al Abcdefghijklmnopqrstu": ["Al", "Abcdefghijklmnopqrstu"],
    "Al Bo Cy Di Ed Fa Gi Ho Abcdefghijklmnop": ["Al", "Bo Cy Di Ed Fa", "Gi Ho Abcdefghijklmnop"],
    "Soda ": ["Soda "],
    " Soda": [" Soda"],
    "": [""],
}


class TheSplittingRules(unittest.TestCase):
    def test_every_case(self):
        for name, lines in CASES.items():
            self.assertEqual(rm.grave_lines(name, fake_width), lines, name)

    def test_a_name_is_never_cut(self):
        for name in CASES:
            got = rm.grave_lines(name, fake_width)
            self.assertEqual(" ".join(got).split(), name.split(), name)

    def test_numerals_alone_are_no_last_name(self):
        for name in ("Moana II", "Moana III", "Moana IV", "Moana XIV", "Moana II III"):
            self.assertEqual(rm.grave_lines(name, fake_width), [name], name)
        # A word of lower-case Roman letters is a name, not a numeral.
        self.assertEqual(rm.grave_lines("Moana Lili", fake_width), ["Moana", "Lili"])
        self.assertEqual(rm.grave_lines("Moana Mix", fake_width), ["Moana", "Mix"])

    def test_the_stock_line_for_names_the_field_cannot_hold(self):
        self.assertEqual(rm.grave_lines("A " + "b" * 70, fake_width), ["A " + "b" * 70])


def stock_lists(game: int):
    import pefile
    image = pefile.PE(str(STOCK / EXES[game])).get_memory_mapped_image()

    def names(va: int) -> list[str]:
        at = va - 0x400000
        return [n.decode("ascii") for n in image[at:image.index(b"\0", at)].split(b",") if n]
    male, female, last = (names(va) for va in LISTS[game])
    return image, male, female, last


@unittest.skipUnless(all((STOCK / exe).is_file() for exe in EXES.values()), "the stock executables are not here")
class TheLayoutFits(unittest.TestCase):
    def font(self, game: int) -> text.GameFont:
        return text.GameFont(game, "burweed")

    def test_every_pairing_of_the_games_own_names(self):
        for game in EXES:
            font = self.font(game)
            _image, male, female, last = stock_lists(game)
            self.assertEqual(len(last), 50)
            self.assertGreater(len(male), 20)
            self.assertGreater(len(female), 20)

            def width(s: str) -> int:
                return font.width(text.game_bytes(s))
            for first in male + female:
                for surname in last:
                    for suffix in ("", " II", " III"):
                        name = f"{first} {surname}{suffix}"
                        lines = rm.grave_lines(name, width)
                        self.assertEqual(lines, [first, surname + suffix], (game, name))
                        for line in lines:
                            self.assertLessEqual(width(line), rm.ROOM, (game, line))

    def test_the_two_lines_stay_in_the_slot(self):
        for game in EXES:
            font = self.font(game)
            step = rm.line_step(font)
            self.assertEqual(step, 24, game)
            _x0, y0, _x1, y1 = rm.SCREENS[game]["clip"]
            for dy in (9, 10, 12):                     # the two dark teal copies and the light one
                placed = rm.placed(font, "Soda Akikai", dy, True)
                self.assertEqual([line for line, _ in placed], ["Soda", "Akikai"])
                (_l1, top1), (_l2, top2) = placed
                self.assertEqual(top2 - top1, step)
                # One line's lowest ink never meets the next one's highest.
                self.assertGreaterEqual(top2 + rm.TOP_ROWS, top1 + font.line_height)
                # Below the dead villager's feet, above the next row's stone.
                self.assertGreater(top1 + rm.TOP_ROWS, FEET)
                self.assertLessEqual(top2 + font.line_height, NEXT_STONE)
                # The last row, the list scrolled to its end: its row top is the clip's bottom less 162.
                last_y = y1 - (rm.PITCH + 0x19 - 0x14) + rm.NAME_DY
                self.assertLessEqual(last_y + top2 + font.line_height, y1, game)
            self.assertGreater(y1 - y0, 3 * rm.PITCH)

    def test_one_line_is_the_stock_place(self):
        for game in EXES:
            font = self.font(game)
            self.assertEqual(rm.placed(font, "Kalani", 0x7A, True), [("Kalani", 0x7A)])
            self.assertEqual(rm.placed(font, "Soda Akikai", 0x7A, False), [("Soda Akikai", 0x7A)])


@unittest.skipUnless(all((STOCK / exe).is_file() for exe in EXES.values()), "the stock executables are not here")
class TheSitesAreTheGames(unittest.TestCase):
    def test_each_site_is_a_stock_call_of_the_centred_draw_with_no_font(self):
        for game, (calls, centred, grave) in SITES.items():
            image, *_ = stock_lists(game)
            for call in calls:
                at = call - 0x400000
                self.assertTrue(grave < call < grave + 0x200, (game, hex(call)))
                self.assertEqual(image[at], 0xE8, (game, hex(call)))
                rel = int.from_bytes(image[at + 1:at + 5], "little", signed=True)
                self.assertEqual(call + 5 + rel, centred, (game, hex(call)))
                # push 0 (the font), then the colour's four byte moves, push edx, y, x, the name, ecx = renderer.
                window = bytes(image[at - 0x30:at])
                self.assertIn(b"\x6A\x00\xC6\x44\x24", window, (game, hex(call)))
                self.assertEqual(window[-3:], b"\x55\x8B\xCB", (game, hex(call)))   # push ebp (the entry); mov ecx, ebx

    def test_the_rows_name_the_sites(self):
        for game, (calls, _centred, _grave) in SITES.items():
            row = json.loads((ROOT / "data" / f"vv{game}_last_names_feature.json").read_text(encoding="utf-8"))
            detours = {d["va"]: d["stock_bytes"] for d in row["runtime_detours"]}
            image, *_ = stock_lists(game)
            for call in calls:
                va = f"0x{call:X}"
                self.assertIn(va, detours, game)
                at = call - 0x400000
                self.assertEqual(detours[va], bytes(image[at:at + 5]).hex().upper(), (game, va))
            self.assertIn("In the Mausoleum", row["description"])
            self.assertIn("The graves popup is unchanged.", row["description"])
        for game in (1, 2, 3):
            row = json.loads((ROOT / "data" / f"vv{game}_last_names_feature.json").read_text(encoding="utf-8"))
            self.assertNotIn("Mausoleum", row["description"])


if __name__ == "__main__":
    unittest.main()
