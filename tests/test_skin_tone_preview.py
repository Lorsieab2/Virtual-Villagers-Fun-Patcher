"""The Skin Tones preview (src/vv_skin_tone_preview.py): a woman and a man, adults, in each of the ten tones, made from
the player's own game pictures (the owner, 2026-11-28).  A made-up game folder stands in for a real one here: no
game art is in the repository.  The preview is made with no extra package (Codex, PR #900); Pillow is used here
only to make the made-up sheets and to check the figures against Pillow's own compositing (the preview's old way)."""
from __future__ import annotations

import random
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image  # noqa: E402

import vv_picture_image  # noqa: E402
import vv_skin_tone_preview as preview  # noqa: E402
import vv_skin_tones  # noqa: E402


def _sheet(cols: int, rows: int) -> Image.Image:
    """A sheet of 40 x 65 cells, each a warm skin-coloured face or body with a dark outline and a blue patch."""
    image = Image.new("RGBA", (cols * 40, rows * 65), (0, 0, 0, 0))
    for c in range(cols):
        for r in range(rows):
            x, y = c * 40, r * 65
            for dx in range(10, 30):
                for dy in range(10, 55):
                    shade = 200 + (dx + dy) % 30
                    image.putpixel((x + dx, y + dy), (shade, int(shade * 0.75), int(shade * 0.55), 255))
            for dx in range(10, 30):
                image.putpixel((x + dx, y + 10), (20, 20, 20, 255))
            for dx in range(14, 20):
                for dy in range(40, 46):
                    image.putpixel((x + dx, y + dy), (30, 60, 200, 255))
    return image


def _pixels(image: vv_picture_image.Image) -> list:
    data = image.data
    return [tuple(data[i:i + 4]) for i in range(0, len(data), 4)]


class Preview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.images = Path(cls.tmp.name) / "Game" / "Images"
        cls.images.mkdir(parents=True)
        for sex in ("male", "female"):
            _sheet(8, 12).save(cls.images / f"{sex}_heads.png")
            _sheet(16, 10).save(cls.images / f"{sex}_bodies00.png")
        cls.figures = preview.figures(3, cls.images, edits=[])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_a_woman_and_a_man_in_every_tone(self):
        self.assertEqual(list(self.figures), ["Woman", "Man"])
        for row in self.figures.values():
            self.assertEqual(len(row), 1 + vv_skin_tones.TONE_COUNT, "the game's own, then each tone")
            self.assertTrue(all((fig.width, fig.height) == preview.FIGURE for fig in row))

    def test_the_change_appearance_frame(self):
        """The head's front-facing column over the body's standing frame, the head 4 pixels above the body."""
        self.assertEqual((preview.HEAD_COL, preview.BODY_COL), (5, 8))
        body = Image.open(self.images / "female_bodies00.png").crop((8 * 40, 3 * 65, 9 * 40, 4 * 65))
        head = Image.open(self.images / "female_heads.png").crop((5 * 40, 10 * 65, 6 * 40, 11 * 65))
        own = Image.new("RGBA", preview.FIGURE, (0, 0, 0, 0))
        own.alpha_composite(body.convert("RGBA"), (2, 6))
        own.alpha_composite(head.convert("RGBA"), (2, 2))
        self.assertEqual(bytes(self.figures["Woman"][0].data), own.tobytes())

    def test_only_skin_changes_and_tones_differ(self):
        own = _pixels(self.figures["Man"][0])
        made = [_pixels(fig) for fig in self.figures["Man"][1:]]
        for tone in made:
            for a, b in zip(own, tone):
                self.assertEqual(a[3], b[3], "the outline of the figure is the game's own")
                if a[:3] in ((20, 20, 20), (30, 60, 200)):
                    self.assertEqual(a, b, "outlines and clothes keep the game's own colours")
        self.assertEqual(len({tuple(tone) for tone in map(tuple, made)}), vv_skin_tones.TONE_COUNT)

    def test_the_picture(self):
        made = preview.preview(3, self.images, zoom=1, edits=[])
        picture = made.image
        self.assertIsInstance(picture, vv_picture_image.Image)
        self.assertGreaterEqual(picture.width, 10 * preview.FIGURE[0])
        self.assertGreaterEqual(picture.height, 2 * preview.FIGURE[1])
        self.assertEqual([text for text, _x, _y in made.rows], ["Woman", "Man"])
        words = [vv_skin_tones.tone_name(n).split(" ") for n in range(1, vv_skin_tones.TONE_COUNT + 1)]
        self.assertEqual([text for text, _x, _y in made.names], [w for name in words for w in name])
        strip = 2 * preview.FIGURE[1]
        for _text, x, y in made.names:
            self.assertTrue(preview.LEFT <= x < picture.width)
            self.assertTrue(strip < y and y + preview.LINE <= picture.height, "two lines fit under the figures")
        for _text, x, y in made.rows:
            self.assertTrue(0 <= x < preview.LEFT and 0 <= y < strip)

    def test_the_figures_in_the_picture_are_the_figures(self):
        """Each figure is put on the green ground at its column, blown up crisply, as Pillow composited it."""
        made = preview.preview(3, self.images, zoom=2, edits=[])
        fw, fh = preview.FIGURE[0] * 2, preview.FIGURE[1] * 2
        col_w = max(fw, preview.COLUMN)
        for k, label in enumerate(("Woman", "Man")):
            for c in (0, 4, 9):
                fig = Image.frombytes("RGBA", preview.FIGURE, bytes(self.figures[label][c + 1].data))
                ground = Image.new("RGBA", (fw, fh), preview.BACKGROUND)
                ground.alpha_composite(fig.resize((fw, fh), Image.NEAREST))
                x = preview.LEFT + c * col_w + (col_w - fw) // 2
                self.assertEqual(bytes(made.image.sub(x, k * fh, fw, fh).data), ground.tobytes(), (label, c))

    def test_compositing_is_pillows_to_the_bit(self):
        rng = random.Random(900)
        for _ in range(2000):
            under = tuple(rng.randrange(256) for _ in range(4))
            top = tuple(rng.randrange(256) for _ in range(4))
            want = Image.new("RGBA", (1, 1), under)
            want.alpha_composite(Image.new("RGBA", (1, 1), top))
            got = vv_picture_image.Image(1, 1, bytes(under))
            preview._over(got, vv_picture_image.Image(1, 1, bytes(top)), 0, 0)
            self.assertEqual(tuple(got.data), want.getpixel((0, 0)), (under, top))

    def test_soft_edged_cuts_look_as_the_game_draws_them(self):
        """Codex, PR #900: the preview gives a soft-edged cut's faint pixels only their share of the tone, exactly as
        write_tone_sheets makes the sheets the game draws."""
        import vv_skin_tone_art
        edits = Path(self.tmp.name) / "edits"
        cut = Image.new("RGBA", (8 * 40, 12 * 65), (0, 0, 0, 0))
        for x in range(5 * 40 + 10, 5 * 40 + 30):
            for y in range(11 * 65 + 10, 11 * 65 + 55):
                cut.putpixel((x, y), (255, 255, 255, 255 if x < 5 * 40 + 20 else 90))     # half of it a faint cut
        for tone in range(1, vv_skin_tones.TONE_COUNT + 1):
            (edits / "male_heads").mkdir(parents=True, exist_ok=True)
            cut.save(edits / "male_heads" / f"skin_{tone:02d}.png")
        cells = preview._cells(3, self.images, "male_heads.png", 5, 11, [edits])
        out = Path(self.tmp.name) / "installed"
        vv_skin_tone_art.write_tone_sheets(3, self.images, out, edits=[edits], tones=[3, 10])
        for tone in (3, 10):
            with Image.open(out / vv_skin_tone_art.installed_name(tone, "male_heads.png")) as made:
                game = made.convert("RGBA").crop((5 * 40, 11 * 65, 6 * 40, 12 * 65))
            self.assertEqual(bytes(cells[tone].data), game.tobytes(), tone)
            faint, full = cells[tone].pixel(25, 30), cells[tone].pixel(12, 30)
            self.assertNotEqual(faint, full, "a faint pixel is not wholly the tone")

    def test_the_images_folder_is_found_from_a_game_folder(self):
        self.assertEqual(preview.images_folder(3, [Path(self.tmp.name) / "nowhere", self.images.parent]), self.images)
        self.assertIsNone(preview.images_folder(3, [Path(self.tmp.name) / "nowhere"]))

    def test_the_gui_knows_which_guide_gets_it(self):
        sys.path.insert(0, str(ROOT / "src"))
        try:
            import vv_fun_patcher_gui as gui
        except Exception as exc:                # noqa: BLE001 -- no Tk here
            self.skipTest(f"the window cannot be imported: {exc}")
        self.assertEqual(gui.skin_tones_preview_game("patch:vv4_skin_tones"), 4)
        self.assertIsNone(gui.skin_tones_preview_game("patch:vv4_unicode_font"))
        self.assertIsNone(gui.skin_tones_preview_game("skin_tone_preferred"))



NO_PILLOW = textwrap.dedent(r"""
    import sys
    sys.modules["PIL"] = None                     # as on a player's plain Python: any Pillow import fails
    sys.path.insert(0, sys.argv[1])
    from pathlib import Path
    import vv_picture_image as pi
    import vv_skin_tone_preview as preview
    images = Path(sys.argv[2])
    for sex in ("male", "female"):
        for name, (cols, rows) in ((f"{sex}_heads.png", (8, 12)), (f"{sex}_bodies00.png", (16, 10))):
            sheet = pi.Image(cols * 40, rows * 65)
            for i in range(0, len(sheet.data), 4):
                x, y = (i // 4) % sheet.width, (i // 4) // sheet.width
                if 10 <= x % 40 < 30 and 10 <= y % 65 < 55:
                    sheet.data[i:i + 4] = bytes((215, 160, 118, 255))
            (images / name).write_bytes(sheet.to_png())
    made = preview.preview(3, images, zoom=1, edits=[])
    png = made.image.to_png()
    print(made.image.width, made.image.height, png[1:4] == b"PNG", len(made.rows), len(made.names))
""")


class NoPillow(unittest.TestCase):
    def test_the_preview_is_made_without_pillow(self):
        """Codex, PR #900: players install plain Python ("No extra packages", README)."""
        with tempfile.TemporaryDirectory() as tmp:
            done = subprocess.run([sys.executable, "-I", "-c", NO_PILLOW, str(ROOT / "src"), tmp],
                                  capture_output=True, text=True, timeout=600)
            self.assertEqual(done.returncode, 0, done.stderr)
            width, height, png, rows, names = done.stdout.split()
            self.assertEqual((int(width), int(height)),
                             (preview.LEFT + preview.COLUMN * 10, 2 * preview.FIGURE[1] + preview.LABEL_HEIGHT))
            self.assertEqual((png, rows), ("True", "2"))
            self.assertGreaterEqual(int(names), vv_skin_tones.TONE_COUNT)

    def test_the_preview_code_never_imports_pillow(self):
        text = (ROOT / "src" / "vv_skin_tone_preview.py").read_text(encoding="utf-8")
        self.assertNotIn("from PIL", text)
        self.assertNotIn("import PIL", text)
        gui = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        start = gui.index("    def _skin_tones_preview(")
        body = gui[start:gui.index("\n    def ", start + 1)]
        self.assertNotIn("PIL", body)
        self.assertNotIn(".save(", body)


if __name__ == "__main__":
    unittest.main()
