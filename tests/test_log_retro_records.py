"""Repair Saves & Logs: records the logs never had, recovered from what the logs prove (src/vv_log_retro_records.py),
all five games.

The owner (2026-12-06): "everything is important and must be logged for everything in all vv and vf games" and
"retroactively fill old logs when you can too".  The fixtures are made up (the owner's own logs are never in the
repository).
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_last_names as ln  # noqa: E402
import vv_log_additions as additions  # noqa: E402
import vv_log_retro_records as retro  # noqa: E402
import vv_log_tools as tools  # noqa: E402
import vv_save_layout  # noqa: E402
from test_missing_deaths import FakeProcesses, VILLAGE, snapshot, villager, write  # noqa: E402

NOW = datetime(2026, 12, 6, 2, 0, 0)


def with_parents(text: str, father: str, mother: str) -> str:
    """A snapshot entry with a "Parents:" block, as the History writer prints one (after Dislikes)."""
    block = (f"  Parents:\n    Father: {father}\n      Head: 1\n      Body: 2\n"
             f"    Mother: {mother}\n      Head: 3\n      Body: 4\n")
    return text.replace("  Skills:\n", block + "  Skills:\n", 1)


def own_births(folder: Path, game: int) -> Path:
    return (vv_save_layout.slot_log_folder(folder, "Births and Conceptions", 1)
            / f"Virtual Villagers {game} Births and Conceptions Log 1.txt")


class Renames(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def history(self, folder: Path, game: int, before: list[str], after: list[str]) -> None:
        write(folder, "Tribe History/Village History 1.txt",
              snapshot(game, "2026-01-01 10:00:00", before) + snapshot(game, "2026-01-01 11:00:00", after))

    def kind(self, folder: Path, game: int) -> additions.Kind:
        return next(k for k in additions.plan(folder, game, 1) if k.id == retro.RENAME_ID)

    def test_a_rename_between_two_saves_is_recorded_once_in_every_game(self):
        for game in range(1, 6):
            with self.subTest(game=game):
                folder = self.folder / str(game)
                kai = villager(game, 2, "Kai Rua", 300, 1, 2)
                self.history(folder, game,
                             [with_parents(villager(game, 1, "Ana", 400, 5, 6, "Female"), "Tamo", "Lea"), kai],
                             [with_parents(villager(game, 1, "Ana Moana", 402, 5, 6, "Female"), "Tamo", "Lea"),
                              villager(game, 2, "Kai Rua", 302, 1, 2)])
                kind = self.kind(folder, game)
                self.assertEqual((kind.decided, kind.asked), (1, 0))
                text = kind.inserts[0].line
                self.assertIn("Name changed\n  Name: Ana Moana\n  Old name: Ana\n  Age: (unknown)\n"
                              "  Head: 5\n  Body: 6\n", text)
                self.assertIn("Ana in the Village History snapshot of 2026-01-01 10:00:00, aged 400; Ana Moana in the "
                              "next one, of 2026-01-01 11:00:00, aged 402", text)
                result = tools.approve_repair(folder, game, 1, FakeProcesses(), NOW, chosen={retro.RENAME_ID},
                                              answers={}, kinds=additions.plan(folder, game, 1), rearm=False)
                self.assertEqual(result.added[retro.RENAME_ID][0].count, 1)
                written = own_births(folder, game).read_bytes().decode("latin-1")
                self.assertIn("Name changed\r\n  Name: Ana Moana\r\n  Old name: Ana\r\n", written)
                self.assertTrue(written.startswith(VILLAGE), "the village's header leads the slot's new log")
                self.assertEqual(self.kind(folder, game).decided, 0, "running it again adds nothing")
                self.assertEqual(ln.logged_renames(folder, game, 1).get(("Ana", 5, 6)), "Ana Moana",
                                 "the Last Names reader follows the backfilled record")

    def test_a_chain_of_backfilled_renames_ends_on_the_last_name(self):
        g = 4
        kai = lambda age: villager(g, 2, "Kai Rua", age, 1, 2)
        write(self.folder, "Tribe History/Village History 1.txt",
              snapshot(g, "2026-01-01 10:00:00", [villager(g, 1, "Ana", 400, 5, 6, "Female"), kai(300)])
              + snapshot(g, "2026-01-01 11:00:00", [villager(g, 1, "Ana Moana", 402, 5, 6, "Female"), kai(302)])
              + snapshot(g, "2026-01-01 12:00:00", [villager(g, 1, "Ana Rua", 404, 5, 6, "Female"), kai(304)]))
        kind = self.kind(self.folder, g)
        self.assertEqual(kind.decided, 2)
        tools.approve_repair(self.folder, g, 1, FakeProcesses(), NOW, chosen={retro.RENAME_ID}, answers={},
                             kinds=additions.plan(self.folder, g, 1), rearm=False)
        self.assertEqual(ln.logged_renames(self.folder, g, 1).get(("Ana", 5, 6)), "Ana Rua")

    def test_a_rename_already_logged_is_not_added_again(self):
        g = 2
        self.history(self.folder, g, [villager(g, 1, "Ana", 400, 5, 6, "Female"), villager(g, 2, "Kai", 300, 1, 2)],
                     [villager(g, 1, "Ana Moana", 402, 5, 6, "Female"), villager(g, 2, "Kai", 302, 1, 2)])
        write(self.folder, f"Births and Conceptions/Virtual Villagers {g} Births and Conceptions Log 1.txt",
              f"{VILLAGE}\nName changed\n  Name: Ana Moana\n  Old name: Ana\n  Age: 401\n  Head: 5\n  Body: 6\n\n")
        self.assertEqual(self.kind(self.folder, g).decided, 0)

    def test_ambiguous_means_skip(self):
        g = 5
        twin = lambda n, name, age, likes: villager(g, n, name, age, 5, 6, "Female", "Believer", likes=likes)
        kai = lambda age: villager(g, 9, "Kai", age, 1, 2, faction="Believer")
        cases = {
            # Two villagers of the same sex, looks, likes and dislikes gone, one new name: either could be her.
            "two before": ([twin(1, "Ana", 400, None), twin(2, "Ema", 400, None), kai(300)],
                           [twin(1, "Ana Moana", 402, None), kai(302)]),
            # One gone, two new names that fit: which one is she?
            "two after": ([twin(1, "Ana", 400, None), kai(300)],
                          [twin(1, "Ana Moana", 402, None), twin(2, "Ana Rua", 402, None), kai(302)]),
            # Other parents: another villager, never a rename.
            "other parents": ([with_parents(twin(1, "Ana", 400, None), "Tamo", "Lea"), kai(300)],
                              [with_parents(twin(1, "Ana Moana", 402, None), "Pau", "Lea"), kai(302)]),
            # Younger than she was: never her.
            "younger": ([twin(1, "Ana", 400, None), kai(300)], [twin(1, "Ana Moana", 120, None), kai(302)]),
            # Nobody of one snapshot in the next: not the same village.
            "another village": ([twin(1, "Ana", 400, None)], [twin(1, "Ana Moana", 402, None)]),
        }
        for label, (before, after) in cases.items():
            with self.subTest(label):
                folder = self.folder / label.replace(" ", "_")
                self.history(folder, g, before, after)
                self.assertEqual(self.kind(folder, g).decided, 0)


def own_deaths(folder: Path, game: int) -> Path:
    return (vv_save_layout.slot_log_folder(folder, "Deaths and Disappearances", 1)
            / f"Virtual Villagers {game} Deaths Log 1.txt")


class Titles(unittest.TestCase):
    """An Esteemed Elder's title earned between two saves: one "Title earned" record, once a villager."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def kind(self, folder: Path, game: int) -> additions.Kind:
        return next(k for k in additions.plan(folder, game, 1) if k.id == retro.TITLE_ID)

    def history(self, folder: Path, game: int, *snaps: list[str]) -> None:
        write(folder, "Tribe History/Village History 1.txt",
              "".join(snapshot(game, f"2026-01-01 1{n}:00:00", people) for n, people in enumerate(snaps)))

    def test_a_title_earned_between_two_saves_is_recorded_once_in_every_game(self):
        for game in range(1, 6):
            with self.subTest(game=game):
                folder = self.folder / str(game)
                kai = lambda age, special=None: villager(game, 2, "Kai", age, 1, 2, special=special)
                ana = lambda age, special=None: villager(game, 1, "Ana", age, 5, 6, "Female", special=special)
                self.history(folder, game, [ana(400), kai(300, retro.ESTEEMED)],
                             [ana(402, retro.ESTEEMED), kai(302, retro.ESTEEMED)])
                kind = self.kind(folder, game)
                self.assertEqual((kind.decided, kind.asked), (1, 0), "Kai had it at the first snapshot: not known when")
                text = kind.inserts[0].line
                self.assertIn("Title earned\n  Name: Ana\n  Special villager: Esteemed Elder\n  Age: (unknown)\n"
                              "  Sex: Female\n  Title: (none) -> Esteemed Elder\n"
                              f"  Changed by: {retro.TITLE_BY[game]}\n  Head: 5\n  Body: 6\n", text)
                self.assertIn("Ana not an Esteemed Elder in the Village History snapshot of 2026-01-01 10:00:00, aged "
                              "400; one in the next one, of 2026-01-01 11:00:00, aged 402", text)
                result = tools.approve_repair(folder, game, 1, FakeProcesses(), NOW, chosen={retro.TITLE_ID},
                                              answers={}, kinds=additions.plan(folder, game, 1), rearm=False)
                self.assertEqual(result.added[retro.TITLE_ID][0].count, 1)
                written = own_births(folder, game).read_bytes().decode("latin-1")
                self.assertIn("Title earned\r\n  Name: Ana\r\n", written)
                self.assertEqual(self.kind(folder, game).decided, 0, "running it again adds nothing")

    def test_lost_and_earned_again_is_never_a_second_record(self):
        g = 3
        ana = lambda age, special=None: villager(g, 1, "Ana", age, 5, 6, "Female", special=special)
        kai = lambda age: villager(g, 2, "Kai", age, 1, 2)
        self.history(self.folder, g, [ana(400), kai(300)], [ana(402, retro.ESTEEMED), kai(302)],
                     [ana(404), kai(304)], [ana(406, retro.ESTEEMED), kai(306)])
        self.assertEqual(self.kind(self.folder, g).decided, 1)

    def test_a_title_already_logged_is_not_added_again(self):
        g = 5
        ana = lambda age, special=None: villager(g, 1, "Ana", age, 5, 6, "Female", special=special)
        kai = lambda age: villager(g, 2, "Kai", age, 1, 2)
        self.history(self.folder, g, [ana(400), kai(300)], [ana(402, retro.ESTEEMED), kai(302)])
        write(self.folder, f"Births and Conceptions/Virtual Villagers {g} Births and Conceptions Log 1.txt",
              f"{VILLAGE}\nTitle earned\n  Name: Ana\n  Age: 401\n  Title: (none) -> Esteemed Elder\n  Head: 5\n"
              "  Body: 6\n\n")
        self.assertEqual(self.kind(self.folder, g).decided, 0)

    def test_ambiguous_means_skip(self):
        g = 2
        twin = lambda n, age, special=None: villager(g, n, "Ana", age, 5, 6, "Female", special=special)
        kai = lambda age: villager(g, 9, "Kai", age, 1, 2)
        cases = {
            # Two villagers alike in every way: which one earned it?
            "two alike": ([twin(1, 400), twin(2, 400), kai(300)],
                          [twin(1, 402, retro.ESTEEMED), twin(2, 402), kai(302)]),
            # Someone new already an Esteemed Elder: when they earned it is not known.
            "an arrival": ([kai(300)], [kai(302), twin(1, 900, retro.ESTEEMED)]),
            # Nobody of one snapshot in the next: not the same village.
            "another village": ([twin(1, 400)], [villager(g, 1, "Ema", 402, 7, 8, special=retro.ESTEEMED)]),
        }
        for label, (before, after) in cases.items():
            with self.subTest(label):
                folder = self.folder / label.replace(" ", "_")
                self.history(folder, g, before, after)
                self.assertEqual(self.kind(folder, g).decided, 0)


def arrived(n: int, name: str, how: str, head: int = 5, body: int = 6, sex: str = "Female") -> str:
    return (f"Arrived {n}\n  Name: {name}\n  Age at arrival: 5\n  Sex: {sex}\n  Head: {head}\n  Body: {body}\n"
            f"  How: {how}\n\n")


def death(n: int, name: str, age: int = 800, head: int = 5, body: int = 6, sex: str = "Female") -> str:
    return (f"Death {n}\n  Name: {name}\n  Age at death: {age}\n  Sex: {sex}\n  Head: {head}\n  Body: {body}\n"
            "  Cause of death: Old age\n\n")


class GravesRemoved(unittest.TestCase):
    """A villager Revive brought back: their grave's "Grave removed" record, in the Deaths log."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def kind(self, folder: Path, game: int) -> additions.Kind:
        return next(k for k in additions.plan(folder, game, 1) if k.id == retro.GRAVE_ID)

    def logs(self, folder: Path, game: int, births: str, deaths: str) -> None:
        write(folder, f"Births and Conceptions/Virtual Villagers {game} Births and Conceptions Log 1.txt",
              f"{VILLAGE}\n{births}")
        write(folder, f"Deaths and Disappearances/Virtual Villagers {game} Deaths Log 1.txt", f"{VILLAGE}\n{deaths}")

    def test_a_revived_villagers_grave_is_recorded_once_in_every_game(self):
        for game in range(1, 6):
            with self.subTest(game=game):
                folder = self.folder / str(game)
                self.logs(folder, game, arrived(4, "Ana", retro.RETURNED) + arrived(5, "Kai", "Founder", 1, 2, "Male"),
                          death(3, "Ana") + death(7, "Tamo", 900, 1, 2, "Male"))
                kind = self.kind(folder, game)
                self.assertEqual((kind.decided, kind.asked), (1, 0))
                text = kind.inserts[0].line
                self.assertIn("Grave removed\n  Name: Ana\n  Age: (unknown)\n  Sex: Female\n"
                              "  Grave: Death 3, age at death 800 -> removed\n"
                              "  Changed by: Revive Buried/Disappeared Villagers\n  Head: 5\n  Body: 6\n", text)
                self.assertIn("Arrived 4 says Ana returned from the dead; Death 3 is their one Death record", text)
                result = tools.approve_repair(folder, game, 1, FakeProcesses(), NOW, chosen={retro.GRAVE_ID},
                                              answers={}, kinds=additions.plan(folder, game, 1), rearm=False)
                self.assertEqual(result.added[retro.GRAVE_ID][0].count, 1)
                written = own_deaths(folder, game).read_bytes().decode("latin-1")
                self.assertIn("Grave removed\r\n  Name: Ana\r\n", written)
                self.assertEqual(self.kind(folder, game).decided, 0, "running it again adds nothing")

    def test_ambiguous_means_skip(self):
        g = 4
        back = arrived(4, "Ana", retro.RETURNED)
        cases = {
            "two deaths of that name": (back, death(3, "Ana") + death(8, "Ana", 700)),
            "two returned of that name": (back + arrived(9, "Ana", retro.RETURNED), death(3, "Ana")),
            "a disappeared namesake": (back, death(3, "Ana") + "Disappeared\n  Name: Ana\n  Age: 600\n\n"),
            "another villager's death": (back, death(3, "Ana", head=9, body=9)),
            "no death at all": (back, death(7, "Tamo", 900, 1, 2, "Male")),
            "already recorded": (back, death(3, "Ana") + "Grave removed\n  Name: Ana\n  Age: 800\n"
                                 "  Grave: Death 3, age at death 800 -> removed\n\n"),
        }
        for label, (births, deaths) in cases.items():
            with self.subTest(label):
                folder = self.folder / label.replace(" ", "_")
                self.logs(folder, g, births, deaths)
                self.assertEqual(self.kind(folder, g).decided, 0)

def formed(first: str, second: str, ages=(500, 520), sexes=("Female", "Male")) -> str:
    return (f"Couple formed\n  First: {first}\n    Age: {ages[0]}\n    Sex: {sexes[0]}\n    Head: 2\n    Body: 3\n"
            f"  Second: {second}\n    Age: {ages[1]}\n    Sex: {sexes[1]}\n    Head: 4\n    Body: 5\n"
            "  Faction: Heathen\n\n")


def heathen_death(n: int, name: str, age: int = 900, sex: str = "Male") -> str:
    return (f"Death {n}\n  Name: {name}\n  Faction: Heathen\n  Age at death: {age}\n  Sex: {sex}\n  Head: 4\n"
            "  Body: 5\n  Cause of death: Old age\n\n")


class CouplesEnded(unittest.TestCase):
    """New Believers: a Heathen couple the logs show ending (a partner's death, conversion or disappearance): one
    "Couple ended" record on the partner left, in the Births and Conceptions log."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def kind(self, folder: Path, game: int = 5) -> additions.Kind:
        return next(k for k in additions.plan(folder, game, 1) if k.id == retro.COUPLE_ID)

    def logs(self, folder: Path, births: str, deaths: str, game: int = 5) -> None:
        write(folder, f"Births and Conceptions/Virtual Villagers {game} Births and Conceptions Log 1.txt",
              f"{VILLAGE}\n{births}")
        write(folder, f"Deaths and Disappearances/Virtual Villagers {game} Deaths Log 1.txt", f"{VILLAGE}\n{deaths}")

    def test_a_death_a_conversion_and_a_disappearance_each_end_a_couple_once(self):
        ends = {
            "died": ("", heathen_death(3, "Kalo")),
            "became a believer": ("Arrived 6\n  Name: Kalo\n  Age at arrival: 700\n  Sex: Male\n  Head: 4\n"
                                  "  Body: 5\n  How: Converted from the Heathens\n\n", ""),
            "is no longer in the village": ("", "Disappeared\n  Name: Kalo\n  Faction: Heathen\n  Age: 650\n"
                                                "  Sex: Male\n\n"),
        }
        for why, (births, deaths) in ends.items():
            with self.subTest(why):
                folder = self.folder / why.replace(" ", "_")
                self.logs(folder, formed("Mele", "Kalo") + births, deaths)
                kind = self.kind(folder)
                self.assertEqual((kind.decided, kind.asked), (1, 0))
                text = kind.inserts[0].line
                self.assertIn("Couple ended\n  Name: Mele\n  Faction: Heathen\n  Age: (unknown)\n  Sex: Female\n"
                              f"  Partner: Kalo -> none (Kalo {why})\n"
                              "  Changed by: Heathen Tribe Expansion and Evolution\n  Head: 2\n  Body: 3\n", text)
                self.assertIn("the Couple formed record pairs Mele with Kalo", text)
                result = tools.approve_repair(folder, 5, 1, FakeProcesses(), NOW, chosen={retro.COUPLE_ID},
                                              answers={}, kinds=additions.plan(folder, 5, 1), rearm=False)
                self.assertEqual(result.added[retro.COUPLE_ID][0].count, 1)
                written = own_births(folder, 5).read_bytes().decode("latin-1")
                self.assertIn("Couple ended\r\n  Name: Mele\r\n", written)
                self.assertEqual(self.kind(folder).decided, 0, "running it again adds nothing")

    def test_only_new_believers(self):
        for game in range(1, 5):
            with self.subTest(game=game):
                folder = self.folder / str(game)
                self.logs(folder, formed("Mele", "Kalo"), heathen_death(3, "Kalo"), game)
                self.assertEqual(self.kind(folder, game).decided, 0)

    def test_ambiguous_means_skip(self):
        cases = {
            "both partners ended": (formed("Mele", "Kalo"), heathen_death(3, "Kalo") + heathen_death(4, "Mele",
                                                                                                   sex="Female")),
            "paired twice": (formed("Mele", "Kalo") + formed("Mele", "Tane"), heathen_death(3, "Kalo")),
            "two deaths of that name": (formed("Mele", "Kalo"), heathen_death(3, "Kalo") + heathen_death(5, "Kalo")),
            "died before pairing": (formed("Mele", "Kalo"), heathen_death(3, "Kalo", age=400)),
            "a believer namesake": (formed("Mele", "Kalo"), death(3, "Kalo", 900, 4, 5, "Male")),
            "another Heathen's looks": (formed("Mele", "Kalo"), heathen_death(3, "Kalo", sex="Female")),
            "already recorded": (formed("Mele", "Kalo") + "Couple ended\n  Name: Mele\n  Faction: Heathen\n"
                                 "  Partner: Kalo -> none (Kalo died)\n\n", heathen_death(3, "Kalo")),
        }
        for label, (births, deaths) in cases.items():
            with self.subTest(label):
                folder = self.folder / label.replace(" ", "_").replace("'", "")
                self.logs(folder, births, deaths)
                self.assertEqual(self.kind(folder).decided, 0)

if __name__ == "__main__":
    unittest.main()
