"""Render the Mausoleum's graves with their names, before and after the last name's own line
(Villagers Have Last Names; native/vvfp_last_names, THE MAUSOLEUM; the owner, 2026-12-08).

    python scripts/render_memorial_names.py [output folder] [game images root]

The game images root holds "Virtual Villagers - <title>\\Images" for The Tree of Life and New Believers (default:
research\\game-images, a copy of the games' Images folders; never committed).  For each game two pictures are
written: the stock screen ("before") and the patched one ("after"), each at 1x and 2x.  They are drawn the game's way
from its own art and font, as its grave draw places them (The Tree of Life 0x43CDF0, New Believers 0x43F6C0): the
background, then each grave (graves.png, 144 x 167) at (centre - 72, row top) in the list's clip, five to a row (the
column table: 72, 216, 360, 504, 648 from the clip's left), rows 157 apart from the clip's top + 20, the name in
Burweed (the renderer's own font) as two dark teal copies at (x - 1, y + 9) and (x + 2, y + 12) and the light one at
(x, y + 10), y the row top + 0x6C.  The dead villager's figure in each grave and the frame's top and bottom pieces are
not drawn.  The last row of each picture is placed where it sits when the list is scrolled to its end.

The rule for the lines (`grave_lines`) is the companion's, kept beside it here so the pictures and
tests/test_mausoleum_last_name_line.py can use it; that test checks it against the C source's constants and the
harness's cases.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_picture_image as pi  # noqa: E402
import vv_pictures_text as text  # noqa: E402

# The companion's constants (native/vvfp_last_names/vvfp_last_names.c).
ROOM = 140
MAX_LINES = 3
LINE_MAX = 64
TOP_ROWS = 3

# The screen (read from the stock executables; see the module text).
GRAVE_W, GRAVE_H = 144, 167
PITCH = GRAVE_H - 10
COLUMNS = (72, 216, 360, 504, 648)
NAME_DY = 0x6C
SHADOW = 0xFF685113          # dark teal (0x13, 0x51, 0x68), as the game passes it
LIGHT = 0xFFF5E762           # light cyan (0x62, 0xE7, 0xF5)
COPIES = ((-1, 9, SHADOW), (2, 12, SHADOW), (0, 10, LIGHT))
SCREENS = {
    4: {"background": "Mausoleum_UI_BG.jpg", "clip": (13, 31, 13 + 5 * GRAVE_W, 600)},
    5: {"background": "Mausoleum_UI_BG.jpg", "clip": (0x71, 0x79, 0x71 + 5 * GRAVE_W, 0x28A)},
}


def _numeral(word: str) -> bool:
    return bool(word) and all(c in "IVXLCDM" for c in word)


def split(name: str) -> tuple[str, str] | None:
    """(first name, the rest) for a name with a last name, or None for the stock line."""
    if not name or len(name.encode("cp1252", errors="replace")) >= LINE_MAX:
        return None
    body = name.rstrip(" ")
    n = body.find(" ")
    if n <= 0:
        return None
    rest = body[n:].lstrip(" ")
    if not any(w and not _numeral(w) for w in rest.split(" ")):
        return None
    return body[:n], rest


def grave_lines(name: str, width) -> list[str]:
    """The lines the companion draws a grave's name in (`width(str) -> pixels`): [name] for the stock line."""
    parts = split(name)
    if parts is None:
        return [name]
    first, rest = parts
    if width(rest) <= ROOM:
        return [first, rest]
    lines = [first, ""]
    for word in [w for w in rest.split(" ") if w]:
        if not lines[-1]:
            lines[-1] = word
        elif width(f"{lines[-1]} {word}") <= ROOM or len(lines) == MAX_LINES:
            lines[-1] = f"{lines[-1]} {word}"
        else:
            lines.append(word)
    return lines


def line_step(font: text.GameFont) -> int:
    return font.line_height - TOP_ROWS


def placed(font: text.GameFont, name: str, y: int, patched: bool) -> list[tuple[str, int]]:
    """(line, top y) of each line of a name whose stock line is at `y`."""
    def width(s: str) -> int:
        return font.width(text.game_bytes(s))
    lines = grave_lines(name, width) if patched else [name]
    if len(lines) < 2:
        return [(name, y)]
    step = line_step(font)
    top = y - (len(lines) - 1) * step // 2
    return [(line, top + i * step) for i, line in enumerate(lines)]


class Screen:
    def __init__(self, game: int, images: Path) -> None:
        self.game = game
        self.images = images
        info = text.font_info(game, "burweed")
        self.sheet = pi.decode_png((images / info["sheet"]).read_bytes())
        self.font = text.GameFont(game, "burweed", (self.sheet.width, self.sheet.height))
        self.grave = pi.decode_png((images / "graves.png").read_bytes())

    def name(self, canvas: pi.Image, name: str, cx: int, y: int, colour: int, patched: bool, clip) -> None:
        for line, top in placed(self.font, name, y, patched):
            data = text.game_bytes(line)
            img = text.game_render(self.font, self.sheet, data, colour)
            _draw_clipped(canvas, img, text.centred_x(self.font, data, cx), top, clip)

    def render(self, rows: list[list[str]], patched: bool):
        from PIL import Image as PILImage
        screen = SCREENS[self.game]
        background = PILImage.open(self.images / screen["background"]).convert("RGBA")
        canvas = pi.Image(background.width, background.height, bytearray(background.tobytes()))
        x0, y0, x1, y1 = clip = screen["clip"]
        count = len(rows)
        content = max(3, count) * PITCH + 0x19
        scroll = max(0, content - (y1 - y0))           # the list scrolled to its end
        first_top = y0 - scroll % PITCH + 0x14
        skipped = scroll // PITCH
        for r, row in enumerate(rows[skipped:]):
            top = first_top + r * PITCH
            if top >= y1:
                break
            for c, name in enumerate(row):
                cx = x0 + COLUMNS[c]
                _draw_clipped(canvas, self.grave, cx - GRAVE_W // 2, top, clip)
                if not name:
                    continue
                y = top + NAME_DY
                for dx, dy, colour in COPIES:
                    self.name(canvas, name, cx + dx, y + dy, colour, patched, clip)
        return canvas


def _draw_clipped(canvas: pi.Image, img: pi.Image, x: int, y: int, clip) -> None:
    x0, y0, x1, y1 = clip
    sx0, sy0 = max(0, x0 - x), max(0, y0 - y)
    sx1, sy1 = min(img.width, x1 - x), min(img.height, y1 - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    canvas.draw(img.sub(sx0, sy0, sx1 - sx0, sy1 - sy0), x + sx0, y + sy0)


SAMPLE = [
    ["Kalani", "Soda Akikai", "Mele Temitope", "Pangai Makawee", "Kai"],
    ["Ana Kala-Wiki", "Nalu Akikai II", "Tavita", "Lelei Matareka", "Bo Abcdefghij Klmnopq"],
    ["Supercalifragilisti", "Al Mahina Kekoa", "Ikaika Awanata", "Moana II", "Keala Tawonga"],
    ["Wikimak Wikimak", "Pua Tangaroa", "Mana", "Hoku Kawanga III", "Lani Wakanda"],
]
# Four rows: the list scrolls, and the picture shows it scrolled to its end (the last row at the bottom).


def main(argv: list[str]) -> int:
    out = Path(argv[0]) if argv else ROOT / "outputs" / "memorial-names"
    art = Path(argv[1]) if len(argv) > 1 else ROOT / "research" / "game-images"
    out.mkdir(parents=True, exist_ok=True)
    for game in (4, 5):
        images = art / f"Virtual Villagers - {text.TITLES[game]}" / "Images"
        if not (images / "graves.png").is_file():
            print(f"skipped {text.TITLES[game]}: no {images / 'graves.png'}")
            continue
        screen = Screen(game, images)
        for patched, label in ((False, "before"), (True, "after")):
            canvas = screen.render(SAMPLE, patched)
            stem = f"VV{game} {text.TITLES[game]} Mausoleum - {label}"
            pi.save_png(canvas, out / f"{stem}.png", margin=0)
            pi.save_png(canvas, out / f"{stem} (2x).png", scale=2, margin=0)
            print(out / f"{stem}.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
