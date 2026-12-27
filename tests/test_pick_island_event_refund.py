"""A paid Pick Island Event that never comes is refunded; a Custom Island Event bought is logged.

The owner (2026-12-11): "sure go ahead and refund" -- as the Virtual Families patcher does.  A pick bought while the
Story / Cheat Upgrades cost Tech Points that is then known not to come gives back exactly what its purchase took, once,
at that moment (native/vvfp_story_upgrades/story_pick_log.inc pl_give_back), and its "Village changed" record says so:

* could not happen when it was due (the selector's own condition, More Island Events' draw);
* cancelled: not delivered within ten minutes;
* kept across a quit (story_queue.inc, version 4 keeps the price) and then not able to be put back.

A free pick gives back nothing and its record has no Refund line; a purchase refused before it is armed (not bought,
the Origins Island Event lock) never took anything.  The next time the picker opens, its box about the pick that did not
come says the points were given back.  Points given back are never counted as points gathered.

Everything is logged (the owner, 2026-12-06): a Custom Island Event bought writes "Custom Island Event: on its way" with
its title and the tech points, in the same style as Pick Island Event's record.
"""
from __future__ import annotations

import struct
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import story_island_events  # noqa: E402
from test_pick_island_event_logs import END, TECH, Village, logged, title_of  # noqa: E402
from test_story_custom_island_event import HAVE_EMULATOR, SCRATCH, emulated, have_stock  # noqa: E402

if HAVE_EMULATOR:
    from story_emulator import HEAP
    from test_story_cheat_upgrades import SELECTORS, TEN_MINUTES, _ObjectTable, _position, process

SOURCE = ROOT / "native" / "vvfp_story_upgrades"
GAMES = ("vv1", "vv2", "vv3", "vv4", "vv5")
PRICE = 30_000
REFUNDED_BOX = "The 30,000 tech points it cost have been given back."
WORLD = {"vv1": (0x48AEDC, 0xB000), "vv2": (0x4997BC, 0x31000)}


def refund_lines(title: str, before: int) -> str:
    return (f"  Refund: {title} could not happen; the 30,000 tech points were given back.\n"
            f"  Tech points: {before} -> {before + PRICE}\n")


def tech_at(proc, game: str) -> int:
    where, offset = TECH[game]
    if where == "world":
        world = proc.u32(WORLD[game][0])
        if world == 0:
            world = proc.alloc(WORLD[game][1])
            proc.put32(WORLD[game][0], world)
        return world + offset
    return offset


def set_tech(proc, game: str, value: int) -> None:
    proc.write(tech_at(proc, game), struct.pack("<i", value))


def get_tech(proc, game: str) -> int:
    return struct.unpack("<i", proc.read(tech_at(proc, game), 4))[0]


@emulated
class RefundWhenDue(unittest.TestCase):
    """The Secret City, The Tree of Life, New Believers: the selector decides when the picked event is due."""

    def _due(self, game, *, slot, paid, ok=None, tick=0, arm_tick=0, tech=1234):
        table, count, site, resume, _register = SELECTORS[game]
        proc = process(game)
        n = int(game[2:])
        proc.api_handlers["DialogBoxParamA"] = lambda q: (2, 20)   # a picker opened later: closed
        self.assertEqual(proc.export("VvfpStoryInstall", n), 1)
        _ObjectTable(proc, table, count, ok or {})
        proc.export("VvfpStoryProbeSetPick", n, _position(game, slot), arm_tick)
        proc.export("VvfpStoryProbePickPaid", paid)
        set_tech(proc, game, tech)
        proc.export("VvfpStoryProbeSetTick", tick)
        proc.set_reg("esi", 3)
        proc.set_reg("esp", HEAP + 0x3000000)
        proc.run(site, resume)
        # No island event on its way afterwards, so the picker opens again (and tells of the pick that did not come).
        Village._idle_island_timer(types.SimpleNamespace(p=proc, game=game))
        return proc, site, resume

    def test_could_not_happen_gives_back_what_it_cost_once(self):
        for game in SELECTORS:
            if not have_stock(game):
                continue
            slot = story_island_events.EVENTS[game][4]["slot"]
            with self.subTest(game=game):
                proc, site, resume = self._due(game, slot=slot, paid=PRICE, ok={slot: False})
                self.assertEqual(get_tech(proc, game), 1234 + PRICE, "the price is back")
                count, lines = logged(proc)
                needs = story_island_events.EVENTS[game][4]["requires"]
                title = title_of(game, 4)
                self.assertEqual(count, 1)
                self.assertEqual(lines, "  Pick Island Event: could not happen\n"
                                        f"  Event: {title}\n"
                                        f"  Reason: It was due, but it could not happen then. It needs {needs}. "
                                        "The island event the game chose happened instead.\n"
                                        + refund_lines(title, 1234) + END)
                self.assertEqual(proc.export("VvfpStoryProbePickPaid", -1), 0, "nothing left to give back")
                proc.set_reg("esp", HEAP + 0x3000000)
                proc.run(site, resume)
                self.assertEqual(get_tech(proc, game), 1234 + PRICE, "given back once")
                self.assertEqual(logged(proc)[0], 1)

    def test_the_picker_says_the_points_were_given_back(self):
        for game in SELECTORS:
            if not have_stock(game):
                continue
            slot = story_island_events.EVENTS[game][4]["slot"]
            with self.subTest(game=game):
                proc, _site, _resume = self._due(game, slot=slot, paid=PRICE, ok={slot: False})
                proc.export("VvfpStoryPickIslandEvent", int(game[2:]), 0)
                told = [m for m in proc.messages if "could not happen when it was due" in m]
                self.assertEqual(len(told), 1, proc.messages)
                self.assertTrue(told[0].endswith(" " + REFUNDED_BOX), told[0])
                self.assertNotIn("nothing was charged", " ".join(proc.messages).lower())

    def test_a_lapsed_pick_gives_back_what_it_cost(self):
        for game in SELECTORS:
            if not have_stock(game):
                continue
            slot = story_island_events.EVENTS[game][0]["slot"]
            with self.subTest(game=game):
                proc, _site, _resume = self._due(game, slot=slot, paid=PRICE, arm_tick=1000,
                                                 tick=1000 + TEN_MINUTES + 1)
                self.assertEqual(get_tech(proc, game), 1234 + PRICE)
                title = title_of(game, 0)
                self.assertEqual(logged(proc), (1, "  Pick Island Event: cancelled\n"
                                                   f"  Event: {title}\n"
                                                   "  Reason: It did not happen within ten minutes.\n"
                                                   + refund_lines(title, 1234) + END))
                proc.export("VvfpStoryPickIslandEvent", int(game[2:]), 0)
                told = [m for m in proc.messages if "did not happen within ten minutes" in m]
                self.assertEqual(len(told), 1, proc.messages)
                self.assertTrue(told[0].endswith(" " + REFUNDED_BOX), told[0])

    def test_a_free_pick_gives_back_nothing(self):
        for game in SELECTORS:
            if not have_stock(game):
                continue
            slot = story_island_events.EVENTS[game][4]["slot"]
            with self.subTest(game=game):
                proc, _site, _resume = self._due(game, slot=slot, paid=0, ok={slot: False})
                self.assertEqual(get_tech(proc, game), 1234, "nothing was taken, nothing is given")
                lines = logged(proc)[1]
                self.assertNotIn("Refund", lines)
                self.assertNotIn("Tech points", lines)
                proc.export("VvfpStoryPickIslandEvent", int(game[2:]), 0)
                self.assertNotIn("given back", " ".join(proc.messages))

    def test_a_delivered_pick_gives_back_nothing(self):
        for game in SELECTORS:
            if not have_stock(game):
                continue
            slot = story_island_events.EVENTS[game][-1]["slot"]
            with self.subTest(game=game):
                proc, _site, _resume = self._due(game, slot=slot, paid=PRICE)
                self.assertEqual(proc.export("VvfpStoryProbeArmedSlot"), 0xFFFFFFFF, "delivered")
                self.assertEqual(get_tech(proc, game), 1234)
                self.assertEqual(proc.export("VvfpStoryProbePickPaid", -1), 0)

    def test_points_given_back_are_not_points_gathered(self):
        """The Secret City counts every tech gain an event makes into its lifetime total (0x5824A4)."""
        if not have_stock("vv3"):
            self.skipTest("stock executable not present")
        slot = story_island_events.EVENTS["vv3"][4]["slot"]
        table, count, site, resume, _register = SELECTORS["vv3"]
        proc = process("vv3")
        proc.export("VvfpStoryInstall", 3)
        _ObjectTable(proc, table, count, {slot: False})
        proc.export("VvfpStoryProbeSetPick", 3, _position("vv3", slot), 0)
        proc.export("VvfpStoryProbePickPaid", PRICE)
        set_tech(proc, "vv3", 10)
        proc.put32(0x5824A4, 777)
        proc.export("VvfpStoryProbeSetTick", 0)
        proc.set_reg("esi", 3)
        proc.set_reg("esp", HEAP + 0x3000000)
        proc.run(site, resume)
        self.assertEqual(get_tech(proc, "vv3"), 10 + PRICE)
        self.assertEqual(proc.u32(0x5824A4), 777)


@emulated
class RefundWhenLapsedVV1VV2(unittest.TestCase):
    """A New Home and The Lost Children deliver by forcing the chooser's own roll: a pick there only lapses."""

    def test_a_lapsed_pick_gives_back_what_it_cost(self):
        for game, site, rand in (("vv1", 0x423818, 0x402F10), ("vv2", 0x42EF28, 0x4031A0)):
            if not have_stock(game):
                continue
            with self.subTest(game=game):
                proc = process(game)
                n = int(game[2:])
                proc.export("VvfpStoryInstall", n)
                proc.stub(rand, lambda p: (0, 0))
                proc.export("VvfpStoryProbeSetPick", n, 0, 1000)
                proc.export("VvfpStoryProbePickPaid", PRICE)
                set_tech(proc, game, 500)
                proc.export("VvfpStoryProbeSetTick", 1000 + TEN_MINUTES + 1)
                esp = HEAP + 0x3000000
                proc.put32(esp, 100)
                proc.set_reg("esp", esp)
                proc.run(site, site + 5)
                title = title_of(game, 0)
                self.assertEqual(get_tech(proc, game), 500 + PRICE)
                self.assertEqual(logged(proc), (1, "  Pick Island Event: cancelled\n"
                                                   f"  Event: {title}\n"
                                                   "  Reason: It did not happen within ten minutes.\n"
                                                   + refund_lines(title, 500) + END))
                proc.put32(esp, 100)
                proc.set_reg("esp", esp)
                proc.run(site, site + 5)
                self.assertEqual(get_tech(proc, game), 500 + PRICE, "once")
                self.assertEqual(logged(proc)[0], 1)


@emulated
class ThePurchaseKeepsItsPrice(unittest.TestCase):
    """A real purchase records what it took; a free one records nothing to give back."""

    def test_a_paid_purchase_records_its_price_and_a_free_one_none(self):
        for game in GAMES:
            if not have_stock(game):
                continue
            with self.subTest(game=game, cost="tech points"):
                v = Village(game)
                v.p.export("VvfpStoryProbeReviveCharges", v.n, 1)
                price = v.p.export("VvfpStoryEventPrice", v.n)
                v.set_tech(price + 10)
                self.assertEqual(v.buy(v.possible_position()), 1)
                self.assertEqual(v.p.export("VvfpStoryProbePickPaid", -1), price)
            with self.subTest(game=game, cost="free"):
                v = Village(game)
                self.assertEqual(v.p.export("VvfpStoryEventPrice", v.n), 0)
                self.assertEqual(v.buy(v.possible_position()), 1)
                self.assertEqual(v.p.export("VvfpStoryProbePickPaid", -1), 0)


@emulated
class AcrossAQuit(unittest.TestCase):
    """story_queue.inc keeps the price with the pick (version 4)."""

    def _queued(self, game):
        from test_story_queued_purchases import fresh, queue_file, tick
        story = fresh(game)
        self.assertGreaterEqual(story.proc.export("VvfpStoryProbeSetPick", story.n, 0, story.proc.tick), 0)
        story.proc.export("VvfpStoryProbePickPaid", PRICE)
        tick(story)
        file = queue_file(story)
        self.assertTrue(file)
        story.proc.export("VvfpStoryProbeQueueSaved")
        story.proc.export("VvfpStoryProbeQueueLayout", SCRATCH)
        layout = struct.unpack("<8i", story.proc.read(SCRATCH, 32))
        return file, layout

    def test_a_pick_put_back_keeps_its_price(self):
        from test_story_queued_purchases import LATE, fresh, session, tick
        for game in GAMES:
            if not have_stock(game):
                continue
            with self.subTest(game=game):
                file, layout = self._queued(game)
                self.assertEqual(struct.unpack_from("<i", file, layout[7])[0], PRICE)
                story = fresh(game)
                session(story, file, LATE)
                tick(story)
                self.assertEqual(story.proc.export("VvfpStoryProbePickPaid", -1), PRICE)

    def test_a_pick_that_can_not_be_put_back_gives_back_its_price(self):
        from test_story_queued_purchases import LATE, fresh, queue_file, session, tick
        for game in GAMES:
            if not have_stock(game):
                continue
            with self.subTest(game=game):
                file, layout = self._queued(game)
                gone = bytearray(file)
                struct.pack_into("<i", gone, layout[3] + 4, 9999)   # pick_index: an event this build does not have
                story = fresh(game)
                where, offset = TECH[game]
                at = story.village.world + offset if where == "world" else offset
                story.proc.write(at, struct.pack("<i", 700))
                session(story, bytes(gone), LATE)
                tick(story)
                self.assertEqual(struct.unpack("<i", story.proc.read(at, 4))[0], 700 + PRICE)
                self.assertEqual(logged(story.proc), (1, "  Pick Island Event: cancelled\n"
                                                         "  Reason: It could not be put back when the village was "
                                                         "loaded again.\n"
                                                         + refund_lines("The island event you picked", 700) + END))
                story.proc.export("VvfpStoryProbeQueueState", SCRATCH)
                self.assertEqual(struct.unpack("<i", story.proc.read(SCRATCH, 4))[0], -1, "nothing armed")
                tick(story)
                after = queue_file(story)
                self.assertFalse(after and struct.unpack_from("<I", after, layout[1])[0] & 1,
                                 "the file no longer holds the pick")
                tick(story)
                self.assertEqual(struct.unpack("<i", story.proc.read(at, 4))[0], 700 + PRICE, "once")
                self.assertEqual(logged(story.proc)[0], 1, "once")

    def test_a_version_3_file_is_still_read_with_no_price(self):
        from test_story_queued_purchases import LATE, fresh, session, tick
        for game in GAMES:
            if not have_stock(game):
                continue
            with self.subTest(game=game):
                file, layout = self._queued(game)
                v3_bytes = (layout[7] + 7) & ~7
                old = bytearray(file[:v3_bytes])
                struct.pack_into("<I", old, 4, 3)                    # version 3
                struct.pack_into("<I", old, 16 + 12, v3_bytes)        # layout[3]: that version's record
                story = fresh(game)
                session(story, bytes(old), LATE)
                tick(story)
                story.proc.export("VvfpStoryProbeQueueState", SCRATCH)
                self.assertGreaterEqual(struct.unpack("<i", story.proc.read(SCRATCH, 4))[0], 0, "put back")
                self.assertEqual(story.proc.export("VvfpStoryProbePickPaid", -1), 0, "no price kept")

    def test_the_queue_file_is_version_4(self):
        queue = (SOURCE / "story_queue.inc").read_text(encoding="utf-8")
        self.assertIn("#define SQ_VERSION 4u", queue)
        self.assertIn("f->pick_paid = pick_natural ? 0 : pick_paid;", queue)
        self.assertIn("(void)pl_not_restored(game);", queue)


@emulated
class CustomIslandEventPurchaseIsLogged(unittest.TestCase):
    def _buy(self, game, *, charged):
        from story_custom_fixtures import Event
        v = Village(game)
        v.p.api_handlers["DialogBoxParamA"] = lambda q: (1, 20)    # the editor's OK
        if charged:
            v.p.export("VvfpStoryProbeReviveCharges", v.n, 1)
        price = v.p.export("VvfpStoryEventPrice", v.n)
        v.set_tech(price + 500)
        packed = Event(game=v.n, title="A Quiet Day", text="Nothing much happens.").pack()
        buf = v.p.alloc(len(packed))
        v.p.write(buf, packed)
        v.p.export("VvfpStoryProbeCustomDraft", v.n, buf)
        return v, price, v.p.export("VvfpStoryCustomIslandEvent", v.n, 0)

    def test_a_bought_custom_island_event_is_one_record_with_its_price(self):
        for game in GAMES:
            if not have_stock(game):
                continue
            with self.subTest(game=game):
                v, price, done = self._buy(game, charged=True)
                self.assertEqual(done, 1)
                self.assertEqual(v.tech(), 500)
                self.assertEqual(logged(v.p), (1, "  Custom Island Event: on its way\n"
                                                  "  Event: A Quiet Day\n"
                                                  f"  Tech points: {price + 500} -> 500\n"
                                                  "  Changed by: Custom Island Event\n"))

    def test_a_free_custom_island_event_is_logged_without_tech_points(self):
        for game in GAMES:
            if not have_stock(game):
                continue
            with self.subTest(game=game):
                v, price, done = self._buy(game, charged=False)
                self.assertEqual((price, done), (0, 1))
                self.assertEqual(logged(v.p), (1, "  Custom Island Event: on its way\n"
                                                  "  Event: A Quiet Day\n"
                                                  "  Changed by: Custom Island Event\n"))

    def test_a_custom_island_event_not_bought_writes_no_purchase_record(self):
        for game in GAMES:
            if not have_stock(game):
                continue
            with self.subTest(game=game):
                v = Village(game)
                v.p.api_handlers["DialogBoxParamA"] = lambda q: (2, 20)    # the editor closed
                self.assertEqual(v.p.export("VvfpStoryCustomIslandEvent", v.n, 0), 0)
                self.assertEqual(logged(v.p)[0], 0)


class SourceTests(unittest.TestCase):
    def test_every_way_a_paid_pick_ends_without_its_event_gives_back(self):
        main = (SOURCE / "vvfp_story_upgrades.c").read_text(encoding="utf-8")
        more = (SOURCE / "story_more_events.inc").read_text(encoding="utf-8")
        log = (SOURCE / "story_pick_log.inc").read_text(encoding="utf-8")
        self.assertIn("last_failed_refund = pl_lapsed(pick_game, pick_event);", main)
        self.assertIn("last_failed_refund = pl_undelivered(game, event);", main)
        self.assertIn("last_failed_refund = pl_undelivered(game, &sm_event);", more)
        self.assertIn("pick_paid = story_charged_price;", main)
        body = log[log.index("static int pl_give_back("):]
        body = body[:body.index("\n}\n")]
        self.assertLess(body.index("pick_paid = 0;"), body.index("change_tech(CE_AMOUNT_ADD, paid)"),
                        "cleared before the points go back: never given back twice")
        self.assertIn("ce_refunding = 1;", body)

    def test_the_refund_box_is_asked_for_by_key(self):
        main = (SOURCE / "vvfp_story_upgrades.c").read_text(encoding="utf-8")
        self.assertIn('"vvfp.story/vvfp_story_upgrades.story_pick_island_event.refunded"', main)
        self.assertIn('"The %s tech points it cost have been given back."', main)


if __name__ == "__main__":
    unittest.main()
