"""The Skin Tones for Everyone window (src/vv_skin_tones_window.py) end to end on a made-up save: a generation, a
person set by hand, the whole generation's Set leaving them, grayed rows with their reason, red bold changes, Apply.
Nothing real is touched: the save is a temporary folder."""
from __future__ import annotations

import sys
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_skin_tones as st  # noqa: E402
import vv_skin_tones_everyone as everyone  # noqa: E402
import vv_skin_tones_window as window_module  # noqa: E402
from test_skin_tones_everyone import Base, NoGame  # noqa: E402

try:
    _root = tk.Tk()
    _root.withdraw()
except tk.TclError:
    _root = None


@unittest.skipIf(_root is None, "no Tk display")
class TheWindow(Base):
    def setUp(self):
        super().setUp()
        self.tones({self.identity(0): 5})
        self.people = everyone.load(self.folder, 3, 1)
        self.w = window_module.SkinTonesWindow(_root, self.people, NoGame())
        self.w.window.update_idletasks()

    def tearDown(self):
        self.w.window.destroy()
        super().tearDown()

    def rows(self):
        return {self.w.tree.set(i, "name"): (self.w.tree.set(i, "new"), self.w.tree.item(i, "tags"),
                                             self.w.tree.set(i, "why")) for i in self.w.tree.get_children()}

    def show(self, generation):
        self.w.generation_var.set(window_module.generation_label(generation))
        self.w.refresh()

    def test_hand_set_kept_by_the_whole_generation(self):
        ago = self.entry_of(self.people, "Ago")
        self.show(ago.generation)
        self.w.tree.selection_set(str(ago.pid))
        self.w.one_var.set("Ebony")
        self.w.set_selected()
        self.w.whole_var.set("Fair")
        self.w.set_whole()
        rows = self.rows()
        self.assertEqual(rows["Ago"][0], "Ebony", "set by hand: kept")
        self.assertIn("changed", rows["Ago"][1])
        others = [n for n, (new, tags, why) in rows.items() if n != "Ago" and not why]
        self.assertTrue(others)
        self.assertTrue(all(rows[n][0] == "Fair" and "changed" in rows[n][1] for n in others), rows)
        self.w.random_whole()
        self.assertEqual(self.rows()["Ago"][0], "Ebony")

    def test_grayed_rows_say_why_and_are_never_set(self):
        (self.folder / everyone.main_path(self.folder, 1)).unlink()
        people = everyone.load(self.folder, 3, 1)
        w = window_module.SkinTonesWindow(_root, people, NoGame())
        try:
            ago = self.entry_of(people, "Ago")
            w.generation_var.set(window_module.generation_label(ago.generation))
            w.refresh()
            w.whole_var.set("Fair")
            w.set_whole()
            name = w.tree.set(str(ago.pid), "name")
            self.assertEqual(name, "Ago")
            self.assertEqual(w.tree.item(str(ago.pid), "tags"), ("grayed",))
            self.assertEqual(w.tree.set(str(ago.pid), "why"), everyone.NOT_KEPT_YET)
            self.assertNotIn(ago.pid, w.changes)
        finally:
            w.window.destroy()

    def test_apply_writes_and_logs(self):
        old = self.entry_of(self.people, "Old")
        self.show(old.generation)
        self.w.tree.selection_set(str(old.pid))
        self.w.one_var.set("Copper")
        self.w.set_selected()
        with mock.patch.object(window_module.messagebox, "showinfo"), \
                mock.patch.object(window_module.messagebox, "showerror") as error:
            done = self.w.apply(confirm=lambda lines: lines == [
                f"Generation {old.generation}: Old (not in the village now): Deep brown -> Copper"])
        error.assert_not_called()
        self.assertEqual([(e.name, a, b) for e, a, b in done.changed], [("Old", 8, 5)])
        _g, gone = st.unpack_departed(everyone.departed_path(self.folder, 1).read_bytes())
        self.assertEqual(st.departed_tone(gone, b"Old", 1250, 1, 1), 5)
        self.assertEqual(self.w.changes, {})
        self.assertEqual(self.rows()["Old"][0], "")

    def test_never_a_tall_page(self):
        """The page-height guard (Windows draws nothing past 32,767 pixels): a generation of 2,000 people is a list
        that scrolls inside a window of ordinary height."""
        many = everyone.People(self.folder, 3, 1, "Tribe", [
            everyone.Entry(n, f"Person {n}", "Female", 1, "Died", 0, False, key=(b"P", -1, 1, 1))
            for n in range(1, 2001)], None, None)
        w = window_module.SkinTonesWindow(_root, many, NoGame())
        try:
            w.window.update_idletasks()
            self.assertEqual(len(w.tree.get_children()), 2000)
            self.assertLess(w.window.winfo_reqheight(), 2000)
            self.assertLess(w.window.winfo_height(), 32767)
        finally:
            w.window.destroy()


class Wiring(unittest.TestCase):
    def test_on_the_tools_tab_and_in_the_skin_tones_settings(self):
        source = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("vv_skin_tones_window.open_skin_tones(self, None)"), 2)
        self.assertIn('self._help_button(stew_tools, "skin_tones_everyone")', source)
        self.assertIn('self._help_button(everyone_line, "skin_tones_everyone")', source)

    def test_plain_words(self):
        text = window_module.INTRO + " ".join(h for _k, h, _s in window_module.COLUMNS)
        for word in ("colour", "grey", "DLL", ".dat", "identity"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
