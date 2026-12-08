"""src/vv_skin_tone_art.py: on every tone a face's features stay clear, and no pale patch is left at the hairline.

The owner, 2026-12-07: "For porcelain + all tones make sure the facial features are apparent. The mouths and eyes
disappear", and "beware of light patches in the hairline".  The mouth line, lip corners, lash line, eye outline, nose
shadow and jaw shading are skin-shade pixels darker than the face's middle skin.  At SHADING strength a light tone lifted
them toward its own color and a dark tone squeezed them into the little room above L_FLOOR.  Now every tone keeps the
art's whole shading below the middle skin (SHADOW_SHADING) down to SHADOW_FLOOR; the middle and the lit side are made
as before.

The numbers always run; the pinned cells need the games' pictures in research/game-images (never committed).
"""
from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_skin_tone_art as art  # noqa: E402
import vv_skin_tones as tones  # noqa: E402

IMAGES = ROOT / "research" / "game-images"
TITLES = {1: "A New Home", 2: "The Lost Children", 3: "The Secret City", 4: "The Tree of Life", 5: "New Believers"}
FEATURE = 0.12          # a marked pixel this much darker than its row's middle skin is a drawn feature
KEPT = 0.97             # Porcelain keeps at least this share of each feature's darkness (8-bit rounding)
KEPT_EBONY = 0.45       # Ebony, with only SHADOW_FLOOR's room under it, at least this share (it kept about 0.3)
# (game, sheet, row): heads whose mouths and eye outlines faded, one or more per game
CELLS = [(1, "male_heads", 0), (1, "male_heads", 5), (2, "female_heads", 2), (3, "male_heads", 6),
         (4, "female_heads00", 12), (4, "female_heads00", 15), (5, "male_heads00", 0), (5, "BigHeads00", 0)]
# (game, sheet, row, frame): front views whose forehead runs up to the hair; no untoned skin-colored pixel may be left
# between the brows and the hair
HAIRLINE = [(1, "male_heads", 5, 5), (2, "male_heads", 9, 5), (3, "male_heads", 6, 5), (3, "female_heads", 9, 5),
            (4, "male_heads00", 14, 5), (4, "BigHeads00", 9, 1), (5, "female_heads00", 9, 5), (5, "BigHeads00", 22, 4)]
SKIN_NEAR = 0.06        # OKLab: this near the row's marked skin is skin-colored


def tone(name):
    return next(t for t in tones.TONE_TABLE if t[0] == name)


def oklab(rgb):
    lin = [art._LINEAR[v] for v in rgb]
    l_ = (0.4122214708 * lin[0] + 0.5363325363 * lin[1] + 0.0514459929 * lin[2]) ** (1 / 3)
    m_ = (0.2119034982 * lin[0] + 0.6806995451 * lin[1] + 0.1073969566 * lin[2]) ** (1 / 3)
    s_ = (0.0883024619 * lin[0] + 0.2817188376 * lin[1] + 0.6299787005 * lin[2]) ** (1 / 3)
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


class Numbers(unittest.TestCase):
    DOWN, UP = 0.25, 0.08       # a head row's skin: its 2nd percentile this far below the middle, its 98th above

    def drop(self, name, offset):
        t = tone(name)
        base = art.lightness(*art.shade(0.0, t, self.DOWN, self.UP))
        return base - art.lightness(*art.shade(offset, t, self.DOWN, self.UP))

    def test_every_tone_keeps_the_whole_shading_where_it_has_room(self):
        for t in tones.TONE_TABLE:
            for offset in (-0.05, -0.1, -0.2):
                if t[2] - self.DOWN < art.SHADOW_FLOOR:          # no room for the whole shading
                    continue
                with self.subTest(tone=t[0], offset=offset):
                    self.assertGreaterEqual(self.drop(t[0], offset), KEPT * -offset - 0.004)

    def test_ebony_and_dark_keep_more_than_before(self):
        for name, before in (("Ebony", 0.098), ("Dark", 0.182)):
            self.assertGreater(self.drop(name, -0.45), 1.5 * before if name == "Ebony" else 1.3 * before, name)

    def test_the_middle_is_the_tone_on_every_tone(self):
        for t in tones.TONE_TABLE:
            with self.subTest(tone=t[0]):
                self.assertLess(abs(art.lightness(*art.shade(0.0, t, self.DOWN, self.UP)) - t[2]), 0.01)


def _band(game, stem, row):
    """(own pixels, mask, cell width, cell height, sheet width) of one head row."""
    sheet = art.read_rgba(IMAGES / f"Virtual Villagers - {TITLES[game]}" / "Images" / f"{stem}.png")
    layer = art.read_rgba(art.OWNER_EDITS / f"vv{game}" / stem / "mask.png")
    w, _h, px = sheet
    cw, ch = art.spec_named(game, f"{stem}.png")["cell"]
    band = slice(row * ch * w, (row + 1) * ch * w)
    own = px[band]
    return own, art.painted_mask(layer[2][band], own), cw, ch, w


@unittest.skipUnless(IMAGES.is_dir(), "the games' pictures are not in research/game-images")
class PinnedCells(unittest.TestCase):
    def check(self, name, share):
        for game, stem, row in CELLS:
            with self.subTest(tone=name, game=game, sheet=stem, row=row):
                own, mask, _cw, ch, w = _band(game, stem, row)
                made = art.recolour((w, ch, own), mask, tone(name), ch)
                L = {i: art.lightness(*own[i][:3]) for i in mask}
                mid = sorted(L.values())[len(L) // 2]
                base = sorted(art.lightness(*made[i][:3]) for i in mask)[len(mask) // 2]
                features = [i for i in mask if L[i] <= mid - FEATURE]
                self.assertGreater(len(features), 10)
                # as dark as the art's by `share`, or as dark as the tone can go (SHADOW_FLOOR)
                need = {i: min(share * (mid - L[i]), base - art.SHADOW_FLOOR - 0.01) - 0.01 for i in features}
                weak = [i for i in features if base - art.lightness(*made[i][:3]) < need[i]]
                self.assertEqual(len(weak), 0, f"{len(weak)} of {len(features)} features fainter than allowed")

    def test_porcelain_features_are_as_dark_as_the_arts(self):
        self.check("Porcelain", KEPT)

    def test_ebony_features_stay_clear(self):
        self.check("Ebony", KEPT_EBONY)

    def test_no_pale_patch_at_the_hairline(self):
        for game, stem, row, frame in HAIRLINE:
            with self.subTest(game=game, sheet=stem, row=row, frame=frame):
                own, mask, cw, ch, w = _band(game, stem, row)
                cell = [y * w + x for y in range(ch) for x in range(frame * cw, frame * cw + cw)]
                skin = [i for i in cell if i in mask]
                lab = {i: oklab(own[i][:3]) for i in cell if own[i][3] > 0}
                med = [sorted(lab[i][k] for i in skin)[len(skin) // 2] for k in range(3)]
                top = min(i // w for i in skin)
                eyes = [i // w for i in cell if i in lab and lab[i][0] >= 0.9 and math.hypot(*lab[i][1:]) < 0.03
                        and i not in mask]
                eye_top = min(eyes) if eyes else top + ch // 4
                pale = [i for i in cell if i in lab and i not in mask and top <= i // w < eye_top - 1
                        and math.dist(lab[i], med) <= SKIN_NEAR
                        and any(j in mask for j in (i - 1, i + 1, i - w, i + w))]
                self.assertEqual(pale, [], "untoned skin between the brows and the hair")


if __name__ == "__main__":
    unittest.main()
