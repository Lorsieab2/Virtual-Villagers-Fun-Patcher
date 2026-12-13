"""Popup When Believers Become Heathens (New Believers).

The owner (2026-11-08): "When my villagers turn into heathens due to faith decreases: the bottom bar should say "a
villager has left the tribe!" or whatever the message is" and "There should be a popup too: (NUMBER) villagers have
stopped believing in you because of: (REASONS)".

* The bottom bar: the stock to-a-Heathen routine 0x4669E0 already says the game's own string 0x48
  (eSayStoppedBelieving) on every conversion; checked on the stock executable and its string table.
* "VVFP Faith Notice.dll" (the shipped DLL) runs in the emulator beside New Believers' executable, stock and with
  Faith Loss is Doubled/Gains Halved: the life tick's call of the Faith drift 0x468040 (0x472D17) is run with the
  game's own drift code, the game routines it asks stubbed, and the conversions and their reasons are read back
  through the companion's exports -- and the drift's own random numbers and result are the same with it as without.
* "VVFP Story Upgrades.test.dll" composes and arms the popup (story_faith_notice.inc), in both wordings, and waits
  its turn.
"""
from __future__ import annotations

import importlib.util
import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_fun_patcher as patcher  # noqa: E402
from vv_fun_patcher_gui import default_fun_patch_selection  # noqa: E402

try:
    import pefile
    from story_emulator import Process
    HAVE_EMULATOR = True
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

_spec = importlib.util.spec_from_file_location("build_faith_notice_feature",
                                               ROOT / "scripts" / "build_faith_notice_feature.py")
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)

DLL = ROOT / "assets" / "faith_notice" / "VVFP Faith Notice.dll"
STOCK = ROOT / "inputs" / "vv5-stock-copy" / "Virtual Villagers - New Believers.exe"
FAITH_LOSS = "vv5_faith_loss_doubled_gains_halved"

LIFE_CALL, AFTER_CALL = 0x472D17, 0x472D1C
RAND, PROJECT_DONE, STATUE_STAGE, TECH, BELIEVERS, MANAGER_OF = (0x403660, 0x43AE80, 0x4271C0, 0x423600, 0x4713F0,
                                                                 0x425950)
TO_HEATHEN, TO_BELIEVER, FOOD = 0x4669E0, 0x4668B0, 0x51D34C
# The companion's reasons, in VvfpFaithNoticePending's out[1..5].
STARVATION, HUNGER, SICKNESS, BELIEVERS, OTHER = range(5)


def only(*reasons: int) -> tuple:
    """The five counts for one conversion each of `reasons`."""
    counts = [0] * 5
    for r in reasons:
        counts[r] += 1
    return tuple(counts)

_renders: dict = {}


def build():
    return next(b for b in patcher.load_builds() if b.id == "vv5")


def rendered(ids: tuple) -> bytes:
    if not STOCK.is_file():
        raise unittest.SkipTest("stock New Believers is not in inputs/")
    if ids not in _renders:
        _renders[ids] = STOCK.read_bytes() if not ids else bytes(
            patcher.render_patched_bytes(STOCK, build(), patcher.DEFAULT_PATCH_MODE, list(ids))[0])
    return _renders[ids]


class Village:
    """New Believers' executable (and the companion, when `dll`) with one villager record and the game routines
    the drift asks stubbed.  rand gives `rolls` in order, then 99."""

    def __init__(self, exe: bytes, *, dll: bool = True):
        self.proc = Process(exe, DLL if dll else None)
        p = self.proc
        if dll:
            p.export("VvfpStartup", 5, 0)
        self.record = p.alloc(0x3000)
        self.game = p.alloc(0x20000)
        p.write(self.game + 0x17E39, b"\x01")           # the island runs: the setter converts
        self.rolls: list[int] = []
        self.drawn: list[int] = []
        self.food = 1000
        self.believers = 20

        def rand(q):
            value = self.rolls.pop(0) if self.rolls else 99
            self.drawn.append((q.arg(0), value))
            return value % q.arg(0), 0

        def to_heathen(q):
            q.write(q.reg("ecx") + 0x1CEC, b"\x01")
            return 0, 0
        p.stub(RAND, rand)
        p.stub(PROJECT_DONE, lambda q: (0, 4))
        p.stub(STATUE_STAGE, lambda q: (0, 0))
        p.stub(TECH, lambda q: (0, 4))
        p.stub(BELIEVERS, lambda q: (self.believers, 0))
        p.stub(MANAGER_OF, lambda q: (self.game, 0))
        p.stub(TO_HEATHEN, to_heathen)
        p.stub(TO_BELIEVER, lambda q: (0, 0))

    def drift(self, *, faith: int, rolls=(), food=None, sick=0, believers=None, heathen=0) -> int:
        """One age unit's drift through the life tick's call: the record's Faith after it."""
        p = self.proc
        self.rolls = list(rolls)
        if food is not None:
            self.food = food
        if believers is not None:
            self.believers = believers
        p.put32(FOOD, self.food)
        p.put32(self.record + 0x1CF0, faith)
        p.write(self.record + 0x1C48, bytes([sick]))
        p.write(self.record + 0x1CEC, bytes([heathen]))
        p.call(LIFE_CALL, ecx=self.record, until=AFTER_CALL)
        return struct.unpack("<i", p.read(self.record + 0x1CF0, 4))[0]

    def heathen(self) -> bool:
        return self.proc.read(self.record + 0x1CEC, 1) != b"\0"

    def slot(self, slot: int) -> None:
        """The save slot the game's save manager says (native/shared/game_save_slot.h: [0x4DACE0] + 0x17D80)."""
        p = self.proc
        if not hasattr(self, "_manager"):
            self._manager = p.alloc(0x20000)
            p.put32(0x4DACE0, self._manager)
        p.put32(self._manager + 0x17D80, slot)

    def pending(self, tick: int):
        """(count, reasons) when the popup may come at `tick`, else None."""
        p = self.proc
        p.tick = tick
        out = p.alloc(32)
        if not p.export("VvfpFaithNoticePending", 5, out):
            return None
        values = struct.unpack("<6I", p.read(out, 24))
        return values[0], values[1:]


def skip_without_emulator(cls):
    return unittest.skipUnless(HAVE_EMULATOR, "unicorn/pefile not installed")(
        unittest.skipUnless(DLL.is_file(), "the companion is not built")(cls))


class Manifest(unittest.TestCase):
    def test_the_manifest_is_the_generators(self):
        path = ROOT / "data" / "vv5_heathen_conversion_notice_feature.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), gen.feature())

    def test_on_by_default_registered_and_documented(self):
        rows = {p.id: p for p in patcher.load_public_fun_patches()}
        self.assertIn(gen.NOTICE_ID, rows)
        self.assertTrue(default_fun_patch_selection(gen.NOTICE_ID))
        self.assertIn("VVFP Faith Notice.dll", patcher.STARTUP_LOADER_COMPANIONS_2)
        header = (ROOT / "native" / "shared" / "startup_companions_2.h").read_text(encoding="utf-8")
        self.assertIn('"VVFP Faith Notice.dll"', header)
        release = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        self.assertIn('"assets/faith_notice/VVFP Faith Notice.dll"', release)
        self.assertIn('"data/vv5_heathen_conversion_notice_feature.json"', release)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"- Patch ID: `{gen.NOTICE_ID}`", readme)
        howto = json.loads((ROOT / "data" / "how_to_use.json").read_text(encoding="utf-8"))
        self.assertIn(gen.NOTICE_ID, {i for entry in howto["patches"] for i in entry.get("ids", [])})

    def test_the_story_companion_asks_this_companions_exports(self):
        story = (ROOT / "native" / "vvfp_story_upgrades" / "story_faith_notice.inc").read_text(encoding="utf-8")
        exports = (ROOT / "native" / "vvfp_faith_notice" / "vvfp_faith_notice.def").read_text(encoding="utf-8")
        for name in ("VvfpFaithNoticePending", "VvfpFaithNoticeTaken"):
            self.assertIn(f'"{name}"', story)
            self.assertIn(name, exports)
        self.assertIn('GetModuleHandleA("VVFP Faith Notice.dll")', story)


@unittest.skipUnless(HAVE_EMULATOR, "unicorn/pefile not installed")
class BottomBar(unittest.TestCase):
    def test_the_stock_game_already_says_eSayStoppedBelieving_on_every_conversion(self):
        """0x4669E0 -- the setter 0x467F90's one way to a Heathen (0x467FDF) -- says string 0x48 through the say bar
        0x520F68 (0x44EF60) first thing; string 0x48 is eSayStoppedBelieving in the exe's own string table."""
        image = pefile.PE(data=rendered(()), fast_load=True).get_memory_mapped_image()
        at = lambda va, n: bytes(image[va - 0x400000:va - 0x400000 + n])  # noqa: E731
        self.assertEqual(at(0x4669E1, 16), bytes.fromhex("6AFF8BF16A48B9680F5200E86F85FEFF"),
                         "push -1; mov esi,ecx; push 0x48; mov ecx,0x520F68; call 0x44EF60")
        self.assertEqual(at(0x467FDF, 5), bytes.fromhex("E8FCE9FFFF"), "the setter calls 0x4669E0")
        entry = 0x4D3660
        self.assertEqual(struct.unpack("<I", at(entry, 4))[0], 0x48)
        name, text = struct.unpack("<2I", at(entry + 4, 8))
        self.assertEqual(at(name, 21), b"eSayStoppedBelieving\0")
        self.assertEqual(at(text, 41), b"A villager has stopped believing in you!\0")
        isola = (ROOT / "data" / "guardians_of_isola" / "new" / "Assets" / "sm.xml").read_text(encoding="utf-8")
        at_id = isola.index('<Text id="eSayStoppedBelieving">')
        self.assertIn("A villager has left the tribe!", isola[at_id:at_id + 120])


@skip_without_emulator
class FaithNoticeCompanion(unittest.TestCase):
    def test_installs_its_five_calls(self):
        v = Village(rendered(()))
        self.assertEqual(v.proc.export("VvfpFaithNoticeInstalled"), 1)
        for va, stock, _ in gen.SITES:
            got = v.proc.read(va, 5)
            self.assertEqual(got[0], 0xE8)
            target = (va + 5 + struct.unpack("<i", got[1:])[0]) & 0xFFFFFFFF
            self.assertTrue(v.proc.dll_base <= target < v.proc.dll_base + v.proc.dll_size, hex(va))
        for exe in (rendered((FAITH_LOSS,)), rendered(("vv5_new_heathens_get_heathen_faith",))):
            self.assertEqual(Village(exe).proc.export("VvfpFaithNoticeInstalled"), 1)

    def test_not_installed_in_another_game_or_on_unknown_bytes(self):
        proc = Process(rendered(()), DLL)
        proc.export("VvfpStartup", 4, 0)
        self.assertEqual(proc.export("VvfpFaithNoticeInstalled"), 0)
        proc = Process(rendered(()), DLL)
        proc.write(0x46805B - 2, b"\x90\x90")        # a threshold the companion cannot read
        before = proc.read(0x472D17, 5)
        proc.export("VvfpStartup", 5, 0)
        self.assertEqual(proc.export("VvfpFaithNoticeInstalled"), 0)
        self.assertEqual(proc.read(0x472D17, 5), before, "nothing written")

    def test_each_reason_is_the_roll_that_hit(self):
        stock = rendered(())
        cases = (
            ("food under 10", dict(food=5, rolls=[0]), STARVATION),
            ("food 10 to 250", dict(food=100, rolls=[0]), HUNGER),
            ("food under 10, its second roll", dict(food=5, rolls=[50, 0]), STARVATION),
            ("sickness", dict(sick=1, rolls=[0]), SICKNESS),
            ("too few believers", dict(believers=3, rolls=[0]), BELIEVERS),
            ("food and too few believers: the food first", dict(food=100, believers=3, rolls=[0, 0]), HUNGER),
            ("sickness, food missed", dict(food=100, sick=1, rolls=[50, 0]), SICKNESS),
        )
        for name, case, reasons in cases:
            with self.subTest(name):
                v = Village(stock)
                self.assertLessEqual(v.drift(faith=1, **case), 0)
                self.assertTrue(v.heathen())
                self.assertIsNone(v.pending(0), "it waits for the quiet")
                self.assertEqual(v.pending(gen_quiet()), (1, only(reasons)))

    def with_faith_loss_deciding(self, v: "Village", cause: int) -> list:
        """"VVFP Faith Loss.dll" stood in for: its VvfpFaithLossDecided says `cause` for the drift's record."""
        p = v.proc
        handle, export = 0x7A000000, p.alloc(16)
        p.write(export, b"\xC3")
        asked = []

        def decided(q):
            asked.append(q.arg(1))
            return (cause if q.arg(0) == 5 and q.arg(1) == v.record else 0), 8
        p.stub(export, decided)
        p.api_handlers["GetModuleHandleA"] = lambda q: (
            handle if q.cstring(q.arg(0)) == "VVFP Faith Loss.dll" else 0, 4)
        p.api_handlers["GetProcAddress"] = lambda q: (
            export if q.arg(0) == handle and q.cstring(q.arg(1)) == "VvfpFaithLossDecided" else 0, 8)
        return asked

    def test_the_reason_is_the_cause_faith_loss_decided(self):
        """A believer held at Faith 1 for sickness is turned by too few believers' once-a-crisis roll, though the
        sickness roll hit first: the popup must say too few believers (the owner's "5 converted from sickness").
        Faith Loss says which cause decided (VvfpFaithLossDecided); without it, the first loss roll that hit."""
        exe = rendered((FAITH_LOSS,))
        for cause, reason in ((8, BELIEVERS), (4, SICKNESS), (2, HUNGER), (1, STARVATION)):
            with self.subTest(cause=cause):
                v = Village(exe)
                asked = self.with_faith_loss_deciding(v, cause)
                v.drift(faith=1, food=1000, sick=1, believers=4, rolls=[0, 0, 0])   # sick and too few both hit
                self.assertTrue(v.heathen())
                self.assertEqual(asked, [v.record])
                self.assertEqual(v.pending(gen_quiet()), (1, only(reason)))
        v = Village(exe)
        self.with_faith_loss_deciding(v, 0)                 # Faith Loss decided nothing: the first roll that hit
        v.drift(faith=1, food=1000, sick=1, believers=4, rolls=[0, 0, 0])
        self.assertEqual(v.pending(gen_quiet()), (1, only(SICKNESS)))

    def test_who_left_is_kept_for_the_log(self):
        """The Island Events log's entry for the popup lists who left (the one-entry words: "  <name>: Heathen no ->
        yes", "  <name>: Faith <old> -> <new>"), asked by VVFP Story Upgrades.dll as it arms the popup; a branching
        event's conversion is counted but named in its own entry."""
        v = Village(rendered(()))
        p = v.proc
        out = p.alloc(0x1000)
        self.assertEqual(p.export("VvfpFaithNoticeLeftLines", 5, out, 0x1000), 0)
        p.write(v.record + 0x1B9C, b"Hope Powaka\0")
        after_hope = v.drift(faith=1, food=100, rolls=[0])
        p.write(v.record + 0x1B9C, b"Yapili Tawonga\0")
        after_yapili = v.drift(faith=1, sick=1, food=1000, rolls=[0])
        p.export("VvfpFaithNoticeCount", 5, 4)
        n = p.export("VvfpFaithNoticeLeftLines", 5, out, 0x1000)
        text = p.cstring(out)
        self.assertEqual(text, f"  Hope Powaka: Heathen no -> yes\n  Hope Powaka: Faith 1 -> {after_hope}\n"
                               f"  Yapili Tawonga: Heathen no -> yes\n  Yapili Tawonga: Faith 1 -> {after_yapili}\n")
        self.assertEqual(n, len(text))
        self.assertEqual(p.export("VvfpFaithNoticeLeftLines", 4, out, 0x1000), 0, "only New Believers")
        p.export("VvfpFaithNoticeTaken", 5)
        self.assertEqual(p.export("VvfpFaithNoticeLeftLines", 5, out, 0x1000), 0, "taken: the next batch's own")

    def test_island_event_conversions_are_never_counted(self):
        """Only the Faith drift's conversions bring the popup.  The Spa and The Cracked Mask call the setter with -10
        themselves (0x415D02, 0x416C51), the Custom Island Event's "Becomes a Heathen" calls 0x4669E0 itself
        (story_c5.inc c5_set_status): none of them inside the life tick's drift call, so none is counted -- nor is a
        Heathen the creator 0x46FD20 makes for an island event, a barrel or the Story / Cheat Upgrades (never a
        believer)."""
        v = Village(rendered(()))
        p = v.proc
        p.put32(v.record + 0x1CF0, 10)
        p.call(0x467F90, [0xFFFFFFF6, 1], ecx=v.record)     # The Spa / The Cracked Mask: SetFaith(-10, 1)
        self.assertTrue(v.heathen())
        p.write(v.record + 0x1CEC, b"\0")
        p.call(TO_HEATHEN, ecx=v.record)                    # the Custom Island Event's "Becomes a Heathen"
        self.assertTrue(v.heathen())
        self.assertIsNone(v.pending(100000))
        v.drift(faith=1, food=100, rolls=[0])               # the drift's own: counted
        self.assertEqual(v.pending(200000), (1, only(HUNGER)))
        island = (ROOT / "native" / "vvfp_story_upgrades" / "story_c5.inc").read_text(encoding="utf-8")
        self.assertIn("TC0(0x4669E0u, r);", island)
        self.assertIn("TC9(0x46FD20u, C5_MANAGER", island)

    def test_a_batch_belongs_to_its_village(self):
        """Codex (#732): the counts of one village never show in another's popup.  Loading another slot before the
        popup -- in the quiet wait, or while another event holds it -- drops the batch; a conversion in the new
        village starts its own; Start Over or a deleted tribe (VvfpFaithNoticeVillageReset, from VVFP Story
        Upgrades.dll's VvfpStoryVillageReset) drops it too."""
        v = Village(rendered(()))
        quiet = gen_quiet()
        v.slot(1)
        v.proc.tick = 1000
        v.drift(faith=1, food=100, rolls=[0])
        v.slot(2)                                           # another village loaded during the wait
        self.assertIsNone(v.pending(1000 + quiet))
        v.slot(1)
        self.assertIsNone(v.pending(1000 + quiet), "dropped from memory (with no file here: WaitingPopupFile)")
        v.proc.tick = 5000
        v.drift(faith=1, food=100, rolls=[0])               # slot 1: a new batch
        v.slot(2)
        v.proc.tick = 5010
        v.drift(faith=1, sick=1, food=1000, rolls=[0])      # slot 2's own conversion: slot 1's batch is not added
        self.assertEqual(v.pending(5010 + quiet), (1, only(SICKNESS)))
        v.proc.export("VvfpFaithNoticeTaken", 5)
        v.proc.tick = 9000
        v.drift(faith=1, food=100, rolls=[0])
        v.proc.export("VvfpFaithNoticeVillageReset", 5)     # Start Over in the same slot
        self.assertIsNone(v.pending(9000 + quiet))
        v.proc.tick = 12000
        v.drift(faith=1, food=100, rolls=[0])               # the new tribe's own
        self.assertEqual(v.pending(12000 + quiet), (1, only(HUNGER)))

    def test_no_conversion_counts_nothing(self):
        v = Village(rendered(()))
        self.assertEqual(v.drift(faith=5, food=100, rolls=[0]), 4)
        self.assertEqual(v.drift(faith=50, food=9000, rolls=[0]), 51)
        # The food roll, the believers' roll (20 believers: a gain on < 4), then stock's 50% skip below Faith 5.
        self.assertEqual(v.drift(faith=1, food=100, rolls=[0, 99, 10]), 1, "stock's 50% skip below Faith 5")
        self.assertFalse(v.heathen())
        self.assertIsNone(v.pending(100000))

    def test_a_branching_events_heathen_counts_as_a_conversion(self):
        """The owner (2026-11-12): a branching Custom Island Event's "becomes a Heathen" COUNTS as a faith
        conversion -- "VVFP Story Upgrades.dll" (story_graph.inc) calls VvfpFaithNoticeCount, and the popup tells of
        it with the drift's, under "other" (a reason out of range is "other" too); another game's is ignored."""
        v = Village(rendered(()))
        quiet = gen_quiet()
        v.proc.tick = 2000
        v.proc.export("VvfpFaithNoticeCount", 5, 4)
        v.proc.export("VvfpFaithNoticeCount", 4, 4)
        v.proc.export("VvfpFaithNoticeCount", 5, 99)
        self.assertIsNone(v.pending(2000 + quiet - 1), "it waits the same quiet")
        self.assertEqual(v.pending(2000 + quiet), (2, (0, 0, 0, 0, 2)))
        v.proc.tick = 2100
        v.drift(faith=1, food=100, rolls=[0])
        self.assertEqual(v.pending(2100 + quiet), (3, (0, 1, 0, 0, 2)), "one popup with the drift's")

    def test_a_catch_up_is_one_popup_after_the_quiet(self):
        v = Village(rendered(()))
        quiet = gen_quiet()
        for k, case in enumerate((dict(food=100, rolls=[0]), dict(sick=1, food=1000, rolls=[0]),
                                  dict(food=1000, believers=4, rolls=[0]))):
            v.proc.tick = 1000 + 10 * k
            v.drift(faith=1, **case)
        self.assertIsNone(v.pending(1020 + quiet - 1))
        self.assertEqual(v.pending(1020 + quiet), (3, only(HUNGER, SICKNESS, BELIEVERS)))
        v.proc.export("VvfpFaithNoticeTaken", 5)
        self.assertIsNone(v.pending(1020 + 10 * quiet), "taken: counting starts again")
        v.proc.tick = 50000
        v.drift(faith=1, food=100, rolls=[0])
        self.assertEqual(v.pending(50000 + quiet), (1, only(HUNGER)))
        v.proc.export("VvfpFaithNoticeTaken", 4)
        self.assertEqual(v.pending(50000 + quiet), (1, only(HUNGER)), "another game's Taken is ignored")

    def test_with_faith_loss_the_reasons_follow_the_doubled_thresholds(self):
        """A roll of 15 hits food 10..250 only with Faith Loss (< 20; stock < 10); a believers roll of 15 with 4
        believers hits only with Faith Loss (< 16; stock < 8).  The rolls in the drift's order: food, the believers'
        roll, then (stock) the skip below Faith 5 or (Faith Loss, any fall to 0 -- too few believers' included, the
        owner 2026-11-20) the 1-in-10 roll."""
        for ids, hits in (((), False), ((FAITH_LOSS,), True)):
            with self.subTest(ids=ids):
                for case, reason in ((dict(food=100, rolls=[15, 99, 0]), HUNGER),
                                     (dict(food=1000, believers=4, rolls=[15, 0]), BELIEVERS)):
                    v = Village(rendered(ids))
                    after = v.drift(faith=1, **case)
                    if hits:
                        self.assertTrue(v.heathen(), case)
                        self.assertEqual(v.pending(gen_quiet()), (1, only(reason)))
                    else:
                        self.assertEqual(after, 1, case)
                        self.assertIsNone(v.pending(gen_quiet()))

    def test_faith_losss_nine_in_ten_keep_the_believer_and_count_nothing(self):
        v = Village(rendered((FAITH_LOSS,)))
        # The food roll, the believers' roll, then the 3-in-10 roll: rand(10) = 5, the believer stays at Faith 1.
        self.assertEqual(v.drift(faith=1, food=100, rolls=[0, 99, 5]), 1)
        self.assertFalse(v.heathen())
        self.assertIsNone(v.pending(100000))
        self.assertEqual(v.drift(faith=1, food=100, rolls=[0, 99, 0]), 0)    # rand(10) = 0: becomes a Heathen
        self.assertTrue(v.heathen())

    def test_the_drift_draws_and_moves_exactly_as_without_the_companion(self):
        import random
        rng = random.Random(5)
        for ids in ((), (FAITH_LOSS,)):
            exe = rendered(ids)
            with_dll, without = Village(exe), Village(exe, dll=False)
            for _ in range(60):
                case = dict(faith=rng.choice((1, 2, 3, 30, 80)), food=rng.choice((5, 100, 1000, 9000)),
                            sick=rng.choice((0, 1)), believers=rng.choice((1, 6, 11, 12, 40)),
                            rolls=[rng.randrange(100) for _ in range(12)])
                with self.subTest(ids=ids, case=case):
                    with_dll.drawn.clear()
                    without.drawn.clear()
                    a = with_dll.drift(**case)
                    b = without.drift(**case)
                    self.assertEqual(a, b)
                    self.assertEqual(with_dll.drawn, without.drawn)
                    self.assertEqual(with_dll.heathen(), without.heathen())

    def test_all_three_rows_in_every_mode_with_and_without_256_villagers(self):
        """Faith Loss (the cave's own 1-in-10 rule), New Heathens Get a Heathen's Faith (-38 - rand(30)) and this
        companion, composed by
        the patcher in each population mode, with and without 256 Villagers (which moves the villager manager the
        drift's believers count reads, 0x46815E)."""
        for mode in ("stock", "collection_progression", "immediate_fixed"):
            for extra in ((), ("vv5_population_256",)):
                with self.subTest(mode=mode, extra=extra):
                    ids = patcher.resolve_fun_patch_ids(
                        list(extra) + [FAITH_LOSS, "vv5_new_heathens_get_heathen_faith", gen.NOTICE_ID],
                        game_id="vv5")
                    exe = bytes(patcher.render_patched_bytes(STOCK, build(), mode, ids)[0])
                    v = Village(exe)
                    self.assertEqual(v.proc.export("VvfpFaithNoticeInstalled"), 1)
                    self.assertEqual(v.proc.u32(0x46815F), 0x800000 if extra else 0x554148)
                    self.assertEqual(v.drift(faith=1, food=100, rolls=[0, 99, 5]), 1, "9 in 10: stays")
                    self.assertIsNone(v.pending(100000))
                    # 1 in 10: a Heathen, then the blue Heathen's Faith: rand(30) gives 99 % 30 = 9, so -47.
                    self.assertEqual(v.drift(faith=1, food=100, rolls=[0, 99, 0]), -47)
                    self.assertTrue(v.heathen())
                    self.assertEqual(v.pending(200000), (1, only(HUNGER)))


FILE_NAME = "waiting popup - save {}.dat"
FN_MAGIC = 0x314E4656                               # 'VFN1'


@skip_without_emulator
class WaitingPopupFile(unittest.TestCase):
    """The owner (2026-11-09): save the waiting Faith popup ("The Breaking Point") so a quit doesn't lose it.  The
    batch waiting for its popup is kept in "<save folder>\\Virtual Villagers Fun Patcher\\Save <S>\\Data\\Faith
    Notice\\Waiting Popup - Save <S>.dat" (sidecar_io.h), deleted once the popup is armed; read back on load and
    shown by the usual rules, once; dropped with Start Over or a deleted tribe; never another slot's."""

    def session(self, files, slot: int = 1) -> "Village":
        """A new process (a launch) with the slot's save loaded, over the same files."""
        v = Village(rendered(()))
        files.install(v.proc)
        v.slot(slot)
        return v

    def files(self):
        from test_faith_loss_marks import Files
        return Files()

    def keep(self, v, tick: int) -> None:
        v.proc.tick = tick
        v.proc.export("VvfpFaithNoticeKeep", 5)

    def sidecar(self, files, slot: int = 1):
        found = [(k, d) for k, d in files.files.items() if k.endswith(FILE_NAME.format(slot))]
        if not found:
            return None
        (path, data), = found
        self.assertIn(f"\\virtual villagers fun patcher\\save {slot}\\data\\faith notice\\", path)
        words = struct.unpack_from("<11I", data)
        self.assertEqual(words[:4], (FN_MAGIC, 2, 5, slot))
        self.assertEqual(sum(words[5:10]), words[4])
        self.assertLessEqual(words[10], words[4])
        self.assertEqual(len(data), 44 + 36 * words[10])
        self.left = [(e[0].split(b"\0")[0].decode("latin-1"), e[1], e[2])
                     for e in struct.iter_unpack("<28sii", data[44:])]
        return words[4], words[5:10]

    def test_a_quit_before_the_popup_keeps_it_and_it_shows_once_after_the_reload(self):
        files = self.files()
        quiet = gen_quiet()
        v = self.session(files)
        self.keep(v, 900)                                   # the slot seen (its file read) before they turn
        for k, case in enumerate((dict(food=100, rolls=[0]), dict(sick=1, food=1000, rolls=[0]),
                                  dict(food=1000, believers=4, rolls=[0]))):
            v.proc.tick = 1000 + 10 * k
            v.drift(faith=1, **case)
        self.keep(v, 1100)
        self.assertEqual(self.sidecar(files), (3, only(HUNGER, SICKNESS, BELIEVERS)))
        # Quit before the popup: a new launch, the same save.  Its load-time catch-up turns one more.
        again = self.session(files)
        again.proc.tick = 50
        again.drift(faith=1, food=5, rolls=[0])
        self.assertIsNone(again.pending(100), "it waits for the quiet, as any batch")
        self.assertEqual(again.pending(100 + quiet), (4, only(STARVATION, HUNGER, SICKNESS, BELIEVERS)))
        self.assertEqual(self.sidecar(files), (4, only(STARVATION, HUNGER, SICKNESS, BELIEVERS)))
        again.proc.export("VvfpFaithNoticeTaken", 5)        # armed: the Story queue keeps it from here
        self.assertIsNone(self.sidecar(files), "deleted at once")
        self.assertIsNone(again.pending(100 + 10 * quiet), "once")
        third = self.session(files)
        self.assertIsNone(third.pending(100 + 10 * quiet), "never again after another reload")

    def test_who_left_survives_a_quit_and_a_version_1_file_is_read(self):
        files = self.files()
        v = self.session(files)
        self.keep(v, 900)
        v.proc.tick = 1000
        v.proc.write(v.record + 0x1B9C, b"Nono Bahati\0")
        after = v.drift(faith=1, food=100, rolls=[0])
        self.keep(v, 1100)
        self.assertEqual(self.sidecar(files), (1, only(HUNGER)))
        self.assertEqual(self.left, [("Nono Bahati", 1, after)])
        again = self.session(files)                         # quit before the popup: the same save
        self.keep(again, 50)
        out = again.proc.alloc(0x1000)
        again.pending(50 + gen_quiet())
        again.proc.export("VvfpFaithNoticeLeftLines", 5, out, 0x1000)
        self.assertEqual(again.proc.cstring(out),
                         f"  Nono Bahati: Heathen no -> yes\n  Nono Bahati: Faith 1 -> {after}\n")
        # A version 1 file (the counts alone, before who left was kept): read, with no one named.
        key = next(k for k in files.files if k.endswith(FILE_NAME.format(1)))
        files.files[key] = struct.pack("<10I", FN_MAGIC, 1, 5, 1, 2, 0, 2, 0, 0, 0)
        third = self.session(files)
        self.keep(third, 50)
        self.assertEqual(third.pending(50 + gen_quiet()), (2, only(HUNGER, HUNGER)))
        self.assertEqual(third.proc.export("VvfpFaithNoticeLeftLines", 5, out, 0x1000), 0)

    def test_the_owners_long_256_folder_keeps_the_waiting_popup(self):
        """The owner's "Virtual Villagers - New Believers - Modded 256" under a 33-character Documents folder: a fixed
        guess of 160 characters for the rest of the path refused it (33 + 46 + 160 over MAX_PATH less the set-aside
        name), though the path is 170 -- the waiting popup was never kept there.  The whole path's own length decides
        now.  (A made-up Documents folder of the same length stands in for the player's.)"""
        from test_faith_loss_marks import Files
        name = b"Virtual Villagers - New Believers - Modded 256"
        docs = b"D:\\Profiles\\Player\\SavedDocuments"
        self.assertEqual(len(docs), 33)
        files = Files(docs, b"D:\\Games\\" + name + b"\\" + name + b".exe")
        v = self.session(files)
        self.keep(v, 900)
        v.proc.tick = 1000
        v.drift(faith=1, sick=1, food=1000, rolls=[0])
        self.keep(v, 1100)
        self.assertEqual(self.sidecar(files), (1, only(SICKNESS)))
        (path,) = files.files
        self.assertTrue(path.startswith("d:\\profiles\\player\\saveddocuments\\ldw\\" + name.decode().lower() + "\\"))

    def test_armed_then_quit_only_the_story_queue_brings_it_back(self):
        """Never double-shown: the companion's file goes the moment the popup is armed, and the Story queue's own
        file (restored on load) is the only copy -- one popup after the reload, from the queue."""
        files = self.files()
        quiet = gen_quiet()
        v = self.session(files)
        v.proc.tick = 1000
        v.drift(faith=1, food=100, rolls=[0])
        self.keep(v, 1100)
        self.assertIsNotNone(self.sidecar(files))
        self.assertEqual(v.pending(1000 + quiet), (1, only(HUNGER)))
        v.proc.export("VvfpFaithNoticeTaken", 5)
        self.assertIsNone(self.sidecar(files))
        again = self.session(files)
        self.assertIsNone(again.pending(1000 + 2 * quiet), "the companion has nothing to give again")

        scratch, Story, island_ready, tick = story_harness()
        from test_story_queued_purchases import LATE, queue_file, session, tick as frame
        story = Story("vv5")
        island_ready(story)
        story.proc.write(scratch + 0x800, struct.pack("<5I", 0, 1, 0, 0, 0))
        story.proc.export("VvfpStoryProbeFaithNotice", scratch + 0x800)
        tick(story, 100)
        self.assertEqual(story.proc.export("VvfpStoryProbeFaithNoticeTaken"), 1, "armed")
        frame(story)                                        # the queue's own tick writes its file
        file = queue_file(story)
        self.assertTrue(file, "the armed popup is in the Story queue's file")
        reloaded = Story("vv5")
        island_ready(reloaded)
        session(reloaded, file, LATE)
        frame(reloaded)
        reloaded.proc.export("VvfpStoryProbeArmedNotice", scratch, scratch + 0x100)
        self.assertEqual(reloaded.proc.cstring(scratch), TITLE, "restored from the queue")
        self.assertEqual(reloaded.proc.export("VvfpStoryProbeFaithNoticeTaken"), 0,
                         "not armed a second time from the companion")

    def test_start_over_drops_it_and_another_slots_reset_keeps_it(self):
        files = self.files()
        quiet = gen_quiet()
        v = self.session(files)
        v.proc.tick = 1000
        v.drift(faith=1, food=100, rolls=[0])
        self.keep(v, 1100)
        # Another tribe (slot 2) deleted from the menu: save_reset.c deletes ITS folder.
        v.proc.export("VvfpFaithNoticeVillageReset", 5)
        for key in [k for k in files.files if "\\save 2\\" in k]:
            del files.files[key]
        self.keep(v, 1200)                                  # read afresh: it waits its quiet again
        self.assertEqual(v.pending(1200 + quiet), (1, only(HUNGER)), "slot 1's popup still comes")
        self.assertEqual(self.sidecar(files), (1, only(HUNGER)))
        # Start Over in slot 1: the batch goes in memory, and save_reset.c deletes the slot's folder.
        v.proc.export("VvfpFaithNoticeVillageReset", 5)
        for key in [k for k in files.files if "\\save 1\\" in k]:
            del files.files[key]
        self.keep(v, 1200 + quiet)
        self.assertIsNone(v.pending(1200 + 3 * quiet))
        self.keep(v, 1200 + 4 * quiet)
        self.assertIsNone(self.sidecar(files), "nothing written back for the new tribe")
        self.assertIsNone(self.session(files).pending(1200 + 5 * quiet), "nor after a relaunch")

    def test_another_slot_never_sees_it(self):
        files = self.files()
        quiet = gen_quiet()
        v = self.session(files, slot=1)
        v.proc.tick = 1000
        v.drift(faith=1, food=100, rolls=[0])
        self.keep(v, 1100)
        other = self.session(files, slot=2)
        self.assertIsNone(other.pending(1100 + quiet))
        self.assertIsNone(self.sidecar(files, 2))
        # Slot 1's file under slot 2's name (its own slot inside) is set aside, never shown.
        (key,) = [k for k in files.files if k.endswith(FILE_NAME.format(1))]
        files.files[key.replace("save 1", "save 2")] = files.files[key]
        third = self.session(files, slot=2)
        self.assertIsNone(third.pending(1100 + quiet))
        self.assertIsNone(self.sidecar(files, 2), "moved aside, not used")
        # The same process switching slots: slot 2 never shows it, slot 1 gets it back.
        v.slot(2)
        self.assertIsNone(v.pending(1100 + 2 * quiet))
        v.slot(1)
        self.keep(v, 1100 + 3 * quiet)
        self.assertEqual(v.pending(1100 + 4 * quiet), (1, only(HUNGER)))
        # Slot 2 loaded and its catch-up turns a believer before the next frame: slot 1's file never takes it.
        v.slot(2)
        v.proc.tick = 1100 + 5 * quiet
        v.drift(faith=1, sick=1, food=1000, rolls=[0])
        self.keep(v, 1100 + 5 * quiet + 10)
        self.assertEqual(self.sidecar(files, 1), (1, only(HUNGER)))
        self.assertEqual(self.sidecar(files, 2), (1, only(SICKNESS)), "its own slot's file")

    def test_a_locked_file_is_read_again_once_the_lock_clears(self):
        files = self.files()
        quiet = gen_quiet()
        v = self.session(files)
        v.proc.tick = 100
        v.drift(faith=1, food=100, rolls=[0])
        self.keep(v, 200)
        written = dict(files.files)
        again = self.session(files)
        create = again.proc.api_handlers["CreateFileA"]
        locked = {"on": True}

        def maybe_locked(q):
            if locked["on"] and q.cstring(q.arg(0)).lower().endswith(FILE_NAME.format(1)):
                files.error = 32                            # ERROR_SHARING_VIOLATION
                return 0xFFFFFFFF, 28
            return create(q)
        again.proc.api_handlers["CreateFileA"] = maybe_locked
        again.proc.tick = 500
        again.drift(faith=1, sick=1, food=1000, rolls=[0])  # the catch-up's own, while the file is locked
        self.keep(again, 1000)
        self.assertEqual(files.files, written, "a locked file is never replaced")
        locked["on"] = False
        again.proc.api_calls.clear()
        self.keep(again, 1000 + 1000)                       # inside the gate's throttle: not read yet
        self.assertEqual(files.files, written)
        self.assertNotIn("SHGetSpecialFolderPathA", again.proc.api_calls, "no file work between retries")
        self.keep(again, 1000 + 2000)                       # the throttle passed: read, and the two added
        self.assertEqual(again.pending(3000 + quiet), (2, only(HUNGER, SICKNESS)))
        self.assertEqual(self.sidecar(files), (2, only(HUNGER, SICKNESS)))

    def test_the_file_is_never_touched_inside_the_life_tick(self):
        files = self.files()
        v = self.session(files)
        v.proc.api_calls.clear()
        v.proc.tick = 1000
        v.drift(faith=1, food=100, rolls=[0])
        self.assertTrue(v.heathen())
        self.assertFalse({"CreateFileA", "MoveFileExA", "DeleteFileA", "WriteFile"} & set(v.proc.api_calls))
        self.assertEqual(files.files, {})

    def test_the_story_companion_keeps_it_every_frame(self):
        story = (ROOT / "native" / "vvfp_story_upgrades" / "story_faith_notice.inc").read_text(encoding="utf-8")
        tick = story[story.index("static void faith_notice_tick(int game) {"):]
        self.assertLess(tick.index("faith_notice_keep();"), tick.index("time_skip.active"),
                        "asked before every wait (a time skip, a paused game)")
        self.assertIn('"VvfpFaithNoticeKeep"', story)
        exports = (ROOT / "native" / "vvfp_faith_notice" / "vvfp_faith_notice.def").read_text(encoding="utf-8")
        self.assertIn("VvfpFaithNoticeKeep", exports)


def gen_quiet() -> int:
    """The companion's quiet wait (FN_QUIET_MS), read from its source."""
    import re
    source = (ROOT / "native" / "vvfp_faith_notice" / "vvfp_faith_notice.c").read_text(encoding="utf-8")
    return int(re.search(r"#define FN_QUIET_MS (\d+)u", source).group(1))


# ---------------------------------------------------------------------------
# The popup (VVFP Story Upgrades.dll)
# ---------------------------------------------------------------------------

def story_harness():
    try:
        from test_story_custom_island_event import SCRATCH, Story, TEST_DLL
        from test_story_time_skip import island_ready, tick
    except ImportError:  # pragma: no cover
        raise unittest.SkipTest("the story harness is not importable")
    if not HAVE_EMULATOR or not TEST_DLL.is_file():
        raise unittest.SkipTest("the story test build is not present")
    if not STOCK.is_file():
        raise unittest.SkipTest("stock New Believers is not in inputs/")
    return SCRATCH, Story, island_ready, tick


# The owner's words (2026-11-08); the list is a paragraph of its own.
OPENING = ("Several of your villagers have lost faith due to the dire conditions amongst the tribe and have "
           "decided to join the heathens.\n\n")
OPENING_ONE = ("One of your villagers has lost faith due to the dire conditions amongst the tribe and has "
               "decided to join the heathens.\n\n")
ISOLA = ("Conditions have been dire amongst the tribe, and several villagers have been struggling to cope. They "
         "have lost trust in the village's ability to provide for their needs. Citing personal reasons, they have "
         "decided to join the Isolans.\n\nThe following circumstances contributed to their decisions:\n")
ISOLA_ONE = ("Conditions have been dire amongst the tribe, and one villager has been struggling to cope. They have "
             "lost trust in the village's ability to provide for their needs. Citing personal reasons, they have "
             "decided to join the Isolans.\n\nThe following circumstances contributed to their decision:\n")
TITLE = "The Breaking Point"


class Popup(unittest.TestCase):
    def story(self):
        scratch, Story, island_ready, tick = story_harness()
        story = Story("vv5")
        island_ready(story)
        return story, scratch, tick

    def armed(self, story, scratch) -> tuple[str, str]:
        p = story.proc
        p.export("VvfpStoryProbeArmedNotice", scratch, scratch + 0x100)
        return p.cstring(scratch), p.cstring(scratch + 0x100)

    def counts(self, story, scratch, counts) -> None:
        story.proc.write(scratch + 0x800, struct.pack("<5I", *counts))
        story.proc.export("VvfpStoryProbeFaithNotice", scratch + 0x800)

    def isola(self, story, text: bytes) -> None:
        """The game's string 0x48 as the Guardians of Isola sm.xml loads it (the entry's +0xC)."""
        p = story.proc
        entry, loaded = p.alloc(16), p.alloc(64)
        p.write(loaded, text + b"\0")
        p.write(entry, struct.pack("<4I", 0x48, 0x4B6FCC, 0x4B6FA0, loaded))
        p.put32(0x5240A8 + 4 * 0x48, entry)

    def test_the_popup_says_how_many_and_why(self):
        for counts, text in (
                ((3, 0, 1, 2, 0), f"{OPENING}3 villagers have left due to starvation, 1 due to sickness and 2 due "
                                  "to too few believers."),
                ((0, 0, 0, 1, 0), f"{OPENING_ONE}1 villager has left due to too few believers."),
                ((0, 2, 0, 0, 0), f"{OPENING}2 villagers have left due to hunger."),
                ((1, 1, 0, 0, 0), f"{OPENING}1 villager has left due to starvation and 1 due to hunger."),
                ((2, 5, 1, 3, 0), f"{OPENING}2 villagers have left due to starvation, 5 due to hunger, 1 due to "
                                  "sickness and 3 due to too few believers."),
                ((0, 0, 0, 0, 2), f"{OPENING}2 villagers have left due to a loss of faith.")):
            with self.subTest(counts=counts):
                story, scratch, tick = self.story()
                p = story.proc
                self.counts(story, scratch, counts)
                tick(story, 100)
                self.assertEqual(self.armed(story, scratch), (TITLE, text))
                self.assertEqual(p.export("VvfpStoryProbeCustomPending", 5), 1)
                self.assertEqual(p.export("VvfpStoryProbeFaithNoticeTaken"), 1)
                tick(story, 200)
                self.assertEqual(p.export("VvfpStoryProbeFaithNoticeTaken"), 1, "once")

    def test_the_island_events_log_lists_who_left_not_changes_none(self):
        """The owner's log (2026-11-22): three "Event: The Breaking Point / Changes: none" while seven villagers left.
        The conversions happen in the drift, before the popup, so the log's comparison around the popup saw nothing.
        As the popup is armed, Faith Notice's lines for who left are taken, and when the Island Events companion
        compares the popup (VvfpStoryGraphLogged) the entry is handed over with them, once, in place of its own; a
        batch with no one named is left to the comparison."""
        lines = ("  Hope Powaka: Heathen no -> yes\n  Hope Powaka: Faith 1 -> -45\n"
                 "  Yapili Tawonga: Heathen no -> yes\n  Yapili Tawonga: Faith 1 -> -52\n")
        story, scratch, tick = self.story()
        p = story.proc
        p.write(scratch + 0x1000, lines.encode() + b"\0")
        p.export("VvfpStoryProbeFaithNoticeLines", scratch + 0x1000)
        self.counts(story, scratch, (0, 0, 1, 1, 0))
        tick(story, 100)
        self.assertEqual(self.armed(story, scratch)[0], TITLE)
        title = p.alloc(64)
        p.write(title, b"Some Other Event\0")
        self.assertEqual(p.export("VvfpStoryGraphLogged", 5, title), 0, "another popup is not the Breaking Point")
        p.write(title, TITLE.encode() + b"\0")
        self.assertEqual(p.export("VvfpStoryGraphLogged", 5, title), 1, "the Breaking Point's entry is the Story's")
        out = p.alloc(0x2000)
        self.assertEqual(p.export("VvfpStoryProbeFaithNoticeLog", out, 0x2000), 1)
        self.assertEqual(p.cstring(out), f"  Event: {TITLE}\n" + lines)
        self.assertEqual(p.export("VvfpStoryGraphLogged", 5, title), 0, "once")
        # No one named (only a branching event's conversions, in that event's own entry): the comparison's as before.
        story, scratch, tick = self.story()
        p = story.proc
        p.write(scratch + 0x1000, b"\0")
        p.export("VvfpStoryProbeFaithNoticeLines", scratch + 0x1000)
        self.counts(story, scratch, (0, 0, 0, 0, 1))
        tick(story, 100)
        title = p.alloc(64)
        p.write(title, TITLE.encode() + b"\0")
        self.assertEqual(p.export("VvfpStoryGraphLogged", 5, title), 0)

    def queued(self):
        try:
            import test_story_queued_purchases as q
            from test_story_time_skip import island_ready
        except ImportError:  # pragma: no cover
            raise unittest.SkipTest("the story harness is not importable")
        story_harness()                                     # skips without the test build or the stock game
        return q, island_ready

    def test_a_quit_between_arm_and_show_keeps_who_left_in_the_log(self):
        """Codex (#836): The Breaking Point armed, then a save and quit before it shows: the Story queue's file puts
        the popup back, and now its log entry too (version 3), so the next process's log names who left."""
        q, island_ready = self.queued()
        lines = "  Hope Powaka: Heathen no -> yes\n  Hope Powaka: Faith 1 -> -45\n"
        story = q.fresh("vv5")
        island_ready(story)
        p = story.proc
        scratch = p.alloc(0x2000)
        p.write(scratch + 0x1000, lines.encode() + b"\0")
        p.export("VvfpStoryProbeFaithNoticeLines", scratch + 0x1000)
        self.counts(story, scratch, (0, 0, 1, 0, 0))
        q.tick(story)
        q.tick(story)
        data = q.queue_file(story)
        self.assertTrue(data, "the armed popup is in the queue's file")
        self.assertEqual(struct.unpack_from("<I", data, 4)[0], 4)   # version 4 since 2026-12-11 (the pick's price)
        p.export("VvfpStoryProbeQueueSaved")                # the quit's save
        again = q.fresh("vv5")                              # a new process: nothing of the last one's memory
        island_ready(again)
        q.session(again, data, q.LATE)
        q.tick(again)
        self.assertEqual(q.state(again)["custom"], 1, "the popup is put back")
        title = again.proc.alloc(64)
        again.proc.write(title, TITLE.encode() + b"\0")
        self.assertEqual(again.proc.export("VvfpStoryGraphLogged", 5, title), 1, "its entry is the Story's again")
        out = again.proc.alloc(0x2000)
        self.assertEqual(again.proc.export("VvfpStoryProbeFaithNoticeLog", out, 0x2000), 1)
        self.assertEqual(again.proc.cstring(out), f"  Event: {TITLE}\n" + lines)

    def test_a_version_2_queue_file_is_still_read(self):
        """Files written before version 3 (by the version 2 test build itself: tests/story_queue_v2_files.json): the
        armed Breaking Point and a Custom Island Event come back; the Breaking Point has no entry of its own, so the
        log's comparison writes it as before."""
        import base64
        import zlib
        q, island_ready = self.queued()
        files = json.loads((ROOT / "tests" / "story_queue_v2_files.json").read_text(encoding="utf-8"))
        for name in ("vv5_breaking_point", "vv5_plain"):
            with self.subTest(name=name):
                data = zlib.decompress(base64.b64decode(files[name]))
                self.assertEqual(struct.unpack_from("<I", data, 4)[0], 2, "a version 2 file")
                again = q.fresh("vv5")
                island_ready(again)
                q.session(again, data, q.LATE)
                q.tick(again)
                self.assertEqual(q.state(again)["custom"], 1, "put back")
                title = again.proc.alloc(64)
                again.proc.write(title, TITLE.encode() + b"\0")
                self.assertEqual(again.proc.export("VvfpStoryGraphLogged", 5, title), 0)

    def test_the_title_is_one_constant_with_its_own_key(self):
        source = (ROOT / "native" / "vvfp_story_upgrades" / "story_faith_notice.inc").read_text(encoding="utf-8")
        self.assertIn('#define FAITH_NOTICE_TITLE "The Breaking Point"', source)
        self.assertIn('"vvfp.story/story_faith_notice.FAITH_NOTICE_TITLE.s0", FAITH_NOTICE_TITLE', source)

    def test_every_reason_word_has_its_own_translation_row(self):
        """Codex (#732): a translated sentence keeps its %s as given, so each reason word is asked for by its own key
        (vvfp_tr), with a key row the Translations companion knows (tr_key_stems.inc) -- never an English literal."""
        import json
        import re
        source = (ROOT / "native" / "vvfp_story_upgrades" / "story_faith_notice.inc").read_text(encoding="utf-8")
        body = source[source.index("static const char *faith_notice_reason("):]
        body = body[:body.index("\n}\n")]
        self.assertNotRegex(body, r'return\s+"', "no reason is returned as a bare English literal")
        asked = dict(re.findall(r'vvfp_tr\("([^"]+)",\s*"([^"]+)"', body))
        self.assertEqual(sorted(asked.values()), sorted(["starvation", "hunger", "sickness", "too few believers",
                                                         "a loss of faith"]))
        labels = source[source.index("static const char *faith_notice_isola_label("):]
        labels = labels[:labels.index("\n}\n")]
        self.assertNotRegex(labels, r'return\s+"')
        isola = dict(re.findall(r'vvfp_tr\("([^"]+)",\s*"([^"]+)"', labels))
        self.assertEqual(sorted(isola.values()), sorted(["Starvation", "Food shortages", "Sickness",
                                                         "Desire for a larger community", "Loss of trust"]))
        asked.update(isola)
        rows = {r["stem"]: r for r in json.loads((ROOT / "data" / "translations" / "patcher_strings.json")
                                                 .read_text(encoding="utf-8"))["strings"]}
        stems = (ROOT / "native" / "vvfp_translations" / "tr_key_stems.inc").read_text(encoding="utf-8")
        for stem, english in asked.items():
            with self.subTest(stem=stem):
                self.assertEqual(rows[stem]["english"], english)
                self.assertEqual(rows[stem]["route"], "key")
                self.assertIn(f'"{stem}"', stems)

    def test_the_longest_popup_is_delivered_whole(self):
        story, scratch, tick = self.story()
        p = story.proc
        self.counts(story, scratch, (99, 99, 99, 99, 99))
        tick(story, 100)
        title, text = self.armed(story, scratch)
        self.assertTrue(text.startswith(OPENING) and text.endswith("and 99 due to a loss of faith."), text)
        self.assertEqual(p.export("VvfpStoryProbeDeliver", 5, scratch + 0x1000, 4096), 1)
        self.assertIn("99 due to a loss of faith.", p.cstring(scratch + 0x1000).replace("\n", " "))
        self.assertEqual(p.export("VvfpStoryTimeSkipNoticeShown", 5), 1, "not an island event: not logged as one")

    def test_with_guardians_of_isola_the_isolans_and_the_owners_list(self):
        for counts, text in (
                ((4, 0, 0, 0, 0), f"{ISOLA}Starvation: 4 villagers"),
                ((0, 0, 0, 1, 0), f"{ISOLA_ONE}Desire for a larger community: 1 villager"),
                ((0, 0, 0, 0, 3), f"{ISOLA}Loss of trust: 3 villagers"),
                ((3, 2, 1, 2, 0), f"{ISOLA}Starvation: 3 villagers\nFood shortages: 2 villagers\nSickness: 1 villager"
                                  "\nDesire for a larger community: 2 villagers")):
            with self.subTest(counts=counts):
                story, scratch, tick = self.story()
                self.isola(story, b"A villager has left the tribe!")
                self.counts(story, scratch, counts)
                tick(story, 100)
                self.assertEqual(self.armed(story, scratch), (TITLE, text))

    def test_with_guardians_of_isola_the_longest_list_fits_the_popup(self):
        """All five reasons, three digits each: 13 lines of the plain popup's 14 (one reason a line)."""
        story, scratch, tick = self.story()
        p = story.proc
        self.isola(story, b"A villager has left the tribe!")
        self.counts(story, scratch, (999, 999, 999, 999, 999))
        tick(story, 100)
        title, text = self.armed(story, scratch)
        self.assertTrue(text.startswith(ISOLA) and text.endswith("Loss of trust: 999 villagers"), text)
        self.assertEqual(p.export("VvfpStoryProbeDeliver", 5, scratch + 0x1000, 4096), 1)
        self.assertIn("Loss of trust: 999 villagers", p.cstring(scratch + 0x1000))

    def test_the_stock_string_keeps_the_stock_wording(self):
        story, scratch, tick = self.story()
        self.isola(story, b"A villager has stopped believing in you!")
        self.counts(story, scratch, (0, 0, 2, 0, 0))
        tick(story, 100)
        self.assertEqual(self.armed(story, scratch)[1], f"{OPENING}2 villagers have left due to sickness.")

    def test_it_waits_for_an_open_island_event_and_a_queued_one(self):
        story, scratch, tick = self.story()
        p = story.proc
        p.export("VvfpStoryProbeIslandEventOpen", 1)
        self.counts(story, scratch, (0, 2, 0, 0, 0))
        tick(story, 100)
        self.assertEqual(self.armed(story, scratch), ("", ""))
        self.assertEqual(p.export("VvfpStoryProbeFaithNoticeTaken"), 0, "the count is kept")
        p.export("VvfpStoryProbeIslandEventOpen", 0)
        tick(story, 200)
        self.assertEqual(self.armed(story, scratch)[0], TITLE)
        story, scratch, tick = self.story()
        p = story.proc
        p.export("VvfpStoryProbeArm", 5, 0, 0)          # a Pick Island Event is on its way
        picked = p.export("VvfpStoryProbeArmedSlot")
        self.assertNotEqual(picked, 0xFFFFFFFF)
        self.counts(story, scratch, (0, 2, 0, 0, 0))
        tick(story, 100)
        self.assertEqual(p.export("VvfpStoryProbeFaithNoticeTaken"), 0)
        self.assertEqual(p.export("VvfpStoryProbeArmedSlot"), picked, "the pick is left alone")

    def test_it_waits_while_the_game_is_paused(self):
        """Armed only while the game runs, so the game's trigger shows it at once and it never holds the event
        slot against a purchase."""
        try:
            from test_story_time_skip import TimeSkipHost
        except ImportError:  # pragma: no cover
            self.skipTest("the time skip harness is not importable")
        story, scratch, tick = self.story()
        p = story.proc
        host = TimeSkipHost(story, -1)                  # its clock entry says "paused"
        self.counts(story, scratch, (0, 1, 0, 0, 0))
        tick(story, 100)
        self.assertEqual(p.export("VvfpStoryProbeFaithNoticeTaken"), 0)
        host.step_years = 6                             # running again
        tick(story, 200)
        self.assertEqual(p.export("VvfpStoryProbeFaithNoticeTaken"), 1)

    def test_it_waits_for_a_time_skip_and_its_own_popup(self):
        try:
            from test_story_time_skip import TimeSkipHost, notice
        except ImportError:  # pragma: no cover
            self.skipTest("the time skip harness is not importable")
        story, scratch, tick = self.story()
        p = story.proc
        host = TimeSkipHost(story, 12)
        assert p.export("VvfpStoryProbeTimeSkipStart", 5, 24, 0) > 0
        self.counts(story, scratch, (0, 5, 0, 0, 0))
        tick(story, 100)
        self.assertEqual(p.export("VvfpStoryProbeFaithNoticeTaken"), 0, "not during the skip")
        at = 100
        for _ in range(10):
            host.settled = True
            at += 100
            tick(story, at)
        self.assertEqual(notice(story)["armed"], 1, "the skip's own popup first")
        self.assertEqual(self.armed(story, scratch)[0], "Time Skip")
        self.assertEqual(p.export("VvfpStoryProbeFaithNoticeTaken"), 0, "then the believers', in its turn")

    def test_start_over_drops_a_waiting_batch(self):
        story, scratch, tick = self.story()
        p = story.proc
        p.export("VvfpStoryProbeIslandEventOpen", 1)        # held by an open event
        self.counts(story, scratch, (0, 2, 0, 0, 0))
        tick(story, 100)
        p.export("VvfpStoryVillageReset", 5, 1)             # Start Over
        p.export("VvfpStoryProbeIslandEventOpen", 0)
        tick(story, 200)
        self.assertEqual(p.export("VvfpStoryProbeFaithNoticeTaken"), 0)
        self.assertEqual(self.armed(story, scratch), ("", ""))

    def test_only_in_new_believers(self):
        scratch, Story, island_ready, tick = story_harness()
        story = Story("vv1")
        island_ready(story)
        story.proc.write(scratch + 0x800, struct.pack("<5I", 0, 2, 0, 0, 0))
        story.proc.export("VvfpStoryProbeFaithNotice", scratch + 0x800)
        tick(story, 100)
        self.assertEqual(story.proc.export("VvfpStoryProbeFaithNoticeTaken"), 0)


if __name__ == "__main__":
    unittest.main()
