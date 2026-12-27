"""New Believers' "Recharge God Powers" (the owner, 2026-12-07: "please add an upgrade for 1,000 tech points to recharge
God Powers in the tech screen menu", then "or make it 2,000"; 2026-12-11: the button "should probably be renamed
"Recharge God Powers"", "should cost 0 with the "upgrades cost 0 tech points" patch" and "pressing the recharge god
powers button should bring up a windows confirmation prompt ... instead of a message in the game messages bar").

EMULATED, on the executable the patcher renders for the row, in each of the three public modes and with 256 Villagers
(Experimental):

* "VVFP Recharge God Powers.dll" is started as VVFP More Companions.dll starts it (VvfpStartup(5, ...));
* the Tech screen constructor's Back button allocation (0x440738..0x44073F) runs with the button routines stood in for
  (operator new 0x47BBDC, the image manager 0x44FBB0, the picture 0x44FA20, the constructor 0x401BD0, the label
  0x4015D0, the attach 0x40C680: each recorded);
* the Tech screen's click handler 0x4415F0 runs, whole, with its message 8 and the button's id; the game's own Divine
  Energy adder 0x424F80 and tech point adder 0x4237B0 run; stood in for: the screen refresh 0x450D40, the adder's
  display refresh 0x450530 / 0x4500D0, the sound 0x44C440, the clock 0x4036E0 and the statistics call 0x413450;
* its Windows boxes are recorded (their text) and answered (OK or Cancel); "VVFP Story Upgrades.dll" is stood in for
  by a module whose VvfpStoryActive answers 1 (the upgrades free) or 0 (they cost tech points).
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_fun_patcher as patcher  # noqa: E402

try:
    from test_companion_installs_all_or_none import HAVE_EMULATOR, Machine, render, stock_path, with_requirements
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

ROW = "vv5_recharge_god_powers"
NAME = "Recharge God Powers"
DLL_NAME = "VVFP Recharge God Powers.dll"
DLL = ROOT / "assets" / "recharge_god_powers" / DLL_NAME
FEATURE = ROOT / "data" / f"{ROW}_feature.json"
MODES = ("stock", "collection_progression", "immediate_fixed")

SITES = {0x440738: bytes.fromhex("6A14E89DB40300"),
         0x441608: bytes.fromhex("83FE0C0F87D6000000")}
MAKE_SITE, MAKE_BACK, CLICK = 0x440738, 0x44073F, 0x4415F0
MANAGER_WORD, ENERGY, CAP, TECH, MESSAGE = 0x4DACE0, 0x17D64, 0x17D60, 0x51D5F8, 0x520F68
BUTTON_ID, PRICE = 0x5247, 2000
BOUGHT, FULL, POOR, NO_VILLAGE, REFUSED, CANCELLED = 1, 2, 3, 4, 5, 6
WIDE_IMAGE, BUTTON_X, BUTTON_Y = 0x65, 562, 674     # ultra_wide_button.png, three 401 x 42 frames
LABEL = "Recharge God Powers"
GAME_WINDOW, STORY_MODULE = 0x00C0FFEE, 0x6F000000
IDOK, IDCANCEL = 1, 2
MB_OKCANCEL, MB_ICONQUESTION, MB_ICONINFORMATION = 0x1, 0x20, 0x40


class TechScreen(Machine):
    """The rendered game and the companion; the Tech screen's button allocation and click handler."""

    def __init__(self, exe: bytes, *, story_free: bool | None = None):
        super().__init__(exe, DLL)
        self.manager = self.alloc(0x18000)
        self.screen = self.alloc(0x200)
        self.made: list[tuple] = []
        self.sounds: list[int] = []
        self.news: list[int] = []
        self.boxes: list[tuple[int, str, str, int]] = []      # (owner, text, title, type)
        self.answers: list[int] = []                           # the boxes' answers, in order (then OK)
        # "VVFP Story Upgrades.dll": not loaded (None), or loaded with VvfpStoryActive(5) answering 1 / 0.
        self.story_free = story_free
        self.story_asked: list[int] = []
        active = self.alloc(0x10)
        self.stub(active, lambda p: (self.story_asked.append(p.arg(0)), (1 if self.story_free else 0, 4))[1])
        self.story_active = active
        self.api_handlers["GetModuleHandleA"] = lambda p: (
            STORY_MODULE if self.story_free is not None and p.cstring(p.arg(0)) == "VVFP Story Upgrades.dll"
            else 0, 4)
        self.api_handlers["GetProcAddress"] = lambda p: (
            self.story_active if p.arg(0) == STORY_MODULE and p.cstring(p.arg(1)) == "VvfpStoryActive" else 0, 8)
        self.api_handlers["MessageBoxW"] = self._box
        self.stub(0x47BBDC, lambda p: (self.news.append(p.arg(0)), (self.alloc(max(p.arg(0), 4)), 0))[1])
        self.stub(0x44FBB0, lambda p: (0x7700, 0))
        self.stub(0x44FA20, lambda p: (0x7800 + p.arg(0), 4))
        self.stub(0x401BD0, lambda p: (self.made.append(("button", p.reg("ecx")) + tuple(p.arg(i) for i in range(6))),
                                       (p.reg("ecx"), 0x18))[1])
        self.stub(0x4015D0, lambda p: (self.made.append(("label", p.reg("ecx"), p.cstring(p.arg(0)),
                                                         p.arg(1), p.arg(2), p.arg(3))), (0, 0x14))[1])
        self.stub(0x40C680, lambda p: (self.made.append(("attach", p.reg("ecx"), p.arg(0))), (0, 4))[1])
        self.stub(0x450D40, lambda p: (0, 0))
        self.stub(0x450530, lambda p: (0x7900, 0))
        self.stub(0x4500D0, lambda p: (0, 0))
        self.stub(0x44C440, lambda p: (self.sounds.append(p.arg(0)), (0, 4))[1])
        self.stub(0x4036E0, lambda p: (1000, 0))
        self.stub(0x413450, lambda p: (0, 8))

    def _box(self, p) -> tuple[int, int]:
        self.boxes.append((p.arg(0), p.wstring(p.arg(1)), p.wstring(p.arg(2)), p.arg(3)))
        return (self.answers.pop(0) if self.answers else IDOK), 16

    # The game's window: the foreground window, on the game's own thread.
    def _api_GetForegroundWindow(self):
        return GAME_WINDOW, 0

    def _api_GetWindowThreadProcessId(self):
        return 0x1234, 8                                       # Machine's GetCurrentThreadId: the game's thread

    def _api_EnumThreadWindows(self):
        return 1, 12

    def texts(self) -> list[str]:
        return [b[1] for b in self.boxes]

    def village(self, *, energy: int, cap: int, tech: int, there: bool = True) -> None:
        self.put32(MANAGER_WORD, self.manager if there else 0)
        self.put32(self.manager + ENERGY, energy)
        self.put32(self.manager + CAP, cap)
        self.put32(TECH, tech)
        self.write(MESSAGE, b"\0")
        self.put32(MESSAGE + 0x100, 0)
        self.sounds = []
        self.boxes = []

    def i32(self, va: int) -> int:
        value = self.u32(va)
        return value - (1 << 32) if value & 0x80000000 else value

    def click(self, id_: int) -> int:
        return self.call(CLICK, [8, id_], ecx=self.screen) & 0xFF

    def state(self) -> tuple[int, int]:
        return self.i32(self.manager + ENERGY), self.i32(TECH)

    def message(self) -> str:
        return self.cstring(MESSAGE)


def _skip() -> str | None:
    if not HAVE_EMULATOR:
        return "unicorn/pefile not installed"
    if not stock_path(5).is_file():
        return "stock executable not present (inputs/)"
    if not DLL.is_file():
        return f"{DLL} missing"
    return None


class TheRow(unittest.TestCase):
    def test_the_row(self):
        row = json.loads(FEATURE.read_text(encoding="utf-8"))
        self.assertEqual((row["id"], row["name"], row["game_id"]), (ROW, NAME, "vv5"))
        self.assertEqual((row["dependencies"], row["patches"]), ([], []))
        self.assertIn("It costs 2,000 tech points and fills Divine Energy", row["description"])
        self.assertIn('Adds a "Recharge God Powers" button', row["description"])
        self.assertNotIn("Refill", row["description"])
        for bold in ("**Each purchase is logged**",
                     "**Costs 0 tech points when \"Story / Cheat Upgrades\" is on and \"Story / Cheat Upgrades cost "
                     "Tech Points\" is off**",
                     "**Needs no other patch; works in every population mode.**"):
            self.assertIn(bold, row["description"])
        self.assertEqual([c["destination"] for c in row["companion_files"]], [DLL_NAME])
        self.assertEqual([(int(d["va"], 16), bytes.fromhex(d["stock_bytes"])) for d in row["runtime_detours"]],
                         list(SITES.items()))
        self.assertIn(ROW, {p.id for p in patcher.load_public_fun_patches()})
        # bit 30 of the append-only third word
        self.assertEqual(patcher.STARTUP_LOADER_COMPANIONS_3.index(DLL_NAME), 30)
        header = (ROOT / "native" / "shared" / "startup_companions_3.h").read_text(encoding="utf-8")
        self.assertIn(f'"{DLL_NAME}"', header)

    def test_defaults(self):
        """On in Default Patches and in Owner's Defaults (the owner's own request)."""
        from vv_fun_patcher_gui import default_fun_patch_selection, owners_default_fun_patch_selection
        self.assertEqual((default_fun_patch_selection(ROW), owners_default_fun_patch_selection(ROW)), (True, True))

    def test_registered_bundled_documented(self):
        release = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        guide = json.loads((ROOT / "data" / "how_to_use.json").read_text(encoding="utf-8"))
        how = (ROOT / "How to Use.txt").read_text(encoding="utf-8")
        log = (ROOT / "docs" / "transparency-log.md").read_text(encoding="utf-8")
        row = json.loads(FEATURE.read_text(encoding="utf-8"))
        for path in (f"assets/recharge_god_powers/{DLL_NAME}", f"data/{ROW}_feature.json"):
            self.assertIn(f'"{path}"', release)
        self.assertIn(f"- Patch ID: `{ROW}`", readme)
        self.assertIn(row["description"], readme)
        whats_new = readme.split("## What's new in v1.35.103")[1].split("\n## ")[0]
        self.assertIn(f"- **{NAME}** (New Believers, new;", whats_new)
        self.assertEqual(len([e for e in guide["patches"] if ROW in e.get("ids", [])]), 1)
        self.assertIn(NAME.upper() + " (NEW BELIEVERS)", how)
        self.assertIn(f"#### {NAME} (`{ROW}`)", log)

    def test_the_whole_label_fits_on_one_line(self):
        """"Recharge God Powers", whole, on one line in the game's own ldwBurweed27 (the renderer's default font a
        button's label is drawn in; glyph widths x2 - x1, spacing 0, 27 high) inside the drawn stone of the game's
        wide answer button (ultra_wide_button.png, image 0x65: three 401 x 42 frames, drawn x 2..398, y 2..41), and
        the button on the screen, clear of the Tech screen's other controls."""
        import re
        import vv_font_glyphs as glyphs
        entries = glyphs.entries("vv5", "ldwBurweed27")
        width = {e[0]: e[3] - e[1] for e in entries}
        self.assertEqual(glyphs.spacing("vv5", "ldwBurweed27"), 0)
        measure = lambda text: sum(width[ord(c)] for c in text)  # noqa: E731
        self.assertEqual(measure(LABEL), 227)
        self.assertGreater(measure("Recharge"), 93, "why the Back button's 93-pixel stone cannot hold it")
        self.assertLessEqual(measure(LABEL), 398 - 2 - 2 * 8, "with room at both ends of the stone")
        self.assertLessEqual(max(e[4] - e[2] for e in entries), 42 - 2 * 2)
        frame_w, frame_h = 401, 42
        # On the 1024 x 768 screen, inside the right-hand panel (x 515..1010), above the bottom bar (y 722: Back
        # x 40..133 and the message line at y 742), below the panel's lowest power circle (y 622), and right of the
        # technologies' rows and their buttons (x < 510).
        self.assertTrue(515 <= BUTTON_X and BUTTON_X + frame_w <= 1010)
        self.assertTrue(622 < BUTTON_Y and BUTTON_Y + frame_h < 722)
        self.assertLessEqual(abs((BUTTON_X - 515) - (1010 - (BUTTON_X + frame_w))), 1, "centered under the panel")
        source = (ROOT / "native" / "vvfp_recharge_god_powers" / "vvfp_recharge_god_powers.c").read_text(
            encoding="utf-8")
        self.assertIn(f"#define RG_BUTTON_X {BUTTON_X} ", source)
        self.assertIn(f"#define RG_BUTTON_Y {BUTTON_Y} ", source)
        self.assertIn(f"#define RG_WIDE_IMAGE 0x{WIDE_IMAGE:X} ", source)
        self.assertEqual(re.findall(r'\.button", "([^"]*)"', source), [LABEL])
        self.assertNotIn("Refill", source)

    def test_the_wide_picture_is_the_games_answer_button(self):
        """Image 0x65 of the stock image table (0x4CEFB8..0x4D3068, 0x30 bytes a row: id, file, columns) is
        ultra_wide_button.png in three columns: the picture New Believers' island-event dialogs make their answer
        buttons with (native/shared/scroll_popup.h).  The game finds a row by its id (0x44F760: the row of that
        index when its id matches, else the first row with that id), so the rows are searched the same way."""
        if not stock_path(5).is_file():
            self.skipTest("stock executable not present (inputs/)")
        import struct
        import pefile
        pe = pefile.PE(str(stock_path(5)))
        base = pe.OPTIONAL_HEADER.ImageBase
        image = pe.get_memory_mapped_image()
        rows = [struct.unpack("<3I", image[row - base:row - base + 12]) for row in range(0x4CEFB8, 0x4D3068, 0x30)]
        found = [(id_, va, columns) for id_, va, columns in rows if id_ == WIDE_IMAGE]
        self.assertTrue(found, "no row has the id")
        id_, name_va, columns = found[0]
        name = image[name_va - base:image.index(b"\0", name_va - base)].decode()
        self.assertEqual((id_, name, columns), (WIDE_IMAGE, "ultra_wide_button.png", 3))

    def test_the_dll_exports_imports_and_shows_no_debug_text(self):
        try:
            import pefile
        except ImportError:
            self.skipTest("pefile is not installed")
        pe = pefile.PE(str(DLL))
        names = sorted(e.name.decode() for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name)
        self.assertEqual(names, ["VvfpRechargeGodPowersInstalled", "VvfpRechargeGodPowersState", "VvfpStartup"])
        imports = {i.name.decode() for e in pe.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name}
        self.assertEqual(imports & {"LoadLibraryA", "LoadLibraryW", "OutputDebugStringA", "OutputDebugStringW",
                                    "MessageBoxA", "CreateFileA", "DeleteFileW",
                                    "MoveFileW", "RegSetValueExW", "Sleep", "CreateThread"}, set())
        # Its boxes are MessageBoxW (vvfp_message_box: a translation is never read in the ANSI code page).
        self.assertIn("MessageBoxW", imports)
        source = (ROOT / "native" / "vvfp_recharge_god_powers" / "vvfp_recharge_god_powers.c").read_text(
            encoding="utf-8")
        self.assertNotIn("OutputDebugString", source)

    def test_the_stock_sites(self):
        """The stock bytes the companion checks, and the code around them it relies on."""
        if not stock_path(5).is_file():
            self.skipTest("stock executable not present (inputs/)")
        exe = stock_path(5).read_bytes()
        at = lambda va, n: exe[va - 0x400000:va - 0x400000 + n]  # noqa: E731 -- .text is mapped 1:1 in this exe
        for va, stock in SITES.items():
            self.assertEqual(at(va, len(stock)), stock, hex(va))
        # mov edi, eax / add esp, 4 after the Back button's allocation; the Back button: image 0x48, x 40, y 722.
        self.assertEqual(at(0x44073F, 5), bytes.fromhex("8BF883C404"))
        # cmp dword [esp+8], 8 / jne / push esi / mov esi, [esp+0x10]: the click message and its id.
        self.assertEqual(at(0x4415F8, 16), bytes.fromhex("837C2408080F85E5000000568B742410"))
        # pop esi / xor al, al / pop edi / ret 8.
        self.assertEqual(at(0x4416E7, 7), bytes.fromhex("5E32C05FC20800"))
        # The stock purchase's own deduction: neg / push / mov ecx, 0x51D5F8 / call 0x4237B0.
        self.assertIn(bytes.fromhex("B9F8D55100E8"), at(0x441690, 0x20))


@unittest.skipIf(_skip(), _skip() or "")
class Recharge(unittest.TestCase):
    maxDiff = None

    def screen(self, mode="collection_progression", *, big=False, start=True, rows=None,
               story_free: bool | None = None, made: bool = True) -> TechScreen:
        rows = [ROW] + (["vv5_population_256"] if big else []) if rows is None else rows
        v = TechScreen(render(5, with_requirements(5, rows), mode), story_free=story_free)
        if start:
            v.export("VvfpStartup", 5, 0)
            self.assertEqual(v.export("VvfpRechargeGodPowersInstalled"), 1)
            if made:
                # the Tech screen is built (the button and its label) before any click
                v.call(MAKE_SITE, [], regs={"esi": v.screen}, until=MAKE_BACK)
        return v

    def test_the_button_is_made_as_the_back_button_is(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                v = self.screen(mode, made=False)
                v.call(MAKE_SITE, [], regs={"esi": v.screen}, until=MAKE_BACK)
                self.assertEqual(v.news, [0x14, 0x14], "the Recharge God Powers button, then the stock Back button")
                kinds = [m[0] for m in v.made]
                self.assertEqual(kinds, ["button", "label", "attach"])
                button = v.made[0]
                self.assertEqual(button[2:], (BUTTON_ID, 0x7800 + WIDE_IMAGE, BUTTON_X, BUTTON_Y, v.screen, 0))
                self.assertEqual(v.made[1][2], LABEL)
                colors = tuple(v.u32(0x4CD2A0 + 4 * i) for i in range(3))
                self.assertEqual(v.made[1][3:], colors, "the Back button's label colors")
                self.assertEqual(v.made[2], ("attach", v.screen, button[1]))
                self.assertNotEqual(v.reg("eax"), button[1], "eax is the Back button's memory, as stock")

    def test_a_purchase_asks_first_then_fills_to_the_cap_and_takes_2000(self):
        cases = [(mode, False) for mode in MODES] + [("immediate_fixed", True)]
        for mode, big in cases:
            for energy, cap, tech in ((0, 1000, 2000), (250, 1000, 5000), (999, 1000, 2001), (10, 1680, 123456)):
                with self.subTest(mode=mode, big=big, energy=energy, cap=cap, tech=tech):
                    v = self.screen(mode, big=big)
                    v.village(energy=energy, cap=cap, tech=tech)
                    self.assertEqual(v.click(BUTTON_ID), 0)
                    self.assertEqual(v.export("VvfpRechargeGodPowersState", 1), BOUGHT)
                    self.assertEqual(v.state(), (cap, tech - PRICE))
                    self.assertEqual(v.sounds, [0x62, 0x60])
                    self.assertEqual(len(v.boxes), 1, v.boxes)
                    owner, text, title, kind = v.boxes[0]
                    self.assertEqual((owner, title), (GAME_WINDOW, LABEL), "owned by the game's window")
                    self.assertEqual(kind & 0xF, MB_OKCANCEL)
                    self.assertTrue(kind & MB_ICONQUESTION)
                    self.assertEqual(text, f"Buy Recharge God Powers for 2,000 tech points?\r\n\r\nIt fills Divine "
                                           f"Energy from {energy} to its maximum, {cap}.\r\n\r\nPress OK to "
                                           f"confirm, or Cancel.")
                    self.assertEqual(v.message(), "", "never the Tech screen's message line")

    def test_cancel_changes_nothing(self):
        v = self.screen()
        v.village(energy=100, cap=1000, tech=9000)
        v.answers = [IDCANCEL]
        v.click(BUTTON_ID)
        self.assertEqual(v.export("VvfpRechargeGodPowersState", 1), CANCELLED)
        self.assertEqual(v.export("VvfpRechargeGodPowersState", 0), 0)
        self.assertEqual(v.state(), (100, 9000))
        self.assertEqual(v.sounds, [0x62])
        self.assertEqual(len(v.boxes), 1)
        self.assertEqual(v.message(), "")

    def test_free_with_story_cheat_upgrades(self):
        """With "Story / Cheat Upgrades" making the Origins upgrades free (its VvfpStoryActive(5) answers 1), the
        prompt names 0 tech points, nothing is taken (even with no tech points at all) and it still fills to the
        cap; with the row charging (VvfpStoryActive 0) or not loaded, the price is 2,000."""
        for tech in (0, 1999, 50000):
            with self.subTest(tech=tech):
                v = self.screen(story_free=True)
                v.village(energy=40, cap=1000, tech=tech)
                v.click(BUTTON_ID)
                self.assertEqual(v.export("VvfpRechargeGodPowersState", 1), BOUGHT)
                self.assertEqual(v.state(), (1000, tech), "0 tech points taken")
                self.assertEqual(v.story_asked, [5])
                self.assertEqual(len(v.boxes), 1)
                self.assertTrue(v.boxes[0][1].startswith("Buy Recharge God Powers for 0 tech points?"),
                                v.boxes[0][1])
                self.assertEqual(v.sounds, [0x62, 0x60])
        for story_free in (False, None):
            with self.subTest(story_free=story_free):
                v = self.screen(story_free=story_free)
                v.village(energy=40, cap=1000, tech=5000)
                v.click(BUTTON_ID)
                self.assertEqual(v.state(), (1000, 3000))
                self.assertIn("for 2,000 tech points?", v.boxes[0][1])
                v = self.screen(story_free=story_free)
                v.village(energy=40, cap=1000, tech=1999)
                v.click(BUTTON_ID)
                self.assertEqual(v.export("VvfpRechargeGodPowersState", 1), POOR)
                self.assertEqual(v.state(), (40, 1999))

    def test_the_free_purchase_is_logged_as_free(self):
        source = (ROOT / "native" / "vvfp_recharge_god_powers" / "vvfp_recharge_god_powers.c").read_text(
            encoding="utf-8")
        self.assertIn('  Cost: %s tech points%s\\n"', source)
        self.assertIn('" (free with Story / Cheat Upgrades)"', source)

    def test_again_and_again(self):
        v = self.screen()
        v.village(energy=100, cap=1000, tech=7000)
        for n, tech in enumerate((5000, 3000, 1000), 1):
            v.put32(v.manager + ENERGY, 100)
            v.click(BUTTON_ID)
            self.assertEqual(v.state(), (1000, tech))
            self.assertEqual(v.export("VvfpRechargeGodPowersState", 0), n)
        v.put32(v.manager + ENERGY, 100)
        v.click(BUTTON_ID)
        self.assertEqual(v.export("VvfpRechargeGodPowersState", 1), POOR)
        self.assertEqual(v.state(), (100, 1000), "too few tech points: nothing taken")

    def test_nothing_is_taken_when_full_or_poor(self):
        """A Windows box (OK only) says why, never the message line; no OK/Cancel prompt."""
        for energy, cap, tech, answer, text in (
                (1000, 1000, 9000, FULL, "Divine Energy is already full (1000 of 1000). Nothing was bought, and no "
                                         "tech points were taken."),
                (1680, 1680, 9000, FULL, "Divine Energy is already full (1680 of 1680). Nothing was bought, and no "
                                         "tech points were taken."),
                (1200, 1000, 9000, FULL, "Divine Energy is already full (1200 of 1000). Nothing was bought, and no "
                                         "tech points were taken."),
                (0, 1000, 1999, POOR, "Recharge God Powers costs 2,000 tech points, and your village has 1999. "
                                      "Nothing was bought."),
                (0, 1000, 0, POOR, "Recharge God Powers costs 2,000 tech points, and your village has 0. Nothing "
                                   "was bought.")):
            with self.subTest(energy=energy, cap=cap, tech=tech):
                v = self.screen()
                v.village(energy=energy, cap=cap, tech=tech)
                v.click(BUTTON_ID)
                self.assertEqual(v.export("VvfpRechargeGodPowersState", 1), answer)
                self.assertEqual(v.state(), (energy, tech))
                self.assertEqual(v.sounds, [0x62])
                self.assertEqual(v.texts(), [text])
                self.assertEqual(v.boxes[0][3] & 0xF, 0, "OK only")
                self.assertTrue(v.boxes[0][3] & MB_ICONINFORMATION)
                self.assertEqual(v.boxes[0][:1], (GAME_WINDOW,))
                self.assertEqual(v.message(), "")

    def test_no_village_no_purchase(self):
        v = self.screen()
        v.village(energy=0, cap=1000, tech=9000, there=False)
        v.click(BUTTON_ID)
        self.assertEqual(v.export("VvfpRechargeGodPowersState", 1), NO_VILLAGE)
        self.assertEqual(v.state(), (0, 9000))

    def test_other_ids_are_the_stock_handler(self):
        """Ids above 12 (and not the button) do nothing; Back (0) and a technology's "?" go on to the stock code."""
        for id_ in (13, 0x534F, 0x5246, 0x5248):
            with self.subTest(id=id_):
                v = self.screen()
                v.village(energy=0, cap=1000, tech=9000)
                self.assertEqual(v.click(id_), 0)
                self.assertEqual(v.state(), (0, 9000))
                self.assertEqual(v.sounds, [])
        v = self.screen()
        v.village(energy=0, cap=1000, tech=9000)
        v.call(CLICK, [8, 0], ecx=v.screen, until=0x441615)
        self.assertEqual(v.reg("eip"), 0x441615, "Back goes on to the stock code")

    def test_untouched_when_unticked(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                exe = render(5, with_requirements(5, ["vv5_story_cheat_upgrades"]), mode)
                for va, stock in SITES.items():
                    self.assertEqual(exe[va - 0x400000:va - 0x400000 + len(stock)], stock)
                v = TechScreen(exe)
                v.village(energy=0, cap=1000, tech=9000)
                v.click(BUTTON_ID)
                self.assertEqual(v.state(), (0, 9000))

    def test_the_install_is_refused_on_other_bytes_at_any_site(self):
        for va, stock in SITES.items():
            with self.subTest(site=hex(va)):
                exe = bytearray(render(5, with_requirements(5, [ROW]), "collection_progression"))
                exe[va - 0x400000 + len(stock) - 1] ^= 0x01
                v = TechScreen(bytes(exe))
                v.export("VvfpStartup", 5, 0)
                self.assertEqual(v.export("VvfpRechargeGodPowersInstalled"), 0)
                for other, other_stock in SITES.items():
                    if other != va:
                        self.assertEqual(v.read(other, len(other_stock)), other_stock, "none written")

    def test_another_game_installs_nothing(self):
        v = self.screen(start=False)
        for game in (1, 2, 3, 4):
            v.export("VvfpStartup", game, 0)
        self.assertEqual(v.export("VvfpRechargeGodPowersInstalled"), 0)
        for va, stock in SITES.items():
            self.assertEqual(v.read(va, len(stock)), stock)


if __name__ == "__main__":
    unittest.main()
