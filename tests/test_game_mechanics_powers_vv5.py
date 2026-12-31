"""The VV5 God powers group (src/vv_game_mechanics_powers_vv5.py): its table matches the stock exe, and it shows."""
from __future__ import annotations

import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_game_mechanics as gm  # noqa: E402
import vv_game_mechanics_powers_vv5 as powers  # noqa: E402

STOCK = ROOT / "inputs" / "vv5-stock-copy" / "Virtual Villagers - New Believers.exe"
BASE = 0x400000


def _image():
    try:
        import pefile
    except ImportError:
        return None
    if not STOCK.exists():
        return None
    return pefile.PE(str(STOCK)).get_memory_mapped_image()


class GodPowers(unittest.TestCase):
    def test_group_is_shown_in_order(self) -> None:
        facts = gm.general(5)
        mine = [f for f in facts if f.group == powers.POWERS]
        self.assertTrue(mine)
        self.assertIn(powers.POWERS, gm.GROUPS)
        text = " ".join(f.text for f in mine)
        for name, cost, _ in powers.TABLE:
            self.assertIn(f"{name} ({cost}):", text)
        self.assertIn("Spirituality", text)
        self.assertNotIn("belief", text.lower())
        # Stock vs patched, its own line (the owner, 2026-10-27): CODE, from the patcher's catalog; Revive names 256.
        patched = [f for f in mine if f.text == powers.PATCHED]
        self.assertEqual(len(patched), 1)
        self.assertEqual(patched[0].verified, gm.CODE)
        self.assertIn("256 Villagers (Experimental)", gm.feature_name("vv5_population_256"))

    def test_spirituality_faith_gain_is_exact(self) -> None:
        # rand() % 100 < 10, 20 or 30 over 32,768 values: 3,280, 6,560, 9,840 (the Faith page's figures).
        line = next(s for s in powers.SPIRITUALITY if s.startswith("Faith:"))
        self.assertIn("gains 1 Faith 10.01%, 20.02% or 30.03% of the time at level 1, 2 or 3", line)
        sys.path.insert(0, str(ROOT / "tests"))
        import island_event_exe as exe
        if not exe.available(5):
            self.skipTest("the stock New Believers exe or capstone/pefile is absent")
        code = exe.exe(5)
        for at, threshold in ((0x468155, 0xA), (0x468146, 0x14), (0x468137, 0x1E)):
            self.assertEqual(code.instruction(at), f"cmp eax, {threshold:#x}")
            self.assertEqual(code.instruction(at - 0xA), "push 0x64")              # rand(100)
        self.assertEqual(code.instruction(0x468158), "jge 0x46815d")             # below: +1 Faith
        self.assertEqual(code.instruction(0x403678), "idiv esi")                 # rand(n) is rand() % n

    def test_only_revive_is_touched_by_a_patch(self) -> None:
        """No row of the patcher's catalog names a God Power, its handler, table or costs, or Divine Energy, except
        Revive's (the game's Reanimate) record rows -- what the "Stock or patched" line says."""
        import json

        def strings(node):
            if isinstance(node, dict):
                for value in node.values():
                    yield from strings(value)
            elif isinstance(node, list):
                for value in node:
                    yield from strings(value)
            elif isinstance(node, str):
                yield node
        # Sunshine, Tempest, Time Warp and Grant Youth are also the names of Origins upgrades and island events.
        words = [name for name, _, _ in powers.TABLE
                 if name not in ("Revive", "Sunshine", "Tempest", "Time Warp", "Grant Youth")]
        words += ["0x422EB0", "0x4234A0", "0x498840", "0x4CA000", "Divine Energy", "Spell"]
        # Rows that name a power or Divine Energy without changing any power's cost, range, duration, odds or
        # targets (what PATCHED says); each is described on its own Game Mechanics line, so a new row still fails.
        around_the_powers = {
            # the stock +1 Divine Energy step for polishing the statue (10e99038a; Puzzles: The Tribute Statue)
            "vv5_fix_vanilla_bugs",
            # the per-year Faith and Divine Energy follow the age multiplier (the 0.1-10x sliders)
            "vv5_age_speed",
            # what a believer's drop does under the Fog of Doom's thick fog (Faith: vv_game_mechanics_faith_vv5)
            "vv5_fog_of_doom_every_heathen_listens", "vv5_fog_of_doom_no_restrictions",
            # a 1 in 10 chance of +1 Divine Energy (and Faith) on each Devotion check, through the stock adder up to the
            # cap; no power's cost, range or effect changes (Faith: vv_game_mechanics_faith_vv5)
            "vv5_devotion_builds_faith",
            # the Divine Energy cap is no longer held at 1,000; no power's cost, range or effect changes (Tech points
            # and effects: vv_game_mechanics_vv5.energy_cap_line)
            "vv5_max_divine_energy_increases",
            # the cap stretched by the slider (the owner, 2026-12-12); the powers' costs and effects are the game's own
            # (vv_game_mechanics_vv5.energy_cap_line)
            "vv5_adjustable_max_divine_energy",
            # the believers' Divine Energy earnings times the 0.1-10x slider (the owner, 2026-11-25); the costs and the
            # cap are the game's own (Divine Energy's own entry: vv_game_mechanics_items_vv5)
            "vv5_divine_energy_gain",
            # the weather's own changes divided by the 0.1-10x slider (the owner, 2026-11-25: "Leave powers alone"):
            # Sunshine's and Tempest's calls of the setter (0x41F32C, 0x4230C7) are never touched, so their weather
            # lasts as in the normal game (tests/test_new_sliders.py WeatherFrequency); its words name them
            "vv5_weather_frequency",
            # a drop on the unfinished statue starts the game's own Honoring half the time (the owner, 2026-11-27);
            # its words name the Divine Energy that Honoring earns, but no power's cost, range or effect changes
            # (Tribute Statue entry: vv_game_mechanics_items_vv5)
            "vv5_unfinished_statue_drops_honor",
            # a Tech screen button refills Divine Energy to its cap for 2,000 tech points (the owner, 2026-12-07); no
            # power's cost, range or effect changes (its own God powers line: powers.recharge_line, tested below)
            powers.RECHARGE,
            # builders may polish the finished statue (the owner, 2026-12-07); its words name the +1 Divine Energy
            # that Fix Vanilla Bugs already gives each polish (work event 40), but no power's cost, range or effect
            # changes (Tribute Statue entry: vv_game_mechanics_items_vv5)
            "vv5_polish_finished_statue",
            # the Earthquake no longer skips a later Heathen Chief (the owner, 2026-12-31): the one change of a power's
            # targets; told on its own line under Earthquake (tested below)
            *powers.QUAKE_PATCHES,
        }
        data = ROOT / "data"
        catalog = [(row.get("id"), row) for row in json.loads((data / "builds.json").read_text(encoding="utf-8"))
                   ["fun_patches"]]
        catalog += [(json.loads(p.read_text(encoding="utf-8")).get("id"), json.loads(p.read_text(encoding="utf-8")))
                    for p in sorted(data.glob("vv5_*_feature.json"))]
        for patch_id, record in catalog:
            for row in strings(record):
                if row.endswith(".cieg"):
                    continue    # an island event file's name (sss043_spell_worked.cieg): a story, not a God Power
                for word in words:
                    if word.lower() not in row.lower() or patch_id in around_the_powers:
                        continue
                    self.assertIn("Reanimate", row, f"{patch_id}: {word}: {row[:160]}")
        self.assertIn("no patch changes a power's cost, range, duration or odds", powers.PATCHED)
        self.assertIn("The Earthquake alone reaches more villagers", powers.PATCHED)
        quake = " ".join(str(s) for e in powers.EFFECTS if e[0] == 10 for s in e[2])
        for patch_id in powers.QUAKE_PATCHES:
            self.assertIn(gm.feature_name(patch_id), quake)

    def test_recharge_god_powers_is_on_the_page(self) -> None:
        """Recharge God Powers refills the Divine Energy the powers spend: its own line, where the powers are."""
        name = gm.feature_name(powers.RECHARGE)
        self.assertEqual(name, "Recharge God Powers")
        mine = [f for f in gm.general(5) if f.group == powers.POWERS]
        line = next(f for f in mine if name in f.text)
        self.assertEqual(line.verified, gm.CODE)
        for words in ("2,000 tech points", "fills Divine Energy right up to the cap", "nothing is taken",
                      "The powers' costs, ranges and effects stay the same"):
            self.assertIn(words, powers.recharge_line(True))
        self.assertIn("(in this game)", powers.recharge_line(True))
        self.assertIn(gm.UNTOLD, powers.recharge_line(None))
        self.assertIn("not in this game", powers.recharge_line(False))
        self.assertNotIn("2,000", powers.recharge_line(False))
        self.assertNotIn("Refill", powers.recharge_line(True) + powers.recharge_line(False))
        self.assertIn('a "Recharge God Powers" button', powers.recharge_line(True))
        self.assertIn("OK/Cancel box", powers.recharge_line(True))
        # Free with Story / Cheat Upgrades (the owner, 2026-12-11): the dependency is stated in every case.
        story = '"Story / Cheat Upgrades" is on and "Story / Cheat Upgrades cost Tech Points" is off'
        self.assertIn(f"0 when {story}", powers.recharge_line(True))
        self.assertIn(f"0 when {story}: not so in this game", powers.recharge_line(True, False))
        self.assertIn(f"It costs 0 tech points in this game, because {story}", powers.recharge_line(True, True))

        class Village:
            def __init__(self, **has):
                self.ids = has

            def has(self, feature_id):
                return self.ids.get(feature_id)

        for story_on, charges, free in ((True, False, True), (True, True, False), (False, None, False),
                                        (None, None, None), (True, None, None), (None, True, False)):
            with self.subTest(story=story_on, charges=charges):
                v = Village(**{powers.STORY: story_on, powers.STORY_CHARGES: charges})
                self.assertIs(powers.recharge_free(v), free)
        row = json.loads((ROOT / "data" / f"{powers.RECHARGE}_feature.json").read_text(encoding="utf-8"))
        self.assertIn('**Costs 0 tech points when "Story / Cheat Upgrades" is on and "Story / Cheat Upgrades cost '
                      'Tech Points" is off**', row["description"])
        row = json.loads((ROOT / "data" / f"{powers.RECHARGE}_feature.json").read_text(encoding="utf-8"))
        self.assertIn(f"{powers.RECHARGE_PRICE:,} tech points", row["description"])

    def test_table_matches_the_stock_exe(self) -> None:
        img = _image()
        if img is None:
            self.skipTest("the stock VV5 exe (inputs/vv5-stock-copy) or pefile is missing")
        costs = struct.unpack_from("<11i", img, 0x498840 - BASE)
        self.assertEqual(costs, tuple(cost for _, cost, _ in powers.TABLE))
        for name, _, hint in powers.TABLE:
            self.assertIn(hint.encode("latin1"), img)
        # the ranges in pixels the lines quote: Bees 150, Lightning 300, Hand of Bloom 104 (table +0x08)
        ranges = [struct.unpack_from("<i", img, 0x4CA008 - BASE + 24 * k)[0] for k in range(11)]
        self.assertEqual((ranges[1], ranges[3], ranges[4]), (150, 300, 104))
        # the spells' own timers: Butterflies 126 s, Fog 120,000 ms, Time Warp 300,000 ms, Revive 4,000 ms,
        # Earthquake 10,000 ms, the fire 72,000 game-clock seconds, the Pain Totem window 75 s
        for at, value in ((0x422A4F, b"\x83\xc0\x7e"), (0x41FBAB + 2, struct.pack("<I", 120_000)),
                          (0x41FC9B + 2, struct.pack("<I", 300_000)), (0x42009F + 2, struct.pack("<I", 4_000)),
                          (0x41F832 + 2, struct.pack("<I", 10_000)), (0x439097 + 1, struct.pack("<I", 72_000)),
                          (0x43A0CF + 2, b"\x4b")):
            self.assertEqual(bytes(img[at - BASE:at - BASE + len(value)]), value, hex(at))

    def _effect(self, name: str) -> str:
        index = [n for n, _, _ in powers.TABLE].index(name)
        _, text, subs = next(e for e in powers.EFFECTS if e[0] == index)
        return " ".join([text] + [s[0] if isinstance(s, tuple) else s for s in subs])

    def test_time_warp_factor(self) -> None:
        """The owner (2026-11-06): by what units and how much Time Warp speeds a villager up.  The factor +0x1CC8 is
        10 (0x41FC4E), the age credit doubles it (0x470051: add edi, edi) and pays floor(whole minutes x 20 / speed)
        age units, emptying the count; the step loop (0x471EF9) and the action length divisor (0x4735AB) read it."""
        text = self._effect("Time Warp")
        per_minute = [20 // speed for speed in (3, 6, 10)]                 # Fast, Normal, Slow
        self.assertEqual(per_minute, [6, 3, 2])
        self.assertIn("6, 3 or 2 age units each real-life minute", text)
        self.assertIn("18, 18 or 20 times as fast", text)                   # vs 1 unit per 3, 6 or 10 minutes
        upfront = [20 * ((60 * speed - 1) // 60) // speed for speed in (3, 6, 10)]
        self.assertEqual(upfront, [13, 16, 18])
        low = [4 * m for m in per_minute]
        high = [u + 5 * m for u, m in zip(upfront, per_minute)]
        self.assertIn(f"{low[0]} to {high[0]}, {low[1]} to {high[1]} or {low[2]} to {high[2]} age units", text)
        self.assertIn("Waaay Too Much Sugar", text)
        img = _image()
        if img is None:
            self.skipTest("the stock VV5 exe (inputs/vv5-stock-copy) or pefile is missing")
        for at, value in ((0x41FC4E, bytes.fromhex("c780c81c00000a000000")), (0x470051, b"\x03\xff"),
                          (0x471EF9, bytes.fromhex("39b7c81c0000")), (0x4735AB, bytes.fromhex("f7b1c81c0000")),
                          (0x41FCB3 + 6, b"\x01")):
            self.assertEqual(bytes(img[at - BASE:at - BASE + len(value)]), value, hex(at))
        self.assertIn(b"You used time warp on a child\0", img)

    def test_time_warp_very_old_ages(self) -> None:
        """The owner (2026-11-10/11): a known quirk of the normal game, left as it is -- Time Warp on an elderly
        villager can leave their age at death listed at extremely high ages (about 145).  The code shows the jump
        (shown age paid at once, old age rolled per processed birthday); how the normal game reaches 145 stays
        UNCONFIRMED (the factor +0x1CC8 is not saved and is reset before a load; the spells' timers run before the
        ageing; reopening pays at most 86,400 s at factor 1).  The patcher's Origins Time Warp and time skip multiply
        the years by the doubled factor (20 while warped): a plain fact, nothing changed."""
        index = [n for n, _, _ in powers.TABLE].index("Time Warp")
        subs = next(e for e in powers.EFFECTS if e[0] == index)[2]
        quirk = next(s for s in subs if isinstance(s, tuple) and "known quirk" in s[0])
        self.assertEqual(quirk[1], gm.OWNER)
        self.assertIn("left as it is", quirk[0])
        self.assertIn("about 145 years", quirk[0])
        how = next(s for s in subs if isinstance(s, tuple) and "not settled" in s[0])
        self.assertIs(how[1], False)                                          # UNCONFIRMED
        text = self._effect("Time Warp")
        self.assertIn("the Details screen and the grave keep the jumped age", text)
        units = [86_400 // 60 // speed for speed in (3, 6, 10)]              # reopening, factor 1
        self.assertEqual(units, [480, 240, 144])
        self.assertIn(f"{units[0] / 20:g}, {units[1] / 20:g} or {units[2] / 20:g} years", how[0])   # 24, 12 or 7.2
        warped = [years * 20 for years in gm.TIME_WARP_YEARS.values()]
        self.assertIn(f"{warped[0]}, {warped[1]} or {warped[2]} years for one Origins Time Warp", text)
        # The patcher's warp and time skip credit years x 20 x the doubled factor (native source, as built).
        source = (ROOT / "native" / "vv5_task9_origins" / "vv5_task9_origins.c").read_text(encoding="utf-8")
        self.assertIn("return rate > 1 ? rate + rate : rate;", source)
        self.assertIn("*(int *)(rec + VV5_TW_AGE_OFFSET) += units * rate;", source)
        self.assertIn("if (vv5_time_warp_apply(speed, step) <= 0) {", source)    # each time-skip step
        img = _image()
        if img is None:
            self.skipTest("the stock VV5 exe (inputs/vv5-stock-copy) or pefile is missing")

        def at(va: int, n: int) -> bytes:
            return bytes(img[va - BASE:va - BASE + n])

        def call(va: int) -> int:
            return va + 5 + struct.unpack_from("<i", img, va - BASE + 1)[0]
        # the record reset sets the factor to 1; the loader resets all 150 records, then copies the saved windows
        self.assertEqual(at(0x465207, 10), bytes.fromhex("c786c81c000001000000"))
        self.assertEqual((call(0x46FA32), call(0x46FA62)), (0x465100, 0x466B60))
        # writer and loader windows: +0x1B8C x 0x2A dwords, +0x1C34 x 0xA, +0x1C5C x 7 (none reaches +0x1CC8)
        for va, value in ((0x465278, "8d878c1b0000"), (0x465293, "8d87341c0000"), (0x4652AD, "8d875c1c0000"),
                          (0x466B6C, "8d8e8c1b0000"), (0x466B7E, "8d8e341c0000"), (0x466B90, "8d8e5c1c0000"),
                          (0x46F5C8, "b92a000000"), (0x475848, "b90a000000"), (0x475588, "b907000000")):
            self.assertEqual(at(va, len(value) // 2), bytes.fromhex(value), hex(va))
        self.assertLess(0x1C5C + 7 * 4, 0x1CC8)
        for start, end in ((0x465270, 0x465359), (0x466B60, 0x466C36)):              # writer, loader
            self.assertNotIn(b"\xc8\x1c\x00\x00", at(start, end - start), hex(start))
        # each update: the spells (their timers) at 0x44256E before the ageing at 0x4425C0
        self.assertEqual((call(0x44256E), call(0x4425C0)), (0x4203C0, 0x425E30))
        self.assertEqual(at(0x46FFAB, 5), b"\xb8" + struct.pack("<I", 86_400))

    def test_fog_of_doom_blinds_heathens(self) -> None:
        """The owner (2026-11-06): Heathens cannot see, chase or scare believers in the Fog of Doom.  The spell sets
        the fog's thickness to 4.0 (0x41FB51 -> 0x476250) and the believers' drawing value to 0.6 (0x41FB65); the
        Heathen's check (0x46E2E0) returns at once when 0x476260 finds the thickness at 2.0 or more."""
        text = self._effect("Fog of Doom")
        for words in ("do not see believers", "Chasing the intruder", "Running to safety",
                      "Running from the scary heathen", "0.6", "4 times as thick", "1 cast in 3 on Fast"):
            self.assertIn(words, text)
        img = _image()
        if img is None:
            self.skipTest("the stock VV5 exe (inputs/vv5-stock-copy) or pefile is missing")

        def f32(at):
            return struct.unpack_from("<f", img, at - BASE)[0]
        self.assertEqual((f32(0x49893C), round(f32(0x498938), 6), f32(0x4B8E90)), (4.0, 0.6, 2.0))
        self.assertEqual(struct.unpack_from("<I", img, 0x41FB51 + 2 - BASE)[0], 0x49893C)
        self.assertEqual(struct.unpack_from("<I", img, 0x476269 + 2 - BASE)[0], 0x4B8E90)
        call = struct.unpack_from("<i", img, 0x46E2E8 + 1 - BASE)[0] + 0x46E2E8 + 5
        self.assertEqual(call, 0x476260)
        # the fog's own weather change: 180 + rand(180) game-clock seconds; below 240 (2 minutes on Fast) 1 in 3
        self.assertEqual(bytes(img[0x4771B7 - BASE:0x4771B7 - BASE + 10]), bytes.fromhex("bfb4000000b868010000"))

    def test_earthquake_special_roles(self) -> None:
        """The owner (2026-11-06): name the six special roles the Earthquake skips (0x41F76B: role 12 to 17), as
        the game names them on a Heathen (0x443102: the jump table 0x443270 pushes say strings 0xD4-0xD9)."""
        text = self._effect("Earthquake")
        names = {12: "Heathen Doctor", 13: "Heathen Chief", 14: "Heathen Master Scientist",
                 15: "Heathen Master Builder", 16: "Heathen Master Farmer", 17: "Heathen Mommy"}
        for role, name in names.items():
            self.assertIn(f'{role} "{name}"', text)
        self.assertIn("Retired Chief", text)
        self.assertNotIn("loses some", text)
        img = _image()
        if img is None:
            self.skipTest("the stock VV5 exe (inputs/vv5-stock-copy) or pefile is missing")
        roles = [img[at - BASE] for at in range(0x41F773, 0x41F773 + 30, 5)]
        self.assertEqual(sorted(roles), list(names))
        targets = struct.unpack_from("<6I", img, 0x443270 - BASE)
        say = {0xD4: "Heathen Chief", 0xD5: "Heathen Master Builder", 0xD6: "Heathen Master Scientist",
               0xD7: "Heathen Master Farmer", 0xD8: "Heathen Doctor", 0xD9: "Heathen Mommy"}
        for role, target in zip(range(12, 18), targets):
            window = bytes(img[target - BASE:target - BASE + 8])
            at = window.index(b"\x68")                                    # push imm32
            self.assertEqual(say[struct.unpack_from("<I", window, at + 1)[0]], names[role], hex(target))
        for name in names.values():
            self.assertIn(name.encode() + b"\0", img)


if __name__ == "__main__":
    unittest.main()
