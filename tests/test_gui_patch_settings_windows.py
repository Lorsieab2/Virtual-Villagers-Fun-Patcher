"""Each patch's own settings window (the owner, 2026-11-19: "the patches should be the focus, any auxiliary settings
go in separate button-hidden menus next to the respective patches").

The main patch list holds only the rows: each patch's tick, its "?" and its description, plus one "Settings..." button
beside a patch that has settings.  No slider, number box, font box, extra tick or tool button sits on it.  Every
setting is in its patch's window (or on the Difficulty Sliders page), and a setting changed there is saved as before
and read back by the next start.

The App runs in its own interpreter (Tk cannot build a second App in one process); every window it opens is
withdrawn, so nothing shows on the screen.  The settings and the user profile are a temporary folder."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NO_TK = 3

CHILD = r"""
import json, os, sys, tkinter
from pathlib import Path
from tkinter import ttk
sys.path.insert(0, sys.argv[1])
os.environ["USERPROFILE"] = sys.argv[2]
_toplevel_init = tkinter.Toplevel.__init__
def _withdrawn(self, *args, **kwargs):          # no window shows on the screen
    _toplevel_init(self, *args, **kwargs)
    self.withdraw()
tkinter.Toplevel.__init__ = _withdrawn
import vv_fun_patcher_gui as gui
gui.SETTINGS = Path(sys.argv[2]) / "settings.json"
step = sys.argv[3]
try:
    app = gui.App()
except tkinter.TclError as exc:
    print(exc, file=sys.stderr)
    sys.exit(3)
app.withdraw()
app.update()


def walk(w):
    for c in w.winfo_children():
        if isinstance(c, tkinter.Toplevel):
            continue                            # another window, not the page
        yield c
        yield from walk(c)


out = {}
if step == "set":
    patch_vars = {str(v): pid for pid, v in app.fun_patch_vars.items()}
    masters = {str(m) for m, _ticked, _joined in getattr(app, "_mie_creator_rows", [])}
    extras, settings_beside = [], {}
    lists = [w for w in walk(app) if isinstance(w, gui.VirtualList)]

    def look(widgets):
        for w in widgets:
            kind = w.winfo_class()
            if isinstance(w, (tkinter.Scale, ttk.Scale, ttk.Spinbox, tkinter.Spinbox, ttk.Combobox)):
                extras.append(f"{kind} {w}")
            elif isinstance(w, ttk.Checkbutton):
                var = str(w.cget("variable"))
                if var in masters:
                    continue
                pid = patch_vars.get(var)
                if pid is None or "_island_event_filter_f" in pid:
                    extras.append(f"tick {w} {pid}")
                else:
                    settings_beside[pid] = [str(s.cget("text")) for s in w.master.winfo_children()
                                            if isinstance(s, ttk.Button) and s.cget("text") != "?"]
            elif isinstance(w, ttk.Button) and str(w.cget("text")) not in ("?", gui.PATCH_SETTINGS_BUTTON):
                extras.append(f"button {w} {w.cget('text')}")

    for tab in app.patch_pages.tabs():
        look(walk(app.patch_pages.nametowidget(tab)))
    for vl in lists:
        vl.yview("moveto", 0)
        for _ in range(400):
            app.update()
            look(walk(vl))
            if float(vl.scrollbar.get()[1]) >= 1.0:
                break
            vl.yview("scroll", 4, "units")
    out["extras"] = sorted(set(extras))
    out["settings_beside"] = settings_beside
    # nothing auxiliary on the settings row above the tabs either
    out["row_controls"] = sorted({w.winfo_class() for w in walk(app.fun_settings_row)
                                  if isinstance(w, (tkinter.Scale, ttk.Combobox, ttk.Spinbox))})
    out["windows"] = sorted(app._patch_settings)
    out["mie_buttons"] = sorted(key for _button, key in app._patch_settings_buttons)
    found = {}
    for key in sorted(app._patch_settings):
        if key.endswith("_mie"):
            button = next(b for b, k in app._patch_settings_buttons if k == key)
            button.invoke()
        else:
            app._open_patch_settings(key)
        app.update()
        window = app._patch_settings_windows[key]
        again = app._open_patch_settings(key) is window
        widgets = [w for w in walk(window)]
        filters = [w for w in widgets if isinstance(w, ttk.Checkbutton)
                   and "_island_event_filter_f" in patch_vars.get(str(w.cget("variable")), "")]
        found[key] = {"again": again, "held": bool(getattr(window, "_vvfp_disabled", None) is not None
                                                   or app.grab_current() is not None),
                      "scales": sum(isinstance(w, tkinter.Scale) for w in widgets),
                      "spinboxes": sum(isinstance(w, ttk.Spinbox) for w in widgets),
                      "fonts": sum(isinstance(w, ttk.Combobox) for w in widgets),
                      "filters": sorted(patch_vars[str(w.cget("variable"))] for w in filters),
                      "buttons": sorted(str(w.cget("text")) for w in widgets if isinstance(w, ttk.Button))}
        if key == "vv5_mie":
            spins = [w for w in widgets if isinstance(w, ttk.Spinbox)]
            spins[0].set("43")                  # the replacement chance, typed: kept to a step of 5 (45)
            spins[1].set("55")                  # the partner carry, typed, then the window closed straight away
            filters[0].invoke()
            found[key]["ticked"] = patch_vars[str(filters[0].cget("variable"))]
        if key == "vv2_unicode_font":
            box = next(w for w in widgets if isinstance(w, ttk.Combobox))
            box.set("Arial")
        if key == "vv5_heathen_tribe_evolution":
            # Heathen Tribe Expansion and Evolution: arrivals on at 2.5, births 0.5, show 40 typed, all blue
            ticks = [w for w in widgets if isinstance(w, ttk.Checkbutton)]
            found[key]["ticks"] = sorted(str(w.cget("text")) for w in ticks)
            app.heathen_births_var.set(0.5)
            app.heathen_arrivals_var.set(2.5)
            next(w for w in ticks if str(w.cget("text")) == gui.HEATHEN_ARRIVALS_TICK).invoke()
            next(w for w in ticks if str(w.cget("text")) == gui.HEATHEN_KEEP_BLUE_LABEL).invoke()
            # "Stop new Heathens arriving after The Last Heathen" (ticked unless chosen): unticked
            next(w for w in ticks if str(w.cget("text")) == gui.HEATHEN_STOP_AFTER_LAST_LABEL).invoke()
            # the tribe size (the owner, 2026-11-28): ticked at 60, room 25, the pace 2x
            next(w for w in ticks if str(w.cget("text")) == gui.HEATHEN_TRIBE_TICK).invoke()
            app.heathen_tribe_var.set(60)
            app.heathen_room_var.set(25)
            app.heathen_change_var.set(2)
            spin = next(w for w in widgets if isinstance(w, ttk.Spinbox))
            spin.set("40")                      # typed, then the window closed straight away
        if key == "vv4_skin_tones":
            # Skin Tones: the Preferred skin tone, set to Copper (5)
            box = next(w for w in widgets if isinstance(w, ttk.Combobox))
            found[key]["choices"] = list(box.cget("values"))
            box.set(gui.skin_tone_choices()[gui.skin_tone_choice_values().index(5)])
            box.event_generate("<<ComboboxSelected>>")
            app.update()
            # Twins and triplets (the owner, 2026-12-08): three sliders, the chances shown live, a note at 0 0 0.
            def labels():
                return {str(w.cget("text")): bool(w.winfo_manager()) for w in walk(window)
                        if isinstance(w, ttk.Label)}
            found[key]["twins_labels"] = [t for t in (gui.SKIN_TONE_TWINS_LABEL, *gui.SKIN_TONE_TWINS_SLIDER_LABELS)
                                          if t in labels()]
            found[key]["twins_start"] = [t for t in labels() if t.startswith("Chance of each")]
            for variable in app.skin_tone_twins_vars:
                variable.set(0)
            app.update()
            found[key]["twins_zero"] = [labels().get(gui.SKIN_TONE_TWINS_ALL_ZERO, False),
                                        [t for t in labels() if t.startswith("Chance of each")]]
            for variable, value in zip(app.skin_tone_twins_vars, (35, 65, 0)):
                variable.set(value)
            app.update()
            found[key]["twins_set"] = [labels().get(gui.SKIN_TONE_TWINS_ALL_ZERO, False),
                                       [t for t in labels() if t.startswith("Chance of each")]]
            found[key]["size"] = [window.winfo_reqwidth(), window.winfo_reqheight()]
            app._save_settings()                # what letting go of a slider does
        window.close()
        app.update()
        found[key]["closed"] = not window.winfo_exists()
    out["found"] = found
    # The Skin Tones Settings... button works only while its row is ticked.
    states = {}
    for vl in lists:
        vl.yview("moveto", 0)
        for _ in range(400):
            app.update()
            for w in walk(vl):
                if isinstance(w, ttk.Checkbutton) and patch_vars.get(str(w.cget("variable"))) == "vv4_skin_tones":
                    button = next(s for s in w.master.winfo_children()
                                  if isinstance(s, ttk.Button) and s.cget("text") == gui.PATCH_SETTINGS_BUTTON)
                    variable = app.fun_patch_vars["vv4_skin_tones"]
                    for value in (False, True, False):
                        variable.set(value)
                        app.update()
                        states.setdefault("seen", []).append([value, button.instate(["disabled"])])
            if states or float(vl.scrollbar.get()[1]) >= 1.0:
                break
            vl.yview("scroll", 4, "units")
        if states:
            break
    out["skin_button"] = states.get("seen")
    app.solidarity_var.set(2.5)                 # the Difficulty Sliders page's number
    app.update()
    out["saved"] = json.loads(gui.SETTINGS.read_text(encoding="utf-8"))
    out["main_enabled"] = not app.wm_attributes("-disabled")
else:
    out["partner"] = app._partner_carry()
    out["replace"] = app._event_replace()
    out["font"] = app.unicode_font_var.get()
    out["solidarity"] = app.solidarity_var.get()
    out["ticked"] = sorted(pid for pid, v in app.fun_patch_vars.items() if v.get() and "_filter_f" in pid)
    import vv_fun_patcher
    out["heathen"] = vv_fun_patcher.heathen_evolution()
    out["skin"] = vv_fun_patcher.skin_tone_preferred()
    out["twins"] = list(vv_fun_patcher.skin_tone_twins())
    out["replace_written"] = vv_fun_patcher.event_replace_percent()
    app._default_fun_patches()
    out["replace_defaults"] = [app._event_replace(), vv_fun_patcher.event_replace_percent()]
    out["twins_defaults"] = [list(app._skin_tone_twins()), list(vv_fun_patcher.skin_tone_twins())]
    app._owners_default_fun_patches()
    out["replace_owners"] = [app._event_replace(), vv_fun_patcher.event_replace_percent()]
    out["twins_owners"] = [list(app._skin_tone_twins()), list(vv_fun_patcher.skin_tone_twins())]
    app._select_all_fun_patches()
    out["replace_select_all"] = app._event_replace()
    out["twins_select_all"] = list(app._skin_tone_twins())
app.destroy()
print(json.dumps(out))
"""


def _run(folder: str, step: str) -> dict:
    completed = subprocess.run([sys.executable, "-c", CHILD, str(ROOT / "src"), folder, step],
                               capture_output=True, text=True, timeout=600)
    if completed.returncode == NO_TK:
        raise unittest.SkipTest(f"no Tk display: {completed.stderr.strip()[-200:]}")
    if completed.returncode != 0:
        raise AssertionError(completed.stderr[-3000:])
    return json.loads(completed.stdout.strip().splitlines()[-1])


class PatchSettingsWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            cls.set = _run(folder, "set")
            cls.read = _run(folder, "read")

    def test_no_auxiliary_control_on_the_patch_list(self):
        self.assertEqual(self.set["extras"], [], "only ticks, \"?\" and Settings... on the patch list")
        self.assertEqual(self.set["row_controls"], [], "no slider or font box on the settings row")

    def test_every_game_has_its_windows_and_their_buttons(self):
        games = range(1, 6)
        self.assertEqual(self.set["windows"], sorted([f"vv{g}_mie" for g in games]
                                                     + [f"vv{g}_unicode_font" for g in games]
                                                     + ["vv5_heathen_tribe_evolution"]
                                                     + [f"vv{g}_sharp_picture" for g in games]
                                                     + [f"vv{g}_skin_tones" for g in games]))
        self.assertEqual(self.set["settings_beside"]["vv5_heathen_tribe_evolution"], ["Settings..."])
        self.assertEqual(self.set["mie_buttons"], [f"vv{g}_mie" for g in games])
        for g in games:
            with self.subTest(game=g):
                self.assertEqual(self.set["settings_beside"][f"vv{g}_unicode_font"], ["Settings..."])
                # Sharp Full Screen Picture (AI 4K Filter), all five games: black bars or stretch (the owner, 2026-11-28).
                self.assertEqual(self.set["settings_beside"][f"vv{g}_sharp_picture"], ["Settings..."])
        others = {pid: b for pid, b in self.set["settings_beside"].items()
                  if not pid.endswith(("_unicode_font", "_skin_tones", "_sharp_picture"))
                  and pid not in ("vv5_heathen_tribe_evolution",)}
        self.assertEqual({pid: b for pid, b in others.items() if b}, {}, "Settings... only beside a patch with some")

    def test_each_window_holds_its_settings(self):
        for key, window in self.set["found"].items():
            with self.subTest(window=key):
                self.assertTrue(window["again"], "a second click brings the same window")
                self.assertTrue(window["held"], "held the Windows way while open")
                self.assertTrue(window["closed"])
                if key.endswith("_mie"):
                    game = key[:3]
                    # the island event replacement chance and the partner carry: a slider and a box each
                    self.assertEqual((window["scales"], window["spinboxes"], window["fonts"]), (2, 2, 0))
                    self.assertEqual(window["filters"], [f"{game}_island_event_filter_f{n:02d}" for n in range(1, 29)])
                    self.assertIn("Custom Island Event Library...", window["buttons"])
                    self.assertIn("Show Player Events...", window["buttons"])
                elif key == "vv5_heathen_tribe_evolution":
                    # births, arrivals, show actions, tribe size, the pace and the room: six sliders; the show
                    # percent's, the tribe size's and the room's boxes; five ticks (arrivals, stop after The Last
                    # Heathen, keep blue, Repair fixes the Heathen puzzles, the tribe grows)
                    self.assertEqual((window["scales"], window["spinboxes"], window["fonts"]), (6, 3, 0))
                    self.assertEqual(len(window["ticks"]), 5)
                elif key.endswith("_sharp_picture"):
                    # the AI 4K Filter: bars or stretch, and the game's Strength slider (the owner, 2026-12-09); HD
                    # Art's HD Mix slider and its number box (2026-12-10); no font box
                    self.assertEqual((window["scales"], window["spinboxes"], window["fonts"]), (2, 1, 0))
                elif key.endswith("_skin_tones"):
                    # the Preferred skin tone list, Random inheritance's "Chance of random skin tone" slider and the
                    # three Twins and triplets sliders (the owner, 2026-12-08)
                    self.assertEqual((window["scales"], window["spinboxes"], window["fonts"]), (4, 0, 1))
                else:
                    self.assertEqual((window["scales"], window["spinboxes"], window["fonts"]), (0, 0, 1))
        self.assertTrue(self.set["main_enabled"], "the main window is let go when the windows close")

    def test_settings_save_and_come_back(self):
        saved = self.set["saved"]
        ticked = self.set["found"]["vv5_mie"]["ticked"]
        self.assertEqual(saved["partner_carry_percent"], 55)
        self.assertEqual(saved["event_replace_percent"], 45)
        self.assertEqual((self.read["replace"], self.read["replace_written"]), (45, 45))
        self.assertEqual(saved["unicode_font"], "Arial")
        self.assertEqual(saved["village_solidarity_strength"], 2.5)
        self.assertIn(ticked, saved["fun_patches"])
        self.assertEqual(self.read["partner"], 55)
        self.assertEqual(self.read["font"], "Arial")
        self.assertEqual(self.read["solidarity"], 2.5)
        self.assertEqual(self.read["ticked"], [ticked])

    def test_the_replacement_chance_follows_the_buttons(self):
        """The owner (2026-12-05): "Slider, 50% in OD" -- Default Patches 30, Owner's Defaults 50, and the number the
        next patch writes follows; Select All ticks rows and leaves every slider where it is."""
        self.assertEqual(self.read["replace_defaults"], [30, 30])
        self.assertEqual(self.read["replace_owners"], [50, 50])
        self.assertEqual(self.read["replace_select_all"], 50)

    def test_the_heathen_settings_save_and_come_back(self):
        saved = self.set["saved"]
        self.assertEqual((saved["heathen_tribe_births_multiplier"], saved["heathen_arrivals_multiplier"],
                          saved["heathen_show_percent"], saved["heathen_keep_blue"],
                          saved["heathen_stop_after_last"]), (0.5, 2.5, 40, True, False))
        self.assertEqual((saved["heathen_tribe_max"], saved["heathen_room_kept"], saved["heathen_change_multiplier"]),
                         (60, 25, 2))
        self.assertEqual(self.read["heathen"], {"births": 0.5, "arrivals": 2.5, "show_percent": 40,
                                                "keep_blue": True, "stop_after_last": False, "tribe_max": 60,
                                                "room_kept": 25, "change": 2, "busyness": "normal"},
                         "read back and handed to the next patch")

    def test_the_preferred_skin_tone_saves_and_comes_back(self):
        """The owner, 2026-11-28: "Preferred skin tone" -- no preference, or one of the eleven tones (2026-12-04:
        Default/Base Game first)."""
        self.assertEqual(self.set["found"]["vv4_skin_tones"]["choices"][0], "No preference")
        self.assertEqual(len(self.set["found"]["vv4_skin_tones"]["choices"]), 12)
        self.assertEqual(self.set["saved"]["skin_tone_preferred"], 5)
        self.assertEqual(self.read["skin"], 5, "read back and handed to the next patch")

    def test_the_twins_and_triplets_sliders(self):
        """The owner, 2026-12-08: three sliders 0-100 (Same tone, Each inherits from the parents, Each random), each
        outcome's chance shown beside them, a note when all three are 0; saved, read back and handed to the next
        patch; Default Patches 100 0 0, Owner's Defaults 100 100 100, Select All leaves them."""
        found = self.set["found"]["vv4_skin_tones"]
        self.assertEqual(found["twins_labels"], ["Twins and triplets", "Same tone", "Each inherits from the parents",
                                                 "Each random"])
        self.assertEqual(found["twins_start"], ["Chance of each: 100% / 0% / 0%"])
        self.assertEqual(found["twins_zero"], [True, ["Chance of each: 100% / 0% / 0%"]],
                         "all three at 0: the note shows, and Same tone is the only outcome")
        self.assertEqual(found["twins_set"], [False, ["Chance of each: 35% / 65% / 0%"]])
        width, height = found["size"]
        self.assertLess(height, 32767)
        self.assertLess(height, 900, "the Settings window fits a small screen")
        self.assertLess(width, 1200)
        saved = self.set["saved"]
        self.assertEqual((saved["skin_tone_twins_same"], saved["skin_tone_twins_inherit"],
                          saved["skin_tone_twins_random"]), (35, 65, 0))
        self.assertEqual(self.read["twins"], [35, 65, 0], "read back and handed to the next patch")
        self.assertEqual(self.read["twins_defaults"], [[100, 0, 0], [100, 0, 0]])
        self.assertEqual(self.read["twins_owners"], [[100, 100, 100], [100, 100, 100]])
        self.assertEqual(self.read["twins_select_all"], [100, 100, 100])

    def test_the_skin_tones_settings_need_the_row_ticked(self):
        self.assertEqual(self.set["skin_button"], [[False, True], [True, False], [False, True]],
                         "disabled while unticked, usable while ticked")


if __name__ == "__main__":
    unittest.main()
