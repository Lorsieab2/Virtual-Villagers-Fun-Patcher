"""Pick Island Event in the logs (the owner, 2026-12-06: "everything is important and must be logged for everything in
all vv and vf games").

native/vvfp_story_upgrades/story_pick_log.inc: every Pick Island Event purchase, refusal, cancellation and undelivered
pick is one "Village changed" record in the Births and Conceptions log (native/shared/village_change_log.h, the
Parentage Export's village-wide record, held until the next save).  Everything here runs the test build of "VVFP Story
Upgrades.dll" beside each game's executable as the patcher renders it (tests/story_emulator.py), in all five games:

* bought: "Pick Island Event: on its way", the event, the tech points when charged;
* not bought: not enough tech points, one already queued, the event no longer possible after the confirmation --
  each with the reason the player was told, and nothing armed or charged;
* the player closing the picker or answering Cancel writes nothing;
* cancelled: a bought pick not delivered within ten minutes;
* could not happen: a bought pick due while its own condition does not hold (The Secret City, The Tree of Life, New
  Believers: the selector asks the event object; A New Home and The Lost Children deliver by forcing the chooser's
  own roll, so a picked event there is never refused once due);
* a delivered pick writes no record here (the Island Events log has the event itself).
"""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import story_island_events  # noqa: E402
from test_story_custom_island_event import GAMES, HAVE_EMULATOR, Story, emulated, have_stock  # noqa: E402

if HAVE_EMULATOR:
    from story_emulator import HEAP
    from test_story_cheat_upgrades import CLOCK, SELECTORS, TEN_MINUTES, _ObjectTable, _position, process

SOURCE = ROOT / "native" / "vvfp_story_upgrades"
OUT = (HEAP + 0x3E40000) if HAVE_EMULATOR else 0
TECH = {"vv1": ("world", 0xA2FC), "vv2": ("world", 0x2EADC), "vv3": ("static", 0x582644),
        "vv4": ("static", 0x4D6F88), "vv5": ("static", 0x51D5F8)}
TABLE_COUNT = {"vv3": 57, "vv4": 49, "vv5": 55}
END = "  Changed by: Pick Island Event\n"
QUEUED = "An island event is already queued and on its way."
QUEUED_VV5 = "An island event or a barrel of babies is already queued and on its way."


def logged(proc) -> tuple[int, str]:
    count = proc.export("VvfpStoryProbePickLogged", OUT, 2048)
    return count, proc.cstring(OUT)


def title_of(game: str, position: int) -> str:
    e = story_island_events.EVENTS[game][position]
    title = e["title"].rstrip(" ")
    return f"{title} ({e['variant']})" if e.get("variant") else title


class Village:
    """One game with the companion installed, a village of six adults, and the picker answered by the test."""

    def __init__(self, game: str):
        self.s = Story(game)
        self.game, self.n, self.p = game, self.s.n, self.s.proc
        for i in range(6):
            self.s.village.put(i, sex="m" if i % 2 else "f", years=20 + i, name=f"V{i}")
        self._idle_island_timer()
        if game in TABLE_COUNT:
            table = SELECTORS[game][0]
            self.objects = _ObjectTable(self.p, table, TABLE_COUNT[game], {})
        self.chosen_at = self.p.export("VvfpStoryProbeChooserChosenAt")
        self.dialog = None

        def picker(q):
            if self.dialog is None:
                return 2, 20                              # IDCANCEL: the picker closed
            q.put32(self.chosen_at, self.dialog)
            return 1, 20                                  # IDOK
        self.p.api_handlers["DialogBoxParamA"] = picker

    def _idle_island_timer(self):
        """No island event on its way: the game's island timer hours ahead (A New Home and The Lost Children: past
        their first island events too, which a pick never comes before)."""
        p, game = self.p, self.game
        world_global, size = {"vv1": (0x48AEDC, 0xB000), "vv2": (0x4997BC, 0x31000), "vv3": (0x4B309C, 0x13000),
                              "vv4": (0x4CB51C, 0x18000), "vv5": (0x4DACE0, 0x18000)}[game]
        world = p.u32(world_global)
        if world == 0:
            world = p.alloc(size)
            p.put32(world_global, world)
        if game == "vv1":
            p.put32(world + 0xA300, CLOCK + 36000)
            p.put32(world + 0x9E40, 2)
            p.stub(0x402F70, lambda q: (CLOCK, 0))
        elif game == "vv2":
            p.put32(world + 0x2EAE0, CLOCK + 36000)
            p.put32(world + 0x2E51C, 2)
            p.stub(0x403200, lambda q: (CLOCK, 0))
        elif game == "vv3":
            p.write(0x6E0050, b"\0")
            p.stub(0x403330, lambda q: (CLOCK, 0))
        elif game == "vv4":
            p.put32(world + 0x170E0, CLOCK + 36000)
            p.write(0x728B04, bytes(12))
            p.stub(0x403750, lambda q: (CLOCK, 0))
        else:
            p.put32(world + 0x17D3C, CLOCK + 36000)
            p.put32(0x51D388, 0)

    def _at(self, where, offset):
        return self.s.village.world + offset if where == "world" else offset

    def set_tech(self, value):
        self.p.put32(self._at(*TECH[self.game]), value)

    def tech(self):
        return struct.unpack("<i", self.p.read(self._at(*TECH[self.game]), 4))[0]

    def possible_position(self) -> int:
        for position in range(len(story_island_events.EVENTS[self.game])):
            if self.p.export("VvfpStoryProbePossible", self.n, position) == 1:
                return position
        raise AssertionError("no event possible in the test village")

    def buy(self, position):
        self.dialog = position
        return self.p.export("VvfpStoryPickIslandEvent", self.n, 0)


def _villages():
    for game in GAMES:
        if have_stock(game):
            yield game, Village(game)


@emulated
class PurchaseTests(unittest.TestCase):
    def test_a_bought_pick_is_one_village_changed_record(self):
        for game, v in _villages():
            with self.subTest(game=game):
                position = v.possible_position()
                before = logged(v.p)[0]
                self.assertEqual(v.buy(position), 1)
                count, lines = logged(v.p)
                self.assertEqual(count, before + 1)
                self.assertEqual(lines, "  Pick Island Event: on its way\n"
                                        f"  Event: {title_of(game, position)}\n" + END)
                self.assertNotEqual(v.p.export("VvfpStoryProbeArmedSlot"), 0xFFFFFFFF, "armed")

    def test_the_price_is_in_the_record_while_the_upgrades_cost_tech_points(self):
        for game, v in _villages():
            with self.subTest(game=game):
                v.p.export("VvfpStoryProbeReviveCharges", v.n, 1)
                price = v.p.export("VvfpStoryEventPrice", v.n)
                self.assertGreater(price, 0)
                v.set_tech(price + 1234)
                self.assertEqual(v.buy(v.possible_position()), 1)
                self.assertEqual(v.tech(), 1234)
                lines = logged(v.p)[1]
                self.assertTrue(lines.startswith("  Pick Island Event: on its way\n  Event: "), lines)
                self.assertTrue(lines.endswith(f"  Tech points: {price + 1234} -> 1234\n" + END), lines)

    def test_not_enough_tech_points_is_logged_not_bought(self):
        for game, v in _villages():
            with self.subTest(game=game):
                v.p.export("VvfpStoryProbeReviveCharges", v.n, 1)
                price = v.p.export("VvfpStoryEventPrice", v.n)
                v.set_tech(10)
                self.assertEqual(v.buy(v.possible_position()), 0)
                self.assertEqual(v.tech(), 10)
                self.assertEqual(v.p.export("VvfpStoryProbeArmedSlot"), 0xFFFFFFFF, "nothing armed")
                self.assertEqual(logged(v.p), (1, "  Pick Island Event: not bought\n"
                                                  f"  Reason: This costs {price // 1000},{price % 1000:03d} tech "
                                                  "points, and your village has 10.\n" + END))

    def test_one_already_queued_is_logged_not_bought(self):
        for game, v in _villages():
            with self.subTest(game=game):
                self.assertEqual(v.buy(v.possible_position()), 1)
                self.assertEqual(v.buy(v.possible_position()), 0)
                count, lines = logged(v.p)
                self.assertEqual(count, 2)
                self.assertEqual(lines, "  Pick Island Event: not bought\n"
                                        f"  Reason: {QUEUED_VV5 if game == 'vv5' else QUEUED}\n" + END)

    def test_closing_the_picker_or_cancel_writes_nothing(self):
        for game, v in _villages():
            with self.subTest(game=game):
                v.dialog = None
                self.assertEqual(v.p.export("VvfpStoryPickIslandEvent", v.n, 0), 0)
                v.p.message_answer = 2                    # IDCANCEL at the confirmation
                self.assertEqual(v.buy(v.possible_position()), 0)
                self.assertEqual(logged(v.p)[0], 0)
                self.assertEqual(v.p.export("VvfpStoryProbeArmedSlot"), 0xFFFFFFFF)

    def test_an_event_no_longer_possible_after_the_confirmation_is_logged_not_bought(self):
        """The Secret City, The Tree of Life, New Believers: the event object's own condition turns false while the
        confirmation is open (the village moved on)."""
        for game, v in _villages():
            if game not in TABLE_COUNT:
                continue
            with self.subTest(game=game):
                position = v.possible_position()
                slot = story_island_events.EVENTS[game][position]["slot"]
                boxes = []

                def box(q, wide):
                    boxes.append(1)
                    v.objects.answer[slot] = False        # the village moved on
                    return 1, 16
                v.p.api_handlers["MessageBoxW"] = lambda q: box(q, True)
                v.p.api_handlers["MessageBoxA"] = lambda q: box(q, False)
                self.assertEqual(v.buy(position), 0)
                count, lines = logged(v.p)
                self.assertEqual(count, 1)
                needs = story_island_events.EVENTS[game][position]["requires"]
                self.assertEqual(lines, "  Pick Island Event: not bought\n"
                                        f"  Event: {title_of(game, position)}\n"
                                        f"  Reason: It can not happen right now. It needs {needs}.\n" + END)


@emulated
class OriginsLockTests(unittest.TestCase):
    """The Origins companion's own Island Event lock refuses the click before the picker opens
    (native/shared/story_bridge.h vvfp_story_pick_clicked); it hands what its box said to VvfpStoryLogPickRefused."""

    def test_a_click_the_island_event_lock_refuses_is_logged_not_bought(self):
        for game, v in _villages():
            with self.subTest(game=game):
                text = v.p.alloc(256)
                v.p.write(text, b"An island event is already on its way.\r\nWait for it to arrive.\0")
                v.p.export("VvfpStoryLogPickRefused", v.n, text)
                self.assertEqual(logged(v.p), (1, "  Pick Island Event: not bought\n"
                                                  "  Reason: An island event is already on its way. Wait for it to "
                                                  "arrive.\n" + END))
                self.assertEqual(v.p.export("VvfpStoryProbeArmedSlot"), 0xFFFFFFFF, "nothing armed")

    def test_nothing_is_logged_for_a_game_the_companion_is_not_installed_in(self):
        if not have_stock("vv3"):
            self.skipTest("stock executable not present")
        proc = process("vv3")
        text = proc.alloc(64)
        proc.write(text, b"Not now.\0")
        proc.export("VvfpStoryLogPickRefused", 3, text)
        proc.export("VvfpStoryLogPickRefused", 9, text)
        self.assertEqual(logged(proc)[0], 0)


class ReasonWordingTests(unittest.TestCase):
    """The owner's coordinator (2026-12-10): reasons read plainly, with no parentheses inside parentheses."""

    @staticmethod
    def _depth(text):
        depth = deepest = 0
        for c in text:
            depth += c == "("
            deepest = max(deepest, depth)
            depth -= c == ")"
        return deepest

    def test_no_reason_nests_parentheses(self):
        for game, events in story_island_events.EVENTS.items():
            for e in events:
                needs = e["requires"]
                for reason in (f"It was due, but it could not happen then. It needs {needs}. "
                               "The island event the game chose happened instead.",
                               f"It can not happen right now. It needs {needs}."):
                    with self.subTest(game=game, title=e["title"]):
                        self.assertLessEqual(self._depth(reason), 1, reason)

    def test_the_source_formats_are_plain_sentences(self):
        text = (SOURCE / "story_pick_log.inc").read_text(encoding="utf-8")
        main = (SOURCE / "vvfp_story_upgrades.c").read_text(encoding="utf-8")
        self.assertIn('"  Reason: It was due, but it could not happen then. It needs %s. "', text)
        self.assertIn('"  Reason: It did not happen within ten minutes.\\n%s"', text)
        self.assertIn('"It can not happen right now. It needs %s."', main)
        self.assertIn('"It can not happen right now, even with the override: %s."', main)
        self.assertNotIn("when it was due (it needs", text)
        self.assertNotIn('"it can not happen right now (it needs', main)


@emulated
class AfterThePurchaseTests(unittest.TestCase):
    """What became of a bought pick: lapsed (cancelled), refused when due, or delivered."""

    def _at_site(self, game, *, slot, ok=None, tick=0, arm_tick=0):
        table, count, site, resume, register = SELECTORS[game]
        proc = process(game)
        n = int(game[2:])
        self.assertEqual(proc.export("VvfpStoryInstall", n), 1)
        _ObjectTable(proc, table, count, ok or {})
        proc.export("VvfpStoryProbeSetPick", n, _position(game, slot), arm_tick)
        proc.export("VvfpStoryProbeSetTick", tick)
        proc.set_reg("esi", 3)
        proc.set_reg("esp", HEAP + 0x3000000)
        proc.run(site, resume)
        return proc

    def test_a_pick_not_delivered_within_ten_minutes_is_logged_cancelled(self):
        for game in SELECTORS:
            if not have_stock(game):
                continue
            slot = story_island_events.EVENTS[game][0]["slot"]
            with self.subTest(game=game):
                proc = self._at_site(game, slot=slot, arm_tick=1000, tick=1000 + TEN_MINUTES + 1)
                self.assertEqual(logged(proc), (1, "  Pick Island Event: cancelled\n"
                                                   f"  Event: {title_of(game, 0)}\n"
                                                   "  Reason: It did not happen within ten minutes.\n" + END))

    def test_vv1_vv2_a_lapsed_pick_is_logged_cancelled(self):
        for game, site, rand in (("vv1", 0x423818, 0x402F10), ("vv2", 0x42EF28, 0x4031A0)):
            if not have_stock(game):
                continue
            with self.subTest(game=game):
                proc = process(game)
                n = int(game[2:])
                proc.export("VvfpStoryInstall", n)
                proc.stub(rand, lambda p: (0, 0))
                proc.export("VvfpStoryProbeSetPick", n, 0, 1000)
                proc.export("VvfpStoryProbeSetTick", 1000 + TEN_MINUTES + 1)
                esp = HEAP + 0x3000000
                proc.put32(esp, 100)
                proc.set_reg("esp", esp)
                proc.run(site, site + 5)
                self.assertEqual(logged(proc), (1, "  Pick Island Event: cancelled\n"
                                                   f"  Event: {title_of(game, 0)}\n"
                                                   "  Reason: It did not happen within ten minutes.\n" + END))
                proc.run(site, site + 5)
                self.assertEqual(logged(proc)[0], 1, "once")

    def test_a_pick_whose_condition_fails_when_due_is_logged_could_not_happen(self):
        for game in SELECTORS:
            if not have_stock(game):
                continue
            slot = story_island_events.EVENTS[game][4]["slot"]
            with self.subTest(game=game):
                proc = self._at_site(game, slot=slot, ok={slot: False})
                count, lines = logged(proc)
                self.assertEqual(count, 1)
                needs = story_island_events.EVENTS[game][4]["requires"]
                self.assertEqual(lines, "  Pick Island Event: could not happen\n"
                                        f"  Event: {title_of(game, 4)}\n"
                                        f"  Reason: It was due, but it could not happen then. It needs {needs}. "
                                        "The island event the game chose happened instead.\n" + END)

    def test_a_delivered_pick_writes_nothing_here(self):
        for game in SELECTORS:
            if not have_stock(game):
                continue
            slot = story_island_events.EVENTS[game][-1]["slot"]
            with self.subTest(game=game):
                proc = self._at_site(game, slot=slot)
                self.assertEqual(proc.export("VvfpStoryProbeArmedSlot"), 0xFFFFFFFF, "delivered")
                self.assertEqual(logged(proc)[0], 0)


class SourceTests(unittest.TestCase):
    """Every refusal the player is shown after choosing writes its record; the records go through the shared writer."""

    def _body(self, path, start):
        text = (SOURCE / path).read_text(encoding="utf-8")
        body = text[text.index(start):]
        return body[:body.index("\n}\n")]

    def test_every_purchase_refusal_is_logged(self):
        for path, start in (("vvfp_story_upgrades.c", "static int story_pick_island_event(int game, HWND owner) {"),
                            ("story_more_events.inc", "static int sm_buy("),
                            ("story_collection.inc", "static int sc_pick_buy("),
                            ("story_procedural.inc", "static int pc_pick_buy(")):
            with self.subTest(path=path):
                body = self._body(path, start)
                refusals = 0
                at = body.find("MB_OK | MB_ICONINFORMATION")
                while at >= 0:
                    segment = body[at:body.index("return ", at) + len("return 0;")]
                    # a refusal box ends the purchase with "return 0" (the success box returns 1; the box telling
                    # of an earlier pick that did not come is followed by the picker)
                    if segment.endswith("return 0;") and "chooser_run" not in segment:
                        refusals += 1
                        self.assertIn("pl_refused(", segment, segment)
                    at = body.find("MB_OK | MB_ICONINFORMATION", at + 1)
                self.assertGreater(refusals, 0)
                self.assertIn("pl_chosen", body)

    def test_the_records_use_the_shared_village_writer(self):
        text = (SOURCE / "story_pick_log.inc").read_text(encoding="utf-8")
        self.assertIn('#include "../shared/village_change_log.h"', text)
        self.assertIn("vv_change_log_village(game, VV_KIND_VILLAGE, lines)", text)
        self.assertNotIn("  Note: ", text.split("*/", 1)[1], "the exporter reads \"Note:\" as its own label")
        main = (SOURCE / "vvfp_story_upgrades.c").read_text(encoding="utf-8")
        self.assertLess(main.index('#include "story_pick_log.inc"'), main.index('#include "story_more_events.inc"'))
        lapse = self._body("vvfp_story_upgrades.c", "static int drop_lapsed_pick(void) {")
        self.assertIn("pl_lapsed(pick_game, pick_event)", lapse)
        refused = self._body("vvfp_story_upgrades.c", "static int choose_from_table(")
        self.assertIn("pl_undelivered(game, event)", refused)
        more = self._body("story_more_events.inc", "__declspec(dllexport) void __stdcall VvfpStoryMoreEventDone(")
        self.assertIn("pl_undelivered(game, &sm_event)", more)

    def test_the_origins_lock_refusal_reaches_the_log(self):
        bridge = (ROOT / "native" / "shared" / "story_bridge.h").read_text(encoding="utf-8")
        body = bridge[bridge.index("static int vvfp_story_pick_clicked("):]
        body = body[:body.index("\n}\n")]
        locked = body[body.index("if (blocked_reason != NULL) {"):]
        locked = locked[:locked.index("return 0;")]
        self.assertIn('GetProcAddress(module, "VvfpStoryLogPickRefused")', locked)
        self.assertIn("refused(game, blocked_reason);", locked)
        self.assertLess(locked.index("MessageBoxA("), locked.index("refused(game, blocked_reason);"))
        for name in ("vvfp_story_upgrades.def", "vvfp_story_upgrades_test.def"):
            self.assertIn("VvfpStoryLogPickRefused=_VvfpStoryLogPickRefused@8", (SOURCE / name).read_text())
        for path in ("vv1_origins_icons/vv1_origins_icons.c", "vv2_origins_icons/vv2_origins_icons.c",
                     "vv3_full_mastery_candidate/vv3_full_mastery_candidate.c", "vv4_origins_icons/vv4_origins_icons.c",
                     "vv5_task9_origins/vv5_task9_origins.c"):
            with self.subTest(path=path):
                self.assertIn("vvfp_story_pick_clicked(", (ROOT / "native" / path).read_text(encoding="utf-8"))

    def test_a_natural_pick_is_never_logged_as_the_players(self):
        for path, start in (("vvfp_story_upgrades.c", "static int drop_lapsed_pick(void) {"),
                            ("vvfp_story_upgrades.c", "static int choose_from_table("),
                            ("story_more_events.inc", "__declspec(dllexport) void __stdcall VvfpStoryMoreEventDone(")):
            body = self._body(path, start)
            self.assertIn("if (!pick_natural) {\n", body)


if __name__ == "__main__":
    unittest.main()
