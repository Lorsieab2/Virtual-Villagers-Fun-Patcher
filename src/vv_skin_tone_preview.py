"""The Skin Tones preview: a woman and a man, both adults, in each of the ten tones (the owner, 2026-11-28: the row's
"?" and How to Use show "female+male adult in all 10 tones, Change Appearance orientation", built from the player's
own files).

Made when it is asked for, from the player's own installed game sheets: the game's art is never shipped.  Each
figure is drawn as Change Appearance shows a villager: the head's front-facing column (5) of the head sheet over
the body's front-facing standing frame (column 8 of the body sheet; the owner: one frame RIGHT of the back-facing
one), the head lifted 4 pixels above the body, as the village stands an adult.  The tones are made exactly as the
patch makes them (src/vv_skin_tone_art.py, with the owner's shipped marking), so the preview is what the game will
show.

No extra package is needed (Codex, PR #900): the pictures are read with the patcher's own pure-Python PNG code
(vv_picture_image, as vv_skin_tone_art reads them) and the words are drawn by the window (Tk), not into the picture.
Nothing is written into the game's folder.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass
from pathlib import Path

import vv_picture_image
import vv_skin_tone_art
import vv_skin_tones

HEAD_COL = 5            # the head sheet's front-facing column (native/vv4_origins_icons VV_HEAD_FRAME_COL)
BODY_COL = 8            # the body sheet's front-facing standing frame (VV_BODY_FRAME_COL)
CELL = (40, 65)
# The two adults shown (head row, body row): the same pair as scripts/skin_tone_sheets.py's previews.
PEOPLE = (("Woman", "female", 10, 3), ("Man", "male", 11, 6))
FIGURE = (44, 72)       # one figure's box: body at (2, 6), head at (2, 2), as the village stands an adult
BACKGROUND = (104, 142, 78, 255)    # the green ground
COLUMN, LEFT = 84, 56   # a tone's column at least this wide; the row names' margin on the left
LINE, LABEL_HEIGHT = 14, 32         # a name's line, and the strip under the figures for two lines of it


def head_sheet(game: int, sex: str) -> str:
    return f"{sex}_heads00.png" if game in (4, 5) else f"{sex}_heads.png"


def body_sheet(sex: str, body: int) -> str:
    return f"{sex}_bodies0{body // 10}.png"


def _spec(game: int, name: str) -> dict:
    return next(s for s in vv_skin_tone_art.sheets_of(game) if s["name"] == name)


def _image(width: int, height: int, pixels) -> vv_picture_image.Image:
    return vv_picture_image.Image(width, height, bytearray(itertools.chain.from_iterable(pixels)))


def _over(canvas: vv_picture_image.Image, src: vv_picture_image.Image, x: int, y: int) -> None:
    """`src` over `canvas` at (x, y), clipped: Pillow's alpha_composite to the bit (its AlphaComposite.c, 7-bit
    precision), so the figures are the very pixels the Pillow-made preview had."""
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(canvas.width, x + src.width), min(canvas.height, y + src.height)
    sd, dd = src.data, canvas.data
    for yy in range(y0, y1):
        s = ((yy - y) * src.width + (x0 - x)) * 4
        d = (yy * canvas.width + x0) * 4
        for _ in range(x1 - x0):
            sa = sd[s + 3]
            if sa:
                blend = dd[d + 3] * (255 - sa)
                outa255 = sa * 255 + blend
                coef1 = sa * 255 * 255 * 128 // outa255
                coef2 = 255 * 128 - coef1
                for k in range(3):
                    t = sd[s + k] * coef1 + dd[d + k] * coef2 + (0x80 << 7)
                    dd[d + k] = (((t >> 8) + t) >> 8) >> 7
                t = outa255 + 0x80
                dd[d + 3] = ((t >> 8) + t) >> 8
            s += 4
            d += 4


def _cells(game: int, images: Path, name: str, col: int, row: int, edits) -> list:
    """[the game's own cell, then each tone's] of one cell of one sheet, as vv_picture_image pictures: the skin
    exactly as the patch finds it on the whole sheet (the owner's marking, else the colour rule), then the cell's
    own row recoloured (a tone's shading reads only its row, so this is the patch's own result for that row).  Read
    as vv_skin_tone_art.write_tone_sheets reads it (read_rgba, painted_mask, painted_skin)."""
    source = vv_skin_tone_art._find(Path(images), name)
    if source is None:
        raise FileNotFoundError(f"{name} is not in {images}")
    whole = vv_skin_tone_art.read_rgba(source)
    width, height = whole[0], whole[1]
    w, h = CELL
    if (col + 1) * w > width or (row + 1) * h > height:
        raise ValueError(f"{name} has no cell at column {col}, row {row}")
    stem = Path(name).stem
    mask = None
    mask_layer = vv_skin_tone_art._edit(edits, stem, "mask.png")
    if mask_layer is not None:
        layer = vv_skin_tone_art.read_rgba(mask_layer)
        if layer[:2] == whole[:2]:
            mask = vv_skin_tone_art.painted_mask(layer[2], whole[2])
    if mask is None:
        mask = vv_skin_tone_art.mask_for(game, _spec(game, name), whole)
    first, last = row * h * width, (row + 1) * h * width
    sheet = (width, h, whole[2][first:last])
    out = [_image(width, h, sheet[2]).sub(col * w, 0, w, h)]
    for tone in range(1, vv_skin_tones.TONE_COUNT + 1):
        painted = vv_skin_tone_art._edit(edits, stem, f"skin_{tone:02d}.png")
        skin, soft = None, {}
        if painted is not None:
            layer = vv_skin_tone_art.read_rgba(painted)
            if layer[:2] == whole[:2]:
                skin, soft = vv_skin_tone_art.painted_skin(layer[2], whole[2])
        skin = mask if skin is None else skin
        here = {i - first for i in skin if first <= i < last}
        weights = {i - first: share for i, share in soft.items() if first <= i < last}
        made = vv_skin_tone_art.recolour(sheet, here, vv_skin_tones.TONE_TABLE[tone - 1], h, weights,
                                         lips=_spec(game, name)["kind"] == "heads")
        out.append(_image(width, h, made).sub(col * w, 0, w, h))
    return out


def figures(game: int, images: Path, edits=None) -> dict:
    """{"Woman": [the game's own figure, tone 1 ... tone 10], "Man": [...]} as vv_picture_image pictures of FIGURE
    size."""
    if edits is None:
        edits = [vv_skin_tone_art.OWNER_EDITS / f"vv{game}"]
    out = {}
    for label, sex, head, body in PEOPLE:
        heads = _cells(game, images, head_sheet(game, sex), HEAD_COL, head, edits)
        bodies = _cells(game, images, body_sheet(sex, body), BODY_COL, body % 10, edits)
        row = []
        for head_cell, body_cell in zip(heads, bodies):
            canvas = vv_picture_image.Image(*FIGURE)
            _over(canvas, body_cell, 2, 6)
            _over(canvas, head_cell, 2, 2)
            row.append(canvas)
        out[label] = row
    return out


@dataclass
class Preview:
    """The preview: `image`, the figures on the green ground (a vv_picture_image picture); the words go on it in the
    window (Tk), never into the picture, so no extra package is needed: `rows` [(name, x, y)], each row's name, its
    left end and middle at (x, y); `names` [(line, x, y)], each tone's name under its column, a line a word, centred
    on x with its top at y."""
    image: vv_picture_image.Image
    rows: list
    names: list
    background: tuple = BACKGROUND


def preview(game: int, images: Path, zoom: int = 2, edits=None, games_own: bool = False) -> Preview:
    """The preview: the woman's row over the man's, one column a tone (light to dark), each tone's name under its
    column (a line a word).  `games_own`: the game's own skin first, as "Default/Base Game"."""
    rows = figures(game, images, edits)
    names = [vv_skin_tones.tone_name(n) for n in range(1, vv_skin_tones.TONE_COUNT + 1)]
    if games_own:
        names = [vv_skin_tones.GAMES_OWN_NAME] + names
    else:
        rows = {label: figs[1:] for label, figs in rows.items()}
    fw, fh = FIGURE[0] * zoom, FIGURE[1] * zoom
    col_w, left = max(fw, COLUMN), LEFT
    picture = vv_picture_image.Image(left + col_w * len(names), fh * len(rows) + LABEL_HEIGHT)
    picture.data[:] = bytes(BACKGROUND) * (picture.width * picture.height)
    row_words = []
    for k, (label, figs) in enumerate(rows.items()):
        row_words.append((label, 6, k * fh + fh // 2))
        for c, fig in enumerate(figs):
            _over(picture, fig.scaled(zoom), left + c * col_w + (col_w - fw) // 2, k * fh)
    name_words = []
    for c, name in enumerate(names):
        for line, text in enumerate(name.split(" ")):
            name_words.append((text, left + c * col_w + col_w // 2, fh * len(rows) + 2 + LINE * line))
    return Preview(picture, row_words, name_words)


def images_folder(game: int, folders) -> Path | None:
    """The first of `folders` (game folders or their Images folders) holding this game's head and body sheets."""
    for folder in folders:
        for candidate in (Path(folder), Path(folder) / "Images"):
            try:
                if candidate.is_dir() and all(vv_skin_tone_art._find(candidate, name) is not None
                                              for name in (head_sheet(game, "male"), body_sheet("male", 6))):
                    return candidate
            except OSError:
                continue
    return None
