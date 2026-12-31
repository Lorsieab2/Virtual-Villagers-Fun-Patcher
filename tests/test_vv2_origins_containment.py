from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vv_fun_patcher import (  # noqa: E402
    ALTERNATIVE_FUN_PATCH_IDS,
    PatcherError,
    get_fun_patch,
    load_builds,
    load_fun_patches,
    load_patch_modes,
    render_patched_bytes,
    resolve_fun_patch_ids,
)
from vv_fun_patcher_gui import group_fun_patches  # noqa: E402


PUBLIC = {
    "vv1_enable_origins_exclusive_features",
    "vv1_origins_village_wide_upgrades",
    "vv2_enable_origins_exclusive_features",
    "vv2_origins_village_wide_upgrades",
}
REMAINING = {
    "vv2_last_names",
    # Custom Stuff: companions only, the naming and likes sites at run time, owns no bytes
    "vv2_custom_stuff",
    # Time Controls: companion only, the clock's and the Options screen's sites at run time, owns no bytes
    "vv2_time_controls",
    # Fraternal Twins and Triplets: companion only, the twin copy's site at run time, owns no bytes
    "vv2_fraternal_twins",
    # Every Island Event Can Happen: the island event chooser's own conditions, nothing of Origins.
    "vv2_every_island_event_can_happen",
    # the island events' content controls: names in the installed patches' list, no executable byte
    "vv2_island_event_content_notes",
    "vv2_island_events_any_time",
    *(f"vv2_island_event_filter_f{n:02d}" for n in range(1, 29)),
    # companion only: detours at run time, owns no executable bytes
    "vv2_totems_out_of_entries",
    # Sharp Full Screen Picture (AI 4K Filter): companion only, the game's SDL import entries at run time
    "vv2_sharp_picture",
    # Big Game Window: companion only, the game's SDL_CreateWindow import entry at run time
    "vv2_big_window",
    # All Children Collect a Dropped-On Item: companion only, the drop's two job calls at run time
    "vv2_all_children_collect",
    # companion only: detours the island event trigger's three wait draws at run time, owns no bytes
    "vv2_more_frequent_island_events",
    # companion only: detours the panel's and the burial's elder tests at run time, owns no bytes (Esteemed Elders)
    "vv2_esteemed_elders",
    # companion only: detours the font constructor and SDL_TEXTINPUT at run time, owns no bytes
    "vv2_unicode_text",
    # companion only: writes the string table and its sites at run time, only while a language is chosen;
    # owns no executable bytes and no Origins bytes
    "vv2_translations",
    # companion only: detours the SDL_KEYDOWN case at run time, owns no bytes
    "vv2_copy_paste",
    # companion only: replaces the story pages' vtable slots at run time, owns no bytes
    "vv2_skip_all_intro",
    # 0.1-10x Tech Cost: its price immediates only, nothing of Origins.
    "vv2_tech_cost_multiplier",
    # Hungrier Villagers: the meal's two immediates only, nothing of Origins.
    "vv2_hungrier_villagers",
    # 0.1-10x Sickness: no render byte (written at publish), nothing of Origins.
    "vv2_sickness_multiplier",
    "vv2_island_events",
    "vv2_storytelling",
    "vv2_game_log",
    "vv2_birth_control",
    "vv2_easier_healing_mastery",
    "vv2_teaching_children_grants_skill",
    "vv2_hospital_recovery_heals",
    "vv2_gong_of_wonder_coconuts_fix",
    # two jumps in the pickup callbacks; owns no Origins bytes
    "vv2_everyone_collects_like_vv1",
    # companion only (its two job builders' award calls, at run time); owns no Origins bytes
    "vv2_collectibles_stay_collected",
    # companion only (the doorway drop and its callback, at run time); owns no Origins bytes
    "vv2_empty_stew_pot",
    # companion only (the adult dispatcher's Confused call, at run time); owns no Origins bytes
    "vv2_adult_confused",
    # companion only (the children's pastime pick, at run time); owns no Origins bytes
    "vv2_children_play",
    # companion only (the island event trigger's wait draws, at run time); owns no Origins bytes
    "vv2_more_frequent_island_events",
    # companion only: detours the panel's and the burial's elder tests at run time, owns no bytes (Esteemed Elders)
    "vv2_esteemed_elders",
    # the 0.1x-10x sliders: companion only (call sites, at run time); own no Origins bytes
    "vv2_collectible_frequency",
    "vv2_food_gain",
    "vv2_tech_gain",
    "vv2_skill_success",
    "vv2_age_speed",
    # the mushroom spawn roll and pickup; owns no Origins bytes
    "vv2_super_secret_golden_mushroom",
    "vv2_faster_village_scrolling",
    # Scrolling Popups: runtime detours only (its companion); owns no Origins bytes
    "vv2_scrolling_popups",
    # the pairing handler's woman-50 refusal, re-encoded in place behind a
    # drop test; owns no Origins bytes
    "vv2_manual_drop_breeding_overrides_birth_control",
    "vv2_write_village_statistics",
    # one string pointer and dead storage; owns no Origins bytes
    "vv2_numeric_keys_tip_wording",
    # the scene builder's two fire-pit draw blocks swapped in place; owns no
    # Origins bytes
    "vv2_firepit_dry_grass_above_wood",
    # the Crystal Ball's chooser case and Keep-it swap re-encoded in place;
    # owns no Origins bytes
    "vv2_fix_vanilla_bugs",
    # five jump-table entries and the case-4 body over the island-event
    # trigger's dead positive-kind branch; owns no Origins bytes
    "vv2_restore_missing_island_events",
    # the Details name box's limit, width string and copy-back lengths, in place;
    # owns no Origins bytes
    "vv2_details_full_names",
    # Children's Graves Say Apprentice: the grave panel's rank pick re-encoded in
    # place; owns no Origins bytes
    "vv2_apprentice_graves",
    # Checked Skill Preferences are listed as Jobs on Graves: the burial writer
    # re-encoded in place; owns no Origins bytes
    "vv2_preferred_job_graves",
    # Every Island Event Can Happen: the event conditions' technology tests and raises, in place; owns no Origins
    # bytes
    "vv2_every_island_event_can_happen",
}


class VV1VV2OriginsPlaytestTests(unittest.TestCase):
    def test_standalone_records_are_enabled_for_requested_playtest(self) -> None:
        for filename, feature_id in (
            ("vv1_origins_feature.json", "vv1_enable_origins_exclusive_features"),
            ("vv1_origins_village_wide_upgrades.json", "vv1_origins_village_wide_upgrades"),
            ("vv2_origins_feature.json", "vv2_enable_origins_exclusive_features"),
            ("vv2_origins_village_wide_upgrades.json", "vv2_origins_village_wide_upgrades"),
        ):
            with self.subTest(feature=feature_id):
                record = json.loads((ROOT / "data" / filename).read_text(encoding="utf-8"))
                self.assertEqual(record["id"], feature_id)
                self.assertIs(record.get("enabled", True), True)
                if feature_id == "vv2_origins_village_wide_upgrades":
                    # A route only (#506 review): the payload it carried was
                    # reachable from no row and was removed.
                    self.assertEqual(record["patches"], [])
                else:
                    self.assertTrue(record["patches"])
                if "origins_feature" in filename:
                    self.assertIs(record["catalog_enabled"], True)
                    self.assertIs(record["catalog_hidden"], False)
                    # These are shipped (no longer confirmation-pending): the
                    # description is the real user-facing Origins Upgrades blurb.
                    self.assertIn(
                        "Adds Origins-style Upgrades buttons", record["description"]
                    )

        source_vv1 = (ROOT / "scripts" / "build_vv1_origins_feature.py").read_text(encoding="utf-8")
        source_vv2 = (ROOT / "scripts" / "build_vv2_origins_feature.py").read_text(encoding="utf-8")
        source_village = (ROOT / "scripts" / "build_village_wide_origins_features.py").read_text(encoding="utf-8")
        for source in (source_vv1, source_vv2):
            self.assertIn('"enabled": True', source)
            self.assertIn('"catalog_enabled": True', source)
            self.assertIn('"catalog_hidden": False', source)
        self.assertIn('feature["enabled"] = enabled', source_village)
        self.assertIn("enabled = True", source_village)

    def test_public_ids_are_catalog_gui_cli_and_dependency_resolvable(self) -> None:
        catalog = load_fun_patches()
        catalog_ids = {item.id for item in catalog}
        self.assertTrue(PUBLIC.issubset(catalog_ids))
        self.assertTrue(PUBLIC.issubset({item.id for _, items in group_fun_patches(load_builds(), catalog) for item in items}))
        help_text = subprocess.check_output(
            [sys.executable, "src/vv_fun_patcher.py", "dry-run", "--help"],
            cwd=ROOT,
            text=True,
        )
        for feature_id in PUBLIC:
            if feature_id.endswith("_origins_village_wide_upgrades"):
                self.assertIn(feature_id, help_text)
            else:
                self.assertNotIn(feature_id, help_text)
            request = (
                [f"{feature_id[:3]}_enable_origins_exclusive_features", feature_id]
                if feature_id.endswith("_origins_village_wide_upgrades")
                else [feature_id]
            )
            self.assertEqual(
                resolve_fun_patch_ids(request, game_id=feature_id[:3], patches=catalog),
                request,
            )
            self.assertEqual(get_fun_patch(feature_id).id, feature_id)

        for feature_id in (
            "vv1_full_mastery_all_stage_a_candidate",
            "vv2_full_mastery_all_stage_a_candidate",
            "vv2_individual_full_mastery_candidate",
        ):
            with self.subTest(feature=feature_id):
                self.assertNotIn(feature_id, catalog_ids)
                with self.assertRaises(PatcherError):
                    get_fun_patch(feature_id)

    def test_crash_trigger_and_playtest_boundaries_are_documented(self) -> None:
        docs = [
            ROOT / "README.md",
            ROOT / "docs" / "origins-playtest-readiness.md",
            ROOT / "docs" / "origins-player-runtime-checklist.md",
            ROOT / "docs" / "transparency-log.md",
        ]
        for path in docs:
            text = path.read_text(encoding="utf-8")
            folded = " ".join(text.split()).casefold()
            self.assertIn("time warp", folded)
            self.assertIn("food point doubler", folded)
            self.assertIn("crash", folded)
            self.assertIn("purchased/success dialog", folded)
            self.assertIn("playtest", folded)
            self.assertIn("runtime", folded)

    def test_remaining_vv2_features_render_without_origins_owners(self) -> None:
        build = next(item for item in load_builds() if item.id == "vv2")
        source = ROOT / "research" / "stock-executables" / build.input_name
        catalog = load_fun_patches()
        remaining = [
            patch.id
            for patch in catalog
            if patch.game_id == "vv2"
            and patch.id not in {
                "vv2_full_mastery_all_stage_a_candidate",
                "vv2_individual_full_mastery_candidate",
                # The parentage tracker is deliberately NOT Origins-free: its
                # loader trampoline lives in the page Origins appends, because
                # VV2's own code cave is occupied by the renamed-build crash
                # guard. Selecting it resolves the Origins base in, which is
                # exactly what this test exists to prove the OTHER features do
                # not do -- so it belongs outside the set rather than inside it.
                "vv2_write_parentage_log",
                "vv2_learning_never_fails",
                # Improved Pathfinding patches no byte at all: its companion
                # is loaded by the Origins companion's per-frame sweep, so
                # the row declares the Origins base as a dependency and
                # selecting it resolves the base in -- the same reason the
                # parentage tracker sits outside this set.
                "vv2_improved_pathfinding",
                # Skin Tones requires the parentage tracker (its conception and birth notices give a baby both
                # parents' tones; Codex, PR #900), so selecting it resolves the Origins base in -- outside this
                # set for the same reason.
                "vv2_skin_tones",
                "vv2_builders_fix_huts",
                # Teaching Children Stops at 50: loaded the same way, and it
                # also depends on the lesson row it caps.
                "vv2_teaching_children_cap_50",
                # Healers Study Plants Regardless of Food: loaded the same way.
                "vv2_healers_study_regardless_of_food",
                # Villagers Work Their Own Job First: loaded by the fix-huts companion.
                "vv2_builders_and_healers_work_first",
                # Story / Cheat Upgrades: loaded by the Origins companion, and
                # it requires the Origins upgrades row itself.
                "vv2_story_cheat_upgrades",
                # ...and its tech-point prices, which require it.
                "vv2_story_cheat_upgrades_cost_tech_points",
                # Revive Buried/Disappeared Villagers: requires Story / Cheat Upgrades too.
                "vv2_revive_from_graves",
                # More Island Events and the Isola Grand Event Collection: both require Story / Cheat
                # Upgrades (the separate rare roll runs them), so selecting them resolves the Origins base in.
                "vv2_more_island_events",
                "vv2_isola_grand_event_collection",
                # Village Solidarity: requires Story / Cheat Upgrades too, so the Origins base resolves in.
                "vv2_village_solidarity",
                # Show Cause of Death on Graves: loaded by the Origins
                # companion, so it declares the Origins base.
                "vv2_cause_of_death",
                # Original Looks: Reset to original is in the Origins Change
                # Appearance windows, so it declares the Origins base.
                "vv2_original_look",
                # Change Sex and Gender Presentation: its choices are in the Origins Change Appearance
                # window, so it declares the Origins base.
                "vv2_gender_presentation",
                # Village Solidarity: requires Story / Cheat Upgrades (the new events move it), so selecting it
                # resolves the Origins base in.
                "vv2_village_solidarity",
                *PUBLIC,
            }
            # a catalog-wide selection leaves out each pair's alternative (Use Unicode Font)
            and patch.id not in ALTERNATIVE_FUN_PATCH_IDS
        ]
        self.assertEqual(set(remaining), REMAINING)
        public_offsets = set()
        for filename in ("vv2_origins_feature.json", "vv2_origins_village_wide_upgrades.json"):
            record = json.loads((ROOT / "data" / filename).read_text(encoding="utf-8"))
            public_offsets.update(int(item["offset"], 0) for item in record["patches"])
        for mode in load_patch_modes():
            with self.subTest(mode=mode.id):
                rendered, applied = render_patched_bytes(source, build, mode.id, remaining)
                self.assertEqual(len(rendered), build.size)
                owners = {item["owner"].removeprefix("feature:") for item in applied}
                self.assertTrue(PUBLIC.isdisjoint(owners))
                self.assertTrue(
                    public_offsets.isdisjoint(
                        {
                            int(item["offset"], 0)
                            for item in applied
                            if item["owner"].removeprefix("feature:") in PUBLIC
                        }
                    )
                )
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp) / build.title
            game.mkdir()
            copied = game / build.input_name
            copied.write_bytes(source.read_bytes())
            from vv_fun_patcher import apply_patch  # noqa: PLC0415

            output, log_path = apply_patch(copied, "collection_progression", fun_patch_ids=remaining)
            self.assertFalse((output.parent / "VVFP VV2 Origins Icons.dll").exists())
            self.assertFalse((output.parent / "VVFP Origins Icons.dll").exists())
            log = json.loads(log_path.read_text(encoding="utf-8"))
            self.assertTrue(PUBLIC.isdisjoint(log["fun_patches"]))


if __name__ == "__main__":
    unittest.main()
