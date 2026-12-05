"""After an added island event replaces a natural one, the next natural event comes a full wait later -- never at once.

THE OWNER (2026-12-05), New Believers with Owner's Defaults (More Frequent Island Events at 4x): an added event, then
IMMEDIATELY the stock "Stretchy Vines" -- "Literally one after the other".

THE CAUSE (native/vvfp_story_upgrades/story_collection.inc, sc_tick's second write, before this fix).  A replacement
arms the island event as a purchase does, and the island timer's keeper (native/shared/island_timer_keep.h) keeps
the natural time it overwrote as a DISTANCE from the value written, and puts back "the timer as the trigger finds it
plus that distance" right after the delivery.  The second write set that distance to the wait alone (8-15 hours).
In A New Home .. The Tree of Life the arm writes now + 5 seconds, so the keeper put back the delivery + the wait.
New Believers' arm writes 0: the keeper put back 0 + the wait -- an absolute moment long past in any village whose
clock is past 8-15 hours -- so the game's own event was due at once and came right after the added one.  (The
second write also waited for the NEXT frame, while New Believers' trigger can deliver the due-at-once event before
it: then the keeper put back the very natural time that was replaced, a few seconds away; and its wait was never
divided by More Frequent Island Events' slider as the game's own waits are.)

EMULATED, every game (unicorn; tests/story_emulator.py):
  * the Story / Cheat Upgrades TEST build's own frame (VvfpStoryProbeCollectionTick): the decision, More Island
    Events' arm through each game's own arm (a stand-in "VVFP More Island Events.dll" and "VVFP Island
    Frequency.dll"), and the hand-over to the keeper -- recorded through the Origins companion's host table;
  * then exactly those writes replayed into the keeper's TEST build (tests/test_dlls/VVFP Island Event Timer.test.dll)
    in each game's own executable, and the game's own trigger run to deliver the event: the timer it leaves is the
    delivery plus the wait, the game's own draw divided by N; the next frame nothing is due.
The live game is NOT exercised here.
"""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import test_aspiring_adventurer as aa  # noqa: E402
import test_bought_events_keep_natural_timer as keep  # noqa: E402
import test_story_custom_island_event as sci  # noqa: E402

NEEDS = unittest.skipUnless(sci.HAVE_EMULATOR and sci.TEST_DLL.is_file() and keep.DLL.is_file() and aa.HAVE_STOCK,
                            "needs unicorn, pefile, the stock executables and the Story and keeper TEST builds")

CLOCK = keep.CLOCK                         # the same game clock in both processes
HOUR = 3600
TIMER = {1: 0xA300, 2: 0x2EAE0, 3: 0x12EF4, 4: 0x170E0, 5: 0x17D3C}
CLOCK_FN = {1: 0x402F70, 2: 0x403200, 3: 0x403330, 4: 0x403750, 5: 0x4036E0}
LOW_HOURS = {1: 12, 2: 10, 3: 8, 4: 8, 5: 8}   # the game's own wait: rand(K) + K whole hours
VV3_MANAGER, VV3_FLAG = 0x4B309C, 0x6E0050


def wait(game: int, roll: int, tenths: int) -> int:
    """The game's own wait after its own event, as More Frequent Island Events shortens it (x 10 / tenths)."""
    return (LOW_HOURS[game] + roll) * 36000 // tenths


class Frame:
    """One game's Story process: a healthy village, its natural island event 2 seconds away, More Island Events
    with one event that can happen, More Frequent Island Events at `tenths` (None: not installed), and an Origins
    host table whose arming calls are recorded (`on_its_way`: whether it answers "on its way" at all)."""

    def __init__(self, game: int, tenths: int | None, *, on_its_way: bool = True):
        self.game = game
        self.st = sci.Story(f"vv{game}")
        p = self.p = self.st.proc
        self.now = CLOCK
        for i in range(8):
            self.st.village.put(i, sex="m" if i < 4 else "f", years=25, name=f"V{i}")
        p.put32(sci._food_tech(self.st)[0], 1000)
        if game == 3:
            self.world = p.alloc(0x13000)
            p.put32(VV3_MANAGER, self.world)
            p.write(VV3_FLAG, b"\0")
        else:
            self.world = self.st.village.world
        if game == 4:
            p.write(0x728B04, bytes(12))
        if game == 5:
            p.put32(0x51D388, 0)              # no purchase on its way
            p.put32(0x51D5A4, 0xFFFFFFFF)     # no God Power armed
        p.stub(CLOCK_FN[game], lambda q: (self.now, 0))
        self.natural = CLOCK + 2
        p.put32(self.field, self.natural)
        self.armings: list[tuple[int, int]] = []
        self._host(on_its_way)
        self._modules(tenths)
        p.export("VvfpStoryProbeCollectionReset")
        p.export("VvfpStoryProbeCollectionManifest", 0, 1, 0)   # More Island Events' entry 0 arms

    @property
    def field(self) -> int:
        return self.world + TIMER[self.game]

    def _host(self, on_its_way: bool) -> None:
        p = self.p
        code = p.alloc(0x100)
        p.write(code, b"\xC3" * 0x60)
        p.stub(code, lambda q: (1, 0))                       # the save slot
        p.stub(code + 0x10, lambda q: (0, 4))                # the mask store
        p.stub(code + 0x20, lambda q: (1, 8))
        p.stub(code + 0x28, lambda q: (0, 4))                # The Secret City's bracket

        def arming(q):
            self.armings.append((q.arg(0), q.arg(1)))
            return 0, 8
        p.stub(code + 0x30, arming)
        # The keeper has the arm once an arm told it (or, The Secret City, once the purchase's own helper wrote the
        # timer through the keeper's site: its flag).
        p.stub(code + 0x40, lambda q: (1 if self.armings or (self.game == 3 and p.read(VV3_FLAG, 1) != b"\0")
                                       else 0, 0))
        table = p.alloc(0x40)
        p.write(table, struct.pack("<10I", 40 if on_its_way else 36, code, code + 0x10, code + 0x20,
                                   code + 0x28 if self.game == 3 else 0, 0, 0, 0, code + 0x30,
                                   code + 0x40 if on_its_way else 0))
        assert p.export("VvfpStoryAttachHost", self.game, table) == 1

    def _modules(self, tenths: int | None) -> None:
        p = self.p
        stubs = {n: p.alloc(16) for n in ("Installed", "Count", "Info", "FreqInstalled", "FreqDivisor")}
        p.stub(stubs["Installed"], lambda q: (self.game, 0))
        p.stub(stubs["Count"], lambda q: (1, 0))

        def info(q):
            q.write(q.arg(1), b"An Added Event\0")
            q.write(q.arg(2), b"About it.\0")
            q.write(q.arg(3), b"\0")
            return 1, 20
        p.stub(stubs["Info"], info)
        p.stub(stubs["FreqInstalled"], lambda q: (1, 0))
        p.stub(stubs["FreqDivisor"], lambda q: (tenths or 10, 0))
        more, freq = 0x0EA00000, 0x0EB00000
        prior_module, prior_proc = p.api_handlers.get("GetModuleHandleA"), p.api_handlers.get("GetProcAddress")

        def module(q):
            name = q.cstring(q.arg(0)) if q.arg(0) else ""
            if name == "VVFP More Island Events.dll":
                return more, 4
            if name == "VVFP Island Frequency.dll":
                return (freq if tenths is not None else 0), 4
            return prior_module(q) if prior_module else (0, 4)

        def proc(q):
            name = q.cstring(q.arg(1)) if q.arg(0) in (more, freq) else ""
            if q.arg(0) == more:
                return {"VvfpMoreIslandEventsInstalled": stubs["Installed"], "VvfpMoreIslandEventsPickCount":
                        stubs["Count"], "VvfpMoreIslandEventsPickInfo": stubs["Info"]}.get(name, 0), 8
            if q.arg(0) == freq:
                return {"VvfpIslandFrequencyInstalled": stubs["FreqInstalled"],
                        "VvfpIslandFrequencyDivisor": stubs["FreqDivisor"]}.get(name, 0), 8
            return prior_proc(q) if prior_proc else (0, 8)
        p.api_handlers["GetModuleHandleA"] = module
        p.api_handlers["GetProcAddress"] = proc

    def rolls(self, values: list[int]) -> None:
        at = self.p.alloc(4 * len(values))
        for k, v in enumerate(values):
            self.p.put32(at + 4 * k, v)
        self.p.export("VvfpStoryProbeSetRolls", at, len(values))

    def tick(self) -> None:
        self.p.export("VvfpStoryProbeCollectionTick", self.game)

    def pending(self) -> int:
        out = self.p.alloc(7 * 4)
        self.p.export("VvfpStoryProbeCollectionState", out)
        return self.p.u32(out + 24)

    def counter_va(self) -> int:
        if self.game == 1:
            return self.world + 0x9E40
        if self.game == 2:
            return self.world + 0x2E51C
        return sci.EVENT_COUNTER_GLOBAL[f"vv{self.game}"]


def replay(game: int, natural: int, armed: int, second: int | None) -> keep.Village:
    """The keeper's TEST build in the game's own executable: the natural time, the replacement's arm (The Secret
    City: the Origins purchase's own helper, as its arm calls it), then the hand-over's write (None: none)."""
    v = keep.Village(f"vv{game}")
    v.set_timer(natural)
    if game == 3:
        v.buy()
        assert v.timer() == armed
    else:
        v.story_arm(armed)
    if second is not None:
        v.proc.export("ItkProbeStoryArming", v.field, second)
    return v


def deliver(v: keep.Village, game: int) -> int:
    """The game's trigger delivers the armed event (due: now + 5, New Believers at once); its delivery moment."""
    v.now = CLOCK if game == 5 else CLOCK + 5
    assert v.tick(), "the armed event is delivered"
    return v.now


@NEEDS
class ReplacedEventsNeverComeBackToBack(unittest.TestCase):
    def run_frame(self, game: int, tenths: int | None, roll: int):
        f = Frame(game, tenths)
        f.rolls([0, roll] + [0] * 62)          # the 50% roll, then the wait's own (one event: no draw roll)
        f.tick()
        return f

    def test_new_believers_at_4x_the_owners_case(self):
        """The owner's case: New Believers, Owner's Defaults (4x).  Before the fix the keeper put back 0 + the wait
        (a moment long past): the stock event came on the very next frame."""
        game, tenths = 5, 40
        f = self.run_frame(game, tenths, 3)
        self.assertEqual(f.p.u32(f.field), 0, "the replacement is armed as a purchase: due at once")
        self.assertEqual(len(f.armings), 2, "the arm and the hand-over, in the same frame")
        self.assertEqual(f.pending(), 0, "nothing left for a later frame the trigger may never wait for")
        second = f.armings[1][1]
        gap = wait(game, 3, tenths)
        self.assertEqual((f.natural - second) & 0xFFFFFFFF, CLOCK + gap)
        v = replay(game, f.natural, 0, second)
        at = deliver(v, game)
        self.assertEqual(v.timer(), at + gap, "the next natural event: the delivery plus the game's 4x wait")
        v.now += 1
        self.assertFalse(v.tick(), "nothing due on the next frame")
        # The old hand-over (the 8-15 hour wait as the whole distance) reproduces the owner's report.
        old = replay(game, f.natural, 0, f.natural - (8 + 3) * HOUR)
        deliver(old, game)
        self.assertLess(old.timer(), old.now, "before the fix: the game's own event was due at once")
        old.now += 1
        self.assertTrue(old.tick(), "before the fix: the stock event came right after the added one")

    def test_every_game_every_frequency(self):
        for game in (1, 2, 3, 4, 5):
            for tenths in (None, 5, 10, 20, 40, 100):
                for roll in (0, 7):
                    if roll >= LOW_HOURS[game]:
                        continue
                    with self.subTest(game=game, tenths=tenths, roll=roll):
                        f = self.run_frame(game, tenths, roll)
                        self.assertEqual(f.pending(), 0)
                        armed = f.p.u32(f.field)
                        self.assertEqual(armed, 0 if game == 5 else CLOCK + 5)
                        second = f.armings[-1]
                        self.assertEqual(second[0], f.field)
                        gap = wait(game, roll, tenths or 10)
                        start = CLOCK if game == 5 else CLOCK + 5
                        self.assertEqual((f.natural - second[1]) & 0xFFFFFFFF, (start - armed) + gap)
                        v = replay(game, f.natural, armed, second[1])
                        at = deliver(v, game)
                        self.assertEqual(v.timer(), at + gap)
                        v.now += 1
                        self.assertFalse(v.tick())

    def test_a_catch_up_before_the_delivery(self):
        """The game catches up (a load, a Time Warp) between the arm and the delivery, or pauses: the next natural
        event still comes a full wait after the event the arm made due -- and the clock is never past it."""
        for game in (1, 2, 3, 4, 5):
            with self.subTest(game=game):
                f = self.run_frame(game, 40, 0)
                armed = f.p.u32(f.field)
                v = replay(game, f.natural, armed, f.armings[-1][1])
                gap = wait(game, 0, 40)
                v.set_timer(v.timer() + 900)               # paused 15 minutes: the game moves its timer
                v.now = max(v.timer(), CLOCK) + 600         # then a catch-up of 10 minutes
                self.assertTrue(v.tick())
                self.assertGreater(v.timer(), v.now)
                self.assertGreaterEqual(v.timer() - (CLOCK + 900), gap)
                v.now += 1
                self.assertFalse(v.tick())

    def test_a_host_that_tells_no_on_its_way(self):
        """An Origins companion that keeps the natural time but cannot say "on its way": the keeper puts back the
        replaced natural time at the delivery; the next frame sees the event counted and gives the next natural
        event a fresh wait from now."""
        for game in (1, 2, 4, 5):
            with self.subTest(game=game):
                f = Frame(game, 40, on_its_way=False)
                f.rolls([0] * 64)
                f.tick()
                self.assertEqual(f.pending(), game, "waiting for the keeper")
                f.p.put32(f.counter_va(), f.p.u32(f.counter_va()) + 1)   # delivered
                f.p.put32(f.field, f.natural)                           # the keeper put the old time back
                f.now = CLOCK + 6
                f.rolls([2] + [0] * 63)                                 # the wait's roll
                f.tick()
                self.assertEqual(f.pending(), 0)
                self.assertEqual(f.p.u32(f.field), CLOCK + 6 + wait(game, 2, 40))

    def test_no_replacement_leaves_the_timer_alone(self):
        """The roll fails: nothing armed, nothing handed over, the game's own event comes at its time."""
        f = Frame(5, 40)
        f.rolls([99] + [0] * 63)
        f.tick()
        self.assertEqual(f.armings, [])
        self.assertEqual(f.p.u32(f.field), f.natural)


if __name__ == "__main__":
    unittest.main()
