"""Bugs the old Codex reviews named (pull requests 557 to 1060) that were still there in v1.35.111."""
from __future__ import annotations

import json
import struct
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import scroll_both  # noqa: E402
import vv_cut_names as cn  # noqa: E402
import vv_family_tree as ft  # noqa: E402
import vv_genealogy as gen  # noqa: E402
import vv_last_names as ln  # noqa: E402
import vv_log_additions as additions  # noqa: E402
import vv_number_names as nn  # noqa: E402
import vv_reconcile as rc  # noqa: E402
import test_cut_names as cut  # noqa: E402
import test_last_names_rename as fixture  # noqa: E402
from test_last_names_rename import DATA, TABLE, entry  # noqa: E402


def person(pid, name, sex="Male", age=500, father=None, mother=None, alive=True, look=None, **more) -> gen.Person:
    return gen.Person(pid, name, look or pid, look or pid, sex=sex, age=age, father=father, mother=mother,
                      alive=alive, **more)


def village(*people: gen.Person) -> gen.Village:
    v = gen.Village(1, 1, "Tribe", {p.id: p for p in people})
    gen._generations(v, {})
    gen.number_people(v)
    return v


def couples(pairs) -> list[tuple[str, str]]:
    return [(p.man.name, p.woman.name) for p in pairs]


class TreeEditsSurviveARename(unittest.TestCase):
    OLD = {("Ago", 3, 4): "Ago Tano"}

    def test_two_entries_that_come_to_one_name_are_merged(self):
        text = json.dumps({"title": "my Ago|3|4 tree", "entries": {
            "Ago|3|4": {"marks": ["x"], "lines": ["Ago"]}, "Ago Tano|3|4": {"fill": "#112233"}}})
        data = json.loads(ft.renamed_keys(text, self.OLD))
        self.assertEqual(data["entries"], {"Ago Tano|3|4": {"marks": ["x"], "lines": ["Ago Tano"], "fill": "#112233"}})

    def test_two_entries_that_come_to_one_look_are_merged(self):
        text = json.dumps({"title": "Ago|3|4", "entries": {"Ago|3|4": {"marks": ["x"]}, "Ago|7|8": {"fill": "#112233"}}})
        data = json.loads(ft.relooked_keys(text, {("Ago", 3, 4): ("Ago", 7, 8)}))
        self.assertEqual(data["entries"], {"Ago|7|8": {"marks": ["x"], "fill": "#112233"}})
        self.assertEqual(data["title"], "Ago|3|4", "typed words are never re-keyed")

    def test_a_damaged_tree_file_is_left_as_it_is(self):
        for text in ("null", "[]", "3", "{"):
            self.assertEqual(ft.renamed_keys(text, self.OLD), text)

    def test_another_villagers_name_in_typed_words_stays(self):
        lines, _runs = ft._rename_in_lines(["Ann I", "Ann II's sister"], None, ft._name_pattern("Ann", True), "Ann I",
                                           {"Ann II"})
        self.assertEqual(lines, ["Ann I", "Ann II's sister"])


class TheMatchmaker(unittest.TestCase):
    def test_a_couple_with_a_child_is_not_split_while_a_man_is_free(self):
        for order in ("generation", "default", "age", "number"):
            v = village(person(1, "M1"), person(2, "M2", age=600), person(3, "M3", age=620),
                        person(4, "W1", "Female"), person(5, "W2", "Female", 505), person(6, "Kid", age=20, father=1, mother=4))
            one, _per, _least = gen.suggest(v, gen.Rules(list_by=order))
            self.assertIn(("M1", "W1"), couples(one), order)
            self.assertEqual(len(one), 2, order)

    def test_the_least_related_come_first(self):
        v = village(person(1, "A", age=900, alive=False), person(2, "M1", father=1), person(4, "W1", "Female", father=1),
                    person(5, "M2", age=1500), person(6, "Kid", age=20, father=2, mother=4))
        _one, _per, least = gen.suggest(v, gen.Rules(list_by="default"))
        self.assertTrue(least)
        self.assertEqual([p.related for p in least], sorted(p.related for p in least))


class OneVillagerOrTwo(unittest.TestCase):
    def registry(self):
        reg = gen._Registry()
        for name, look, sex in (("Mum", 20, "Female"), ("Dad", 21, "Male")):
            p = reg.get(name, look, look)
            p.sex, p.age, p.alive = sex, 900, True
        return reg, reg.get("Mum", 20, 20).id, reg.get("Dad", 21, 21).id

    def older_and_newer(self, reg, **older):
        old, new = reg.get("Ago", 5, 5), reg.get("Ago", 6, 6)
        old.sex, old.age, old.alive = "Male", 100, False
        new.sex, new.age, new.alive = "Male", 300, True
        for k, value in older.items():
            setattr(old, k, value)
        return old, new

    def test_one_shared_parent_is_asked_not_joined(self):
        reg, mum, dad = self.registry()
        old, new = self.older_and_newer(reg, mother=mum)
        new.mother, new.father = mum, dad
        reg.snapshots = {"2026-01-01 00:00": {old.id}, "2026-03-01 00:00": set(), "2026-05-01 00:00": {new.id}}
        questions = gen._unrecorded_looks(reg, {})
        self.assertIn(old.id, reg.people, "two half brothers of one name are not one")
        self.assertEqual(len(questions), 1)

    def test_both_parents_the_same_is_one_villager(self):
        reg, mum, dad = self.registry()
        old, new = self.older_and_newer(reg, mother=mum, father=dad)
        new.mother, new.father = mum, dad
        self.assertEqual(gen._unrecorded_looks(reg, {}), [])
        self.assertEqual(sum(p.name == "Ago" for p in reg.people.values()), 1)

    def test_two_of_three_recorded_are_triplets(self):
        parents = [person(1, "Dad"), person(2, "Mum", "Female")]
        kids = [person(3, "Ann", "Female", 20, 1, 2, litter=1), person(4, "Bob", "Male", 20, 1, 2, litter=1)]
        v = village(*parents, *kids)
        self.assertEqual(gen.relationship(v, 3, 4), "twins")
        v.litter_sizes = {1: 3}
        self.assertEqual(gen.relationship(v, 3, 4), "triplets")


class TheTreesNumbersAreTheSaves(fixture.GiveLastNames):
    """tree_names after count_namesakes gives a villager the number `pending` would write in the save."""
    def setUp(self):
        super().setUp()
        named = mock.patch("vv_log_additions.current_villages", return_value={"Village: Tribe (Save 1)"})
        named.start()
        self.addCleanup(named.stop)

    def people(self, *people: bytes) -> None:
        self.save.write_bytes(b"ldwg" + bytes(TABLE - 4) + b"".join(people) + bytes(64))

    def both(self) -> tuple[dict, dict]:
        v = gen.load_village(self.folder, 3, 1)
        nn.count_namesakes(v, self.folder)
        tree = {v.people[pid].key: name for pid, name in gen.tree_names(v).items()}
        return tree, nn.pending(self.folder, 3, 1).renames

    def test_the_tree_and_the_save_agree(self):
        tree, save = self.both()
        self.assertEqual(sorted(save.values()), ["Ago I", "Ago II"])
        self.assertEqual(tree, save)

    def test_a_body_no_record_names_counts(self):
        self.people(entry("Lani", 1, 1, 5, 6), entry("Aipi", 1, 50, 7, 8), entry("Lani", 1, 2, 4, 4, health=0))
        for path in (self.history, self.births, self.deaths):
            path.unlink()
        tree, save = self.both()
        self.assertEqual(sorted(save.values()), ["Lani I", "Lani II"])
        self.assertEqual(tree, {("Lani", 5, 6): save[("Lani", 5, 6)]}, "the body itself is no portrait")

    def test_a_body_like_a_living_villager_counts(self):
        # Codex, #1074: two living Lanis of different looks (600), and a body no log names like the first.
        for path in (self.history, self.births, self.deaths):
            path.unlink()
        for age in (100, 600, 1000):
            body = bytearray(entry("Lani", 1, 1, 5, 6, health=0))
            struct.pack_into("<i", body, 4, age)
            for first in (True, False):
                living = [entry("Lani", 1, 1, 5, 6), entry("Aipi", 1, 50, 7, 8), entry("Lani", 1, 2, 4, 4)]
                self.people(*([bytes(body)] + living if first else living + [bytes(body)]))
                for order in gen.NUMBER_ORDERS:
                    with self.subTest(age=age, first=first, order=order):
                        v = gen.load_village(self.folder, 3, 1)
                        nn.count_namesakes(v, self.folder)
                        tree = {v.people[k].key: n for k, n in gen.tree_names(v, order).items()}
                        want = nn.pending(self.folder, 3, 1, order)
                        at = [alive for _age, alive in nn.held_alike(self.folder, 3, 1)[("Lani", 5, 6)]].index(True)
                        self.assertEqual(tree, {("Lani", 5, 6): want.ordered[("Lani", 5, 6)][at],
                                                ("Lani", 4, 4): want.renames[("Lani", 4, 4)]})
                        self.assertEqual(len(set(tree.values()) | set(want.ordered[("Lani", 5, 6)])), 3)

    def test_an_unrecorded_bodys_age_counts(self):
        old = bytearray(entry("Lani", 1, 2, 4, 4, health=0))
        struct.pack_into("<i", old, 4, 1000)                            # the living Lani is 600
        self.people(entry("Lani", 1, 1, 5, 6), entry("Aipi", 1, 50, 7, 8), bytes(old))
        for path in (self.history, self.births, self.deaths):
            path.unlink()
        for order, number in (("oldest", "Lani II"), ("youngest", "Lani I")):
            v = gen.load_village(self.folder, 3, 1)
            nn.count_namesakes(v, self.folder)
            self.assertEqual({v.people[k].key: n for k, n in gen.tree_names(v, order).items()}, {("Lani", 5, 6): number})
            self.assertEqual(nn.pending(self.folder, 3, 1, order).renames[("Lani", 5, 6)], number)

    def test_a_villager_brought_back_is_counted_once(self):
        # Told by the record of their return, never by ages (Codex, #1074): the living Ago is 600.
        died, born = self.deaths.read_bytes(), self.births.read_bytes()
        back = (b"Village: Tribe (Save 1)\r\nArrived 9\r\n  Name: Ago\r\n  Age at arrival: 100\r\n"
                b"  How: Returned from the dead\r\n  Head: 5\r\n  Body: 6\r\n\r\n")
        for age in (380, 900):
            self.deaths.write_bytes(died.replace(b"Age at death: 1400", b"Age at death: %d" % age)
                                    .replace(b"Head: 1\r\n  Body: 1", b"Head: 5\r\n  Body: 6"))
            for record, count in ((b"", {("Ago", 5, 6): 2}), (back, {}),
                                  (back.replace(b"Returned from the dead", b"Founder"), {("Ago", 5, 6): 2}),
                                  (back.replace(b"Body: 6", b"Body: 7"), {("Ago", 5, 6): 2})):
                self.births.write_bytes(born + record)
                self.assertEqual(nn.evidence(self.folder, 3, 1)[0], count, (age, record))

    def test_the_golden_child_brought_back_is_counted_once(self):
        import vv_golden_child_revive as golden
        import vv_log_additions as additions
        path = self.folder / "Virtual Villagers 1 Deaths Log 1.txt"
        path.write_bytes(b"Village: Tribe (Save 1)\r\nReturned to life\r\n  Name: Gold\r\n  Head: 3\r\n  Body: 4\r\n")
        with mock.patch.object(additions.tools, "load_checker",
                               return_value=mock.Mock(log_files=lambda _folder: [path])), \
                mock.patch.object(additions, "current_villages", return_value={"Village: Tribe (Save 1)"}):
            self.assertEqual(golden.HEADING, "Returned to life")
            self.assertEqual(nn._brought_back(self.folder, 1, 1, []), {("Gold", 3, 4): 1})
            self.assertEqual(nn._brought_back(self.folder, 3, 1, []), {})

    def test_another_games_roster_takes_no_numbers(self):
        for first, mine in (("VVFP VILLAGE STATISTICS v1 game=3", True), ("VVFP VILLAGE STATISTICS v1 game=4", False)):
            path = ln._data_file(self.folder, "Village Statistics", "Village Statistics - Save 1.dat")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(first.encode() + b"\n")
            self.assertEqual(ln.statistics_file_is(self.folder, 3, 1, Path("Villagers Counted - Save 1.dat")), mine)


class CutNames(cut.CutNames):
    def test_a_number_alone_is_never_a_cut(self):
        self.write_save(entry("Abo Guedado Tano I", 0, 1, 5, 6), entry("Aipi", 1, 50, 7, 8))
        self.history.write_bytes((
            "=== Virtual Villagers 3 -- 2026-10-01 ===\nVillage: Tribe (Save 1)\n"
            + cut.person(1, "Abo Guedado Tano I", 5, 6) + cut.person(2, "Abo Guedado Tano II", 5, 6)
        ).replace("\n", "\r\n").encode())
        self.log("Deaths/Virtual Villagers 3 Deaths Log 1.txt",
                 "Village: Tribe (Save 1)\nDeath 1\n  Name: Abo Guedado Tano II\n  Age at death: 410\n  Head: 5\n"
                 "  Body: 6\n\n")
        self.assertEqual(self.found()[0], {})

    def test_a_name_only_a_birth_record_keeps_is_found(self):
        self.history.write_bytes(self.after.replace("\n", "\r\n").encode())
        self.births.write_bytes((f"Village: Tribe (Save 1)\nBirth\n  Child: {cut.FULL}\n    Sex: Male\n    Head: 5\n"
                                 "    Body: 6\n  Mother: Ma\n    Head: 1\n    Body: 1\n  Father: Pa\n    Head: 2\n"
                                 "    Body: 2\n\n").replace("\n", "\r\n").encode())
        self.assertEqual(self.found()[0], {cut.CUT: cut.FULL})
        self.assertEqual({(label, p.name) for _b, label, p in additions.family_people(self.folder, 1, 3)},
                         {("Child", cut.FULL), ("Mother", "Ma"), ("Father", "Pa")})


class LastNames(unittest.TestCase):
    def test_a_founder_never_shares_the_last_name_given_to_another(self):
        def founder(name, look, default):
            return ln.Living(look, name, "Male", look, look, look, default)
        abo, cai = founder("Abo", 1, "Ruku"), founder("Cai", 2, "Tano")
        got = ln.inherited([abo, cai], {}, "father", ["Ruku", "Tano", "Wikimak"], {abo.identity: "Tano"})
        self.assertEqual(got[abo.identity], "Tano")
        self.assertNotEqual(got[cai.identity], "Tano")

    def test_an_unclear_parent_in_the_parentage_file_is_said(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            buf = bytearray(b"VP02" + bytes(8 + 256 * 36 + 256 * 92))
            buf[12], buf[14], buf[15] = 1, 0, 0                         # one villager, no looks
            struct.pack_into("<i", buf, 16, 1)
            buf[20:23] = b"Ago"
            path = folder / DATA / "Parentage Records" / "Virtual Villagers 1 Parentage Records - Save 1.dat"
            path.parent.mkdir(parents=True)
            entries = 12 + 256 * 36
            buf[entries + 8:entries + 12] = b"Soda"
            path.write_bytes(bytes(buf))
            renames = {("Soda", 1, 1): "Soda I", ("Soda", 2, 2): "Soda II"}
            people = [ln.Living(0, "Soda", "Male", k, k, k, "Akikai") for k in (1, 2)]
            result = ln.Plan(renames)
            ln._plan_vv1_parentage(result, folder, folder / DATA, 1, people, renames, renames,
                                   {"Soda": {"Soda I", "Soda II"}})
            self.assertTrue(any("names Soda without saying which villager" in n for n in result.notes), result.notes)


class LikesAndDislikes(unittest.TestCase):
    """An island event's change is its own villager's: by the record's looks, or by a name nobody else has."""
    def recorded(self, head, body, namesakes=frozenset()) -> bool:
        was = rc.Seen("Soda", 1, 1, likes=frozenset({"fish"}))
        now = rc.Seen("Soda", 1, 1, likes=frozenset({"rain"}))
        builder = SimpleNamespace(identities=lambda s: {(s.name, s.head, s.body)},
                                  logs=SimpleNamespace(prefs_changed=[("Soda", "Likes", "fish", "rain", head, body)]))
        return rc._Builder.prefs_recorded(builder, was, now, "likes", namesakes)

    def test_a_namesakes_change_is_not_theirs(self):
        self.assertTrue(self.recorded(1, 1))
        self.assertFalse(self.recorded(2, 2))
        self.assertTrue(self.recorded(None, None))
        self.assertFalse(self.recorded(None, None, {"Soda"}))

    def test_an_emptied_log_is_still_the_slots(self):
        name, logs = Path("Virtual Villagers 3 Deaths Log 1.txt"), Path(fixture.LOGS)
        for path, mine in ((logs / "Save 1" / name, True), (logs / "Save 2" / name, False), (name, True),
                           (Path("Virtual Villagers 4 Deaths Log 1.txt"), False)):
            self.assertEqual(rc._slot_file(path, 3, 1), mine, path)


class TheWheel(unittest.TestCase):
    def test_a_list_at_its_end_leaves_the_wheel_to_the_window(self):
        views = iter([(0.0, 1.0), (0.5, 1.0), (0.5, 1.0), (0.5, 1.0), (0.0, 0.5)])

        def listed():
            return SimpleNamespace(yview=lambda: next(views), xview=lambda: (0.0, 1.0))
        turned = listed()
        down, up = SimpleNamespace(state=0, delta=-120), SimpleNamespace(state=0, delta=120)
        self.assertFalse(scroll_both._wheel_is_its_own(listed(), down), "all fits")
        turned._wheel_view = ((0.0, 0.5), (0.0, 1.0))            # as the pointer entered it
        self.assertTrue(scroll_both._wheel_is_its_own(turned, down), "the turn that reached the end")
        self.assertFalse(scroll_both._wheel_is_its_own(turned, down), "already at the end")
        self.assertFalse(scroll_both._wheel_is_its_own(turned, down))
        self.assertTrue(scroll_both._wheel_is_its_own(turned, up))

        def broken():
            raise tk.TclError("gone")
        self.assertTrue(scroll_both._wheel_is_its_own(SimpleNamespace(yview=broken), down))


class ThePage(unittest.TestCase):
    def test_a_narrow_page_with_other_members_stays_narrow(self):
        from test_genealogy import FIRST
        from test_tree_continued_labels_apart import crowded_village
        v = crowded_village(6)
        for k in range(2):
            v.people[900 + k] = person(900 + k, f"Lone{k}", first_seen=FIRST)
        gen._generations(v, {FIRST: set(v.people)})
        gen.number_people(v)
        for order in ("rows", "dynamic", "packed"):
            for width in (600, 800, 1200):
                edits = ft.Edits(positioning=order)
                edits.fit_width = width
                lay = ft.layout(v, edits, 0)
                self.assertTrue(lay.others)
                self.assertLessEqual(ft.scene(lay, "Virtual Villagers: A New Home", {}).width, lay.width + 2, (order, width))


class ThePatchPage(unittest.TestCase):
    def test_last_names_says_which_patch_its_rules_need(self):
        from vv_fun_patcher import load_fun_patches
        ids = {p.id for p in load_fun_patches()}
        for game in range(1, 6):
            feature = json.loads((ROOT / "data" / f"vv{game}_last_names_feature.json").read_text(encoding="utf-8"))
            text = json.dumps(feature)
            self.assertNotIn("Needs no other patch", text)
            needed = "vv1_show_parents" if game == 1 else f"vv{game}_write_parentage_log"
            self.assertIn(needed, ids)
            self.assertIn(f'"id": "{needed}"', text)



if __name__ == "__main__":
    unittest.main()
