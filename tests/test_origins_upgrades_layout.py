"""The Tech menu ("Origins Upgrades") of every game: no button on top of another, nothing cut.

The owner, 2026-12-08: "Make sure the buttons arent jumbled!!" -- the Revive Buried/Disappeared Villagers button was
drawn over the Time Warp row: it looked for a free spot above the other story buttons and, finding none in a menu
whose two columns are full, landed at the top.  The story buttons are now laid out together in one grid below the
rows (native/shared/story_layout.h, vvfp_story_arrange).

tests/origins_layout_host.c builds each game's real Tech menu from the shipped Origins companion's own dialog
template (opened as a data file: none of its code runs), adds that game's story buttons with their real labels and
lays them out with the companions' own code.  Checked at the template's font (100%) and at larger fonts standing in
for 125% and 150% Windows scaling, with the prices shown as 0 and as the longest real ones.  Set VVFP_LAYOUT_SHOTS to
a folder to also save each dialog as a PNG.
"""
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MSVC = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC")
SDK = Path(r"C:\Program Files (x86)\Windows Kits\10")
SDK_VERSION = "10.0.26100.0"

# game: (the shipped companion, its Tech menu template)
GAMES = {
    1: ("assets/origins/VVFP VV1 Origins Icons.dll", 201),
    2: ("assets/origins/VVFP VV2 Origins Icons.dll", 211),
    3: ("data/candidates/VVFP VV3 Full Mastery Candidate.dll", 201),
    4: ("assets/origins/VVFP VV4 Origins Icons.dll", 201),
    5: ("data/candidates/VVFP VV5 Task9 Origins Icons.dll", 201),
}
# 9 pt is the template's own font; 11 pt draws it 15 px tall as 9 pt does at 125%; 14 pt (19 px) is a little larger
# than 9 pt at 150% (18 px).
SCALES = {"100%": 9, "125%": 11, "150%": 14}
STORY = {4090, 4091, 4092, 4093, 4094, 4095}
BADGES = set(range(1100, 1120))  # the green checks drawn over a row's icon on purpose
STORY_BUTTONS = {
    1: {4091, 4090, 4093, 4095},
    2: {4091, 4090, 4092, 4093, 4095},
    3: {4091, 4090, 4094, 4093, 4095},
    4: {4091, 4090, 4093, 4095},
    5: {4091, 4090, 4093, 4095},
}


def find_cl():
    if not MSVC.exists():
        return None
    for version in sorted(MSVC.iterdir(), reverse=True):
        cl = version / "bin" / "Hostx64" / "x86" / "cl.exe"
        if cl.exists():
            return version
    return None


class OriginsUpgradesLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tools = find_cl()
        if tools is None or os.name != "nt":
            raise unittest.SkipTest("MSVC x86 is not installed")
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        cls.host = out / "origins_layout_host.exe"
        inc = SDK / "Include" / SDK_VERSION
        lib = SDK / "Lib" / SDK_VERSION
        result = subprocess.run(
            [str(tools / "bin" / "Hostx64" / "x86" / "cl.exe"), "/nologo", "/O2", "/MT", "/W3",
             "/I", str(tools / "include"), "/I", str(inc / "um"), "/I", str(inc / "shared"), "/I", str(inc / "ucrt"),
             str(ROOT / "tests" / "origins_layout_host.c"), "/link", f"/LIBPATH:{tools / 'lib' / 'x86'}",
             f"/LIBPATH:{lib / 'um' / 'x86'}", f"/LIBPATH:{lib / 'ucrt' / 'x86'}", f"/OUT:{cls.host}",
             "user32.lib", "gdi32.lib"],
            cwd=out, capture_output=True, text=True)
        if result.returncode != 0:
            raise AssertionError(result.stdout + result.stderr)
        cls.shots = os.environ.get("VVFP_LAYOUT_SHOTS")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def layout(self, game, points, free, work=None, name=None):
        dll, template = GAMES[game]
        args = [str(self.host), str(ROOT / dll), str(template), str(game), str(points), "1" if free else "0"]
        picture = None
        if self.shots:
            scale = name or [k for k, v in SCALES.items() if v == points][0].rstrip("%")
            picture = Path(self.tmp.name) / f"vv{game}_{scale}_{'free' if free else 'priced'}.bmp"
            args.append(str(picture))
        env = dict(os.environ)
        env.pop("VVFP_WORK", None)
        # by default a screen big enough for any of them (the 1080p cases give their own)
        work = work or (7680, 4320)
        env["VVFP_WORK"] = f"{work[0]} {work[1]}"
        result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        if picture is not None:
            from PIL import Image
            Path(self.shots).mkdir(parents=True, exist_ok=True)
            Image.open(picture).save(Path(self.shots) / (picture.stem + ".png"))
        return json.loads(result.stdout)

    def check(self, game, scale, free):
        where = f"VV{game} at {scale}, {'free' if free else 'priced'}"
        return self.check_layout(self.layout(game, SCALES[scale], free), game, where)

    def check_layout(self, d, game, where):
        # both scroll bars, always shown (the owner, 2026-12-12)
        self.assertEqual(d["both_bars"], 1, f"{where}: not both scroll bars")
        width, height = d["client"]
        shown = [c for c in d["controls"] if c["visible"]]
        by_id = {c["id"]: c for c in shown if c["id"] != -1}
        # every story button this game offers is there
        self.assertEqual({c["id"] for c in shown if c["id"] in STORY}, STORY_BUTTONS[game], where)
        for c in shown:
            l, t, r, b = c["rect"]
            label = f"{where}: {c['text'] or c['class']} ({c['id']})"
            # inside the client area
            self.assertTrue(0 <= l < r <= width and 0 <= t < b <= height, f"{label} outside {d['client']}: {c['rect']}")
            # its text fits (a push button's frame and a little room on each side)
            if c["text"] and c["class"].lower() == "button":
                self.assertLessEqual(c["text_width"] + 8, r - l, f"{label} cut")
            elif c["text"]:
                self.assertLessEqual(c["text_width"], r - l, f"{label} cut")
        # no two controls overlap (a row's green check sits on its icon on purpose)
        for i, a in enumerate(shown):
            for b in shown[i + 1:]:
                if a["id"] in BADGES or b["id"] in BADGES:
                    continue
                al, at, ar, ab = a["rect"]
                bl, bt, br, bb = b["rect"]
                self.assertFalse(al < br and bl < ar and at < bb and bt < ab,
                                 f"{where}: {a['text'] or a['class']} ({a['id']}) {a['rect']} overlaps "
                                 f"{b['text'] or b['class']} ({b['id']}) {b['rect']}")
        # the story buttons: one grid below every row, equal widths, aligned columns, even spacing
        story = [by_id[i] for i in sorted(STORY_BUTTONS[game])]
        rows_bottom = max(c["rect"][3] for c in shown
                          if c["id"] not in STORY and c["id"] != 2 and "ESC" not in c["text"])
        self.assertTrue(all(c["rect"][1] >= rows_bottom for c in story), f"{where}: a story button among the rows")
        self.assertEqual(len({c["rect"][2] - c["rect"][0] for c in story}), 1, f"{where}: unequal widths")
        self.assertEqual(len({c["rect"][3] - c["rect"][1] for c in story}), 1, f"{where}: unequal heights")
        tops = sorted({c["rect"][1] for c in story})
        lefts = sorted({c["rect"][0] for c in story})
        self.assertEqual(len({b - a for a, b in zip(tops, tops[1:])}) <= 1, True, f"{where}: uneven rows {tops}")
        self.assertEqual(len({b - a for a, b in zip(lefts, lefts[1:])}) <= 1, True, f"{where}: uneven columns {lefts}")
        self.assertLessEqual(len(story), len(tops) * len(lefts), where)
        esc = [c for c in shown if "Press ESC" in c["text"]]
        self.assertEqual(len(esc), 1, where)
        cancel = by_id[2]
        self.assertGreaterEqual(esc[0]["rect"][1], max(c["rect"][3] for c in story), f"{where}: ESC line")
        self.assertGreaterEqual(cancel["rect"][1], esc[0]["rect"][3], f"{where}: Cancel")
        # the grid and Cancel are centered
        middle = width // 2
        grid = (min(c["rect"][0] for c in story) + max(c["rect"][2] for c in story)) // 2
        self.assertLessEqual(abs(grid - middle), 2, f"{where}: grid off center")
        self.assertLessEqual(abs((cancel["rect"][0] + cancel["rect"][2]) // 2 - middle), 2, f"{where}: Cancel")
        return d

    def test_every_game_at_every_scale(self):
        for game in GAMES:
            for scale in SCALES:
                for free in (True, False):
                    with self.subTest(game=game, scale=scale, free=free):
                        self.check(game, scale, free)

    def test_the_menu_grows_at_most_two_button_rows(self):
        # four story buttons (five in The Lost Children and The Secret City) take two rows at 100%
        for game in GAMES:
            d = self.check(game, "100%", True)
            story = [c for c in d["controls"] if c["id"] in STORY]
            self.assertEqual(len({c["rect"][1] for c in story}), 2, f"VV{game}")


class OnA1080pScreen(OriginsUpgradesLayout):
    """The owner: text must fit on screen, and a popup too tall scrolls -- it never drops anything.  At 150% and
    175% on a 1920x1080 screen (DPI-aware, so the taskbar is 72 and 84 pixels tall) the menu is capped at the work
    area, centered, and scrolls: its range reaches Cancel, the mouse wheel moves it, and nothing overlaps once
    scrolled to the bottom."""

    # scale: (the template font that draws 9 pt at that scale -- 16 pt is 21 px, as 9 pt at 175%; 14 pt is 19 px,
    # a little more than 9 pt at 150%), the work area
    CASES = {"150": (14, (1920, 1008)), "175": (16, (1920, 996))}

    def test_every_scale_and_every_game(self):
        for scale, (points, work) in self.CASES.items():
            for game in GAMES:
                for free in (True, False):
                    with self.subTest(scale=scale, game=game, free=free):
                        self.check_scrolls(game, points, free, work, scale)

    def test_every_game_at_every_scale(self):  # the base class's, already run there
        pass

    def test_the_menu_grows_at_most_two_button_rows(self):  # the base class's
        pass

    def check_scrolls(self, game, points, free, work, scale):
        where = f"VV{game} at {scale}% on 1080p, {'free' if free else 'priced'}"
        d = self.layout(game, points, free, work, name=f"{scale}_1080p_bottom")
        left, top, right, bottom = d["window"]
        # the window fits the work area, and it is centered across it
        self.assertLessEqual(bottom - top, work[1], where)
        self.assertLessEqual(right - left, work[0], where)
        self.assertTrue(0 <= left and right <= work[0] and 0 <= top and bottom <= work[1], f"{where}: {d['window']}")
        width, height = d["client"]
        self.assertIsNotNone(d["vscroll"], f"{where}: no vertical scroll bar")
        low, high, page, pos = d["vscroll"]
        if high - low + 1 <= page:
            # it fits without scrolling (VV1 at 150%): the bar is shown, grayed; everything on screen, laid out as
            # on any screen
            self.assertLess(bottom - top, work[1], where)
            self.check_layout(d, game, f"{where} (no scrolling needed)")
            return
        # as tall as the screen: centered across it
        self.assertLessEqual(abs((left + right) // 2 - work[0] // 2), 2, f"{where}: not centered")
        self.assertEqual((low, pos, page), (0, 0, height), where)
        # the range holds everything: Cancel's bottom and the margin below it
        cancel = [c for c in d["controls"] if c["id"] == 2][0]
        self.assertGreaterEqual(high + 1, cancel["rect"][3], f"{where}: the range stops above Cancel")
        self.assertGreater(d["wheel_pos"], 0, f"{where}: the mouse wheel does not scroll")
        self.assertEqual(d["bottom_pos"], high - page + 1, where)
        shown = [c for c in d["bottom"] if c["visible"]]
        moved = {c["id"]: c for c in shown if c["id"] != -1}
        # every control moved up by the scroll
        self.assertEqual(moved[2]["rect"][1], cancel["rect"][1] - d["bottom_pos"], f"{where}: Cancel did not move")
        l, t, r, b = moved[2]["rect"]
        self.assertTrue(0 <= t and b <= height and 0 <= l and r <= width, f"{where}: Cancel not on screen: {moved[2]}")
        esc = [c for c in shown if "Press ESC" in c["text"]][0]
        self.assertTrue(0 <= esc["rect"][1] and esc["rect"][3] <= height, f"{where}: the ESC line")
        for c in shown:
            l, t, r, b = c["rect"]
            self.assertTrue(0 <= l < r <= width, f"{where}: {c['text'] or c['class']} past the side")
            if c["text"] and c["class"].lower() == "button":
                self.assertLessEqual(c["text_width"] + 8, r - l, f"{where}: {c['text']} cut")
            elif c["text"]:
                self.assertLessEqual(c["text_width"], r - l, f"{where}: {c['text']} cut")
        for i, a in enumerate(shown):
            for b in shown[i + 1:]:
                if a["id"] in BADGES or b["id"] in BADGES:
                    continue
                al, at, ar, ab = a["rect"]
                bl, bt, br, bb = b["rect"]
                self.assertFalse(al < br and bl < ar and at < bb and bt < ab,
                                 f"{where}: {a['text'] or a['class']} {a['rect']} overlaps "
                                 f"{b['text'] or b['class']} {b['rect']} after scrolling")


class EveryCompanionLaysThemOut(unittest.TestCase):
    SOURCES = {
        1: "native/vv1_origins_icons/vv1_origins_icons.c",
        2: "native/vv2_origins_icons/vv2_origins_icons.c",
        3: "native/vv3_full_mastery_candidate/vv3_full_mastery_candidate.c",
        4: "native/vv4_origins_icons/vv4_origins_icons.c",
        5: "native/vv5_task9_origins/vv5_task9_origins.c",
    }

    def test_revive_comes_last_and_lays_out_the_grid(self):
        bridge = (ROOT / "native/shared/story_bridge.h").read_text(encoding="utf-8")
        self.assertIn('#include "story_layout.h"', bridge)
        revive = bridge[bridge.index("static void vvfp_story_add_revive_button("):
                        bridge.index("static int vvfp_story_revive_clicked(")]
        self.assertIn("vvfp_story_arrange(dialog);", revive)
        # no button looks for its own spot any more (the old search ended on the Time Warp row)
        for gone in ("vvfp_story_covers_any", "vvfp_story_revive_overlaps", "vvfp_story_button_overlaps"):
            self.assertNotIn(gone, bridge)
        for game, path in self.SOURCES.items():
            source = (ROOT / path).read_text(encoding="utf-8")
            block = source[source.index("vvfp_story_add_pick_button("):]
            block = block[:block.index("vvfp_story_add_revive_button(") + len("vvfp_story_add_revive_button(")]
            calls = re.findall(r"(\w+_add_\w+_button)\(", block)
            self.assertEqual(calls[-1], "vvfp_story_add_revive_button", f"VV{game}: {calls}")
            self.assertNotIn("vvfp_story_button(", source[source.index("vvfp_story_add_revive_button("):]
                             .split("return TRUE;")[0], f"VV{game}: a story button added after the layout")


if __name__ == "__main__":
    unittest.main()
