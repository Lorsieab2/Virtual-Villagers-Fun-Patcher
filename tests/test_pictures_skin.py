"""Picture Studio's Skin tone (src/vv_pictures_skin.py): every villager picture in all five games can be drawn in the
game's own art or any of the ten tones, and a toned picture is what the Skin Tones patch draws.

* The pixels: the Studio's copy of a sheet in a tone (vv_pictures_skin.Toner, one row of cells at a time, the
  Studio's own PNG reader) must equal, row for row, the tone sheet the patcher writes into the game
  (vv_skin_tone_art.write_tone_sheets, Pillow) -- with the owner's shipped marking (soft-edged cuts included) and
  with the colour rule alone.  On made-up sheets always; on the game's own sheets (research/game-images, never
  committed) when they are there.
* The draws: a toned plan is the plan with each head, body and action sheet (and the held baby's cell) named as
  "VVFP Skin Tones.dll" names the tone's copy; nothing else changes.
* The choice: offered on From my save and Make your own in every game; From my save starts at the tone the Skin
  Tones file keeps for the villager, found by the identity the DLL keys it by.
"""
from __future__ import annotations

import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_picture_image as pi  # noqa: E402
import vv_pictures_common as common  # noqa: E402
import vv_pictures_skin as skin  # noqa: E402
import vv_skin_tone_art as art  # noqa: E402
import vv_skin_tones as tones  # noqa: E402

try:
    from PIL import Image as PILImage
    HAVE_PIL = True
except ImportError:  # pragma: no cover
    HAVE_PIL = False

GAMES = ROOT / "research" / "game-images"
TITLES = {1: "A New Home", 2: "The Lost Children", 3: "The Secret City", 4: "The Tree of Life", 5: "New Believers"}


def images_of(game: int) -> Path:
    return GAMES / f"Virtual Villagers - {TITLES[game]}" / "Images"


class Folder:
    """A picture source over a folder (read only)."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)

    def read(self, name: str):
        for path in self.folder.iterdir():
            if path.name.casefold() == name.casefold():
                return path.read_bytes()
        return None


def made_sheet(w: int, h: int) -> list:
    """A made-up sprite sheet: skin-coloured blobs (warm, lit and shaded), hair and clear pixels."""
    out = []
    for y in range(h):
        for x in range(w):
            cx, cy = x % 40, y % 65
            if (cx - 20) ** 2 + (cy - 30) ** 2 < 150:
                shade = 40 * ((cx + cy) % 5)
                out.append((min(255, 200 + shade // 4), min(255, 150 + shade // 5), min(255, 110 + shade // 6), 255))
            elif (cx - 20) ** 2 + (cy - 14) ** 2 < 60:
                out.append((60, 30, 10, 255))
            elif 10 <= cx < 30 and 45 <= cy < 60:
                out.append((205, 160, 120, 200 if cx % 3 else 255))
            else:
                out.append((0, 0, 0, 0))
    return out


def save_png(pixels: list, size, path: Path) -> None:
    image = PILImage.new("RGBA", size)
    image.putdata(pixels)
    image.save(path)


def cell_of(sheet: pi.Image, rect) -> list:
    return [sheet.pixel(x, y) for y in range(rect[1], rect[3]) for x in range(rect[0], rect[2])]


def written_cell(path: Path, rect) -> list:
    with PILImage.open(path) as opened:
        image = opened.convert("RGBA")
    return list(image.crop(rect).getdata())


@unittest.skipUnless(HAVE_PIL, "Pillow is needed to write the patcher's tone sheets")
class StudioPixelsAreThePatchers(unittest.TestCase):
    """Made-up sheets and markings: the Studio's toned cells equal the patcher's tone sheets."""

    def check(self, game: int, name: str, w: int, h: int, marking: dict, tone_list) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            images, out, edits = tmp / "Images", tmp / "out", tmp / "edits"
            images.mkdir()
            pixels = made_sheet(w, h)
            save_png(pixels, (w, h), images / name)
            stem = Path(name).stem
            for leaf, layer in marking.items():
                (edits / stem).mkdir(parents=True, exist_ok=True)
                save_png(layer, (w, h), edits / stem / leaf)
            art.write_tone_sheets(game, images, out, edits=[edits], tones=tone_list, names=[name])
            sheets = pi.Sheets(Folder(images), game=game)
            sheets.toner = skin.Toner(game, edits=[edits])
            spec = art.spec_named(game, name)
            cw, ch = spec["cell"]
            baby = spec["kind"] == "baby"
            cells = (art.BABY_CELL, (0, 0), (5, 1)) if baby else ((0, 0), (1, h // ch - 1), (w // cw - 1, 1))
            for tone in tone_list:
                toned = art.installed_name(tone, spec["name"])
                for col, row in cells:
                    rect = (col * cw, row * ch, (col + 1) * cw, (row + 1) * ch)
                    piece = sheets.piece(pi.Draw(toned, rect, 0, 0))
                    with self.subTest(game=game, name=name, tone=tone, cell=(col, row)):
                        self.assertEqual(cell_of(piece, (0, 0, cw, ch)), written_cell(out / toned, rect))
                        if not baby or (col, row) == art.BABY_CELL:
                            self.assertNotEqual(cell_of(piece, (0, 0, cw, ch)), cell_of(sheets.image(name), rect))

    def test_the_colour_rule(self) -> None:
        self.check(4, "male_heads00.png", 160, 195, {}, (1, 6, 10))

    def test_a_painted_mask(self) -> None:
        w, h = 120, 130
        mask = [(255, 255, 255, 255) if (i % w) % 40 < 25 else (0, 0, 0, 0) for i in range(w * h)]
        self.check(2, "female_bodies01.png", w, h, {"mask.png": mask}, (2, 9))

    def test_a_tones_own_soft_edged_cut(self) -> None:
        w, h = 120, 195
        own = made_sheet(w, h)
        layer = [(255, 255, 255, (a // 3 if (i % w) % 40 < 12 else a)) for i, (_r, _g, _b, a) in enumerate(own)]
        mask = [(255, 255, 255, 255)] * (w * h)
        self.check(5, "female_actions01.png", w, h, {"skin_03.png": layer, "mask.png": mask}, (3, 4))

    def test_the_held_baby(self) -> None:
        self.check(4, "carrying.png", 520, 240, {}, (5,))


@unittest.skipUnless(HAVE_PIL and images_of(5).is_dir(), "the game's pictures (research/game-images) are needed")
class GameSheetsAreThePatchers(unittest.TestCase):
    """The game's own sheets with the owner's shipped marking: a few cells of a few sheets in every game."""

    CASES = ((1, "female_heads.png", (4, 7)), (2, "male_heads_old.png", (10,)), (3, "female_bodies01.png", (1,)),
             (4, "carrying.png", (7,)), (4, "BigHeads10.png", (2,)), (5, "BigBodies.png", (8,)),
             (5, "BigHeads00.png", (3,)), (5, "male_actions02.png", (6,)))

    def test_cells(self) -> None:
        for game, name, tone_list in self.CASES:
            images = images_of(game)
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                art.write_tone_sheets(game, images, out, tones=tone_list, names=[name])
                sheets = pi.Sheets(Folder(images), game=game)
                spec = art.spec_named(game, name)
                cw, ch = spec["cell"]
                w, h = sheets.size(name)
                for tone in tone_list:
                    toned = art.installed_name(tone, spec["name"])
                    cells = {(0, 0), (w // cw - 1, h // ch - 1), (w // cw // 2, h // ch // 2), (min(3, w // cw - 1), 0)}
                    for col, row in sorted(cells):
                        rect = (col * cw, row * ch, (col + 1) * cw, (row + 1) * ch)
                        with self.subTest(game=game, name=name, tone=tone, cell=(col, row)):
                            piece = sheets.piece(pi.Draw(toned, rect, 0, 0))
                            self.assertEqual(cell_of(piece, (0, 0, cw, ch)), written_cell(out / toned, rect))


class TheChoice(unittest.TestCase):
    def test_every_tone_is_offered(self) -> None:
        for saved in (False, True):
            labels = [o.label for o in skin.tone_options(saved)]
            self.assertEqual(labels[-11:], [tones.GAMES_OWN_NAME] + [tones.tone_name(n) for n in range(1, 11)])
            self.assertTrue(all(len(text) <= 32 for text in labels))
            keys = [f.key for f in skin.fields(saved)]
            self.assertEqual(keys, ["skin", "baby_skin"])
        self.assertEqual([o.key for o in skin.baby_options()][:2], [skin.SAME, 0])
        self.assertEqual(skin.fields(True)[0].default, skin.SAVED)
        self.assertEqual(skin.fields(False)[0].default, 0)

    def test_what_is_chosen(self) -> None:
        kept = 0x37                    # the villager Medium brown (7), her baby Light golden (3)
        self.assertEqual(skin.chosen(5, {"skin": skin.SAVED, "baby_skin": skin.SAVED}, kept), (7, 3))
        self.assertEqual(skin.chosen(4, {"skin": skin.SAVED, "baby_skin": skin.SAVED}, 0x07), (7, 7))
        for game in (1, 2, 3):          # every game draws the held baby in its own tone (the owner, 2026-12-08)
            self.assertEqual(skin.chosen(game, {"skin": skin.SAVED, "baby_skin": skin.SAVED}, kept), (7, 3))
            self.assertEqual(skin.chosen(game, {"skin": skin.SAVED, "baby_skin": skin.SAVED},
                                         (tones.TONE_GAMES_OWN << 4) | 7), (7, 0), "a Default/Base Game baby")
        self.assertEqual(skin.chosen(5, {"skin": skin.SAVED, "baby_skin": skin.SAVED}, 0), (0, 0))
        self.assertEqual(skin.chosen(5, {"skin": skin.SAVED}, tones.TONE_GAMES_OWN), (0, 0))
        self.assertEqual(skin.chosen(2, {"skin": 4, "baby_skin": skin.SAME}), (4, 4))
        self.assertEqual(skin.chosen(2, {"skin": 4, "baby_skin": 9}), (4, 9))
        self.assertEqual(skin.chosen(2, {}), (0, 0))
        self.assertEqual(skin.without({"skin": 1, "baby_skin": 2, "pose": 3}), {"pose": 3})
        self.assertEqual(skin.detail(0), "")
        self.assertEqual(skin.detail(0x35), "skin tone: Copper (patcher), the baby's: Light golden")

    def test_names(self) -> None:
        self.assertEqual(skin.parse("vvfp_skin_05_male_heads00.png"), (5, "male_heads00.png"))
        self.assertEqual(skin.parse("VVFP_SKIN_10_BigBodies.png"), (10, "BigBodies.png"))
        for name in ("male_heads00.png", "vvfp_skin_11_x.png", "vvfp_skin_00_x.png", "vvfp_skin_5_x.png",
                     "vvfp_skin_05_"):
            self.assertIsNone(skin.parse(name), name)

    def test_only_skin_sheets_are_toned(self) -> None:
        plan = [pi.Draw("peep_shadow1.png", (0, 0, 68, 64), 0, 0, what="shadow"),
                pi.Draw("female_bodies00.png", (0, 0, 40, 65), 0, 0, what="body"),
                pi.Draw("female_heads10.png", (0, 0, 40, 65), 0, 0, what="head"),
                pi.Draw("bigbodies.png", (0, 0, 80, 130), 0, 0, what="body"),
                pi.Draw("vv5_heathenheads.png", (0, 0, 40, 65), 0, 0, what="mask"),
                pi.Draw("carrying.png", (120, 0, 160, 40), 0, 0, what="item"),
                pi.Draw("carrying.png", (160, 0, 200, 40), 0, 0, what="item"),
                pi.Draw("skelly.png", (0, 0, 40, 40), 0, 0, what="skeleton")]
        files = [d.file for d in skin.toned(5, plan, 6, 2)]
        self.assertEqual(files, ["peep_shadow1.png", "vvfp_skin_06_female_bodies00.png",
                                 "vvfp_skin_06_female_heads10.png", "vvfp_skin_06_BigBodies.png",
                                 "vv5_heathenheads.png", "vvfp_skin_02_carrying.png", "carrying.png", "skelly.png"])
        self.assertEqual(skin.toned(5, plan, 0, 0), plan)
        first = skin.toned(1, [pi.Draw("carrying.png", (120, 0, 160, 25), 0, 0)], 0, 4)[0]
        self.assertEqual(first.file, "vvfp_skin_04_carrying.png")


class TheSkinTonesFile(unittest.TestCase):
    def test_the_dll_keys_villagers_as_the_head_looks_do(self) -> None:
        """native/vvfp_skin_tones LAYOUT: the name, its length and, from the name, the sex and parents' names (or
        A New Home's family) are the fields head_look_identity reads."""
        text = (ROOT / "native" / "vvfp_skin_tones" / "vvfp_skin_tones.c").read_text(encoding="utf-8")
        rows = re.findall(r"\{ (0x[0-9A-F]+)u,\s+(0x[0-9A-F]+)u,\s+(0x[0-9A-F]+)u,\s+(0x[0-9A-F]+)u,\s+(0x[0-9A-F]+)u,"
                          r"\s+(0x[0-9A-F]+|0)u,\s+(0x[0-9A-F]+|0)u,\s+(0x[0-9A-F]+|0)u,", text)
        self.assertEqual(len(rows), 5)
        layout = {g: [int(v, 16) for v in row] for g, row in zip(range(1, 6), rows)}
        _stride, _present, name, name_bytes, sex, _father, _mother, family = layout[1]
        self.assertEqual((name_bytes, sex - name, family - name), (0x1C, -0x20, -4))
        checker = common._checker()
        for game in range(2, 6):
            _stride, _present, name, name_bytes, sex, father, mother, family = layout[game]
            lay = checker.LAYOUTS[game]
            self.assertEqual((name_bytes, sex - name, father - name, mother - name, family),
                             ({2: 0x18}.get(game, 0x19), lay.gender, lay.father, lay.mother, 0), game)

    def test_each_villager_gets_their_own_byte(self) -> None:
        def villager(rank: int, name: bytes) -> common.SaveVillager:
            raw = bytearray(0x200)
            raw[0x80:0x80 + len(name)] = name
            return common.SaveVillager(rank=rank, name=name.decode(), male=True, age=600, head=0, body=0, health=50,
                                       at=0x80, data=bytes(raw))
        people = [villager(0, b"Ana"), villager(1, b"Bo"), villager(2, b"Twin"), villager(3, b"Twin")]
        ids = [common.head_look_identity(4, v) for v in people]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = tones.file_path(folder / "Virtual Villagers Fun Patcher", 2)
            path.parent.mkdir(parents=True)
            values = [0x35, tones.TONE_GAMES_OWN, 0x02, 0x08] + [0] * 146
            path.write_bytes(tones.pack(4, [1, 2, 3, 4] + [0] * 146, ids + [0] * 146, values, [5, 1, 2, 8] + [0] * 146))
            found = common.skin_tones_by_rank(folder, 4, 2, people)
            self.assertEqual(found, {0: 0x35, 1: tones.TONE_GAMES_OWN})      # the two "Twin"s are never guessed
            self.assertEqual(common.skin_tones_by_rank(folder, 5, 2, people), {})
            self.assertEqual(common.skin_tones_by_rank(folder, 4, 3, people), {})


class EveryGameOffersIt(unittest.TestCase):
    def test_both_tabs_in_every_game(self) -> None:
        import importlib
        for game in range(1, 6):
            module = importlib.import_module(f"vv_pictures_vv{game}")
            renderer = module.Renderer(None)
            saved = [f.key for f in renderer.saved_fields()]
            made = [f.key for s in renderer.custom_choices() if s.key == "villager" for f in s.fields]
            for keys in (saved, made):
                self.assertIn("skin", keys, game)
                self.assertIn("baby_skin", keys, game)
            self.assertEqual(renderer.sheets.game, game)


@unittest.skipUnless(images_of(5).is_dir(), "the game's pictures (research/game-images) are needed")
class EveryGameDrawsIt(unittest.TestCase):
    def test_a_toned_villager_in_every_game(self) -> None:
        import importlib
        specs = {1: {"stage": ("adult", 600)}, 2: {"stage": ("adult", 600)}, 3: {"stage": 600},
                 4: {"life": ("adult", 600)}, 5: {"stage": ("adult", 600)}}
        for game in range(1, 6):
            module = importlib.import_module(f"vv_pictures_vv{game}")
            renderer = module.load(pi.FolderSource(images_of(game).parent))
            spec = dict(specs[game], subject="villager", skin=8, head=2, body=3)
            plan = renderer.plan_custom(spec)
            files = [d.file for d in plan if d.what in ("head", "body")]
            self.assertTrue(files and all(f.startswith("vvfp_skin_08_") for f in files), (game, files))
            own = renderer.render_custom(dict(spec, skin=0))
            toned = renderer.render_custom(spec)
            self.assertEqual((own.width, own.height), (toned.width, toned.height), game)
            self.assertNotEqual(own.data, toned.data, game)


if __name__ == "__main__":
    unittest.main()
