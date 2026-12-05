"""Island events' choices in the game's Burweed (all five games).

The owner (2026-12-05): "for the events the game should use Burweed" -- asked which parts: "the choices".  And the
standing rule: every island event uses the IN-GAME fonts, never a system font.  So the choices of a new island event's
one popup (the rows "VVFP Scrolling Popups.dll" draws after the text: More Island Events, the Isola Grand Event
Collection, Custom Island Events) are drawn in ldwBurweed27, the font the game's own answer buttons draw their labels
in; the title and the text keep the dialog's own ldwarialbold.

Proofs:
  * the font: each game makes ldwBurweed27 with its own constructor, which gives the font object the virtual table
    native/shared/scroll_popup.h names (burweed_vtable), and makes that object the drawing context's default font
    ([ctx+0x5C], the one-line setter right after) -- read here from the stock executables;
  * the coverage: in every game Burweed holds exactly the characters ldwarialbold holds (A New Home and The Lost
    Children: letters, digits and a few signs; the later three: ASCII and Latin-1), so no choice loses a letter the
    text's font would have drawn; what neither holds is extended the same way for both by Render Unicode with In-Game
    Fonts (native/vvfp_unicode_text: extend_font for each of the two fonts);
  * EMULATION (tests/scrolling_popups_emulation.py: the published build, the game's own fonts made by the game's own
    code, the dialog's own constructor and draw): with the drawing context's default font the game's Burweed, as the
    running game has it, every glyph of every choice comes from ldwBurweed27's picture and every glyph of the text and
    the title from ldwarialbold's; a long choice wraps into as many lines as it needs inside its row and none of its
    words is lost; with any other default font (not the game's Burweed) the choices keep the text's own in-game font
    -- never a font outside the game.

Pictures of a popup with choices in each game are written when EVENT_CHOICES_PICTURES names a folder.
"""
from __future__ import annotations

import json
import os
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

try:
    import pefile
    from capstone import CS_ARCH_X86, CS_MODE_32, Cs
    HAVE_DISASSEMBLER = True
except ImportError:  # pragma: no cover
    HAVE_DISASSEMBLER = False

try:
    import unicorn  # noqa: F401
    HAVE_EMULATOR = True
except ImportError:  # pragma: no cover
    HAVE_EMULATOR = False

NAMES = {1: "A New Home", 2: "The Lost Children", 3: "The Secret City", 4: "The Tree of Life", 5: "New Believers"}
STOCK = {g: ROOT / "research" / "stock-executables" / f"Virtual Villagers - {n}.exe" for g, n in NAMES.items()}
IMAGES = ROOT / "research" / "game-images"
TEST_DLL = ROOT / "tests" / "test_dlls" / "VVFP Scrolling Popups.test.dll"
HAVE_STOCK = HAVE_DISASSEMBLER and all(p.is_file() for p in STOCK.values())
HAVE_ALL = (HAVE_EMULATOR and HAVE_STOCK and TEST_DLL.is_file()
            and all((IMAGES / f"Virtual Villagers - {n}" / "Images" / "ldwBurweed27.png").is_file()
                    for n in NAMES.values()))
PICTURES = Path(os.environ["EVENT_CHOICES_PICTURES"]) if os.environ.get("EVENT_CHOICES_PICTURES") else None
HEADER = ROOT / "native" / "shared" / "scroll_popup.h"
SETTER = bytes.fromhex("8B018B4C24048948 5CC20400".replace(" ", ""))   # mov eax,[ecx]; mov ecx,[esp+4];
                                                                      # mov [eax+0x5C],ecx; ret 4

TITLE = b"The Parent's Lesson"
TEXT = (b"Ana, a child in the village, has been testing the patience of the adults. Kalani decides it is time to "
        b"teach an important lesson.\n\nWhich lesson should Kalani teach?")
LABELS = [b"Honesty", b"Patience and perseverance", b"Kindness and sharing",
          b"Teach her that every villager, young or old, deserves to be listened to before anyone decides what "
          b"happens next, even when the answer seems obvious"]
ENC_BUTTON_H = 32                 # A New Home's and The Lost Children's answer picture (ultra_wide_button.png)


def burweed_vtables() -> dict[int, int]:
    """scroll_popup.h's burweed_vtable of each game's row (the row's last value)."""
    header = HEADER.read_text(encoding="utf-8")
    table = header.split("static const sp_game SP_GAMES[6]")[1]
    out = {}
    for game in NAMES:
        row = table.split(f"/* vv{game} */")[0].rsplit("/*", 1)[-1]
        out[game] = int(re.findall(r"0x([0-9A-F]+)u", row)[-1], 16)
    return out


class TheFont(unittest.TestCase):
    def test_the_rows_and_the_emulation_name_the_same_tables(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("sp_builder", ROOT / "scripts" / "build_scrolling_popups_features.py")
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        self.assertEqual(builder.BURWEED_VTABLE, burweed_vtables())
        for game in NAMES:
            row = json.loads((ROOT / "data" / f"vv{game}_scrolling_popups_feature.json").read_text(encoding="utf-8"))
            self.assertIn(f"0x{builder.BURWEED_VTABLE[game]:X}", json.dumps(row))
        if HAVE_EMULATOR:
            import scrolling_popups_emulation as spe
            self.assertEqual({int(k[2:]): v[1] for k, v in spe.BURWEED.items()}, burweed_vtables())

    def test_burweed_holds_what_the_text_font_holds(self):
        tables = json.loads((ROOT / "data" / "vv_font_tables.json").read_text(encoding="utf-8"))["games"]
        for game in NAMES:
            fonts = tables[str(game)]
            fonts = {f["key"]: f for f in (fonts if isinstance(fonts, list) else fonts["fonts"])}
            with self.subTest(game=game):
                burweed = {e[0] & 0xFF for e in fonts["burweed"]["entries"]}
                arial = {e[0] & 0xFF for e in fonts["arialbold"]["entries"]}
                self.assertEqual(burweed, arial)
                self.assertTrue(set(range(ord("A"), ord("Z") + 1)) | set(range(ord("a"), ord("z") + 1))
                                | set(range(ord("0"), ord("9") + 1)) | {ord(" "), ord("'"), ord(","), ord(".")}
                                <= burweed)
                if game >= 3:
                    self.assertTrue(set(range(0x20, 0x7F)) | set(range(0xC0, 0x100)) <= burweed, "ASCII, Latin-1")

    @unittest.skipUnless(HAVE_STOCK, "needs pefile, capstone and the stock executables")
    def test_the_table_is_the_games_burweed_and_its_default_font(self):
        md = Cs(CS_ARCH_X86, CS_MODE_32)
        tables = json.loads((ROOT / "data" / "vv_font_tables.json").read_text(encoding="utf-8"))["games"]
        vtables = burweed_vtables()
        for game, name in NAMES.items():
            with self.subTest(game=game):
                fonts = tables[str(game)]
                fonts = {f["key"]: f for f in (fonts if isinstance(fonts, list) else fonts["fonts"])}
                ctor = int(fonts["burweed"]["constructor"], 16)
                arial_ctor = int(fonts["arialbold"]["constructor"], 16)
                pe = pefile.PE(str(STOCK[game]), fast_load=True)
                image = pe.get_memory_mapped_image()

                def written_vtable(at: int) -> tuple[int, list[int]]:
                    vt, pushes = None, []
                    for ins in md.disasm(image[at - 0x400000:at - 0x400000 + 0x60], at):
                        if ins.mnemonic == "mov" and ins.op_str.startswith("dword ptr [esi], 0x"):
                            vt = int(ins.op_str.split(", ")[1], 16)
                        if ins.mnemonic == "push" and ins.op_str.startswith("0x"):
                            pushes.append(int(ins.op_str, 16))
                        if ins.mnemonic == "ret":
                            break
                    return vt, pushes

                vt, pushes = written_vtable(ctor)
                self.assertEqual(vt, vtables[game], "the constructor's own virtual table")
                self.assertNotEqual(written_vtable(arial_ctor)[0], vt, "ldwarialbold's is another")
                self.assertIn(int(fonts["burweed"]["table"], 16), pushes)
                names = [image[p - 0x400000:p - 0x400000 + 16].split(b"\0")[0] for p in pushes]
                self.assertIn(b"ldwBurweed27", names)
                # The start-up's one call of it: the object made, then the drawing context's default font.
                text = next(s for s in pe.sections if s.Name.startswith(b".text"))
                calls = []
                for off in range(text.VirtualAddress, text.VirtualAddress + text.Misc_VirtualSize - 5):
                    if image[off] == 0xE8 and 0x400000 + off + 5 + struct.unpack_from("<i", image, off + 1)[0] == ctor:
                        calls.append(0x400000 + off)
                self.assertTrue(calls)
                default_set = False
                for at in calls:
                    for ins in md.disasm(image[at - 0x400000:at - 0x400000 + 0x40], at):
                        if ins.mnemonic == "call" and ins.address > at:
                            target = int(ins.op_str, 16)
                            if image[target - 0x400000:target - 0x400000 + len(SETTER)] == SETTER:
                                default_set = True
                                break
                self.assertTrue(default_set, "made the drawing context's default font ([ctx+0x5C])")


@unittest.skipUnless(HAVE_ALL, "needs unicorn, the stock executables, the game images and the test build")
class TheChoices(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import scrolling_popups_emulation as spe
        cls.spe = spe
        cls.dialogs = {game: spe.Dialog(f"vv{game}", game_default_font=True) for game in NAMES}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dialogs.clear()

    def open(self, d, game: int, labels: list[bytes]) -> dict:
        d.picks = []
        op = {"labels": list(labels), "reserve": 0}
        if game <= 2:
            op["reserve"] = 5 * ENC_BUTTON_H // 2
            d.make_event("choice", TITLE + b"\n\n\n\n\n\n" + TEXT, one_popup=op, button_h=ENC_BUTTON_H)
        else:
            op["reserve"] = 5 * d.picture_of(d.g["ok_id"])[2] // 2
            d.make(TEXT, choices=True, title=TITLE, one_popup=op)
        return op

    def to_bottom(self, d, blits) -> list:
        """Scrolled to the end when the popup scrolls (the wheel over it), else as drawn."""
        if not d.view()["vbar"]:
            return blits
        left, top, right, bottom = d.panel()
        d.mouse(1, (left + right) // 2, (top + bottom) // 2)
        d.wheel(-100)
        return d.draw()

    def row_glyphs(self, d, blits) -> list:
        rows = d.row_list()
        return [b for b in d.glyph_blits(blits)
                if any(top <= b[3][1] < top + h for top, h, _lines in rows)]

    def test_the_choices_are_burweed_and_the_text_is_not(self):
        for game in NAMES:
            with self.subTest(game=game):
                d = self.dialogs[game]
                self.assertEqual(d.u32(d.burweed), self.spe.BURWEED[f"vv{game}"][1], "the game's own Burweed")
                self.open(d, game, LABELS[:3])
                blits = d.draw()
                rows = d.view_rows()
                self.assertEqual(rows["n"], 3)
                choices = self.row_glyphs(d, blits)
                text = [b for b in d.glyph_blits(blits) if b not in choices]
                self.assertTrue(choices, "the labels are drawn")
                self.assertEqual([b for b in choices if b not in d.blits_of_font(choices, "ldwBurweed27")], [],
                                 "every glyph of every choice is Burweed's")
                self.assertTrue(text)
                self.assertEqual([b for b in text if b not in d.blits_of_font(text, "ldwarialbold")], [],
                                 "the title and the text keep the dialog's own font")
                # Each label is drawn whole on one line: a glyph for each of its characters (a space is a glyph).
                self.assertEqual([n for _t, _h, n in d.row_list()], [1, 1, 1])
                self.assertEqual(len(choices), sum(len(label) for label in LABELS[:3]))

    def test_a_long_choice_wraps_inside_its_row_whole(self):
        for game in NAMES:
            with self.subTest(game=game):
                d = self.dialogs[game]
                self.open(d, game, LABELS)
                blits = self.to_bottom(d, d.draw())
                rows = d.row_list()
                view = d.view_rows()
                self.assertEqual(len(rows), 4)
                long_top, long_h, lines = rows[3]
                self.assertGreater(lines, 1, "the long choice takes several lines")
                self.assertGreater(long_h, rows[0][1], "its row grows to hold them")
                glyphs = [b for b in self.row_glyphs(d, blits) if long_top <= b[3][1] < long_top + long_h]
                # Every character, less the spaces its lines were broken at.
                self.assertEqual(len(glyphs), len(LABELS[3]) - (lines - 1), "not one letter is lost")
                for b in glyphs:
                    self.assertGreaterEqual(b[3][0], view["x"])
                    self.assertLessEqual(b[3][0] + b[1][2], view["x"] + view["w"], "inside its row")
                    self.assertLessEqual(b[3][1] + b[1][3], long_top + long_h)
                self.assertEqual(d.blits_of_font(glyphs, "ldwBurweed27"), glyphs)
                # The scrolled popup keeps the long row inside the box shown.
                v = d.view()
                self.assertGreaterEqual(long_top, v["box_y"])
                self.assertLessEqual(long_top + long_h, v["box_y"] + v["box_h"])

    def test_pictures(self):
        if PICTURES is None:
            self.skipTest("EVENT_CHOICES_PICTURES names no folder")
        PICTURES.mkdir(parents=True, exist_ok=True)
        for game in NAMES:
            with self.subTest(game=game):
                d = self.dialogs[game]
                self.open(d, game, LABELS)
                blits = d.draw()
                d.save_picture(blits, PICTURES / f"vv{game}_event_choices_burweed.png")
                if d.view()["vbar"]:
                    d.save_picture(self.to_bottom(d, blits), PICTURES / f"vv{game}_event_choices_burweed_scrolled.png")


@unittest.skipUnless(HAVE_ALL, "needs unicorn, the stock executables, the game images and the test build")
class NoBurweedDefault(unittest.TestCase):
    """The drawing context's default font is not the game's Burweed at the moment (here: ldwarialbold, the dialog's
    own): the choices keep the text's own in-game font -- never another."""

    def test_the_choices_keep_the_texts_font(self):
        import scrolling_popups_emulation as spe
        for game in (1, 3):
            with self.subTest(game=game):
                d = spe.Dialog(f"vv{game}")
                op = {"labels": list(LABELS[:2]), "reserve": 0}
                if game <= 2:
                    op["reserve"] = 5 * ENC_BUTTON_H // 2
                    d.make_event("choice", TITLE + b"\n\n\n\n\n\n" + TEXT, one_popup=op, button_h=ENC_BUTTON_H)
                else:
                    op["reserve"] = 5 * d.picture_of(d.g["ok_id"])[2] // 2
                    d.make(TEXT, choices=True, title=TITLE, one_popup=op)
                blits = d.draw()
                rows = d.row_list()
                glyphs = [b for b in d.glyph_blits(blits) if any(t <= b[3][1] < t + h for t, h, _n in rows)]
                self.assertTrue(glyphs)
                self.assertEqual(d.blits_of_font(glyphs, "ldwarialbold"), glyphs)
                self.assertEqual(len(glyphs), sum(len(label) for label in LABELS[:2]))


if __name__ == "__main__":
    unittest.main()
