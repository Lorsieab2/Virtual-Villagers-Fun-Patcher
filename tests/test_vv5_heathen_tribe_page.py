"""The Heathen Tribe page and window (New Believers; the owner, 2026-12-27: "yes build the heathen page"): the camp's
size, couples, eldest, masters, generations, births and deaths, from the save and the logs, writing nothing -- and
every special way a villager comes to the camp or leaves it counted as what it is."""
from __future__ import annotations

import struct
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv5_heathen_tribe as page  # noqa: E402
import vv_corrupt_skills as cs  # noqa: E402
import vv_genealogy as gen  # noqa: E402
import vv_last_names as ln  # noqa: E402
from test_reconcile import Base, death  # noqa: E402

NO_TK = 3
HEATHEN, ISOLAN = "  Faction: Heathen\n", "  Faction: Isolan\n"


def marked(record: str, faction: str = HEATHEN) -> str:
    """The record with its Faction line, where a villager's own lines end."""
    return record.rstrip("\n") + "\n" + faction + "\n"


def birth(number: int, child: str, mother, father, faction: str = "") -> str:
    return (f"Birth {number}\n  Child: {child}\n    Sex: Male\n    Head: 3\n    Body: 3\n"
            f"  Mother: {mother.name}\n    Head: {mother.head}\n    Body: {mother.body}\n"
            f"  Father: {father.name}\n    Head: {father.head}\n    Body: {father.body}\n{faction}\n")


def arrived(number: int, name: str, how: str, faction: str = "") -> str:
    return (f"Arrived {number}\n  Name: {name}\n{faction}  Age at arrival: 400\n  Sex: Male\n  Head: 4\n  Body: 4\n"
            f"  How: {how}\n\n")


def disappeared(name: str, what: str, faction: str = "") -> str:
    return (f"Disappeared\n  Name: {name}\n{faction}  Age: 500\n  Sex: Male\n  What happened: {what}\n"
            "  Head: 5\n  Body: 5\n\n")


def couple(first, second) -> str:
    who = "".join(f"  {label}: {s.name}\n    Age: {s.age}\n    Sex: {s.sex}\n    Head: {s.head}\n    Body: {s.body}\n"
                  for label, s in (("First", first), ("Second", second)))
    return f"Couple formed\n{who}{HEATHEN}\n"


class Camp(Base):
    def camp(self, count: int = 4):
        """The fixture village with its first `count` differently named villagers made Heathens."""
        v = self.village("huttest", 5)
        data = bytearray(v.save_path(1).read_bytes())
        entries, people = v.entries(bytes(data)), v.people(bytes(data))
        names = [s.name for s in people]
        chosen = [k for k, s in enumerate(people) if names.count(s.name) == 1][:count]
        self.assertEqual(len(chosen), count)
        for k, at in enumerate(entries):
            data[at + gen.VV5_FACTION_FROM_NAME] = int(k in chosen)
        v.write_save(1, bytes(data))
        return v, [entries[k] for k in chosen], [people[k] for k in chosen], \
            [s for k, s in enumerate(people) if k not in chosen]

    def edit(self, v, *changes) -> None:
        data = bytearray(v.save_path(1).read_bytes())
        for kind, at, value in changes:
            struct.pack_into(kind, data, at, value)
        v.write_save(1, bytes(data))

    def couples_file(self, v, pairs, slot: int = 1, version: int = 1, extra: bytes = b"") -> Path:
        data = v.save_path(1).read_bytes()
        ids = [[ln._title_identity(data, at, ln.FIELDS[5]) if isinstance(at, int) else 7 for at in pair]
               for pair in pairs]
        path = ln._data_file(v.folder, "Heathen Couples", "Heathen Couples - Save 1.dat")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(struct.pack("<4s4I", b"VHC1", version, 5, len(ids), slot)
                         + b"".join(struct.pack("<4I", a, b, 400, 0) for a, b in ids) + extra)
        return path


class TheLiving(Camp):
    def test_only_the_saves_heathens_are_the_tribe(self) -> None:
        v, _at, heathens, believers = self.camp()
        tribe = page.load(v.folder, 1)
        self.assertEqual(sorted(p.name for p in tribe.living), sorted(s.name for s in heathens))
        text = page.page(tribe)
        self.assertIn("Living Heathens: 4\n", text)
        for s in believers:
            if s.name not in {h.name for h in heathens}:
                self.assertNotIn(f"\n{s.name},", text)

    def test_sizes_eldest_and_age_edges(self) -> None:
        v, at, _heathens, _ = self.camp()
        ages = (14 * 20 - 1, 14 * 20, 900, 1200)
        self.edit(v, *(("<i", a + v.age_at, age) for a, age in zip(at, ages)))
        tribe = page.load(v.folder, 1)
        self.assertEqual((len(tribe.children), len(tribe.grown)), (1, 3))
        self.assertEqual(tribe.living[0].age, 1200)
        text = page.page(tribe)
        self.assertIn("Children under 14: 1\n", text)
        self.assertIn(f"Eldest: {tribe.living[0].name} (60 years old)\n", text)

    def test_masters_are_the_games_own_level(self) -> None:
        v, at, heathens, _ = self.camp()
        offset, is_float = cs.SKILLS[5]
        self.assertTrue(is_float)
        skills = range(len(cs.SKILL_NAMES[5]))
        self.edit(v, *(("<f", a + offset + 4 * k, 0.0) for a in at for k in skills),
                  ("<f", at[0] + offset, 88.0), ("<f", at[1] + offset, 87.0))
        text = page.page(page.load(v.folder, 1))
        job = gen.JOB_OF_SKILL[cs.SKILL_NAMES[5][0]]
        self.assertIn(f"{heathens[0].name}: Master {job}\n", text)
        self.assertNotIn(f"{heathens[1].name}: Master", text)

    def test_a_village_without_heathens(self) -> None:
        v, at, _h, _b = self.camp()
        self.edit(v, *(("<B", a + gen.VV5_FACTION_FROM_NAME, 0) for a in at))
        text = page.page(page.load(v.folder, 1))
        self.assertIn("No Heathen lives at the camp.", text)
        self.assertIn("No couples right now.", text)


class Couples(Camp):
    def test_a_couple_is_named_with_their_children(self) -> None:
        v, at, h, _ = self.camp()
        self.couples_file(v, [(at[0], at[1])])
        v.births(birth(1, "Kidlo", h[0], h[1], HEATHEN))
        tribe = page.load(v.folder, 1)
        self.assertEqual([{a.name, b.name} for a, b in tribe.couples], [{h[0].name, h[1].name}])
        self.assertIn(", 1 child together\n", page.page(tribe))

    def test_a_partner_no_longer_there_is_no_couple(self) -> None:
        v, at, _h, _ = self.camp()
        self.couples_file(v, [(at[0], None)])
        self.assertEqual(page.load(v.folder, 1).couples, [])

    def test_a_file_of_another_save_version_or_length_is_not_read(self) -> None:
        v, at, _h, _ = self.camp()
        for how in ({"slot": 2}, {"version": 2}, {"extra": b"\0" * 4}):
            with self.subTest(how):
                self.couples_file(v, [(at[0], at[1])], **how)
                self.assertEqual(page.load(v.folder, 1).couples, [])
        self.assertEqual(page.couple_identities(b"VHC1", 1), [])


class WhatHappened(Camp):
    def test_every_way_in_and_out_is_counted_as_what_it_is(self) -> None:
        for faction, word, an in ((HEATHEN, "Heathen", "a"), (ISOLAN, "Isolan", "an")):
            with self.subTest(word):
                v, _at, h, believers = self.camp()
                v.births(
                    birth(1, "Kidlo", h[0], h[1], faction) + birth(2, "Kidla", h[0], h[1], faction)     # twins
                    + birth(3, "Oura", believers[0], believers[1])                                      # yours
                    + arrived(1, "Newa", f"Arrived at the {word} camp with 2 others", faction)
                    + arrived(2, "Newb", f"Replaced {an} {word} who died of old age", faction)
                    + arrived(3, "Conva", f"Converted from the {word}s")
                    + arrived(4, "Foundo", "Founder", faction) + arrived(5, "Barrelo", "Barrel O' Babies")
                    + couple(h[0], h[1]).replace(HEATHEN, faction))
                v.deaths(
                    marked(death(1, "Olda", 6, 6, age=1300), "  Cause of death: Old age\n" + faction)
                    + death(2, "Ourdead", 7, 7)
                    + disappeared("Lefto", f"Left the tribe: became {an} {word}")
                    + disappeared("Losto", "The Spa", faction) + disappeared("Ourlost", "The Spa"))
                c = page.load(v.folder, 1).counts
                self.assertEqual(
                    (c.births, c.arrivals, c.joined_yours, c.came_from_yours, c.deaths, c.disappeared, c.couples_formed),
                    (2, 2, 1, 1, 1, 1, 1))
                text = page.page(page.load(v.folder, 1))
                self.assertIn("Olda, died at 65, Old age\n", text)
                self.assertNotIn("Ourdead", text)

    def test_a_record_kept_in_an_older_folder_too_counts_once(self) -> None:
        """Codex, PR #1066: an upgrade may keep the same records in both folder names."""
        v, _at, h, _ = self.camp()
        dead = marked(death(1, "Olda", 6, 6, age=1300), "  Cause of death: Old age\n" + HEATHEN)
        births = birth(1, "Kidlo", h[0], h[1], HEATHEN)
        pair = couple(h[0], h[1])
        shared = v.folder / "Virtual Villagers Fun Patcher Logs"
        for path, old in ((v.deaths(dead), "Deaths"), (v.births(births + pair + pair), "Tribe Parental Records")):
            copy = shared / old / path.name.replace("Births and Conceptions Log", "Parentage Log")
            copy.parent.mkdir(parents=True)
            copy.write_bytes(path.read_bytes())
        tribe = page.load(v.folder, 1)
        self.assertEqual((tribe.counts.deaths, tribe.counts.births, tribe.counts.couples_formed), (1, 1, 2),
                         "two alike in one folder stay two")
        self.assertEqual([d.name for d in tribe.dead], ["Olda"])

    def test_another_villages_records_in_the_slot_are_not_counted(self) -> None:
        v, _at, h, _ = self.camp()
        path = v.births(birth(1, "Kidlo", h[0], h[1], HEATHEN))
        raw = path.read_bytes().decode("latin-1")
        path.write_bytes(raw.replace(v.header, "Village: Erased Tribe (Save 1)").encode("latin-1"))
        self.assertEqual(page.load(v.folder, 1).counts.births, 0)

    def test_nothing_is_written(self) -> None:
        v, at, h, _ = self.camp()
        self.couples_file(v, [(at[0], at[1])])
        v.births(birth(1, "Kidlo", h[0], h[1], HEATHEN))
        before = v.state()
        page.page(page.load(v.folder, 1))
        self.assertEqual(v.state(), before)

    def test_a_missing_save_is_a_plain_error(self) -> None:
        v, _at, _h, _ = self.camp()
        v.save_path(1).unlink()
        with self.assertRaises(gen.GenealogyError):
            page.load(v.folder, 1)


class Generations(unittest.TestCase):
    def person(self, pid, heathen=True, father=None, mother=None) -> gen.Person:
        return gen.Person(pid, f"P{pid}", pid, pid, alive=True, heathen=heathen, father=father, mother=mother)

    def test_counted_through_heathen_parents_only(self) -> None:
        people = {p.id: p for p in (
            self.person(1), self.person(2), self.person(3, father=1, mother=2), self.person(4, father=3),
            self.person(5, heathen=False), self.person(6, father=5))}
        self.assertEqual(page.generations(people), {1: 1, 2: 1, 3: 2, 4: 3, 6: 1})

    def test_a_damaged_loop_of_parents_ends(self) -> None:
        people = {p.id: p for p in (self.person(1, father=2), self.person(2, father=1), self.person(3, father=3))}
        self.assertEqual(set(page.generations(people)), {1, 2, 3})


class TheTool(unittest.TestCase):
    def test_the_button_offers_new_believers_only(self) -> None:
        source = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        self.assertIn('text="Heathen Tribe...",', source)
        self.assertIn('self._help_button(stew_tools, "heathen_tribe")', source)
        self.assertIn("only_game=tribe_page.GAME",
                      (ROOT / "src" / "vv5_heathen_tribe_window.py").read_text(encoding="utf-8"))

    def test_the_windows(self) -> None:
        done = subprocess.run([sys.executable, "-X", "utf8", "-c", CHILD, str(ROOT / "src")],
                              capture_output=True, text=True, timeout=120)
        if done.returncode == NO_TK:
            self.skipTest(f"no Tk display: {done.stderr.strip()[-200:]}")
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertEqual(done.stdout.split("\n")[:4],
                         ["['Virtual Villagers - New Believers']", "True True True", "== Two ==", "disabled True"])


CHILD = r"""
import sys, tkinter, tempfile
from tkinter import ttk
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1])
import scroll_both, vv_save_backup, vv_tribe_rename
import vv5_heathen_tribe_window as w
vv_save_backup.documents_folder = lambda: Path(tempfile.gettempdir())
vv_save_backup.find_save_folders = lambda title, where: []
try:
    root = tkinter.Tk()
except tkinter.TclError as exc:
    print(exc, file=sys.stderr)
    sys.exit(3)
root.geometry("200x100+0+0")
root.builds = [SimpleNamespace(id=g.title, title=g.title) for g in vv_tribe_rename.GAMES]
root.all_folder_vars = {b.id: tkinter.StringVar() for b in root.builds}
root.exe_var = tkinter.StringVar()


def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)


w.open_heathen_tribe(root, None)
dialog = next(c for c in root.winfo_children() if isinstance(c, tkinter.Toplevel))
print([list(c.cget("values")) for c in walk(dialog) if isinstance(c, ttk.Combobox)][0])
dialog.destroy()
window = w.show_page(root, "T", "== One ==\n" + "line\n" * 200, lambda: "== Two ==\nline\n")
for _ in range(8):
    window.update()
shown = {str(b.cget("orient")): bool(b.winfo_ismapped()) for b in walk(window) if isinstance(b, scroll_both.AlwaysScrollbar)}
print(shown.get("vertical"), shown.get("horizontal"), window.resizable() == (True, True))
window.tribe_refresh()
print(window.tribe_box.get("1.0", "1.end"))
print(window.tribe_box.cget("state"), bool(window.tribe_box.tag_ranges("heading")))
root.destroy()
"""


if __name__ == "__main__":
    unittest.main()
