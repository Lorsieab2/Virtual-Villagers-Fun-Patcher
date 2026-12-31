"""The Default Patches button selects everything except the deny-list.

The owner's rule: "if there's a defaults button in the patcher that selects
patches, can you exclude the 'learning never fails' patches for all 5 games
from being selected? otherwise it should select all patches."

There was no such button -- only Select All and Deselect All -- so one was
added, and the fresh-install default was pointed at the same rule so the two
cannot drift apart. These guards exist because the failure mode is silent: a
deny-list entry that matches no real patch leaves that patch selected and
nothing complains.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vv_fun_patcher_gui import (  # noqa: E402
    DEFAULT_OFF_FUN_PATCH_IDS,
    SELECT_ALL_OFF_FUN_PATCH_IDS,
    default_fun_patch_selection,
    owners_default_fun_patch_selection,
    select_all_fun_patch_selection,
)

GUI = ROOT / "src" / "vv_fun_patcher_gui.py"


def fun_patch_ids() -> set[str]:
    """Every patch a player can tick: builds.json's rows and the generated
    manifests the patcher loads beside them (Story / Cheat Upgrades lives in
    its own five data/*_story_cheat_upgrades_feature.json files)."""
    import vv_fun_patcher as patcher

    builds = json.loads(
        (ROOT / "data" / "builds.json").read_text(encoding="utf-8"))
    return {str(patch["id"]) for patch in builds.get("fun_patches", [])} | {
        patch.id for patch in patcher.load_public_fun_patches()
    }


class DefaultPatchSelectionTests(unittest.TestCase):
    def test_every_denied_id_is_a_real_patch(self) -> None:
        """A typo would leave the patch selected and fail silently.

        This is the whole reason the guard exists: nothing in the GUI checks
        that a deny-list entry corresponds to anything, so a misspelled id
        reads exactly like an empty deny-list.
        """
        ids = fun_patch_ids()
        for denied in sorted(DEFAULT_OFF_FUN_PATCH_IDS):
            with self.subTest(patch=denied):
                self.assertIn(
                    denied, ids,
                    "%s is not a fun patch, so denying it does nothing"
                    % denied)

    def test_all_five_games_are_covered(self) -> None:
        """The owner asked for all five, not whichever happened to match."""
        for game in range(1, 6):
            with self.subTest(game=game):
                self.assertIn(
                    "vv%d_learning_never_fails" % game,
                    DEFAULT_OFF_FUN_PATCH_IDS)

    def test_no_learning_patch_is_selected_by_default(self) -> None:
        """Checked against the real catalog, not against the deny-list.

        Asserting the deny-list contains what the deny-list contains proves
        nothing. This asks the actual predicate about every actual patch.
        """
        for patch_id in sorted(fun_patch_ids()):
            if "learning_never_fails" in patch_id:
                with self.subTest(patch=patch_id):
                    self.assertFalse(
                        default_fun_patch_selection(patch_id),
                        "%s must be off by default" % patch_id)

    def test_everything_else_is_selected(self) -> None:
        """"otherwise it should select all patches" -- a deny-list, not an
        allow-list, so a newly added patch is on by default rather than
        silently omitted."""
        for patch_id in sorted(fun_patch_ids()):
            if patch_id in DEFAULT_OFF_FUN_PATCH_IDS:
                continue
            with self.subTest(patch=patch_id):
                self.assertTrue(
                    default_fun_patch_selection(patch_id),
                    "%s must be on by default" % patch_id)

    def test_the_deny_list_holds_back_exactly_the_learning_patches(
        self,
    ) -> None:
        """Nothing else may be quietly excluded along with them -- the one
        other default-off patches the owner asked for are the VV1 Mushroom/Collectible Duplication Cheat and the Super-Secret Golden Mushroom (VV2-VV5)."""
        ids = fun_patch_ids()
        off = {p for p in ids if not default_fun_patch_selection(p)}
        self.assertEqual(
            off, {p for p in ids if "learning_never_fails" in p
                  or p.endswith("_everyone_collects_like_vv1")
                  or p.endswith("_super_secret_golden_mushroom")
                  or p.endswith("_manual_drop_breeding_overrides_birth_control")
                  # Faith Loss is Doubled/Gains Halved (New Believers): a difficulty
                  # change, off by default (the owner, 2026-11-06).
                  or p == "vv5_faith_loss_doubled_gains_halved"
                  # Food Gains are Flat, like VV1-3 (Harder Games): off by default.
                  or p in ("vv4_food_pays_like_earlier_games", "vv5_food_pays_like_earlier_games")
                  # Checked Skill Preferences are listed as Jobs on Graves (all five games): off by default.
                  or p.endswith("_preferred_job_graves")
                  # Story / Cheat Upgrades and its cost row are NOT here: on by
                  # default since the owner's 2026-11-01 rule.
                  # 256 Villagers (Experimental): off by default -- it moves
                  # the villager table and changes the save format.
                  or p in ("vv3_population_256", "vv4_population_256", "vv5_population_256")
                  # The alternative of a pair that can never be built together:
                  # All Fruit Trees Refill at the Same Time is the one ticked.
                  or p == "vv3_fruit_trees_take_turns"
                  # Move the "Playing in the dirt" Spot is the alternative of Puddle Play Moves to the Lake Shore
                  # (the owner, 2026-11-08: off by default, in Owner's Defaults and in Select All).
                  or p == "vv5_playing_in_the_dirt_spot"
                  # Use Unicode Font is the alternative of Render Unicode with In-Game Fonts
                  # (the owner, 2026-11-01: off by default and in Owner's Defaults).
                  or p.endswith("_unicode_font")
                  # 0.1-10x Tech Cost (all five games; the owner, 2026-11-06: "Default OFF").
                  or p.endswith("_tech_cost_multiplier")
                  # Science Collectibles Only Count When Complete: a difficulty change too.
                  or p.endswith("_science_collectibles_complete")
                  # Hungrier Villagers and Classic VV Difficulty (the owner, 2026-11-07): difficulty changes too.
                  or p.endswith("_hungrier_villagers")
                  or p.endswith("_classic_vv_difficulty")
                  # Collectible Spawn Timing works like VV1-3 (the owner, 2026-11-08): a difficulty change too.
                  or p == "vv4_collectible_spawn_like_vv3"
                  or p == "vv4_harder_fishing_unlock"
                  # 0.1-10x Sickness and Sickness works like VV1-3 (the owner, 2026-11-08).
                  or p.endswith("_sickness_multiplier") or p.endswith("_sickness_like_vv3")
                  # Yellow Fruit Trees are No Longer Unlimited, a Classic VV Difficulty piece (the owner, 2026-11-08).
                  or p == "vv4_yellow_fruit_trees_limited"
                  # All Fruit Trees Refill to Full (the owner, 2026-11-11: on in Owner's Defaults only) and Yellow
                  # Breadfruit Refills Partially Every Time (off in Owner's Defaults too).
                  or p == "vv3_fruit_trees_refill_to_full"
                  or p == "vv4_yellow_fruit_refills_partially"
                  # Up to 99 Cutting Tools/Soap/Cloth (the owner, 2026-11-17: on in Owner's Defaults).
                  or p == "vv4_up_to_99_supplies"
                  # Picked Up Collectibles Stay Collected When Dropped (the owner, 2026-11-12: on in Owner's
                  # Defaults only).
                  or p.endswith("_collectibles_stay_collected")
                  # Island Events Scale With Population (the owner, 2026-11-12: on in Owner's Defaults and in
                  # Classic VV Difficulty) and its alternative, With Stored Food and Tech Points.
                  or p.endswith("_island_events_scale_with_population")
                  or p.endswith("_island_events_scale_with_stored_amounts")
                  # Scrolling Popups (the owner, 2026-11-12: on in Owner's Defaults only).
                  or p.endswith("_scrolling_popups")
                  # The Aspiring Adventurer (the owner, 2026-11-12: on in Owner's Defaults and in Classic VV
                  # Difficulty).
                  or p.endswith("_more_island_events")
                  # Isola Grand Event Collection (the owner, 2026-11-14: "Default ON in Owner's Defaults, OFF
                  # everywhere else").
                  or p.endswith("_isola_grand_event_collection")
                  # Memorial Actions Can Also Occur at the Heathen Hovel (the owner, 2026-11-08).
                  or p == "vv5_hovel_memorial_actions"
                  # Shrine to the Ancestors (the owner, 2026-11-08): on in Owner's Defaults only.
                  or p == "vv5_respectful_hovel_cover"
                  # Heathens Keep Their Masks When Converted (the owner, 2026-11-08: "default on in OWNERS
                  # DEFAULTS ONLY").
                  or p == "vv5_heathens_keep_masks_when_converted"
                  # Respecting the Legacy of Isola: off by default, on in Owner's Defaults and Select All.
                  or p == "vv5_respecting_the_legacy_of_isola"
                  # Change Sex and Gender Presentation (the owner, 2026-11-15: on in Owner's Defaults only).
                  or p.endswith("_gender_presentation")
                  # More Frequent Island Events (the owner, 2026-11-15: on in Owner's Defaults only).
                  or p.endswith("_more_frequent_island_events")
                  # Its option The Golden Child May Be Born Female (50:50) (the owner, 2026-11-16).
                  or p == "vv1_golden_child_born_female"
                  # The 0.1x-10x sliders (the owner, 2026-11-17: on in Owner's Defaults only).
                  or p.endswith("_collectible_frequency")
                  or p.endswith("_food_gain")
                  or p.endswith("_tech_gain")
                  or p.endswith("_skill_success")
                  or p.endswith("_age_speed")
                  or p.endswith("_weather_frequency")      # the owner, 2026-11-25 (VV3-VV5)
                  or p.endswith("_divine_energy_gain")     # the owner, 2026-11-25 (VV5)
                  # One-Time Collectibles Appear Again (the owner, 2026-11-17: on in Owner's Defaults only).
                  or p.endswith("_one_time_collectibles_again")
                  # Every Island Event Can Happen (the owner, 2026-11-17: off by default, on in Owner's Defaults).
                  or p.endswith("_every_island_event_can_happen")
                  # The island events' content controls (the owner, 2026-11-15): Content Notes on in Owner's
                  # Defaults only; the 28 content filters and No Safeguards for Island Events off everywhere.
                  or p.endswith("_island_event_content_notes")
                  or "_island_event_filter_f" in p
                  or p.endswith("_island_events_any_time")
                  # Heathen Tribe Expansion and Evolution (New Believers, v1.35.101, the owner 2026-11-25: off by
                  # default, on in Owner's Defaults only; it folds Heathens can be selected in Island Events).
                  or p == "vv5_heathen_tribe_evolution"
                  # Village Solidarity (the owner, 2026-11-17: on in Owner's Defaults only).
                  or p.endswith("_village_solidarity")
                  # Fog of Doom Lets Red and Orange Heathens Listen and No Restrictions on Fog of Doom Conversions (New
                  # Believers, new 2026-11-19).
                  or p in ("vv5_fog_of_doom_every_heathen_listens", "vv5_fog_of_doom_no_restrictions")
                  # Skin Tones (new 2026-11-28; the owner: off in the normal defaults, on in Owner's Defaults).
                  or p.endswith("_skin_tones")
                  # Practicing Devotion Builds Faith and Divine Energy (New Believers, new 2026-11-21: off by
                  # default, on in Owner's Defaults and Select All).
                  or p == "vv5_devotion_builds_faith"
                  # Esteemed Elders in Every Game (A New Home, The Lost Children, The Tree of Life; new 2026-11-22: on
                  # in Owner's Defaults only).
                  or p.endswith("_esteemed_elders")
                  # The two Former Villagers Heathen rows (New Believers, new 2026-11-22: off by default, on in
                  # Owner's Defaults).
                  or p in ("vv5_former_villagers_keep_aging", "vv5_former_villager_heathens_leave_skeletons")
                  # Revive Buried/Disappeared Villagers (all five games, the owner 2026-11-22: off by default, on in
                  # Owner's Defaults; 100,000 tech points while the story upgrades cost tech points).
                  or p.endswith("_revive_from_graves")
                  # Max Divine Energy Continues to Increase (New Believers, new 2026-11-25: on in Owner's Defaults
                  # only).
                  or p == "vv5_max_divine_energy_increases"
                  # Adjustable Max Divine Energy (New Believers, new 2026-12-12: on in Owner's Defaults only, at
                  # 9,999).
                  or p == "vv5_adjustable_max_divine_energy"
                  # Heathen Masks on the Shrine to the Ancestors and Masks on the Mausoleum's Graves (New Believers,
                  # new 2026-12-07: off by default and in Select All, on in Owner's Defaults).
                  or p in ("vv5_shrine_grave_masks", "vv5_mausoleum_grave_masks")
                  # Sharp Full Screen Picture (AI 4K Filter) (all five games; the owner, 2026-11-27: off by default).
                  or p.endswith("_sharp_picture")
                  # No Racing or Jumping Contest (The Tree of Life, New Believers; the owner, 2026-12-07: "default
                  # off patches").
                  or p.endswith("_no_racing_or_jumping_contest")
                  # The Restored Pain Totem Keeps Its Lightning (the owner, 2026-12-30: "off by default").
                  or p == "vv5_pain_totem_lightning"
                  # Fraternal Twins and Triplets (the owner, 2026-12-30: "default on in owner's defaults only").
                  or p.endswith("_fraternal_twins")
                  # All Children Collect a Dropped-On Item (all five games; the owner, 2026-12-07: "default off
                  # except in owners defaults").
                  or p.endswith("_all_children_collect")})

    def test_birth_control_is_on_by_default_in_all_five_games(self) -> None:
        """The owner (2026-11-19): the new The Tree of Life and New Believers Birth Control rows are ON BY DEFAULT,
        like A New Home to The Secret City's -- ticked by the defaults, Owner's Defaults and Select All."""
        for game in range(1, 6):
            patch_id = f"vv{game}_birth_control"
            with self.subTest(patch_id):
                self.assertIn(patch_id, fun_patch_ids())
                self.assertTrue(default_fun_patch_selection(patch_id))
                self.assertTrue(owners_default_fun_patch_selection(patch_id))
                self.assertTrue(select_all_fun_patch_selection(patch_id))

    def test_change_sex_and_gender_presentation_is_on_in_owners_defaults_only(self) -> None:
        """The owner (2026-11-15): every new option is ON in Owner's Defaults and OFF everywhere else -- the normal
        defaults and Select All leave Change Sex and Gender Presentation off in all five games."""
        # ...and its option The Golden Child May Be Born Female (50:50) (A New Home; the owner, 2026-11-16).
        for patch_id in [f"vv{game}_gender_presentation" for game in range(1, 6)] + ["vv1_golden_child_born_female"]:
            with self.subTest(patch_id):
                self.assertIn(patch_id, fun_patch_ids())
                self.assertFalse(default_fun_patch_selection(patch_id))
                self.assertTrue(owners_default_fun_patch_selection(patch_id))
                self.assertFalse(select_all_fun_patch_selection(patch_id))

    def test_village_solidarity_is_on_in_owners_defaults_only(self) -> None:
        """The owner (2026-11-17): Village Solidarity is off by default and in Select All, on in Owner's Defaults."""
        for game in range(1, 6):
            patch_id = f"vv{game}_village_solidarity"
            with self.subTest(patch_id):
                self.assertIn(patch_id, fun_patch_ids())
                self.assertFalse(default_fun_patch_selection(patch_id))
                self.assertTrue(owners_default_fun_patch_selection(patch_id))
                self.assertFalse(select_all_fun_patch_selection(patch_id))

    def test_heathen_tribe_evolution_is_on_in_owners_defaults_only(self) -> None:
        """The owner (2026-11-25): "the heathen expansion = default on in owners defaults" -- off by default and in
        Select All (it folds "Heathens can be selected in Island Events/Heathen-Exclusive Events", which was the
        same)."""
        patch_id = "vv5_heathen_tribe_evolution"
        self.assertIn(patch_id, fun_patch_ids())
        self.assertFalse(default_fun_patch_selection(patch_id))
        self.assertTrue(owners_default_fun_patch_selection(patch_id))
        self.assertFalse(select_all_fun_patch_selection(patch_id))

    def test_sharp_picture_is_off_by_default_and_on_in_owners_defaults_in_all_five(self) -> None:
        """The owner (2026-11-27: "off by default"; 2026-12-09, with the Strength slider: Owner's Defaults turns the
        AI 4K Filter on at Strength 50): Sharp Full Screen Picture (AI 4K Filter) is off in Default Patches and on in
        Owner's Defaults in every game (Select All unchanged); Big Game Window stays on in both in A New Home, The
        Lost Children, The Secret City and The Tree of Life."""
        for game in range(1, 6):
            patch_id = f"vv{game}_sharp_picture"
            with self.subTest(patch_id):
                self.assertIn(patch_id, fun_patch_ids())
                self.assertFalse(default_fun_patch_selection(patch_id))
                self.assertTrue(owners_default_fun_patch_selection(patch_id))
                self.assertTrue(select_all_fun_patch_selection(patch_id))
        for game in range(1, 5):
            patch_id = f"vv{game}_big_window"
            with self.subTest(patch_id):
                self.assertIn(patch_id, fun_patch_ids())
                self.assertTrue(default_fun_patch_selection(patch_id))
                self.assertTrue(owners_default_fun_patch_selection(patch_id))

    def test_max_divine_energy_increases_is_on_in_owners_defaults_only(self) -> None:
        """The owner (2026-11-25): "owners defaults on only for the divine energy cap" -- off by default and, like
        every new option of this round, in Select All; on in Owner's Defaults."""
        patch_id = "vv5_max_divine_energy_increases"
        self.assertIn(patch_id, fun_patch_ids())
        self.assertFalse(default_fun_patch_selection(patch_id))
        self.assertTrue(owners_default_fun_patch_selection(patch_id))
        self.assertFalse(select_all_fun_patch_selection(patch_id))

    def test_adjustable_max_divine_energy_is_on_in_owners_defaults_only(self) -> None:
        """The owner (2026-12-12): "for owner's defaults = 9999" -- off (the normal game's 1,000) by default and in
        Select All; on in Owner's Defaults, its slider at 9,999 (tests/test_vv5_max_divine_energy.py)."""
        patch_id = "vv5_adjustable_max_divine_energy"
        self.assertIn(patch_id, fun_patch_ids())
        self.assertFalse(default_fun_patch_selection(patch_id))
        self.assertTrue(owners_default_fun_patch_selection(patch_id))
        self.assertFalse(select_all_fun_patch_selection(patch_id))

    def test_heathens_keep_masks_is_on_in_owners_defaults_only(self) -> None:
        """The owner (2026-11-08): "NEW PATCH FOR VV5, default on in OWNERS DEFAULTS ONLY." -- Select All ticks it
        like every other Owner's Defaults-only row (Faith Loss, Food Gains are Flat)."""
        patch_id = "vv5_heathens_keep_masks_when_converted"
        self.assertIn(patch_id, fun_patch_ids())
        self.assertFalse(default_fun_patch_selection(patch_id))
        self.assertTrue(owners_default_fun_patch_selection(patch_id))
        self.assertTrue(select_all_fun_patch_selection(patch_id))

    def test_harder_fishing_unlock_is_off_by_default_and_on_in_owners_defaults(self) -> None:
        """Harder Fishing Unlock in VV4 (the owner, 2026-11-08: "Default ON in Owner's Defaults") -- and off in the
        normal defaults, as a change that only makes the game harder.  No Fishing at Science Level 2 is removed
        ("not needed")."""
        from vv_fun_patcher_gui import UNTICKING_CONFLICT_IDS, owners_default_fun_patch_selection

        patch_id = "vv4_harder_fishing_unlock"
        self.assertIn(patch_id, fun_patch_ids())
        self.assertFalse(default_fun_patch_selection(patch_id))
        self.assertTrue(owners_default_fun_patch_selection(patch_id))
        self.assertTrue(select_all_fun_patch_selection(patch_id))
        self.assertNotIn(patch_id, UNTICKING_CONFLICT_IDS)
        self.assertNotIn("vv4_no_fishing_at_science_2", fun_patch_ids())

    def test_the_heathen_aging_rows_defaults_and_no_skeleton_pair(self) -> None:
        """The owner (2026-11-23): Former Villagers Keep Aging Among the Heathens and Former Villagers Among the
        Heathens Leave Skeletons are off by default and in Select All, on in Owner's Defaults only.  Since v1.35.101
        Heathen Tribe Ages, Dies and Has Children and All Heathens Leave Skeletons are folded into Heathen Tribe
        Expansion and Evolution: they are gone from the catalog, and the skeleton rows' unticking pair with them."""
        from vv_fun_patcher_gui import UNTICKING_CONFLICT_IDS, owners_default_fun_patch_selection

        on = ("vv5_former_villagers_keep_aging", "vv5_former_villager_heathens_leave_skeletons")
        gone = ("vv5_heathen_tribe_ages", "vv5_all_heathens_leave_skeletons", "vv5_heathens_in_island_events")
        self.assertTrue(set(on) <= fun_patch_ids())
        self.assertFalse(set(gone) & fun_patch_ids())
        for patch_id in on:
            with self.subTest(patch_id):
                self.assertFalse(default_fun_patch_selection(patch_id))
                self.assertTrue(owners_default_fun_patch_selection(patch_id))
                self.assertFalse(select_all_fun_patch_selection(patch_id))
                self.assertNotIn(patch_id, UNTICKING_CONFLICT_IDS)
        for patch_id in gone:
            self.assertNotIn(patch_id, UNTICKING_CONFLICT_IDS)

    def test_the_dirt_spot_is_off_everywhere_and_puddle_play_on_everywhere(self) -> None:
        """The owner (2026-11-08): Move the "Playing in the dirt" Spot is default OFF in the normal defaults,
        Owner's Defaults and Select All; Puddle Play Moves to the Lake Shore keeps its defaults (on everywhere) and
        now moves "Playing in the dirt" too, so the two untick each other."""
        from vv_fun_patcher_gui import UNTICKING_CONFLICT_IDS, owners_default_fun_patch_selection

        spot, puddles = "vv5_playing_in_the_dirt_spot", "vv5_puddles_by_the_lake"
        self.assertTrue({spot, puddles} <= fun_patch_ids())
        for pick in (default_fun_patch_selection, owners_default_fun_patch_selection, select_all_fun_patch_selection):
            with self.subTest(selection=pick.__name__):
                self.assertFalse(pick(spot))
                self.assertTrue(pick(puddles))
        self.assertEqual(UNTICKING_CONFLICT_IDS[spot], puddles)
        self.assertEqual(UNTICKING_CONFLICT_IDS[puddles], spot)

    def test_an_old_saved_selection_with_both_dirt_patches_loads_as_puddle_play_only(self) -> None:
        """Before 2026-11-08 both dirt patches were on by default, so settings saved then tick both; the strict
        resolver refuses the pair, so restoring them keeps Puddle Play Moves to the Lake Shore (the new default)
        and unticks Move the "Playing in the dirt" Spot.  A selection with only the dirt spot keeps it."""
        import shutil
        import tempfile
        import types
        from unittest import mock

        import vv_fun_patcher as patcher
        import vv_fun_patcher_gui as gui

        class Var:
            def __init__(self, value=None):
                self.value = value

            def get(self):
                return self.value

            def set(self, value):
                self.value = value

        spot, puddles = "vv5_playing_in_the_dirt_spot", "vv5_puddles_by_the_lake"
        root = Path(tempfile.mkdtemp(prefix="dsel"))
        self.addCleanup(shutil.rmtree, root, True)
        settings = root / "patcher_local_settings.json"
        public = patcher.load_public_fun_patches()
        old_default = [p.id for p in public if p.id in (spot, puddles) or default_fun_patch_selection(p.id)]

        def load(saved):
            settings.write_text(json.dumps({"fun_patches": saved}), encoding="utf-8")
            win = types.SimpleNamespace(
                fun_patches=public, fun_patch_vars={p.id: Var(False) for p in public},
                _apply_gui_dependency_selection=lambda cotick=True: None, exe_var=Var(), output_root_var=Var(),
                check_logs_var=Var(True), pair_rules={}, tree_window={}, tree_style={}, builds=[],
                all_folder_vars={}, patch_modes=[], patch_mode_var=Var(), game_mechanics_exes={})
            with mock.patch.object(gui, "SETTINGS", settings):
                gui.App._load_settings(win)
            return {pid for pid, var in win.fun_patch_vars.items() if var.get()}

        ticked = load(old_default)
        self.assertIn(puddles, ticked)
        self.assertNotIn(spot, ticked)
        self.assertEqual(ticked, set(old_default) - {spot})
        patcher.resolve_fun_patch_ids([p for p in ticked if p.startswith("vv5_")], game_id="vv5")
        self.assertIn(spot, load([spot]))
        self.assertEqual(gui.restored_fun_selection([spot, puddles, "x"]), [puddles, "x"])
        self.assertEqual(gui.restored_fun_selection([spot, "x"]), [spot, "x"])

    def test_story_cheat_upgrades_and_its_costs_are_on_by_default_in_all_five(self) -> None:
        """The owner (2026-11-01): "Anything that costs (money tech points food
        etc) and anything that adds new content to the game (besides the stuff
        I explicitly mentioned to turn off) stays ON by default." -- so the
        normal defaults tick Story / Cheat Upgrades AND its cost Tech Points
        row in every game, and the upgrades it adds are never free by default."""
        from vv_fun_patcher_gui import COTICKED_FUN_PATCH_IDS

        ids = fun_patch_ids()
        for game in range(1, 6):
            story = "vv%d_story_cheat_upgrades" % game
            cost = "vv%d_story_cheat_upgrades_cost_tech_points" % game
            with self.subTest(game=game):
                self.assertIn(story, ids)
                self.assertIn(cost, ids)
                self.assertNotIn(story, DEFAULT_OFF_FUN_PATCH_IDS)
                self.assertNotIn(cost, DEFAULT_OFF_FUN_PATCH_IDS)
                self.assertTrue(default_fun_patch_selection(story))
                # With Story / Cheat Upgrades on by default, its cost row is on
                # by default too: nothing is free.
                self.assertTrue(default_fun_patch_selection(cost))
                # ...and ticking the upgrades still ticks the cost row.
                self.assertEqual(COTICKED_FUN_PATCH_IDS[story], cost)

    def test_no_default_selection_ticks_story_without_its_costs(self) -> None:
        """Whatever the default ticks, a ticked Story / Cheat Upgrades always
        comes with its cost Tech Points row (all five games)."""
        ids = fun_patch_ids()
        for story in sorted(p for p in ids if p.endswith("_story_cheat_upgrades")):
            with self.subTest(patch=story):
                if default_fun_patch_selection(story):
                    self.assertTrue(default_fun_patch_selection(story + "_cost_tech_points"))

    def test_manual_drop_breeding_is_off_by_default_in_all_five(self) -> None:
        """The owner: "Default-OFF. Owner's-Defaults ON." -- all five games."""
        ids = fun_patch_ids()
        for game in range(1, 6):
            patch_id = "vv%d_manual_drop_breeding_overrides_birth_control" % game
            with self.subTest(patch=patch_id):
                self.assertIn(patch_id, ids)
                self.assertFalse(default_fun_patch_selection(patch_id))

    def test_everyone_collects_is_off_by_default_in_vv2_to_vv5(self) -> None:
        """The owner: "I would like a DEFAULT OFF patch for VV2-VV5"."""
        ids = fun_patch_ids()
        for game in range(2, 6):
            patch_id = "vv%d_everyone_collects_like_vv1" % game
            with self.subTest(patch=patch_id):
                self.assertIn(patch_id, ids)
                self.assertFalse(default_fun_patch_selection(patch_id))
        self.assertNotIn("vv1_everyone_collects_like_vv1", ids,
                         "A New Home already behaves this way")

    def test_the_button_exists_and_uses_the_shared_rule(self) -> None:
        """A button that ticks everything would satisfy its own label.

        The handler must consult the predicate rather than setting True, and
        the fresh-install default must consult it too -- otherwise a player
        who never presses the button gets a different selection from one who
        does, which is the drift this shares a rule to prevent.
        """
        source = GUI.read_text(encoding="utf-8")
        self.assertIn('text="Default Patches"', source)
        self.assertIn("command=self._default_fun_patches", source)

        body = source[source.index("def _default_fun_patches("):]
        body = body[:body.index("\n    def ")]
        self.assertIn("default_fun_patch_selection(patch_id)", body)
        self.assertNotIn("set(True)", body)

        # The fresh-install default, where the vars are created.
        created = source[source.index("self.fun_patch_vars = {"):]
        created = created[:created.index("}")]
        self.assertIn("default_fun_patch_selection(patch.id)", created)
        self.assertNotIn("value=True", created)

    def test_select_all_still_selects_all(self) -> None:
        """Default Patches is a new button, not a redefinition of Select All.

        A player who wants every patch, including the ones the default holds
        back, must still have a control that does that -- except 256 Villagers
        (Experimental), which the owner wants left off even by Select All,
        because it makes a separate "- Modded 256" game with its own saves.
        """
        source = GUI.read_text(encoding="utf-8")
        body = source[source.index("def _select_all_fun_patches("):]
        body = body[:body.index("\n    def ")]
        self.assertIn("select_all_fun_patch_selection(patch_id)", body)
        self.assertNotIn("default_fun_patch_selection", body)

        # ...and the alternative of a pair the patcher never builds together
        # (Fruit Trees Take Turns Refilling; its pair is ticked), so Select All
        # always gives a selection that builds.
        experimental = {"vv3_population_256", "vv4_population_256", "vv5_population_256"}
        held_back = experimental | {"vv3_fruit_trees_take_turns"} | {f"vv{n}_unicode_font" for n in range(1, 6)}
        # ...and Move the "Playing in the dirt" Spot, the alternative of Puddle Play Moves to the Lake Shore.
        held_back |= {"vv5_playing_in_the_dirt_spot"}
        # ...and 0.1-10x Tech Cost (the owner, 2026-11-06: "players who want it must explicitly choose it").
        held_back |= {f"vv{n}_tech_cost_multiplier" for n in range(1, 6)}
        # ...and Classic VV Difficulty, which would tick 0.1-10x Tech Cost through its dependencies.
        held_back |= {"vv4_classic_vv_difficulty", "vv5_classic_vv_difficulty"}
        # ...and Island Events Scale With Stored Food and Tech Points, the alternative of Island Events Scale With
        # Population (the owner, 2026-11-12).
        held_back |= {f"vv{n}_island_events_scale_with_stored_amounts" for n in (1, 4, 5)}
        # (The Isola Grand Event Collection is ticked: the owner, 2026-11-16, Select All ticks the whole "More Island
        # Events and Creator" row.)
        # ...and Change Sex and Gender Presentation (the owner, 2026-11-15: on in Owner's Defaults, off everywhere else).
        held_back |= {f"vv{n}_gender_presentation" for n in range(1, 6)}
        # ...and More Frequent Island Events (the owner, 2026-11-15: on in Owner's Defaults, off everywhere else).
        held_back |= {f"vv{n}_more_frequent_island_events" for n in range(1, 6)}
        held_back |= {"vv1_golden_child_born_female"}     # its option (the owner, 2026-11-16)
        # ...and the 0.1x-10x sliders (the owner, 2026-11-17: on in Owner's Defaults, off everywhere else).
        held_back |= {f"vv{n}{s}" for n in range(1, 6) for s in ("_collectible_frequency", "_food_gain", "_tech_gain", "_skill_success", "_age_speed")}
        held_back |= {f"vv{n}_weather_frequency" for n in (3, 4, 5)} | {"vv5_divine_energy_gain"}
        # ...and One-Time Collectibles Appear Again (the owner, 2026-11-17: likewise).
        held_back |= {"vv3_one_time_collectibles_again", "vv4_one_time_collectibles_again"}
        # ...and the island events' content controls (the owner, 2026-11-15): Content Notes (on in Owner's Defaults
        # only), the 28 content filters and No Safeguards for Island Events (off everywhere).
        held_back |= {f"vv{n}_island_event_content_notes" for n in range(1, 6)}
        held_back |= {f"vv{n}_island_event_filter_f{k:02d}" for n in range(1, 6) for k in range(1, 29)}
        held_back |= {f"vv{n}_island_events_any_time" for n in range(1, 6)}
        # ...and Village Solidarity (the owner, 2026-11-17: on in Owner's Defaults, off everywhere else).
        held_back |= {f"vv{n}_village_solidarity" for n in range(1, 6)}
        # ...and the two grave mask rows (New Believers, 2026-12-07: on in Owner's Defaults, off everywhere else).
        held_back |= {"vv5_shrine_grave_masks", "vv5_mausoleum_grave_masks"}
        # ...and Fog of Doom Lets Red and Orange Heathens Listen (new 2026-11-19: on in Owner's Defaults only) and its option No
        # Restrictions on Fog of Doom Conversions (the owner: default off; off in Owner's Defaults too).
        held_back |= {"vv5_fog_of_doom_every_heathen_listens", "vv5_fog_of_doom_no_restrictions"}
        # ...and Esteemed Elders in Every Game (the owner, 2026-11-22: on in Owner's Defaults, off otherwise).
        held_back |= {f"vv{n}_esteemed_elders" for n in (1, 2, 4, 5)}
        # ...and Heathen Tribe Expansion and Evolution (v1.35.101: on in Owner's Defaults only).
        held_back |= {"vv5_heathen_tribe_evolution"}
        # ...and the two Former Villagers Heathen rows (the owner, 2026-11-23: Select All ticks neither).
        held_back |= {"vv5_former_villagers_keep_aging", "vv5_former_villager_heathens_leave_skeletons"}
        # ...and Max Divine Energy Continues to Increase (the owner, 2026-11-25: on in Owner's Defaults only).
        held_back |= {"vv5_max_divine_energy_increases"}
        # ...and Adjustable Max Divine Energy (the owner, 2026-12-12: on in Owner's Defaults only, at 9,999).
        held_back |= {"vv5_adjustable_max_divine_energy"}
        # ...and Skin Tones (the owner, 2026-11-28: on in Owner's Defaults only).
        held_back |= {f"vv{n}_skin_tones" for n in range(1, 6)}
        # ...and Fraternal Twins and Triplets (the owner, 2026-12-30: "default on in owner's defaults only").
        held_back |= {f"vv{n}_fraternal_twins" for n in range(1, 6)}
        self.assertEqual(set(SELECT_ALL_OFF_FUN_PATCH_IDS), held_back)
        ids = fun_patch_ids()
        self.assertTrue(held_back <= ids)
        for patch_id in sorted(ids):
            self.assertEqual(select_all_fun_patch_selection(patch_id),
                             patch_id not in held_back, patch_id)


    def test_tech_cost_multiplier_is_ticked_only_by_its_own_box(self) -> None:
        """The owner (2026-11-06): "7 should be default off for everything.
        players who want it must explicitly choose it." -- the fresh-install
        default, Default Patches and Select All leave every game's 0.1-10x Tech
        Cost unticked.  Owner's Defaults ticks it (the owner, 2026-11-07:
        "sure, default them on in vv1-3 too!")."""
        from vv_fun_patcher_gui import COTICKED_FUN_PATCH_IDS, owners_default_fun_patch_selection

        ids = fun_patch_ids()
        for game in range(1, 6):
            patch_id = "vv%d_tech_cost_multiplier" % game
            with self.subTest(patch=patch_id):
                self.assertIn(patch_id, ids)
                self.assertFalse(default_fun_patch_selection(patch_id))
                self.assertTrue(owners_default_fun_patch_selection(patch_id))
                self.assertFalse(select_all_fun_patch_selection(patch_id))
                self.assertNotIn(patch_id, COTICKED_FUN_PATCH_IDS.values())


if __name__ == "__main__":
    unittest.main()


class NewBelieversAndGravesRowsTests(unittest.TestCase):
    def test_checked_skill_preferences_on_graves_is_off_and_on_in_owners_defaults(self) -> None:
        """The owner: Checked Skill Preferences are listed as Jobs on Graves is off in the normal defaults and on in
        Owner's Defaults (all five games)."""
        ids = fun_patch_ids()
        for game in range(1, 6):
            patch_id = f"vv{game}_preferred_job_graves"
            self.assertIn(patch_id, ids)
            self.assertFalse(default_fun_patch_selection(patch_id), patch_id)
            self.assertTrue(owners_default_fun_patch_selection(patch_id), patch_id)

    def test_owners_defaults_tick_the_apprentice_puddle_and_faith_rows(self) -> None:
        """The owner (2026-11-06): Owner's Defaults keeps Children's Graves Say Apprentice (all four games), Puddle
        Play Moves to the Lake Shore and Faith Loss is Doubled/Gains Halved ON; the plain defaults leave only the
        Faith row off (a difficulty change)."""
        rows = ["vv1_apprentice_graves", "vv2_apprentice_graves", "vv3_apprentice_graves", "vv5_apprentice_graves",
                "vv5_puddles_by_the_lake", "vv5_faith_loss_doubled_gains_halved"]
        ids = fun_patch_ids()
        for patch_id in rows:
            self.assertIn(patch_id, ids)
            self.assertTrue(owners_default_fun_patch_selection(patch_id), patch_id)
            self.assertEqual(default_fun_patch_selection(patch_id),
                             patch_id != "vv5_faith_loss_doubled_gains_halved", patch_id)


class ManuallyOnSentenceTests(unittest.TestCase):
    """The owner (2026-11-07): "put a "Needs to be manually turned on." for any patch that is unchecked in normal
    defaults"."""

    def test_every_default_off_row_says_it_and_no_other_does(self) -> None:
        import vv_fun_patcher as patcher
        import vv_fun_patcher_gui as gui
        for patch in patcher.load_fun_patches():
            with self.subTest(patch.id):
                text = gui.row_description(patch)
                if gui.default_fun_patch_selection(patch.id):
                    self.assertEqual(text, patch.description)
                else:
                    self.assertTrue(text.endswith(gui.MANUALLY_ON))
                    self.assertEqual(text.count(gui.MANUALLY_ON), 1)


if __name__ == "__main__":
    unittest.main()
