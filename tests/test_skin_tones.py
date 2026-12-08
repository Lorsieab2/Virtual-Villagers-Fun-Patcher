"""Skin tones: the tone table, the inheritance rule and the per-save file.

THE RULE IS THE GAMES' OWN HEAD RULE (the owner, 2026-11-26: "babies conceived from two parents inherit
skin tones same as head rules").  HeadRule runs each later game's own head roll out of its stock executable
(unicorn; the creator's code from its `push 100` to the body roll, rand() answered from a list) for every
pair of parents' heads and every roll, and compares it with src/vv_skin_tones.py head_rule.  Inherit then
holds vv_skin_tones.inherit to that same rule on the tone numbers, and the DLL's rule
(native/vvfp_skin_tones/skin_tone_rules.h, run by the harness) to inherit.

THE DATA DLL, by native/vvfp_skin_tones/skin_tone_harness.c on real files in a fresh folder under %TEMP%
(scripts/build_skin_tone_harness.ps1): founders and arrivals random, a baby its parents' by the rule, the
tone rolled at the conception kept for the held baby and given unchanged at the birth, twins alike, the
file's shape, the tone following its villager, Change Appearance's set, the Revive read and write.
"""
from __future__ import annotations

import struct
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_skin_tones as tones  # noqa: E402

STOCK = {2: "Virtual Villagers - The Lost Children.exe", 3: "Virtual Villagers - The Secret City.exe",
         4: "Virtual Villagers - The Tree of Life.exe", 5: "Virtual Villagers - New Believers.exe"}
# Each creator's head roll: its `push 100` and the body roll's push that follows the head (the same sites
# tests/test_game_mechanics_genetics.py pins byte for byte).
HEAD_ROLL = {2: (0x44CBAB, 0x44CC35), 3: (0x4564A7, 0x456520), 4: (0x45F235, 0x45F2AE), 5: (0x46853A, 0x4685B3)}
RULES_H = ROOT / "native" / "vvfp_skin_tones" / "skin_tone_rules.h"


def stock(game: int):
    for folder in (ROOT / "inputs" / f"vv{game}-stock-copy", ROOT / "research" / "stock-executables"):
        path = folder / STOCK[game]
        if path.is_file():
            return path
    return None


class Table(unittest.TestCase):
    def test_ten_tones_light_to_dark(self) -> None:
        self.assertEqual(tones.TONE_COUNT, 10)
        self.assertEqual([row[0] for row in tones.TONE_TABLE],
                         ["Porcelain", "Fair", "Light golden", "Light olive", "Copper", "Warm brown", "Medium brown",
                          "Deep brown", "Dark", "Ebony"])
        lightness = [row[2] for row in tones.TONE_TABLE]
        self.assertEqual(lightness, sorted(lightness, reverse=True))
        for _name, _hex, L, chroma, hue in tones.TONE_TABLE:
            self.assertTrue(0.2 < L < 0.96 and 0.02 < chroma < 0.12 and 15 < hue < 80, (L, chroma, hue))   # Porcelain is rosy pink (hue 18): the owner, 2026-11-29

    def test_names(self) -> None:
        self.assertEqual(tones.tone_name(5), "Copper")
        self.assertEqual(tones.tone_name(0), "Default/Base Game")
        self.assertEqual(tones.tone_name(tones.TONE_GAMES_OWN), "Default/Base Game")

    def test_porcelain_is_the_owners_lighter_one(self) -> None:
        """The owner, 2026-12-04: Porcelain lit #fbe3d7, its shading the pink of #f2cfcf."""
        import vv_skin_tone_art as art
        self.assertEqual(tones.TONE_TABLE[0][:2], ("Porcelain", "#fbe3d7"))
        self.assertEqual(art.SHADOW_TINT, {"Porcelain": "#f2cfcf"})
        lit = art.shade(0.0, tones.TONE_TABLE[0], 0.2, 0.1)
        deep = art.shade(-0.2, tones.TONE_TABLE[0], 0.2, 0.1)
        self.assertGreater(deep[0] - deep[2], lit[0] - lit[2] - 1, "the shadow is no less pink than the lit skin")


class Scale(unittest.TestCase):
    """The owner, 2026-12-04: "Game default's skin tone is considered a tone, sort it by color within the skin tone
    scale. it can be inherited by villagers too." """

    def test_the_game_s_own_place(self) -> None:
        # The owner, 2026-12-04: "i think default should be skin tone 1, then porcelain etc."
        for game in range(1, 6):
            self.assertEqual(tones.scale(game), [15, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])

    def test_rank_and_tone_are_one_to_one(self) -> None:
        for game in range(1, 6):
            for place in range(1, tones.SCALE + 1):
                self.assertEqual(tones.rank(game, tones.tone_at(game, place)), place)
            for bad in (0, 11, 14, 16, -1):
                self.assertEqual(tones.rank(game, bad), 0)

    def test_the_dll_has_the_same_places(self) -> None:
        text = RULES_H.read_text(encoding="utf-8")
        self.assertIn("(void)game;" + chr(10) + "    return 1;", text)
        self.assertIn("#define VVFP_SKIN_TONE_SCALE (VVFP_SKIN_TONE_COUNT + 1)", text)


class RandomInheritance(unittest.TestCase):
    """The owner, 2026-12-04: a Random inheritance toggle with a "chance of random skin tone" slider; Owner's
    Defaults on at 50 ("maybe for owners defaults there should be a 50:50 random:head inheritance chance.")."""

    def test_owners_defaults_are_fifty_fifty(self) -> None:
        import vv_fun_patcher_gui as gui
        self.assertEqual(gui.SKIN_TONE_RANDOM_OWNERS_DEFAULT, 50)

    def test_the_chance(self) -> None:
        for game in (1, 5):
            for rr in range(100):
                for rn in range(11):
                    self.assertEqual(tones.newborn(game, 6, 2, 0, rr, 50, 1, rn), tones.inherit(game, 6, 2, 50, 1, rn))
                    self.assertEqual(tones.newborn(game, 6, 2, 100, rr, 50, 1, rn), tones.tone_at(game, rn + 1))
            got = {tones.newborn(game, 6, 2, 100, 0, 50, 1, rn) for rn in range(11)}
            self.assertEqual(got, set(range(1, 11)) | {15}, "all eleven, Default/Base Game included")

    def test_the_file(self) -> None:
        self.assertEqual(tones.random_text(0), "0\n")
        self.assertEqual(tones.random_text(100), "100\n")
        for bad in (101, -1, True, "3", 2.0):
            with self.assertRaises(ValueError):
                tones.random_text(bad)
        text = RULES_H.read_text(encoding="utf-8")
        self.assertIn(f'#define VVFP_SKIN_TONE_RANDOM_FILE "{tones.RANDOM_FILE}"', text)

    def test_the_dll_has_the_same_numbers(self) -> None:
        text = RULES_H.read_text(encoding="utf-8")
        self.assertIn(f"#define VVFP_SKIN_TONE_COUNT {tones.TONE_COUNT}\n", text)
        self.assertIn(f"#define VVFP_SKIN_TONE_GAMES_OWN {tones.TONE_GAMES_OWN}\n", text)
        self.assertIn(f'#define VVFP_SKIN_TONE_WORD "{tones.LOG_WORD}"', text)
        self.assertIn(f'#define VVFP_SKIN_TONE_GAMES_OWN_NAME "{tones.GAMES_OWN_NAME}"', text)
        names = text.split("#define VVFP_SKIN_TONE_NAMES {", 1)[1].split("}", 1)[0].replace("\\\n", " ")
        self.assertEqual([n.strip().strip('"') for n in names.split(",")], [row[0] for row in tones.TONE_TABLE])
        store = (ROOT / "native" / "vvfp_skin_tones" / "vvfp_skin_tones.c").read_text(encoding="utf-8")
        self.assertIn(f"#define HL_MAGIC 0x{tones.MAGIC:08X}u", store)
        self.assertIn(f"#define HL_MAGIC_ONE_BYTE 0x{tones.MAGIC_ONE_BYTE:08X}u", store)
        self.assertIn(f'#define HL_KIND "{tones.FOLDER}"', store)


class TwinsAndTriplets(unittest.TestCase):
    """The owner, 2026-12-08: "twins and triplets can get either the same skin tone, inherit from parents or random
    skin tone!!! (PUT A SETTING IN SKIN TONE SETTINGS!!!!!!!!) FOR OWNERS DEFAULTS  EQUAL CHANCE OF ALL 3 OUTCOMES",
    then "OH AND PUT A SLIDER SO WE CAN ADJUST THE CHANCE OF EACH OUTCOME!!!!! 0-100".  Each multiple birth rolls ONE
    outcome, slider / sum of the three; all three 0 falls back to Same tone."""

    TWINS_H = ROOT / "native" / "vvfp_skin_tones" / "skin_tone_twins.h"

    def counts(self, same, inherit, random, rolls):
        got = [tones.twins_outcome(same, inherit, random, roll) for roll in range(rolls)]
        return [got.count(o) for o in (tones.TWINS_SAME, tones.TWINS_INHERIT, tones.TWINS_RANDOM)]

    def test_each_outcome_is_its_slider_over_the_sum(self):
        for weights in ((100, 0, 0), (0, 100, 0), (0, 0, 100), (100, 100, 100), (35, 65, 0), (5, 0, 95),
                        (30, 30, 40), (100, 50, 25), (5, 5, 5)):
            total = sum(weights)
            with self.subTest(weights=weights):
                # Every roll over whole cycles of the sum: each outcome exactly its slider's share.
                self.assertEqual(self.counts(*weights, total * 7), [w * 7 for w in weights])

    def test_all_three_zero_is_same_tone(self):
        self.assertEqual(self.counts(0, 0, 0, 500), [500, 0, 0])
        self.assertEqual(tones.twins_percentages(0, 0, 0), (100, 0, 0))

    def test_numbers_out_of_range_are_held(self):
        self.assertEqual(self.counts(250, 0, -5, 100), [100, 0, 0])
        self.assertEqual(self.counts(0, 400, 100, 200), [0, 100, 100])

    def test_the_percentages_shown(self):
        self.assertEqual(tones.twins_percentages(100, 100, 100), (33, 33, 33))
        self.assertEqual(tones.twins_percentages(100, 0, 0), (100, 0, 0))
        self.assertEqual(tones.twins_percentages(35, 65, 0), (35, 65, 0))
        self.assertEqual(tones.twins_percentages(50, 25, 25), (50, 25, 25))
        self.assertEqual(tones.twins_percentages(5, 0, 10), (33, 0, 67))
        import vv_fun_patcher_gui as gui
        self.assertEqual(gui.skin_tone_twins_chances_text((100, 100, 100)), "Chance of each: 33% / 33% / 33%")

    def test_one_outcome_for_the_whole_birth(self):
        """The extra babies' tones follow from the one outcome: Same tone gives the first baby's tone to every one,
        Each random any of the eleven, Each inherits the newborn rule (Random inheritance included)."""
        for game in (1, 5):
            for rn in range(11):
                for rr in (0, 19, 20, 99):
                    self.assertEqual(tones.extra_baby(game, tones.TWINS_SAME, 7, 2, 8, 20, rr, 50, 1, rn), 7)
                    self.assertEqual(tones.extra_baby(game, tones.TWINS_RANDOM, 7, 2, 8, 20, rr, 50, 1, rn),
                                     tones.tone_at(game, rn + 1))
                    self.assertEqual(tones.extra_baby(game, tones.TWINS_INHERIT, 7, 2, 8, 20, rr, 50, 1, rn),
                                     tones.newborn(game, 2, 8, 20, rr, 50, 1, rn))
            got = {tones.extra_baby(game, tones.TWINS_RANDOM, 7, 2, 8, 0, 0, 50, 1, rn) for rn in range(11)}
            self.assertEqual(got, set(range(1, 11)) | {15}, "Each random: all eleven, Default/Base Game included")

    def test_the_file(self):
        self.assertEqual(tones.twins_text((100, 0, 0)), "100 0 0\n")
        self.assertEqual(tones.twins_text((100, 100, 100)), "100 100 100\n")
        self.assertEqual(tones.twins_text([0, 35, 65]), "0 35 65\n")
        for bad in ((101, 0, 0), (3, 0, 0), (-5, 0, 0), (100, 0), (True, 0, 0), ("5", 0, 0), 5):
            with self.assertRaises(ValueError):
                tones.twins_text(bad)
        text = self.TWINS_H.read_text(encoding="utf-8")
        self.assertIn(f'#define VVFP_SKIN_TONE_TWINS_FILE "{tones.TWINS_FILE}"', text)
        self.assertIn(f"#define VVFP_SKIN_TONE_TWINS_SAME {tones.TWINS_SAME}\n", text)
        self.assertIn(f"#define VVFP_SKIN_TONE_TWINS_INHERIT {tones.TWINS_INHERIT}\n", text)
        self.assertIn(f"#define VVFP_SKIN_TONE_TWINS_RANDOM {tones.TWINS_RANDOM}\n", text)
        names = text.split("#define VVFP_SKIN_TONE_TWINS_NAMES {", 1)[1].split("}", 1)[0]
        self.assertEqual(tuple(n.strip().strip('"') for n in names.split(",")), tones.TWINS_NAMES)
        log = (ROOT / "native" / "shared" / "skin_tone.h").read_text(encoding="utf-8")
        self.assertIn(f'#define VVFP_SKIN_TWINS_LOG_LABEL "{tones.TWINS_LOG_LABEL}: "', log)

    def test_the_labels_are_the_agreed_ones(self):
        """The VF patchers copy this shape: the labels, steps and defaults must not drift."""
        import vv_fun_patcher_gui as gui
        self.assertEqual(gui.SKIN_TONE_TWINS_LABEL, "Twins and triplets")
        self.assertEqual(gui.SKIN_TONE_TWINS_SLIDER_LABELS, tones.TWINS_NAMES)
        self.assertEqual(tones.TWINS_NAMES, ("Same tone", "Each inherits from the parents", "Each random"))
        self.assertEqual((gui.SKIN_TONE_TWINS_STEP, tones.TWINS_STEP), (5, 5))

    def test_defaults_and_owners_defaults(self):
        import vv_fun_patcher as vfp
        import vv_fun_patcher_gui as gui
        self.assertEqual(tones.TWINS_DEFAULT, (100, 0, 0))
        self.assertEqual(vfp.SKIN_TONE_TWINS_DEFAULT, (100, 0, 0), "plain defaults: nothing changes")
        self.assertEqual(tones.TWINS_OWNERS_DEFAULT, (100, 100, 100))
        self.assertEqual(gui.SKIN_TONE_TWINS_OWNERS_DEFAULT, (100, 100, 100), "Owner's Defaults: an equal chance")
        source = (ROOT / "src" / "vv_fun_patcher_gui.py").read_text(encoding="utf-8")
        owners = source[source.index("    def _owners_default_fun_patches("):]
        owners = owners[:owners.index("\n    def ", 10)]
        self.assertIn("App._set_skin_tone_twins(self, SKIN_TONE_TWINS_OWNERS_DEFAULT)", owners)
        defaults = source[source.index("    def _default_fun_patches("):]
        defaults = defaults[:defaults.index("\n    def ", 10)]
        self.assertIn("App._set_skin_tone_twins(self, SKIN_TONE_TWINS_DEFAULT)", defaults)
        select_all = source[source.index("    def _select_all_fun_patches("):]
        select_all = select_all[:select_all.index("\n    def ", 10)]
        self.assertNotIn("twins", select_all, "Select All leaves the sliders where they are")

    def test_the_settings_round_trip(self):
        import vv_fun_patcher_gui as gui
        self.assertEqual(gui.saved_skin_tone_twins({}), (100, 0, 0))
        saved = dict(zip(gui.SKIN_TONE_TWINS_KEYS, (35, 65, 0)))
        self.assertEqual(gui.saved_skin_tone_twins(json_round_trip(saved)), (35, 65, 0))
        self.assertEqual(gui.saved_skin_tone_twins({"skin_tone_twins_same": 7, "skin_tone_twins_inherit": True,
                                                    "skin_tone_twins_random": 140}), (100, 0, 0),
                         "a value that is no slider's place is that slider's default")
        self.assertEqual(gui.saved_skin_tone_twins({"skin_tone_twins_same": 0, "skin_tone_twins_inherit": 0,
                                                    "skin_tone_twins_random": 0}), (0, 0, 0))
        for raw, snapped in ((0, 0), (2.4, 0), (2.5, 5), (47, 45), (48, 50), (99, 100), (130, 100), (-4, 0),
                             ("x", 0)):
            self.assertEqual(gui.snap_skin_tone_twins(raw), snapped, raw)

    def test_the_patch_writes_the_sliders_beside_the_companion(self):
        import tempfile
        import vv_fun_patcher as vfp
        rows = [p for p in vfp.load_fun_patches() if p.id == "vv4_skin_tones"]
        self.assertEqual(len(rows), 1)
        was = vfp.skin_tone_twins()
        try:
            vfp.set_skin_tone_twins((35, 65, 0))
            with tempfile.TemporaryDirectory() as folder:
                vfp._write_skin_tone_choice(Path(folder), rows)
                written = [p for p in Path(folder).rglob(tones.TWINS_FILE)]
                self.assertEqual(len(written), 1)
                self.assertEqual(written[0].read_text(encoding="ascii"), "35 65 0\n")
                self.assertEqual(written[0].parent, next(Path(folder).rglob(tones.RANDOM_FILE)).parent,
                                 "beside the companion, with the other skin tone settings")
            self.assertEqual(vfp._skin_tone_preferred_in(rows)["skin_tone_twins"], [35, 65, 0], "in the patch log")
            for bad in ((101, 0, 0), (3, 0, 0), (100, 0)):
                with self.assertRaises(vfp.PatcherError):
                    vfp.set_skin_tone_twins(bad)
            self.assertEqual(vfp.skin_tone_twins(), (35, 65, 0), "a refused value changes nothing")
        finally:
            vfp.set_skin_tone_twins(was)
        import patcher_files
        self.assertIn(tones.TWINS_FILE, patcher_files.PATCHER_SETTINGS)
        self.assertEqual(vfp.SKIN_TONES_TWINS_FILE, tones.TWINS_FILE)

    def test_the_command_line(self):
        import vv_fun_patcher as vfp
        source = (ROOT / "src" / "vv_fun_patcher.py").read_text(encoding="utf-8")
        self.assertIn('"--skin-tone-twins"', source)
        self.assertIn("set_skin_tone_twins(tuple(args.skin_tone_twins))", source)
        self.assertTrue(callable(vfp.set_skin_tone_twins))


def json_round_trip(data):
    import json
    return json.loads(json.dumps(data))


class SexChange(unittest.TestCase):
    """Codex on #900: the tone file's identity holds the sex, so a sex change must be told to this DLL, or the
    villager would be given a new random tone.  The harness proves the DLL carries it (Harness, "A sex change")."""

    def test_the_dll_is_told(self) -> None:
        text = (ROOT / "native" / "shared" / "sex_change.h").read_text(encoding="utf-8")
        owners = text[text.index("VV_SEX_OWNERS[] = {"):]
        owners = owners[:owners.index("};")]
        self.assertIn('"VVFP Skin Tones.dll"', owners)

    def test_the_dll_exports_the_answer(self) -> None:
        text = (ROOT / "native" / "vvfp_skin_tones" / "vvfp_skin_tones.def").read_text(encoding="utf-8")
        self.assertIn("VvfpVillagerSexChanged=_VvfpVillagerSexChanged@16", text)


class PreferredTone(unittest.TestCase):
    """The owner, 2026-11-28: "Preferred skin tone" -- no preference (random), or a tone most (4 in 5) randomly made
    villagers get; the rest random."""

    def test_no_preference_is_every_tone_alike(self) -> None:
        for game in (1, 5):
            for preferred in (0, 11, 14, -1):
                self.assertEqual([tones.random_tone(game, preferred, r100, rn) for r100 in (0, 99) for rn in range(11)],
                                 tones.scale(game) * 2)

    def test_four_in_five_get_the_preferred_tone(self) -> None:
        for game in (1, 5):
            for preferred in list(range(1, tones.TONE_COUNT + 1)) + [15]:
                got = [tones.random_tone(game, preferred, r100, rn) for r100 in range(100) for rn in range(100)]
                self.assertEqual(got.count(preferred), 80 * 100)
                rest = [t for t in got if t != preferred]
                self.assertEqual({t: rest.count(t) for t in set(rest)},
                                 {t: 20 * 10 for t in tones.scale(game) if t != preferred},
                                 "the rest: the other ten alike")

    def test_the_percent_is_the_dlls(self) -> None:
        text = (ROOT / "native" / "vvfp_skin_tones" / "skin_tone_rules.h").read_text(encoding="utf-8")
        self.assertIn(f"#define VVFP_SKIN_TONE_PREFERRED_PERCENT {tones.PREFERRED_PERCENT}u", text)
        self.assertIn(f'#define VVFP_SKIN_TONE_CHOICE_FILE "{tones.CHOICE_FILE}"', text)

    def test_the_file(self) -> None:
        self.assertEqual(tones.choice_text(0), "0\n")
        self.assertEqual(tones.choice_text(10), "10\n")
        self.assertEqual(tones.choice_text(15), "15\n")
        for bad in (11, 14, -1, True, "3", 2.0):
            with self.assertRaises(ValueError):
                tones.choice_text(bad)


class Inherit(unittest.TestCase):
    def test_it_is_the_head_rule_on_the_ranks(self) -> None:
        """The head rule on each tone's place in the game's scale, held to the scale; 5 in 100 any of the eleven."""
        for game in (1, 3, 5):
            line = tones.scale(game)
            for father in line:
                for mother in line:
                    for r100 in (0, 4, 5, 50, 99):
                        for r3 in range(3):
                            for rn in range(tones.SCALE):
                                got = tones.inherit(game, father, mother, r100, r3, rn)
                                if r100 < 5:
                                    self.assertEqual(got, line[rn])
                                else:
                                    a, b = line.index(father), line.index(mother)
                                    head = tones.head_rule(a + 1, b + 1, r100, r3, rn, count=30)
                                    self.assertEqual(got, line[min(max(head, 1), tones.SCALE) - 1])

    def test_default_base_game_is_inherited(self) -> None:
        for game in (1, 5):
            base = tones.base_rank(game)
            for r3 in range(3):
                self.assertEqual(tones.inherit(game, 15, 15, 50, r3, 0), tones.tone_at(game, base + r3 - 1))

    def test_a_parent_not_known(self) -> None:
        for game in (1, 5):
            for r3 in range(3):
                want = tones.tone_at(game, tones.rank(game, 6) + r3 - 1)
                self.assertEqual(tones.inherit(game, 0, 6, 50, r3, 0), want)        # the other parent's, +-1
                self.assertEqual(tones.inherit(game, 6, 0, 50, r3, 0), want)
                self.assertEqual(tones.inherit(game, 99, 6, 50, r3, 0), want)
            self.assertEqual({tones.inherit(game, 0, 0, 50, 1, rn) for rn in range(11)}, set(tones.scale(game)))

    def test_nothing_depends_on_which_parent(self) -> None:
        for game in (1, 5):
            for a in tones.scale(game):
                for b in tones.scale(game):
                    self.assertEqual(tones.inherit(game, a, b, 50, 1, 0), tones.inherit(game, b, a, 50, 1, 0))


class HeadRule(unittest.TestCase):
    """Each later game's own head roll, run from its stock executable."""

    def roll(self, game: int):
        try:
            import pefile
            import unicorn
            from unicorn import x86_const as x
        except ImportError:
            self.skipTest("unicorn / pefile are not installed")
        path = stock(game)
        if path is None:
            self.skipTest(f"no stock VV{game} executable")
        pe = pefile.PE(str(path))
        base = pe.OPTIONAL_HEADER.ImageBase
        image = pe.get_memory_mapped_image()
        start, stop = HEAD_ROLL[game]
        code = image[start - base:start - base + 7]
        self.assertEqual(code[:3], b"\x6a\x64\xe8")                             # push 100; call rand
        rand = start + 7 + struct.unpack_from("<i", code, 3)[0]
        size = (len(image) + 0xFFFF) & ~0xFFFF
        stack, record = 0x10000000, 0x20000000
        esp = stack + 0x10000
        # One machine for the whole game: the image, a stack and a record, set back before every roll.
        mu = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
        mu.mem_map(base, size)
        mu.mem_write(base, bytes(image))
        mu.mem_map(stack, 0x20000)
        mu.mem_map(record, 0x100000)
        state = {"queue": [], "reads": [], "writes": []}

        def on_code(uc, address, _size, _user):
            uc.reg_write(x.UC_X86_REG_EAX, state["queue"].pop(0))
            sp = uc.reg_read(x.UC_X86_REG_ESP)
            uc.reg_write(x.UC_X86_REG_EIP, struct.unpack("<I", uc.mem_read(sp, 4))[0])
            uc.reg_write(x.UC_X86_REG_ESP, sp + 4)

        def on_read(uc, _access, address, _size, _value, _user):
            if esp <= address < stack + 0x20000 and address not in state["reads"]:
                state["reads"].append(address)

        def on_write(uc, _access, address, _size, value, _user):
            if record <= address < record + 0x100000:
                state["writes"].append((address, value))

        mu.hook_add(unicorn.UC_HOOK_CODE, on_code, begin=rand, end=rand)
        mu.hook_add(unicorn.UC_HOOK_MEM_READ, on_read)
        mu.hook_add(unicorn.UC_HOOK_MEM_WRITE, on_write)

        def run(values, rolls):
            """The head the roll stores, with the stack dwords at `values` {address: dword} and rand()
            answering `rolls` in turn; the stack addresses it read, in order; the rolls left over."""
            mu.mem_write(stack, bytes(0x20000))
            for address, value in values.items():
                mu.mem_write(address, struct.pack("<i", value))
            mu.reg_write(x.UC_X86_REG_ESP, esp)
            for reg in (x.UC_X86_REG_ESI, x.UC_X86_REG_EDI, x.UC_X86_REG_EBP):    # whichever holds the record
                mu.reg_write(reg, record + 0x40000)
            mu.reg_write(x.UC_X86_REG_EBX, 0)       # the creators of the later three keep 0 in ebx here
            state["queue"], state["reads"], state["writes"] = list(rolls), [], []
            mu.emu_start(start, stop, count=400)
            self.assertEqual(mu.reg_read(x.UC_X86_REG_EIP), stop)
            self.assertTrue(state["writes"], "the roll stored no head")
            head = state["writes"][-1][1]
            return (head - (1 << 32) if head & 0x80000000 else head), list(state["reads"]), list(state["queue"])

        return run

    def check(self, game: int) -> None:
        run = self.roll(game)
        # With every parent value 0 the roll reads all four (both heads, both bodies) and then rolls at random.
        head, reads, left = run({}, [50, 17])
        self.assertEqual((head, left), (17, []))
        self.assertEqual(len(reads), 4, [hex(a) for a in reads])
        # The two the average is made of: the pair whose values move the head.
        pair = None
        for a in range(4):
            for b in range(a + 1, 4):
                if run({reads[a]: 20, reads[b]: 10}, [50, 1, 0])[0] == 15:
                    self.assertIsNone(pair)
                    pair = (reads[a], reads[b])
        self.assertIsNotNone(pair, "no two stack values average into the head")
        for father in (0, 1, 2, 7, 14, 15, 28, 29):
            for mother in (0, 1, 3, 8, 14, 22, 29):
                for r100 in (0, 4, 5, 6, 99):
                    for r3 in range(3):
                        with self.subTest(game=game, father=father, mother=mother, r100=r100, r3=r3):
                            inherits = r100 >= 5 and (father or mother)
                            rolls = [r100, r3, 0] if inherits else [r100, 23]
                            head, _, left = run({pair[0]: father, pair[1]: mother}, rolls)
                            self.assertEqual(head, tones.head_rule(father, mother, r100, r3, 23))
                            self.assertEqual(left, [0] if inherits else [])
        # The other two parent values (the bodies) only decide WHETHER to inherit, never the head.
        others = [a for a in reads if a not in pair]
        head, _, _ = run({others[0]: 9}, [50, 2, 0])
        self.assertEqual(head, 1)                                               # (0 + 0) / 2 + 2 - 1

    def test_the_lost_children(self) -> None:
        self.check(2)

    def test_the_secret_city(self) -> None:
        self.check(3)

    def test_the_tree_of_life(self) -> None:
        self.check(4)

    def test_new_believers(self) -> None:
        self.check(5)

    def test_a_new_home_inherits_nothing(self) -> None:
        """Its creator rolls the head at random by sex (0x43C61F rand(19), 0x43C62A rand(20)) and reads no
        parent: so its tones use the later games' rule."""
        path = ROOT / "research" / "stock-executables" / "Virtual Villagers - A New Home.exe"
        if not path.is_file():
            self.skipTest("no stock A New Home executable")
        try:
            import pefile
        except ImportError:
            self.skipTest("pefile is not installed")
        pe = pefile.PE(str(path))
        image = pe.get_memory_mapped_image()
        base = pe.OPTIONAL_HEADER.ImageBase
        self.assertEqual(image[0x43C61F - base:0x43C61F - base + 2], b"\x6a\x13")
        self.assertEqual(image[0x43C62A - base:0x43C62A - base + 2], b"\x6a\x14")

    def test_a_new_homes_genetics_is_the_same_rule(self) -> None:
        """A New Home's own head rule is the patcher's Genetics (native/vv1_genetics): 5 in 100 any head, else
        the parents' average rounded down (the mother's alone with no father) + rand(3) - 1, held to the range
        -- the rule the tones use."""
        source = (ROOT / "native" / "vv1_genetics" / "vv1_genetics.c").read_text(encoding="utf-8")
        self.assertIn("base = father >= 0 ? (father + mother) / 2 : mother;", source)
        self.assertIn("if (game_rand(100) < 5) {", source)
        self.assertIn("head = base + game_rand(3) - 1;", source)
        rules = (ROOT / "native" / "vvfp_skin_tones" / "skin_tone_rules.h").read_text(encoding="utf-8")
        self.assertIn("if (r100 % 100u < 5u || (father == 0 && mother == 0)) {", rules)
        self.assertIn("rank = (father + mother) / 2 + (int)(r3 % 3u) - 1;", rules)
        line = tones.scale(1)
        for k, mother in enumerate(line):           # the mother's alone: the missing father counts as her
            for r3 in range(3):
                self.assertEqual(tones.inherit(1, 0, mother, 50, r3, 0), line[max(0, min(10, k + r3 - 1))])

    def test_parentage_export_tells_the_tones(self) -> None:
        """Parentage Export calls the conception and the birth (native/shared/skin_tone.h): the conception
        with the carrier and the father it resolved (nobody for the game's own default father), the birth
        after any new name, a second baby of the delivery copying the first."""
        source = (ROOT / "native" / "parentage_export" / "parentage_export.c").read_text(encoding="utf-8")
        self.assertIn("(void)vvfp_skin_conceived(game_id, mother, default_father ? NULL : father);", source)
        birth = source.index("skin_tone_birth(game_id, tone_carrier, child_record);")
        self.assertLess(source.index("number_new_name(game_id, (unsigned char *)child_record);\n    }"), birth)
        self.assertIn("first = last_child;", source)


class File(unittest.TestCase):
    def test_round_trip(self) -> None:
        roster = [0] * 150
        ids = [0] * 150
        values = [0] * 150
        roster[3] = ids[3] = 0x1234
        values[3] = 7
        roster[9] = ids[9] = 0x9999
        values[9] = (4 << 4) | 2                # tone 2, carrying a baby of tone 4
        ids[20] = 0x7777
        values[20] = tones.TONE_GAMES_OWN
        births = [0] * 150
        births[3], births[9] = 5, 2
        data = tones.pack(5, roster, ids, values, births)
        self.assertEqual(len(data), 12 + 150 * 10)
        self.assertEqual(data[:4], b"VST2")
        game, got_roster, got_ids, got_values, got_births = tones.unpack(data)
        self.assertEqual((game, list(got_roster), list(got_ids), list(got_values), list(got_births)),
                         (5, roster, ids, values, births))
        self.assertEqual(tones.birth_tones_by_identity(data), {0x1234: 5, 0x9999: 2})
        # The first layout: no birth bytes; the tones it holds are the birth tones.
        old = b"VST1" + data[4:12 + 150 * 9]
        self.assertEqual(tones.unpack(old)[3], tuple(values))
        self.assertEqual(tones.birth_tones_by_identity(old), {0x1234: 7, 0x9999: 2})
        self.assertEqual(tones.tones_by_identity(data), {0x1234: 7, 0x9999: 2, 0x7777: 0})
        self.assertEqual(tones.pending_baby_tone(values[9]), 4)
        self.assertEqual(tones.pending_baby_tone(values[3]), 0)
        # A promised Default/Base Game baby is a tone (drawn with the game's own art), not "none" (Codex, PR #910).
        self.assertEqual(tones.pending_baby_tone((15 << 4) | 8), tones.TONE_GAMES_OWN)
        import vv_pictures_skin as skin
        self.assertEqual(skin.chosen(5, {"skin": skin.SAVED, "baby_skin": skin.SAVED}, (15 << 4) | 8), (8, 0))
        self.assertEqual(skin.chosen(5, {"skin": skin.SAVED, "baby_skin": skin.SAVED}, (4 << 4) | 8), (8, 4))
        self.assertEqual(skin.chosen(5, {"skin": skin.SAVED, "baby_skin": skin.SAVED}, 8), (8, 8))

    def test_another_shape_is_refused(self) -> None:
        good = tones.pack(2, [0] * 256, [0] * 256, [0] * 256, [0] * 256)
        for bad in (good[:-1], good + b"\0", b"VHL2" + good[4:], good[:4] + struct.pack("<I", 6) + good[8:], b""):
            with self.assertRaises(ValueError):
                tones.unpack(bad)

    def test_the_path(self) -> None:
        self.assertEqual(tones.file_path(Path("X"), 3),
                         Path("X") / "Save 3" / "Data" / "Skin Tones" / "Skin Tones - Save 3.dat")


class Tools(unittest.TestCase):
    """The patcher's tools take the file with its slot (Back Up Saves: tests/test_save_backup.py; the
    renames: tests/test_last_names_masks_worn.py)."""

    def test_copy_slot_copies_it_under_the_new_slot(self) -> None:
        import vv_copy_slot
        source = tones.file_path(Path("Virtual Villagers Fun Patcher"), 2)
        self.assertEqual(vv_copy_slot.target_relative(source, 2, 5),
                         tones.file_path(Path("Virtual Villagers Fun Patcher"), 5))

class Harness(unittest.TestCase):
    def test_the_dll_on_real_files(self) -> None:
        script = ROOT / "scripts" / "build_skin_tone_harness.ps1"
        result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                                capture_output=True, text=True, timeout=600)
        text = result.stdout + result.stderr
        if "cl.exe" in text and "not recognized" in text or "cannot find the path" in text.lower():
            self.skipTest("the compiler is not installed")
        self.assertEqual(result.returncode, 0, text[-4000:])
        self.assertNotIn("[FAIL]", text)
        self.assertIn("[PASS]", text)
        # The DLL's rule, printed for every case, is the Python rule.
        seen = 0
        for line in text.splitlines():
            if line.startswith("INHERIT "):
                game, father, mother, r100, r3, rn, got = (int(v) for v in line.split()[1:])
                self.assertEqual(got, tones.inherit(game, father, mother, r100, r3, rn), line)
                seen += 1
        self.assertEqual(seen, 2 * 16 * 16 * 5 * 3 * 3)
        randoms = newborns = 0
        for line in text.splitlines():
            if line.startswith("RANDOM "):
                game, preferred, r100, rn, got = (int(v) for v in line.split()[1:])
                self.assertEqual(got, tones.random_tone(game, preferred, r100, rn), line)
                randoms += 1
            if line.startswith("NEWBORN "):
                game, pct, rr, rn, got = (int(v) for v in line.split()[1:])
                self.assertEqual(got, tones.newborn(game, 6, 2, pct, rr, 50, 1, rn), line)
                newborns += 1
        self.assertEqual(randoms, 2 * 16 * 34 * 12)
        self.assertEqual(newborns, 2 * 3 * 12 * 12)
        # Twins and triplets (the owner, 2026-12-08): the DLL's outcome selection and extra baby's tone, printed for
        # every case (TWINS and EXTRA lines), are the Python rule's; the harness itself proves one outcome per birth
        # on both birth paths ("Twins and triplets" checks above).
        twins = extras = 0
        for line in text.splitlines():
            if line.startswith("TWINS "):
                same, inherit, random, roll, got = (int(v) for v in line.split()[1:])
                self.assertEqual(got, tones.twins_outcome(same, inherit, random, roll), line)
                twins += 1
            if line.startswith("EXTRA "):
                outcome, first, r100, rn, got = (int(v) for v in line.split()[1:])
                self.assertEqual(got, tones.extra_baby(5, outcome, first, 2, 8, 20, r100, 50, 1, rn), line)
                extras += 1
        self.assertEqual(twins, 7 * 43)
        self.assertEqual(extras, 3 * 2 * 3 * 12)
        for what in ("0 100 0: each extra baby rolls on its own", "0 0 0: Same tone",
                     "100 100 100: one outcome per birth", "births told at once"):
            self.assertIn(f"[PASS] {what}", text)


# The Change Appearance windows that offer the Skin tone row (native/shared/skin_tone.h), game by game.
CHANGE_APPEARANCE = {
    1: ("native/vv1_origins_icons/vv1_origins_icons.rc", "native/vv1_origins_icons/vv1_origins_icons.c"),
    2: ("native/vv2_origins_icons/vv2_origins_icons.rc", "native/vv2_origins_icons/vv2_origins_icons.c"),
    3: ("native/vv3_full_mastery_candidate/vv3_full_mastery_candidate.rc",
        "native/vv3_full_mastery_candidate/vv3_full_mastery_candidate.c"),
    4: ("native/vv4_origins_icons/vv4_origins_icons.rc", "native/vv4_origins_icons/vv4_origins_icons.c"),
    5: ("native/vv5_task9_origins/vv5_task9_origins.rc", "native/vv5_task9_origins/vv5_task9_origins.c"),
}


class ChangeAppearance(unittest.TestCase):
    """The "Skin tone" row: under the Gender presentation checkbox in both per-villager dialogs (the window
    grows to fit it), filled and shown only when the DLL's draws follow the tone, kept on OK, put back by Undo
    changes, and drawn in the preview."""

    def test_the_row_is_in_both_dialogs(self) -> None:
        import re
        for game, (rc, _) in CHANGE_APPEARANCE.items():
            text = (ROOT / rc).read_text(encoding="utf-8")
            with self.subTest(game=game):
                # the two per-villager dialogs, and Change Appearance for All's list (no Reset button there)
                self.assertEqual(text.count('"Skin tone:", 3508,'), 3)
                self.assertEqual(text.count("COMBOBOX    3509,"), 3)
                self.assertEqual(text.count('"Reset to birth tone", 3515,'), 2)
                for row in re.finditer(r'"Skin tone:", 3508, \d+, (\d+),', text):
                    end = text.index("END", row.end())
                    if '"Reset to birth tone", 3515,' not in text[row.end():end]:
                        continue                          # Change Appearance for All: test_the_for_all_list
                    after = text.index('"Reset to birth tone", 3515,', row.end())
                    below = text[text.index("\n", after):text.index("END", after)]
                    ys = [int(y) for y in re.findall(r", -?\d+, \d+, (\d+), \d+, \d+", below)]
                    self.assertTrue(ys and min(ys) >= int(row.group(1)) + 12, (game, ys))

    def test_the_for_all_list(self) -> None:
        """Change Appearance for All: one Skin tone list for everyone on the Undo / OK row's free right-hand side
        (dialog 204 in A New Home, 214 in the others), filled and planned through skin_tone.h, kept right after the
        head looks, and a tone change alone free while the game's SKIN_TONE_FOR_ALL_FREE is 1."""
        import re
        sources = {1: "native/vv1_origins_icons/vv1_origins_icons.c", 2: "native/vv2_origins_icons/vv2_origins_icons.c",
                   3: "native/vv3_full_mastery_candidate/vv3_full_mastery_candidate.c",
                   4: "native/vv4_origins_icons/vv4_origins_icons.c",
                   5: "native/vv5_task9_origins/vv5_task9_origins.c"}
        for game, (rc, _) in CHANGE_APPEARANCE.items():
            text = (ROOT / rc).read_text(encoding="utf-8")
            dialog = "204 DIALOGEX" if game == 1 else "214 DIALOGEX"
            body = text[text.index(dialog):]
            body = body[:body.index("\nEND")]
            source = (ROOT / sources[game]).read_text(encoding="utf-8")
            with self.subTest(game=game):
                label = re.search(r'"Skin tone:", 3508, (\d+), (\d+), (\d+), (\d+)', body)
                combo = re.search(r"COMBOBOX    3509, (\d+), (\d+), (\d+),", body)
                self.assertTrue(label and combo)
                cancel = re.search(r'"Cancel", 2, (\d+), \d+, (\d+),', body)
                self.assertGreater(int(label.group(1)), int(cancel.group(1)) + int(cancel.group(2)))
                self.assertLessEqual(int(combo.group(1)) + int(combo.group(3)), 614)
                self.assertNotIn("3515", body)
                self.assertRegex(source, r"#define SKIN_TONE_FOR_ALL_FREE 1")
                for call in ("vvfp_skin_all_open(", "vvfp_skin_all_start(", "vvfp_skin_all_command(",
                             # plan_reset: the list's choice, and Reset to original's birth tone (2026-12-04)
                             "vvfp_skin_all_plan_reset(", "vvfp_skin_all_commit(", "vvfp_skin_all_charges(",
                             "VVFP_SKIN_ALL_FREE_TEXT", "VVFP_SKIN_ALL_FAILED_TEXT"):
                    self.assertIn(call, source)
                looks = source.rindex("vvfp_ax_look_plan_commit(")
                self.assertLess(looks, source.rindex("vvfp_skin_all_commit("))
        shared = (ROOT / "native/shared/skin_tone.h").read_text(encoding="utf-8")
        self.assertIn('"VvfpSkinToneSetMany"', shared)
        self.assertIn("return others > 0 || (!free_alone && s->count > 0);", shared)

    def test_the_window_uses_it(self) -> None:
        for game, (_, c) in CHANGE_APPEARANCE.items():
            text = (ROOT / c).read_text(encoding="utf-8")
            with self.subTest(game=game):
                self.assertTrue('#include "../shared/skin_tone.h"' in text
                                or '#include "../shared/skin_tone_preview.h"' in text
                                or '#include "../vv1_origins_icons/vv1_origins_icons.c"' in text)  # VV2: VV1's
                for call in ("vvfp_skin_window_open(", "vvfp_skin_window_show(", "vvfp_skin_window_command(",
                             "vvfp_skin_window_undo(", "vvfp_skin_window_keep(",
                             "vvfp_skin_window_drawn("):
                    self.assertIn(call, text)

    def test_the_shared_row(self) -> None:
        text = (ROOT / "native" / "shared" / "skin_tone.h").read_text(encoding="utf-8")
        self.assertIn('"VvfpSkinToneDrawn"', text)          # offered only where the draws follow the tone
        self.assertIn("VVFP_SKIN_TONE_GAMES_OWN_NAME", text)  # "Game's own" first
        self.assertIn('L"vvfp_skin_%02d_%ls"', text)         # the preview: the tone's copy of the sheet
        dll = (ROOT / "native" / "vvfp_skin_tones" / "vvfp_skin_tones.def").read_text(encoding="utf-8")
        for name in ("VvfpSkinToneDrawn", "VvfpSkinToneOf", "VvfpSkinToneSet", "VvfpSkinToneBirth",
                     "VvfpSkinToneConceived", "VvfpSkinTonePending", "VvfpSkinToneBorn"):
            self.assertIn(name, text)
            self.assertIn(name, dll)


class RenamesReachTheTones(unittest.TestCase):
    """A rename at a load (Last Names' Heathen surnames) or by Story Upgrades rekeys the kept tones: both rename
    lists name "VVFP Skin Tones.dll", which exports VvfpVillagersRenamed (Codex, PR #900)."""

    def test_both_rename_lists_name_skin_tones(self):
        for path, start in (("native/vvfp_last_names/vvfp_last_names.c", "RENAME_OWNERS[] = {"),
                            ("native/vvfp_story_upgrades/story_graph.inc", "CG_RENAME_OWNERS[] = {")):
            with self.subTest(path=path):
                text = (ROOT / path).read_text(encoding="utf-8")
                self.assertIn('"VVFP Skin Tones.dll"', text.split(start, 1)[1].split("};", 1)[0])
        self.assertIn("VvfpVillagersRenamed=", (ROOT / "native/vvfp_skin_tones/vvfp_skin_tones.def")
                      .read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
