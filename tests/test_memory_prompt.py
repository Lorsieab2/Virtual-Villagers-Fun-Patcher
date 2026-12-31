"""The question before a patch: how much memory the games need (src/vv_memory_needs.py; the owner, 2026-12-30)."""
from __future__ import annotations

import re
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_memory_needs as needs  # noqa: E402

GUI = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
SHORT = "That may not be enough right now."


class Text(unittest.TestCase):
    def test_every_game_has_measured_numbers(self) -> None:
        self.assertEqual(set(needs.NEEDS), {"vv1", "vv2", "vv3", "vv4", "vv5"})
        for game, (_title, off, hd) in needs.NEEDS.items():
            with self.subTest(game=game):
                self.assertGreater(off, 0)
                self.assertGreater(hd, off)
                self.assertLess(hd, 4)            # the most Windows gives these games

    def test_it_names_the_games_their_memory_and_this_pc(self) -> None:
        text = needs.prompt_text({"vv5": 4, "vv1": 0}, (31.4, 16.0))
        self.assertIn(f"New Believers: up to about {needs.NEEDS['vv5'][2]:.1f} GB, with 4x HD Graphics", text)
        self.assertIn(f"A New Home: up to about {needs.NEEDS['vv1'][1]:.1f} GB, with HD Graphics off", text)
        self.assertNotIn("The Secret City", text)
        self.assertIn("This PC has 31.4 GB, and 16.0 GB is free now.", text)
        self.assertNotIn(SHORT, text)
        self.assertTrue(text.endswith("Patch now?"))

    def test_too_little_free_memory_is_said(self) -> None:
        text = needs.prompt_text({"vv5": 4}, (4.0, 1.0))
        self.assertIn(SHORT, text)
        self.assertIn("lower HD Graphics setting", text)
        self.assertNotIn("lower HD Graphics setting", needs.prompt_text({"vv5": 0}, (2.0, 0.2)))

    def test_32_bit_windows_is_said_only_with_hd(self) -> None:
        self.assertIn("This Windows is 32-bit", needs.prompt_text({"vv5": 2}, None, False))
        self.assertNotIn("This Windows is 32-bit", needs.prompt_text({"vv5": 0}, None, False))

    def test_unknown_memory_is_left_out(self) -> None:
        self.assertNotIn("This PC has", needs.prompt_text({"vv5": 4}, None))

    @unittest.skipUnless(sys.platform == "win32", "Windows only")
    def test_this_pc(self) -> None:
        total, free = needs.pc_memory()
        self.assertGreater(total, free)
        self.assertGreater(free, 0)


class Window(unittest.TestCase):
    def test_both_patch_buttons_ask_first_and_a_no_stops(self) -> None:
        for name in ("_apply", "_apply_all"):
            with self.subTest(path=name):
                body = GUI[GUI.index(f"    def {name}(self)"):]
                body = body[:body.index("\n    def ", 10)]
                asked = re.search(r"if not self\._confirm_memory\([^\n]*\):\s*\n\s*return", body)
                self.assertIsNotNone(asked)
                self.assertLess(asked.start(), body.index("_run_with_wait"))

    def test_the_question_uses_each_games_hd_choice(self) -> None:
        import vv_fun_patcher_gui as gui
        value = lambda n: types.SimpleNamespace(get=lambda: n)
        app = types.SimpleNamespace(picture_hd_vars={"vv1": value(0), "vv5": value(4)})
        for answer in (True, False):
            with mock.patch.object(gui.messagebox, "askyesno", return_value=answer) as ask:
                self.assertIs(gui.App._confirm_memory(app, ["vv1", "vv5"]), answer)
            self.assertEqual(ask.call_args.args[0], needs.TITLE)
            self.assertIn("A New Home: up to about 0.7 GB, with HD Graphics off", ask.call_args.args[1])
            self.assertIn("with 4x HD Graphics", ask.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
