"""The Picture tab's preview scene (src/vv_picture_preview.py): each game's Villager Details screen with a villager,
drawn from the game's own pictures (research/game-images; the checks skip without them), and None when the files
cannot be read; and the kit's preview (src/picture_kit/filter_preview.py) runs on it."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_picture_preview as vp  # noqa: E402
import vv_pictures_assets  # noqa: E402
from picture_kit import filter_preview  # noqa: E402

try:
    import numpy  # noqa: F401
    HAVE_NUMPY = True
except ImportError:
    HAVE_NUMPY = False

IMAGES = ROOT / "research" / "game-images"
FOLDERS = {"vv1": "A New Home", "vv2": "The Lost Children", "vv3": "The Secret City", "vv4": "The Tree of Life",
           "vv5": "New Believers"}
SIZES = {"vv1": (800, 600), "vv2": (800, 600), "vv3": (800, 600), "vv4": (800, 600), "vv5": (1024, 768)}
_SCENES: dict = {}


def folder(game: str) -> Path:
    return IMAGES / f"Virtual Villagers - {FOLDERS[game]}"


def scene(game: str):
    if game not in _SCENES:
        _SCENES[game] = vp.preview_scene(game, folder(game))
    return _SCENES[game]


class SceneTests(unittest.TestCase):
    def check_game(self, game: str) -> None:
        if not (folder(game) / "Images").is_dir():
            self.skipTest(f"{FOLDERS[game]}'s pictures (research/game-images) are needed")
        result = scene(game)
        self.assertIsNotNone(result)
        frame, focus = result
        self.assertEqual((frame.width, frame.height), SIZES[game])
        self.assertEqual(len(frame.data), frame.width * frame.height * 4)
        x, y, w, h = focus
        self.assertTrue(w > 10 and h > 10, focus)
        self.assertTrue(0 <= x and 0 <= y and x + w <= frame.width and y + h <= frame.height, focus)
        # The head is drawn over the background: most of the focus differs from the bare background.
        bg = vv_pictures_assets.decode_picture((folder(game) / "Images" / vp.BACKGROUND[game]).read_bytes())
        changed = 0
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                i = 4 * (yy * frame.width + xx)
                if frame.data[i:i + 3] != bg.data[i:i + 3]:
                    changed += 1
        self.assertGreater(changed, w * h // 3, f"{game}: the focus is not on the head")
        i = 4 * ((y + h // 2) * frame.width + x + w // 2)
        self.assertNotEqual(frame.data[i:i + 3], bg.data[i:i + 3])

    def test_vv1(self):
        self.check_game("vv1")

    def test_vv2(self):
        self.check_game("vv2")

    def test_vv3(self):
        self.check_game("vv3")

    def test_vv4(self):
        self.check_game("vv4")

    def test_vv5(self):
        self.check_game("vv5")


class NoFilesTests(unittest.TestCase):
    def test_none_without_files(self):
        with tempfile.TemporaryDirectory() as empty:
            for game in FOLDERS:
                for where in ("", None, Path(empty) / "nothing here", empty):
                    self.assertIsNone(vp.preview_scene(game, where), (game, where))

    def test_none_with_an_empty_images_folder(self):
        with tempfile.TemporaryDirectory() as empty:
            (Path(empty) / "Images").mkdir()
            for game in FOLDERS:
                self.assertIsNone(vp.preview_scene(game, empty), game)

    def test_unknown_game(self):
        self.assertIsNone(vp.preview_scene("vv9", folder("vv1")))


class KitPreviewTests(unittest.TestCase):
    def first_scene(self):
        for game in FOLDERS:
            if (folder(game) / "Images").is_dir():
                return scene(game)
        self.skipTest("the games' pictures (research/game-images) are needed")

    def check(self, use_numpy: bool) -> None:
        frame, focus = self.first_scene()
        w, h, rgb = filter_preview.preview(frame, focus, "ai-4k", 50, screen=(1920, 1080), use_numpy=use_numpy)
        self.assertTrue(w > 0 and h > 0)
        self.assertEqual(len(rgb), w * h * 3)

    def test_plain_python(self):
        self.check(False)

    @unittest.skipUnless(HAVE_NUMPY, "numpy is not installed")
    def test_numpy(self):
        self.check(True)



CLOSE_MID_DRAW = r"""
import gc, sys, time, tkinter
from pathlib import Path
sys.modules["numpy"] = None                  # the release's case: no numpy (the plain-Python preview)
sys.path.insert(0, sys.argv[1])
import vv_fun_patcher_gui as gui
gui.SETTINGS = Path(sys.argv[2])
try:
    app = gui.App()
except tkinter.TclError as exc:
    print(exc, file=sys.stderr)
    sys.exit(3)
app.update()
if sys.argv[3]:
    app.all_folder_vars["vv5"].set(sys.argv[3])
app.picture_tab.master.select(app.picture_tab)
app.picture_games_notebook.select(app.picture_preview_pages["vv5"])
app.update()
pane = app.picture_previews["vv5"]
pane.draw()                                  # the worker starts at once (no 150 ms wait)
assert pane._worker is not None and pane._worker.is_alive(), "the draw ended before the window closed"
worker = pane._worker
app.destroy()                                # mid-draw
del app, pane
worker.join(60)                              # the draw ends after the window is gone
gc.collect()
time.sleep(0.5)
print("closed", worker.is_alive())
"""


class ClosingMidDraw(unittest.TestCase):
    """A preview being drawn when the patcher closes (the VF2 port's crash: the kit's worker thread held the last
    reference to the pane's Tk objects and Tcl aborted when they were freed off Tk's thread; fixed in kit v7, whose
    worker holds no pane reference): the process ends cleanly, without numpy."""

    def test_the_patcher_closes_mid_draw_without_numpy(self) -> None:
        import subprocess
        art = folder("vv5")
        with tempfile.TemporaryDirectory() as temp:
            done = subprocess.run(
                [sys.executable, "-c", CLOSE_MID_DRAW, str(ROOT / "src"), str(Path(temp) / "settings.json"),
                 str(art) if (art / "Images").is_dir() else ""],
                capture_output=True, text=True, timeout=300)
        if done.returncode == 3 and "display" in done.stderr.lower():
            self.skipTest(f"no Tk display: {done.stderr.strip()}")
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertIn("closed False", done.stdout)

class PreviewWordsAreTranslatable(unittest.TestCase):
    """The kit's preview strings (filter_preview.TEXTS, kit 7.1) go through the patcher's gui_text: each has a row in
    the translation template (Upscaled Art's note excepted: never shown), and the (TEST) French files translate them."""

    def test_every_preview_string_has_a_template_row(self) -> None:
        import json
        rows = json.loads((ROOT / "data" / "translations" / "patcher_strings.json").read_text(encoding="utf-8"))
        english = {r["stem"]: r["english"] for r in rows["strings"]}
        for key, text in filter_preview.TEXTS.items():
            with self.subTest(key=key):
                if key == "note_upscaled":
                    self.assertNotIn(f"vvfp.gui/picture.preview_{key}", english)
                else:
                    self.assertEqual(english[f"vvfp.gui/picture.preview_{key}"], text)

    def test_the_gui_passes_its_translation_to_the_pane(self) -> None:
        source = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        self.assertIn("text=lambda _key, english: gui_text(english)", source)

    def test_the_french_test_file_translates_them(self) -> None:
        import vv_translations
        for game in range(1, 6):
            french = ROOT / "translations" / f"vv{game}" / "fr.tsv"
            if not french.is_file():
                continue
            with self.subTest(game=game):
                label = vv_translations.display_text(game, filter_preview.TEXTS["label"], translation=french)
                self.assertNotEqual(label, filter_preview.TEXTS["label"])
                error = vv_translations.display_text(game, filter_preview.TEXTS["error"], translation=french)
                self.assertIn("{error}", error)
                self.assertNotEqual(error, filter_preview.TEXTS["error"])


if __name__ == "__main__":
    unittest.main()
