"""Time Controls (all five games; the owner, 2026-12-30: "can you add Time Controls to all the VV games the way the
Virtual Families and Fish/Plant Tycoon Patchers do?").

EMULATED, on the executable the patcher renders for the row: "VVFP Time Controls.dll" is started as VVFP More
Companions.dll starts it, and the game's own clock routine, load write, speed change, Options screen mouse and message
slots and Done button attach run with it.  Stood in for: time() and the PC's tick count (a clock the test moves), the
routines that find or build the game's objects, and the button constructors (recorded).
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

try:
    from test_companion_installs_all_or_none import HAVE_EMULATOR, Machine, render, stock_path
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False
    Machine = object

_spec = importlib.util.spec_from_file_location("build_time_controls", ROOT / "scripts" / "build_time_controls_feature.py")
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

DLL = build.DLL
GAMES = (1, 2, 3, 4, 5)
SLOW, NORMAL, FAST, PAUSED = 10, 6, 3, 999
PAUSE, RESUME, SET_SLOW, SET_NORMAL, SET_FAST, SET_5X, SET_10X = range(1, 8)
BUTTON_ID = 0x5443
NOW = 1_798_700_000                 # a time() in 2026

CLOCK = {1: 0x402F70, 2: 0x403200, 3: 0x403330, 4: 0x403750, 5: 0x4036E0}
TIME = {1: 0x44AF1A, 2: 0x467F9A, 3: 0x46ECAA, 4: 0x4715EB, 5: 0x47C96A}
# The getters a speed change asks for the game's state, the object whose first word is the state, and the world tick.
STATE_GETTERS = {1: (), 2: (), 3: (0x428B60,), 4: (0x41FE70,), 5: (0x425950,)}
OBJECT_GETTERS = {1: (0x42E890,), 2: (0x43B620,), 3: (0x428BF0,), 4: (0x420680,), 5: (0x4262C0,)}
WORLD_TICKS = {1: (), 2: (), 3: (0x428C60,), 4: (0x420330,), 5: (0x425E30,)}
TIMERS = {3: 0x5825D4, 4: 0x4D6F18, 5: 0x51D490}


class Game(Machine):
    def __init__(self, game: int, exe: bytes | None = None):
        super().__init__(exe or render(game, (build.row_id(game),), "stock"), DLL)
        self.game, self.t = game, build.tables()[game]
        self.ms = 5_000
        self.thread = 0x1234
        self.api_handlers["GetTickCount"] = lambda p: (p.ms & 0xFFFFFFFF, 0)
        self.api_handlers["GetCurrentThreadId"] = lambda p: (p.thread, 0)
        self.state = self.alloc(0x40000)
        self.dialog = self.alloc(0x200)
        self.object = self.alloc(0x20)
        self.put32(self.object, self.state)
        self.put32(self.t["kept"], self.state)
        self.put32(self.dialog + self.t["state"], self.state)
        self.set_epoch(NOW - 1000)
        self.set_speed(NORMAL)
        self.stub(TIME[game], self._time)
        for va in STATE_GETTERS[game]:
            self.stub(va, lambda p: (p.state, 0))
        for va in OBJECT_GETTERS[game]:
            self.stub(va, lambda p: (p.object, 0))
        for va in WORLD_TICKS[game]:
            self.stub(va, lambda p: (0, 0))
        self.export("VvfpStartup", game, 0)

    def _time(self, p):
        self.write(self.arg(0), struct.pack("<Q", NOW + self.ms // 1000)[: 8 if self.t["wide"] else 4])
        return 0, 0

    def epoch(self) -> int:
        return struct.unpack("<Q", self.read(self.t["epoch"], 8))[0] if self.t["wide"] else self.u32(self.t["epoch"])

    def set_epoch(self, value: int) -> None:
        self.write(self.t["epoch"], struct.pack("<Q", value)[: 8 if self.t["wide"] else 4])

    def speed(self) -> int:
        return self.u32(self.state + self.t["speed"])

    def set_speed(self, value: int) -> None:
        self.put32(self.state + self.t["speed"], value)

    def clock(self) -> int:
        return self.call(CLOCK[self.game], ecx=self.state)

    def press(self, what: int) -> None:
        self.export("VvfpTimeControlsSet", self.dialog, what)

    def boost(self) -> int:
        return self.export("VvfpTimeControlsBoost")

    def run_for(self, seconds: float, step: int = 40) -> int:
        """The clock's own seconds over `seconds` of real time, read every `step` ms as a running game does."""
        before = self.clock()
        for _ in range(int(seconds * 1000) // step):
            self.ms += step
            self.clock()
        return self.clock() - before


@unittest.skipUnless(HAVE_EMULATOR and DLL.is_file(), "unicorn/pefile or the companion missing")
class Emulated(unittest.TestCase):
    def games(self):
        for game in GAMES:
            if not stock_path(game).is_file():
                continue
            with self.subTest(game=game):
                m = Game(game)
                self.assertEqual(m.export("VvfpTimeControlsInstalled"), 1)
                yield m

    def test_the_clock_runs_as_the_stock_one_until_a_faster_speed_is_picked(self):
        for m in self.games():
            for what, code in ((None, NORMAL), (SET_SLOW, SLOW), (SET_NORMAL, NORMAL), (SET_FAST, FAST)):
                if what:
                    m.press(what)
                self.assertEqual((m.speed(), m.boost()), (code, 0))
                epoch = m.epoch()
                self.assertEqual(m.run_for(20), 20)
                self.assertEqual(m.epoch(), epoch)

    def test_5x_and_10x_are_exact(self):
        """The game counts clock seconds / the speed code: Normal divides by 6, Fast by 3."""
        for m in self.games():
            for step in (7, 16, 33, 1000):
                for what, times in ((SET_5X, 5), (SET_10X, 10)):
                    m.press(what)
                    self.assertEqual((m.speed(), m.boost()), (FAST, times))
                    real = 100 * step // 1000 * 10 or 14
                    real = max(real, 14) * step // step
                    got = m.run_for(real, step)
                    ran = (real * 1000 // step) * step / 1000
                    self.assertAlmostEqual(got / FAST, times * ran / NORMAL, delta=1.01, msg=(step, times))

    def test_only_the_games_own_speeds_are_ever_stored(self):
        for m in self.games():
            for what in (SET_5X, SET_10X, PAUSE, RESUME, SET_10X, SET_SLOW, PAUSE, RESUME, SET_5X, SET_NORMAL):
                m.press(what)
                m.run_for(1)
                self.assertIn(m.speed() % PAUSED, (SLOW, NORMAL, FAST))

    def test_pause_holds_and_resume_goes_on(self):
        for m in self.games():
            m.press(SET_10X)
            m.press(PAUSE)
            self.assertEqual((m.speed(), m.boost()), (PAUSED + FAST, 10))
            m.press(PAUSE)
            self.assertEqual(m.speed(), PAUSED + FAST)
            epoch = m.epoch()
            m.run_for(30, 500)
            self.assertEqual(m.epoch(), epoch)
            m.press(RESUME)
            self.assertEqual((m.speed(), m.boost()), (FAST, 10))
            self.assertAlmostEqual(m.run_for(10), 50, delta=1)
            m.press(RESUME)                                     # not paused: nothing
            self.assertEqual((m.speed(), m.boost()), (FAST, 10))

    def test_another_speed_ends_it(self):
        """Slow or Normal picked on the Options screen, or a new village (which starts at Normal)."""
        for m in self.games():
            for code in (SLOW, NORMAL):
                m.press(SET_10X)
                m.set_speed(code)
                m.run_for(1)
                self.assertEqual(m.boost(), 0)
                m.set_speed(FAST)
                self.assertEqual(m.run_for(10), 10)

    def test_loading_any_save_ends_it(self):
        for m in self.games():
            m.press(SET_10X)
            saved = NOW - 77_000
            regs = {"edx": 0, "ebx": 0x4000}
            m.call(m.t["load_site"], ecx=saved, regs=regs, until=m.t["load_site"] + 6)
            self.assertEqual(m.epoch() & 0xFFFFFFFF, saved)
            self.assertEqual((m.boost(), m.reg("ecx"), m.reg("edx"), m.reg("ebx")), (0, saved, 0, 0x4000))

    def test_a_gone_game_state_ends_it_and_is_not_read(self):
        for m in self.games():
            m.press(SET_10X)
            m.put32(m.t["kept"], 0)
            epoch = m.epoch()
            m.ms += 1500
            m.clock()
            self.assertEqual((m.boost(), m.epoch()), (0, epoch))

    def test_a_long_gap_never_jumps(self):
        """A PC that slept, a minimized game: at most two seconds' worth is added."""
        for m in self.games():
            m.press(SET_10X)
            m.clock()
            before = m.epoch()
            m.ms += 8 * 3600 * 1000
            m.clock()
            self.assertEqual(before - m.epoch(), 8)

    def test_another_thread_reads_the_clock_only(self):
        for m in self.games():
            m.press(SET_10X)
            epoch, m.thread = m.epoch(), 0x9999
            m.run_for(5)
            self.assertEqual(m.epoch(), epoch)

    def test_the_wide_epoch_borrows(self):
        for m in self.games():
            if not m.t["wide"]:
                continue
            m.press(SET_10X)
            m.set_epoch((1 << 32) + 3)
            m.export("VvfpTimeControlsTick", 1000, 0)
            self.assertEqual(m.epoch(), (1 << 32) - 1)

    def test_the_tick_count_wrapping_is_no_gap(self):
        for m in self.games():
            m.ms = (1 << 32) - 3000
            m.press(SET_10X)
            self.assertAlmostEqual(m.run_for(10, 50), 50, delta=1)

    def test_fast_on_the_options_screen_means_fast(self):
        for m in self.games():
            m.stub(m.t["mouse"], lambda p: (0x5A, 0xC))
            slot = m.u32(m.t["vtable"] + 4)
            m.put32(m.dialog + m.t["x"], 100)
            m.put32(m.dialog + m.t["y"], 50)
            y = 50 + m.u32(m.t["fast_y"])
            self.assertTrue(0x100 < m.u32(m.t["fast_y"]) < 0x240, hex(m.u32(m.t["fast_y"])))
            for message, x, dy, left in ((2, 100 + 0x1B0, 5, 10), (1, 100 + 0x230, 5, 10), (3, 100 + 0x230, 5, 10),
                                         (2, 100 + 0x230, -9, 10), (2, 100 + 0x230, 5, 0)):
                m.press(SET_10X)
                self.assertEqual(m.call(slot, [message, x, y + dy], ecx=m.dialog), 0x5A)
                self.assertEqual(m.boost(), left, (message, x, dy))

    def test_other_messages_go_to_the_game(self):
        for m in self.games():
            seen = []
            m.stub(m.t["message"], lambda p: (seen.append((p.reg("ecx"), p.arg(0), p.arg(1))), (7, 8))[1])
            slot = m.u32(m.t["vtable"] + 12)
            for message, id_ in ((8, 2), (8, 4), (1, BUTTON_ID)):
                self.assertEqual(m.call(slot, [message, id_], ecx=m.dialog), 7)
                self.assertEqual(seen.pop(), (m.dialog, message, id_))

    def test_the_button_opens_the_window_once_for_a_double_click(self):
        for m in self.games():
            opened = []
            m.api_handlers["GetForegroundWindow"] = lambda p: (0x77, 0)
            m.api_handlers["GetWindowThreadProcessId"] = lambda p: (p.thread, 8)
            m.api_handlers["DialogBoxIndirectParamW"] = lambda p: (opened.append(p.arg(2)), (2, 20))[1]
            slot = m.u32(m.t["vtable"] + 12)
            for wait, count in ((0, 1), (100, 1), (400, 2), (499, 2), (1, 3)):
                m.ms += wait
                self.assertEqual(m.call(slot, [8, BUTTON_ID], ecx=m.dialog), 1)
                self.assertEqual(opened, [0x77] * count, wait)

    def test_the_button_is_made_beside_done(self):
        for m in self.games():
            t, made = m.t, []
            table, done, inner = m.alloc(0x40), m.alloc(0x14), m.alloc(0x40)
            size = m.alloc(0x10)
            m.stub(size, lambda p: (129, 0))
            m.put32(table + 12, size)
            m.put32(done, table)
            m.put32(done + 0x10, inner)
            m.put32(inner + 8, 300)
            m.put32(inner + 12, 440)
            strings = m.alloc(0x10)
            m.put32(strings, 0x5151)
            m.put32(m.dialog + t["strings"], strings)
            m.stub(t["make"], lambda p: (p.alloc(p.arg(0)), 0))
            if t["images"]:
                m.stub(t["images"], lambda p: (0x7700, 0))
                m.stub(t["image"], lambda p: (0x8800 + p.arg(0), 4))
            m.stub(t["button"], lambda p: (made.append(tuple(p.arg(i) for i in range(6))), (p.reg("ecx"), 0x18))[1])
            m.stub(t["label"], lambda p: (made.append((p.cstring(p.arg(0)), p.arg(4))), (0, 0x14))[1])
            m.stub(t["attach"], lambda p: (made.append(("attach", p.reg("ecx"), p.arg(0))), (0, 4))[1])
            esp = 0x0FEF0000
            m.put32(esp, done)
            m.set_reg("esp", esp)
            m.set_reg("ecx", m.dialog)
            m.run(t["done_call"], t["done_call"] + 5)
            self.assertEqual(m.reg("esp"), esp + 4)             # the call popped Done, as the stock one does
            self.assertEqual(made[0], ("attach", m.dialog, done))
            id_, picture, x, y, parent, zero = made[1]
            self.assertEqual((id_, x, y, parent, zero), (BUTTON_ID, 300 + 129 + 14, 440, m.dialog, 0))
            if t["images"]:
                self.assertEqual(picture, 0x8800 + t["image_id"])
            else:
                self.assertEqual(m.cstring(picture), "main_wide_button2.png" if m.game == 1 else "popup_button1.png")
            self.assertEqual(made[2], ("Time Controls", 0x5151))
            self.assertEqual(made[3][:2], ("attach", m.dialog))
            self.assertEqual(len(made), 4)


class TheRow(unittest.TestCase):
    def test_the_rows(self):
        import hashlib
        digest = hashlib.sha256(DLL.read_bytes()).hexdigest().upper()
        public = {p.id: p for p in patcher.load_public_fun_patches()}
        for game in GAMES:
            path = ROOT / "data" / f"{build.row_id(game)}_feature.json"
            self.assertEqual(json.loads(path.read_text("utf-8")), build.row(game, digest))
            self.assertEqual(public[build.row_id(game)].name, "Time Controls")
        self.assertEqual(patcher.STARTUP_LOADER_COMPANIONS_4.index(build.DLL_NAME), 2)

    def test_defaults(self):
        from vv_fun_patcher_gui import default_fun_patch_selection, owners_default_fun_patch_selection
        for game in GAMES:
            row = build.row_id(game)
            self.assertEqual((default_fun_patch_selection(row), owners_default_fun_patch_selection(row)), (True, True))

    def test_registered_bundled_documented(self):
        release = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        how = (ROOT / "How to Use.txt").read_text(encoding="utf-8")
        log = (ROOT / "docs" / "transparency-log.md").read_text(encoding="utf-8")
        self.assertIn(f'"assets/time_controls/{build.DLL_NAME}"', release)
        self.assertIn(build.DESCRIPTION, readme)
        self.assertIn("TIME CONTROLS", how)
        for game in GAMES:
            self.assertIn(f'"data/{build.row_id(game)}_feature.json"', release)
            self.assertIn(f"- Patch ID: `{build.row_id(game)}`", readme)
            self.assertIn(f"#### Time Controls (`{build.row_id(game)}`)", log)

    def test_the_label_fits_the_stone(self):
        import vv_font_glyphs as glyphs
        for game, stone in ((1, 129), (2, 140), (3, 140), (4, 140), (5, 140)):    # the stone as drawn, frame included
            font = "ldwarialbold"
            width = {e[0]: e[3] - e[1] for e in glyphs.entries(f"vv{game}", font)}
            self.assertLessEqual(sum(width[ord(c)] for c in "Time Controls"), stone - 6, game)


if __name__ == "__main__":
    unittest.main()
