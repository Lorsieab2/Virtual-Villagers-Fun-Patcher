"""New Believers' "Adjustable Max Divine Energy" (the owner, 2026-12-12: "make a patch for adjustable max divine energy
with slider. for owner's defaults = 9999 after all the things i just said").

The slider M (1,000 .. 9,999) is the cap the normal game's final 1,000 becomes; every step of the stock cap counts
M / 1,000 times its normal amount (rounded half up, at most 9,999).  The row ships the same companion as "Max Divine
Energy Continues to Increase" ("VVFP Divine Energy Cap.dll") with "VVFP Max Divine Energy.txt" beside it.

EMULATED, on the executable the patcher renders for the row (tests/test_vv5_divine_energy_cap.py's Island: the game's
own cap routine 0x425020 and adder 0x424F80, the HUD's bar call 0x443201..0x443223 with the game's own bar 0x450380):

* the cap at M = 1,000 (nothing written), 2,000, 5,000 and 9,999 for each step of the formula -- the believers, the
  statue's two stages, The Tribute Statue puzzle, Spirituality 2 and 3, the first collectible set (one piece, 23, all
  24) -- and the final 1,000 becoming exactly M, in every population mode;
* with "Max Divine Energy Continues to Increase" too: past M, up to 9,999; at 1,000 that row's own three sites;
* the never-set +0x17E11 switch (the game's dormant "full energy"), Blessings Day's copy and the adder's clamp;
* the bar (its frame the normal game's for the same village) and the Tech screen's two sparkle readers;
* all or none: any site with other bytes and nothing is written.
"""
from __future__ import annotations

import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_fun_patcher as patcher  # noqa: E402

try:
    from test_companion_installs_all_or_none import HAVE_EMULATOR, render, stock_path, with_requirements
    from test_vv5_divine_energy_cap import DLL, ENERGY, ENERGY_CAP, FILL, FRAME, FRAME_PIXELS, Island, formula
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

ROW = "vv5_adjustable_max_divine_energy"
NAME = "Adjustable Max Divine Energy"
OLDER = "vv5_max_divine_energy_increases"
DLL_NAME = "VVFP Divine Energy Cap.dll"
CHOICE = "VVFP Max Divine Energy.txt"
FEATURE = ROOT / "data" / f"{ROW}_feature.json"
MODES = ("stock", "collection_progression", "immediate_fixed")
FAKE_FILE = 0xF00D

# The stretch's own sites, and the older row's two cap-routine sites it adds when both rows are in the build.
SITES = {0x4250E2: bytes.fromhex("8B97647D0100"),
         0x440ED6: bytes.fromhex("8B88607D0100"),
         0x440F20: bytes.fromhex("8B88607D0100"),
         0x44321E: bytes.fromhex("E85DD10000")}
GROWING_SITES = {0x4250B4: bytes.fromhex("81FEE80300007E07BEE8030000"),
                 0x4250D8: bytes.fromhex("C787607D0100E8030000")}
SPARKLE_CHANCE, SPARKLE_LENGTH = 0x440ED6, 0x440F20


def stretched(cap: int, maximum: int) -> int:
    """What the companion stores for the normal game's `cap` (and vv_fun_patcher.stretched_divine_energy_cap)."""
    if cap <= 0 or maximum <= 1000:
        return cap
    return min(9999, (cap * maximum + 500) // 1000)


def unstretched(cap: int, maximum: int) -> int:
    """The largest stock cap whose unclamped stretch is at most `cap` (the bar's and the sparkles' cap)."""
    if cap <= 0 or maximum <= 1000:
        return cap
    return (cap * 1000 + 499) // maximum


def choice(maximum: int, growing: bool = False) -> bytes:
    return patcher.max_divine_energy_text(maximum, growing).encode("ascii")


class Village(Island):
    """The Island, with "VVFP Max Divine Energy.txt" beside the companion holding `setting` (None: no file)."""

    def __init__(self, exe: bytes, setting: bytes | None):
        super().__init__(exe)
        self.opened: list[str] = []

        def open_(p):
            path = p.wstring(p.arg(0))
            self.opened.append(path)
            ok = setting is not None and path.endswith("\\Virtual Villagers Fun Patcher Files\\" + CHOICE)
            return (FAKE_FILE if ok else 0xFFFFFFFF), 28

        def read(p):
            if p.arg(0) != FAKE_FILE:
                return 0, 20
            data = (setting or b"")[:p.arg(2)]
            p.write(p.arg(1), data)
            p.put32(p.arg(3), len(data))
            return 1, 20

        self.api_handlers["CreateFileW"] = open_
        self.api_handlers["ReadFile"] = read
        self.api_handlers["CloseHandle"] = lambda p: (1, 4)

    def sparkle_cap(self, site: int, cap: int) -> int:
        """The cap the Tech screen's sparkle reader at `site` loads (its 6-byte load, from a manager holding `cap`)."""
        self.put32(self.manager + ENERGY_CAP, cap)
        self.call(site, [], regs={"eax": self.manager, "ecx": 0}, until=site + 6)
        return self.reg("ecx")


def _skip() -> str | None:
    if not HAVE_EMULATOR:
        return "unicorn/pefile not installed"
    if not stock_path(5).is_file():
        return "stock executable not present (inputs/)"
    if not DLL.is_file():
        return f"{DLL} missing"
    if not FEATURE.is_file():
        return f"{FEATURE.name} not built yet (scripts/build_divine_energy_cap_feature.py, on the main PC)"
    return None


class TheSetting(unittest.TestCase):
    """The patcher's side: the range, the file, the patch log, the command line, the defaults."""

    def tearDown(self) -> None:
        patcher.set_max_divine_energy(patcher.MAX_DIVINE_ENERGY_DEFAULT)

    def test_the_range_and_defaults(self):
        self.assertEqual((patcher.MAX_DIVINE_ENERGY_RANGE[0], patcher.MAX_DIVINE_ENERGY_RANGE[-1]), (1000, 9999))
        self.assertEqual(patcher.MAX_DIVINE_ENERGY_DEFAULT, 1000)           # the normal game's final cap
        self.assertEqual(patcher.MAX_DIVINE_ENERGY_OWNERS_DEFAULT, 9999)    # the owner, 2026-12-12
        for good in (1000, 2000, 5000, 9999):
            self.assertEqual(patcher.set_max_divine_energy(good), good)
        for bad in (999, 10000, 0, -1, 2000.0, "2000", True, None):
            with self.subTest(bad=bad), self.assertRaises(patcher.PatcherError):
                patcher.set_max_divine_energy(bad)

    def test_the_file(self):
        self.assertEqual(patcher.max_divine_energy_text(9999, True), "max_energy=9999\nkeep_growing=1\n")
        self.assertEqual(patcher.max_divine_energy_text(1000, False), "max_energy=1000\nkeep_growing=0\n")
        self.assertIn(CHOICE, __import__("patcher_files").PATCHER_SETTINGS)

    def test_the_stretch_rounds_half_up_and_stops_at_9999(self):
        for cap, maximum, want in ((50, 9999, 500), (10, 1500, 15), (15, 1500, 23), (1000, 2000, 2000),
                                   (1000, 9999, 9999), (1150, 9999, 9999), (1150, 5000, 5750), (0, 9999, 0),
                                   (700, 1000, 700)):
            self.assertEqual(patcher.stretched_divine_energy_cap(cap, maximum), want)
            self.assertEqual(stretched(cap, maximum), want)
        # The bar's way back is exact below the ceiling: the stretch of 1x or more never skips a whole number.
        for maximum in (1000, 1001, 1999, 2000, 5000, 9999):
            for cap in range(0, 1001):
                self.assertEqual(unstretched(stretched(cap, maximum), maximum), cap, (cap, maximum))

    def test_the_writer(self):
        import tempfile
        by_id = {p.id: p for p in patcher.load_fun_patches()}
        if ROW not in by_id:
            self.skipTest(f"{FEATURE.name} not built yet")
        patcher.set_max_divine_energy(4321)
        for rows, want in (([ROW], "max_energy=4321\nkeep_growing=0\n"),
                           ([ROW, OLDER], "max_energy=4321\nkeep_growing=1\n"),
                           ([OLDER], None)):
            with self.subTest(rows=rows), tempfile.TemporaryDirectory() as folder:
                out = Path(folder)
                patcher._write_max_divine_energy_choice(out, [by_id[r] for r in rows])
                written = [p for p in out.rglob("*") if p.is_file()]
                if want is None:
                    self.assertEqual(written, [])
                    continue
                self.assertEqual([p.name for p in written], [CHOICE])
                self.assertEqual(written[0].parent.name, "Virtual Villagers Fun Patcher Files")
                self.assertEqual(written[0].read_bytes(), want.encode("ascii"))
                self.assertEqual(patcher._max_divine_energy_in([by_id[r] for r in rows]), {"max_divine_energy": 4321})
        self.assertEqual(patcher._max_divine_energy_in([by_id[OLDER]]), {})

    def test_the_command_line(self):
        source = (ROOT / "src" / "vv_fun_patcher.py").read_text(encoding="utf-8")
        self.assertIn('"--max-divine-energy"', source)
        self.assertIn("set_max_divine_energy(args.max_divine_energy)", source)
        self.assertIn("_write_max_divine_energy_choice(output_folder, fun_patches)", source)
        self.assertEqual(source.count("**_max_divine_energy_in(fun_patches),"), 2)     # both patch logs

    def test_defaults(self):
        """The owner (2026-12-12): "for owner's defaults = 9999"; off (the normal game) in the defaults and Select All."""
        import vv_fun_patcher_gui as gui
        self.assertIn(ROW, gui.DEFAULT_OFF_FUN_PATCH_IDS)
        self.assertIn(ROW, gui.SELECT_ALL_OFF_FUN_PATCH_IDS)
        self.assertNotIn(ROW, gui.OWNERS_DEFAULT_OFF_FUN_PATCH_IDS)
        self.assertEqual((gui.default_fun_patch_selection(ROW), gui.owners_default_fun_patch_selection(ROW),
                          gui.select_all_fun_patch_selection(ROW)), (False, True, False))
        source = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        owners = source[source.index("    def _owners_default_fun_patches("):]
        owners = owners[:owners.index("\n    def ")]
        self.assertIn("self.max_divine_energy_var.set(MAX_DIVINE_ENERGY_OWNERS_DEFAULT)", owners)
        defaults = source[source.index("    def _default_fun_patches("):]
        defaults = defaults[:defaults.index("\n    def ")]
        self.assertIn("self.max_divine_energy_var.set(MAX_DIVINE_ENERGY_DEFAULT)", defaults)
        self.assertIn('"max_divine_energy": App._max_divine_energy(self),', source)
        self.assertIn("self.max_divine_energy_var.set(saved_max_divine_energy(data))", source)
        self.assertIn('self.max_divine_energy_var.trace_add("write", lambda *_args: self._max_divine_energy_changed())',
                      source)

    def test_saved_settings(self):
        import vv_fun_patcher_gui as gui
        for saved, want in ((None, 1000), ({}, 1000), ({"max_divine_energy": 2000}, 2000),
                            ({"max_divine_energy": 9999}, 9999), ({"max_divine_energy": 12000}, 9999),
                            ({"max_divine_energy": 10}, 1000), ({"max_divine_energy": "9999"}, 1000),
                            ({"max_divine_energy": True}, 1000), ({"max_divine_energy": 2.5}, 1000)):
            with self.subTest(saved=saved):
                self.assertEqual(gui.saved_max_divine_energy(saved), want)

    def test_the_slider_is_on_the_difficulty_sliders_page(self):
        import vv_fun_patcher_gui as gui
        table = {spec[2]: spec for spec in gui.DIFFICULTY_SLIDERS}
        self.assertEqual(table["max_divine_energy"], ("max_divine_energy_var", patcher.MAX_DIVINE_ENERGY_RANGE,
                                                      "max_divine_energy", "_adjustable_max_divine_energy"))
        self.assertIn("Adjustable Max Divine Energy is a number instead", gui.DIFFICULTY_SLIDERS_INTRO)


class TheRow(unittest.TestCase):
    def row(self) -> dict:
        if not FEATURE.is_file():
            self.skipTest(f"{FEATURE.name} not built yet (scripts/build_divine_energy_cap_feature.py, main PC)")
        return json.loads(FEATURE.read_text(encoding="utf-8"))

    def test_the_row(self):
        row = self.row()
        self.assertEqual((row["id"], row["name"], row["game_id"]), (ROW, NAME, "vv5"))
        self.assertEqual((row["dependencies"], row["patches"]), ([], []))
        for bold in ("**Until the Tribute Statue is fully finished (all three stages), the cap is exactly the normal "
                     "game's, whatever the slider says.**", "**The God Powers keep their normal costs**", "**At 1,000 nothing changes.**",
                     "**Works the same with every other patch and in every population mode.**",
                     "**Not yet seen in a running game**"):
            self.assertIn(bold, row["description"])
        self.assertEqual([c["destination"] for c in row["companion_files"]], [DLL_NAME])
        older = json.loads((ROOT / "data" / f"{OLDER}_feature.json").read_text(encoding="utf-8"))
        self.assertEqual(row["companion_files"], older["companion_files"], "one companion, one pin")
        self.assertEqual([(int(d["va"], 16), bytes.fromhex(d["stock_bytes"])) for d in row["runtime_detours"]],
                         list(SITES.items()))
        self.assertIn(ROW, {p.id for p in patcher.load_public_fun_patches()})

    def test_registered_bundled_documented(self):
        row = self.row()
        release = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        guide = json.loads((ROOT / "data" / "how_to_use.json").read_text(encoding="utf-8"))
        how = (ROOT / "How to Use.txt").read_text(encoding="utf-8")
        log = (ROOT / "docs" / "transparency-log.md").read_text(encoding="utf-8")
        self.assertIn(f'"data/{ROW}_feature.json"', release)
        self.assertIn(f"- Patch ID: `{ROW}`", readme)
        self.assertIn(row["description"], readme)
        self.assertIn(f"- **{NAME}** (New Believers, new;", readme)
        self.assertEqual(len([e for e in guide["patches"] if ROW in e.get("ids", [])]), 1)
        self.assertIn("max_divine_energy", guide["controls"])
        self.assertIn(NAME.upper() + " (NEW BELIEVERS)", how)
        self.assertIn(f"#### {NAME} (`{ROW}`)", log)
        self.assertTrue((ROOT / "docs" / "vv5-max-divine-energy.md").is_file())

    def test_the_patch_log_line(self):
        """The transparency report names the slider's number under the row (src/transparency.py)."""
        source = (ROOT / "src" / "transparency.py").read_text(encoding="utf-8")
        self.assertIn('feature["id"] == "vv5_adjustable_max_divine_energy" and data.get("max_divine_energy")', source)
        self.assertIn("Maximum: {data['max_divine_energy']:,} (the Adjustable Max Divine Energy slider)", source)

    def test_the_game_mechanics_line(self):
        import vv_game_mechanics as gm
        import vv_game_mechanics_vv5 as vv5
        self.assertEqual(vv5.MAX_ENERGY_ROW, ROW)
        off = vv5.energy_cap_line(False, False)
        self.assertIn("at most 1,000.", off)
        self.assertNotIn(gm.feature_name(ROW), off)
        on = vv5.energy_cap_line(False, True, 9999)
        self.assertIn(gm.feature_name(ROW), on)
        self.assertIn("9,999 / 1,000 times", on)
        self.assertIn("the normal game's 1,000 becomes 9,999", on)
        self.assertIn("The God Powers' costs stay the same", on)
        both = vv5.energy_cap_line(True, True, 2000)
        self.assertIn("keeps growing past that, up to 9,999", both)
        self.assertIn(gm.feature_name(OLDER), both)
        unknown = vv5.energy_cap_line(False, None)
        self.assertIn("the slider's number, 1,000 to 9,999", unknown)

    def test_the_game_mechanics_reads_the_file(self):
        import tempfile
        import vv_game_mechanics_vv5 as vv5

        class Seen:
            exe = None
        self.assertIsNone(vv5.max_energy_number(Seen()))
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "Virtual Villagers - New Believers.exe"
            exe.write_bytes(b"")
            Seen.exe = exe
            self.assertIsNone(vv5.max_energy_number(Seen()))
            files = Path(folder) / "Virtual Villagers Fun Patcher Files"
            files.mkdir()
            for text, want in (("max_energy=9999\nkeep_growing=1\n", 9999), ("max_energy = 2500\r\n", 2500),
                               ("max_energy=50000\n", 9999), ("max_energy=10\n", 1000), ("keep_growing=1\n", 1000),
                               ("max_energy=x\n", 1000)):
                with self.subTest(text=text):
                    (files / CHOICE).write_text(text, encoding="ascii", newline="")
                    self.assertEqual(vv5.max_energy_number(Seen()), want)

    def test_the_source_shows_no_text_and_keeps_the_older_row(self):
        source = (ROOT / "native" / "vvfp_divine_energy_cap" / "vvfp_divine_energy_cap.c").read_text(encoding="utf-8")
        self.assertNotIn("OutputDebugString", source)
        self.assertNotIn("MessageBox", source)
        self.assertIn('#define EC_CHOICE_FILE "VVFP Max Divine Energy.txt"', source)
        self.assertIn("#define EC_CEILING 9999", source)
        self.assertIn("vvfp_install_sites(sites, count)", source)
        definition = (ROOT / "native" / "vvfp_divine_energy_cap" / "vvfp_divine_energy_cap.def").read_text("utf-8")
        self.assertIn("VvfpDivineEnergyCapMax=_VvfpDivineEnergyCapMax@0", definition)


class FourDigits(unittest.TestCase):
    """The HUD's two numbers (0x4423AC / 0x4423DE, "%i") have room for 9,999: the Divine Energy is drawn right-aligned
    ending at x 766 and the cap left-aligned from x 820, with "/" centered at 795 between them (labels made at
    0x4455B4 / 0x445627 / 0x4456A1 by 0x40DD90(parent, x, y 10, text, align, font, 1.0); align 0 left, 1 center, 2
    right, 0x40D229); the bar's frame runs from x 617 to 989.  So each number grows away from the "/" and a four-digit
    one -- 52 pixels at most in either of the game's fonts -- stays inside the bar."""

    ENERGY_RIGHT, SLASH_CENTER, CAP_LEFT = 0x2FE, 0x31B, 0x334
    BAR_LEFT, BAR_RIGHT = 617, 617 + 372
    WIDEST = 52             # "4444" in ldwBurweed27 (ldwarialbold: 40); measured below when the game's art is here

    def test_the_labels(self):
        if not stock_path(5).is_file():
            self.skipTest("stock executable not present (inputs/)")
        exe = stock_path(5).read_bytes()
        at = lambda va, n: exe[va - 0x400000:va - 0x400000 + n]  # noqa: E731
        self.assertEqual(at(0x4455B4, 5), b"\xbd" + struct.pack("<I", self.SLASH_CENTER))
        self.assertEqual(at(0x4455C7, 7), bytes.fromhex("6A016870A34900"))        # align 1, "/"
        self.assertEqual(at(0x49A370, 2), b"/\0")
        self.assertEqual(at(0x445627, 5), b"\xbd" + struct.pack("<I", self.ENERGY_RIGHT))
        self.assertEqual(at(0x445646, 7), bytes.fromhex("6A02685CA04900"))        # align 2
        self.assertEqual(at(0x4456A1, 5), b"\xbd" + struct.pack("<I", self.CAP_LEFT))
        self.assertEqual(at(0x4456C0, 6), bytes.fromhex("53685CA04900"))          # align ebx (0)
        self.assertEqual(at(0x49A0A8, 3), b"%i\0")

    def test_four_digits_fit(self):
        widest, slash = self.WIDEST, 12
        images = ROOT / "inputs" / "vv5-stock-copy" / "Images"
        if images.is_dir():
            import vv_font_glyphs as fonts
            widest = max(fonts.text_width("vv5", font, str(n), images) for font in fonts.FONTS
                         for n in range(1000, 10000))
            slash = max(fonts.text_width("vv5", font, "/", images) for font in fonts.FONTS)
            self.assertEqual(widest, self.WIDEST)
        self.assertLess(self.ENERGY_RIGHT, self.SLASH_CENTER - slash // 2)
        self.assertGreater(self.CAP_LEFT, self.SLASH_CENTER + slash // 2)
        self.assertGreaterEqual(self.ENERGY_RIGHT - widest, self.BAR_LEFT)
        self.assertLessEqual(self.CAP_LEFT + widest, self.BAR_RIGHT)


@unittest.skipIf(_skip(), _skip() or "")
class Stretched(unittest.TestCase):
    maxDiff = None
    BASE = dict(statue=0, solved=True, spirituality=1, relics=0)      # the statue finished: the stretch applies
    STEPS = ({}, dict(statue=1), dict(statue=2), dict(spirituality=2), dict(spirituality=3),
             dict(relics=1), dict(relics=23), dict(relics=24))

    def village(self, maximum: int | None, growing: bool = False, mode="collection_progression",
                rows=None, start=True) -> Village:
        rows = rows if rows is not None else [ROW] + ([OLDER] if growing else [])
        setting = None if maximum is None else choice(maximum, growing)
        v = Village(render(5, with_requirements(5, rows), mode), setting)
        if start:
            v.export("VvfpStartup", 5, 0)
            v.village(0)                    # the statue finished, seen by one update: the stretch is in force
            v.update()
        return v

    def written(self, v: Village, sites) -> list[int]:
        return [va for va, stock in sites.items() if v.read(va, len(stock)) != stock]

    def test_1000_alone_writes_nothing(self):
        v = self.village(1000)
        self.assertEqual((v.export("VvfpDivineEnergyCapInstalled"), v.export("VvfpDivineEnergyCapMax")), (0, 0))
        self.assertEqual(self.written(v, {**SITES, **GROWING_SITES}), [])
        self.assertTrue(any(p.endswith("\\Virtual Villagers Fun Patcher Files\\" + CHOICE) for p in v.opened))
        v.village(150, energy=5000)
        self.assertEqual(v.update(), (1000, 1000))

    def test_every_step_at_2000_5000_and_9999(self):
        for maximum in (2000, 5000, 9999):
            v = self.village(maximum)
            self.assertEqual((v.export("VvfpDivineEnergyCapInstalled"), v.export("VvfpDivineEnergyCapMax")),
                             (1, maximum))
            self.assertEqual(self.written(v, SITES), list(SITES))
            self.assertEqual(self.written(v, GROWING_SITES), [])
            for believers in (0, 1, 10, 50):
                for step in self.STEPS:
                    with self.subTest(maximum=maximum, believers=believers, **step):
                        settings = {**self.BASE, **step}
                        v.village(believers, energy=0, **settings)
                        stock = min(1000, formula(believers, **settings))
                        self.assertEqual(v.update()[0], stretched(stock, maximum))
            # Each step's own share: one more believer, the statue's stages, the puzzle, Spirituality, the set.
            with self.subTest(maximum=maximum, share="one believer"):
                v.village(11, **self.BASE)
                eleven = v.update()[0]
                v.village(10, **self.BASE)
                self.assertEqual(eleven - v.update()[0], stretched(formula(11, **self.BASE), maximum)
                                 - stretched(formula(10, **self.BASE), maximum))
                self.assertIn(eleven - v.update()[0], {(5 * maximum) // 1000, (5 * maximum + 999) // 1000})

    def test_the_final_1000_becomes_exactly_the_slider(self):
        for mode in MODES:
            for maximum in (1001, 2000, 5000, 9999):
                for believers in (120, 121, 150):
                    with self.subTest(mode=mode, maximum=maximum, believers=believers):
                        v = self.village(maximum, mode=mode)
                        v.village(believers, energy=maximum + 500)
                        self.assertEqual(v.update(), (maximum, maximum), "the Divine Energy kept at most the cap")

    def test_the_cap_falls_with_the_village(self):
        v = self.village(9999)
        v.village(150, energy=9999)
        self.assertEqual(v.update(), (9999, 9999))
        v.believers = 60
        cap = stretched(formula(60), 9999)
        self.assertEqual(v.update(), (cap, cap))
        self.assertLess(cap, 9999)

    def test_until_the_statue_is_finished_it_is_the_normal_game(self):
        """The owner, 2026-12-30: "why is my divine energy max at 400 in vv5? No matter what patch enabled, it should
        follow the vanilla scaling (until the statue is fully complete)": six founders are 40, not 400."""
        plain = self.village(None, rows=["vv5_story_cheat_upgrades"], start=False)
        for maximum, growing in ((1000, True), (2000, False), (9999, False), (9999, True)):
            v = self.village(maximum, growing=growing)
            for believers in (0, 6, 7, 50, 120, 150):
                for statue in (0, 1, 2):
                    for rest in (dict(spirituality=1, relics=0), dict(spirituality=3, relics=24)):
                        for forced in (False, True):
                            with self.subTest(maximum=maximum, growing=growing, believers=believers, statue=statue,
                                              forced=forced, **rest):
                                here = dict(statue=statue, solved=False, energy=9000, forced=forced, **rest)
                                v.village(believers, **here)
                                plain.village(believers, **here)
                                cap, energy = plain.update()
                                self.assertEqual(v.update(), (cap, energy))
                                self.assertEqual(v.hud(cap, cap // 2, 25), plain.hud(cap, cap // 2, 25))
                                if maximum > 1000:
                                    self.assertEqual(v.sparkle_cap(SPARKLE_CHANCE, cap), cap)
            v.village(6, statue=0, solved=False, spirituality=1, relics=0)
            self.assertEqual(v.update()[0], 40)
        v = self.village(9999)                      # the last stage done in a running village; then another village
        v.village(50, solved=False)
        self.assertEqual(v.update()[0], formula(50, solved=False))
        v.solved = True
        self.assertEqual(v.update()[0], stretched(formula(50), 9999))
        v.solved = False
        self.assertEqual(v.update()[0], formula(50, solved=False))

    def test_nothing_compounds(self):
        v = self.village(5000)
        v.village(40, energy=100)
        first = v.update()
        for _ in range(5):
            self.assertEqual(v.update(), first)

    def test_the_dormant_full_energy_switch_is_the_slider(self):
        """+0x17E11 (never set by the game; a cheat's "full energy" switch): the normal game's 1,000, stretched."""
        for maximum in (2000, 9999):
            for believers in (0, 50, 150):
                with self.subTest(maximum=maximum, believers=believers):
                    v = self.village(maximum)
                    v.village(believers, forced=True)
                    self.assertEqual(v.update()[0], maximum)

    def test_with_the_older_row_it_keeps_growing_to_9999(self):
        for mode in MODES:
            for maximum in (2000, 5000, 9999):
                v = self.village(maximum, growing=True, mode=mode)
                self.assertEqual(self.written(v, {**SITES, **GROWING_SITES}), list({**SITES, **GROWING_SITES}))
                for believers in (0, 50, 120, 150):
                    with self.subTest(mode=mode, maximum=maximum, believers=believers):
                        v.village(believers, energy=0)
                        self.assertEqual(v.update()[0], stretched(formula(believers), maximum))
                v.village(150, forced=True)
                self.assertEqual(v.update()[0], stretched(formula(150), maximum))
        v = self.village(5000, growing=True)
        v.village(150)
        self.assertEqual(v.update()[0], 5750)
        v = self.village(9999, growing=True)
        v.village(150)
        self.assertEqual(v.update()[0], 9999)

    def test_256_villagers(self):
        v = self.village(9999, growing=True, mode="immediate_fixed", rows=[ROW, OLDER, "vv5_population_256"])
        v.village(256, energy=20000)
        self.assertEqual(v.update(), (9999, 9999))
        v = self.village(2000, growing=True, mode="immediate_fixed", rows=[ROW, OLDER, "vv5_population_256"])
        v.village(256)
        self.assertEqual(v.update()[0], 3360)

    def test_with_the_older_row_at_1000_it_is_that_row_alone(self):
        v = self.village(1000, growing=True)
        self.assertEqual((v.export("VvfpDivineEnergyCapInstalled"), v.export("VvfpDivineEnergyCapMax")), (1, 0))
        self.assertEqual(self.written(v, {**SITES, **GROWING_SITES}), [0x4250E2, 0x44321E, 0x4250B4, 0x4250D8])
        v.village(150)
        self.assertEqual(v.update()[0], 1150)

    def test_the_bar_shows_the_normal_games_frame(self):
        """The frame is the normal game's for the same village; the fill and the chosen power's glow the same share."""
        for maximum in (2000, 5000, 9999):
            v = self.village(maximum)
            plain = self.village(None, rows=["vv5_story_cheat_upgrades"], start=False)
            for stock_cap, energy_share, cost in ((50, 1.0, 0), (400, 0.5, 0), (700, 0.25, 100), (1000, 1.0, 0),
                                                  (1000, 0.0, 800), (10, 1.0, 10)):
                cap = stretched(stock_cap, maximum)
                energy = int(cap * energy_share)
                with self.subTest(maximum=maximum, cap=cap, energy=energy, cost=cost):
                    drawn = v.hud(cap, energy, cost)
                    stock_energy = energy * stock_cap // cap
                    stock_cost = max(1, min(cost, cap) * stock_cap // cap) if cost else 0
                    self.assertEqual(drawn, plain.hud(stock_cap, stock_energy, stock_cost))
                    self.assertLessEqual(len(drawn[FILL]), len(drawn[FRAME]))
        v = self.village(9999)
        self.assertEqual(len(v.hud(9999, 9999)[FILL]), FRAME_PIXELS // 4, "a full village fills the whole frame")

    def test_the_bar_with_both_rows(self):
        v = self.village(9999, growing=True)
        drawn = v.hud(9999, 9999)
        self.assertEqual((len(drawn[FRAME]), len(drawn[FILL])), (FRAME_PIXELS // 4, FRAME_PIXELS // 4))
        v = self.village(2000, growing=True)
        drawn = v.hud(2300, 1150)          # 1,150 in the normal game's terms, half full
        self.assertEqual(len(drawn[FRAME]), FRAME_PIXELS // 4)
        self.assertEqual(len(drawn[FILL]), (FRAME_PIXELS * (575 * 1000 // 1150) // 1000) // 4)

    def test_the_sparkles_read_the_normal_games_cap(self):
        for maximum in (2000, 5000, 9999):
            v = self.village(maximum)
            for stock_cap in (10, 50, 400, 999, 1000):
                for site in (SPARKLE_CHANCE, SPARKLE_LENGTH):
                    with self.subTest(maximum=maximum, cap=stock_cap, site=hex(site)):
                        self.assertEqual(v.sparkle_cap(site, stretched(stock_cap, maximum)), stock_cap)
        plain = self.village(1000)
        self.assertEqual(plain.sparkle_cap(SPARKLE_CHANCE, 700), 700)

    def test_the_divine_energy_never_passes_the_cap(self):
        """The game's own adder 0x424F80 (every gain, Blessings Day's top-up, Recharge God Powers' fill) keeps the
        Divine Energy at most the stretched cap."""
        v = self.village(9999)
        v.village(150, energy=0)
        v.update()
        for gain, want in ((5000, 5000), (4999, 9999), (1, 9999)):
            v.call(0x424F80, [gain], ecx=v.manager)
            self.assertEqual(v.i32(v.manager + ENERGY), want)

    def test_another_game_or_no_file(self):
        v = self.village(9999, start=False)
        for game in (1, 2, 3, 4):
            v.export("VvfpStartup", game, 0)
        self.assertEqual(v.export("VvfpDivineEnergyCapInstalled"), 0)
        self.assertEqual(self.written(v, {**SITES, **GROWING_SITES}), [])
        # No file: the older row alone (its four sites), as before this row.
        v = self.village(None)
        self.assertEqual((v.export("VvfpDivineEnergyCapInstalled"), v.export("VvfpDivineEnergyCapMax")), (1, 0))
        self.assertEqual(self.written(v, {**SITES, **GROWING_SITES}), [0x4250E2, 0x44321E, 0x4250B4, 0x4250D8])

    def test_unreadable_numbers(self):
        for setting, want in ((b"max_energy=99999\n", 9999), (b"max_energy=12\n", 0), (b"garbage", 0),
                              (b"  max_energy = 2500 \r\nkeep_growing = 0\r\n", 2500), (b"", 0)):
            with self.subTest(setting=setting):
                v = Village(render(5, with_requirements(5, [ROW]), "collection_progression"), setting)
                v.export("VvfpStartup", 5, 0)
                self.assertEqual(v.export("VvfpDivineEnergyCapMax"), want)

    def test_all_or_none(self):
        for sites, growing in ((SITES, False), ({**SITES, **GROWING_SITES}, True)):
            for va, stock in sites.items():
                with self.subTest(site=hex(va), growing=growing):
                    rows = [ROW] + ([OLDER] if growing else [])
                    exe = bytearray(render(5, with_requirements(5, rows), "collection_progression"))
                    exe[va - 0x400000 + len(stock) - 1] ^= 0x01
                    v = Village(bytes(exe), choice(9999, growing))
                    v.export("VvfpStartup", 5, 0)
                    self.assertEqual(v.export("VvfpDivineEnergyCapInstalled"), 0)
                    for other, other_stock in sites.items():
                        if other != va:
                            self.assertEqual(v.read(other, len(other_stock)), other_stock, "none written")


def _files(folder: Path) -> dict[str, bytes]:
    """Every file of an output folder but the two reports, which describe each build (its folder and time)."""
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*")
            if p.is_file() and p.name not in ("VVFP Patch Log.json", "VVFP Transparency Log.txt")
            and not p.name.endswith((".patch-log.json", ".transparency.json"))}


@unittest.skipIf(_skip(), _skip() or "")
class RePatch(unittest.TestCase):
    """A re-patch over an earlier output is the build that never had the other row: "VVFP Max Divine Energy.txt" is
    the patcher's own file, so an old copy is never carried over (Codex on #1015)."""

    def tearDown(self) -> None:
        patcher.set_max_divine_energy(patcher.MAX_DIVINE_ENERGY_DEFAULT)

    def test_the_file_is_the_patchers_own(self):
        import types
        import tempfile
        import patcher_files
        with tempfile.TemporaryDirectory() as work:
            owned = patcher._patcher_owned_companion_keys(types.SimpleNamespace(id="vv5"), Path(work))
        self.assertIn(patcher_files.installed_relative_path(CHOICE).as_posix().casefold(), owned)

    def _builds(self, first: list[str], second: list[str], maximum: int):
        """Patch `first` at `maximum`, re-patch `second` over it, and build `second` fresh: (re-patched, fresh)."""
        import shutil
        import tempfile
        work = tempfile.TemporaryDirectory(prefix="vvfp_mde_")
        self.addCleanup(work.cleanup)
        base = Path(work.name)
        (base / "game").mkdir()
        source = base / "game" / stock_path(5).name
        shutil.copy2(stock_path(5), source)

        def build(root: Path, ids: list[str], overwrite: bool = False) -> Path:
            patcher.set_max_divine_energy(maximum)
            output, _ = patcher.apply_patch(source, patch_mode="stock", overwrite=overwrite,
                                            fun_patch_ids=ids, output_root=root)
            return output

        build(base / "out", first)
        again = build(base / "out", second, overwrite=True)
        fresh = build(base / "fresh", second)
        return again, fresh

    def _village(self, exe: Path) -> Village:
        found = list(exe.parent.rglob(CHOICE))
        v = Village(exe.read_bytes(), found[0].read_bytes() if found else None)
        v.export("VvfpStartup", 5, 0)
        return v

    def test_slider_then_only_continues_to_increase(self):
        again, fresh = self._builds([ROW, OLDER], [OLDER], 5000)
        self.assertEqual(_files(again.parent), _files(fresh.parent))
        self.assertEqual(list(again.parent.rglob(CHOICE)), [], "the old slider file is not carried over")
        v = self._village(again)
        self.assertEqual((v.export("VvfpDivineEnergyCapInstalled"), v.export("VvfpDivineEnergyCapMax")), (1, 0))
        self.assertEqual([va for va, stock in {**SITES, **GROWING_SITES}.items()
                          if v.read(va, len(stock)) != stock], [0x4250E2, 0x44321E, 0x4250B4, 0x4250D8])
        v.village(150)
        self.assertEqual(v.update()[0], 1150, "the older row alone: no stretch")

    def test_only_continues_to_increase_then_the_slider_alone(self):
        again, fresh = self._builds([OLDER], [ROW], 5000)
        self.assertEqual(_files(again.parent), _files(fresh.parent))
        written = list(again.parent.rglob(CHOICE))
        self.assertEqual(len(written), 1)
        self.assertEqual(written[0].read_bytes(), choice(5000, False), "keep_growing follows this build's rows")
        v = self._village(again)
        self.assertEqual((v.export("VvfpDivineEnergyCapInstalled"), v.export("VvfpDivineEnergyCapMax")), (1, 5000))
        v.village(150)
        self.assertEqual(v.update()[0], 5000, "the slider alone: the final 1,000 becomes 5,000, no further growth")


if __name__ == "__main__":
    unittest.main()
