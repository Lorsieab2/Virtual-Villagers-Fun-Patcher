"""Game Mechanics' Vital statistics, Nursing and pregnancy, Villager timers and Village timers, all five games
(src/vv_game_mechanics_life.py and each game's module).

Every case starts from a committed real save (tests/fixtures/rename_tribe) and writes the fields under test into a
copy at the offsets the module reads (pregnancy, babies, sickness, age, faction, difficulty), so each line is
checked against values the test chose.
"""
from __future__ import annotations

import gzip
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_game_mechanics as gm  # noqa: E402
import vv_game_mechanics_life as life  # noqa: E402
import vv_last_names as ln  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "rename_tribe"
NOW = 1_790_000_000 + 3_000_000
SAVES = {1: "vv1-huttest-1", 2: "vv2-huttest-1", 3: "vv3-huttest-1", 4: "vv4-huttest-1", 5: "vv5-256-1"}


def fixture(game: int, name: str | None = None) -> bytearray:
    return bytearray(gzip.decompress((FIXTURES / f"{name or SAVES[game]}.ldw.gz").read_bytes()))


def entries(game: int, data: bytes) -> list[int]:
    return ln._entries(game, bytes(data))


def put(data: bytearray, at: int, value: int, byte: bool = False) -> None:
    if byte:
        data[at] = value
    else:
        struct.pack_into("<i", data, at, value)


def carry(game: int, data: bytearray, n: int, units_left: int, babies: int, lag: int = 0) -> str:
    """Make villager n (in the game's own order) a mother `units_left` age units from her babies' birth, the only
    one carrying."""
    lay = life.LAYOUTS[game]
    for other in entries(game, data):
        put(data, other + lay.conceived, 0)
    at = entries(game, data)[n]
    age = struct.unpack_from("<i", data, at + lay.age)[0]
    put(data, at + lay.processed, age - lag)
    put(data, at + lay.conceived, age - lag - life.BIRTH_UNITS + units_left)
    put(data, at + lay.babies, (0 if babies == 1 else babies) if lay.singles_unwritten else babies)
    put(data, at + {1: -0x20, 2: -0x2C}.get(game, -0x0C), 2 if game <= 2 else 1)      # a woman
    return ln._cstr(data, at, 0x18)


def page(test: unittest.TestCase, game: int, data: bytes, now: float = NOW, extra=None) -> list[gm.Fact]:
    import vv_tribe_rename
    base = next(item.base for item in vv_tribe_rename.GAMES if item.number == game)
    root = Path(tempfile.mkdtemp(prefix="gml"))
    test.addCleanup(shutil.rmtree, root, True)
    folder = root / base
    folder.mkdir()
    (folder / f"{base}1.ldw").write_bytes(bytes(data))
    if extra is not None:
        extra(folder)
    return gm.read(folder, game, 1, [], now=now)


def group(facts: list[gm.Fact], name: str) -> list[gm.Fact]:
    return [f for f in facts if f.group == name]


def texts(facts: list[gm.Fact], name: str) -> str:
    return "\n".join(f.text for f in group(facts, name))


class Order(unittest.TestCase):
    def test_vital_statistics_comes_first_in_every_game(self) -> None:
        for game in range(1, 6):
            with self.subTest(game=game):
                facts = page(self, game, fixture(game))
                self.assertEqual(facts[0].group, life.VITALS)
                names = [f.group for f in facts]
                for g in (life.VITALS, gm.SOURCES, life.NURSING, life.VILLAGER_TIMERS, life.VILLAGE_TIMERS):
                    self.assertIn(g, names)
                self.assertLess(names.index(gm.SOURCES), names.index(life.NURSING))
                order = [gm.GROUPS.index(f.group) for f in facts]
                self.assertEqual(order, sorted(order))
                self.assertLessEqual(len([f for f in group(facts, life.VITALS) if not f.sub]), 15)

    def test_the_general_page_shows_none_of_it(self) -> None:
        for game in range(1, 6):
            with self.subTest(game=game):
                groups = {f.group for f in gm.general(game, now=NOW)}
                self.assertFalse(groups & {life.VITALS, life.NURSING, life.VILLAGER_TIMERS, life.VILLAGE_TIMERS})

    def test_fact_due_is_optional(self) -> None:
        fact = gm.Fact("Other", "x")
        self.assertIsNone(fact.due)
        self.assertIsNone(fact.due_kind)


class Nursing(unittest.TestCase):
    def test_every_game_names_the_mother_and_her_babies(self) -> None:
        for game in range(1, 6):
            for babies, word in ((1, "1 baby"), (2, "twins"), (3, "triplets")):
                with self.subTest(game=game, babies=babies):
                    data = fixture(game)
                    _unpause(game, data)
                    name = carry(game, data, 0, 10, babies)
                    facts = page(self, game, data)
                    line = next(f for f in group(facts, life.NURSING) if f.text.startswith(name))
                    self.assertIn(f"{word}; 10 age units to go, born", line.text)
                    self.assertIsNotNone(line.due)
                    self.assertEqual(line.due_kind, "due")
                    soonest = next(f for f in group(facts, life.VITALS) if f.text.startswith("Soonest birth:"))
                    self.assertIn(name, soonest.text)

    def test_the_birth_moment_counts_from_the_last_save(self) -> None:
        """Unpaused, within the time away counted in full: the moment is the save's last moment plus the units."""
        import vv_game_mechanics_vv4 as vv4
        data = fixture(4)
        _unpause(4, data)
        struct.pack_into("<i", data, vv4.SPEED, 6)
        name = carry(4, data, 1, 20, 1)
        last = struct.unpack_from("<q", data, 8)[0] + struct.unpack_from("<i", data, vv4.LAST_TICK)[0]
        facts = page(self, 4, data, now=last + 60)
        line = next(f for f in group(facts, life.NURSING) if f.text.startswith(name))
        self.assertEqual(line.due, last + 20 * 360)

    def test_details_screen_minutes(self) -> None:
        for game, extra in ((1, 40), (3, 41), (4, 41), (5, 41)):
            with self.subTest(game=game):
                data = fixture(game)
                _unpause(game, data)
                carry(game, data, 0, 10, 1)
                speed = gm.speed_base(_speed(game, data))
                facts = page(self, game, data)
                shown = next(f for f in group(facts, life.NURSING) if "Nursing for:" in f.text)
                self.assertIn(f'"Nursing for: {(10 + extra - 41) * speed} min"', shown.text)
                self.assertTrue(shown.sub)

    def test_nursing_babies_count_as_eaters_to_plan_ahead(self) -> None:
        """The owner, 2026-12-04: "for planning ahead ... the food needed to sustain the village should be calculated
        as if all the villagers ate food" -- each nursing baby counts as one who eats in the food figures."""
        for game in range(1, 6):
            with self.subTest(game=game):
                data = fixture(game)
                _unpause(game, data)
                for other in entries(game, data):              # nobody carrying first
                    put(data, other + life.LAYOUTS[game].conceived, 0)
                before = page(self, game, bytes(data))
                carry(game, data, 0, 5, 3)
                after = page(self, game, data)
                count = lambda facts, start: next(f.text for f in group(facts, life.VITALS)  # noqa: E731
                                                  if f.text.startswith(start))
                pop_before = int(count(before, "Population for food: ").split()[3])
                pop_after = int(count(after, "Population for food: ").split()[3])
                self.assertEqual(pop_after, pop_before + 3)
                self.assertIn("3 nursing babies; nursing babies do not eat", count(after, "Population for food: "))
                eaten = lambda facts: count(facts, "Food eaten: ")  # noqa: E731
                self.assertNotEqual(eaten(after), eaten(before))
                self.assertIn("3 babies on the way", count(after, "Population: "))

    def test_nobody_carrying(self) -> None:
        data = fixture(3)
        facts = page(self, 3, data)
        self.assertIn("Nobody is carrying a baby now.", texts(facts, life.NURSING))
        self.assertIn("Soonest birth: nobody is carrying a baby.", texts(facts, life.VITALS))


class Timers(unittest.TestCase):
    def test_children_grow_up(self) -> None:
        for game in range(1, 6):
            with self.subTest(game=game):
                data = fixture(game)
                _unpause(game, data)
                at = entries(game, data)[0]
                lay = life.LAYOUTS[game]
                put(data, at + lay.age, 14 * 20 - 3)
                put(data, at + lay.processed, 14 * 20 - 3)
                name = ln._cstr(data, at, 0x18)
                facts = page(self, game, data)
                line = next(f for f in group(facts, life.VILLAGER_TIMERS) if f.text.startswith(name + ", 13"))
                self.assertIn("turns 14", line.text)
                self.assertTrue(line.sub)

    def test_the_sick_are_listed_with_their_health(self) -> None:
        for game in range(1, 6):
            with self.subTest(game=game):
                data = fixture(game)
                at = entries(game, data)[0]
                lay = life.LAYOUTS[game]
                put(data, at + lay.sick, 1, lay.sick_byte)
                put(data, at + lay.health, 33)
                name = ln._cstr(data, at, 0x18)
                facts = page(self, game, data)
                line = next(f for f in group(facts, life.VILLAGER_TIMERS) if f.text.startswith(name + ": 33 health"))
                self.assertIn("(an estimate)", line.text)

    def test_the_golden_child(self) -> None:
        data = fixture(1)
        at = entries(1, data)[0]
        put(data, at + life.VV1_FAMILY, life.GOLDEN_FAMILY)
        name = ln._cstr(data, at, 0x18)
        facts = page(self, 1, data)
        self.assertIn(f"{name} is the Golden Child: always 5 villager years old", texts(facts, life.VILLAGER_TIMERS))
        self.assertIn("the Golden Child never eats", texts(facts, life.VITALS))

    def test_the_next_natural_island_event_has_a_countdown(self) -> None:
        for game in range(1, 6):
            with self.subTest(game=game):
                data = fixture(game)
                _unpause(game, data)
                facts = page(self, game, data)
                line = next(f for f in group(facts, life.VILLAGE_TIMERS) if f.text.startswith("Next natural island event:"))
                self.assertEqual(line.due_kind, "next")
                # The one full copy: Island events points to it, and Vital statistics no longer repeats it.
                self.assertFalse([f for f in facts if f.text.startswith("Next island event:")])
                self.assertNotIn("Next natural island event:", texts(facts, life.VITALS))
                self.assertIn("When the next natural island event comes: under Village timers.",
                              texts(facts, "Island events"))

    def queued(self, *, same_village: bool, bought_after_save: bool) -> list[gm.Fact]:
        """The Secret City's page with a Pick Island Event in the patcher's queued purchases file, its roster
        this village's or another's, bought before or after the save was last written."""
        import os
        data = fixture(3)

        def queue(folder: Path) -> None:
            path = folder / "Virtual Villagers Fun Patcher Data" / "Paid Purchases"
            path.mkdir(parents=True)
            body = bytearray(life.STORY_WHEN + 64)
            struct.pack_into("<4I", body, 0, life.STORY_MAGIC, 1, 3, 1)
            roster = [life.title_identity(3, bytes(data), at) for at in ln._entries(3, bytes(data), bodies=True)]
            if not same_village:
                roster = [(v * 7 + 1) & 0xFFFFFFFF or 1 for v in roster]
            struct.pack_into(f"<{len(roster)}I", body, life.STORY_ROSTER, *roster)
            struct.pack_into("<I", body, life.STORY_HAVE, life.SQ_PICK)
            save = folder / next(p.name for p in folder.glob("*.ldw"))
            os.utime(save, (1_790_000_000, 1_790_000_000))
            bought = 1_790_000_000 + (600 if bought_after_save else -600)
            struct.pack_into("<Q", body, life.STORY_WHEN, (bought + life.FILETIME_UNIX) * 10_000_000)
            (path / "Virtual Villagers 3 Story Purchases - Save 1.dat").write_bytes(bytes(body))
        return page(self, 3, data, extra=queue)

    def test_a_valid_queued_purchased_event_only_delays_the_natural_one(self) -> None:
        facts = self.queued(same_village=True, bought_after_save=False)
        timers = texts(facts, life.VILLAGE_TIMERS)
        self.assertIn("A purchased island event is pending and delays the natural one", timers)
        self.assertNotIn("Next natural island event:", timers)
        self.assertNotIn("Pick", timers)                       # never listed
        self.assertNotIn("island event", texts(facts, life.VITALS))       # given once, under Village timers

    def test_another_villages_or_an_unpaid_purchase_does_not_count(self) -> None:
        for same, after in ((False, False), (True, True)):
            with self.subTest(same_village=same, bought_after_save=after):
                facts = self.queued(same_village=same, bought_after_save=after)
                timers = texts(facts, life.VILLAGE_TIMERS)
                self.assertNotIn("purchased island event is pending", timers)
                line = next(f for f in group(facts, life.VILLAGE_TIMERS)
                            if f.text.startswith("Next natural island event:"))
                self.assertNotIn("purchased", line.text)

    def test_the_soonest_birth_counts_the_catch_up(self) -> None:
        """10 units left with no time away to work off comes after 15 left of which 20 are already counted (worked
        off in the first update after loading: the whole catch-up runs in one update)."""
        import vv_game_mechanics_vv4 as vv4
        data = fixture(4)
        struct.pack_into("<i", data, vv4.SPEED, 6)
        lay = life.LAYOUTS[4]
        first, second = entries(4, data)[:2]
        for other in entries(4, data):
            put(data, other + lay.conceived, 0)
        for at, left, lag in ((first, 10, 0), (second, 15, 20)):
            age = struct.unpack_from("<i", data, at + lay.age)[0]
            put(data, at + lay.processed, age - lag)
            put(data, at + lay.conceived, age - lag - life.BIRTH_UNITS + left)
            put(data, at + lay.babies, 1)
            put(data, at - 0x0C, 1)
        last = struct.unpack_from("<q", data, 8)[0] + struct.unpack_from("<i", data, vv4.LAST_TICK)[0]
        facts = page(self, 4, data, now=last + 1)
        later = ln._cstr(data, second, 0x18)
        soonest = next(f for f in group(facts, life.VITALS) if f.text.startswith("Soonest birth:"))
        self.assertIn(later, soonest.text)
        self.assertIn("as soon as the village is next played: the catch-up works off", soonest.text)
        mothers = [f.text for f in group(facts, life.NURSING) if " age units to go" in f.text]
        self.assertTrue(mothers[0].startswith(later))

    def test_puzzles_under_way(self) -> None:
        import vv_game_mechanics_vv3 as vv3
        data = fixture(3)
        struct.pack_into("<i", data, 12 + vv3.PUZZLES + 4 + 8 * 6, 900)          # The Ruins, 900 of 1800
        facts = page(self, 3, data)
        self.assertIn("The Ruins 900 of 1800", texts(facts, life.VILLAGE_TIMERS))


class Vitals(unittest.TestCase):
    def test_difficulty_is_read_and_used(self) -> None:
        for game in range(1, 6):
            for level, name, per_unit in ((0, "Easy", "2"), (2, "Hard", "3.52")):
                with self.subTest(game=game, level=level):
                    data = fixture(game)
                    struct.pack_into("<i", data, life.DIFFICULTY_AT[game], level)
                    facts = page(self, game, data)
                    vitals = texts(facts, life.VITALS)
                    self.assertIn(f"difficulty {name}.", vitals)
                    self.assertIn(f"That is {per_unit} food a villager each age unit now", vitals)

    def test_medium_eats_more_only_above_its_threshold(self) -> None:
        import vv_game_mechanics_vv4 as vv4
        data = fixture(4)
        struct.pack_into("<i", data, life.DIFFICULTY_AT[4], 1)
        for food, per_unit in ((7_999, "2"), (8_000, "3.52")):
            with self.subTest(food=food):
                struct.pack_into("<i", data, vv4.FOOD, food)
                self.assertIn(f"That is {per_unit} food a villager", texts(page(self, 4, data), life.VITALS))

    def test_estimates_are_marked(self) -> None:
        for game in range(1, 6):
            with self.subTest(game=game):
                facts = page(self, game, fixture(game))
                head = next(f for f in group(facts, life.VITALS) if f.text.startswith("Food estimates"))
                self.assertIn("estimates, not the game's own figures", head.text)
                self.assertFalse(head.confirmed)
                for start in ("Food eaten:", "Sustainable population", "Storage alone, with nothing picked, lasts",
                              "Food needed for 100% health over 8 real-life hours", "Food needed for 100% health over 24 real-life hours"):
                    line = next(f for f in group(facts, life.VITALS) if f.text.startswith(start))
                    self.assertTrue(line.sub)
                    self.assertFalse(line.confirmed, start)

    def test_speed_difficulty_and_time_away_are_named(self) -> None:
        for game in range(1, 6):
            with self.subTest(game=game):
                facts = page(self, game, fixture(game))
                first = next(f for f in facts if f.text.startswith("Speed "))
                self.assertRegex(first.text, r"^Speed (Fast|Normal|Slow)")
                self.assertIn("difficulty", first.text)
                # The time away is its own line (the owner, 2026-11-19: hours since the save was played).
                away = next(f for f in facts if f.text.startswith("Time since save was last played: "))
                self.assertIn("would count if it were played now", away.text)
                self.assertTrue(any(f.text.startswith("Time since save was created: ") for f in facts))

    def test_closed_game_estimates(self) -> None:
        for game in range(1, 6):
            with self.subTest(game=game):
                data = fixture(game)
                _unpause(game, data)
                vitals = texts(page(self, game, data), life.VITALS)
                self.assertIn("Closed for 8 real-life hours:", vitals)
                self.assertIn("Closed for 24 real-life hours:", vitals)

    @staticmethod
    def refilling(game: int) -> bytearray:
        """The game's fixture, unpaused at Normal speed, with a source that refills and has room."""
        import vv_game_mechanics_vv1 as vv1
        import vv_game_mechanics_vv2 as vv2
        import vv_game_mechanics_vv3 as vv3
        import vv_game_mechanics_vv4 as vv4
        import vv_game_mechanics_vv5 as vv5
        data = fixture(game)
        _unpause(game, data)
        at, _value = __import__("vv_save_backup").save_speed(game, bytes(data))
        struct.pack_into("<i", data, at, 6)
        if game == 1:
            struct.pack_into("<i", data, vv1.BUSH, 50)
        elif game == 2:
            struct.pack_into("<i", data, vv2.COCONUTS + vv2.S, 0)
        elif game == 3:
            struct.pack_into("<i", data, 12 + vv3.PUZZLES + 4 + 8 * vv3.BEE_HIVE, 1)
            struct.pack_into("<i", data, 12 + vv3.HONEY + 8, 0)
        elif game == 4:
            struct.pack_into("<i", data, vv4.BERRIES, 0)
        else:
            struct.pack_into("<i", data, vv5.NONI, 0)
        return data

    def test_every_food_figure_is_net_of_the_refills(self) -> None:
        """The owner, 2026-10-24: count the food the sources refill in every food figure, all five games."""
        number = r"([\d,]+)"
        for game in range(1, 6):
            with self.subTest(game=game):
                vitals = texts(page(self, game, self.refilling(game)), life.VITALS)
                import re
                n = lambda s: int(s.replace(",", ""))  # noqa: E731
                m = re.search(rf"Food eaten: about {number} per real-life hour; refilled on the sources about {number} per "
                              r"real-life hour; net change about ([+-][\d,]+) per real-life hour\.", vitals)
                self.assertIsNotNone(m, vitals)
                eaten, refilled, net = n(m.group(1)), n(m.group(2)), int(m.group(3).replace(",", ""))
                self.assertGreater(refilled, 0)
                self.assertLessEqual(abs(net - (refilled - eaten)), 1)
                m = re.search(rf"over 8 real-life hours of play on \w+ speed: about {number} from storage, which holds "
                              rf"[\d,]+ \([^)]*\)\. That is about {number} in all \(the eating, plus staying above "
                              rf"{number}\), less the {number} the sources refill in that time and the {number} already "
                              r"on them\.", vitals)
                self.assertIsNotNone(m, vitals)
                need, gross, _low, credit, on = (n(m.group(k)) for k in range(1, 6))
                self.assertLessEqual(abs(credit - 8 * refilled), 8)
                self.assertLessEqual(abs(need - max(0, gross - credit - on)), 2)
                self.assertIn("they count here once farmers pick them", vitals)
                self.assertRegex(vitals, r"Closed for 24 real-life hours: net change about [+-][\d,]+ food once the "
                                         r"refills are picked\. .*about [\d,]+ on the sources \(each stops at its limit\)")
                self.assertRegex(vitals, r"To fill the gap of about [\d,]+ food per real-life hour|The refills cover the eating")

    def fill(self, facts, name: str) -> gm.Fact:
        return next(f for f in group(facts, "Refills") if f.text.startswith(name + ", time to full: "))

    def check_fill(self, game: int, data: bytes, name: str, refills: int, next_at: float, interval: float) -> None:
        facts = page(self, game, data)
        line = self.fill(facts, name)
        self.assertIn(f"({refills} refill{'s' if refills != 1 else ''})", line.text)
        self.assertTrue(line.text.endswith("with nobody picking."), line.text)
        self.assertIn(gm.when(next_at + (refills - 1) * interval), line.text)
        expected = next_at + (refills - 1) * interval
        if expected > NOW:
            self.assertEqual(line.due, expected)
            self.assertEqual(line.due_kind, "refill")
            self.assertIn(gm.when(expected), line.text)
        vital = next(f for f in group(facts, life.VITALS) if f.sub and f.text.startswith(name + ": "))
        self.assertIn("with nobody picking", vital.text)
        empty = facts[facts.index(line) + 1]
        self.assertTrue(empty.sub and empty.text.startswith("From empty to full: "), empty.text)

    def test_time_to_full_by_the_games_own_refill_steps(self) -> None:
        """The owner, 2026-10-24: each refilling source's time from now to full with nobody picking -- the refills
        still needed (the room over one refill, rounded up), one interval apart from the next due one."""
        import vv_game_mechanics_vv1 as vv1
        import vv_game_mechanics_vv2 as vv2
        import vv_game_mechanics_vv4 as vv4
        import vv_game_mechanics_vv5 as vv5
        with self.subTest(game=1):
            data = self.refilling(1)
            struct.pack_into("<i", data, vv1.LEVELS + 8 * vv1.FARMING, 2)
            struct.pack_into("<i", data, vv1.FIELD, 0)
            epoch = struct.unpack_from("<I", data, 4)[0]
            self.check_fill(1, data, "Crop field", 1, epoch + struct.unpack_from("<i", data, vv1.REGROW)[0], 40 * 360)
            self.assertIn("Berry bush, time to full: has no limit, so it never fills up.",
                          texts(page(self, 1, data), "Refills"))
        with self.subTest(game=2):
            data = self.refilling(2)
            base = struct.unpack_from("<I", data, 4)[0]
            self.check_fill(2, data, "Coconuts", 50, base + struct.unpack_from("<i", data, vv2.REGROW + vv2.S)[0],
                            40 * 360)
            self.assertIn("Fish, time to full: does not refill.", texts(page(self, 2, data), "Refills"))
        with self.subTest(game=4):
            data = self.refilling(4)
            struct.pack_into("<i", data, vv4.BERRIES, 990)
            base = struct.unpack_from("<q", data, 8)[0]
            self.check_fill(4, data, "Blackberries", 5, base + struct.unpack_from("<i", data, vv4.NEXT_TICK)[0], 360)
        with self.subTest(game=5):
            data = self.refilling(5)
            struct.pack_into("<i", data, vv5.NONI, 995)
            base = struct.unpack_from("<q", data, 8)[0]
            self.check_fill(5, data, "Noni bushes", 3, base + struct.unpack_from("<i", data, vv5.NONI_NEXT)[0], 360)

    def test_the_secret_citys_trees_fill_from_their_next_refill(self) -> None:
        """A Mango with 748 of 1000 fruit at Nature level 0: 111 fruit a refill, so three refills, one 3 hours apart."""
        import test_game_mechanics as t
        clock = (6, 0, 100_000, 50_000)
        now_game = 50_000 + 20_000                          # NOW below is the wall base + 20,000 seconds
        refilled = now_game - 100
        data = t.make_save(clock=clock, trees=[(1, 1, refilled, 748)])
        root = Path(tempfile.mkdtemp(prefix="gml"))
        self.addCleanup(shutil.rmtree, root, True)
        folder = root / t.BASE
        folder.mkdir()
        (folder / f"{t.BASE}1.ldw").write_bytes(data)
        facts = gm.read(folder, 3, 1, [], now=t.EPOCH + 100_000 + 20_000)
        line = self.fill(facts, "Tree 1 (Mango)")
        self.assertIn("(3 refills), with nobody picking", line.text)
        self.assertEqual(line.due, t.real(clock, refilled + 10_800) + 2 * 10_800)
        self.assertIn("From empty to full: ", facts[facts.index(line) + 1].text)

    def test_paused_on_fast_or_slow_the_first_refill_is_rescaled(self) -> None:
        """Pausing rescales A New Home's and The Lost Children's regrowth and New Believers' crops to Normal speed,
        unpausing back (src/vv_save_clock.py): a paused Fast save holding 14,400 seconds left has 7,200 once
        unpaused, a paused Slow one 24,000."""
        import vv_game_mechanics_vv1 as vv1
        import vv_game_mechanics_vv2 as vv2
        import vv_game_mechanics_vv5 as vv5
        for speed, left in ((3, "2 hours"), (10, "6 hours 40 minutes")):
            with self.subTest(game=1, speed=speed):
                data = fixture(1)
                struct.pack_into("<i", data, vv1.SPEED, speed + gm.PAUSED)
                struct.pack_into("<i", data, vv1.LEVELS + 8 * vv1.FARMING, 2)
                struct.pack_into("<i", data, vv1.FIELD, 0)
                struct.pack_into("<i", data, vv1.REGROW, struct.unpack_from("<i", data, vv1.SAVED)[0] + 14_400)
                self.assertIn(f"Crop field, time to full: full after {left} of real-life play once unpaused (1 refill)",
                              texts(page(self, 1, data), "Refills"))
            with self.subTest(game=2, speed=speed):
                data = fixture(2)
                at, _v = __import__("vv_save_backup").save_speed(2, bytes(data))
                struct.pack_into("<i", data, at, speed + gm.PAUSED)
                struct.pack_into("<i", data, vv2.COCONUTS + vv2.S, 1470)
                last = struct.unpack_from("<i", data, vv2.LAST_TICK + vv2.S)[0]
                struct.pack_into("<i", data, vv2.REGROW + vv2.S, last + 14_400)
                self.assertIn(f"Coconuts, time to full: full after {left} of real-life play once unpaused (1 refill)",
                              texts(page(self, 2, data), "Refills"))
            with self.subTest(game=5, speed=speed):
                data = fixture(5)
                struct.pack_into("<i", data, vv5.SPEED, speed + gm.PAUSED)
                struct.pack_into("<i", data, vv5.PROJECTS + 8 * vv5.HYDRO_FARM, vv5.HYDRO_DONE)
                struct.pack_into("<i", data, vv5.CROPS, 0)
                last = struct.unpack_from("<i", data, vv5.LAST_TICK)[0]
                struct.pack_into("<i", data, vv5.CROPS_NEXT, last + 14_400)
                self.assertIn(f"Hydroponic Farm crops, time to full: full after {left} of real-life play once unpaused "
                              "(1 refill)", texts(page(self, 5, data), "Refills"))

    def test_an_undated_refill_gives_the_play_left_never_a_whole_interval(self) -> None:
        """The owner, 2026-11-17 (a running Slow VV4 save under v1.35.96): "full after about 6 hours 40 minutes of
        real-life play (1 refill)" was a whole refill interval, not the time left.  A source whose next refill has no
        real moment says the play still needed to it, and every refillable source that is not full gets its own
        next-refill line."""
        from types import SimpleNamespace
        s = life.Source("The Cooking Pit fruit", 373, 1000, 25.0, None, "", step=1000, interval=24_000.0,
                        next_at=None, first_in=11_820.0)
        ctx = SimpleNamespace(paused=False, village=SimpleNamespace(now=NOW))
        _moment, words = life.fill_time(ctx, s)
        self.assertEqual(words, f"full after {gm.duration(11_820)} of real-life play (1 refill), with nobody picking")
        self.assertEqual(life._next_refill_words(ctx, s), f"The Cooking Pit fruit after {gm.duration(11_820)} more of play")
        data = self.refilling(4)
        import vv_game_mechanics_vv4 as vv4
        struct.pack_into("<i", data, vv4.BERRIES, 990)
        refills = texts(page(self, 4, data), "Refills")
        self.assertTrue(any(t.startswith("Blackberries, next refill: ") for t in refills.splitlines()), refills)
        full = self.refilling(4)
        struct.pack_into("<i", full, vv4.BERRIES, 1000)
        self.assertNotIn("Blackberries, next refill", texts(page(self, 4, full), "Refills"))

    def test_full_now(self) -> None:
        import vv_game_mechanics_vv4 as vv4
        data = self.refilling(4)
        struct.pack_into("<i", data, vv4.BERRIES, 1000)
        line = self.fill(page(self, 4, data), "Blackberries")
        self.assertEqual(line.text, "Blackberries, time to full: full now.")
        self.assertTrue(line.confirmed)
        self.assertIsNone(line.due)

    def test_a_full_source_adds_nothing_and_closed_refills_stop_at_the_limit(self) -> None:
        import re
        import vv_game_mechanics_vv4 as vv4
        data = self.refilling(4)
        struct.pack_into("<i", data, vv4.BERRIES, 1000)
        vitals = texts(page(self, 4, data), life.VITALS)
        self.assertIn("refilled on the sources about 0 per real-life hour", vitals)
        self.assertIn("Blackberries 0 (full now)", vitals)
        struct.pack_into("<i", data, vv4.BERRIES, 990)
        mastery = struct.unpack_from("<i", data, vv4.LEVELS + 4 * vv4.FOOD_MASTERY)[0]
        factor = 2 if mastery >= 3 else (1.5 if mastery == 2 else 1)
        vitals = texts(page(self, 4, data), life.VITALS)
        m = re.search(r"Closed for 24 real-life hours: .*?about ([\d,]+) on the sources", vitals)
        self.assertEqual(int(m.group(1).replace(",", "")), round(10 * factor))

    def test_the_tree_of_life_sets(self) -> None:
        data = fixture(4)
        at = life.COLLECTIBLES_AT[4]
        struct.pack_into("<48i", data, at, *([2] * 12 + [1] * 12 + [0] * 24))
        facts = page(self, 4, data)
        vitals, counts = texts(facts, life.VITALS), texts(facts, "Village counts")
        # One full copy, under Village counts; Vital statistics points there.
        self.assertIn("Collectibles: 24 of 48 pieces owned; 36 found in all, 12 of them duplicates", counts)
        self.assertIn("Fish Scale 12 of 12 (12 duplicates); Lab Equipment 12 of 12 (0 duplicates); Mausoleum Mural 0 "
                      "of 12", counts)
        self.assertNotIn("36 found in all", vitals)
        self.assertIn(life.COLLECTIBLES_POINTER, vitals)
        # No game exe here, so the mode is not known; the normal game's limit with the save's two complete sets.
        self.assertIn("Population limit: not known (this game's exe was not found, so its population mode is not "
                      "known; pick the game with Browse... on the Game Mechanics window to find out). In the normal "
                      "game it would be 90, plus 5 for each complete collection, 25 with all "
                      "four; this village has 2 complete (Fish Scale 12, Lab Equipment 12, Mausoleum Mural 0, Wind "
                      "Flute 0 of 12), so 100.", vitals)

    def test_golden_mushroom_only_with_its_patch(self) -> None:
        for game in range(1, 6):
            with self.subTest(game=game):
                vitals = texts(page(self, game, fixture(game)), life.VITALS).lower()
                self.assertNotIn("golden mushroom", vitals)
                self.assertNotIn("1,000,000", vitals)


class Campfire(unittest.TestCase):
    """The Secret City's campfire (the owner, 2026-10-24): it goes out when its timer runs out, the weather does not
    affect it; its timer is a real-time deadline the clock holds while paused."""

    def fire_page(self, clock, speed, deadline, saved):
        import test_game_mechanics as t
        import vv_game_mechanics_vv3 as vv3
        buf = bytearray(t.make_save(clock=clock, speed=speed))
        struct.pack_into("<i", buf, 12 + vv3.FIRE_END, deadline)
        struct.pack_into("<i", buf, 12 + vv3.LAST_SAVED, saved)
        root = Path(tempfile.mkdtemp(prefix="gml"))
        self.addCleanup(shutil.rmtree, root, True)
        folder = root / t.BASE
        folder.mkdir()
        (folder / f"{t.BASE}1.ldw").write_bytes(bytes(buf))
        return gm.read(folder, 3, 1, [], now=t.EPOCH + 120_000)

    def test_the_false_weather_line_is_gone_and_the_owners_rule_is_shown(self) -> None:
        import test_game_mechanics as t
        facts = self.fire_page((6, 0, 100_000, 50_000), 6, 130_000, 110_000)
        text = gm.render(facts)
        self.assertNotIn("rain and the Omen", text)
        line = next(f for f in facts if f.text.startswith("The campfire goes out when its timer runs out"))
        self.assertTrue(line.confirmed)
        self.assertIn("rain and the weather do not affect it", line.text)
        self.assertIn("Four trips of water for the Ash Key put a lit fire out", line.text)
        burning = next(f for f in facts if f.text.startswith("The campfire burns until"))
        self.assertEqual(burning.due, t.EPOCH + 130_000)

    def test_saved_paused_the_time_left_counts_from_when_the_clock_stopped(self) -> None:
        # Paused at wall 100,000 with the deadline at 130,000 and the save written later, at 140,000: 30,000
        # real-life seconds are still to burn once the clock runs again (the old page said it was out).
        facts = self.fire_page((0, 6, 100_000, 50_000), 1005, 130_000, 140_000)
        line = next(f for f in facts if f.text.startswith("The fire "))
        self.assertIn("was burning when saved, with 8 hours 20 minutes left once the clock runs again", line.text)
        self.assertFalse(any(f.text.startswith("The campfire burns until") for f in facts))


class Heathens(unittest.TestCase):
    """New Believers: Heathens count only when they are in the tribe (faction byte 0)."""

    def test_heathens_outside_the_tribe_are_left_out_and_labelled(self) -> None:
        data = fixture(5, "vv5-huttest-1")
        everyone = life.people(gm.Village(Path("."), 5, 1, Path("x"), bytes(data), None, NOW))
        outside = [p for p in everyone if p.heathen]
        self.assertTrue(outside)
        facts = page(self, 5, data)
        vitals = texts(facts, life.VITALS)
        members = len(everyone) - len(outside)
        self.assertIn(f"Population: {members} villager", vitals)
        self.assertIn(f"Heathens outside the tribe: {len(outside)}, left out of every count", vitals)
        self.assertIn("Heathens outside the tribe never eat", vitals)

    def test_a_heathen_in_the_tribe_counts(self) -> None:
        data = fixture(5, "vv5-huttest-1")
        first = entries(5, data)[0]
        before = texts(page(self, 5, bytes(data)), life.VITALS)
        data[first + life.VV5_FACTION] = 0                      # converted: in the tribe
        after = texts(page(self, 5, data), life.VITALS)
        number = lambda text: int(text.split("Population: ")[1].split()[0])  # noqa: E731
        self.assertEqual(number(after), number(before) + 1)

    def test_an_outside_mother_is_not_counted(self) -> None:
        data = fixture(5, "vv5-huttest-1")
        _unpause(5, data)
        name = carry(5, data, 0, 5, 2)
        facts = page(self, 5, data)
        self.assertFalse(any(f.text.startswith(name) for f in group(facts, life.NURSING)))
        self.assertIn("Outside the tribe (Heathens, not counted): 1 carrying.", texts(facts, life.NURSING))
        self.assertNotIn("babies on the way", texts(facts, life.VITALS))


def _speed(game: int, data: bytes) -> int:
    import vv_save_backup
    return vv_save_backup.save_speed(game, bytes(data))[1]


def _unpause(game: int, data: bytearray) -> None:
    import vv_save_backup
    at, value = vv_save_backup.save_speed(game, bytes(data))
    if value >= gm.PAUSED:
        struct.pack_into("<i", data, at, value - gm.PAUSED)


if __name__ == "__main__":
    unittest.main()
