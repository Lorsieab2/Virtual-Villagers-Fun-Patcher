"""Custom Stuff (all five games; the owner, 2026-11-19 and 2026-12-27): the lists the player keeps, what is refused and
why, what the game is given, the window with each like's Effect, and "VVFP Custom Names.dll" on its own exports.  The
likes in the games' own code: tests/test_custom_likes.py."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_custom_stuff as cs  # noqa: E402
import vv_fun_patcher as patcher  # noqa: E402
import vv_last_names  # noqa: E402

try:
    from test_companion_installs_all_or_none import HAVE_EMULATOR, Machine, render, stock_path
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

NAMES_DLL = ROOT / "assets" / "custom_names" / "VVFP Custom Names.dll"


class TheLists(unittest.TestCase):
    def problems(self, kind: str, text: str, game: int = 3) -> dict[str, str]:
        return {c.text: c.problem for c in cs.check_entries(game, kind, text)}

    def test_what_is_kept_and_refused(self) -> None:
        stock = cs.stock_entries(3, "male")[0]
        got = self.problems("male", f"# note\n\nKaimana\nkaimana\nTwo Words\n100%\nXIV\nAbcdefghijk\n{stock}\nZoë\n")
        self.assertEqual([t for t, p in got.items() if not p], ["Kaimana", "Zoë"])
        for text, why in (("kaimana", "twice"), ("Two Words", "more than one word"), ("100%", "%"),
                          ("XIV", "Roman"), ("Abcdefghijk", "longer than 10"), (stock, "already")):
            self.assertIn(why, got[text])

    def test_letters_outside_the_games_own(self) -> None:
        got = {c.text: c for c in cs.check_entries(3, "last", "Kealoha\nŠime\nZoë\nΑλφα\n")}
        self.assertEqual({t: (c.ok, c.note) for t, c in got.items() if t != "Αλφα"},
                         {"Kealoha": (True, ""), "Šime": (True, cs.ACCENT_NOTE), "Zoë": (True, cs.ACCENT_NOTE)})
        self.assertIn("outside Windows-1252", got["Αλφα"].problem)
        self.assertEqual(cs._kept_bytes("Šime"), b"\x8aime")
        self.assertEqual([(c.ok, c.note) for c in cs.check_entries(3, "male", "Αλφα")], [(True, cs.UNICODE_NOTE)])
        header = (ROOT / "native" / "shared" / "cp1252_letter.h").read_text("utf-8")
        table = [int(v, 16) for v in re.findall(r"0x[0-9A-F]{4}", header.split("HIGH[32] =")[1].split("};")[0])]
        self.assertEqual(table, [ord(bytes([b]).decode("cp1252")) if b not in (0x81, 0x8D, 0x8F, 0x90, 0x9D)
                                 else 0 for b in range(0x80, 0xA0)])

    def test_the_window_and_the_companions_have_the_same_limits(self) -> None:
        for source, names in (("vvfp_custom_likes", {"CL_WORDS_MAX": cs.LIST_MAX, "CL_TEXT": cs.LIKE_BYTES + 1}),
                              ("vvfp_custom_names", {"LIST_MAX": cs.LIST_MAX, "FIRST_MAX": cs.FIRST_MAX,
                                                     "LAST_MAX": cs.LAST_MAX})):
            code = (ROOT / "native" / source / f"{source}.c").read_text("utf-8")
            for name, value in names.items():
                self.assertEqual(int(re.search(rf"#define {name} (\d+)", code)[1]), value, name)
        got = {c.text: c.ok for c in cs.check_entries(3, "likes", "\U00010428" * 12 + "\n" + "\U00010428" * 13)}
        self.assertEqual(got, {"\U00010428" * 12: True, "\U00010428" * 13: False})

    def test_a_like_may_have_one_of_the_games_effects(self) -> None:
        text = "racing = running\nkites\nzip =\nflying = Running\nfoo = bar\na = b = c\nlime = green\nrunning = work\n"
        for game in cs.GAMES:
            with self.subTest(game=game):
                got = {c.text: c for c in cs.check_entries(game, "likes", text)}
                self.assertEqual([(c.text, c.effect) for c in got.values() if c.ok],
                                 [("racing", "running"), ("kites", ""), ("zip", ""), ("flying", "running")])
                self.assertIn("not one of this game's", got["foo"].problem)
                self.assertIn("not one of this game's", got["lime"].problem, "a word that does nothing is no effect")
                self.assertIn("more than one =", got["a = b = c"].problem)
                self.assertIn("already", got["running"].problem)
                number = cs.stock_entries(game, "likes").index("running")
                self.assertEqual(cs.kept_entries(game, "likes", text),
                                 [f"racing = {number}", "kites", "zip", f"flying = {number}"])

    def test_every_effect_is_this_games_and_says_what_it_does(self) -> None:
        for game in cs.GAMES:
            words = {w.casefold() for w in cs.stock_entries(game, "likes")}
            choices = cs.effect_choices(game)
            self.assertGreater(len(choices), 15)
            self.assertLessEqual(set(choices), words)
            for word, does in choices.items():
                self.assertRegex(does, r"^(Likes|Dislikes) it: ")
                self.assertNotRegex(does, r"0x|UNCONFIRMED|the owner|edited in|nothing found|no effect found")
        # A word the game has but does nothing with is not offered; The Lost Children's cooking is not A New Home's.
        self.assertNotIn("cooking", cs.effect_choices(1))
        self.assertIn("cooking", cs.effect_choices(2))

    def test_the_games_copy(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            library, game = Path(temp) / "library", Path(temp) / "game"
            self.assertIsNone(cs.apply_library(3, game, library), "not a patched game")
            (game / cs.PATCHER_FILES).mkdir(parents=True)
            cs.write_library(3, "likes", "# mine\nracing = running\nbad, one\n", library)
            target = cs.apply_library(3, game, library)
            lines = [line for line in (target / "Likes and Dislikes.txt").read_text("utf-8").splitlines()
                     if not line.startswith("#")]
            self.assertEqual(lines, ["racing = 38"])
            self.assertEqual([p.name for p in target.iterdir()], ["Likes and Dislikes.txt"], "no empty lists")
            self.assertIn("bad, one", cs.read_library(3, "likes", library), "the player's own lines are kept")
            cs.write_library(3, "likes", "", library)
            cs.apply_library(3, game, library)
            self.assertNotIn("racing", (target / "Likes and Dislikes.txt").read_text("utf-8"), "a removed word goes")

    def test_the_prompt_and_the_template(self) -> None:
        for game in cs.GAMES:
            for kind in cs.KINDS:
                self.assertIn(cs.stock_entries(game, kind)[3], cs.ai_prompt(game, kind))
                self.assertEqual([c.problem for c in cs.check_entries(game, kind, cs.template_text(game, kind))
                                  if c.problem], [])

    def test_a_last_name_of_the_players_is_a_last_name(self) -> None:
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(cs, "LIBRARY_DIR", Path(temp)):
            self.assertNotIn("Kealoha", vv_last_names.last_name_list(2))
            self.assertFalse(vv_last_names.has_last_name(2, "Ago Kealoha"))
            cs.write_library(2, "last", "Kealoha\nToo Long For It\n")
            self.assertEqual(vv_last_names.last_name_list(2)[50:], ("Kealoha",))
            self.assertTrue(vv_last_names.has_last_name(2, "Ago Kealoha"))
            self.assertEqual(vv_last_names.guessed_last_name(2, "Ago Kealoha"), "", "nothing to ask the player")
            # Every last name the window keeps, Repair can give.  (Codex, #1070)
            cs.write_library(2, "last", "Zoë\nŠime\nD’Arcy\nO'Hana\nMa-Lo\nÿ\n=\n!\n")
            own = vv_last_names.last_name_list(2)[50:]
            self.assertEqual(len(own), 8)
            for last in own:
                self.assertIsNone(vv_last_names.name_problem(2, "Ago", last), last)
                self.assertTrue(vv_last_names.storable(last), last)


class TheRows(unittest.TestCase):
    def test_every_game_has_the_row_with_both_companions(self) -> None:
        public = {p.id: p for p in patcher.load_public_fun_patches()}
        for game in cs.GAMES:
            row = public[f"vv{game}_custom_stuff"]
            self.assertEqual(row.raw["name"], "Custom Stuff: Your Own Names, Likes and Dislikes")
            files = {c["destination"]: c for c in row.raw["companion_files"]}
            self.assertEqual(tuple(files), patcher.STARTUP_LOADER_COMPANIONS_4[:2])
            for item in files.values():
                data = (ROOT / item["source"]).read_bytes()
                self.assertEqual(item["sha256"], hashlib.sha256(data).hexdigest().upper())
            self.assertEqual(row.raw["patches"], [])

    def test_the_named_sites_hold_the_bytes_the_row_says(self) -> None:
        for game in cs.GAMES:
            path = stock_path(game) if HAVE_EMULATOR else None
            if path is None or not path.is_file():
                self.skipTest("stock executables not present")
            import pefile
            pe = pefile.PE(str(path), fast_load=True)
            image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
            raw = json.loads((ROOT / "data" / f"vv{game}_custom_stuff_feature.json").read_text("utf-8"))
            for site in raw["runtime_detours"]:
                at, stock = int(site["va"], 16) - base, bytes.fromhex(site["stock_bytes"])
                self.assertEqual(image[at:at + len(stock)], stock, site["va"])
            for text in raw["behavior_changes"]:
                found = re.search(r"S is the bound pushed at 0x([0-9A-F]+) \((\d+)\)", text)
                if found:
                    at = int(found[1], 16) - base
                    self.assertEqual(image[at:at + 2], bytes([0x6A, int(found[2])]))
                    break
            else:
                self.fail("the row does not say the roll's bound")


@unittest.skipUnless(HAVE_EMULATOR, "pefile/unicorn not installed")
class TheNames(unittest.TestCase):
    def test_the_lists_are_read_and_the_naming_site_goes_in(self) -> None:
        lists = {"First Names - Male.txt": b"Kaimana\nTavita\nTwo Words\nXIV\n", "First Names - Female.txt": b"Leilani\n",
                 "Last Names.txt": b"Kealoha\n\xc5\xa0ime\n"}
        for game in cs.GAMES:
            if not stock_path(game).is_file():
                self.skipTest("stock executables not present")
            with self.subTest(game=game):
                m = Machine(render(game, (f"vv{game}_custom_stuff",), "stock"), NAMES_DLL)
                handles: dict[int, bytes] = {}

                def open_(p):
                    data = lists.get(p.wstring(p.arg(0)).rsplit("\\", 1)[-1])
                    if data is None:
                        return 0xFFFFFFFF, 28
                    handles[0xF000 + len(handles)] = data
                    return 0xF000 + len(handles) - 1, 28

                def read(p, handles=handles):
                    data = handles.pop(p.arg(0), b"")[:p.arg(2)]
                    handles[p.arg(0)] = b""
                    p.write(p.arg(1), data)
                    p.put32(p.arg(3), len(data))
                    return 1, 20

                m.api_handlers["CreateFileW"] = open_
                m.api_handlers["ReadFile"] = read
                m.api_handlers["CloseHandle"] = lambda p: (1, 4)
                m.export("VvfpStartup", game, 0)
                self.assertEqual(m.export("VvfpCustomNamesInstalled"), 1)
                self.assertEqual(m.export("VvfpCustomLastNameCount"), 2)
                self.assertEqual([bytes(m.read(m.export("VvfpCustomLastName", i), 8)).split(b"\0")[0]
                                  for i in range(2)], [b"Kealoha", b"\x8aime"])

    def test_a_letter_whose_low_byte_looks_like_a_numeral_is_no_numeral(self) -> None:
        # U+4E00 and U+4E49 end in the bytes 00 and 49 ("I").  (Codex, #1070)
        if not stock_path(3).is_file():
            self.skipTest("stock executables not present")
        m = Machine(render(3, ("vv3_custom_stuff",), "stock"), NAMES_DLL)
        text = {0xF000: "\u4e00\n\u4e49\nIV\n".encode()}
        self.assertEqual([c.ok for c in cs.check_entries(3, "male", text[0xF000].decode())], [True, True, False])

        def read(p):
            data = text.pop(0xF000, b"")
            p.write(p.arg(1), data)
            p.put32(p.arg(3), len(data))
            return 1, 20

        m.api_handlers["CreateFileW"] = lambda p: (
            0xF000 if p.wstring(p.arg(0)).endswith("First Names - Male.txt") else 0xFFFFFFFF, 28)
        m.api_handlers["ReadFile"] = read
        m.api_handlers["CloseHandle"] = lambda p: (1, 4)
        m.api_handlers["GetModuleHandleA"] = lambda p: (0x10000000, 4)    # the game draws UTF-8
        m.export("VvfpStartup", 3, 0)
        self.assertEqual(m.export("VvfpCustomNamesInstalled"), 1)
        seen = set()
        out = 0x68000000
        m.mu.mem_map(out, 0x1000)
        for _ in range(1500):
            m.write(out, b"\0" * 32)
            if m.export("VvfpCustomFirstName", out, 24, 0):
                seen.add(bytes(m.read(out, 32)).split(b"\0")[0].decode())
        self.assertEqual(seen, {"\u4e00", "\u4e49"})


class TheWindow(unittest.TestCase):
    def setUp(self) -> None:
        import tkinter as tk
        try:
            self.app = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.app.withdraw()
        self.addCleanup(self.app.destroy)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        import vv_custom_stuff_window as window
        self.w = window.CustomStuffWindow(self.app, root=Path(self.temp.name))
        self.w.top.withdraw()
        self.likes = self.w.editors["likes"]

    def test_each_word_can_be_given_an_effect(self) -> None:
        for word in ("racing", "kites", "sea glass"):
            self.likes.word_var.set(word)
            self.likes.add()
        self.assertEqual(self.likes.get(), "racing\nkites\nsea glass", "purely cosmetic unless chosen")
        self.likes.tree.selection_set("0")
        self.app.update()
        self.assertEqual(self.likes.effect_var.get(), cs.COSMETIC)
        self.assertEqual(self.likes.box.cget("values")[0], cs.COSMETIC)
        self.likes.effect_var.set("running")
        self.likes.set_effect()
        self.assertEqual(self.likes.get(), "racing = running\nkites\nsea glass")
        self.assertIn("runs on walks", self.likes.effect_help.get())
        self.assertEqual(self.likes.selected(), (0,), "still selected")
        self.likes.tree.selection_set("0", "1")
        self.likes.effect_var.set(cs.COSMETIC)
        self.likes.set_effect()
        self.assertEqual(self.likes.get(), "racing\nkites\nsea glass")
        self.likes.tree.selection_set("1")
        self.likes.remove()
        self.assertEqual(self.likes.get(), "racing\nsea glass")
        self.assertTrue(self.w.save())
        self.assertEqual(cs.read_library(1, "likes", Path(self.temp.name)), "racing\nsea glass\n")
        self.assertEqual(self.w.dirty_games(), [])

    def test_the_effects_follow_the_game(self) -> None:
        self.assertNotIn("cooking", self.likes.box.cget("values"))
        self.likes.insert("end", "# mine\nstew = cooking\n")
        self.w.game_var.set(self.w.titles[1])
        self.w.switch_game()
        self.assertEqual(self.likes.get(), "", "each game has its own list")
        self.assertIn("cooking", self.likes.box.cget("values"))
        self.w.game_var.set(self.w.titles[0])
        self.w.switch_game()
        self.assertEqual(self.likes.get(), "# mine\nstew = cooking")
        self.assertIn("not in this game", self.likes.tree.item("0", "values")[1])
        self.w.check("likes")
        self.assertIn("1 refused", self.w.problems["likes"].get())

    def test_a_pasted_list_is_added(self) -> None:
        with mock.patch.object(self.likes.tree, "clipboard_get", return_value="kites\r\n\r\nracing = running\r\n"):
            self.likes.paste()
        self.assertEqual(self.likes.get(), "kites\nracing = running")
        self.assertIn("2 kept", self.w.problems["likes"].get())


if __name__ == "__main__":
    unittest.main()
