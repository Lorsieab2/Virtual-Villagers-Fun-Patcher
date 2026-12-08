"""Picture Studio: the Skin Tones patch's ten tones on every villager picture, in all five games (the owner,
2026-12-02: "picture studio should have every single option no matter what").

THE CHOICE.  "Skin tone" is offered on every villager, From my save and Make your own, whether or not the Skin
Tones patch is in the game: "Game's own" and the ten tones (src/vv_skin_tones.py).  From my save starts at the
villager's own tone when "Skin Tones - Save <S>.dat" keeps one (vv_pictures_common.skin_tones_by_rank), else
"Game's own".  "Baby's skin tone" is the held baby's (carrying.png cell 3): From my save, as the patch draws it
-- The Tree of Life and New Believers draw the held baby in the tone kept for it at the conception (with none
kept, the carrier's own tone), the other three games in the game's own art.

THE PIXELS.  A toned draw is the draw the patched game makes: the same cell of the tone's copy of the sheet,
"vvfp_skin_<NN>_<sheet>" (vv_skin_tone_art.installed_name), as "VVFP Skin Tones.dll" swaps the sheet.  That
copy is made here from the player's own sheet exactly as the patcher makes it (vv_skin_tone_art: the owner's
shipped marking, else the colour rule; then recolour), one row of cells at a time: a tone's shading reads only
its own row of cells, so the row the cell is cut from is the patch's own row, pixel for pixel
(tests/test_pictures_skin.py holds it to vv_skin_tone_art.write_tone_sheets).  Each tone's copy is kept while
the window is open.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import vv_picture_image as pi
import vv_skin_tone_art as art
import vv_skin_tones as tones

SAVED = "saved"                 # From my save: as the Skin Tones file has it
SAME = "same"                   # the baby: the villager's own choice
HELD_BABY_GAMES = (4, 5)        # the games whose patch draws the held baby in its own tone


def tone_options(saved: bool = False) -> tuple:
    out = [pi.Option(0, tones.GAMES_OWN_NAME)]
    out += [pi.Option(n, tones.tone_name(n), patcher=True) for n in range(1, tones.TONE_COUNT + 1)]
    if saved:
        out.insert(0, pi.Option(SAVED, "As the Skin Tones file has it"))
    return tuple(out)


def baby_options(saved: bool = False) -> tuple:
    first = pi.Option(SAVED, "As the game draws it") if saved else pi.Option(SAME, "Same as the skin tone")
    return (first,) + tone_options()


def fields(saved: bool = False) -> tuple:
    """The two pickers: the villager's skin tone and the held baby's."""
    return (pi.Field("skin", "Skin tone", tone_options(saved), SAVED if saved else 0),
            pi.Field("baby_skin", "Baby's skin tone", baby_options(saved), SAVED if saved else SAME))


def _tone(value) -> int:
    try:
        tone = int(value)
    except (TypeError, ValueError):
        return 0
    return tone if 1 <= tone <= tones.TONE_COUNT else 0


def chosen(game: int, options: dict, kept: int = 0) -> tuple[int, int]:
    """(the villager's tone, the held baby's), 0 for the game's own art, from the pickers' values.  `kept`: the
    villager's byte in the Skin Tones file (0 none), for SAVED."""
    skin = options.get("skin", 0)
    tone = tones.tone_of(kept) if skin == SAVED else _tone(skin)
    baby = options.get("baby_skin", SAME)
    if baby == SAVED:
        if game in HELD_BABY_GAMES:
            promised = tones.pending_baby_tone(kept)
            # Default/Base Game (15) is a promised tone, drawn with the game's own art; 0 is none promised.
            baby = 0 if promised == tones.TONE_GAMES_OWN else promised or tones.tone_of(kept)
        else:
            baby = 0
    elif baby == SAME or baby is None:
        baby = tone
    return tone, _tone(baby)


def without(options: dict) -> dict:
    """The options without the two pickers (for a renderer's own pose reading)."""
    return {k: v for k, v in options.items() if k not in ("skin", "baby_skin")}


def detail(kept: int, capital: bool = False) -> str:
    """The details line's words for a villager's kept byte: "" when the Skin Tones file keeps nothing."""
    if not kept & 0x0F:
        return ""
    text = f"{'S' if capital else 's'}kin tone: {tones.tone_name(tones.tone_of(kept))} (patcher)"
    baby = tones.pending_baby_tone(kept)
    if baby:
        text += f", the baby's: {tones.tone_name(baby)}"
    return text


def toned(game: int, plan, tone: int, baby: int = 0) -> list:
    """The plan as the patched game draws it in these tones: every head, body and action sheet's cell from the
    tone's copy, and the held baby's (carrying.png cell 3) from the baby's tone's.  Everything else (shadows,
    masks, items, skeletons, ripples) is the game's own."""
    out = []
    for call in plan:
        spec = art.spec_named(game, call.file)
        wanted = 0
        if spec is not None:
            if spec["kind"] == "baby":
                (cw, ch), (bx, by) = spec["cell"], art.BABY_CELL
                if tuple(call.rect) == (bx * cw, by * ch, (bx + 1) * cw, (by + 1) * ch):
                    wanted = baby
            else:
                wanted = tone
        if 1 <= wanted <= tones.TONE_COUNT:
            call = replace(call, file=art.installed_name(wanted, spec["name"]))
        out.append(call)
    return out


def parse(name: str) -> tuple[int, str] | None:
    """(tone, the game's own sheet) of a tone's sheet name "vvfp_skin_NN_<sheet>", or None."""
    text = str(name)
    if not text.casefold().startswith(art.PREFIX) or len(text) < len(art.PREFIX) + 4:
        return None
    number, rest = text[len(art.PREFIX):len(art.PREFIX) + 2], text[len(art.PREFIX) + 3:]
    if not number.isdigit() or text[len(art.PREFIX) + 2] != "_" or not rest:
        return None
    tone = int(number)
    return (tone, rest) if 1 <= tone <= tones.TONE_COUNT else None


def _pixels(image: pi.Image, top: int, bottom: int) -> list:
    """The pixels of rows top..bottom - 1 as (r, g, b, a), row by row."""
    data = image.data[top * image.width * 4:bottom * image.width * 4]
    return list(zip(data[0::4], data[1::4], data[2::4], data[3::4]))


class Toner:
    """Each tone's copy of a game's sheets, made one row of cells at a time as it is drawn from."""

    def __init__(self, game: int, edits=None) -> None:
        self.game = game
        self.edits = list(edits) if edits is not None else [art.OWNER_EDITS / f"vv{game}"]
        self._copies: dict = {}         # (sheet, tone) -> [the copy, the rows of cells made]
        self._layers: dict = {}         # a marking file -> its picture, or None
        self._rule: dict = {}           # sheet -> the colour rule's skin over the whole sheet

    def sheet(self, sheets: pi.Sheets, name: str, tone: int, rect) -> pi.Image:
        """Tone `tone`'s copy of the sheet `name`, with the rows of cells under `rect` made."""
        image = sheets.image(name)
        spec = art.spec_named(self.game, name)
        if spec is None or not 1 <= tone <= tones.TONE_COUNT:
            return image
        key = (spec["name"].casefold(), tone)
        entry = self._copies.get(key)
        if entry is None:
            entry = self._copies[key] = [image.copy(), set()]
        ch = spec["cell"][1]
        top, bottom = max(0, rect[1]), min(image.height, rect[3])
        for band in range(top // ch, (max(top, bottom - 1)) // ch + 1):
            if band not in entry[1] and band * ch < image.height:
                self._make(image, entry[0], spec, tone, band)
                entry[1].add(band)
        return entry[0]

    def _layer(self, stem: str, leaf: str, image: pi.Image) -> pi.Image | None:
        path = art._edit(self.edits, stem, leaf)
        if path is None:
            return None
        if path not in self._layers:
            try:
                self._layers[path] = pi.decode_png(Path(path).read_bytes())
            except (OSError, pi.PictureError):
                self._layers[path] = None
        layer = self._layers[path]
        return layer if layer is not None and (layer.width, layer.height) == (image.width, image.height) else None

    def _make(self, image: pi.Image, copy: pi.Image, spec: dict, tone: int, band: int) -> None:
        """One row of cells of the copy, as vv_skin_tone_art.write_tone_sheets makes the whole sheet."""
        w, ch = image.width, spec["cell"][1]
        top, bottom = band * ch, min(image.height, (band + 1) * ch)
        own = _pixels(image, top, bottom)
        stem = Path(spec["name"]).stem
        soft = None
        layer = self._layer(stem, f"skin_{tone:02d}.png", image)
        if layer is not None:
            skin, soft = art.painted_skin(_pixels(layer, top, bottom), own)
        else:
            mask = self._layer(stem, "mask.png", image)
            if mask is not None:
                skin = art.painted_mask(_pixels(mask, top, bottom), own)
            else:
                key = spec["name"].casefold()
                if key not in self._rule:
                    self._rule[key] = art.mask_for(self.game, spec, (w, image.height,
                                                                    _pixels(image, 0, image.height)))
                first, last = top * w, bottom * w
                skin = {i - first for i in self._rule[key] if first <= i < last}
        made = art.recolour((w, bottom - top, own), skin, tones.TONE_TABLE[tone - 1], ch, soft,
                            lips=spec["kind"] == "heads")
        copy.data[top * w * 4:bottom * w * 4] = bytes(v for px in made for v in px)
