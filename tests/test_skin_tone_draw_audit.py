"""Skin tones: the audit of every place each game draws a person ("VVFP Skin Tones.dll"; the owner, 2026-12-09: "make
sure these have skin tones on them: parents in details screen for children / babies / villagers in events").

The stock games are read for every way to a villager's head, body or carried baby, and each must be a site the DLL
already hooks (native/vvfp_skin_tones/vvfp_skin_tones.c): a new caller of a fetch or a figure, or a sheet read
anywhere else, fails here.  Then the figures the three areas name are drawn through the real DLL in the emulated
game: the villager in an island event's or a story dialog's picture, the Details parents, and the held baby (twins
and triplets) in those pictures -- in that person's set tone, and with the game's own art for Default/Base Game.

  * Parents in Details: The Lost Children and The Secret City draw them (their four hooked calls); A New Home's
    Show Parents ("VVFP VV1 Parentage.dll") asks the DLL itself; The Tree of Life and New Believers draw none.
  * Babies: a baby is only ever drawn as cell 3 of carrying.png on the one who holds it -- in the village, on the
    map (A New Home, The Lost Children), in the Details figures (one draw per baby: twins and triplets too).
  * Events: the island event dialog, the story dialogs and the adoption scene draw the villager through the same
    figure routines as Villager Details, so through the same hooked fetches and draws.
"""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from test_skin_tone_draws import (  # noqa: E402
    BABY, DRAWS, GAMES_OWN, HAVE_EMULATOR, OLD, PARENTS, VV3, have,
)

if HAVE_EMULATOR:
    import pefile

    from test_head_look import stock_exe
    from test_skin_tone_draws import Draws, Draws3, DrawsOld


class Image:
    """A stock game's mapped image and its code."""

    def __init__(self, game: int):
        pe = pefile.PE(data=stock_exe(game))
        self.image, self.base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
        text = [s for s in pe.sections if s.Name.rstrip(b"\0") == b".text"][0]
        self.lo = self.base + text.VirtualAddress
        self.hi = self.lo + text.Misc_VirtualSize
        self.text = self.image[text.VirtualAddress:text.VirtualAddress + text.Misc_VirtualSize]
        self.rdata = [(self.base + s.VirtualAddress, self.image[s.VirtualAddress:s.VirtualAddress + s.Misc_VirtualSize])
                      for s in pe.sections if s is not text]

    def u32(self, va: int) -> int:
        return struct.unpack_from("<I", self.image, va - self.base)[0]

    def calls(self, target: int, opcodes=(0xE8,)) -> set[int]:
        """Every `call rel32` (or `jmp rel32`) in the code that reaches `target`."""
        if not hasattr(self, "_branches"):
            self._branches = {}
            t = self.text
            for op in (0xE8, 0xE9):
                at = 0
                while (at := t.find(bytes([op]), at)) >= 0 and at + 5 <= len(t):
                    to = (self.lo + at + 5 + struct.unpack_from("<i", t, at + 1)[0]) & 0xFFFFFFFF
                    if self.lo <= to < self.hi:
                        self._branches.setdefault(to, []).append((op, self.lo + at))
                    at += 1
        return {va for op, va in self._branches.get(target, ()) if op in opcodes}

    def refs(self, value: int) -> set[int]:
        """Where the code holds `value` as four bytes (a displacement or an address)."""
        out, needle, at = set(), struct.pack("<I", value), 0
        while (at := self.text.find(needle, at)) >= 0:
            out.add(self.lo + at)
            at += 1
        return out

    def class_of(self, function: int) -> set[str]:
        """The classes (MSVC RTTI names) whose virtual tables hold `function`."""
        names = set()
        for va, data in self.rdata:
            needle, at = struct.pack("<I", function), 0
            while (at := data.find(needle, at)) >= 0:
                slot = va + at
                at += 4
                start = slot
                while self.lo <= self.u32(start - 4) < self.hi:
                    start -= 4
                try:
                    descriptor = self.u32(self.u32(start - 4) + 12)
                    name = self.image[descriptor + 8 - self.base:descriptor + 8 - self.base + 80].split(b"\0")[0]
                    if name.startswith(b".?AV"):
                        names.add(name.decode("latin1"))
                except (struct.error, IndexError):
                    pass
        return names


def inside(va: int, ranges) -> bool:
    return any(lo <= va < hi for lo, hi in ranges)


# ---- The Tree of Life and New Believers --------------------------------------------------------------------------

# The three figure routines (record in ECX, kept in ESI) and who draws with them: (routine, its callers, the class of
# each caller's draw, 0 when the call is from a plain function).
LATER = {
    4: dict(village=(0x467DA0, {0x44C55D: None}),
            big=(0x45F550, {0x41968D: "theFernsaceDialog", 0x43B6F6: "CAdoptionScene", 0x460C01: None}),
            small=(0x45F7C0, {0x416EF5: "CIslandEventDialog", 0x43B7E6: "CAdoptionScene"}),
            starts={0x419630: "theFernsaceDialog", 0x43B6A0: "CAdoptionScene", 0x416EC0: "CIslandEventDialog"},
            carrying_global=0x50E58C, mask=(), table_code=(0x44E000, 0x44EA90)),
    5: dict(village=(0x4720E0, {0x44F284: None}),
            big=(0x466C40, {0x419DDF: "theFernsaceDialog", 0x43E0C2: "CAdoptionScene", 0x468992: None}),
            small=(0x466EF0, {0x417692: "CIslandEventDialog", 0x43E1C9: "CAdoptionScene"}),
            starts={0x419D80: "theFernsaceDialog", 0x43E030: "CAdoptionScene", 0x417660: "CIslandEventDialog"},
            carrying_global=0x55416C, mask=(0x472945,),      # vv5_heathenheads.png: never toned
            table_code=(0x451300, 0x451E40)),
}


class _Later:
    GAME = 0

    def setUp(self):
        self.img = Image(self.GAME)
        self.d, self.l = DRAWS[self.GAME], LATER[self.GAME]

    def test_every_head_and_body_fetch_is_a_hooked_site(self):
        img, d = self.img, self.d
        hooked = set(d["head_sites"]) | set(d["grave_sites"][:1]) | set(self.l["mask"])
        self.assertEqual(img.calls(d["head"]), hooked)
        self.assertEqual(img.calls(d["body"]), set(d["body_sites"]) | set(d["grave_sites"][1:]))
        # The animation table the fetchers look the sheets up in is read nowhere else (its own loaders fill it).
        for at in img.refs(0x7258) | img.refs(0x1F05C):
            self.assertTrue(inside(at, [self.l["table_code"]]), hex(at))

    def test_the_figures_keep_the_record_in_esi_and_hold_the_sites(self):
        img, d, l = self.img, self.d, self.l
        for kind, n in (("village", 0), ("big", 1), ("small", 2)):
            routine, callers = l[kind]
            with self.subTest(figure=kind):
                start = img.text[routine - img.lo:routine - img.lo + 0x30]
                # the figures: mov esi, ecx (the record is `this`); the village: lea esi, [eax + ebp + disp8], the
                # record of the villager numbered by its argument
                self.assertIn(b"\x8d\x74\x28" if kind == "village" else b"\x8b\xf1", start, "ESI: the record")
                self.assertTrue(routine < d["head_sites"][n] < routine + 0x600)
                self.assertTrue(routine < d["body_sites"][n] < routine + 0x600)
                self.assertEqual(img.calls(routine), set(callers), "every place this figure is drawn")

    def test_the_island_event_and_story_dialogs_draw_through_the_figures(self):
        img, l = self.img, self.l
        for start, name in l["starts"].items():
            with self.subTest(cls=name):
                self.assertIn(f".?AV{name}@@", img.class_of(start))

    def test_every_baby_cell_in_a_figure_is_a_hooked_site(self):
        img, d = self.img, self.d
        babies = {va for va in img.calls(d["detail"])
                  if struct.pack("<I", self.l["carrying_global"]) in img.text[va - img.lo - 0x30:va - img.lo]}
        self.assertEqual(babies, set(d["detail_sites"]), "the baby, its twin and triplet in both Details figures")
        for va in img.refs(self.l["carrying_global"]):
            self.assertTrue(inside(va, [(min(d["detail_sites"]) - 0x40, max(d["detail_sites"]))]), hex(va))

    # ---- drawn through the DLL -----------------------------------------------------------------------------------

    def test_an_island_events_villager_is_drawn_in_their_tone(self):
        """CIslandEventDialog's picture: the small figure's head and body fetches with the villager in ESI."""
        t = Draws(self.GAME)
        toned, default = t.villager(6, 3), t.villager(GAMES_OWN, 4)
        for k in range(8):
            t.picture(6, k)
        head, body = self.d["head_sites"][2], self.d["body_sites"][2]
        for site, k in ((head, 0), (head, 6), (body, 1), (body, 4)):
            with self.subTest(site=hex(site), sheet=k):
                self.assertNotIn(t.draw(site, toned, t.own[k]), t.own)
                self.assertEqual(t.built[-1][0].split("_")[2], "06")
                self.assertEqual(t.draw(site, default, t.own[k]), t.own[k], "Default/Base Game: the game's own")

    def test_the_held_babies_in_an_event_picture(self):
        """The small figure (an island event's picture) and the big one: each of the three babies is the held baby's
        tone; a Default/Base Game baby keeps the game's own art."""
        t = Draws(self.GAME)
        for tone in range(1, 11):
            t.carrying_picture(tone)
        seen_default = seen_toned = False
        for i in range(3, 15):
            carrier, _ = t.carrier(GAMES_OWN if i % 2 else 7, i=i, conceived=bool(i % 3), litter=3)
            got = [t.detail(site, carrier, t.own_carrying) for site in self.d["detail_sites"]]
            held = t.p.export("VvfpSkinToneHeld", self.GAME, carrier)
            with self.subTest(carrier=i, held=held):
                if held == 0:
                    self.assertEqual(got, [t.own_carrying] * 6, "a Default/Base Game baby")
                    seen_default = True
                else:
                    self.assertEqual(len(set(got)), 1)
                    self.assertNotEqual(got[0], t.own_carrying)
                    self.assertIn((f"vvfp_skin_{held:02d}_carrying.png", 13, self.d["carry_rows"]), t.built)
                    seen_toned = True
        self.assertTrue(seen_default and seen_toned)


@unittest.skipUnless(have(4), "unicorn/pefile, the stock VV4 or the DLL is missing")
class TheTreeOfLife(_Later, unittest.TestCase):
    GAME = 4


@unittest.skipUnless(have(5), "unicorn/pefile, the stock VV5 or the DLL is missing")
class NewBelievers(_Later, unittest.TestCase):
    GAME = 5


# ---- The Secret City ---------------------------------------------------------------------------------------------

VV3_PORTRAIT = (0x4568E0, 0x456CA0)         # the Villager Details portrait, its babies and the parents
VV3_FIGURE = (0x456CA0, 0x456E89)           # a villager's figure in a dialog: the island event's, the story's
VV3_VILLAGE = (0x4605F0, 0x460C90)          # the village's draw of a villager
VV3_LOADER = (0x45C730, 0x45C840)
VV3_CARRY = (0x45F7E0, 0x45F88A)            # the carried-item draw


@unittest.skipUnless(have(3), "unicorn/pefile, the stock VV3 or the DLL is missing")
class TheSecretCity(unittest.TestCase):
    def setUp(self):
        self.img = Image(3)

    def test_every_villager_sheet_is_read_by_a_hooked_draw(self):
        img = self.img
        manager = VV3["manager"]
        for k, at in enumerate(VV3["slot_at"]):
            with self.subTest(sheet=k):
                for va in img.refs(manager + 0x127C20 + at):
                    self.assertTrue(inside(va, [VV3_PORTRAIT, VV3_FIGURE]), hex(va))
                for va in img.refs(0x127C20 + at):
                    self.assertTrue(inside(va, [VV3_VILLAGE, VV3_LOADER]), hex(va))
        for va in img.refs(manager + 0x127C44):
            self.assertTrue(inside(va, [(min(VV3["detail_sites"]) - 0x30, max(VV3["detail_sites"]))]), hex(va))
        for va in img.refs(0x127C44):
            self.assertTrue(inside(va, [VV3_CARRY, VV3_LOADER]), hex(va))

    def test_every_draw_of_those_sheets_is_hooked(self):
        img = self.img
        thunk = img.calls(VV3["thunk"])
        self.assertTrue(all(inside(va, [VV3_PORTRAIT, VV3_FIGURE, (VV3["village"], VV3["village"] + 0x80)])
                            for va in thunk))
        self.assertEqual(len([va for va in thunk if inside(va, [VV3_FIGURE])]), 8, "the figure's eight draws")
        self.assertTrue(all(inside(va, [VV3_VILLAGE]) for va in img.calls(VV3["village"])))
        self.assertEqual({va for va in img.calls(VV3["detail_draw"]) if inside(va, [VV3_PORTRAIT])},
                         set(VV3["detail_sites"]))
        self.assertEqual({va for va in img.calls(PARENTS[3]["thunk"]) if inside(va, [VV3_PORTRAIT])},
                         set(PARENTS[3]["sites"]))
        # The figure keeps its villager in ESI, and two dialogs' draws call it.
        self.assertEqual(img.text[VV3_FIGURE[0] - img.lo:VV3_FIGURE[0] - img.lo + 4], b"\x53\x56\x8b\xf1")
        self.assertEqual(img.calls(VV3_FIGURE[0]), {0x41853A, 0x41BED3})

    def test_an_island_events_villager_is_drawn_in_their_tone(self):
        t = Draws3()
        toned, default = t.villager(2, 3), t.villager(GAMES_OWN, 4)
        for k in range(8):
            t.picture(2, k)
        for k in range(8):
            with self.subTest(sheet=k):
                self.assertNotIn(t.thunk(toned, t.own[k]), t.own)
                self.assertEqual(t.thunk(default, t.own[k]), t.own[k])

    def test_the_details_babies_twins_and_triplets(self):
        t = Draws3()
        for tone in range(1, 11):
            t.carrying_picture(tone)
        seen = set()
        for i in range(3, 15):
            carrier, _ = t.carrier(GAMES_OWN if i % 2 else 5, i=i, conceived=bool(i % 3), litter=3)
            got = [t.detail(site, carrier, t.own_carrying) for site in VV3["detail_sites"]]
            held = t.p.export("VvfpSkinToneHeld", 3, carrier)
            with self.subTest(carrier=i, held=held):
                self.assertEqual(len(set(got)), 1)
                self.assertEqual(got[0] == t.own_carrying, held == 0)
                seen.add(held == 0)
        self.assertEqual(seen, {True, False})


# ---- A New Home and The Lost Children ----------------------------------------------------------------------------

# The three draw routines the DLL knows (vvfp_skin_tones.c VV1_OLD / VV2_OLD), the sheet loader and the destructor;
# each game's dialog figure (an island event's or a story dialog's villager) and the place it is drawn from.
OLD_AUDIT = {
    1: dict(routines=((0x437340, 0x437790), (0x437790, 0x4388E0), (0x4388E0, 0x4392D0)),
            loader=(0x43C000, 0x43C290), destructor=(0x437170, 0x437210),
            dialog=0x4375F0, dialog_draw=0x43768D, dialog_callers={0x4188A6, 0x42AA96}, fixed=()),
    2: dict(routines=((0x445540, 0x445B50), (0x445B50, 0x4478E0), (0x4478E0, 0x4490C0)),
            loader=(0x44C1D0, 0x44C500), destructor=(0x445370, 0x445410),
            dialog=0x445950, dialog_draw=0x4459ED, dialog_callers={0x41F4F6, 0x42294B, 0x437566},
            # the figure drawn at a fixed spot while a story timer runs: no record, no villager (0x408A40's draw)
            fixed=(0x445BB4, 0x445BEC)),
}


class _OldAudit:
    GAME = 0

    def setUp(self):
        self.img, self.o, self.a = Image(self.GAME), OLD[self.GAME], OLD_AUDIT[self.GAME]

    def test_every_engine_draw_is_from_the_three_routines(self):
        img, o, a = self.img, self.o, self.a
        for thunk in o["thunks"] + o["cell_thunks"]:
            with self.subTest(thunk=hex(thunk)):
                callers = img.calls(thunk)
                inner = {va for va in callers if inside(va, a["routines"])}
                self.assertTrue(inner)
                if thunk in o["thunks"]:
                    self.assertEqual(callers, inner, "villager sheets are drawn only there")
        for engine, thunk in zip(o["engines"] + o["cells"], o["thunks"] + o["cell_thunks"]):
            self.assertEqual(img.calls(engine, (0xE8, 0xE9)), {thunk + 2}, "reached only through its thunk")

    def slot_reads(self, slot: int) -> set[int]:
        """The `mov`/`lea` instructions (8B, 89, 8D with a 32-bit displacement) that read or store `slot`."""
        img = self.img
        return {va - 2 for va in img.refs(slot)
                if img.text[va - img.lo - 2] in (0x8B, 0x89, 0x8D) and img.text[va - img.lo - 1] & 0xC0 == 0x80}

    def test_every_villager_sheet_and_carrying_is_read_there(self):
        o, a = self.o, self.a
        for slot in [s[0] for s in o["sheets"]] + [o["carry_slot"]]:
            with self.subTest(slot=hex(slot)):
                reads = self.slot_reads(slot)
                self.assertTrue(reads)
                for va in reads:
                    self.assertTrue(inside(va, a["routines"] + (a["loader"], a["destructor"])), hex(va))

    def test_the_only_other_draws_of_villager_sheets(self):
        """Within the routines, every engine draw handed a villager sheet is one the DLL hooks, but for The Lost
        Children's Details parents (their four hooked calls) and its fixed story figure (nobody's record).  The other
        engine draws there (the shadow, the selection ring, the dialog's frame) are handed no villager sheet."""
        img, a, o = self.img, self.a, self.o
        hooked = set(o["thunks"]) | set(o["cell_thunks"])
        reads = set().union(*(self.slot_reads(slot) for slot, *_ in o["sheets"]))
        other = set()
        img.calls(0)
        for to, branches in img._branches.items():
            if to in hooked or not 0x409300 <= to < 0x409700:
                continue
            for op, va in branches:
                if op == 0xE8 and inside(va, a["routines"]) and any(0 < va - r < 0x30 for r in reads):
                    other.add(va)
        parents = PARENTS.get(self.GAME)
        self.assertEqual(other, set(a["fixed"]) | set(parents["sites"] if parents else ()))

    def test_the_dialog_figure_takes_its_villager_by_number(self):
        img, a = self.img, self.a
        start = img.text[a["dialog"] - img.lo:a["dialog"] - img.lo + 0x18]
        self.assertEqual(start[:4], b"\x8b\x44\x24\x04", "mov eax, [esp+4]: the villager's number")
        self.assertIn(b"\x8d\x3c\x30", start, "lea edi, [eax+esi]: EDI the record, all through it")
        self.assertEqual(img.calls(a["dialog"]), a["dialog_callers"])
        self.assertEqual(img.u32(a["dialog_draw"] + 1) + a["dialog_draw"] + 5 & 0xFFFFFFFF, self.o["thunks"][0])

    def test_an_island_events_villager_is_drawn_in_their_tone(self):
        t = DrawsOld(self.GAME)
        toned, default = t.villager(9, 3), t.villager(GAMES_OWN, 4)
        t.pictures(9)
        ret = self.a["dialog_draw"] + 5
        for k, sheet in enumerate(t.own):
            for engine in (0, 1):
                with self.subTest(sheet=self.o["sheets"][k][1], engine=engine):
                    self.assertNotIn(t.draw(engine, sheet, ret=ret, edi=toned), t.own)
                    self.assertEqual(t.draw(engine, sheet, ret=ret, edi=default), sheet)


@unittest.skipUnless(HAVE_EMULATOR and have(1) and (ROOT / "inputs").is_dir(), "the stock VV1 or the DLL is missing")
class ANewHome(_OldAudit, unittest.TestCase):
    GAME = 1


@unittest.skipUnless(HAVE_EMULATOR and have(2) and (ROOT / "inputs").is_dir(), "the stock VV2 or the DLL is missing")
class TheLostChildren(_OldAudit, unittest.TestCase):
    GAME = 2


if __name__ == "__main__":
    unittest.main()
