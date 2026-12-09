"""Skin tones: each held twin and triplet in their own tone, and born with it ("VVFP Skin Tones.dll").

The owner, 2026-12-08: "everyone gets whatever skin tone they're set to"; babies show exactly their set tone; the
Twins and triplets sliders pick, for each delivery, whether the second and third babies match the first, inherit
or are random.  VF1 #204 and VF2 #655 drew each held baby in its own tone; this is the same in all five games.

Proved here, per game, in the emulated game (tests/test_skin_tone_draws.py's harnesses): with the sliders at
Each random, the conception rolls the second and third babies' tones with the first, keeps them in the save's own
"Skin Tones Babies - Save <S>.dat" ('VSB1') and never in the game's save; each held baby is drawn from its own
tone's copy of carrying.png in the village and on Villager Details (A New Home and The Lost Children: the map
too); at the birth each newborn is given exactly the tone it was held with; a Default/Base Game baby keeps the
game's own art; and a village from before (no babies file) still loads and rolls the extra babies on first sight.
"""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from test_skin_tone_draws import (
    BABY,
    DRAWS,
    GAMES_OWN,
    OLD,
    VV3,
    Draws,
    Draws3,
    DrawsOld,
    have,
)

RANDOM = "0 0 100"
LITTER = {1: 0x35C, 2: 0x544, 3: 0xE90, 4: 0x1C50, 5: 0x1C50}
DETAILS_RETS = {1: (0x437587, 0x4375B3, 0x4375DE), 2: (0x4457EA, 0x445818, 0x445845)}
VSB1 = 0x31425356


def harness(game: int, twins: str | None = RANDOM):
    if game == 3:
        return Draws3(twins=twins)
    if game in (1, 2):
        return DrawsOld(game, twins=twins)
    return Draws(game, twins=twins)


def babies_file(t, game: int) -> dict:
    """The babies file on the emulated disk: {carrier identity: (first, second, third, outcome)}."""
    data = next((v for k, v in t.g.disk.files.items() if k.endswith("skin tones babies - save 1.dat")), None)
    if data is None:
        return {}
    magic, g, count = struct.unpack_from("<III", data)
    assert (magic, g, len(data)) == (VSB1, game, 12 + 8 * count), "the babies file's own shape"
    out = {}
    for i in range(count):
        ident, first, second, third, outcome = struct.unpack_from("<IBBBB", data, 12 + 8 * i)
        out[ident] = (first, second, third, outcome)
    return out


def held_tones(t, game: int, record: int) -> list[int]:
    return [t.p.export("VvfpSkinToneHeldBaby", game, record, k) for k in range(3)]


class _Twins:
    GAME = 0

    def setUp(self):
        if not have(self.GAME):
            self.skipTest("unicorn/pefile, the stock exe or the DLL is missing")

    def triplets(self, t, tone: int = 5, conceived: bool = True):
        """A carrier of triplets whose babies' tones are not all alike and none Default (the rolls are fixed by the
        emulated clock, so a few carriers are tried); (record, [the three tones])."""
        for i in range(3, 20):
            if self.GAME in (1, 2):
                record, _ = t.carrier(tone, i=i, conceived=conceived)
            else:
                record, _ = t.carrier(tone, i=i, conceived=conceived, litter=3)
            t.p.put32(record + LITTER[self.GAME], 3)
            tones = held_tones(t, self.GAME, record)
            if len(set(tones)) > 1 and 0 not in tones:
                return record, tones
        self.fail("no conception rolled triplets of different tones")

    def drawn_tones(self, t, sheets: list[int]) -> list[int]:
        """The tone each drawn sheet is a copy of (from the names the game's own constructor was given)."""
        names = {}
        order = [name for name, *_ in t.built]
        for sheet in sheets:
            if sheet == t.own_carrying:
                continue
            if sheet not in names:
                names[sheet] = order[len(names)]
        return [0 if s == t.own_carrying else int(names[s].split("_")[2]) for s in sheets]

    def village_and_details(self, t, record: int) -> tuple[list[int], list[int]]:
        g = self.GAME
        if g in (1, 2):
            o = OLD[g]
            order_at = 21
            t.p.put32(t.game_object + o["order"] + 4 * order_at, t.index_of(record))
            details = [t.cell(1, t.own_carrying, ret=r, edi=record) for r in DETAILS_RETS[g]]
            village = [t.cell(0, t.own_carrying, ret=o["baby_village"], edi=order_at) for _ in range(3)]
            return village, details
        village = [sheet for sheet, cell in t.carry(record) if cell == BABY]
        sites = VV3["detail_sites"] if g == 3 else DRAWS[g]["detail_sites"]
        details = [t.detail(site, record, t.own_carrying) for site in sites]
        return village, details

    def test_twins_and_triplets_are_held_and_born_each_in_their_own_tone(self):
        t = harness(self.GAME)
        self.assertEqual(t.p.export("VvfpSkinToneTwinsWeights"), 100 << 16, "the sliders were read")
        for tone in range(1, 11):
            t.carrying_picture(tone)
        record, tones = self.triplets(t)
        kept = babies_file(t, self.GAME)
        self.assertEqual(len(kept), 1, "one entry, written at the conception")
        entry = next(iter(kept.values()))
        self.assertEqual(list(entry[:3]), tones)
        self.assertEqual(entry[3], 3, "Each random")
        village, details = self.village_and_details(t, record)
        self.assertEqual(self.drawn_tones(t, village), tones, "the village: each baby its own tone, in order")
        expected = tones if self.GAME in (1, 2, 3) else tones * 2       # the big and the small figure
        self.assertEqual(self.drawn_tones(t, details), expected, "Villager Details: each baby its own tone")
        if self.GAME in (1, 2):
            o = OLD[self.GAME]
            map_ebp = t.game_object + o["order"] + 4 * 21 if o["map"][1] == "pointer" else 21
            got = t.cell(1, t.own_carrying, ret=o["baby_map"], ebp=map_ebp, edi=0x445)
            self.assertEqual(self.drawn_tones(t, [got]), tones[:1], "the map's one baby: the first")
        self.assertEqual(self.village_and_details(t, record)[0], village, "the same every time")
        # The births (Write Births and Conceptions Log tells each one): each newborn is the baby that was held.
        children = [t.g.villager(30 + n, f"Baby{n}", age=0) for n in range(3)]
        t.g.later()
        for n, child in enumerate(children):
            first = children[0] if n else 0
            got = t.p.export("VvfpSkinToneBorn", self.GAME, child, record, first, 1 if n == 2 else 0)
            with self.subTest(baby=n):
                self.assertEqual(got, tones[n])
                self.assertEqual(t.p.export("VvfpSkinToneOf", self.GAME, child) & 0xFF, tones[n])
        self.assertEqual(t.p.export("VvfpSkinTonePending", self.GAME, record), 0, "the promise is spent")
        self.assertEqual(babies_file(t, self.GAME), {}, "and its entry let go")

    def test_a_default_baby_keeps_the_games_own_art(self):
        """Each random may roll Default/Base Game for a second or third baby: that baby is drawn with the game's
        own carrying art, its brothers and sisters in their own tones, and it is born Default."""
        t = harness(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        found = None
        for i in range(3, 60):
            if self.GAME in (1, 2):
                record, _ = t.carrier(5, i=i)
            else:
                record, _ = t.carrier(5, i=i, litter=3)
            t.p.put32(record + LITTER[self.GAME], 3)
            tones = held_tones(t, self.GAME, record)
            if tones[0] != 0 and 0 in tones[1:]:
                found = record, tones
                break
        self.assertIsNotNone(found, "no conception rolled a Default second or third baby")
        record, tones = found
        k = tones.index(0)
        village, details = self.village_and_details(t, record)
        self.assertEqual(self.drawn_tones(t, village), tones)
        self.assertEqual(village[k], t.own_carrying, "the Default baby: the game's own carrying art")
        self.assertEqual(details[k], t.own_carrying)
        self.assertNotEqual(village[0], t.own_carrying, "the first baby: its own tone")
        children = [t.g.villager(70 + n, f"Baby{n}", age=0) for n in range(3)]
        t.g.later()
        for n, child in enumerate(children):
            t.p.export("VvfpSkinToneBorn", self.GAME, child, record, children[0] if n else 0, 1 if n == 2 else 0)
        self.assertEqual(t.p.export("VvfpSkinToneOf", self.GAME, children[k]) & 0xFF, GAMES_OWN, "born Default")

    def test_a_village_from_before_still_loads(self):
        """No babies file (a save from before this): everyone loads as before, and the held babies are rolled the
        first time they are seen -- the first as before, the others by the sliders -- and kept."""
        t = harness(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        self.assertEqual(babies_file(t, self.GAME), {})
        record, tones = self.triplets(t, conceived=False)
        self.assertEqual(t.p.export("VvfpSkinTonePending", self.GAME, record), tones[0])
        self.assertEqual(len(babies_file(t, self.GAME)), 1, "rolled on first sight and kept")
        self.assertEqual(held_tones(t, self.GAME, record), tones, "the same every time")
        self.assertEqual(t.p.export("VvfpSkinToneGet", self.GAME, record), 5, "the carrier's own tone is untouched")

    def test_the_sliders_at_same_tone_keep_triplets_alike(self):
        t = harness(self.GAME, twins=None)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        if self.GAME in (1, 2):
            record, held = t.carrier(4)
        else:
            record, held = t.carrier(4, litter=3)
        t.p.put32(record + LITTER[self.GAME], 3)
        tones = held_tones(t, self.GAME, record)
        first = 0 if held == GAMES_OWN else held
        self.assertEqual(tones, [first] * 3, "Same tone (100 0 0 unless changed): all three the first's")
        self.assertEqual(next(iter(babies_file(t, self.GAME).values()))[3], 1)


class ANewHome(_Twins, unittest.TestCase):
    GAME = 1


class TheLostChildren(_Twins, unittest.TestCase):
    GAME = 2


class TheSecretCity(_Twins, unittest.TestCase):
    GAME = 3


class TheTreeOfLife(_Twins, unittest.TestCase):
    GAME = 4


class NewBelievers(_Twins, unittest.TestCase):
    GAME = 5


if __name__ == "__main__":
    unittest.main()
