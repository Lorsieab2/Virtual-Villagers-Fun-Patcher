from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

import package_hd_art
import patcher_files
import vv_long_paths
import vv_village_scores
from picture_kit import styles as picture_styles
from transparency import write_transparency_artifacts

ROOT = Path(__file__).resolve().parents[1]
SOURCE_TEXT_DIGEST_ALGORITHM = "vvfp.source-text.v1"


def canonical_source_text_bytes(payload: bytes) -> bytes:
    """Canonical UTF-8/no-BOM/LF bytes for authenticated tracked source text."""
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise PatcherError("Authenticated source text is not valid UTF-8.") from exc
    return text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")


def source_text_sha256(payload: bytes) -> str:
    return hashlib.sha256(canonical_source_text_bytes(payload)).hexdigest().upper()
MANIFEST_PATH = ROOT / "data" / "builds.json"
EXPANDED_STATIC_REPAIR_INTEGRATION_PATH = (
    ROOT / "data" / "expanded_256_static_repair_integration.json"
)
EXPANDED_STATIC_REPAIR_INTEGRATION_SCHEMA_PATH = (
    ROOT / "data" / "schemas" / "expanded_256_static_repair_integration.schema.json"
)
EXPANDED_ATOMIC_WRITER_INTEGRATION_PATH = (
    ROOT / "data" / "expanded_atomic_writer_integration.json"
)
EXPANDED_ATOMIC_WRITER_INTEGRATION_SCHEMA_PATH = (
    ROOT / "data" / "schemas" / "expanded_atomic_writer_integration.schema.json"
)
VV3_EXPANDED_TIME_WARP_CORE_PATH = (
    ROOT / "data" / "vv3_expanded_time_warp_core.json"
)
EXPANDED_STATIC_REPAIR_INTEGRATION_SHA256 = (
    "90E50499192D9B5A303EAF2E85124D303E42A1B9CC1D9CF902D20A178504B035"
)
EXPANDED_ATOMIC_WRITER_INTEGRATION_SHA256 = (
    "1B7068D0679CA896706AA201D27726AF612FD167C0406C5D509774E40728F6A6"
)
EXPANDED_MANIFEST_IDENTITIES = {
    "vv3": {
        "source_sha256": "8BC5DB382D02BC5C21AD5F607580D60FF44A6519CC7EB133F03113BAACAE6503",
        "prototype_sha256": "6EE3361A7AC35F441763647C1E2FC9EC49569DE5EF372BDB41D243D03002D601",
        "patch_count": 1263,
        "patches_sha256": "04B93127BC4D5C6787AB013DE9205813D44947DBC16A370DBC234C06588AC3FB",
    },
    "vv4": {
        "source_sha256": "6D27A429FFCA5F1F71FDD7ECA761ED1BB67E85F976494BA178B3D7BE01F1B220",
        "prototype_sha256": "3697317341C23B107F8C06F6D4164BC4602BF5CB90DFB56A6B68EB7EA3C43EE1",
        "patch_count": 1771,
        "patches_sha256": "99ABB42FF46A05B92DA96D7EB80F86A8BA5B165CC83795209C652044A683ED71",
    },
    "vv5": {
        "source_sha256": "92946781980220E9D1A2E6C573925519934608F5215F4A0F8CE3B90088C5C65D",
        "prototype_sha256": "1C825CB6AC3C7E1368D3EFD9C81E844A336AB31C7EBA0971674601F25E3E8F0B",
        "patch_count": 1951,
        "patches_sha256": "D0E899B112C106AF136D6D2F91C68C97CF6B431DB6F5457CBD6211852BA01431",
    },
}
VV5_ORIGINS_STOCK_SHA256 = "92946781980220E9D1A2E6C573925519934608F5215F4A0F8CE3B90088C5C65D"
VV5_ORIGINS_RELOCATION_PARTITIONS = {
    "payload_internal_absolute": frozenset(
        {
            "0xDB087", "0xDB147", "0xDB1C3", "0xDB1D2", "0xDB21B", "0xDB22A",
            "0xDB354", "0xDB383", "0xDB399", "0xDB3B4", "0xDB3D5", "0xDB41E",
            "0xDB48E", "0xDB4C4", "0xDB4CB", "0xDB4D2", "0xDB4D8", "0xDB787",
            "0xDB793", "0xDB865", "0xDB88E", "0xDB895", "0xDB89B",
        }
    ),
    "cross_section_rel32": frozenset(
        {
            "0x18910", "0x1EB70", "0x237B1", "0x40A25", "0x4AF13", "0x4BC21", "0x94FBF",
            "0xDB01C", "0xDB021", "0xDB043", "0xDB055", "0xDB06C", "0xDB08E", "0xDB096",
            "0xDB0E1", "0xDB103", "0xDB115", "0xDB12C", "0xDB14E", "0xDB156", "0xDB1A4",
            "0xDB272", "0xDB283", "0xDB292", "0xDB38D", "0xDB3C3", "0xDB3ED", "0xDB415",
            "0xDB437", "0xDB45A", "0xDB462", "0xDB46C", "0xDB7AC", "0xDBA3B", "0xDBB22", "0xDBB27",
        }
    ),
    "external_absolute": frozenset(
        {"0x94B80", "0x94B85", "0x94B94", "0x94ED1", "0x94ED6", "0x94EE5", "0x94FBA"}
    ),
}
VV5_ORIGINS_NATIVE_OVERRIDE_PREIMAGES = {
    "0x1EB70": ("8C3F3900", "F67E3456"),
    "0x237B1": ("4BF23800", "8B742408"),
}
VV5_ORIGINS_RELOCATION_LEDGER_SHA256 = (
    # The expanded-256 relocation ledger is removed; this is the canonical
    # digest of an EMPTY row list, so the check below now asserts the ledger
    # stays gone rather than staying frozen at 66 rows.
    "4F53CDA18C2BAA0C0354BB5F9A3ECBE5ED12AB4D8E11BA873C2F11161202B945"
)
ORIGINS_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_origins_feature.json"
    for game_number in range(1, 6)
)
ORIGINS_VILLAGE_WIDE_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_origins_village_wide_upgrades.json"
    for game_number in range(1, 6)
)
# Asset-swap fun-patches: no executable bytes, only a companion file that
# replaces a base-game asset (verified via preimage/restore hashes).
TEXT_CHANGES_FEATURE_PATHS = (ROOT / "data" / "vv4_text_changes.json",)
# The numeric-keys rows: A New Home's companion-driven island navigation with
# its new mask-click tip, and The Lost Children's tip reworded to match.
NUMERIC_KEYS_FEATURE_PATHS = (
    ROOT / "data" / "vv1_number_keys_feature.json",
    ROOT / "data" / "vv2_numeric_keys_tip_feature.json",
)
# Restore Missing Island Events: A New Home's and The Lost Children's island
# events the original game contains but never runs, put into the game's own
# random roll, plus (The Lost Children) the lore pages whose text the game
# ships without code.  Executable bytes only, each guarded in place.
RESTORE_MISSING_ISLAND_EVENTS_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_restore_missing_island_events_feature.json"
    for game_number in (1, 2)
)
# Every Island Event Can Happen (A New Home, The Lost Children, The Secret City, New Believers; the owner,
# 2026-11-17): the stock island events' technology-level requirements are dropped and every technology an event
# raises goes up by 1 to the top level.  Executable bytes only, each guarded in place; generated by
# scripts/build_every_island_event_can_happen_features.py.  The Tree of Life has no technology requirement and
# every raise already stops at the top, so it has no row.
EVERY_ISLAND_EVENT_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_every_island_event_can_happen_feature.json"
    for game_number in (1, 2, 3, 5)
)
# Show Parents in Details Screen: A New Home's true-parentage companion, which
# keeps every villager's parents in a sidecar and draws them in the portrait.
SHOW_PARENTS_FEATURE_PATHS = (ROOT / "data" / "vv1_show_parents_feature.json",)
# Sort by Age/Skill/Health in Details Screen: A New Home's companion that
# walks the Details arrows in the later games' orders and draws the band.
SORT_BY_FEATURE_PATHS = (ROOT / "data" / "vv1_sort_by_feature.json",)
# Improved Pathfinding: The Secret City's route planning for A New Home's and
# The Lost Children's walkers, one shared companion that detours the walk
# routines at run time; no executable bytes.
IMPROVED_PATHFINDING_FEATURE_PATHS = (
    ROOT / "data" / "vv1_improved_pathfinding_feature.json",
    ROOT / "data" / "vv2_improved_pathfinding_feature.json",
)
# Watering the Field Trains Building: A New Home's garden watering ends with a
# Building practice roll while it advances the garden; companion only.
WATERING_BUILDS_FEATURE_PATHS = (
    ROOT / "data" / "vv1_watering_trains_building_feature.json",
    # Misc Text Fixes: the owner's corrections to A New Home's English
    # string table, each guarded in place.
    ROOT / "data" / "vv1_misc_text_fixes_feature.json",
    # Dropping an Adult on a Child Tells a Story (A New Home and The Lost
    # Children): the drop of an adult on a child tells that child a story,
    # as in the later games; companion only ("VVFP Storytelling.dll"),
    # started by VVFP Startup.dll; generated by
    # scripts/build_storytelling_features.py.
    ROOT / "data" / "vv1_storytelling_feature.json",
    ROOT / "data" / "vv2_storytelling_feature.json",
)
# Builders Fix Huts When Idle (default-off): one companion for all five
# games; VV1/VV2/VV4/VV5 load it from a per-frame companion, VV3 through a
# stub overlaid on the page Origins appends.
FIX_HUTS_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_builders_fix_huts_feature.json"
    for game_number in range(1, 6)
) + tuple(
    # Villagers Work Their Own Job First: the addendum to Builders Fix Huts When
    # Idle, whose companion loads "VVFP Work First.dll".
    ROOT / "data" / f"vv{game_number}_work_first_feature.json"
    for game_number in range(1, 6)
)
# Lessons stop at 50: one companion for A New Home, The Lost Children and
# The Secret City, on top of the ordinary lesson rows. VV1/VV2 load it from
# the Origins companion (run-time detour on the lesson row's own cave; no
# executable bytes); VV3 reaches it through a stub overlaid on the page
# Origins appends.
LESSON_CAP_FEATURE_PATHS = (
    ROOT / "data" / "vv1_school_lessons_cap_feature.json",
    ROOT / "data" / "vv2_teaching_children_cap_feature.json",
    ROOT / "data" / "vv3_chief_lessons_cap_feature.json",
    # Healers Study Plants Regardless of Food: A New Home's and The Lost
    # Children's plant study continues at high food; companion only, loaded
    # by the Origins companion.
    ROOT / "data" / "vv1_healers_study_feature.json",
    ROOT / "data" / "vv2_healers_study_feature.json",
)
# Tribal Chief Supervises the Hospital (The Secret City, default on): the
# chief's supervision roll also helps a healer's cure.  Companion only ("VVFP
# VV3 Chief Hospital.dll"), started by VVFP Startup.dll; generated by
# scripts/build_chief_hospital_feature.py.
CHIEF_HOSPITAL_FEATURE_PATHS = (ROOT / "data" / "vv3_chief_hospital_feature.json",)
# Both Factions: Nature and Magic (The Secret City, default on): the other
# faction can be bought on the Tech screen and both work at once; the save
# keeps the first one only and the second is kept in a per-save file.
# Companion only ("VVFP VV3 Both Factions.dll"), started by VVFP Startup.dll;
# generated by scripts/build_vv3_both_factions_feature.py.
BOTH_FACTIONS_FEATURE_PATHS = (ROOT / "data" / "vv3_both_factions_feature.json",)
# The Secret City's fruit trees on one schedule: All Fruit Trees Refill at the
# Same Time, or Fruit Trees Take Turns Refilling -- never both (each row names
# the other in "conflicts"). Companion only, one DLL each ("VVFP VV3 Trees
# Refill Together.dll", "VVFP VV3 Trees Take Turns.dll"), started by VVFP
# Startup.dll; generated by scripts/build_vv3_fruit_tree_timing_features.py.
FRUIT_TREE_TIMING_FEATURE_PATHS = (
    ROOT / "data" / "vv3_fruit_trees_refill_together_feature.json",
    ROOT / "data" / "vv3_fruit_trees_take_turns_feature.json",
)
# Esteemed Elders' Totems Use No Villager Records (The Lost Children): the
# totems are kept in ElderTotems.dat beside each save, not in villager records.
# Companion only ("VVFP VV2 Totems.dll"), started by VVFP Startup.dll;
# generated by scripts/build_vv2_totems_feature.py.
VV2_TOTEMS_FEATURE_PATHS = (ROOT / "data" / "vv2_totems_out_of_entries_feature.json",)
# Difficulty Settings (The Tree of Life, New Believers; default on): the
# Options dialog's Easy / Normal / Hard row, as A New Home, The Lost Children
# and The Secret City have it, for the difficulty those two games already
# keep and play by.  Companion only ("VVFP Difficulty.dll"), started by VVFP
# Startup.dll; generated by scripts/build_difficulty_features.py.
DIFFICULTY_FEATURE_PATHS = (
    ROOT / "data" / "vv4_difficulty_settings_feature.json",
    ROOT / "data" / "vv5_difficulty_settings_feature.json",
)
# Genetics (A New Home; opt-in): a newborn's head from its parents, by the later games' rule.  Companion
# only ("VVFP VV1 Genetics.dll"), started by VVFP Startup.dll from its second word
# (STARTUP_LOADER_COMPANIONS_2); generated by scripts/build_vv1_genetics_feature.py.
GENETICS_FEATURE_PATHS = (ROOT / "data" / "vv1_genetics_feature.json",)
# Grey Hair at 55 (A New Home; on by default): a villager of 55 or more is drawn with a grey head, the age the
# later games switch to their old heads.  Companion only ("VVFP VV1 Grey Hair.dll" and two new Images), started
# by VVFP Startup.dll from its second word; generated by scripts/build_vv1_grey_hair_feature.py.
GREY_HAIR_FEATURE_PATHS = (ROOT / "data" / "vv1_grey_hair_feature.json",)
# Original Looks for Reset to Original (all five games; on by default): each villager's first-seen head, body
# and mask, for Change Appearance's "Reset to original".  Companion only ("VVFP Original Look.dll"), started
# by VVFP Startup.dll from its second word; generated by scripts/build_original_look_feature.py.
ORIGINAL_LOOK_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_original_look_feature.json" for game_number in range(1, 6)
)
# Render Unicode with In-Game Fonts (all five games; on by default): every printable Windows-1252 character
# drawn and measured in both game fonts and accepted when typed.  Companion only ("VVFP Unicode Text.dll"),
# started by VVFP Startup.dll from its second word; generated by scripts/build_unicode_text_feature.py.
UNICODE_TEXT_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_unicode_text_feature.json" for game_number in range(1, 6)
)
# Translations (all five games; on by default, English until a language is chosen): the text of the language
# chosen in the Translations window.  Companion only ("VVFP Translations.dll"), started by VVFP Startup.dll from
# its second word; generated by scripts/build_translations_feature.py.
TRANSLATIONS_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_translations_feature.json" for game_number in range(1, 6)
)
# Use Unicode Font (overrides in-game fonts) (all five games; off by default and in Owner's Defaults): every
# letter drawn in a Windows typeface the player picks.  Companion only ("VVFP Unicode Font.dll", the Unicode
# text companion's source built with VVFP_FONT_OVERRIDE), started by VVFP Startup.dll from its second word;
# generated by scripts/build_unicode_text_feature.py.  Mutually exclusive with Render Unicode with In-Game Fonts.
UNICODE_FONT_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_unicode_font_feature.json" for game_number in range(1, 6)
)
# Copy and Paste in Text Boxes (all five games; on by default): Ctrl+V / Shift+Insert, Ctrl+C / Ctrl+Insert
# and Ctrl+X in the game's text boxes.  Companion only ("VVFP Copy and Paste.dll"), started by VVFP
# Startup.dll from its second word; generated by scripts/build_copy_paste_feature.py.
COPY_PASTE_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_copy_paste_feature.json" for game_number in range(1, 6)
)
# Skip All on the Intro Story (A New Home, The Lost Children; on by default): The Secret City's Skip All
# button on the story pages, landing on the story's own help question.  Companion only ("VVFP Skip Intro.dll"),
# started by VVFP Startup.dll from its second word; generated by scripts/build_skip_intro_feature.py.
SKIP_INTRO_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_skip_all_intro_feature.json" for game_number in (1, 2)
)
# The overview map's clouds (on by default): "Disable Clouds on the Overview Map" (The Secret City, The Tree of
# Life, New Believers: the cloud loop of the overview screen's draw is skipped) and "Push Clouds Away on the
# Overview Map" (The Secret City: The Tree of Life's push, companion only, "VVFP Push Clouds.dll", started by
# VVFP Startup.dll from its second word); generated by scripts/build_overview_clouds_features.py.
OVERVIEW_CLOUDS_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_disable_overview_clouds_feature.json" for game_number in (3, 4, 5)
) + (ROOT / "data" / "vv3_push_overview_clouds_feature.json",)
# Heathens Keep Their Masks When Converted (New Believers; off by default, on in Owner's Defaults): a Heathen who
# joins the tribe keeps the mask they wore as their Change Appearance mask; companion only, "VVFP Heathens Keep
# Masks.dll", started by VVFP Startup.dll from its second word; generated by
# scripts/build_heathens_keep_masks_feature.py.
HEATHENS_KEEP_MASKS_FEATURE_PATHS = (ROOT / "data" / "vv5_heathens_keep_masks_feature.json",)
# Fog of Doom Lets Red and Orange Heathens Listen (New Believers; off by default, on in Owner's Defaults): in the Fog of Doom's
# thick fog a believer dropped on a Heathen in the orange or red mask with Faith below -10 starts the stock listening;
# companion only, "VVFP Fog Listening.dll", started by VVFP More Companions.dll from the third word; generated by
# scripts/build_fog_listening_feature.py.
FOG_LISTENING_FEATURE_PATHS = (ROOT / "data" / "vv5_fog_of_doom_every_heathen_listens_feature.json",
                               ROOT / "data" / "vv5_fog_of_doom_no_restrictions_feature.json")
# Skin Tones (all five games; off in the normal defaults and Select All, on in Owner's Defaults): each villager's skin tone, kept, handed down by the head rule and drawn; companion only, "VVFP Skin
# Tones.dll", started by VVFP More Companions.dll from the third word; the tones' sheets are made at patch time from
# the player's own pictures (_write_skin_tone_sheets); generated by scripts/build_skin_tones_feature.py.
SKIN_TONES_GAMES = (1, 2, 3, 4, 5)
SKIN_TONES_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{game}_skin_tones_feature.json" for game in SKIN_TONES_GAMES)
# Practicing Devotion Builds Faith and Divine Energy (New Believers; off by default, on in Owner's Defaults and Select
# All): each Devotion skill check of a believer gives a 1 in 10 chance of Faith +1 and a separate 1 in 10 chance of
# Divine Energy +1; companion only, "VVFP Devotion Faith.dll", started by VVFP More Companions.dll from the third word;
# generated by scripts/build_devotion_faith_feature.py.
DEVOTION_FAITH_FEATURE_PATHS = (ROOT / "data" / "vv5_devotion_builds_faith_feature.json",)
# Villagers Dropped on an Unfinished Statue May Honor (New Believers; on by default: the owner, 2026-11-27): a
# believer dropped on the statue while its next stage waits for technology Honors or is Confused, 1 in 2 each;
# companion only, "VVFP Statue Honoring.dll", started by VVFP More Companions.dll from the third word; generated by
# scripts/build_statue_honoring_feature.py.
STATUE_HONORING_FEATURE_PATHS = (ROOT / "data" / "vv5_unfinished_statue_drops_honor_feature.json",)
# Recharge God Powers (New Believers; on by default: the owner, 2026-12-07): a "Recharge God Powers" button on the
# Tech screen (renamed by the owner, 2026-12-11) fills Divine Energy to its cap for 2,000 tech points after a Windows
# OK/Cancel box (0 while Story / Cheat Upgrades makes the Origins upgrades free); companion only, "VVFP Recharge God
# Powers.dll", started by VVFP More Companions.dll from the third word; generated by
# scripts/build_recharge_god_powers_feature.py (the row's description is in data/vv5_recharge_god_powers_feature.json).
RECHARGE_GOD_POWERS_FEATURE_PATHS = (ROOT / "data" / "vv5_recharge_god_powers_feature.json",)
# Polish the Tribute Statue (New Believers; on by default: the owner, 2026-12-07): once the statue is finished,
# believers who practice Building may polish it for practice; companion only, "VVFP Statue Polishing.dll", started by
# VVFP More Companions.dll from the third word; generated by scripts/build_statue_polishing_feature.py.
STATUE_POLISHING_FEATURE_PATHS = (ROOT / "data" / "vv5_polish_finished_statue_feature.json",)
# Esteemed Elders in Every Game (A New Home, The Lost Children, The Tree of Life; off by default, on in Owner's
# Defaults): a villager with three or more mastered skills is titled "Esteemed Elder", as The Secret City and New
# Believers do in the stock game; companion only, "VVFP Esteemed Elders.dll", started by VVFP More Companions.dll
# from the third word; generated by scripts/build_esteemed_elders_feature.py.
ESTEEMED_ELDERS_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{game}_esteemed_elders_feature.json"
                                      for game in (1, 2, 4, 5))   # New Believers: never a current Heathen
# New Believers' four Heathen aging rows (the owner, 2026-11-22): Former Villagers Keep Aging Among the Heathens,
# Heathen Tribe Ages, Dies and Has Children, and the two skeleton rows (exclusive); one companion, "VVFP Heathen
# Aging.dll", started by VVFP More Companions.dll from the third word, and a flag file per row;
# scripts/build_heathen_aging_features.py.
# Since v1.35.101 the tribe row and All Heathens Leave Skeletons are folded into "Heathen Tribe Expansion and
# Evolution" (with Heathens can be selected in Island Events/Heathen-Exclusive Events): FOLDED_FUN_PATCH_IDS below;
# scripts/build_heathen_tribe_evolution_feature.py.
HEATHEN_AGING_FEATURE_PATHS = tuple(ROOT / "data" / f"vv5_{row}_feature.json" for row in (
    "former_villagers_keep_aging", "former_villager_heathens_leave_skeletons", "heathen_tribe_evolution"))
# Rows folded into another (old id -> the row that does what it did).  A saved selection, a preset or a command line
# naming an old id gets the new row (migrated_fun_patch_ids); the old rows are no longer in the catalog.
FOLDED_FUN_PATCH_IDS = {
    "vv5_heathen_tribe_ages": "vv5_heathen_tribe_evolution",
    "vv5_all_heathens_leave_skeletons": "vv5_heathen_tribe_evolution",
    "vv5_heathens_in_island_events": "vv5_heathen_tribe_evolution",
}


def migrated_fun_patch_ids(ids) -> list[str]:
    """`ids` with every folded row's id replaced by the row that folds it (FOLDED_FUN_PATCH_IDS), in order, each
    id once."""
    result: list[str] = []
    for patch_id in ids:
        patch_id = FOLDED_FUN_PATCH_IDS.get(patch_id, patch_id)
        if patch_id not in result:
            result.append(patch_id)
    return result


# Files an earlier patcher shipped that no row ships any more, removed from a re-patched folder like any patcher
# file a build does not include (_remove_unselected_companions), only when byte for byte the file it shipped: the
# folded rows' flag files, which "VVFP Heathen Aging.dll" and "VVFP Heathen Mausoleum.dll" still honour.
RETIRED_PATCHER_FILES: dict[str, tuple[tuple[str, str], ...]] = {
    "vv5": (
        ("VVFP Heathen Aging Tribe.txt", "7F1E6C60140BB449EB2547F82530AFDA5ED751C4E07E8F08EC54A5A51202AB51"),
        ("VVFP Heathen Skeletons All.txt", "6265A08B6E27580333E93D748968C2776F6073B209625312C866AC9944F4D073"),
        ("VVFP Heathen Aging Events.txt", "8E23B79D671B24BF68A3AC4292567B92258E286221FA9D6582A5E03DCD66935E"),
    ),
}
# X Buttons to Remove Chosen Founders (The Tree of Life, New Believers; on by default, in Owner's Defaults and Select
# All; the owner, 2026-11-24): on the "Select 5 villagers" screen an X beside each chosen villager sends them away so
# another can be picked; companion only, "VVFP Founder X Buttons.dll", started by VVFP More Companions.dll from the
# third word; generated by scripts/build_founder_x_buttons_features.py.
FOUNDER_X_BUTTONS_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{game}_founder_x_buttons_feature.json" for game in (4, 5))
# Max Divine Energy Continues to Increase (New Believers; off by default, on in Owner's Defaults only; the owner,
# 2026-11-25): the Divine Energy cap is no longer held at 1,000; companion only, "VVFP Divine Energy Cap.dll", started
# by VVFP More Companions.dll from the third word; generated by scripts/build_divine_energy_cap_feature.py.
DIVINE_ENERGY_CAP_FEATURE_PATHS = (ROOT / "data" / "vv5_max_divine_energy_increases_feature.json",
                                   # Adjustable Max Divine Energy (the owner, 2026-12-12): the same companion,
                                   # stretched to the slider (MAX_DIVINE_ENERGY_* below); same script.
                                   ROOT / "data" / "vv5_adjustable_max_divine_energy_feature.json")
# Sharp Full Screen Picture (AI 4K Filter) (all five games; off by default; the owner, 2026-11-26/27, and 2026-12-03:
# "in all games"): the game's picture drawn sharp at the screen's own size by "VVFP Sharp Picture.dll", started by VVFP
# More Companions.dll from the third word; generated by scripts/build_sharp_picture_feature.py.
SHARP_PICTURE_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{game}_sharp_picture_feature.json" for game in range(1, 6))
# Big Game Window (A New Home, The Lost Children, The Secret City, The Tree of Life; on by default; the owner,
# 2026-12-05: "Always big"): the game's window opens at New Believers' size, 1024x768, by "VVFP Big Window.dll", started
# by VVFP More Companions.dll from the third word; generated by scripts/build_big_window_feature.py.  New Believers'
# own window is already that size: no row there.
BIG_WINDOW_GAMES = (1, 2, 3, 4)
BIG_WINDOW_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{game}_big_window_feature.json" for game in BIG_WINDOW_GAMES)
# No Racing or Jumping Contest (The Tree of Life, New Believers: the only games with the two; off by default and in
# Owner's Defaults; the owner, 2026-12-07): a child dropped on a child no longer starts Racing! or Jumping contest;
# companion only, "VVFP No Racing.dll", started by VVFP More Companions.dll from the third word; generated by
# scripts/build_no_racing_feature.py.
NO_RACING_GAMES = (4, 5)
NO_RACING_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{game}_no_racing_or_jumping_contest_feature.json"
                                for game in NO_RACING_GAMES)
# Heathen Masks on the Shrine to the Ancestors and Masks on the Mausoleum's Graves (New Believers; off by default, on
# in Owner's Defaults: the owner, 2026-12-07): a grave's portrait wears the mask its villager wore in life, the game's
# own mask art; both ship "VVFP Grave Masks.dll" (started by VVFP More Companions.dll from the third word) with a flag
# of their own; generated by scripts/build_grave_masks_feature.py.
GRAVE_MASKS_FEATURE_PATHS = (ROOT / "data" / "vv5_shrine_grave_masks_feature.json",
                             ROOT / "data" / "vv5_mausoleum_grave_masks_feature.json")
# All Children Collect a Dropped-On Item (all five games; off by default, on in Owner's Defaults; the owner,
# 2026-12-07): dropping one child on a mushroom or collectible credits every child once and sends the others to run
# over for show; companion only, "VVFP All Children Collect.dll", started by VVFP More Companions.dll from the third
# word; generated by scripts/build_all_children_collect_feature.py.
ALL_CHILDREN_COLLECT_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{game}_all_children_collect_feature.json"
                                           for game in range(1, 6))
# Time Controls (all five games; on by default and in Owner's Defaults; the owner, 2026-12-30): a button on the Options
# screen whose window has Pause, Resume, Slow, Normal, Fast, 5x, 10x and Choose Time Skip Amount; companion only, "VVFP
# Time Controls.dll", started by VVFP More Companions.dll from the fourth word; generated by
# scripts/build_time_controls_feature.py.
TIME_CONTROLS_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{game}_time_controls_feature.json" for game in range(1, 6))
# Fraternal Twins and Triplets (all five games; off by default, on in Owner's Defaults; the owner, 2026-12-30): half the
# multiple births give each baby its own sex, looks, likes and dislikes; companion only, "VVFP Fraternal Twins.dll",
# started by VVFP More Companions.dll from the fourth word; generated by scripts/build_fraternal_twins_features.py.
FRATERNAL_TWINS_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{game}_fraternal_twins_feature.json" for game in range(1, 6))

# The Restored Pain Totem Keeps Its Lightning (New Believers; off by default and in Owner's Defaults; the owner,
# 2026-12-30); needs Guardians of Isola Rewrite; guarded exe bytes only; generated by
# scripts/build_vv5_totem_features.py.
PAIN_TOTEM_FEATURE_PATHS = (ROOT / "data" / "vv5_pain_totem_lightning_feature.json",)


# Every multiplier slider goes LESS as well as more (the owner, 2026-11-17): 0.1 to its maximum in steps of 0.1, 1 the
# normal game.  A slider's number is kept as an int when it is whole (2, not 2.0: settings files and the choice files
# beside the companions read as before) and as a float of one decimal place otherwise (0.5).
MULTIPLIER_MINIMUM_TENTHS = 1


def multiplier_tenths(value) -> int | None:
    """A multiplier in tenths (0.5 -> 5, 2 -> 20), or None when `value` is not a number of at most one decimal place
    (a bool, text, NaN, 0.25)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, int):
        return value * 10
    if value != value or value in (float("inf"), float("-inf")):
        return None
    tenths = round(value * 10)
    return tenths if abs(value * 10 - tenths) < 1e-6 else None


def multiplier_number(tenths: int) -> int | float:
    """The multiplier `tenths` stand for: an int when whole (20 -> 2), else one decimal place (5 -> 0.5)."""
    return tenths // 10 if tenths % 10 == 0 else round(tenths / 10, 1)


def multiplier_text(value) -> str:
    """A multiplier as players read it and the companions parse it: "2", "0.5"."""
    tenths = multiplier_tenths(value)
    if tenths is None:
        raise ValueError(f"not a multiplier: {value!r}")
    return str(tenths // 10) if tenths % 10 == 0 else f"{tenths // 10}.{tenths % 10}"


class MultiplierRange:
    """A slider's numbers, 0.1 to `maximum` in steps of 0.1 (1 is the normal game).  [0] is the smallest, [-1] the
    largest; `value in` it is True for any number of at most one decimal place within them; iterating gives every
    step."""

    def __init__(self, maximum: int, minimum_tenths: int = MULTIPLIER_MINIMUM_TENTHS) -> None:
        self.minimum_tenths, self.maximum_tenths = minimum_tenths, maximum * 10

    def __getitem__(self, index: int):
        if index == 0:
            return multiplier_number(self.minimum_tenths)
        if index == -1:
            return multiplier_number(self.maximum_tenths)
        raise IndexError(index)

    def __contains__(self, value) -> bool:
        tenths = multiplier_tenths(value)
        return tenths is not None and self.minimum_tenths <= tenths <= self.maximum_tenths

    def __iter__(self):
        return (multiplier_number(tenths) for tenths in range(self.minimum_tenths, self.maximum_tenths + 1))

    def __len__(self) -> int:
        return self.maximum_tenths - self.minimum_tenths + 1

    def __repr__(self) -> str:
        return f"MultiplierRange({self[0]}..{self[-1]})"

    def clamp(self, value) -> int | float | None:
        """`value` rounded to a tenth and kept within the range (a saved 0 is 0.1, a saved 500 the maximum), or None
        when it is not a number (a bool, text, NaN)."""
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
            return None
        if value in (float("inf"), float("-inf")):
            return self[-1] if value > 0 else self[0]
        tenths = round(value * 10)
        return multiplier_number(max(self.minimum_tenths, min(self.maximum_tenths, tenths)))


def parse_multiplier(text: str) -> int | float | None:
    """A typed multiplier ("0.5", ".5", "2", "2x", "1,5"): the number rounded to a tenth, or None when nothing like a
    number was typed.  Not range-checked (MultiplierRange.clamp does that)."""
    cleaned = str(text).strip().rstrip("xX").strip().replace(",", ".")
    if not cleaned or not cleaned.isascii():
        return None
    sign = ""
    if cleaned[0] in "+-":
        sign, cleaned = cleaned[0], cleaned[1:]
    whole, dot, fraction = cleaned.partition(".")
    if not (whole or fraction) or (whole and not whole.isdigit()) or (fraction and not fraction.isdigit()) \
            or (dot and not fraction and not whole):
        return None
    value = float(sign + (whole or "0") + "." + (fraction or "0"))
    value = max(-1e12, min(1e12, value))            # a huge number is simply far out of range (never inf)
    return multiplier_number(round(value * 10))


def multiplier_argument(multipliers: "MultiplierRange"):
    """An argparse type for a multiplier option: a number of at most one decimal place within `multipliers`."""
    def parse(text: str):
        value = parse_multiplier(text)
        if value is None or value not in multipliers:
            raise argparse.ArgumentTypeError(
                f"must be a number from {multipliers[0]} to {multipliers[-1]} in steps of 0.1, not {text!r}")
        return value
    return parse


def validate_multiplier(name: str, multiplier, multipliers: "MultiplierRange"):
    """`multiplier` as its canonical number (int when whole), or a PatcherError naming the slider."""
    if multiplier not in multipliers:
        raise PatcherError(
            f"{name}: the multiplier must be a number from {multipliers[0]} to {multipliers[-1]} in steps of 0.1, "
            f"not {multiplier!r}. Nothing was written."
        )
    return multiplier_number(multiplier_tenths(multiplier))


# 0.1-10x Tech Cost (all five games; off by default, and Owner's Defaults and
# Select All leave it off too): every technology price on the Tech screen in
# place, x N (2 to 100); generated by scripts/build_tech_cost_multiplier_features.py.
TECH_COST_MULTIPLIER_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_tech_cost_multiplier_feature.json" for game_number in range(1, 6)
)
# Its multiplier, the patcher window's slider (the owner, 2026-11-07: "2-10x Tech Cost"; 2026-11-15: every such
# slider to 100; 2026-11-17: down to 0.1 too, 1 the normal prices). The manifests' bytes are x 3, the default;
# apply_tech_cost_multiplier writes x N when a build is published (each price rounded to a whole tech point, never
# below 1).  The biggest price at x 100 is 25,000,000 (A New Home's 250,000), well within the price's signed 32-bit
# immediate.
# The players' default is 1, the normal prices (the owner, 2026-11-27: "all difficulty sliders are set to 1x or
# whatever vanilla stock is"); Owner's Defaults sets OWNERS_DEFAULT_SLIDER (src/vv_fun_patcher_gui.py).
TECH_COST_MULTIPLIER_DEFAULT = 1
TECH_COST_MANIFEST_MULTIPLIER = 3              # what the manifests' bytes and words are rendered at (x 3)
TECH_COST_MULTIPLIER_RANGE = MultiplierRange(10)
# Hungrier Villagers (0.1-10x Meals) (all five games; off by default): every villager meal's two food amounts in
# place, x N; generated by scripts/build_hungrier_villagers_features.py.  The manifests' bytes are x 2, the
# default; apply_meal_multiplier writes x N when a build is published (the owner, 2026-11-07).  A meal is whole food,
# so a multiplier whose 2 x N is whole (0.5, 1, 1.5, 2 ...) is written in the bytes; any other (0.1, 0.3, 1.7 ...)
# leaves the bytes at the normal 2 and "VVFP Meal Scale.dll" takes 2 x N on average (MEAL_SCALE_DLL).
HUNGRIER_VILLAGERS_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_hungrier_villagers_feature.json" for game_number in range(1, 6)
)
MEAL_MULTIPLIER_DEFAULT = 1                    # the normal meals (the owner, 2026-11-27; see the Tech Cost default)
MEAL_MANIFEST_MULTIPLIER = 2                   # what the manifests' bytes and words are rendered at (x 2, -4)
MEAL_MULTIPLIER_RANGE = MultiplierRange(10)
MEAL_STOCK = 2
# Each meal amount is the signed byte of a `push imm8` (-2 in the stock game), so -128 is the most it can take:
# x 64.  A slider above 64 is written as x 64 (the game's limit), never wrapped round to a food gain.
MEAL_MULTIPLIER_SAFE_MAXIMUM = 64
# The meal companion and the number it reads (tenths of the multiplier's 2 food, ASCII, e.g. "0.3"), written beside
# it at every publish of a build with the row; the companion acts only when 2 x N is not whole.
MEAL_SCALE_DLL = "VVFP Meal Scale.dll"
MEAL_SCALE_CHOICE_FILE = "VVFP Meal Scale.txt"
# Skin Tones' preferred skin tone beside "VVFP Skin Tones.dll" (src/vv_skin_tones.py CHOICE_FILE; owned like the
# other setting files, so a re-patch without the row drops it).
SKIN_TONES_CHOICE_FILE = "VVFP Skin Tones.txt"
# ...and its Random inheritance chance beside it (src/vv_skin_tones.py RANDOM_FILE), owned the same way.
SKIN_TONES_RANDOM_FILE = "VVFP Skin Tones Random Inheritance.txt"
# ...and its Twins and triplets sliders beside it (src/vv_skin_tones.py TWINS_FILE), owned the same way.
SKIN_TONES_TWINS_FILE = "VVFP Skin Tones Twins.txt"


def meal_in_bytes(multiplier) -> bool:
    """Whether Hungrier Villagers at x `multiplier` is written in the meal bytes (2 x N whole food, N counted as at most
    MEAL_MULTIPLIER_SAFE_MAXIMUM, as the bytes and the companion both count it) rather than left to the meal
    companion."""
    tenths = min(multiplier_tenths(multiplier), MEAL_MULTIPLIER_SAFE_MAXIMUM * 10)
    return (MEAL_STOCK * tenths) % 10 == 0
# 0.1-10x Sickness (all five games; off by default) and Sickness works like VV1-3 (The Tree of Life, New Believers):
# scripts/build_sickness_features.py.  The slider's rows hold no render bytes: apply_sickness_multiplier writes x N
# at publish into whichever sickness roll the build has (stock, or Sickness works like VV1-3's), so they stack.
SICKNESS_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_sickness_multiplier_feature.json" for game_number in range(1, 6)
) + tuple(ROOT / "data" / f"vv{game_number}_sickness_like_vv3_feature.json" for game_number in (4, 5))
SICKNESS_MULTIPLIER_DEFAULT = 1                # the normal sickness (the owner, 2026-11-27; see the Tech Cost default)
# 0.1 to 10: the smallest stock modulus is 1,000, so x 100 is rand(10), never rand(0); the largest is 10,000 (A New
# Home), so x 0.1 is rand(100,000), well within the push imm32.  Above 32,767 the game's own rand scales its 0..32,767
# draw to the range, so such a roll still comes about 1 in N times as often (no rarer than 1 in 32,768 a roll).
SICKNESS_MULTIPLIER_RANGE = MultiplierRange(10)
# "A man may carry the baby by chance" (the owner, 2026-11-16): in a man-woman couple's pregnancy of a new island event
# that allows it, how often the partner carries instead -- 0 to 100 percent, 10 unless moved.  Written in the
# installed patches' list ("# partner_carry_percent=N"), which Story / Cheat Upgrades reads (story_graph.inc
# cg_partner_carry_percent); nothing is stored in the game.
PARTNER_CARRY_DEFAULT = 10
PARTNER_CARRY_RANGE = range(0, 101)
# The island event replacement chance (the owner, 2026-12-05: "Raise the island event replacement chance to 50%, same
# rules all games" / "In owners defaulta only" -- a slider, 30% unless moved, 50% in Owner's Defaults): how often
# each natural island event is one of the patcher's new events instead, 0 to 100 percent in steps of 5.  Written in
# the installed patches' list ("# event_replace_percent=N"), which Story / Cheat Upgrades reads (story_collection.inc
# sc_replace_percent; 30 when the list has none); nothing is stored in the game.
EVENT_REPLACE_DEFAULT = 30
EVENT_REPLACE_OWNERS_DEFAULT = 50
EVENT_REPLACE_RANGE = range(0, 101, 5)
# Science Collectibles Only Count When Complete (The Tree of Life, New Believers; off by default): research's
# collectible bonus counts only a complete set; one guarded edit each, generated by
# scripts/build_science_collectibles_complete_features.py.
SCIENCE_COLLECTIBLES_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{n}_science_collectibles_complete_feature.json" for n in (4, 5))
# One-Time Collectibles Appear Again (The Secret City, The Tree of Life; the owner, 2026-11-17; off by default, on
# in Owner's Defaults): the owned-piece test answers never owned; one guarded edit each, generated by
# scripts/build_one_time_collectibles_features.py.
ONE_TIME_COLLECTIBLES_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{n}_one_time_collectibles_again_feature.json" for n in (3, 4))
# Classic VV Difficulty (The Tree of Life, New Believers; off by default, on in Owner's Defaults): no bytes of its
# own, it needs the harder-game patches, so ticking it ticks them; scripts/build_classic_vv_difficulty_features.py.
# Collectible Spawn Timing works like VV1-3 (The Tree of Life; off by default, in Classic VV Difficulty): the random
# spawn roll at The Secret City's 3 in 6,000; scripts/build_collectible_spawn_like_vv3_feature.py.
COLLECTIBLE_SPAWN_FEATURE_PATHS = (ROOT / "data" / "vv4_collectible_spawn_like_vv3_feature.json",
                                   # Harder Fishing Unlock in VV4 (The Tree of Life; off by default, in Classic VV
                                   # Difficulty): no cloth below Science 3 and no fixing the piers below
                                   # Construction 3; scripts/build_vv4_harder_fishing_unlock_feature.py.
                                   ROOT / "data" / "vv4_harder_fishing_unlock_feature.json")
# Yellow Fruit Trees are No Longer Unlimited (The Tree of Life; off by default, in Classic VV Difficulty): the Cooking
# Pit's fruit tree holds 1,000 fruit, refilled every 40 age units, kept in a per-save file; companion only, "VVFP VV4
# Fruit Supply.dll", started by VVFP Startup.dll from its second word; scripts/build_vv4_yellow_fruit_trees_limited_feature.py.
YELLOW_FRUIT_FEATURE_PATHS = (ROOT / "data" / "vv4_yellow_fruit_trees_limited_feature.json",
                              # Yellow Breadfruit Refills Partially Every Time (The Tree of Life; off by default and
                              # in Owner's Defaults): needs the row above; its one file, a flag in the patcher's
                              # folder, makes the same companion refill 111 every 30 age units instead of to full.
                              ROOT / "data" / "vv4_yellow_fruit_refills_partially_feature.json")
# Louder Wind Flutes (The Tree of Life; on by default): the three wind flute sounds N times louder (the slider, 2 to
# 100, 5 unless moved; a limiter keeps them under clipping) as the game loads them; companion only, "VVFP VV4 Louder
# Flutes.dll", started by VVFP Startup.dll from its second word; scripts/build_vv4_louder_wind_flutes_feature.py.
LOUDER_FLUTES_FEATURE_PATHS = (ROOT / "data" / "vv4_louder_wind_flutes_feature.json",)
# More Children Behaviors (all five games; on by default): one roll of the game's own rand(15) in
# each child's pastime pick for tag and for sandcastles; companion only, "VVFP Children Play.dll", started by
# VVFP Startup.dll from its second word; scripts/build_children_play_feature.py.
CHILDREN_PLAY_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{n}_children_play_feature.json" for n in range(1, 6))
# Change Sex and Gender Presentation (all five games; on in Owner's Defaults only): Change Appearance's "Change sex..."
# and "Gender presentation" (a villager drawn with the other sex's heads and bodies, keeping the recorded sex);
# companion only, "VVFP Gender Presentation.dll", started by VVFP Startup.dll from its second word;
# scripts/build_gender_presentation_feature.py.
GENDER_PRESENTATION_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{n}_gender_presentation_feature.json"
                                          for n in range(1, 6)) + (
    # The Golden Child May Be Born Female (50:50) (A New Home; the owner, 2026-11-16): an option of the row above (on
    # in Owner's Defaults only); its one file, a flag in the patcher's folder, makes the same companion keep the sex
    # the game's creator draws for a new Golden Child.
    ROOT / "data" / "vv1_golden_child_born_female_feature.json",)
# More Frequent Island Events (all five games; off by default, on in Owner's Defaults): the game's own island events
# N times as often (the slider, 0.1 to 10, 4 unless moved; the owner, 2026-11-25); companion only, "VVFP Island Frequency.dll", started by
# VVFP Startup.dll from its second word; scripts/build_island_frequency_features.py.
ISLAND_FREQUENCY_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{n}_more_frequent_island_events_feature.json" for n in range(1, 6))
# Village Solidarity (all five games; on in Owner's Defaults only; the owner, 2026-11-17): the village's 0-100 score,
# moved by the new events' tagged pages, changing only the odds of the patcher's own events; companion only, "VVFP
# Village Solidarity.dll", started by VVFP More Companions.dll (third word), its strength (0.1x-10x) written beside it
# (src/vv_village_scores.py); scripts/build_village_solidarity_feature.py.
VILLAGE_SOLIDARITY_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{n}_village_solidarity_feature.json"
                                         for n in range(1, 6))
# Cloth Sacks for Yellow Fruit (The Tree of Life; the owner, 2026-11-17; on by default since 2026-11-18): a
# villager dropped under the Clothing Hut's awning makes a sack from a cloth bolt and brings 30 yellow fruit to the
# food bin, like the cutting tool on the blackberries; companion only, "VVFP VV4 Cloth Sacks.dll", started by VVFP
# More Companions.dll (third word);
# scripts/build_vv4_cloth_sacks_features.py.
CLOTH_SACKS_FEATURE_PATHS = (ROOT / "data" / "vv4_cloth_sacks_for_yellow_fruit_feature.json",
                             # Up to 99 Cutting Tools/Soap/Cloth (The Tree of Life; the owner, 2026-11-17; off by
                             # default, on in Owner's Defaults): companion only, "VVFP VV4 Supply Cap.dll";
                             # scripts/build_vv4_supply_cap_feature.py.
                             ROOT / "data" / "vv4_up_to_99_supplies_feature.json")
# Custom Stuff: Your Own Names, Likes and Dislikes (all five games; the owner, 2026-11-19 and 2026-12-27): the
# player's own names, likes and dislikes added to the game's; companions only, "VVFP Custom Names.dll" and "VVFP
# Custom Likes.dll", started by "VVFP More Companions.dll" from the fourth word; the lists are copied in after the build (_apply_custom_stuff); scripts/build_custom_stuff_features.py.
CUSTOM_STUFF_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{n}_custom_stuff_feature.json" for n in range(1, 6))
# Island Events Scale With Population (like The Lost Children) and its alternative Island Events Scale With Stored
# Food and Tech Points (A New Home, The Tree of Life, New Believers; the owner, 2026-11-12): companion only, "VVFP
# Island Events Scale.dll", started by VVFP Startup.dll from its second word; the stored row also ships the flag
# file that switches the companion to the stored amounts; scripts/build_island_events_scale_features.py.
ISLAND_EVENTS_SCALE_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{n}_island_events_scale_with_{kind}_feature.json"
    for n in (1, 4, 5) for kind in ("population", "stored_amounts"))
# Scrolling Popups (all five games; the owner, 2026-11-12): companion only, "VVFP Scrolling Popups.dll" (and, in A
# New Home and The Lost Children, four borrowed scrollbar pictures to Images\), started by VVFP Startup.dll from its
# second word; scripts/build_scrolling_popups_features.py.
SCROLLING_POPUPS_FEATURE_PATHS = tuple(ROOT / "data" / f"vv{n}_scrolling_popups_feature.json" for n in (1, 2, 3, 4, 5))
# The Aspiring Adventurer (all five games; the owner, 2026-11-12): a new island event, companion only, "VVFP Aspiring
# Adventurer.dll", started by VVFP Startup.dll from its second word; scripts/build_more_island_events.py.
MORE_ISLAND_EVENTS_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{n}_more_island_events_feature.json" for n in range(1, 6))
# Isola Grand Event Collection (all five games; v1.35.97): the owner's collection of island events as data, run by
# Story / Cheat Upgrades (its prerequisite); listed right after More Island Events; off by default, on in Owner's
# Defaults; scripts/build_event_collection_features.py.
EVENT_COLLECTION_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{n}_isola_grand_event_collection_feature.json" for n in range(1, 6))
# The island events' content controls (all five games; the owner, 2026-11-15): Content Notes for Island Events,
# No Safeguards for Island Events (and Additional Events too) and the 28 content filters -- names in the installed patches' list only, which Story /
# Cheat Upgrades reads (src/vv_event_content.py); scripts/build_island_event_content_features.py.
ISLAND_EVENT_CONTENT_IDS = (("island_event_content_notes", "island_events_any_time")
                            + tuple(f"island_event_filter_f{n:02d}" for n in range(1, 29)))
ISLAND_EVENT_CONTENT_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{n}_{ident}_feature.json" for n in range(1, 6) for ident in ISLAND_EVENT_CONTENT_IDS)
# Heathens can be selected in Island Events/Heathen-Exclusive Events (New Believers; the owner, 2026-11-23: off by
# default, on in Owner's Defaults): a name in the installed patches' list only, which Story / Cheat Upgrades and More
# Island Events read (docs/event-collection/cie-v6-binary.md 45); scripts/build_island_event_content_features.py.
# Folded into "Heathen Tribe Expansion and Evolution" in v1.35.101 (FOLDED_FUN_PATCH_IDS): no row file of its own.
HEATHENS_IN_ISLAND_EVENTS_ID = "vv5_heathens_in_island_events"
HEATHENS_IN_ISLAND_EVENTS_FEATURE_PATHS = ()
CLASSIC_DIFFICULTY_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{n}_classic_vv_difficulty_feature.json" for n in (4, 5))
# Respecting the Legacy of Isola (New Believers; off by default, on in Owner's Defaults and Select All): no bytes of
# its own, it needs five New Believers patches, so ticking it ticks them;
# scripts/build_respecting_the_legacy_of_isola_feature.py.
LEGACY_OF_ISOLA_FEATURE_PATHS = (ROOT / "data" / "vv5_respecting_the_legacy_of_isola_feature.json",)
# Move the "Playing in the dirt" Spot: New Believers' two base coordinates
# of the stock routine, so children play on the grass rather than on the
# totem statue (the owner marked the spot).
PLAYING_IN_THE_DIRT_FEATURE_PATHS = (ROOT / "data" / "vv5_playing_in_the_dirt_feature.json",)
# Charitable Soul Epitaph (id vv5_devoted_soul_epitaph, its name before
# v1.35.60): New Believers' Roster of the Dead writer gives a buried Devotee
# the game's usual epitaph or a second one on the game's own coin flip;
# generated by scripts/build_vv5_devoted_soul_epitaph_feature.py.
DEVOTED_SOUL_EPITAPH_FEATURE_PATHS = (ROOT / "data" / "vv5_devoted_soul_epitaph_feature.json",)
# Children's Graves Say Apprentice (A New Home, The Lost Children, The Secret
# City, New Believers; default on), Faith Loss is Doubled/Gains Halved (New
# Believers, default off) and Puddle Play Moves to the Lake Shore (New
# Believers, default on): guarded exe edits only; generated by
# scripts/build_apprentice_faith_puddles_features.py.
APPRENTICE_GRAVES_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_apprentice_graves_feature.json" for game_number in (1, 2, 3, 5)
)
FAITH_LOSS_FEATURE_PATHS = (ROOT / "data" / "vv5_faith_loss_feature.json",)
# New Heathens Get a Heathen's Faith (New Believers, default on): a believer the Faith setter turns Heathen gets
# the Heathens' typical Faith, -55; same generator.
NEW_HEATHENS_FAITH_FEATURE_PATHS = (ROOT / "data" / "vv5_new_heathens_faith_feature.json",)
# Popup When Believers Become Heathens (New Believers, default on): "VVFP Faith Notice.dll" (started by VVFP
# Startup.dll from its second word) counts the believers the Faith drift turns Heathen and why, and VVFP Story
# Upgrades.dll shows one island-event popup for them; generated by scripts/build_faith_notice_feature.py.
HEATHEN_NOTICE_FEATURE_PATHS = (ROOT / "data" / "vv5_heathen_conversion_notice_feature.json",)
PUDDLES_BY_THE_LAKE_FEATURE_PATHS = (ROOT / "data" / "vv5_puddles_by_the_lake_feature.json",)
# Memorial Actions Can Also Occur at the Heathen Hovel (New Believers; off by default and in Select All, on in
# Owner's Defaults): once The Last Heathen is solved, "Reflecting" and the everyday "Honoring the dead" sometimes
# go to the hovel; guarded exe edits only; generated by scripts/build_vv5_hovel_memorial_actions.py.
HOVEL_MEMORIAL_ACTIONS_FEATURE_PATHS = (ROOT / "data" / "vv5_hovel_memorial_actions_feature.json",)
# Checked Skill Preferences are listed as Jobs on Graves (all five games;
# default off, on in Owner's Defaults): each burial writer's block recoded in
# place so a checked skill preference is the grave's job; generated by
# scripts/build_preferred_job_graves_features.py.
PREFERRED_JOB_GRAVES_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_preferred_job_graves_feature.json" for game_number in range(1, 6)
)
# Story / Cheat Upgrades (all five games, on by default): free Origins upgrades
# and Pick Island Event.  Companion only ("VVFP Story Upgrades.dll"), loaded
# by each game's Origins companion; generated by
# scripts/build_story_cheat_upgrades_features.py.
STORY_CHEAT_UPGRADES_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_story_cheat_upgrades_feature.json"
    for game_number in range(1, 6)
)
# "Story / Cheat Upgrades cost Tech Points" (all five games): no bytes of its
# own -- bit 30 of the startup loader's word (STARTUP_LOADER_STORY_CHARGES).
STORY_COSTS_TECH_POINTS_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_story_cheat_upgrades_cost_tech_points_feature.json"
    for game_number in range(1, 6)
)
# Revive Buried/Disappeared Villagers (all five games; the owner, 2026-11-22; off by default, on in Owner's Defaults):
# needs Story / Cheat Upgrades; its one file, a flag in the patcher's folder, makes "VVFP Story Upgrades.dll" offer the
# Tech menu's upgrade (native/vvfp_story_upgrades/story_revive.inc); generated by
# scripts/build_revive_from_graves_features.py.
REVIVE_FROM_GRAVES_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_revive_from_graves_feature.json" for game_number in range(1, 6)
)
# Villagers Have Last Names (all five games): new villagers get their
# family's name from each game's unused third name list.  Companion only
# ("VVFP Last Names.dll"), started by VVFP Startup.dll; generated by
# scripts/build_last_names_features.py.
LAST_NAMES_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_last_names_feature.json"
    for game_number in range(1, 6)
)
# Write Island Events Log (all five games): every change an island event makes
# to a villager, in the Island Events log.  Companion only ("VVFP Island
# Events.dll"), started by VVFP Startup.dll; generated by
# scripts/build_island_events_features.py.
ISLAND_EVENTS_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_island_events_feature.json"
    for game_number in range(1, 6)
)
# Keep the Game's Own Log (ldwLog.txt) (all five games, default-on): the game's
# own log writer, replaced at run time by "VVFP Game Log.dll" (started by VVFP
# Startup.dll) so the log is kept across runs, written at once and rolled at
# 4 MiB; generated by scripts/build_game_log_features.py.
GAME_LOG_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_game_log_feature.json"
    for game_number in range(1, 6)
)
# Cause of Death (all five games, default-on): each death's cause and age in
# the Deaths log, and in A New Home and The Lost Children the cause (and, in
# A New Home, an epitaph) on the grave popup.  Companion only ("VVFP Cause of
# Death.dll"), loaded by each game's Origins companion; generated by
# scripts/build_cause_of_death_features.py.
CAUSE_OF_DEATH_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_cause_of_death_feature.json"
    for game_number in range(1, 6)
)
# 256 Villagers (Experimental), The Secret City, The Tree of Life and New
# Believers, default-off: moves the villager table to a 256-slot copy at a
# fixed address in a section of its own, widens every slot bound, and extends
# the save.  Applied after every other patch; generated by
# scripts/build_vv3_population_256_feature.py,
# scripts/build_vv4_population_256_feature.py and
# scripts/build_vv5_population_256_feature.py.
VV3_POPULATION_256_ID = "vv3_population_256"
VV3_POPULATION_256_FEATURE_PATH = ROOT / "data" / "vv3_population_256_feature.json"
VV4_POPULATION_256_ID = "vv4_population_256"
VV4_POPULATION_256_FEATURE_PATH = ROOT / "data" / "vv4_population_256_feature.json"
VV5_POPULATION_256_ID = "vv5_population_256"
VV5_POPULATION_256_FEATURE_PATH = ROOT / "data" / "vv5_population_256_feature.json"
POPULATION_256_FEATURE_PATHS = (
    VV3_POPULATION_256_FEATURE_PATH,
    VV4_POPULATION_256_FEATURE_PATH,
    VV5_POPULATION_256_FEATURE_PATH,
)
POPULATION_256_FEATURE_IDS = frozenset(
    {VV3_POPULATION_256_ID, VV4_POPULATION_256_ID, VV5_POPULATION_256_ID}
)
# Opt-in patches that build a different executable layout (and save format)
# from the ordinary build.  Catalog-wide tests of the ordinary build leave
# them out; each is composed with the whole catalog in its own tests.
EXPERIMENTAL_FUN_PATCH_IDS = POPULATION_256_FEATURE_IDS
# The alternative of each pair of patches that can never be built together
# (each names the other in "conflicts"): the window's default and Select All
# leave it off, and a catalog-wide selection ("everything") is everything but
# these.  The Secret City's fruit trees: Fruit Trees Take Turns Refilling is the
# alternative to All Fruit Trees Refill at the Same Time.  Use Unicode Font (overrides in-game fonts) is the
# alternative to Render Unicode with In-Game Fonts in all five games (the owner, 2026-11-01: off by default
# and in Owner's Defaults, which keep the in-game fonts).  New Believers' Move the "Playing in the dirt" Spot is the
# alternative to Puddle Play Moves to the Lake Shore, which moves the same walk to the lake shore (the owner,
# 2026-11-08: the spot patch is off by default, in Owner's Defaults and in Select All).  Island Events Scale With
# Stored Food and Tech Points is the alternative to Island Events Scale With Population (like The Lost Children) in
# A New Home, The Tree of Life and New Believers (the owner, 2026-11-12: off by default and in Owner's Defaults).
# (New Believers' All Heathens Leave Skeletons was the alternative to Former Villagers Among the Heathens Leave
# Skeletons until v1.35.101 folded it into Heathen Tribe Expansion and Evolution, which excludes nothing.)
ALTERNATIVE_FUN_PATCH_IDS = frozenset({"vv3_fruit_trees_take_turns", "vv5_playing_in_the_dirt_spot"}
                                      | {f"vv{game}_unicode_font" for game in range(1, 6)}
                                      | {f"vv{game}_island_events_scale_with_stored_amounts" for game in (1, 4, 5)})
VV2_PLAYTEST_DISABLED_FEATURE_ID = "vv2_enable_origins_exclusive_features"
VV2_PLAYTEST_DISABLED_FEATURE_PATH = ROOT / "data" / "vv2_origins_feature.json"
VV3_RUNNING_CANDIDATE_PATHS = {
    "base": ROOT / "data" / "candidates" / "vv3_origins_running_base_candidate.json",
    "running": ROOT / "data" / "candidates" / "vv3_all_villagers_like_running_candidate.json",
    "map": ROOT / "data" / "candidates" / "vv3_running_candidate_map.json",
}
VV3_RUNNING_CERTIFIED_SHA256 = {
    "base": "CE209D60406E0100D306807E5D1FC554E43C7F59240FAD920862962E54548028",
    "running": "D6AC66D196D4765AB7DC6D719B3180082C15BBF2F267EBF36D614A14B45556A5",
    "map": "778C1838BC119DFEC7C704EA1DC7428F6517605E68EE15466EB24BD537FFB0E3",
}
VV3_FULL_MASTERY_CANDIDATE_PATHS = {
    "base": ROOT / "data" / "candidates" / "vv3_origins_full_mastery_base_candidate.json",
    "feature": ROOT / "data" / "candidates" / "vv3_full_mastery_all_candidate.json",
    "map": ROOT / "data" / "candidates" / "vv3_full_mastery_all_candidate_map.json",
    "dll": ROOT / "data" / "candidates" / "VVFP VV3 Safe Upgrade Foundation.dll",
}
VV3_FULL_MASTERY_CERTIFIED_SHA256 = {
    "base": "71AEE1460B9B39974D42465EE17A81F04B74916623F636ADC83D5F5DE8B5DE3D",
    "feature": "D0FA9145AFECF0EE14A50D04F113E154C497DAC88C7A8AA0660A0FD338DBDF28",
    "map": "1CAADD292CE24941EE2EA39B44E758C4BF764A1E2E761C2259C37DD8A1EF0AC8",
    "dll": "A99584788F1726AF2DFDAE83BC9F42DE82DBD2DBA6E1ECD56222D2BDACB47681",
    "entry": "9685954F75E1DD26103507213FBEADBD9DED2705E62CB37D14080F6EBEC6EB23",
    "slot": "B1499EB3B10B7E4728746711E9F63B88211E4B80CA378742ADC5DC06782DAADA",
    "page": "2DAE85AE4077C23C2C7C39F64B5BA944740F765AC8E24FBB097B0BF28A720DF6",
}
# The current public VV3 route is the complete Origins-style upgrades menu.
# Standalone Full Mastery artifacts remain in the repository only as
# historical evidence and are never admitted to the active catalog.
VV3_FULL_MASTERY_ENABLED = False
VV3_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID = "vv3_individual_full_mastery_candidate"
VV3_INDIVIDUAL_FULL_MASTERY_CANDIDATE_PATHS = {
    "manifest": ROOT / "data" / "candidates" / "vv3_individual_full_mastery_candidate.json",
    "map": ROOT / "data" / "candidates" / "vv3_individual_full_mastery_candidate_map.json",
}
VV3_INDIVIDUAL_FULL_MASTERY_MANIFEST_SHA256 = "7776B96591750C8171A61F01C533D8C584A0E0436EF39B2293CA8C06D7155ABA"
VV3_INDIVIDUAL_FULL_MASTERY_MAP_SHA256 = "610D8050C539575DCCC2BC71AB2C4C5E33DAE8FAFEFA5F312E2AAE79A4FED484"
VV3_INDIVIDUAL_FULL_MASTERY_PAGE_SHA256 = "9E18B5501456663F7328B23FDFA3E81CE2DA21BE04F1EFD8FCEFAB88EA5C5EBA"
VV3_INDIVIDUAL_FULL_MASTERY_PARENT_SHA256 = {
    "collection_progression": "22456EEE7525066A1125EE7FA92E4EFC71CAACD81056D290EC357226889031A3",
    "immediate_fixed": "1FC6CEFF644928B6EFB4802E8E26D2FE2098AAEA2233D2F00AB59E9113BB9225",
}
VV3_INDIVIDUAL_FULL_MASTERY_OUTPUT_SHA256 = {
    "collection_progression": "41557E64785F68A4D209C863FF6C973D4266F48726F8886A99604052474B8CB1",
    "immediate_fixed": "D824FF8AA33A56C14451B9C27FD7475994DB52CED3B7D0EF77E4A74042DAB8CC",
}
VV3_STOCK_ONLY_UPGRADE_IDS = frozenset(
    {
        "vv3_enable_origins_exclusive_features",
        "vv3_enable_origins_exclusive_features_full_mastery_candidate",
        "vv3_full_mastery_all_stage_a_candidate",
        VV3_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID,
    }
)
VV3_INDIVIDUAL_RUNNING_CANDIDATE_ID = "vv3_individual_grant_running_candidate"
VV3_INDIVIDUAL_RUNNING_CANDIDATE_PATHS = {
    "manifest": ROOT / "data" / "candidates" / "vv3_individual_grant_running_candidate.json",
    "map": ROOT / "data" / "candidates" / "vv3_individual_grant_running_candidate_map.json",
}
VV3_INDIVIDUAL_RUNNING_MANIFEST_SHA256 = "A3C526AEEFD719B15F6C6CF1422EEF43D342F7B85D55F0C232675B3BE88483E4"
VV3_INDIVIDUAL_RUNNING_MAP_SHA256 = "00C7B9C1DB59E6B36C945551CC40A347C4D302917A6677EE1EDE14F26142F362"
VV3_INDIVIDUAL_RUNNING_SOURCE_COMMIT = "9574f488eefb97bd6320259f301beb87266072f8"
VV3_INDIVIDUAL_RUNNING_IMPLEMENTATION_COMMIT = "a35bee6ed91fb3f105424dca5e3283ce85e01894"
VV3_INDIVIDUAL_RUNNING_ACCEPTANCE_STATUS = (
    "WITHDRAWN; historical Likes-only helper cannot inspect or clear Running Dislikes; revised candidate pending native recertification"
)
VV3_INDIVIDUAL_RUNNING_RENDERED_SHA256 = {
    "collection_progression": "3644A56FE17F843DB67662E4309C3C2B41AE7ADD5FDD60EF2B6789DE2BA15FDC",
    "immediate_fixed": "059230146E8CC36E06E5473AE187D081E337DB90638B227FBA799B9C82B58C1C",
}
VV3_INDIVIDUAL_RUNNING_PINS = {
    "stock": "8BC5DB382D02BC5C21AD5F607580D60FF44A6519CC7EB133F03113BAACAE6503",
    "collection_pre_running": "6B6FCF33C21B5ED9323F8BBE4C677EF12BA4653E775178DCDF8E77049B2F57A8",
    "immediate_pre_running": "92C5EF70512F57CBD990301E6918DE1BE002823C31CFB4C638D4E0F141BE7514",
    "full_mastery_page": "2DAE85AE4077C23C2C7C39F64B5BA944740F765AC8E24FBB097B0BF28A720DF6",
    "origins_payload": "77BF4DB93204AF1212A6335AF624642068A8B8560F1D78D59E2E07FBF4751F69",
    "hook": "DB0F47AADB04629EB6FD5966547F11CF32A7DC445E8D8641621925B76C816DA1",
    "owned_before": "7B4FC1A8DBE6B6121F16ADA516E2AC27E02964716BACEA5FB7D07CF30595948E",
    "owned_after": "76339C8FFBE0FF92F3F1EB2CC27A4E0600E33DCC936716DA94BBB0BD5D1AB050",
    "helper": "B03DCCF47903326E95A192A8458FD504E80B5D592784072D47525C217202B544",
    "strings": "52CB94EFF2FAC50C91B0C4CDF8D3CC973348F5ECE6BC3BAA0B74307FC1ACDC50",
}
VV3_INDIVIDUAL_RUNNING_HELPER_LENGTH = 0x271
VV3_INDIVIDUAL_RUNNING_STRINGS_LENGTH = 0x2E7
VV3_INDIVIDUAL_RUNNING_OWNED_LENGTH = 0x700
VV3_INDIVIDUAL_RUNNING_STACK_FRAME = {
    "saved_message_box": "-0x10",
    "selected_index": "-0x14",
    "record": "-0x18",
    "first_empty_like": "-0x1C",
    "snapshot": ["-0x20", "-0x24", "-0x28"],
    "local_allocation": "0x1C",
}
VV3_INDIVIDUAL_RUNNING_BLOB_LAYOUT = {
    "helper_offset": "0x0",
    "helper_length": "0x271",
    "strings_offset": "0x400",
    "strings_length": "0x2E7",
    "tail_offset": "0x6E7",
    "tail_length": "0x19",
}
VV3_INDIVIDUAL_RUNNING_FEATURE_OWNED_RANGES = [
    {
        "raw_offset": "0xA38C3",
        "length": 5,
        "purpose": "candidate command-2 detour",
    },
    {
        "raw_offset": "0xCB900",
        "length": 1792,
        "purpose": "candidate-owned .vv3fm helper/string region",
    },
]
VV3_INDIVIDUAL_RUNNING_CHECKSUM_PINS = {
    "collection_progression": {
        "pre": "E9AC0D00",
        "candidate": "93790D00",
    },
    "immediate_fixed": {
        "pre": "E8EE0C00",
        "candidate": "91BB0D00",
    },
}
VV3_INDIVIDUAL_RUNNING_MUTATION_ACCOUNTING_RULE = (
    "The two candidate-owned feature ranges plus raw 0x160..0x163 PE checksum "
    "are the three physical accounting ranges; every other byte is identical "
    "to the certified pre-Running image."
)
VV3_INDIVIDUAL_RUNNING_RESULT_MESSAGES = {
    "no_charge_suffix": "No tech points have been deducted.",
    "distinct": [
        "already_running",
        "no_empty_like",
        "invalid_selection",
        "selection_changed",
        "likes_changed",
        "insufficient_funds",
        "canceled",
        "write_verification_failure",
    ],
    "aliases": {"inactive_or_dead": "invalid_selection"},
    "invalid_selection_text": (
        "No valid living villager is selected.\r\n"
        "No tech points have been deducted."
    ),
    "success": "Running was granted.",
}
VV3_INDIVIDUAL_RUNNING_TRANSACTION_CONTRACT = {
    "command": 2,
    "price": 40_000,
    "action": "Buy",
    "repeatable": True,
    "ownership": None,
    "remove": False,
    "record_bound": 150,
    "stack_frame": VV3_INDIVIDUAL_RUNNING_STACK_FRAME,
    "canonical_blob_layout": VV3_INDIVIDUAL_RUNNING_BLOB_LAYOUT,
    "selection": {
        "manager_getter": "sub_428B60",
        "selected_index_offset": "0x12FC0",
        "validator": "sub_45EE60 with ECX=0x59E110",
        "resolver": "sub_45C840 with ECX=0x59E110",
        "same_index_required_after_confirmation": True,
    },
    "eligibility": ["signed index 0..149", "signed health +0xE78 > 0"],
    "likes": {
        "offsets": ["0xFB4", "0xFB8", "0xFBC"],
        "running": 38,
        "empty": -1,
    },
    "dislikes": {"read": False, "write": False, "storage_never_touched": True},
    "passes": [
        "complete initial three-DWORD Like snapshot/scan",
        "funds >= 40000",
        "OK/Cancel",
        "fresh singleton/index/record",
        "complete second scan and exact snapshot comparison",
        "fresh funds check",
        "verified single first-empty write of 38",
        "one native deduction",
    ],
    "deduction": {
        "receiver": "ECX=0x582644",
        "delta": -40_000,
        "writer": "sub_427130",
        "calls": 1,
    },
    "process_fault_limit": (
        "a process fault remains possible after verified slot write and before "
        "native deduction; no rollback atomicity is claimed"
    ),
}

VV3_FULL_HEAL_CANDIDATE_ID = "vv3_full_heal_cure_all_candidate"
VV3_FULL_HEAL_CANDIDATE_PATHS = {
    "manifest": ROOT / "data" / "candidates" / "vv3_full_heal_cure_all_candidate.json",
    "map": ROOT / "data" / "candidates" / "vv3_full_heal_cure_all_candidate_map.json",
}
VV3_FULL_HEAL_MANIFEST_SHA256 = "3600D697F595B57212B6316C55907C5261D103A0E6A4AD47578B524B5CECB1D0"
VV3_FULL_HEAL_MAP_SHA256 = "BF39F257BB52A9C0EB55D60D8BB03055C5141271123D68264CD44001E85717BB"
VV3_FULL_HEAL_STOCK_SHA256 = "8BC5DB382D02BC5C21AD5F607580D60FF44A6519CC7EB133F03113BAACAE6503"
VV3_FULL_HEAL_BASE_DLL_PATH = ROOT / "data" / "candidates" / "VVFP VV3 Full Mastery Candidate.dll"
VV3_FULL_HEAL_DLL_PATH = ROOT / "data" / "candidates" / "VVFP VV3 Full Heal Candidate.dll"
VV3_FULL_HEAL_BASE_DLL_SHA256 = "35FB96199E745C7D8054FF6A12851B9E09225E3E41D0CE04012604E74968C0D5"
VV3_FULL_HEAL_DLL_SHA256 = "9F866CB6F92C745CD2AA7009AEC4EB70FA5521EFF0C8F7BABE2058BB4D2F8533"
VV3_FULL_HEAL_DLL_SIZE = 298496
VV3_FULL_HEAL_PRE_CURE_RENDERED_SHA256 = {
    "collection_progression": "3644A56FE17F843DB67662E4309C3C2B41AE7ADD5FDD60EF2B6789DE2BA15FDC",
    "immediate_fixed": "059230146E8CC36E06E5473AE187D081E337DB90638B227FBA799B9C82B58C1C",
}
VV3_FULL_HEAL_HOOK_BEFORE = bytes.fromhex("8B049D543F4A00")
VV3_FULL_HEAL_HOOK_AFTER = bytes.fromhex("E90CCA23009090")
VV3_FULL_HEAL_CAVE_OFFSET = "0xCC000"
VV3_FULL_HEAL_CAVE_OFFSET_INT = 0xCC000
VV3_FULL_HEAL_CAVE_LENGTH = 0x1000
VV3_FULL_HEAL_LEGACY_START = 0x7B664
VV3_FULL_HEAL_LEGACY_END_OFFSET = 0x7B721
VV3_FULL_HEAL_LEGACY_END = "0x7B721"
VV3_FULL_HEAL_CAVE_SHA256 = "E0C7B25F6EEA07D3C0986FA7F7FC919AC63D09DE2518C2B768C856F390DEE738"
VV3_FULL_HEAL_HELPER_SHA256 = "D17F982937FE07B4E4D7EFAC06466ACD05BE0E286673DFA4E19CA8178CC8BDC5"
VV3_FULL_HEAL_HELPER_LENGTH = 0x42B
VV3_FULL_HEAL_STRINGS_OFFSET = 0x800
VV3_FULL_HEAL_STRINGS_LENGTH = 0x4E7
VV3_FULL_HEAL_TAIL_ZERO_LENGTH = 0x319
VV3_FULL_HEAL_COMPOSED_PARENT_HELPER_SHA256 = "CFF1AAA9111728F003621FF662F100940C2F978943F5E69CC64180EA5DE63F7D"
VV3_FULL_HEAL_STOCK_CURE_CAVE_PREIMAGE_SHA256 = "7B4FC1A8DBE6B6121F16ADA516E2AC27E02964716BACEA5FB7D07CF30595948E"
VV3_FULL_HEAL_LEGACY_PRESERVED_RANGE_SHA256 = VV3_FULL_HEAL_COMPOSED_PARENT_HELPER_SHA256
VV3_FULL_HEAL_STOCK_ZERO_PREIMAGE_LEGACY_RANGE_SHA256 = "06EA118EDADD836A02B202C05BC7E47356B57E28C01EDF1DAD6CC4CF90C662E2"
VV3_FULL_HEAL_PROVENANCE = {
    "design_source_commit": "64c1266503c49ba1456f6294683a1f6773eba5d6",
    "implementation_parent_commit": "38510cc21b7cd322a52fbabc936794dfc8601ccc",
    "implementation_commit": "49595a75b65cd0561811593ba19825239ec97dde",
    "metadata_commit": None,
    "audit_source_test_commit": "e2f1a466b61392d161a0df2fbf8da94fc05ee4ca",
    "metadata_status": "enabled/catalog-visible for certified stock modes; D209/C213 independent static GO; runtime/player validation pending",
}
VV3_FULL_HEAL_STATIC_ACCEPTANCE = {
    "commit": None,
    "status": "D209 and C213 independent static GO; runtime/player validation pending",
    "reports": ["D209", "C213"],
    "audit_commit": None,
    "acceptance_commit": None,
}
VV3_FULL_HEAL_IMPLEMENTATION_STATUS = "enabled/catalog-visible for certified stock modes; D209/C213 independent static GO; runtime/player validation pending"
VV3_FULL_HEAL_HELPER_INSTRUCTION_COUNT = 269
VV3_FULL_HEAL_HELPER_EPILOGUE_OFFSET = "0x41F"
VV3_FULL_HEAL_INTERNAL_TARGET_OFFSETS = [
    "0xC2", "0xF8", "0x107", "0x12B", "0x1A0", "0x1E4", "0x1EE",
    "0x222", "0x264", "0x297", "0x2D8", "0x319", "0x328", "0x335",
    "0x3AD", "0x3B9", "0x3C0", "0x3C7", "0x3CE", "0x3D5", "0x3DC",
    "0x3E3", "0x3EA", "0x415", "0x41F",
]
VV3_FULL_HEAL_TRANSACTION = {
    "command": 5,
    "price": 30000,
    "action": "Buy",
    "repeatable": True,
    "ownership": None,
    "remove": False,
}
VV3_FULL_HEAL_MESSAGES = {
    "label": "Full Heal / Cure All",
    "no_charge_suffix": "No tech points have been deducted.",
    "confirm_format": "Full Heal / Cure All will clear sickness from %u eligible villagers and restore %u partial-health villagers for 30,000 tech points?\r\nPress OK to confirm, or Cancel.",
    "success_format": "Full Heal / Cure All completed: %u sickness clears and %u full-health restores were verified.",
    "failure_format": "Full Heal / Cure All failed after %u sickness clears and %u full-health restores were verified.\r\nNo tech points have been deducted.\r\nIf native writes begin and a later write or postverification fails, earlier verified health, sickness, or People Cured effects may remain. No tech points are deducted on that failure, but complete rollback of native side effects is not claimed.",
    "confirm_price": "30,000",
}
VV3_FULL_HEAL_PARTIAL_FAILURE_DISCLOSURE = (
    "If native writes begin and a later write or postverification fails, earlier "
    "verified health, sickness, or People Cured effects may remain. No tech points "
    "are deducted on that failure, but complete rollback of native side effects is "
    "not claimed."
)
VV3_FULL_HEAL_HEALTH_SETTER = {
    "function": "0x462670",
    "ecx": "full_record+0xE6C",
    "push_reason": -1,
    "push_desired": 100,
    "forbidden": "full_record+0xA0",
}
VV3_FULL_HEAL_RESULT_HELPER = {"va": "0x4A3400", "ret": 8, "caller_stack_cleanup": False}
VV3_FULL_HEAL_FORBIDDEN_ROUTES = {
    "legacy_cure_entry": "0x47B664",
    "legacy_text_helper": "0x40D8A0",
    "e94_status_filter": False,
}
VV3_FULL_HEAL_ELIGIBILITY = {
    "proved_predicate": "D182: signed health +0xE78 > 0 after active +0xF10 != 0",
    "active_offset": "0xF10",
    "active_width": "byte",
    "health_offset": "0xE78",
    "non_skeleton": "D182 current active/living predicate; no +0xE94/status filter",
    "record_count": 150,
    "stride": "0x1F8C",
}
VV3_FULL_HEAL_SICKNESS = {
    "offset": "0xE89",
    "clear_value": 0,
    "people_cured_offset": "0x4FC",
    "increment_per_verified_sick_record": True,
    "health_only_does_not_increment": True,
    "manager_acquired_before_clear": True,
    "loop_counter_preserved_across_manager_getter": True,
    "mutation_loop_counter_local": "[ebp-0x30]",
    "mutation_loop_counter_bound": 150,
    "manager_null_means_no_sickness_write": True,
    "predicted_count_a": "sickness != 0",
    "predicted_count_b": "health >= 1 && health <= 99",
    "verified_count_a": "verified sickness clears",
    "verified_count_b": "verified health restores",
    "overlap_counted_in_both": True,
    "health_write_snapshot_range": "1..99 only",
    "health_ge_100_preserved": True,
    "actual_counts_must_equal_predicted_before_deduction": True,
    "reason_routes": ["dependency", "initial_insufficient", "cancel", "recheck", "postwrite_partial"],
}
VV3_FULL_HEAL_RECORD_ZERO_RESOLVER = {
    "function": "0x45C840",
    "manager_ecx": "0x59E110",
    "index": 0,
    "initial_and_after_confirmation": True,
    "constant_pool_substitute": False,
}
VV3_FULL_HEAL_MESSAGEBOX_RESOLUTION = {
    "load_library_iat": "0x47C124",
    "get_proc_address_iat": "0x47C128",
    "module": "USER32.dll",
    "procedure": "MessageBoxA",
    "formatter_procedure": "wsprintfA",
    "formatter_resolution": "direct imported USER32!wsprintfA at IAT 0x47C3A0",
    "formatter_saved_local": "[ebp-0x14]",
    "format_buffer": "[ebp-0x6E0..ebp-0x4E1]",
    "format_buffer_size": 512,
    "saved_local": "[ebp-0x10]",
    "stdcall_stack_cleanup": "callee",
}
VV3_FULL_HEAL_MUTATION_ACCOUNTING = {
    "physical_ranges": [
        {"offset": "0xA35EF", "length": 7, "purpose": "command-5 hook"},
        {"offset": "0x10E", "length": 2, "purpose": "PE section-count update"},
        {"offset": "0x158", "length": 4, "purpose": "PE SizeOfImage update"},
        {"offset": "0x2F0", "length": 40, "purpose": "candidate-owned .vv3hc section header"},
        {"offset": "0xCC000", "length": 0x1000, "purpose": "candidate-owned .vv3hc RX page"},
        {"offset": "0x160", "length": 4, "purpose": "PE checksum recomputation"},
    ],
    "feature_owned_ranges": ["0xA35EF..0xA35F5", "0x2F0..0x317", "0xCC000..0xCCFFF"],
    "physical_range_count": 6,
    "feature_owned_range_count": 3,
    "every_other_byte_identical": True,
    "rendered_sha256": {
        "collection_progression": "15D58F10FEC11D1E3BE0066A9E7109B08EF3AAD2E8E20E0056E41597277ABEEB",
        "immediate_fixed": "3142012C853615F513E009E4D22AA544C14D72F6ADC960E51E676A8636A571C4",
    },
    "uninstall_sha256": {
        "collection_progression": "3644A56FE17F843DB67662E4309C3C2B41AE7ADD5FDD60EF2B6789DE2BA15FDC",
        "immediate_fixed": "059230146E8CC36E06E5473AE187D081E337DB90638B227FBA799B9C82B58C1C",
    },
    "checksum_offset": "0x160",
    "checksum_transitions": {
        "collection_progression": {"before": "93790D00", "after": "BB270D00"},
        "immediate_fixed": {"before": "91BB0D00", "after": "B9690D00"},
    },
    "section_header": {"name": ".vv3hc", "raw_offset": "0x2F0", "raw_start": "0xCC000", "rva": "0x2E0000", "va": "0x6E0000", "size": "0x1000", "section_count_before": 6, "section_count_after": 7, "size_of_image_before": "0x2E0000", "size_of_image_after": "0x2E1000"},
}
VV3_FULL_HEAL_RENDERED_SHA256 = {
    "collection_progression": "15D58F10FEC11D1E3BE0066A9E7109B08EF3AAD2E8E20E0056E41597277ABEEB",
    "immediate_fixed": "3142012C853615F513E009E4D22AA544C14D72F6ADC960E51E676A8636A571C4",
}
VV3_FULL_HEAL_CHECKSUM_TRANSITIONS = {
    "collection_progression": {"before": "93790D00", "after": "BB270D00"},
    "immediate_fixed": {"before": "91BB0D00", "after": "B9690D00"},
}
VV3_FULL_HEAL_PRE_CANDIDATE_CHECKSUM = {
    "collection_progression": "93790D00",
    "immediate_fixed": "91BB0D00",
}
VV3_FULL_HEAL_NON5_SHIM = bytes.fromhex("8B049D543F4A00E93D32DCFF")


def _strict_manifest_value_equal(actual: Any, expected: Any) -> bool:
    """Compare JSON values without Python's bool/int coercion or key drift."""

    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        if list(actual.keys()) != list(expected.keys()):
            return False
        return all(
            _strict_manifest_value_equal(actual[key], expected[key])
            for key in expected
        )
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _strict_manifest_value_equal(left, right)
            for left, right in zip(actual, expected, strict=True)
        )
    return actual == expected


# The certified VV2 Full Mastery parent (data/candidates/vv2_full_mastery_all_candidate.json and its map
# data/candidates/vv2_full_mastery_all_candidate_map.json): the selected-villager record's parent chain must name these
# digests (_certified_vv2_individual_full_mastery_record).
VV2_FULL_MASTERY_MANIFEST_SHA256 = "92A782FD2CC30B5ABD24D303F88DF93A1B9EB3BD00AEDF92F4B8527E9A5A8751"
VV2_FULL_MASTERY_MAP_SHA256 = "6962AE172D0FD39974EB9E2BE1873EE9C4D701F1DD74A2CC5AF161FE8708817C"
VV2_FULL_MASTERY_CERTIFIED_SHA256 = {
    "source": "46C1503C209255C9CDEFA941DB2F449C8CF8E2CDD5C7D13CD975326E377ED677",
    "section": "D84DA1DF60C9AC160312C5AC0943663CA16DA909935A96FA3E1B9D723462B9A1",
    "entry": "505DCF6A0891E640FA73B41A0CBC6868B35FF1C9D5F2A598A6C067004F78A58F",
    "walker": "E67F5F34AEB66A953B5B2A77FD6A5EA00B907D26B61A25A0C132F62C713C98DD",
    "telemetry": "8036B4818E39533B3F5BEBF1EC38A94A71B05EE8BE72FB1EFA0B9AD72789B907",
    "confirmation": "8868C87F2B66AD9D69F1DC7A08A469E5C5C478727955A5E1E4F6DA4EEB306B2C",
    "menu_resolver": "38B1AECEABF47C01B945AB438954C2489C83DDC3E5C573E81321F94C2E360B4F",
    "result_preflight": "C994315AD623EE3E3001193735C435FBC9A721EDB5A0A521E6069421C63D60E5",
    "result_resolver": "B7002D2C62F475914719A8A99B65BEC7580B7026E7FB3A991046CBCC77FB8D0B",
    "dll": "B4D79A1DD6C077143A03AD95A3957D2392C6E1A008964881D5B3A644FE8AEAF1",
}
VV2_FULL_MASTERY_STATIC_ACCEPTANCE = {
    "status": "GO",
    "evidence_commit": "13f4341201fa7757d23f77c5c17602bbe7bbf21d",
    "implementation_commit": "895340333d55273e599f2dce5ab0db42cbc6d0ab",
    "runtime_player_status": "pending",
    "allowed_modes": ["collection_progression", "immediate_fixed"],
    "rejected_modes": [
        "experimental_expanded_256",
        "experimental_expanded_256_progression",
    ],
    "source_sha256": VV2_FULL_MASTERY_CERTIFIED_SHA256["source"],
    "section_sha256": VV2_FULL_MASTERY_CERTIFIED_SHA256["section"],
    "entry_sha256": VV2_FULL_MASTERY_CERTIFIED_SHA256["entry"],
    "walker_sha256": VV2_FULL_MASTERY_CERTIFIED_SHA256["walker"],
    "telemetry_sha256": VV2_FULL_MASTERY_CERTIFIED_SHA256["telemetry"],
    "confirmation_sha256": VV2_FULL_MASTERY_CERTIFIED_SHA256["confirmation"],
    "menu_resolver_sha256": VV2_FULL_MASTERY_CERTIFIED_SHA256["menu_resolver"],
    "result_preflight_sha256": VV2_FULL_MASTERY_CERTIFIED_SHA256["result_preflight"],
    "result_resolver_sha256": VV2_FULL_MASTERY_CERTIFIED_SHA256["result_resolver"],
    "dll_sha256": VV2_FULL_MASTERY_CERTIFIED_SHA256["dll"],
    "dll_size": 109056,
    "stock_size": 724992,
    "collection_composition_sha256": "C7C0BEC312B6537B5F1DD692D2C90ED0D0963D6CE3A7F5271AF4A6C680B8ACBC",
    "immediate_composition_sha256": "6AEE09C69C3E7C1AD12284EA5B5A188AF05DA3D87AD6149545CEE65D896E6774",
    "rendered_candidates": {
        "collection_progression": {
            "candidate_sha256": "08F12344A5DE16832E5EFA22270300A1066EB94970359F432CEC723723055194",
            "baseline_sha256": "E87B41564B057598BBCB369BEDC9BB93016CC32F0D223AEE7C877FC6EBC5ADBA",
            "uninstall_target_sha256": "E87B41564B057598BBCB369BEDC9BB93016CC32F0D223AEE7C877FC6EBC5ADBA",
            "size": 733184,
        },
        "immediate_fixed": {
            "candidate_sha256": "21B927806BDB06942F8426BC68E89AB1B10E2E60CEEFC39FEEFDCC125886BE7C",
            "baseline_sha256": "9139A22A85D652878783EAEBCDD6275447B8C8AFA2B344862C25EF6DEBE36560",
            "uninstall_target_sha256": "9139A22A85D652878783EAEBCDD6275447B8C8AFA2B344862C25EF6DEBE36560",
            "size": 733184,
        },
    },
}
VV2_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID = "vv2_individual_full_mastery_candidate"
VV2_INDIVIDUAL_FULL_MASTERY_CANDIDATE_PATHS = {
    "manifest": ROOT / "data" / "candidates" / "vv2_individual_full_mastery_candidate.json",
    "map": ROOT / "data" / "candidates" / "vv2_individual_full_mastery_candidate_map.json",
}
VV2_INDIVIDUAL_FULL_MASTERY_MANIFEST_SHA256 = "69F0F87B9411A8E7C58BCCB381686E47689302E898ED7E621834DDFAE8F4C6D1"
VV2_INDIVIDUAL_FULL_MASTERY_MAP_SHA256 = "658169866A60E995201C1410DC959945D2BB36D26A05FB046C34B587078A24CF"
VV2_INDIVIDUAL_FULL_MASTERY_EMITTED_SHA256 = {
    "detail_handler": "00C4EC217FB9A0483C797DBF9FEABAF210A3031DFE07610FBBA0ABBBC6E1EF37",
    "detail_constructor": "288A62BF9829CC5A013F31A2DE169629F9BD802BD61E17C4C8C2CE8A5CFA87F9",
    "helper": "D5403EC7BC9D1659C0A64E90E942B7183E5D2F72285B173F4DFFDA1ADB4A6E28",
    "strings": "6BCA29ACED630E8E82AB7E6D16A4C1D627FA91062390BC73C6C941474549946E",
}
VV2_INDIVIDUAL_FULL_MASTERY_CURRENT_PARENT_SHA256 = {
    "collection_progression": "1EF8F9A9D8C6336706943D37649D897C227408715940EE19CDBB8C6F4AFD63C3",
    "immediate_fixed": "A2F8F9B4DD2454A583096EE653E731235B17B608905E7808CFA15EF027B97042",
}
VV2_INDIVIDUAL_FULL_MASTERY_CURRENT_BASELINE_SHA256 = {
    "collection_progression": "B6A37FF5ECC60358988F222EB952E6710A1B351F175F178DECE74799428CB5E6",
    "immediate_fixed": "71BE2C0563159144C8D410AD11D14FC8F23FD767CB799C7C1763BEE534A8B0E3",
}
VV2_INDIVIDUAL_FULL_MASTERY_OUTPUT_SHA256 = {
    "collection_progression": "D8BEBC6BE0A31863FE88C4394DBB756B713B09B82695F41A928CAE381F63BA18",
    "immediate_fixed": "C6CD6F3E1F068708D9ACFB4FC51B94B5AE2F6C448C1183B34E70B5B97D4B8BE7",
}
VV4_FULL_MASTERY_CANDIDATE_PATHS = {
    "base": ROOT / "data" / "candidates" / "vv4_origins_full_mastery_base_candidate.json",
    "feature": ROOT / "data" / "candidates" / "vv4_full_mastery_all_candidate.json",
    "map": ROOT / "data" / "candidates" / "vv4_full_mastery_all_candidate_map.json",
    "dll": ROOT / "data" / "candidates" / "VVFP VV4 Full Mastery Candidate.dll",
}
VV4_FULL_MASTERY_CERTIFIED_SHA256 = {
    "entry": "CFCDE13267A62C824756748A7B639937AD4F125E733F615C555861338C2702A5",
    "walker": "F8268B904E73B79EE686BE6A4E8FCFA8A54C59E08E8D5CE329900D78DED05155",
    "confirmation": "DCB30F80D0442F289F030CCD2E712A05605469819E4777E3739918A718B55B97",
    "stock_page": "FD72C661B533117BF38D69E7EB855250A93927C831C265226930794C1EFDDB62",
    "expanded_page": "37E43800F7EB3188F367EC6F8DCFA93674F6CA97A8682F6B35038BF0DA7A9BE8",
    "dll": "7D5BC6DDAEF184059376987B809B5B28A19A619325AD0C1A733AB67CF65B79A3",
}
VV4_FULL_MASTERY_D19_COMMIT = "8182c235548bc92f304e5571ed61ada3c5abfa4b"
VV4_FULL_MASTERY_D21_COMMIT = "3ba125b2107da4f86f9b70ab5b94206bef7803f5"
VV4_FULL_MASTERY_D19_HASHES = {
    "native_factory": "58E21A9597EB6ABF6949A1E607C3B607FABAF1AE5D280D899A062F5D021ACE21",
    "helper": "C7379FB1AFDDD44F06CF48FAEED14C1701D796F5FC2568E10745337DADE13DB1",
    "tech_constructor": "1D710074D6F5717A420646B2DCEE2BCC351754B4DC0CCFB5A32F586E2E258BDC",
    "detail_constructor": "AC2A88CBD0B7805941EA34261D765F4A727187B35B5443BFB7CDEA8DF43A7E8C",
    "command7_slot": "023CF384A52CB6A6A49511B8B069B952718DC70E771FEE15CAC8A0777FB5F6DE",
    "cure": "2BB7A32344293DCACB4D0359818C6839AC1FBBAEE8F9E3D00DB59C274238D726",
    "dll": "7D5BC6DDAEF184059376987B809B5B28A19A619325AD0C1A733AB67CF65B79A3",
}
VV4_FULL_HEAL_CANDIDATE_ID = "vv4_full_heal_cure_all_candidate"
VV4_FULL_HEAL_CANDIDATE_PATHS = {
    "manifest": ROOT / "data" / "candidates" / "vv4_full_heal_cure_all_candidate.json",
    "map": ROOT / "data" / "candidates" / "vv4_full_heal_cure_all_candidate_map.json",
}
VV4_FULL_HEAL_STOCK_SHA256 = "6D27A429FFCA5F1F71FDD7ECA761ED1BB67E85F976494BA178B3D7BE01F1B220"
VV4_FULL_HEAL_PARENT_PAGE_SHA256 = "FD72C661B533117BF38D69E7EB855250A93927C831C265226930794C1EFDDB62"
VV4_FULL_HEAL_PARENT_DLL_SHA256 = "7D5BC6DDAEF184059376987B809B5B28A19A619325AD0C1A733AB67CF65B79A3"
VV4_FULL_HEAL_PARENT_COLLECTION_SHA256 = "D0F90C4666A1E2189044B6F093692E4B56C8F379BC6A4953BBB9B74D997A8092"
VV4_FULL_HEAL_PARENT_IMMEDIATE_SHA256 = "F803918BE5B356F4A3C6D12A5098594E904CDE00C87E1D14901F9CCE5107AECD"
VV4_FULL_HEAL_PARENT_DEPENDENCIES = (
    "vv4_complete_scales_golden_fish",
    "vv4_enable_origins_exclusive_features",
    "vv4_full_mastery_all_stage_a_candidate",
    "vv4_write_village_statistics",
)
VV4_FULL_HEAL_MANIFEST_SHA256 = "02B4F62D2CDE2388E1D7CF159575A5868A754E11E77BFBBE96D49C4EC2E6663D"
VV4_FULL_HEAL_MAP_SHA256 = "8F5C1D529792C3926A40DCF69167CF0F483DBF06C45C1AC0C1F91A32EE8253FC"
VV4_FULL_HEAL_PROTECTED_RANGE_END_INCLUSIVE = True
VV4_FULL_HEAL_ENUMERATION = (
    "resolve every index 0..149 through ECX=0x50E568; push index; "
    "call 0x466040; ret 4; never walk a cached base"
)
VV4_FULL_MASTERY_LEGACY_ASSET_KEYS = frozenset({
    "destination", "path", "png_sha256", "rgba_sha256", "grid",
    "frame_width", "frame_count", "frame_order", "identical_frames",
    "format", "source", "crop_xywh", "crop_rgba_sha256",
})
VV4_FULL_MASTERY_LEGACY_STATIC_ASSET_KEYS = frozenset({
    "destination", "path", "png_sha256", "rgba_sha256", "grid",
    "frame_width", "frame_count", "frame_order", "identical_frames",
    "format", "source", "crop_xywh", "crop_rgba_sha256",
})
VV5_FULL_MASTERY_CANDIDATE_PATHS = {
    "base": ROOT / "data" / "candidates" / "vv5_origins_full_mastery_base_candidate.json",
    "feature": ROOT / "data" / "candidates" / "vv5_full_mastery_all_candidate.json",
    "map": ROOT / "data" / "candidates" / "vv5_full_mastery_all_candidate_map.json",
    "dll": ROOT / "data" / "candidates" / "VVFP VV5 Full Mastery Candidate.dll",
    "cure_dll": ROOT / "data" / "candidates" / "VVFP VV5 Cure Containment Projection.dll",
    "provenance_asset": ROOT / "assets" / "candidates" / "vv5_full_mastery" / "provenance" / "btn_trophies.png",
}
VV5_FULL_MASTERY_ACCEPTANCE_COMMIT = "48955b5f19da5d4279887a4c1b71250a63ac9ade"
VV5_FULL_MASTERY_CERTIFIED_SHA256 = {
    "stock_entry": "3931DE449CDC334B9BD93D0FCF813CC8D44885E7DA430D79C22234F4B3DB1BBB",
    "stock_walker": "7466674FBC225EE898E10086B355509BF6AAB2E2D9024C8E3FCE4D0833CADAB8",
    "stock_confirmation": "234E2D9320A75D6B95DED0A682F13087294AE5E48F126DF30269C6F37653C18F",
    "stock_page": "9B191EE433100638E2C45AD6BC14B65C73C05BFC02DF6553F892F570CD2FC586",
    "dll": "DDCAADFA854E893F8DB47DEC59D82996B3E1F8076359894350865825D89F9ABE",
    "provenance_asset": "F39E94CBDF24776631D803D1218EFCCDE555081C9C8C644DD073B75EC7DD2095",
}
VV5_FULL_MASTERY_CURE_COMPANION_SHA256 = "A1C55063B548F195B9ECDA492E1799D35EBA5437862353D96BE780D9FCC2E1C8"
VV5_FULL_MASTERY_RENDERED_SHA256 = {
    "collection_progression": "857E22D7C361B802508BF789C3CC486E42E76021F5AA579BB1D16CC6E0D017A0",
    "immediate_fixed": "E93822F752F730ECB751EBAA87021194C992984721B4370FF0015D5FC4BB2E9A",
}
VV5_FULL_MASTERY_CONFIRMATION_SHA256 = {
    "individual_routine": "234E2D9320A75D6B95DED0A682F13087294AE5E48F126DF30269C6F37653C18F",
    "village_routine": "2C392F952854EB485091199AC96AAC0B1C5683B7061D9267650411868926D763",
    "individual_string": "60C9A875AFC93174041B78B3A185B4E1BAE468404F20C3AFC1CF1F127802FD3C",
    "village_string": "56BC07733ED0F93F211BA0D1887502F8A45E03A4187B8C17067F32FF87117D46",
}
VV5_TASK9_PATHS = {
    "manifest": ROOT / "data" / "vv5_task9_native_actions.json",
    "map": ROOT / "data" / "candidates" / "vv5_task9_native_actions_map.json",
    "dll": ROOT / "data" / "candidates" / "VVFP VV5 Task9 Origins Icons.dll",
}
# Recertified when the village-mask overlay was removed and the flip mechanism
# that v1.34.38 shipped was restored. The overlay painted the mask by calling
# the heathen head draw with a forwarded argument tuple, and never rendered a
# village mask in any release: the stock heathen branch does not accept a mask
# number, it picks its sprite argument from caller stack slots according to the
# villager's own colour flags. The believer draw at 0x47279C is stock again,
# and the flip is closed at both render-function epilogues.
VV5_TASK9_SOURCE_TEXT_SHA256 = {
    "manifest": "8A430A0178B618D732E1E8262CBE475FA6F3AB6E65DD7E731DF8942C392CB23B",
    "map": "A1C19B95C0CDE8EA99F3AF153F4A939B65398083B070FF57181A1F1607F5B3BB",
}
VV5_TASK9_DLL_SHA256 = "0E7531A3C557FF4C3EA106BE2EB65C832BDBEA3695CA81DD28BF24DE57FAEAF5"
# Dedicated Details-portrait bighead mask atlas shipped to Images/bigheads_masks.png.
VV5_TASK9_BIGHEAD_ATLAS_SHA256 = "8E10BE75CBED771DA9F63E8C7DF7A1CA91658A9A4069862D9E4EE53D04FDCB47"
VV5_TASK9_BIGHEAD_ATLAS_SIZE = 44493
# The tribe-delete stub's companion, shipped from this record because it owns
# the VV5 Origins companion list.
VV5_TASK9_SAVE_RESET_SHA256 = "247DF530B5F2E14D1F5D37F501EB5714609AEB6C3DD01850338C1F1A3E93BDF0"
VV5_TASK9_SAVE_RESET_SIZE = 161792
# Change Appearance's head look (native/vvfp_head_look), shipped from this record for the same reason.
VV5_TASK9_HEAD_LOOK_SOURCE = "assets/head_look/VVFP Head Look.dll"
VV5_TASK9_PAGE_SHA256 = {
    "collection_progression": "DC2B5E3FD34BA347D30FF6E6613CBDB87A0633EECF60D54B4AD5324620909B15",
    "immediate_fixed": "DC2B5E3FD34BA347D30FF6E6613CBDB87A0633EECF60D54B4AD5324620909B15",
    "experimental_expanded_256": "D6881CFDBC4F96AB063A7A17D3D1B9AFE5B26590931738058373D2E5523C9282",
    "experimental_expanded_256_progression": "D6881CFDBC4F96AB063A7A17D3D1B9AFE5B26590931738058373D2E5523C9282",
}
VV5_TASK9_ACTIVE_SOURCE_TEXT_SHA256 = "0656DDAB524FEF64291FD855123A4855F3D651012510A5AEA7ED66A3FD7DC319"
VV5_TASK9_TASK8_SOURCE_TEXT_SHA256 = "090ED9CA074F02F9321B2F8E0C470FD0AF18B235231DA94B6D38293360BC9510"
VV5_TASK9_ATOMIC_CORE_COMMIT = "c4e5fe76d1de258d5d4baeac77cbea842b206cd7"
VV5_TASK9_ATOMIC_SOURCE_TEXT_SHA256 = {
    "atomic_generator": "0424B3B56CB4093176A8B429472FCDF04043CBFC22424EBBDE37058EA1A8F72E",
    "atomic_contract": "1B7068D0679CA896706AA201D27726AF612FD167C0406C5D509774E40728F6A6",
}
EXPANDED_TIME_WARP_IDS = {
    "vv3": "vv3_expanded_256_time_warp",
    "vv5": "vv5_expanded_256_time_warp",
}
EXPANDED_TIME_WARP_PATHS = {
    "vv3": {
        "manifest": ROOT / "data" / "vv3_expanded_time_warp.json",
        "map": ROOT / "data" / "candidates" / "vv3_expanded_time_warp_map.json",
    },
    "vv5": {
        "manifest": ROOT / "data" / "vv5_expanded_time_warp.json",
        "map": ROOT / "data" / "candidates" / "vv5_expanded_time_warp_map.json",
    },
}
# The two features that may each carry the tribe-delete hook, per game.
#
# Origins writes the per-slot mask files; the parentage feature writes the
# logs. Both create state that a deleted tribe must not leave behind, so both
# claim the same five-byte call at the same offset, and whichever applies
# second is a no-op. Naming them here keeps the overlap exemption from
# admitting any other pair.
#
# Today only Origins' manifest writes the hook. A parentage or statistics
# build without Origins is handed it by _attach_start_over_reset below, which
# never does so when Origins is selected, so this exemption is not what keeps
# the hook single; it stays as the narrow allowance it always was.
# SECTION PERMISSION HEADERS THE SAFETY LAYER SHARES WITH ONE FEATURE.
#
# The record guards of The Secret City and The Tree of Life
# (scripts/build_record_guards_vv345.py) live in a page the loader already
# maps -- VV3's .shr page, VV4's .rdata tail -- because those games' .text
# tails are full.  Making that page executable is the very header write a
# feature already makes for its own code there (Everyone Tries On The Robe,
# Origins and its candidates).  The safety layer applies first in every
# build; the feature then finds its own bytes already written.  Allowed only
# for these exact header fields, with identical bytes on both sides.
SHARED_SECTION_HEADERS = {
    ("vv3", 0x280): ("04000000", "00100000"),
    ("vv3", 0x29C): ("400000D0", "600000F0"),
    ("vv4", 0x244): ("40000040", "40000060"),
}


# A New Home and The Lost Children: the catch-up embrace pairs one partner per
# try in every mode -- an automatic safety row, like The Tree of Life's own
# catch-up -- with each game's stock partner ages.  Birth Control then writes
# its partner age bound INTO that pick: these exact ranges, over exactly these
# safety bytes, and nothing else of the pick.  (game, offset): (before, after,
# owner).
BIRTH_CONTROL_PICK_OVERLAYS = {
    ("vv1", 0x46ECE): ("9090909090909090", "81FAE80300007D21", "feature:vv1_birth_control"),
    ("vv2", 0x6487E): (
        "83BF3805000002751081BF30050000E80300000F8D92000000",
        "EB179090909090909090909090909090909090909090909090",
        "feature:vv2_birth_control",
    ),
    ("vv2", 0x648C0): ("7C06837808027421", "7D27909090909090", "feature:vv2_birth_control"),
}


RESET_HOOK_OWNERS = {
    "vv1": frozenset({
        "feature:vv1_enable_origins_exclusive_features",
        "feature:vv1_write_parentage_log",
    }),
    "vv2": frozenset({
        "feature:vv2_enable_origins_exclusive_features",
        "feature:vv2_write_parentage_log",
    }),
    "vv3": frozenset({
        "feature:vv3_enable_origins_exclusive_features",
        "feature:vv3_write_parentage_log",
    }),
    "vv4": frozenset({
        "feature:vv4_enable_origins_exclusive_features",
        "feature:vv4_write_parentage_log",
    }),
    "vv5": frozenset({
        "feature:vv5_enable_origins_exclusive_features",
        "feature:vv5_write_parentage_log",
    }),
}

# THE START OVER RESET IS INSTALLED WHENEVER A FEATURE THAT OWNS FILES IS.
#
# Start Over keeps the tribe name and the save slot, so every per-slot file
# the patcher writes -- the Births and Conceptions log, the Village Statistics
# log and its .dat files -- would otherwise carry the old village straight
# into the new one's records. The tribe-delete hook routes the save-slot menu's
# delete through VVFP Save Reset.dll, which deletes them.
#
# Only Origins carries that hook in its manifest (4c5c2c76 moved it there), so
# a build with the parentage log or the statistics log and WITHOUT Origins
# shipped the DLL, or not even that, and never called it: the hook site stayed
# stock in VV1, VV3, VV4 and VV5 parentage builds and in every statistics-only
# build. VV2's parentage log depends on Origins, so there it was only the
# statistics-only build.
#
# The fix is a composition rule, not a new stub. When a file-owning feature is
# selected and no selected feature already writes the hook site, exactly one
# of them -- parentage first, else statistics -- is handed the reset. Its bytes
# are DERIVED from that game's own Origins record at render time: the 0x62-byte
# block (the two names, then the loader) is found in Origins' bytes, rebuilt
# from a strict template and required to equal Origins' block byte for byte,
# and only then re-emitted at a cave the build without Origins leaves free. The
# three absolute name pointers and the one rel32 back into the game's own
# deleteSave thunk are the only position-dependent fields, and they are the
# ones the template re-encodes -- so the move cannot leave a jump short. Where
# Origins' own cave exists in the stock image (VV5's .text tail) the carrier
# uses the same address, and hook and block are byte-identical to Origins'.
#
# Every cave was measured against every active manifest's claims with Origins
# and the features that require it removed, since the carrier never coexists
# with them. VV1, VV3, VV4 and VV5 use the last page of .text, which the loader
# maps with the section's execute permission; VV2 uses .shr, see below. Render
# re-checks each placement against the source's own section table, and the
# byte and overlap guards still require the cave to be stock zeros claimed by
# nothing else, so a later claim on it fails the build rather than corrupting
# it.
#
# The companion-only features that keep a per-save sidecar file are owners
# too, after the logs: The Lost Children's totems (ElderTotems.dat) and The
# Secret City's Both Factions ("Virtual Villagers 3 Second Faction - Save
# <S>.dat") and its two fruit-tree schedules ("Virtual Villagers 3 Fruit Tree
# Timers - Save <S>.dat"). Ticked alone they ship no executable bytes of their
# own, so without this the build had neither the hook nor VVFP Save Reset.dll
# and Start Over left the old village's file for the new one to read.
# Skin Tones ("Skin Tones - Save <S>.dat") in every game (Codex, PR #900): ticked alone it ships no executable
# bytes, and a new founder with an old founder's name and sex would inherit their tone.
START_OVER_RESET_SIDECAR_OWNERS = {
    "vv1": ("vv1_skin_tones",),
    "vv2": ("vv2_totems_out_of_entries", "vv2_skin_tones"),
    "vv3": ("vv3_both_factions", "vv3_fruit_trees_refill_together", "vv3_fruit_trees_take_turns",
            "vv3_skin_tones"),
    "vv4": ("vv4_skin_tones",),
    "vv5": ("vv5_skin_tones",),
}
START_OVER_RESET_FILE_OWNERS = {
    f"vv{number}": (
        f"vv{number}_write_parentage_log",
        f"vv{number}_write_village_statistics",
        *START_OVER_RESET_SIDECAR_OWNERS.get(f"vv{number}", ()),
    )
    for number in range(1, 6)
}
START_OVER_RESET_HOOK_FILE = {
    "vv1": 0x13E07,
    "vv2": 0x14E77,
    "vv3": 0x1B5D3,
    "vv4": 0x18CD5,
    "vv5": 0x193F5,
}
# Where the carrier's block goes, per game: raw file offset, the VA the block
# is assembled for, and the Origins header patches it needs copied along.
#
# VV2 is the exception to the .text tail. With every other feature selected
# the last free run there is the one the executable-name crash guard takes
# after rendering, and it needs 169 of its 171 bytes, so a statistics-only
# VV2 build could not be published with the block in it. The block goes in
# the stock .shr page instead, which Origins already maps whole and marks
# executable with exactly these two header patches (0x268 VirtualSize 4 ->
# 0x1000, 0x284 characteristics + execute); no feature but Origins claims any
# of that page or those two fields. It sits 0x10 in, clear of the game's own
# shared dword at +0 and leaving no zero run there the crash guard could use.
START_OVER_RESET_CAVE = {
    "vv1": {"file": 0x56B00, "va": 0x456B00, "headers": ()},
    "vv2": {"file": 0x9A010, "va": 0x49C010, "headers": (0x268, 0x284)},
    "vv3": {"file": 0x7B800, "va": 0x47B800, "headers": ()},
    "vv4": {"file": 0x89400, "va": 0x489400, "headers": ()},
    "vv5": {"file": 0x94730, "va": 0x494730, "headers": ()},
}
START_OVER_RESET_BLOCK_SIZE = 0x62
START_OVER_RESET_CODE_OFFSET = 0x28
START_OVER_RESET_DLL_NAME = b"VVFP Save Reset.dll\0"
START_OVER_RESET_EXPORT_NAME = b"ResetDeletedTribe\0"
START_OVER_RESET_EXPORT_OFFSET = 0x14
START_OVER_RESET_COMPANION_DESTINATION = "VVFP Save Reset.dll"
# All five .text sections map file offset N to VA 0x400000 + N, which places
# the hook; render checks every address against the real section table before
# any carrier byte is written.
START_OVER_RESET_TEXT_BASE = 0x400000


def _start_over_reset_block(
    block_va: int,
    get_module_handle_iat: int,
    load_library_iat: int,
    get_proc_address_iat: int,
    game_number: int,
    thunk_va: int,
) -> bytes:
    """The Origins tribe-delete block, as every one of the five games has it.

    pushad; resolve the DLL by name (GetModuleHandleA, else LoadLibraryA),
    GetProcAddress("ResetDeletedTribe"), call it with (game, raw slot in edi),
    popad, then tail-jump to the game's own deleteSave thunk. Any failure falls
    through to the delete, so a missing DLL costs the sweep and never the save.
    """
    def u32(value: int) -> bytes:
        return struct.pack("<I", value & 0xFFFFFFFF)

    code = bytearray()
    code += b"\x60\x68" + u32(block_va) + b"\xff\x15" + u32(get_module_handle_iat)
    code += b"\x85\xc0\x75\x0f"
    code += b"\x68" + u32(block_va) + b"\xff\x15" + u32(load_library_iat)
    code += b"\x85\xc0\x74\x15"
    code += b"\x68" + u32(block_va + START_OVER_RESET_EXPORT_OFFSET)
    code += b"\x50\xff\x15" + u32(get_proc_address_iat)
    code += b"\x85\xc0\x74\x05"
    code += b"\x57\x6a" + bytes([game_number]) + b"\xff\xd0\x61\xe9"
    jump_end = block_va + START_OVER_RESET_CODE_OFFSET + len(code) + 4
    code += u32(thunk_va - jump_end)
    names = bytearray(START_OVER_RESET_CODE_OFFSET)
    names[: len(START_OVER_RESET_DLL_NAME)] = START_OVER_RESET_DLL_NAME
    names[
        START_OVER_RESET_EXPORT_OFFSET : START_OVER_RESET_EXPORT_OFFSET
        + len(START_OVER_RESET_EXPORT_NAME)
    ] = START_OVER_RESET_EXPORT_NAME
    block = bytes(names + code)
    if len(block) != START_OVER_RESET_BLOCK_SIZE:
        raise PatcherError("Internal error: the Start Over reset block changed size.")
    return block


def _patch_claims_offset(patch: dict[str, Any], offset: int) -> bool:
    start = int(patch["offset"], 0)
    return start <= offset < start + len(_patch_bytes(patch, "after"))


def _feature_writes_offset(feature: FunPatch, offset: int) -> bool:
    patches = list(feature.raw.get("patches", []))
    for override in (feature.raw.get("patch_mode_overrides") or {}).values():
        patches.extend(override)
    return any(_patch_claims_offset(patch, offset) for patch in patches)


def _start_over_reset_from_origins(
    build_id: str,
) -> tuple[list[dict[str, str]], dict[str, str]]:
    """Derive the carrier's stub and hook patches from this game's Origins.

    Returns the two patches and the Save Reset companion item Origins ships.
    """
    origins_id = f"{build_id}_enable_origins_exclusive_features"
    origins = next(
        (patch for patch in load_fun_patches() if patch.id == origins_id), None
    )
    if origins is None:
        raise PatcherError(f"Start Over reset: {origins_id} is not in the catalog.")
    raw = origins.raw
    hook_file = START_OVER_RESET_HOOK_FILE[build_id]
    hook_patches = [
        patch
        for patch in raw.get("patches", [])
        if int(patch["offset"], 0) == hook_file
    ]
    if len(hook_patches) != 1:
        raise PatcherError(
            f"Start Over reset: {origins_id} must write the tribe-delete hook exactly once."
        )
    hook_before = _patch_bytes(hook_patches[0], "before")
    hook_after = _patch_bytes(hook_patches[0], "after")
    if len(hook_before) != 5 or hook_before[0] != 0xE8 or hook_after[0] != 0xE8:
        raise PatcherError("Start Over reset: the Origins hook is not a call rewrite.")
    hook_va = START_OVER_RESET_TEXT_BASE + hook_file
    thunk_va = (
        hook_va + 5 + struct.unpack_from("<i", hook_before, 1)[0]
    ) & 0xFFFFFFFF
    origins_stub_va = (
        hook_va + 5 + struct.unpack_from("<i", hook_after, 1)[0]
    ) & 0xFFFFFFFF

    # Every copy of the block Origins carries, in any patch or appended page.
    sources: list[bytes] = [
        _patch_bytes(patch, "after") for patch in raw.get("patches", [])
    ]
    for override in (raw.get("patch_mode_overrides") or {}).values():
        sources.extend(_patch_bytes(patch, "after") for patch in override)
    transaction = raw.get("pe_append_transaction") or {}
    for layout in (transaction.get("layouts") or {}).values():
        if isinstance(layout, dict) and isinstance(layout.get("append_bytes"), str):
            sources.append(bytes.fromhex(layout["append_bytes"]))
    blocks: set[bytes] = set()
    signature = START_OVER_RESET_DLL_NAME
    for blob in sources:
        at = blob.find(signature)
        while at != -1:
            candidate = blob[at : at + START_OVER_RESET_BLOCK_SIZE]
            export_at = at + START_OVER_RESET_EXPORT_OFFSET
            if (
                len(candidate) == START_OVER_RESET_BLOCK_SIZE
                and blob[export_at : export_at + len(START_OVER_RESET_EXPORT_NAME)]
                == START_OVER_RESET_EXPORT_NAME
            ):
                blocks.add(candidate)
            at = blob.find(signature, at + 1)
    if len(blocks) != 1:
        raise PatcherError(
            f"Start Over reset: expected one reset block in {origins_id}, found {len(blocks)}."
        )
    origins_block = blocks.pop()
    code = START_OVER_RESET_CODE_OFFSET
    # The block's own first pointer is its address; the hook must land on its
    # code, which is the cross-check that the right bytes were found.
    origins_block_va = struct.unpack_from("<I", origins_block, code + 2)[0]
    if origins_block_va + code != origins_stub_va:
        raise PatcherError(
            "Start Over reset: the Origins hook does not land on the Origins block."
        )
    game_number = int(build_id.removeprefix("vv"))
    rebuilt = _start_over_reset_block(
        origins_block_va,
        struct.unpack_from("<I", origins_block, code + 8)[0],
        struct.unpack_from("<I", origins_block, code + 0x17)[0],
        struct.unpack_from("<I", origins_block, code + 0x27)[0],
        game_number,
        thunk_va,
    )
    if rebuilt != origins_block:
        raise PatcherError(
            "Start Over reset: the Origins block does not match the reset template, "
            "or does not return to the game's own deleteSave thunk."
        )
    cave = START_OVER_RESET_CAVE[build_id]
    cave_file = cave["file"]
    cave_va = cave["va"]
    header_patches = []
    for header_offset in cave["headers"]:
        matches = [
            patch
            for patch in raw.get("patches", [])
            if int(patch["offset"], 0) == header_offset
        ]
        if len(matches) != 1:
            raise PatcherError(
                f"Start Over reset: {origins_id} must write header field "
                f"0x{header_offset:X} exactly once."
            )
        header_patches.append(
            {
                "offset": matches[0]["offset"],
                "before": _patch_bytes(matches[0], "before").hex().upper(),
                "after": _patch_bytes(matches[0], "after").hex().upper(),
                "purpose": (
                    "the Origins section-header change that maps the reset stub's "
                    "page as executable code: " + str(matches[0].get("purpose", ""))
                ),
            }
        )
    block = _start_over_reset_block(
        cave_va,
        struct.unpack_from("<I", origins_block, code + 8)[0],
        struct.unpack_from("<I", origins_block, code + 0x17)[0],
        struct.unpack_from("<I", origins_block, code + 0x27)[0],
        game_number,
        thunk_va,
    )
    hook = b"\xe8" + struct.pack("<i", cave_va + code - (hook_va + 5))
    companions = [
        item
        for item in raw.get("companion_files", [])
        if item.get("destination") == START_OVER_RESET_COMPANION_DESTINATION
    ]
    if len(companions) != 1:
        raise PatcherError(
            f"Start Over reset: {origins_id} must ship exactly one Save Reset companion."
        )
    patches = [
        *header_patches,
        {
            "offset": f"0x{cave_file:X}",
            "before": "00" * START_OVER_RESET_BLOCK_SIZE,
            "after": block.hex().upper(),
            "purpose": (
                "the tribe-delete reset stub and its companion and export names, "
                "derived from the Origins record's own block because Origins is "
                "not selected, so Start Over deletes this feature's per-slot files"
            ),
        },
        {
            "offset": f"0x{hook_file:X}",
            "before": hook_before.hex().upper(),
            "after": hook.hex().upper(),
            "purpose": (
                "route the save-slot menu's tribe delete through the reset stub, "
                "so a new village started in the same slot does not inherit the "
                "old one's logs and data files"
            ),
        },
    ]
    return patches, dict(companions[0])


def _attach_start_over_reset(
    build_id: str, fun_patches: list[FunPatch]
) -> list[FunPatch]:
    """Install both Start Over resets on the selection, each exactly once.

    The tribe-delete reset (the save-slot menu) and the main-menu Start Over
    reset are both needed whenever a file-owning feature is selected; see
    _attach_tribe_delete_reset and _attach_main_menu_start_over_reset. Both
    are no-ops when already attached, so a second call changes nothing.
    """
    return _attach_main_menu_start_over_reset(
        build_id, _attach_tribe_delete_reset(build_id, fun_patches)
    )


def _attach_tribe_delete_reset(
    build_id: str, fun_patches: list[FunPatch]
) -> list[FunPatch]:
    """Hand the Start Over reset to exactly one selected file-owning feature.

    Nothing changes when no file-owning feature is selected, or when a selected
    feature -- Origins, or a carrier attached earlier -- already writes the
    hook site; so the hook is written exactly once whenever it is needed and
    never otherwise, and a second call is a no-op. The carrier is a copy
    marked `_start_over_reset_carrier`, which render uses to check placement;
    the catalog record is never modified.
    """
    fun_patches = list(fun_patches)
    owners = START_OVER_RESET_FILE_OWNERS.get(build_id)
    if not owners:
        return fun_patches
    selected = {feature.id: feature for feature in fun_patches}
    carrier_id = next((owner for owner in owners if owner in selected), None)
    if carrier_id is None:
        return fun_patches
    hook_file = START_OVER_RESET_HOOK_FILE[build_id]
    if any(_feature_writes_offset(feature, hook_file) for feature in fun_patches):
        return fun_patches
    patches, companion = _start_over_reset_from_origins(build_id)
    carrier = selected[carrier_id]
    raw = dict(carrier.raw)
    raw["patches"] = [*raw.get("patches", []), *patches]
    companion_files = list(raw.get("companion_files", []))
    shipped = [
        item
        for item in companion_files
        if item.get("destination") == START_OVER_RESET_COMPANION_DESTINATION
    ]
    identity = lambda item: (  # noqa: E731
        item.get("source"),
        item.get("destination"),
        str(item.get("sha256", "")).upper(),
    )
    if shipped:
        if any(identity(item) != identity(companion) for item in shipped):
            raise PatcherError(
                f"Start Over reset: {carrier_id} ships a different Save Reset "
                "companion than Origins."
            )
    else:
        companion_files.append(companion)
    raw["companion_files"] = companion_files
    raw["_start_over_reset_carrier"] = True
    return [Record(raw) if feature is carrier else feature for feature in fun_patches]


# THE MAIN MENU'S START OVER NEVER REACHED THE RESET.
#
# Live, VV2 v1.35.41 with every public patch: a village saved, back to the
# main menu, Start Over -> "Are you sure you want to restart the current
# game?" -> OK. A marker named exactly as VVFP Save Reset.dll deletes it
# survived, and so did the Births and Conceptions log -- through two Start
# Overs. The tribe-delete hook above is on the SAVE-SLOT menu's delete; the
# main menu's Start Over never goes near deleteSave.
#
# In all five games the main-menu button handler shows that confirmation
# (string eSayConfirmRestart) and, on OK, runs `mov ecx,[esi+0xC]; call
# Restart`. Restart is a thiscall on the village object and has no other
# caller: it keeps the tribe name, re-creates the village with the game's own
# new-village routine, and saves it into the SAME slot (its save routine reads
# the current slot from the field below and rotates the old save into the
# slot's backup). The slot field is the one the save-slot menu itself compares
# against the slot it just deleted.
#
#                site (file)  Restart    current-slot field
#     VV1        0x26F68      0x41C7C0   +0xABE4
#     VV2        0x32AF4      0x4255E0   +0x30378
#     VV3        0x6B7E4      0x4283C0   +0x12F24
#     VV4        0x44647      0x41F3E0   +0x17114
#     VV5        0x47797      0x424930   +0x17D80
#
# The hook rewrites that one call to a stub which, before Restart runs --
# the old village still in memory and its published header still recallable
# -- calls ResetDeletedTribe(game, [village+slot]) and then tail-jumps to
# Restart with every register and the stack exactly as the call left them. A
# missing DLL or export skips the call and still restarts. Nothing on an
# ordinary save or the backup rotation passes through here, and the button
# runs Restart once per OK, so the reset runs once per Start Over.
#
# PLACEMENT. Every .text tail is full, so the stub (its own names and loader,
# 0x6B bytes, sharing nothing with the tribe-delete block) needs a different
# home depending on whether Origins is selected, exactly like the tribe-delete
# carrier:
#   * Origins selected: Origins carries it, in space Origins itself maps as
#     executable (VV1/VV4 .shr, VV2/VV3 .rdata tail);
#   * otherwise: the tribe-delete carrier (parentage first, else statistics)
#     carries it, right after its own block (VV2 in the .shr page that
#     carrier maps).
# VV5 has one address free in both. Each was measured free -- zero, claimed by
# nothing, and executable -- in every render with Origins (resp. without it)
# in all three modes, with the executable-name crash guard applied, and render
# re-checks the final image: the hook, the block and its mapping are verified
# on the bytes that ship.
MAIN_MENU_START_OVER = {
    "vv1": {"site": 0x26F68, "restart": 0x41C7C0, "slot": 0xABE4},
    "vv2": {"site": 0x32AF4, "restart": 0x4255E0, "slot": 0x30378},
    "vv3": {"site": 0x6B7E4, "restart": 0x4283C0, "slot": 0x12F24},
    "vv4": {"site": 0x44647, "restart": 0x41F3E0, "slot": 0x17114},
    "vv5": {"site": 0x47797, "restart": 0x424930, "slot": 0x17D80},
}
MAIN_MENU_START_OVER_CAVE = {
    "vv1": {
        "origins": {"file": 0x8BB70, "va": 0x48DB70},
        "carrier": {"file": 0x56B70, "va": 0x456B70},
    },
    "vv2": {
        "origins": {"file": 0x90790, "va": 0x490790},
        "carrier": {"file": 0x9A080, "va": 0x49C080},
    },
    "vv3": {
        "origins": {"file": 0xA3F90, "va": 0x4A3F90},
        "carrier": {"file": 0x7B870, "va": 0x47B870},
    },
    "vv4": {
        "origins": {"file": 0xCC950, "va": 0x728950},
        "carrier": {"file": 0x89470, "va": 0x489470},
    },
    "vv5": {
        "origins": {"file": 0x94670, "va": 0x494670},
        "carrier": {"file": 0x94670, "va": 0x494670},
    },
}
MAIN_MENU_START_OVER_BLOCK_SIZE = 0x6B
# The stock site: `mov ecx, [esi+0xC]` then the call this hook rewrites.
MAIN_MENU_START_OVER_SITE_PREFIX = b"\x8b\x4e\x0c"


def _main_menu_start_over_block(
    block_va: int,
    get_module_handle_iat: int,
    load_library_iat: int,
    get_proc_address_iat: int,
    game_number: int,
    slot_offset: int,
    restart_va: int,
) -> bytes:
    """The main-menu Start Over stub: names, then the loader and the call.

    Entered by `call` in place of `call Restart`, with ecx the village.
    pushad; resolve the DLL (GetModuleHandleA, else LoadLibraryA);
    GetProcAddress("ResetDeletedTribe"); ecx is reloaded from the pushad copy
    (the API calls clobber the live one) and the call is
    ResetDeletedTribe(game, [ecx+slot]), stdcall; popad; jmp Restart. Every
    failure skips straight to popad, so the restart always happens.
    """
    def u32(value: int) -> bytes:
        return struct.pack("<I", value & 0xFFFFFFFF)

    code = bytearray()
    code += b"\x60\x68" + u32(block_va) + b"\xff\x15" + u32(get_module_handle_iat)
    code += b"\x85\xc0\x75\x0f"
    code += b"\x68" + u32(block_va) + b"\xff\x15" + u32(load_library_iat)
    code += b"\x85\xc0\x74\x1e"
    code += b"\x68" + u32(block_va + START_OVER_RESET_EXPORT_OFFSET)
    code += b"\x50\xff\x15" + u32(get_proc_address_iat)
    code += b"\x85\xc0\x74\x0e"
    # pushad stored ecx at [esp+0x18]; the stack is balanced again here.
    code += b"\x8b\x4c\x24\x18"
    code += b"\xff\xb1" + u32(slot_offset)
    code += b"\x6a" + bytes([game_number]) + b"\xff\xd0"
    code += b"\x61\xe9"
    jump_end = block_va + START_OVER_RESET_CODE_OFFSET + len(code) + 4
    code += u32(restart_va - jump_end)
    names = bytearray(START_OVER_RESET_CODE_OFFSET)
    names[: len(START_OVER_RESET_DLL_NAME)] = START_OVER_RESET_DLL_NAME
    names[
        START_OVER_RESET_EXPORT_OFFSET : START_OVER_RESET_EXPORT_OFFSET
        + len(START_OVER_RESET_EXPORT_NAME)
    ] = START_OVER_RESET_EXPORT_NAME
    block = bytes(names + code)
    if len(block) != MAIN_MENU_START_OVER_BLOCK_SIZE:
        raise PatcherError("Internal error: the main-menu Start Over block changed size.")
    return block


def _main_menu_start_over_patches(
    build_id: str, placement: str
) -> list[dict[str, str]]:
    """The block and the hook for one placement ("origins" or "carrier").

    The three import slots are read from the tribe-delete block that
    _start_over_reset_from_origins has already matched against its template,
    so the stub calls exactly the imports the proven block calls.
    """
    spec = MAIN_MENU_START_OVER[build_id]
    cave = MAIN_MENU_START_OVER_CAVE[build_id][placement]
    reset_patches, _companion = _start_over_reset_from_origins(build_id)
    reset_block = next(
        _patch_bytes(patch, "after")
        for patch in reset_patches
        if len(_patch_bytes(patch, "after")) == START_OVER_RESET_BLOCK_SIZE
    )
    code = START_OVER_RESET_CODE_OFFSET
    block = _main_menu_start_over_block(
        cave["va"],
        struct.unpack_from("<I", reset_block, code + 8)[0],
        struct.unpack_from("<I", reset_block, code + 0x17)[0],
        struct.unpack_from("<I", reset_block, code + 0x27)[0],
        int(build_id.removeprefix("vv")),
        spec["slot"],
        spec["restart"],
    )
    site = spec["site"]
    site_va = START_OVER_RESET_TEXT_BASE + site
    before = b"\xe8" + struct.pack("<i", spec["restart"] - (site_va + 5))
    after = b"\xe8" + struct.pack(
        "<i", cave["va"] + START_OVER_RESET_CODE_OFFSET - (site_va + 5)
    )
    return [
        {
            "offset": f"0x{cave['file']:X}",
            "before": "00" * MAIN_MENU_START_OVER_BLOCK_SIZE,
            "after": block.hex().upper(),
            "purpose": (
                "the main-menu Start Over reset stub and its companion and export "
                "names: ResetDeletedTribe(game, current slot), then the game's own "
                "restart"
            ),
        },
        {
            "offset": f"0x{site:X}",
            "before": before.hex().upper(),
            "after": after.hex().upper(),
            "purpose": (
                "route the main menu's confirmed Start Over through the reset stub "
                "before the village is re-created in the same slot, so the new "
                "village does not inherit the old one's logs and data files"
            ),
        },
    ]


def _main_menu_start_over_owners(build_id: str) -> tuple[str, ...]:
    """File-owning features in carrier priority: Origins, parentage, statistics."""
    return (
        f"{build_id}_enable_origins_exclusive_features",
        *START_OVER_RESET_FILE_OWNERS.get(build_id, ()),
    )


def _attach_main_menu_start_over_reset(
    build_id: str, fun_patches: list[FunPatch]
) -> list[FunPatch]:
    """Hand the main-menu Start Over reset to exactly one file-owning feature.

    The same one-carrier rule as the tribe-delete reset, over Origins,
    parentage and statistics in that order: Origins carries it at the address
    Origins maps, otherwise the first of the other two carries it beside the
    tribe-delete block. Nothing changes when none is selected or when a
    selected feature already writes the site, so the hook is written exactly
    once whenever it is needed and a second call is a no-op. The carrier is a
    copy marked `_main_menu_start_over_carrier`; no catalog record changes.
    """
    fun_patches = list(fun_patches)
    if build_id not in MAIN_MENU_START_OVER:
        return fun_patches
    selected = {feature.id: feature for feature in fun_patches}
    carrier_id = next(
        (owner for owner in _main_menu_start_over_owners(build_id) if owner in selected),
        None,
    )
    if carrier_id is None:
        return fun_patches
    site = MAIN_MENU_START_OVER[build_id]["site"]
    if any(_feature_writes_offset(feature, site) for feature in fun_patches):
        return fun_patches
    placement = (
        "origins"
        if carrier_id == f"{build_id}_enable_origins_exclusive_features"
        else "carrier"
    )
    patches = _main_menu_start_over_patches(build_id, placement)
    carrier = selected[carrier_id]
    raw = dict(carrier.raw)
    raw["patches"] = [*raw.get("patches", []), *patches]
    companion_files = list(raw.get("companion_files", []))
    if not any(
        item.get("destination") == START_OVER_RESET_COMPANION_DESTINATION
        for item in companion_files
    ):
        # Unreachable while the tribe-delete reset is attached first, which
        # always ships the DLL with the same carrier; kept so the stub never
        # ships without the DLL it loads.
        _patches, companion = _start_over_reset_from_origins(build_id)
        companion_files.append(companion)
    raw["companion_files"] = companion_files
    raw["_main_menu_start_over_carrier"] = placement
    return [Record(raw) if feature is carrier else feature for feature in fun_patches]


def _validate_main_menu_start_over(
    data: bytes | bytearray, build_id: str, required: bool = False
) -> None:
    """Check the main-menu hook in the FINAL image, when one is installed.

    The stub's executability depends on other features' header patches
    (Origins' mapping, or the tribe-delete carrier's in VV2), so the check is
    made on the bytes that ship: the site must call a block that is exactly
    the template for its address, in a mapped executable section, and the
    site must be either stock or that call -- never anything else.
    """
    spec = MAIN_MENU_START_OVER.get(build_id)
    if spec is None:
        return
    site = spec["site"]
    site_va = START_OVER_RESET_TEXT_BASE + site
    stock_call = b"\xe8" + struct.pack("<i", spec["restart"] - (site_va + 5))
    if bytes(data[site - 3 : site]) != MAIN_MENU_START_OVER_SITE_PREFIX:
        raise PatcherError("Main-menu Start Over: the site is not the stock button call.")
    current = bytes(data[site : site + 5])
    if current == stock_call:
        if required:
            raise PatcherError(
                "Main-menu Start Over: a carrier was attached but the site is stock."
            )
        return
    matches = [
        placement
        for placement in ("origins", "carrier")
        if _patches_present(data, _main_menu_start_over_patches(build_id, placement))
    ]
    if not matches:
        raise PatcherError(
            "Main-menu Start Over: the site calls something other than the reset stub."
        )
    cave = MAIN_MENU_START_OVER_CAVE[build_id][matches[0]]
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    count = struct.unpack_from("<H", data, pe + 6)[0]
    optional_size = struct.unpack_from("<H", data, pe + 20)[0]
    for offset, length, va in (
        (site, 5, site_va),
        (cave["file"], MAIN_MENU_START_OVER_BLOCK_SIZE, cave["va"]),
    ):
        placed = False
        for index in range(count):
            header = pe + 24 + optional_size + 40 * index
            virtual_size, virtual_address, raw_size, raw_pointer = struct.unpack_from(
                "<IIII", data, header + 8
            )
            characteristics = struct.unpack_from("<I", data, header + 36)[0]
            mapped_end = raw_pointer + ((virtual_size + 0xFFF) & ~0xFFF)
            if (
                characteristics & 0x20000000
                and raw_pointer <= offset
                and offset + length <= min(raw_pointer + raw_size, mapped_end)
                and START_OVER_RESET_TEXT_BASE + virtual_address + offset - raw_pointer
                == va
            ):
                placed = True
        if not placed:
            raise PatcherError(
                f"Main-menu Start Over: 0x{offset:X} is not mapped executable code "
                f"at its assembled address in this {build_id.upper()} build."
            )


def _rebalance_main_menu_start_over(
    work: bytearray, feature: FunPatch
) -> list[dict[str, str]]:
    """Keep the main-menu reset rule true after removing one feature.

    Like _rebalance_start_over_reset: the result must be the image rendering
    the remaining selection would produce. Removing Origins moves the stub
    to the carrier placement when parentage or statistics is still installed;
    removing the last file-owning feature takes it away; anything else keeps it.
    """
    game_id = feature.raw.get("game_id")
    if game_id not in MAIN_MENU_START_OVER:
        return []
    owners = _main_menu_start_over_owners(game_id)
    if feature.id not in owners:
        return []
    origins_id = owners[0]
    placements = {
        placement: _main_menu_start_over_patches(game_id, placement)
        for placement in ("origins", "carrier")
    }
    current = next(
        (name for name, patches in placements.items() if _patches_present(work, patches)),
        None,
    )
    if current is None:
        return []
    reset_offsets = {
        int(patch["offset"], 0)
        for patches in placements.values()
        for patch in patches
    }
    reset_offsets.update(
        int(patch["offset"], 0) for patch in _start_over_reset_from_origins(game_id)[0]
    )

    def installed(owner_id: str) -> bool:
        if owner_id == feature.id:
            return False
        own = [
            patch
            for patch in get_fun_patch(owner_id).raw.get("patches", [])
            if int(patch["offset"], 0) not in reset_offsets
            and _patch_bytes(patch, "after") != _patch_bytes(patch, "before")
        ]
        return bool(own) and _patches_present(work, own)

    if installed(origins_id):
        wanted = "origins"
    elif any(installed(owner_id) for owner_id in owners[1:]):
        wanted = "carrier"
    else:
        wanted = None
    if wanted is not None and placements[wanted] == placements[current]:
        return []
    carrier_id = (
        origins_id
        if wanted == "origins"
        else next((o for o in owners[1:] if installed(o)), None)
    )
    records: list[dict[str, str]] = []
    for patch in reversed(placements[current]):
        offset = int(patch["offset"], 0)
        before = _patch_bytes(patch, "before")
        after = _patch_bytes(patch, "after")
        work[offset : offset + len(before)] = before
        records.append(
            {
                "offset": patch["offset"],
                "before": after.hex().upper(),
                "after": before.hex().upper(),
                "purpose": f"remove the main-menu Start Over reset with {feature.id}: "
                + patch["purpose"],
                "owner": f"feature:{feature.id}",
            }
        )
    if wanted is None:
        return records
    for patch in placements[wanted]:
        offset = int(patch["offset"], 0)
        before = _patch_bytes(patch, "before")
        after = _patch_bytes(patch, "after")
        if bytes(work[offset : offset + len(before)]) != before:
            raise PatcherError(
                f"Main-menu Start Over: cannot hand the reset to {carrier_id}; "
                f"0x{offset:X} is not stock."
            )
        work[offset : offset + len(after)] = after
        records.append(
            {
                "offset": patch["offset"],
                "before": before.hex().upper(),
                "after": after.hex().upper(),
                "purpose": f"hand the main-menu Start Over reset to {carrier_id}: "
                + patch["purpose"],
                "owner": f"feature:{carrier_id}",
            }
        )
    return records


def _start_over_reset_hook_live(data: bytes | bytearray, build_id: str) -> bool:
    """Whether anything still routes the tribe delete away from stock."""
    patches, _companion = _start_over_reset_from_origins(build_id)
    hook = next(
        patch for patch in patches
        if int(patch["offset"], 0) == START_OVER_RESET_HOOK_FILE[build_id]
    )
    offset = int(hook["offset"], 0)
    return bytes(data[offset : offset + 5]) != _patch_bytes(hook, "before")


def _patches_present(data: bytes | bytearray, patches: list[dict[str, Any]]) -> bool:
    for patch in patches:
        offset = int(patch["offset"], 0)
        after = _patch_bytes(patch, "after")
        if bytes(data[offset : offset + len(after)]) != after:
            return False
    return True


def _rebalance_start_over_reset(
    work: bytearray, feature: FunPatch
) -> list[dict[str, str]]:
    """Keep the carrier rule true after removing one feature from an image.

    Removal is handed one feature and reads everything else back out of the
    image, so the rule is re-applied the same way: after removing a
    file-owning feature that carried the reset, the reset goes too unless the
    other file-owning feature is still installed (it would carry the very same
    bytes); after removing Origins, a file-owning feature still installed is
    handed the reset Origins took with it. Either way the result is the image
    rendering the remaining selection would produce.
    """
    game_id = feature.raw.get("game_id")
    owners = START_OVER_RESET_FILE_OWNERS.get(game_id)
    if not owners:
        return []
    patches, _companion = _start_over_reset_from_origins(game_id)

    def other_owner_installed(exclude: str) -> bool:
        for owner_id in owners:
            if owner_id == exclude:
                continue
            owner = get_fun_patch(owner_id)
            own = list(owner.raw.get("patches", []))
            if own and _patches_present(work, own):
                return True
        return False

    def origins_installed() -> bool:
        # VV5's carrier bytes ARE Origins' bytes, so the reset's own bytes
        # cannot say who wrote them. Origins' other patches can: any of them
        # present means Origins is installed and owns the hook.
        reset_offsets = {int(patch["offset"], 0) for patch in patches}
        origins = get_fun_patch(f"{game_id}_enable_origins_exclusive_features")
        # A header write the safety layer shares (SHARED_SECTION_HEADERS)
        # is present without Origins, so it says nothing about Origins.
        return any(
            int(patch["offset"], 0) not in reset_offsets
            and SHARED_SECTION_HEADERS.get((game_id, int(patch["offset"], 0)))
            != (patch["before"].upper(), patch["after"].upper())
            and _patch_bytes(patch, "after") != _patch_bytes(patch, "before")
            and _patches_present(work, [patch])
            for patch in origins.raw.get("patches", [])
        )

    records: list[dict[str, str]] = []
    if feature.id in owners:
        if (
            not _patches_present(work, patches)
            or other_owner_installed(feature.id)
            or origins_installed()
        ):
            return []
        for patch in reversed(patches):
            offset = int(patch["offset"], 0)
            before = _patch_bytes(patch, "before")
            after = _patch_bytes(patch, "after")
            work[offset : offset + len(before)] = before
            records.append(
                {
                    "offset": patch["offset"],
                    "before": after.hex().upper(),
                    "after": before.hex().upper(),
                    "purpose": f"remove the Start Over reset {feature.id} carried: "
                    + patch["purpose"],
                    "owner": f"feature:{feature.id}",
                }
            )
        return records
    if feature.id == f"{game_id}_enable_origins_exclusive_features":
        if _start_over_reset_hook_live(work, game_id):
            return []
        carrier = None
        for owner_id in owners:
            own = list(get_fun_patch(owner_id).raw.get("patches", []))
            if own and _patches_present(work, own):
                carrier = owner_id
                break
        if carrier is None:
            return []
        for patch in patches:
            offset = int(patch["offset"], 0)
            before = _patch_bytes(patch, "before")
            after = _patch_bytes(patch, "after")
            if bytes(work[offset : offset + len(before)]) != before:
                raise PatcherError(
                    f"Start Over reset: cannot hand the reset to {carrier}; "
                    f"0x{offset:X} is not stock after removing Origins."
                )
            work[offset : offset + len(after)] = after
            records.append(
                {
                    "offset": patch["offset"],
                    "before": before.hex().upper(),
                    "after": after.hex().upper(),
                    "purpose": f"hand the Start Over reset to {carrier}: "
                    + patch["purpose"],
                    "owner": f"feature:{carrier}",
                }
            )
    return records


def _validate_start_over_reset_placement(data: bytes, build_id: str) -> None:
    """Check the carrier's fixed addresses against the source's own sections.

    Evaluated on the source headers WITH the carrier's own header patches
    applied, because that is the image the loader will map. The hook and the
    block must each lie in an executable section, inside the part the loader
    maps (VirtualSize rounded up to the page), at the VA the block was
    assembled for. A block in a non-executable or unmapped range is a crash on
    Start Over rather than a build failure, so it is refused here.
    """
    image = bytearray(data[:0x1000])
    patches, _companion = _start_over_reset_from_origins(build_id)
    for patch in patches:
        offset = int(patch["offset"], 0)
        if offset < len(image):
            after = _patch_bytes(patch, "after")
            if bytes(image[offset : offset + len(after)]) != _patch_bytes(patch, "before"):
                raise PatcherError(
                    f"Start Over reset: header field 0x{offset:X} is not stock."
                )
            image[offset : offset + len(after)] = after
    pe = struct.unpack_from("<I", image, 0x3C)[0]
    count = struct.unpack_from("<H", image, pe + 6)[0]
    optional_size = struct.unpack_from("<H", image, pe + 20)[0]
    sections = []
    for index in range(count):
        header = pe + 24 + optional_size + 40 * index
        virtual_size, virtual_address, raw_size, raw_pointer = struct.unpack_from(
            "<IIII", image, header + 8
        )
        characteristics = struct.unpack_from("<I", image, header + 36)[0]
        sections.append(
            (virtual_size, virtual_address, raw_size, raw_pointer, characteristics)
        )
    cave = START_OVER_RESET_CAVE[build_id]
    hook = START_OVER_RESET_HOOK_FILE[build_id]
    for offset, length, va in (
        (hook, 5, START_OVER_RESET_TEXT_BASE + hook),
        (cave["file"], START_OVER_RESET_BLOCK_SIZE, cave["va"]),
    ):
        placed = False
        for virtual_size, virtual_address, raw_size, raw_pointer, chars in sections:
            mapped_end = raw_pointer + ((virtual_size + 0xFFF) & ~0xFFF)
            if (
                chars & 0x20000000
                and raw_pointer <= offset
                and offset + length <= min(raw_pointer + raw_size, mapped_end)
                and START_OVER_RESET_TEXT_BASE + virtual_address + offset - raw_pointer
                == va
            ):
                placed = True
        if not placed:
            raise PatcherError(
                f"Start Over reset: 0x{offset:X} is not mapped executable code "
                f"at its assembled address in this {build_id.upper()} executable."
            )


EXPANDED_TIME_WARP_SOURCE_TEXT_SHA256 = {
    # VV3's generated Expanded-256 record is frozen archival evidence.  Its
    # builder binding is the exact historical artifact binding recorded by the
    # metadata-only refresh, not a claim about the source identity that produced
    # the deeper frozen artifacts; the removed experimental patch modes prevent
    # end-to-end regeneration in the current tree.
    "vv3_builder": "9A193B390E0DF9302F89285463310862A2CEA260D89E869267BE9D1FEB6DDE60",
    "builder": "99598ACABBBEAAB14C18D3A2CF294B15565AE2D8BA03DE16D5A9B4243AA48231",
    "task9_builder": "8DC0E8CE046482DF5991E2FECF0FE201CA79DAE70C82A2987AF14EC03CCD8094",
}
EXPANDED_TIME_WARP_ARTIFACT_SHA256 = {
    "vv3": {
        "manifest": "F5094E6275F6A019B001B89E265B71ACD365499C00E57E45AB5AFB6C44C9A8C8",
        "map": "FB308848ED65695E62F65A6074861F8740009962FC99EFFBD8AEFD2A859F0031",
        "core": "5AA28CEAAFBC6F4278FF01C41F67E0394227C272123EAC9433BD6D011A4087CE",
    },
    # VV5's pair moved when the Task9 mask overlay was removed and the flip
    # mechanism restored: these artifacts embed the builder's source identity,
    # which changed with it.
    "vv5": {
        "manifest": "C5B93C6F7BD671D2197330544E5D2262E43D99577B293A9B97B4AA86A3B4B697",
        "map": "C5A5851658E251A97C858ED7514D21D25F6835CA03DB67D546B7150764C69A5A",
    },
}
VV5_TASK9_EXPANDED_HOOK = {
    "offset": "0x415F0",
    "before": "E90B0A3700909090",
    "after": "E90B9A4A00909090",
    "purpose": "post-relocation: bind the Task9 Tech-screen command-13 hook to relocated Expanded .shr without changing C342",
}
VV5_TASK9_CROSS_SECTION_HOOKS = {
    "0x1890F": {"stock_target": "0x7B2180", "expanded_target": "0x8EB180", "expanded_policy": "frozen_c342"},
    "0x1EB6F": {"stock_target": "0x7B2B00", "expanded_target": "0x8EBB00", "expanded_policy": "native_override_preserved"},
    "0x237B0": {"stock_target": "0x7B2A00", "expanded_target": "0x8EBA00", "expanded_policy": "native_override_preserved"},
    "0x40A24": {"stock_target": "0x7B2040", "expanded_target": "0x8EB040", "expanded_policy": "frozen_c342"},
    "0x415F0": {"stock_target": "0x7B2000", "expanded_target": "0x8EB000", "expanded_policy": "task9_post_relocation"},
    "0x4AF12": {"stock_target": "0x7B2100", "expanded_target": "0x8EB100", "expanded_policy": "frozen_c342"},
    "0x4BC20": {"stock_target": "0x7B20C0", "expanded_target": "0x8EB0C0", "expanded_policy": "frozen_c342"},
}
STATISTICS_FEATURES_PATH = ROOT / "data" / "statistics_features.json"
# One manifest per game rather than a single path. The tracker is specified for
# all five games and lands a game at a time, so a hardcoded VV1 path meant every
# later game silently failed to load: the patcher discovers a feature only by
# reading its manifest, so an unregistered one is not rejected, it is simply
# absent, and a feature-composition test then passes without ever having seen
# it. Missing entries are skipped, so naming a game before its manifest exists
# is harmless.
PARENTAGE_FEATURES_PATHS = tuple(
    ROOT / "data" / f"vv{game_number}_parentage_feature.json"
    for game_number in range(1, 6)
)
DEFAULT_PATCH_MODE = "collection_progression"
PUBLIC_ORIGINS_VILLAGE_WIDE_PATCH_IDS = tuple(
    f"vv{game_number}_origins_village_wide_upgrades"
    for game_number in range(1, 6)
)
PUBLIC_ORIGINS_VILLAGE_WIDE_PATCH_ID_SET = frozenset(
    PUBLIC_ORIGINS_VILLAGE_WIDE_PATCH_IDS
)
INTERNAL_ORIGINS_BASE_FEATURE_ID_SET = frozenset(
    f"vv{game_number}_enable_origins_exclusive_features"
    for game_number in range(1, 6)
)
# Expanded-256 population modes were removed from the active manifest.  Keep
# their IDs only for validating retained historical evidence records; they are
# not returned by load_patch_modes() and are not accepted by public APIs.
EXPANDED_PATCH_MODES: frozenset[str] = frozenset(
    {
        "experimental_expanded_256",
        "experimental_expanded_256_progression",
    }
)
VV3_EXPANDED_HEALER_ENDPOINT_REPAIR = {
    "offset": "0x5FA46",
    "before": "807B1F00",
    "after": "886C1F00",
    "purpose": (
        "correct the VV3 nearby sick-villager picker endpoint to "
        "record 255 plus the native 0x14 record offset"
    ),
}
VV3_EXPANDED_CAPACITY_CORRECTIONS = (
    {
        "offset": "0x5E8F8",
        "before": "BA0F000000",
        "after": "BA1A000000",
        "purpose": "scan 26 ten-record groups when counting the current population",
    },
    {
        "offset": "0x5EA9C",
        "before": "BF0F000000",
        "after": "BF1A000000",
        "purpose": "scan 26 ten-record groups in the population and gender helper",
    },
    {
        "offset": "0x5D7D6",
        "before": "BA0F000000",
        "after": "BA1A000000",
        "purpose": "scan 26 ten-record groups when resetting all villager records",
    },
    {
        "offset": "0x7B266",
        "before": "93000000",
        "after": "FD000000",
        "purpose": "reserve three free physical slots before a three-child birth",
    },
    {
        "offset": "0x7B286",
        "before": "94000000",
        "after": "FE000000",
        "purpose": "reserve two free physical slots before a two-child birth",
    },
)
VV3_EXPANDED_CHIEF_CANDIDATE_ASSIGNMENT_REPAIR = {
    "offset": "0x5FB9C",
    "before": "94130000",
    "after": "9C0E0000",
    "purpose": (
        "restore the native record-relative 0xE9C displacement used to write "
        "the VV3 Tribal Chief candidate flag at record offset 0xE88"
    ),
}
VV3_EXPANDED_DETAIL_ROSTER_CLASS_SIZE = {
    "offset": "0x27A39",
    "before": "3C030000",
    "after": "E4040000",
}
VV3_EXPANDED_DETAIL_ROSTER_DISPLACEMENT_DELTA = 0x1A8
# Exact reviewed operands in the native VV3 Details-screen class.  The 150
# displacement sites move the original 0x260..0x338 tail behind the expanded
# 256-entry roster.  Keeping the complete table here makes every preimage
# independently guarded instead of applying a broad byte-pattern rewrite.
VV3_EXPANDED_DETAIL_ROSTER_DISPLACEMENTS = (
    (0x6CB03, 0x2BC, 0x464), (0x6CB22, 0x260, 0x408),
    (0x6CB81, 0x26C, 0x414), (0x6CB87, 0x270, 0x418),
    (0x6CB8D, 0x274, 0x41C), (0x6CB93, 0x278, 0x420),
    (0x6CB99, 0x27C, 0x424), (0x6CB9F, 0x280, 0x428),
    (0x6CBA5, 0x284, 0x42C), (0x6CBAB, 0x288, 0x430),
    (0x6CBB1, 0x28C, 0x434), (0x6CBB7, 0x290, 0x438),
    (0x6CBBD, 0x294, 0x43C), (0x6CBC3, 0x298, 0x440),
    (0x6CBC9, 0x29C, 0x444), (0x6CBCF, 0x2A0, 0x448),
    (0x6CBD5, 0x2A4, 0x44C), (0x6CBDB, 0x2A8, 0x450),
    (0x6CBE1, 0x2AC, 0x454), (0x6CBE7, 0x2B0, 0x458),
    (0x6CBED, 0x2B4, 0x45C), (0x6CBF3, 0x2B8, 0x460),
    (0x6CC03, 0x270, 0x418), (0x6CC09, 0x278, 0x420),
    (0x6CC0F, 0x280, 0x428), (0x6CC15, 0x288, 0x430),
    (0x6CC1B, 0x290, 0x438), (0x6CC21, 0x298, 0x440),
    (0x6CC37, 0x2BC, 0x464), (0x6CC41, 0x2C0, 0x468),
    (0x6CC4B, 0x2C4, 0x46C), (0x6CC55, 0x26C, 0x414),
    (0x6CC5F, 0x274, 0x41C), (0x6CC69, 0x27C, 0x424),
    (0x6CC73, 0x284, 0x42C), (0x6CC7D, 0x28C, 0x434),
    (0x6CC87, 0x294, 0x43C), (0x6CC91, 0x2AC, 0x454),
    (0x6CC9B, 0x2B0, 0x458), (0x6CCA1, 0x2B4, 0x45C),
    (0x6CCAB, 0x2B8, 0x460), (0x6CCB1, 0x29C, 0x444),
    (0x6CCB7, 0x2A0, 0x448), (0x6CCBD, 0x2A4, 0x44C),
    (0x6CCC7, 0x2A8, 0x450), (0x6CD16, 0x2D4, 0x47C),
    (0x6CD35, 0x2D4, 0x47C), (0x6CD8E, 0x2D8, 0x480),
    (0x6CDAD, 0x2D8, 0x480), (0x6CDF2, 0x2BC, 0x464),
    (0x6CE05, 0x2C8, 0x470), (0x6CE35, 0x2C8, 0x470),
    (0x6CE41, 0x2C8, 0x470), (0x6CE80, 0x2C4, 0x46C),
    (0x6CE99, 0x2D0, 0x478), (0x6CED4, 0x2C0, 0x468),
    (0x6CEEE, 0x2CC, 0x474), (0x6CF44, 0x2DC, 0x484),
    (0x6CF63, 0x2DC, 0x484), (0x6CFBB, 0x2E0, 0x488),
    (0x6CFDA, 0x2E0, 0x488), (0x6D032, 0x2E4, 0x48C),
    (0x6D051, 0x2E4, 0x48C), (0x6D0B0, 0x2E8, 0x490),
    (0x6D0CF, 0x2E8, 0x490), (0x6D122, 0x2EC, 0x494),
    (0x6D141, 0x2EC, 0x494), (0x6D19A, 0x2F0, 0x498),
    (0x6D1B9, 0x2F0, 0x498), (0x6D212, 0x2F4, 0x49C),
    (0x6D231, 0x2F4, 0x49C), (0x6D28A, 0x2F8, 0x4A0),
    (0x6D2A9, 0x2F8, 0x4A0), (0x6D302, 0x2FC, 0x4A4),
    (0x6D321, 0x2FC, 0x4A4), (0x6D37A, 0x300, 0x4A8),
    (0x6D399, 0x300, 0x4A8), (0x6D3F2, 0x304, 0x4AC),
    (0x6D411, 0x304, 0x4AC), (0x6D464, 0x308, 0x4B0),
    (0x6D483, 0x308, 0x4B0), (0x6D491, 0x308, 0x4B0),
    (0x6D4A0, 0x308, 0x4B0), (0x6D4F6, 0x30C, 0x4B4),
    (0x6D515, 0x30C, 0x4B4), (0x6D568, 0x310, 0x4B8),
    (0x6D587, 0x310, 0x4B8), (0x6D5E0, 0x314, 0x4BC),
    (0x6D5FF, 0x314, 0x4BC), (0x6D652, 0x318, 0x4C0),
    (0x6D671, 0x318, 0x4C0), (0x6D6CA, 0x31C, 0x4C4),
    (0x6D6E9, 0x31C, 0x4C4), (0x6D73C, 0x320, 0x4C8),
    (0x6D75B, 0x320, 0x4C8), (0x6D7B4, 0x324, 0x4CC),
    (0x6D7D3, 0x324, 0x4CC), (0x6D826, 0x328, 0x4D0),
    (0x6D845, 0x328, 0x4D0), (0x6D89E, 0x32C, 0x4D4),
    (0x6D8BD, 0x32C, 0x4D4), (0x6D910, 0x330, 0x4D8),
    (0x6D92F, 0x330, 0x4D8), (0x6D98F, 0x334, 0x4DC),
    (0x6D9AE, 0x334, 0x4DC), (0x6DA01, 0x338, 0x4E0),
    (0x6DA20, 0x338, 0x4E0), (0x6DA33, 0x264, 0x40C),
    (0x6DA39, 0x268, 0x410), (0x6DAEC, 0x310, 0x4B8),
    (0x6DB1C, 0x318, 0x4C0), (0x6DB74, 0x320, 0x4C8),
    (0x6DB8B, 0x328, 0x4D0), (0x6DBA2, 0x330, 0x4D8),
    (0x6DC44, 0x338, 0x4E0), (0x6DC83, 0x334, 0x4DC),
    (0x6DE7E, 0x264, 0x40C), (0x6DEA4, 0x264, 0x40C),
    (0x6DECE, 0x264, 0x40C), (0x6DEFF, 0x2EC, 0x494),
    (0x6E0E8, 0x26C, 0x414), (0x6E0F0, 0x274, 0x41C),
    (0x6E0F8, 0x270, 0x418), (0x6E100, 0x278, 0x420),
    (0x6E117, 0x264, 0x40C), (0x6E12A, 0x27C, 0x424),
    (0x6E132, 0x284, 0x42C), (0x6E13A, 0x280, 0x428),
    (0x6E142, 0x288, 0x430), (0x6E159, 0x264, 0x40C),
    (0x6E16E, 0x28C, 0x434), (0x6E190, 0x264, 0x40C),
    (0x6E1D9, 0x29C, 0x444), (0x6E237, 0x2AC, 0x454),
    (0x6E286, 0x260, 0x408), (0x6E2B1, 0x260, 0x408),
    (0x6E2BB, 0x260, 0x408), (0x6E2FA, 0x264, 0x40C),
    (0x6E362, 0x268, 0x410), (0x6E399, 0x260, 0x408),
    (0x6E3EE, 0x260, 0x408), (0x6E43F, 0x308, 0x4B0),
    (0x6E499, 0x308, 0x4B0), (0x6E50C, 0x308, 0x4B0),
    (0x6E549, 0x2BC, 0x464), (0x6E57B, 0x308, 0x4B0),
    (0x6E5C0, 0x2C4, 0x46C), (0x6E5F6, 0x260, 0x408),
    (0x6E614, 0x2C0, 0x468), (0x6E64D, 0x260, 0x408),
)
VV3_EXPANDED_DETAIL_ORIGINS_REPLAY_DISPLACEMENTS = (
    (0xA3335, 0x264, 0x40C),
    (0xA333B, 0x268, 0x410),
)
VV3_EXPANDED_DETAIL_ORIGINS_FEATURE_IDS = frozenset({
    "vv3_enable_origins_exclusive_features",
    "vv3_enable_origins_exclusive_features_full_mastery_candidate",
    "vv3_enable_origins_exclusive_features_running_candidate",
})
VV3_EXPANDED_FINAL_TIME_WARP_RESULTS = {
    "experimental_expanded_256": {
        "atomic_result": {
            "size": 843776,
            "sha256": "B49CC315AB750D535F3C547BC6E5FC40D63FAE8AEA1ACECE91C1E8D066E9C3E5",
            "checksum": "24160D00",
        },
        "statistics_result": {
            "size": 843776,
            "sha256": "F95E797E9C25081F2FDF6F21063FAD09CCAFF322129423C9C7784D3E09321E15",
            "checksum": "950C0D00",
        },
    },
    "experimental_expanded_256_progression": {
        "atomic_result": {
            "size": 843776,
            "sha256": "78479CDEE2C45123E11CC63AFCC260E336935982774CA923B7CCFD4DF0652F49",
            "checksum": "2E910D00",
        },
        "statistics_result": {
            "size": 843776,
            "sha256": "1CE1E7B794433EA60F99FE31BC5397AD02C2995CDCABFE67D7C901D516B27E77",
            "checksum": "9F870D00",
        },
    },
}
# Kept for compatibility with archival validators; there are no active
# Expanded-256 modes for this flag to enable.
EXPANDED_256_PUBLICATION_ENABLED = False


class PatcherError(RuntimeError):
    pass


def _reject_expanded_256_publication(patch_mode: str) -> None:
    """Reject public Expanded-256 publication before any input access."""
    if not EXPANDED_256_PUBLICATION_ENABLED and patch_mode in EXPANDED_PATCH_MODES:
        raise PatcherError(
            "Expanded-256 publication is disabled; use dry-run or static rendering only."
        )


_PUBLIC_PATCH_MODES = {"stock", "collection_progression", "immediate_fixed"}


def _validate_public_patch_mode(patch_mode: str) -> None:
    """Validate a public mode without loading catalogs or touching input paths."""
    if not isinstance(patch_mode, str) or patch_mode not in _PUBLIC_PATCH_MODES:
        raise PatcherError(f"Unknown patch mode: {patch_mode}")


@dataclass(frozen=True)
class Record:
    raw: dict[str, Any]

    def __getattr__(self, name: str) -> Any:
        try:
            return self.raw[name]
        except KeyError as exc:
            raise AttributeError(name) from exc


Build = Record
PatchMode = Record
FunPatch = Record


def _manifest() -> dict[str, Any]:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8-sig"))


def load_builds() -> list[Build]:
    return [Build(item) for item in _manifest()["games"]]


def load_patch_modes() -> list[PatchMode]:
    return [PatchMode(item) for item in _manifest()["patch_modes"]]


def _certified_vv3_running_records(
    active_base: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    running_candidate = json.loads(
        VV3_RUNNING_CANDIDATE_PATHS["running"].read_text(encoding="utf-8")
    )
    if not running_candidate.get("enabled", True):
        return active_base, None

    records: dict[str, dict[str, Any]] = {}
    for label, path in VV3_RUNNING_CANDIDATE_PATHS.items():
        payload = path.read_bytes()
        digest = source_text_sha256(payload)
        if digest != VV3_RUNNING_CERTIFIED_SHA256[label]:
            raise PatcherError(
                f"Certified VV3 Running {label} artifact hash mismatch: "
                f"expected {VV3_RUNNING_CERTIFIED_SHA256[label]}, got {digest}."
            )
        records[label] = json.loads(payload.decode("utf-8"))

    base = dict(records["base"])
    base.update(
        {
            "id": active_base["id"],
            "name": active_base["name"],
            "enabled": True,
            "certification_status": (
                "Corrected repeatable-action bytes specified by disassembly commit "
                "0095e605b3b488129c0623efd642e9352d8586c0; final emitted-artifact "
                "recertification required before enablement"
            ),
        }
    )
    running = dict(records["running"])
    running.update(
        {
            "id": "vv3_all_villagers_like_running",
            "name": "All Villagers Like Running",
            "enabled": True,
            "dependencies": [active_base["id"]],
            "description": (
                "Give Running preference ID 38 to every eligible active living "
                "VV3 villager with an empty Like slot for 1,000,000 tech points. "
                "Already-like and full-Like records remain unchanged; Running "
                "dislikes are removed only in the same atomic eligible mutation. "
                "This is a repeatable Buy action, never Remove; commands 7 and 8 "
                "remain unavailable."
            ),
            "evidence_status": (
                "corrective byte contract 0095e605b3b488129c0623efd642e9352d8586c0 "
                "implemented as a disabled candidate; final emitted-artifact "
                "recertification and runtime/player confirmation pending"
            ),
        }
    )
    return base, running


def _certified_vv3_full_mastery_records(
    active_base: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    if not VV3_FULL_MASTERY_ENABLED:
        return None

    records: dict[str, dict[str, Any]] = {}
    for label, path in VV3_FULL_MASTERY_CANDIDATE_PATHS.items():
        payload = path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest().upper() if label == "dll" else source_text_sha256(payload)
        expected = VV3_FULL_MASTERY_CERTIFIED_SHA256[label]
        if digest != expected:
            raise PatcherError(
                f"Certified VV3 Full Mastery {label} artifact hash mismatch: "
                f"expected {expected}, got {digest}."
            )
        if label != "dll":
            records[label] = json.loads(payload.decode("utf-8"))

    artifact = records["map"]
    stock = artifact["layouts"]["collection_progression"]
    actual = {
        "entry": stock["slot_map"]["installed"]["entry_sha256"],
        "slot": stock["installed_slot_sha256"],
        "page": stock["installed_page_sha256"],
    }
    for label, actual_digest in actual.items():
        expected = VV3_FULL_MASTERY_CERTIFIED_SHA256[label]
        if actual_digest != expected:
            raise PatcherError(
                f"Certified VV3 Full Mastery {label} artifact hash mismatch: "
                f"expected {expected}, got {actual_digest}."
            )
    if set(artifact["layouts"]) != {"collection_progression", "immediate_fixed"}:
        raise PatcherError(
            "Certified VV3 Full Mastery map unexpectedly contains non-stock layouts."
        )

    base = dict(records["base"])
    base.update(
        {
            "id": active_base["id"],
            "name": active_base["name"],
            "enabled": True,
            "certification_status": (
                "Existing command-7 bytes retain their prior certification; "
                "the command-5/resource containment composition awaits independent review"
            ),
        }
    )
    feature = dict(records["feature"])
    feature.update(
        {
            "id": "vv3_full_mastery_all_stage_a_candidate",
            "name": "Grant Full Mastery to All Villagers",
            "enabled": True,
            "dependencies": [active_base["id"]],
            "certification_status": (
                "Existing command-7 bytes retain their prior certification; "
                "stock modes only; containment composition awaits independent review"
            ),
        }
    )
    return base, feature


def _certified_vv3_individual_running_record(
    active_base: dict[str, Any],
    full_mastery_feature: dict[str, Any],
) -> dict[str, Any] | None:
    """Load the enabled selected-villager record only from pinned metadata."""

    manifest_path = VV3_INDIVIDUAL_RUNNING_CANDIDATE_PATHS["manifest"]
    map_path = VV3_INDIVIDUAL_RUNNING_CANDIDATE_PATHS["map"]
    manifest_bytes = manifest_path.read_bytes()
    manifest_digest = source_text_sha256(manifest_bytes)
    if manifest_digest != VV3_INDIVIDUAL_RUNNING_MANIFEST_SHA256:
        raise PatcherError(
            "VV3 individual Grant Running manifest bytes are not the certified record."
        )
    map_bytes = map_path.read_bytes()
    map_digest = source_text_sha256(map_bytes)
    if map_digest != VV3_INDIVIDUAL_RUNNING_MAP_SHA256:
        raise PatcherError(
            "VV3 individual Grant Running map bytes are not the certified record."
        )
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    artifact_map = json.loads(map_bytes.decode("utf-8"))
    if not manifest.get("enabled", True):
        # The historical candidate is retained only as immutable evidence.  Its
        # Likes-only helper cannot satisfy the current base-game slot
        # contract, so the loader must reject it before catalog/composition.
        revocation = manifest.get("revocation")
        if (
            manifest.get("id") != VV3_INDIVIDUAL_RUNNING_CANDIDATE_ID
            or manifest.get("game_id") != "vv3"
            or manifest.get("catalog_hidden") is not True
            or manifest.get("catalog_enabled") is not False
            or not isinstance(revocation, dict)
            or revocation.get("status") != "withdrawn"
            or revocation.get("superseded_by")
            != "vv3_individual_grant_running_revised_candidate"
            or not isinstance(revocation.get("reason"), str)
            or "Dislikes" not in revocation["reason"]
        ):
            raise PatcherError(
                "VV3 historical Grant Running revocation metadata is not fail-closed."
            )
        if (
            artifact_map.get("candidate_id") != VV3_INDIVIDUAL_RUNNING_CANDIDATE_ID
            or artifact_map.get("candidate_enabled") is not False
            or artifact_map.get("catalog_hidden") is not True
            or artifact_map.get("catalog_enabled") is not False
            or artifact_map.get("acceptance_status", "").startswith("WITHDRAWN") is not True
        ):
            raise PatcherError(
                "VV3 historical Grant Running map revocation metadata is not fail-closed."
            )
        return None
    if (
        manifest.get("id") != VV3_INDIVIDUAL_RUNNING_CANDIDATE_ID
        or manifest.get("game_id") != "vv3"
        or manifest.get("catalog_hidden") is not False
        or manifest.get("catalog_enabled") is not True
        or manifest.get("source_commit") != VV3_INDIVIDUAL_RUNNING_SOURCE_COMMIT
        or manifest.get("implementation_commit")
        != VV3_INDIVIDUAL_RUNNING_IMPLEMENTATION_COMMIT
        or manifest.get("runtime_player_status") != "pending"
        or manifest.get("supported_modes") != [
            "collection_progression",
            "immediate_fixed",
        ]
        or manifest.get("unsupported_patch_modes") != [
            "experimental_expanded_256",
            "experimental_expanded_256_progression",
        ]
        or manifest.get("dependencies") != [
            "vv3_full_mastery_all_stage_a_candidate"
        ]
        or not str(manifest.get("certification_status", "")).startswith(
            "D172 independent static GO;"
        )
    ):
        raise PatcherError(
            "VV3 individual Grant Running manifest enablement is not certified."
        )
    if (
        artifact_map.get("candidate_id") != VV3_INDIVIDUAL_RUNNING_CANDIDATE_ID
        or artifact_map.get("candidate_enabled") is not True
        or artifact_map.get("catalog_hidden") is not False
        or artifact_map.get("catalog_enabled") is not True
        or artifact_map.get("source_commit") != VV3_INDIVIDUAL_RUNNING_SOURCE_COMMIT
        or artifact_map.get("implementation_commit")
        != VV3_INDIVIDUAL_RUNNING_IMPLEMENTATION_COMMIT
        or artifact_map.get("acceptance_status") != VV3_INDIVIDUAL_RUNNING_ACCEPTANCE_STATUS
        or artifact_map.get("allowed_modes") != [
            "collection_progression",
            "immediate_fixed",
        ]
        or artifact_map.get("expanded_fail_closed") is not True
    ):
        raise PatcherError(
            "VV3 individual Grant Running map enablement is not certified."
        )
    rendered = artifact_map.get("rendered")
    if not isinstance(rendered, dict):
        raise PatcherError(
            "VV3 individual Grant Running rendered-mode metadata is missing."
        )
    for mode, expected_sha256 in VV3_INDIVIDUAL_RUNNING_RENDERED_SHA256.items():
        if rendered.get(mode, {}).get("sha256") != expected_sha256:
            raise PatcherError(
                f"VV3 individual Grant Running {mode} rendered identity is not certified."
            )
    for mode in EXPANDED_PATCH_MODES:
        if rendered.get(mode) != {
            "rejected": "VV3 individual Grant Running is stock-mode only; Expanded-256 is fail-closed."
        }:
            raise PatcherError(
                f"VV3 individual Grant Running Expanded mode {mode} is not fail-closed."
            )
    candidate = FunPatch(manifest)
    selected_ids = {
        active_base["id"],
        full_mastery_feature["id"],
        VV3_INDIVIDUAL_RUNNING_CANDIDATE_ID,
    }
    _validate_vv3_individual_running_candidate(
        candidate,
        selected_ids,
        "collection_progression",
    )
    return manifest


def _validate_vv3_individual_full_mastery_candidate() -> dict[str, Any] | None:
    """Validate the public stock-only VV3 selected-villager Full Mastery record."""
    manifest_path = VV3_INDIVIDUAL_FULL_MASTERY_CANDIDATE_PATHS["manifest"]
    map_path = VV3_INDIVIDUAL_FULL_MASTERY_CANDIDATE_PATHS["map"]
    if not manifest_path.is_file() or not map_path.is_file():
        return None
    manifest_bytes = manifest_path.read_bytes()
    map_bytes = map_path.read_bytes()
    if source_text_sha256(manifest_bytes) != VV3_INDIVIDUAL_FULL_MASTERY_MANIFEST_SHA256:
        raise PatcherError("VV3 individual Full Mastery manifest source-text hash mismatch.")
    if source_text_sha256(map_bytes) != VV3_INDIVIDUAL_FULL_MASTERY_MAP_SHA256:
        raise PatcherError("VV3 individual Full Mastery map source-text hash mismatch.")
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    artifact_map = json.loads(map_bytes.decode("utf-8"))
    if (
        manifest.get("id") != VV3_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID
        or manifest.get("game_id") != "vv3"
        or manifest.get("enabled") is not True
        or manifest.get("catalog_hidden") is not False
        or manifest.get("catalog_enabled") is not True
        or manifest.get("runtime_player_status") != "pending live player confirmation"
        or manifest.get("supported_modes") != ["collection_progression", "immediate_fixed"]
        or set(manifest.get("unsupported_patch_modes", ())) != EXPANDED_PATCH_MODES
        or manifest.get("dependencies") != ["vv3_full_mastery_all_stage_a_candidate"]
    ):
        raise PatcherError("VV3 individual Full Mastery metadata is not public/stock-only.")
    tx_contract = manifest.get("transaction", {})
    if tx_contract.get("accept_result") != 1 or tx_contract.get("cancel_results") != [0, 2]:
        raise PatcherError("VV3 individual Full Mastery MessageBox acceptance must be IDOK=1 only.")
    expected_companion = {
        "source": "data/candidates/VVFP VV3 Safe Upgrades.dll",
        "destination": "VVFP VV3 Full Mastery Candidate.dll",
        "sha256": "5E4DAAC445ABAF654AFB3D36844E6F3DE951C2EBC05E52690C52BD68A263B612",
        "size": 298496,
        "preimage_sha256": "A99584788F1726AF2DFDAE83BC9F42DE82DBD2DBA6E1ECD56222D2BDACB47681",
        "restore_source": "data/candidates/VVFP VV3 Safe Upgrade Foundation.dll",
        "restore_sha256": "A99584788F1726AF2DFDAE83BC9F42DE82DBD2DBA6E1ECD56222D2BDACB47681",
    }
    if manifest.get("companion_files") != [expected_companion]:
        raise PatcherError("VV3 individual Full Mastery companion ownership is not certified.")
    companion_path = ROOT / expected_companion["source"]
    if not companion_path.is_file() or companion_path.stat().st_size != expected_companion["size"] or hashlib.sha256(companion_path.read_bytes()).hexdigest().upper() != expected_companion["sha256"]:
        raise PatcherError("VV3 individual Full Mastery companion source hash mismatch.")
    restore_path = ROOT / expected_companion["restore_source"]
    if not restore_path.is_file() or restore_path.stat().st_size != expected_companion["size"] or hashlib.sha256(restore_path.read_bytes()).hexdigest().upper() != expected_companion["restore_sha256"]:
        raise PatcherError("VV3 individual Full Mastery companion parent hash mismatch.")
    chain = manifest.get("base_chain", {})
    if chain.get("collection_progression_parent_sha256") != VV3_INDIVIDUAL_FULL_MASTERY_PARENT_SHA256["collection_progression"] or chain.get("immediate_fixed_parent_sha256") != VV3_INDIVIDUAL_FULL_MASTERY_PARENT_SHA256["immediate_fixed"]:
        raise PatcherError("VV3 individual Full Mastery parent hashes are not certified.")
    patches = manifest.get("patches")
    if not isinstance(patches, list) or len(patches) != 1 or patches[0].get("offset") != "0xA38C3" or patches[0].get("before") != "E926010000" or patches[0].get("after") != "E938C72300":
        raise PatcherError("VV3 individual Full Mastery command dispatcher guard is not certified.")
    tx = manifest.get("pe_append_transaction", {})
    layouts = tx.get("layouts")
    if tx.get("append_source") != "generated:vv3_individual_full_mastery_page" or tx.get("page_sha256") != VV3_INDIVIDUAL_FULL_MASTERY_PAGE_SHA256 or not isinstance(layouts, dict) or set(layouts) != {"collection_progression", "immediate_fixed"}:
        raise PatcherError("VV3 individual Full Mastery append source/layout metadata is not certified.")
    for mode, layout in layouts.items():
        if not isinstance(layout, dict) or int(layout.get("original_file_size", "-1"), 0) != 0xCC000 or int(layout.get("append_offset", "-1"), 0) != 0xCC000 or layout.get("append_source") != "generated:vv3_individual_full_mastery_page" or int(layout.get("append_length", "-1"), 0) != 0x1000 or layout.get("page_sha256") != VV3_INDIVIDUAL_FULL_MASTERY_PAGE_SHA256 or len(layout.get("header_patches", [])) != 3:
            raise PatcherError(f"VV3 individual Full Mastery {mode} append layout is not certified.")
        rendered = manifest.get("rendered_modes", {}).get(mode, {})
        if rendered.get("candidate_sha256") != VV3_INDIVIDUAL_FULL_MASTERY_OUTPUT_SHA256[mode] or rendered.get("size") != 0xCD000:
            raise PatcherError(f"VV3 individual Full Mastery {mode} rendered identity is not certified.")
        patches = layout.get("header_patches")
        if patches[0].get("offset") != "0x10E" or patches[0].get("before") != "0600" or patches[0].get("after") != "0700" or patches[1].get("offset") != "0x158" or patches[1].get("before") != "00002E00" or patches[1].get("after") != "00102E00" or patches[2].get("offset") != "0x2F0" or len(bytes.fromhex(patches[2].get("before", ""))) != 40 or len(bytes.fromhex(patches[2].get("after", ""))) != 40:
            raise PatcherError("VV3 individual Full Mastery section/header guards are not certified.")
    if artifact_map.get("candidate_id") != VV3_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID or artifact_map.get("enabled") is not True or artifact_map.get("catalog_hidden") is not False or artifact_map.get("catalog_enabled") is not True or artifact_map.get("rendered_modes") != manifest.get("rendered_modes") or artifact_map.get("dispatcher", {}).get("abi") != "cmp ebx,1; jne 0x4A39EE; call 0x6E0100; jmp 0x4A37D6":
        raise PatcherError("VV3 individual Full Mastery map publication/dispatcher metadata drifted.")
    return manifest


def load_hidden_vv3_individual_full_mastery_candidate() -> FunPatch:
    """Compatibility accessor for the now-public certified VV3 child record."""
    manifest = _validate_vv3_individual_full_mastery_candidate()
    if manifest is None:
        raise PatcherError("VV3 individual Full Mastery candidate metadata is unavailable.")
    return FunPatch(manifest)


def _certified_vv2_individual_full_mastery_record() -> dict[str, Any] | None:
    """Validate the public stock-only selected-villager overlay fail closed."""
    manifest_path = VV2_INDIVIDUAL_FULL_MASTERY_CANDIDATE_PATHS["manifest"]
    map_path = VV2_INDIVIDUAL_FULL_MASTERY_CANDIDATE_PATHS["map"]
    manifest_bytes = manifest_path.read_bytes()
    map_bytes = map_path.read_bytes()
    if source_text_sha256(manifest_bytes) != VV2_INDIVIDUAL_FULL_MASTERY_MANIFEST_SHA256:
        raise PatcherError("VV2 selected Full Mastery manifest bytes are not certified.")
    if source_text_sha256(map_bytes) != VV2_INDIVIDUAL_FULL_MASTERY_MAP_SHA256:
        raise PatcherError("VV2 selected Full Mastery map bytes are not certified.")
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    artifact_map = json.loads(map_bytes.decode("utf-8"))
    if not manifest.get("enabled", False):
        return None
    if (
        manifest.get("id") != VV2_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID
        or manifest.get("game_id") != "vv2"
        or manifest.get("catalog_hidden") is not False
        or manifest.get("catalog_enabled") is not True
        or manifest.get("runtime_player_status") != "pending"
        or manifest.get("dependencies") != ["vv2_full_mastery_all_stage_a_candidate"]
        or manifest.get("companion_files") != []
        or manifest.get("supported_modes") != ["collection_progression", "immediate_fixed"]
        or set(manifest.get("rejected_modes", ())) != EXPANDED_PATCH_MODES
    ):
        raise PatcherError("VV2 selected Full Mastery catalog/mode metadata is invalid.")
    contract = manifest.get("transaction_contract", {})
    if (
        contract.get("detail_event") != 8
        or contract.get("button_id") != 6
        or contract.get("price") != 100_000
        or contract.get("target") != 100
        or contract.get("ownership") is not None
        or contract.get("eligibility_before_skills")
        != ["byte +0x30 != 0", "signed dword +0x52C > 0", "byte +0x558 == 0"]
        or "sub_445430" not in str(contract.get("native_skill_writer"))
        or "sub_44D4C0" not in str(contract.get("native_evaluator"))
        or "sub_426290" not in str(contract.get("native_tech_writer"))
    ):
        raise PatcherError("VV2 selected Full Mastery transaction contract is invalid.")
    parent_chain = manifest.get("parent_chain", {})
    if (
        parent_chain.get("stock_sha256") != VV2_FULL_MASTERY_CERTIFIED_SHA256["source"]
        or parent_chain.get("parent_manifest_source_text_sha256") != VV2_FULL_MASTERY_MANIFEST_SHA256
        or parent_chain.get("parent_map_source_text_sha256") != VV2_FULL_MASTERY_MAP_SHA256
        or parent_chain.get("parent_dll_sha256") != VV2_FULL_MASTERY_CERTIFIED_SHA256["dll"]
        or parent_chain.get("parent_current_rendered_sha256")
        != VV2_INDIVIDUAL_FULL_MASTERY_CURRENT_PARENT_SHA256
        or parent_chain.get("current_baseline_sha256")
        != VV2_INDIVIDUAL_FULL_MASTERY_CURRENT_BASELINE_SHA256
        or parent_chain.get("parent_static_acceptance_sha256")
        != {
            mode: details["candidate_sha256"]
            for mode, details in VV2_FULL_MASTERY_STATIC_ACCEPTANCE["rendered_candidates"].items()
        }
    ):
        raise PatcherError("VV2 selected Full Mastery parent chain is invalid.")
    parent_drift = parent_chain.get("parent_render_drift", {})
    if parent_drift != {
        "classification": "one automatic:safety cave replacement plus the deterministic PE checksum; no parent-owned hook, command-7, section, or DLL byte changed",
        "commit": "f9e5fd90bc998361b58c9c4849800dbd8cda6764",
        "commit_subject": "Fix VV2 event allocation context",
        "owner": "automatic:safety",
        "raw_offset": "0x73D00",
        "current_length": 47,
        "accepted_payload_length": 27,
        "accepted_payload_hex": "51E85A1BFBFF3D00010000597D05E96DB8FDFFB8FFFFFFFFC21400",
        "accepted_zero_tail_length": 20,
        "current_payload_hex": "518B8DA450000085C9741B83B9A4050300007412E8471BFBFF3D00010000597306E95AB8FDFF59B8FFFFFFFFC21400",
        "checksum_raw_offset": "0x148",
        "accepted_checksums": {
            "collection_progression": "0x000B77C9",
            "immediate_fixed": "0x000B62B9",
        },
        "current_checksums": {
            "collection_progression": "0x000BA721",
            "immediate_fixed": "0x000B9211",
        },
        "reconstruction": "replace the 47-byte current cave with the 27-byte accepted payload plus 20 zeros, then recompute the PE checksum; both frozen parent hashes reproduce exactly",
    }:
        raise PatcherError("VV2 selected Full Mastery parent render drift classification is invalid.")
    patches = manifest.get("patches")
    expected_patches = (
        (0x67624, "8B4C242088", "E917CC0400", 5),
        (0x67720, "837C240408", "E9DBCA0400", 5),
        (0xB2200, None, None, 34),
        (0xB2240, None, None, 110),
        (0xB2300, None, None, 1552),
        (0xB2D00, None, None, 762),
    )
    if not isinstance(patches, list) or len(patches) != len(expected_patches):
        raise PatcherError("VV2 selected Full Mastery patch count is invalid.")
    emitted = manifest.get("emitted", {})
    labels = ("detail_handler", "detail_constructor", "helper", "strings")
    for index, (offset, exact_before, exact_after, length) in enumerate(expected_patches):
        patch = patches[index]
        try:
            before = bytes.fromhex(patch["before"])
            after = bytes.fromhex(patch["after"])
        except (KeyError, TypeError, ValueError) as exc:
            raise PatcherError("VV2 selected Full Mastery patch bytes are malformed.") from exc
        if (
            int(patch.get("offset", "-1"), 0) != offset
            or len(before) != length
            or len(after) != length
            or (exact_before is not None and patch.get("before") != exact_before)
            or (exact_after is not None and patch.get("after") != exact_after)
            or (index >= 2 and any(before))
        ):
            raise PatcherError(f"VV2 selected Full Mastery patch 0x{offset:X} is invalid.")
        if index >= 2:
            label = labels[index - 2]
            item = emitted.get(label, {})
            if (
                item.get("raw") != f"0x{offset:X}"
                or item.get("length") != length
                or item.get("sha256") != VV2_INDIVIDUAL_FULL_MASTERY_EMITTED_SHA256[label]
                or hashlib.sha256(after).hexdigest().upper()
                != VV2_INDIVIDUAL_FULL_MASTERY_EMITTED_SHA256[label]
            ):
                raise PatcherError(f"VV2 selected Full Mastery {label} bytes are invalid.")
    rendered_modes = manifest.get("rendered_modes", {})
    for mode in ("collection_progression", "immediate_fixed"):
        rendered = rendered_modes.get(mode, {})
        if (
            rendered.get("current_baseline_sha256")
            != VV2_INDIVIDUAL_FULL_MASTERY_CURRENT_BASELINE_SHA256[mode]
            or rendered.get("uninstall_target_sha256")
            != VV2_INDIVIDUAL_FULL_MASTERY_CURRENT_PARENT_SHA256[mode]
            or rendered.get("parent_uninstall_target_sha256")
            != VV2_INDIVIDUAL_FULL_MASTERY_CURRENT_BASELINE_SHA256[mode]
            or rendered.get("parent_sha256")
            != VV2_INDIVIDUAL_FULL_MASTERY_CURRENT_PARENT_SHA256[mode]
            or rendered.get("candidate_sha256")
            != VV2_INDIVIDUAL_FULL_MASTERY_OUTPUT_SHA256[mode]
            or rendered.get("size") != 733_184
        ):
            raise PatcherError(f"VV2 selected Full Mastery {mode} identity is invalid.")
    if (
        artifact_map.get("candidate_id") != VV2_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID
        or artifact_map.get("enabled") is not True
        or artifact_map.get("catalog_hidden") is not False
        or artifact_map.get("catalog_enabled") is not True
        or artifact_map.get("dependencies") != ["vv2_full_mastery_all_stage_a_candidate"]
        or artifact_map.get("parent_chain") != parent_chain
        or artifact_map.get("static_evidence") != manifest.get("static_evidence")
        or artifact_map.get("emitted") != emitted
        or artifact_map.get("transaction_contract") != contract
        or artifact_map.get("rendered_modes") != rendered_modes
    ):
        raise PatcherError("VV2 selected Full Mastery map is not bound to the manifest.")
    return manifest


def _certified_vv4_full_mastery_records(
    active_base: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    base = json.loads(VV4_FULL_MASTERY_CANDIDATE_PATHS["base"].read_text(encoding="utf-8"))
    feature = json.loads(
        VV4_FULL_MASTERY_CANDIDATE_PATHS["feature"].read_text(encoding="utf-8")
    )
    if not base.get("enabled", True) or not feature.get("enabled", True):
        return None
    artifact = json.loads(
        VV4_FULL_MASTERY_CANDIDATE_PATHS["map"].read_text(encoding="utf-8")
    )
    gate = artifact.get("ui_asset_gate")
    if not isinstance(gate, dict):
        raise PatcherError("VV4 Full Mastery UI asset gate is missing; refusing enablement.")
    legacy_gate_keys = sorted(VV4_FULL_MASTERY_LEGACY_ASSET_KEYS.intersection(gate))
    if legacy_gate_keys:
        raise PatcherError(
            "VV4 Full Mastery legacy custom-asset metadata is forbidden: "
            + ", ".join(legacy_gate_keys)
        )
    if gate.get("status") != "independent metadata recertification GO":
        raise PatcherError(
            "VV4 Full Mastery UI asset gate is not independently recertified; "
            "refusing enablement."
        )
    if gate.get("runtime_source") != r"native cached VV4 Images\btn_trophies.png" or gate.get("ordinal") != "0x8C":
        raise PatcherError("VV4 Full Mastery native ordinal asset identity is invalid.")
    if gate.get("custom_runtime_companion") is not None:
        raise PatcherError("VV4 Full Mastery custom runtime asset must be absent.")
    if gate.get("dimensions") != [100, 39] or gate.get("bounds_half_open") != [72, 4, 172, 43]:
        raise PatcherError("VV4 Full Mastery native asset dimensions/bounds are invalid.")
    if gate.get("factory") != "sub_401C20" or gate.get("add_child") != "sub_40C190":
        raise PatcherError("VV4 Full Mastery UI asset factory/ownership gate is invalid.")
    if gate.get("local") != [72, 4]:
        raise PatcherError("VV4 Full Mastery UI asset geometry gate is invalid.")
    if gate.get("events") != {"tech": 13, "detail": 2}:
        raise PatcherError("VV4 Full Mastery UI asset event gate is invalid.")
    runtime_guard = gate.get("runtime_wrapper_contract")
    if not isinstance(runtime_guard, dict):
        raise PatcherError(
            "VV4 Full Mastery runtime wrapper contract is missing; refusing enablement."
        )
    if runtime_guard.get("nonnull_outer_and_inner") != {"attach": True, "tech_slot": "this+0x74"}:
        raise PatcherError("VV4 Full Mastery nonnull ownership contract is invalid.")
    if runtime_guard.get("null_outer") != {"attach": False, "tech_slot": None}:
        raise PatcherError("VV4 Full Mastery null-wrapper contract is invalid.")
    if runtime_guard.get("null_inner") != {
        "attach": False,
        "scalar_destroy_flag": 1,
        "tech_slot": None,
    }:
        raise PatcherError("VV4 Full Mastery incomplete-wrapper cleanup contract is invalid.")
    if runtime_guard.get("runtime_dimension_accessors") != (
        "none; wrapper vtable +0x0C/+0x10 are not image dimensions"
    ):
        raise PatcherError("VV4 Full Mastery runtime dimension accessor calls are forbidden.")
    static_asset = runtime_guard.get("static_asset_contract")
    if isinstance(static_asset, dict):
        legacy_static_keys = sorted(
            VV4_FULL_MASTERY_LEGACY_STATIC_ASSET_KEYS.intersection(static_asset)
        )
        if legacy_static_keys:
            raise PatcherError(
                "VV4 Full Mastery legacy static custom-asset metadata is forbidden: "
                + ", ".join(legacy_static_keys)
            )
    if static_asset != {"ordinal": "0x8C", "asset": "btn_trophies.png", "dimensions": [100, 39], "bounds_half_open": [72, 4, 172, 43], "ownership": "borrowed native cache"}:
        raise PatcherError("VV4 Full Mastery native cached asset contract is invalid.")
    tech_wrapper = gate.get("tech_wrapper")
    if not isinstance(tech_wrapper, dict) or tech_wrapper.get("helper_length") != 34:
        raise PatcherError("VV4 Full Mastery Tech destructor helper length guard is invalid.")
    if tech_wrapper.get("ecx_restore") != "mov ecx, ebx":
        raise PatcherError("VV4 Full Mastery Tech destructor ECX restore guard is invalid.")
    forbidden = set(gate.get("forbidden_helpers", []))
    if forbidden != {"sub_40D8A0"}:
        raise PatcherError("VV4 Full Mastery UI asset helper exclusion gate is incomplete.")
    overlay = artifact.get("candidate_ui_payload", {}).get("text_overlay")
    if overlay != {"text": "Upgrades", "setter": "sub_401600", "style": "sub_401630", "tech_colors": ["0x4BEEE0", "0x4BEEE4", "0x4BEEE8"], "detail_colors": ["0x4BF538", "0x4BF53C", "0x4BF540"]}:
        raise PatcherError("VV4 Full Mastery native text overlay contract is invalid.")
    recertification = artifact.get("independent_recertification")
    if not isinstance(recertification, dict):
        raise PatcherError("VV4 Full Mastery D19 recertification evidence is missing.")
    if (
        recertification.get("status") != "independent payload recertification GO"
        or recertification.get("review") != "D19"
        or recertification.get("commit") != VV4_FULL_MASTERY_D19_COMMIT
        or recertification.get("scope") != "VV4 Full Mastery stock-mode candidate only; Expanded-256 ON HOLD/fail-closed"
    ):
        raise PatcherError("VV4 Full Mastery independent recertification scope/status is invalid.")
    metadata_recertification = artifact.get("metadata_recertification")
    if metadata_recertification != {
        "review": "D21",
        "status": "independent metadata recertification GO",
        "commit": VV4_FULL_MASTERY_D21_COMMIT,
        "scope": "VV4 Full Mastery metadata/validator enablement for stock mode only; Expanded-256 ON HOLD/fail-closed",
    }:
        raise PatcherError("VV4 Full Mastery D21 metadata recertification is invalid.")
    ui_payload = artifact.get("candidate_ui_payload")
    if not isinstance(ui_payload, dict):
        raise PatcherError("VV4 Full Mastery candidate UI payload evidence is missing.")
    ui_hashes: dict[str, Any] = {}
    for label, section_name in (
        ("native_factory", "native_factory"),
        ("helper", "destructor_helper"),
        ("tech_constructor", "tech_constructor"),
        ("detail_constructor", "detail_constructor"),
    ):
        section = ui_payload.get(section_name)
        if not isinstance(section, dict) or not isinstance(section.get("sha256"), str):
            raise PatcherError("VV4 Full Mastery UI constructor/helper hashes are missing.")
        ui_hashes[label] = section["sha256"]
    if any(ui_hashes[label] != VV4_FULL_MASTERY_D19_HASHES[label] for label in ui_hashes):
        raise PatcherError("VV4 Full Mastery D19 UI byte hash is invalid.")
    recert_hashes = recertification.get("hashes")
    if not isinstance(recert_hashes, dict) or any(
        recert_hashes.get(label) != value
        for label, value in ui_hashes.items()
    ):
        raise PatcherError("VV4 Full Mastery recertification does not cover current UI bytes.")
    if not isinstance(artifact.get("acceptance_commit"), str):
        raise PatcherError("VV4 Full Mastery acceptance commit is missing.")
    cure_patch = None
    for item in base.get("patches", []):
        if not isinstance(item, dict):
            continue
        try:
            if int(item.get("offset", "-1"), 0) == 0xCC004:
                cure_patch = item
                break
        except (TypeError, ValueError):
            continue
    try:
        cure_hash = hashlib.sha256(bytes.fromhex(cure_patch["after"])).hexdigest().upper() if isinstance(cure_patch, dict) else ""
    except (KeyError, TypeError, ValueError):
        cure_hash = ""
    if cure_hash != VV4_FULL_MASTERY_D19_HASHES["cure"]:
        raise PatcherError("VV4 Full Mastery Cure payload hash is not the frozen value.")
    if artifact.get("ui_asset_gate", {}).get("scope") != "stock-mode only; Expanded-256 remains ON HOLD/fail-closed":
        raise PatcherError("VV4 Full Mastery UI asset scope is not stock-only fail-closed.")
    containment = artifact.get("cure_containment")
    if not isinstance(containment, dict):
        raise PatcherError("VV4 Full Mastery Cure containment evidence is missing.")
    if containment.get("dispatch", {}).get("command") != 5:
        raise PatcherError("VV4 Full Mastery Cure command-5 containment is invalid.")
    if containment.get("dispatch", {}).get("after_opcode") != "77":
        raise PatcherError("VV4 Full Mastery Cure command-5 no-charge guard is invalid.")
    if containment.get("dispatch", {}).get("forbidden_target_reachable") is not False:
        raise PatcherError("VV4 Full Mastery Cure forbidden target is not fail-closed.")
    if containment.get("public_row", {}).get("selectable") is not False:
        raise PatcherError("VV4 Full Mastery Cure public row is still selectable.")
    if containment.get("payload_sha256") != VV4_FULL_MASTERY_D19_HASHES["cure"]:
        raise PatcherError("VV4 Full Mastery Cure payload was changed.")
    stock = artifact["layouts"]["collection_progression"]
    expanded = artifact["layouts"]["experimental_expanded_256"]
    actual = {
        "entry": stock["slot_map"]["installed"]["entry_sha256"],
        "walker": stock["slot_map"]["installed"]["walker_sha256"],
        "confirmation": stock["slot_map"]["installed"]["confirmation_sha256"],
        "stock_page": stock["installed_page_sha256"],
        "expanded_page": expanded["installed_page_sha256"],
        "dll": hashlib.sha256(
            VV4_FULL_MASTERY_CANDIDATE_PATHS["dll"].read_bytes()
        ).hexdigest().upper(),
    }
    for label, expected in VV4_FULL_MASTERY_CERTIFIED_SHA256.items():
        if actual[label] != expected:
            raise PatcherError(
                f"Certified VV4 Full Mastery {label} artifact hash mismatch: "
                f"expected {expected}, got {actual[label]}."
            )
    if stock.get("legacy_command7_slot_sha256") != VV4_FULL_MASTERY_D19_HASHES["command7_slot"]:
        raise PatcherError("Certified VV4 legacy command-7 slot hash mismatch.")
    base = dict(base)
    base.update(
        {"id": active_base["id"], "name": active_base["name"], "enabled": True}
    )
    feature = dict(feature)
    feature.update(
        {
            "id": "vv4_full_mastery_all_stage_a_candidate",
            "name": "Grant Full Mastery to All Villagers",
            "enabled": True,
            "dependencies": [active_base["id"]],
        }
    )
    return base, feature


def _certified_vv4_full_heal_record(
    active_base: dict[str, Any],
    mastery_feature: dict[str, Any],
) -> dict[str, Any] | None:
    """Validate the disabled VV4 Full Heal contract before future output.

    The candidate is intentionally not part of the public catalog yet.  Once
    its exact stock hook and `.vv4hc` page receive independent recertification,
    this gate is the only place that may admit it into a VV4 composition.
    """

    manifest_path = VV4_FULL_HEAL_CANDIDATE_PATHS["manifest"]
    map_path = VV4_FULL_HEAL_CANDIDATE_PATHS["map"]
    if not manifest_path.is_file() or not map_path.is_file():
        return None
    manifest_bytes = manifest_path.read_bytes()
    map_bytes = map_path.read_bytes()
    try:
        manifest = json.loads(manifest_bytes.decode("utf-8-sig"))
        artifact_map = json.loads(map_bytes.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PatcherError("VV4 Full Heal candidate manifest/map is malformed.") from exc
    disabled_manifest = (
        manifest.get("id") == VV4_FULL_HEAL_CANDIDATE_ID
        and manifest.get("enabled") is False
        and manifest.get("catalog_hidden") is True
        and manifest.get("catalog_enabled") is False
    )
    disabled_map = (
        artifact_map.get("candidate_id") == VV4_FULL_HEAL_CANDIDATE_ID
        and artifact_map.get("candidate_enabled") is False
        and artifact_map.get("catalog_hidden") is True
        and artifact_map.get("catalog_enabled") is False
    )
    if disabled_manifest and disabled_map:
        return None
    if disabled_manifest != disabled_map:
        raise PatcherError("VV4 Full Heal disabled/catalog-hidden records disagree.")
    if source_text_sha256(manifest_bytes) != VV4_FULL_HEAL_MANIFEST_SHA256 or source_text_sha256(map_bytes) != VV4_FULL_HEAL_MAP_SHA256:
        raise PatcherError("VV4 Full Heal enabled candidate manifest/map raw bytes are not pinned.")
    manifest_proof = manifest.get("lineage_proof", {})
    map_proof = artifact_map.get("lineage_proof", {})
    if (manifest_proof.get("protected_range_end_inclusive") is not VV4_FULL_HEAL_PROTECTED_RANGE_END_INCLUSIVE
            or map_proof.get("protected_range_end_inclusive") is not VV4_FULL_HEAL_PROTECTED_RANGE_END_INCLUSIVE):
        raise PatcherError("VV4 Full Heal protected-range endpoint convention is invalid.")
    if any("raw_end_exclusive" not in item
           for proof in (manifest_proof, map_proof)
           for item in proof.get("allowed_diff_ranges", [])):
        raise PatcherError("VV4 Full Heal allowed-difference endpoints must be exclusive.")
    if manifest.get("enabled") is not True or artifact_map.get("candidate_enabled") is not True:
        raise PatcherError("VV4 Full Heal candidate state is neither strictly disabled nor enabled.")
    if manifest.get("catalog_hidden") is not False or manifest.get("catalog_enabled") is not True:
        raise PatcherError("VV4 Full Heal candidate must be explicitly catalog-visible when enabled.")
    if manifest.get("id") != VV4_FULL_HEAL_CANDIDATE_ID or artifact_map.get("candidate_id") != VV4_FULL_HEAL_CANDIDATE_ID:
        raise PatcherError("VV4 Full Heal candidate identity is invalid.")
    expected_vv4_full_heal_dependencies = list(VV4_FULL_HEAL_PARENT_DEPENDENCIES)
    if active_base["id"] != expected_vv4_full_heal_dependencies[1] or mastery_feature["id"] != expected_vv4_full_heal_dependencies[2]:
        raise PatcherError("VV4 Full Heal parent IDs are not the current loader identities.")
    if manifest.get("dependencies") != expected_vv4_full_heal_dependencies:
        raise PatcherError("VV4 Full Heal requires the current VV4 Full Mastery parent chain.")
    if artifact_map.get("dependencies") != expected_vv4_full_heal_dependencies:
        raise PatcherError("VV4 Full Heal map dependency identity is not current.")
    parent_composition = manifest.get("parent_composition", {})
    map_parent_composition = artifact_map.get("parent_composition", {})
    expected_composition = {
        "ids": expected_vv4_full_heal_dependencies,
        "order": expected_vv4_full_heal_dependencies,
        "collection_sha256": VV4_FULL_HEAL_PARENT_COLLECTION_SHA256,
        "immediate_sha256": VV4_FULL_HEAL_PARENT_IMMEDIATE_SHA256,
    }
    if parent_composition != expected_composition or map_parent_composition != expected_composition:
        raise PatcherError("VV4 Full Heal parent composition is not the current complete loader chain.")
    expected_rendered_modes = {
        "collection_progression": {"parent_sha256": VV4_FULL_HEAL_PARENT_COLLECTION_SHA256, "candidate_sha256": VV4_FULL_HEAL_CANDIDATE_EXE_HASHES["collection_progression"], "size": 942080},
        "immediate_fixed": {"parent_sha256": VV4_FULL_HEAL_PARENT_IMMEDIATE_SHA256, "candidate_sha256": VV4_FULL_HEAL_CANDIDATE_EXE_HASHES["immediate_fixed"], "size": 942080},
    }
    if manifest.get("rendered_modes") != expected_rendered_modes or artifact_map.get("rendered_modes") != expected_rendered_modes:
        raise PatcherError("VV4 Full Heal rendered parent/candidate identities are not pinned.")
    if manifest.get("supported_modes") != ["collection_progression", "immediate_fixed"] or set(manifest.get("rejected_modes", ())) != EXPANDED_PATCH_MODES:
        raise PatcherError("VV4 Full Heal mode gate is invalid.")
    if manifest.get("source", {}).get("stock_sha256") != VV4_FULL_HEAL_STOCK_SHA256 or artifact_map.get("source", {}).get("sha256") != VV4_FULL_HEAL_STOCK_SHA256:
        raise PatcherError("VV4 Full Heal stock fingerprint is invalid.")
    if manifest.get("source", {}).get("parent_vv4fm_page_sha256") != VV4_FULL_HEAL_PARENT_PAGE_SHA256:
        raise PatcherError("VV4 Full Heal Full Mastery page parent is invalid.")
    if manifest.get("source", {}).get("parent_dll_sha256") != VV4_FULL_HEAL_PARENT_DLL_SHA256:
        raise PatcherError("VV4 Full Heal companion parent is invalid.")
    transaction = manifest.get("transaction", {})
    if transaction != {
        "command": 5,
        "price": 30000,
        "action": "Buy",
        "repeatable": True,
        "ownership": None,
        "remove": False,
        "physical_bound": 150,
        "enumeration": VV4_FULL_HEAL_ENUMERATION,
        "dry_run_before_warning_or_charge": True,
        "confirmation_counts": ["predicted_sick", "predicted_partial_health"],
        "success_counts": ["actual_sick_cured", "actual_partial_health_restored"],
        "deduction": {"receiver": "0x4D6F88", "push_amount": -30000, "call": "0x41E300", "ret": 4, "calls": 1, "only_after_postverify": True},
        "people_cured": {"receiver": "0x4D6DF0", "increment": 1, "only_after_verified_sickness_clear": True},
    }:
        raise PatcherError("VV4 Full Heal transaction contract is not immutable.")
    if transaction.get("people_cured") != {"receiver": "0x4D6DF0", "increment": 1, "only_after_verified_sickness_clear": True}:
        raise PatcherError("VV4 Full Heal People Cured identity is not immutable.")
    hook = manifest.get("hook", {})
    if (hook.get("owned_ranges") != artifact_map.get("hook", {}).get("ranges")
            or hook.get("hook_length") != 5
            or hook.get("hook_before_parent") != "E941FEFFFF"
            or hook.get("hook_preserved_suffix") != "724C"
            or hook.get("hook_after") != "E9EC792B00"
            or hook.get("shim_bytes") != "83F8050F84F7000000E94784D4FF"
            or hook.get("shim_sha256") != "89A2E84C47D3130915A7830F48EC839C186A8BBABF7584681A83A4770582A370"
            or hook.get("helper_length") != 2053
            or hook.get("helper_sha256") != "F4271D44AB481D1441EA7D8D297AC346FCF0F2840EE9869B90EE1E875A4B403F"
            or hook.get("page_sha256") != "EC7E987845C3081C435CED913CCEE951CC67B0E766FAAB363D313D0B5874A739"
            or hook.get("strings_sha256") != "44CB71162F5F5298E8A6AB309D874EDD20D3B4C20B169DB3D2274F84DCC0717E"
            or hook.get("unknown_until_recertified")):
        raise PatcherError("VV4 Full Heal cannot enable before exact hook/page bytes are certified.")
    if manifest.get("messages", {}).get("label") != "Full Heal / Cure All" or manifest.get("messages", {}).get("failure_suffix") != "No tech points have been deducted.":
        raise PatcherError("VV4 Full Heal message contract is invalid.")
    companion = manifest.get("companion_files", [{}])[0]
    companion_map = artifact_map.get("companion", {})
    if (companion.get("sha256") != "165F327783DFECAB4C42DB28D6F926BCA46397F725F036BFC367BB659384C0AC"
            or companion.get("size") != 298496
            or companion.get("resource_directory_size") != "0x33800"
            or companion.get("source") != "generated:vv4_full_heal_companion"
            or companion.get("preimage_sha256") != VV4_FULL_HEAL_PARENT_DLL_SHA256
            or companion.get("restore_source") != "data/candidates/VVFP VV4 Full Mastery Candidate.dll"
            or companion.get("restore_sha256") != VV4_FULL_HEAL_PARENT_DLL_SHA256
            or companion.get("destination") != "VVFP Origins Icons.dll"
            or companion.get("artwork_resource_id") != 110
            or companion.get("artwork_sha256") != "83552374DFD7AC1AACC57D371C01C26BA1A438ADF34B904609A72165EB73C5A0"
            or companion.get("icon_leaf_sha256") != {
                "46": "68FED72757B4A8A28F69ABFB7A9ED4133647676EAE7665F44BA6D8931929DD23",
                "47": "7B599B3876B44BECA595FCE3ED7DFC984C99E014A057F6ED0BA25CA507F49B73",
                "48": "1D4C17E4E54C623485E9D7D8FE613D6D67F5511521256BBA8572B9EC76D70634",
                "49": "0122D77CF881F79BFD488BE98E917AB76BF2049AE5AF3CC44228AF3A35D70595",
            }
            or companion_map.get("sha256") != companion.get("sha256")
            or companion_map.get("size") != companion.get("size")
            or companion_map.get("parent_sha256") != VV4_FULL_HEAL_PARENT_DLL_SHA256
            or artifact_map.get("companion_resource_directory_size") != "0x33800"):
        raise PatcherError("VV4 Full Heal companion resource transform is not certified.")
    append_tx = manifest.get("pe_append_transaction")
    if not isinstance(append_tx, dict) or append_tx.get("section_name") != ".vv4hc":
        raise PatcherError("VV4 Full Heal append transaction metadata is not certified.")
    for mode_id in ("collection_progression", "immediate_fixed"):
        layout = append_tx.get("layouts", {}).get(mode_id)
        if not isinstance(layout, dict) or layout.get("append_source") != "generated:vv4_full_heal_page" or int(layout.get("original_file_size", "-1"), 0) != 0xE5000 or int(layout.get("append_offset", "-1"), 0) != 0xE5000:
            raise PatcherError("VV4 Full Heal append transaction mode is not certified.")
    ownership = artifact_map.get("ownership", {})
    if ownership.get("exe_hook") != {
        "raw": "0x8960F", "length": 5, "preimage": "E941FEFFFF",
        "candidate": "E9EC792B00", "preserved_suffix": "724C",
        "non_command5_continuation": "0x489455", "command5_continuation": "0x4895D9",
    } or ownership.get("page") != {
        "raw": "0xE5000", "length": 4096,
        "preimage_sha256": "zero-filled 0x1000",
        "candidate_sha256": "EC7E987845C3081C435CED913CCEE951CC67B0E766FAAB363D313D0B5874A739",
    } or ownership.get("companion") != {
        "destination": "VVFP Origins Icons.dll",
        "preimage_sha256": VV4_FULL_HEAL_PARENT_DLL_SHA256,
        "candidate_sha256": companion.get("sha256"),
        "restore_sha256": VV4_FULL_HEAL_PARENT_DLL_SHA256,
    }:
        raise PatcherError("VV4 Full Heal ownership records are not certified.")
    return manifest


def _validate_vv5_individual_running_candidate(
    feature: FunPatch,
    selected_fun_ids: set[str],
    patch_mode: str,
) -> None:
    """Validate the disabled VV5 Like/Dislike overlay before any PE mutation."""
    if patch_mode != "collection_progression":
        raise PatcherError("VV5 revised Running Immediate Fixed is unsupported until its exact parent is authenticated.")
    manifest_bytes = VV5_INDIVIDUAL_RUNNING_CANDIDATE_PATHS["manifest"].read_bytes()
    map_bytes = VV5_INDIVIDUAL_RUNNING_CANDIDATE_PATHS["map"].read_bytes()
    if source_text_sha256(manifest_bytes) != VV5_INDIVIDUAL_RUNNING_MANIFEST_SHA256:
        raise PatcherError("VV5 revised Running manifest source-text hash is not certified.")
    if source_text_sha256(map_bytes) != VV5_INDIVIDUAL_RUNNING_MAP_SHA256:
        raise PatcherError("VV5 revised Running map source-text hash is not certified.")
    raw = feature.raw
    if feature.id != VV5_INDIVIDUAL_RUNNING_CANDIDATE_ID:
        raise PatcherError("VV5 Running validator received an unexpected feature.")
    if raw.get("enabled", True) or not raw.get("catalog_hidden", False) or raw.get("catalog_enabled", True):
        raise PatcherError("VV5 revised Running must remain disabled and catalog-hidden pending recertification.")
    if patch_mode not in VV5_INDIVIDUAL_RUNNING_PARENT_SHA256:
        raise PatcherError("VV5 revised Running rejects Expanded-256 before output.")
    if raw.get("dependencies") != ["vv5_full_mastery_all_stage_a_candidate"]:
        raise PatcherError("VV5 revised Running requires the certified Full Mastery parent identity.")
    tx = raw.get("transaction_contract")
    required_likes = ["record+0x1F5C", "record+0x1F60", "record+0x1F64"]
    required_dislikes = ["record+0x1F68", "record+0x1F6C", "record+0x1F70"]
    if not isinstance(tx, dict) or tx.get("command") != 2 or tx.get("price") != 40000 or tx.get("action") != "Buy" or tx.get("repeatable") is not True or tx.get("ownership") is not None or tx.get("remove") is not False:
        raise PatcherError("VV5 revised Running transaction identity is not exact.")
    if tx.get("likes") != required_likes or tx.get("dislike_slots") != required_dislikes:
        raise PatcherError("VV5 revised Running must bind all six preference slots.")
    if tx.get("forbidden_reads") != ["movement", "speed"] or tx.get("accept_result") != 1 or tx.get("cancel_results") != [0, 2]:
        raise PatcherError("VV5 revised Running result/forbidden-read contract is malformed.")
    append = raw.get("pe_append_transaction")
    layout = append.get("layouts", {}).get(patch_mode) if isinstance(append, dict) else None
    expected_parent = VV5_INDIVIDUAL_RUNNING_PARENT_SHA256[patch_mode]
    if not isinstance(layout, dict) or layout.get("parent_sha256") != expected_parent or layout.get("append_source") != "generated:vv5_individual_running_page" or int(layout.get("original_file_size", "-1"), 0) != 0xF4000 or int(layout.get("append_offset", "-1"), 0) != 0xF4000 or int(layout.get("append_length", "-1")) != 0x2000:
        raise PatcherError("VV5 revised Running append layout is not bound to the certified composed parent.")
    if raw.get("parent_hashes", {}).get(patch_mode) != expected_parent:
        raise PatcherError("VV5 revised Running parent hash is not certified.")
    companion = raw.get("companion")
    if not isinstance(companion, dict) or companion.get("destination") != "VVFP Origins Icons.dll" or companion.get("sha256") != VV5_FULL_MASTERY_CERTIFIED_SHA256["dll"] or companion.get("preimage_sha256") != VV5_FULL_MASTERY_CERTIFIED_SHA256["dll"] or companion.get("restore_sha256") != VV5_FULL_MASTERY_CERTIFIED_SHA256["dll"]:
        raise PatcherError("VV5 revised Running companion identity is not exact.")
    companion_path = ROOT / str(companion.get("source", ""))
    if not companion_path.is_file() or hashlib.sha256(companion_path.read_bytes()).hexdigest().upper() != VV5_FULL_MASTERY_CERTIFIED_SHA256["dll"]:
        raise PatcherError("VV5 revised Running companion source is missing or corrupt.")
    hook = raw.get("patches", [{}])[0]
    if hook.get("offset") != "0xDB766" or hook.get("before") != "E995750100" or hook.get("after") != "E9B5880100":
        raise PatcherError("VV5 revised Running hook guard is not exact.")
    emitted = raw.get("emitted", {})
    if int(emitted.get("helper_length", 0)) <= 0 or int(emitted.get("helper_length", 0)) >= 0x800:
        raise PatcherError("VV5 revised Running helper length is not bounded.")
    import importlib.util
    import sys
    scripts_path = str(ROOT / "scripts")
    if scripts_path not in sys.path:
        sys.path.insert(0, scripts_path)
    builder_path = ROOT / "scripts" / "build_vv5_full_mastery_candidate.py"
    spec = importlib.util.spec_from_file_location("vv5_running_validator_builder", builder_path)
    if spec is None or spec.loader is None:
        raise PatcherError("VV5 revised Running builder is unavailable.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _, slot_map = module.build_slot(module.RUNNING_PAGE_VA, True, True)
    running_page = module.build_page(
        module.RUNNING_PAGE_VA,
        module.build_slot(module.RUNNING_PAGE_VA, True, True)[0],
        module.build_running_dispatcher(module.RUNNING_PAGE_VA),
        slot_map,
        dispatcher_offset=module.RUNNING_DISPATCHER_OFFSET,
    )
    if slot_map.get("running_helper_sha256") != VV5_INDIVIDUAL_RUNNING_HELPER_SHA256 or hashlib.sha256(bytes.fromhex(slot_map["running_helper_bytes"])).hexdigest().upper() != VV5_INDIVIDUAL_RUNNING_HELPER_SHA256:
        raise PatcherError("VV5 revised Running helper identity is not certified.")
    if hashlib.sha256(running_page).hexdigest().upper() != VV5_INDIVIDUAL_RUNNING_PAGE_SHA256 or emitted.get("page_sha256") != VV5_INDIVIDUAL_RUNNING_PAGE_SHA256:
        raise PatcherError("VV5 revised Running page identity is not certified.")
    if emitted.get("rendered_exe_size") != 0xF6000 or emitted.get("rendered_exe_sha256") != {
        "collection_progression": "1E3FD6CE44E906BD8DDD7C937D68AB74671D8F197BC1D767A2B0622F1A0F7907",
    }:
        raise PatcherError("VV5 revised Running rendered output identities are not certified.")


def _certified_vv5_task9_record(active_base: dict[str, Any]) -> dict[str, Any]:
    """Return the one source-generated Task9 owner of the active VV5 actions.

    The historical Full Mastery/Running candidates remain readable evidence,
    but they no longer own the production fallback for these action IDs.
    """
    manifest_bytes = VV5_TASK9_PATHS["manifest"].read_bytes()
    map_bytes = VV5_TASK9_PATHS["map"].read_bytes()
    if source_text_sha256(manifest_bytes) != VV5_TASK9_SOURCE_TEXT_SHA256["manifest"]:
        raise PatcherError("VV5 Task9 manifest source identity mismatch.")
    if source_text_sha256(map_bytes) != VV5_TASK9_SOURCE_TEXT_SHA256["map"]:
        raise PatcherError("VV5 Task9 map source identity mismatch.")
    record = json.loads(manifest_bytes.decode("utf-8"))
    artifact = json.loads(map_bytes.decode("utf-8"))
    if (
        record.get("schema") != "vvfp.vv5_task9_native_actions.v1"
        or record.get("id") != active_base.get("id")
        or record.get("enabled") is not True
        or record.get("catalog_enabled") is not True
        or record.get("catalog_hidden") is not False
        or record.get("supported_modes")
        != [
            "collection_progression",
            "immediate_fixed",
            "experimental_expanded_256",
            "experimental_expanded_256_progression",
        ]
    ):
        raise PatcherError("VV5 Task9 catalog/mode ownership is not fail-closed.")
    active_source = (ROOT / "data" / "vv5_origins_feature.json").read_bytes()
    if source_text_sha256(active_source) != VV5_TASK9_ACTIVE_SOURCE_TEXT_SHA256:
        raise PatcherError("VV5 Task9 pinned active Origins source drifted.")
    if (
        record.get("base_source_text_sha256") != VV5_TASK9_ACTIVE_SOURCE_TEXT_SHA256
        or record.get("task8_overlay_source_text_sha256") != VV5_TASK9_TASK8_SOURCE_TEXT_SHA256
        or source_text_sha256((ROOT / "data/candidates/vv5_post_prototype_overlay.json").read_bytes())
        != VV5_TASK9_TASK8_SOURCE_TEXT_SHA256
    ):
        raise PatcherError("VV5 Task9 Task8/active-base binding mismatch.")
    expected_atomic_core = {
        "commit": VV5_TASK9_ATOMIC_CORE_COMMIT,
        "generator_source_text_sha256": VV5_TASK9_ATOMIC_SOURCE_TEXT_SHA256[
            "atomic_generator"
        ],
        "contract_source_text_sha256": VV5_TASK9_ATOMIC_SOURCE_TEXT_SHA256[
            "atomic_contract"
        ],
    }
    if (
        record.get("atomic_core") != expected_atomic_core
        or artifact.get("atomic_core") != expected_atomic_core
    ):
        raise PatcherError("VV5 Task9 atomic-core commit/source binding mismatch.")
    expected_source_paths = {
        "task9_builder": "scripts/build_vv5_task9_native_actions.py",
        "companion_c": "native/vv5_task9_origins/vv5_task9_origins.c",
        "companion_def": "native/vv5_task9_origins/vv5_task9_origins.def",
        "companion_rc": "native/vv5_task9_origins/vv5_task9_origins.rc",
        "companion_builder": "scripts/build_vv5_task9_origins_dll.ps1",
        "individual_reference": "src/vv5_individual_transactions.py",
        "full_heal_reference": "src/vv5_full_heal.py",
        "active_base": "data/vv5_origins_feature.json",
        "task8_overlay": "data/candidates/vv5_post_prototype_overlay.json",
        "atomic_generator": "src/expanded_atomic_writer.py",
        "atomic_contract": "data/expanded_atomic_writer_integration.json",
    }
    source_bindings = record.get("source_bindings")
    if (
        not isinstance(source_bindings, dict)
        or set(source_bindings) != set(expected_source_paths)
        or artifact.get("source_bindings") != source_bindings
    ):
        raise PatcherError("VV5 Task9 source binding set is not closed.")
    for name, expected_path in expected_source_paths.items():
        binding = source_bindings.get(name)
        if (
            not isinstance(binding, dict)
            or set(binding) != {"path", "source_text_sha256"}
            or binding.get("path") != expected_path
        ):
            raise PatcherError(f"VV5 Task9 {name} source binding is malformed.")
        try:
            bound_source = (ROOT / expected_path).read_bytes()
        except OSError as exc:
            raise PatcherError(f"VV5 Task9 {name} source is unavailable.") from exc
        if source_text_sha256(bound_source) != binding.get("source_text_sha256"):
            raise PatcherError(f"VV5 Task9 {name} source identity mismatch.")
        if (
            name in VV5_TASK9_ATOMIC_SOURCE_TEXT_SHA256
            and binding.get("source_text_sha256")
            != VV5_TASK9_ATOMIC_SOURCE_TEXT_SHA256[name]
        ):
            raise PatcherError(f"VV5 Task9 pinned {name} identity mismatch.")
    active_relocation = active_base.get("expanded_shr_relocations", {}).get("patches")
    task9_relocation = record.get("expanded_shr_relocations", {}).get("patches")
    relocation_digest = hashlib.sha256(
        json.dumps(task9_relocation, sort_keys=True, separators=(",", ":")).encode("ascii")
    ).hexdigest().upper()
    if (
        not isinstance(task9_relocation, list)
        or task9_relocation != active_relocation
        or len(task9_relocation) != 0
        or relocation_digest != VV5_ORIGINS_RELOCATION_LEDGER_SHA256
        or record.get("frozen_c342")
        != {"count": 0, "rows_sha256": VV5_ORIGINS_RELOCATION_LEDGER_SHA256, "unchanged": True}
    ):
        raise PatcherError("VV5 Task9 changed the frozen C342 relocation ledger.")
    active_patches = active_base.get("patches")
    patches = record.get("patches")
    if not isinstance(active_patches, list) or not isinstance(patches, list) or len(patches) != len(active_patches):
        raise PatcherError("VV5 Task9 active-base patch shape mismatch.")
    for before, after in zip(active_patches, patches, strict=True):
        if after.get("offset") != before.get("offset") or after.get("before") != before.get("before"):
            raise PatcherError("VV5 Task9 changed an active-base offset/preimage guard.")
    payload_row = next((item for item in patches if int(item.get("offset", "-1"), 0) == 0xDB000), None)
    if payload_row is None:
        raise PatcherError("VV5 Task9 generated payload row is missing.")
    payload = bytes.fromhex(payload_row.get("after", ""))
    if (
        len(payload) != 0xD09
        or bytes.fromhex("89F96A6A") in payload[0x40:0x180]
        or payload[0x4E:0x59] != bytes.fromhex("97E8EC6F0100E8C7D9C9FF")
        or payload[0x10E:0x119] != bytes.fromhex("97E82C6F0100E807D9C9FF")
        or payload[0x55:0x59] != bytes.fromhex("C7D9C9FF")
        or payload[0x115:0x119] != bytes.fromhex("07D9C9FF")
        or payload[0x40:0xC0].count(bytes.fromhex("6802000000")) != 1
        or payload[0x100:0x180].count(bytes.fromhex("6802000000")) != 1
        or payload[0x40:0xC0].count(bytes.fromhex("6889000000")) != 1
        or payload[0x100:0x180].count(bytes.fromhex("6889000000")) != 1
        or payload[0x2C0:0x2C7] != bytes.fromhex("B800917C00FFE0")
        or payload[0x600:0x607] != bytes.fromhex("B820917C00FFE0")
        or bytes.fromhex("E11C0000") in payload
    ):
        raise PatcherError("VV5 Task9 resource, entry, or withdrawn-gate payload bytes drifted.")
    if any(bytes.fromhex("E11C0000") in bytes.fromhex(item.get("after", "")) for item in patches):
        raise PatcherError("VV5 Task9 patch set retains a withdrawn eligibility read.")
    expected_companion = {
        "source": "data/candidates/VVFP VV5 Task9 Origins Icons.dll",
        "destination": "VVFP Origins Icons.dll",
        "sha256": VV5_TASK9_DLL_SHA256,
        "size": 1920512,
    }
    expected_bighead_atlas = {
        "source": "assets/vv5_bighead_masks/bigheads_masks.png",
        "destination": "Images\\bigheads_masks.png",
        "sha256": VV5_TASK9_BIGHEAD_ATLAS_SHA256,
        "size": VV5_TASK9_BIGHEAD_ATLAS_SIZE,
    }
    # This record OWNS the VV5 Origins companion list -- it is substituted for
    # the base manifest's -- so the tribe-delete stub's DLL is shipped from
    # here. Without it the stub resolves nothing and the sweep is silently
    # lost while every byte guard still passes.
    expected_save_reset = {
        "source": "assets/save_reset/VVFP Save Reset.dll",
        "destination": "VVFP Save Reset.dll",
        "sha256": VV5_TASK9_SAVE_RESET_SHA256,
        "size": VV5_TASK9_SAVE_RESET_SIZE,
    }
    head_look_bytes = (ROOT / VV5_TASK9_HEAD_LOOK_SOURCE).read_bytes()
    expected_head_look = {
        "source": VV5_TASK9_HEAD_LOOK_SOURCE,
        "destination": "VVFP Head Look.dll",
        "sha256": hashlib.sha256(head_look_bytes).hexdigest().upper(),
        "size": len(head_look_bytes),
    }
    if record.get("companion_files") != [
        expected_companion,
        expected_bighead_atlas,
        expected_save_reset,
        expected_head_look,
    ]:
        raise PatcherError("VV5 Task9 companion ownership metadata drifted.")
    save_reset_path = ROOT / expected_save_reset["source"]
    save_reset_bytes = save_reset_path.read_bytes()
    if (
        len(save_reset_bytes) != VV5_TASK9_SAVE_RESET_SIZE
        or hashlib.sha256(save_reset_bytes).hexdigest().upper()
        != VV5_TASK9_SAVE_RESET_SHA256
    ):
        raise PatcherError("VV5 Task9 save-reset companion identity mismatch.")
    atlas_path = ROOT / expected_bighead_atlas["source"]
    atlas_bytes = atlas_path.read_bytes()
    if len(atlas_bytes) != expected_bighead_atlas["size"] or hashlib.sha256(atlas_bytes).hexdigest().upper() != VV5_TASK9_BIGHEAD_ATLAS_SHA256:
        raise PatcherError("VV5 Task9 bighead mask atlas identity mismatch.")
    companion = VV5_TASK9_PATHS["dll"].read_bytes()
    if len(companion) != expected_companion["size"] or hashlib.sha256(companion).hexdigest().upper() != VV5_TASK9_DLL_SHA256:
        raise PatcherError("VV5 Task9 companion identity mismatch.")
    # Parsed from the export directory, not counted as strings: the shipping
    # Time Warp resolves ShowVv5TimeWarp through GetProcAddress, so a rebuild
    # that dropped the export would disable the row while the name still sat
    # in the DLL's string pool and satisfied a substring check.
    exported = _pe_export_names(companion)
    required = {
        b"BeginOriginsOwner",
        b"GetOriginsOwner",
        b"EndOriginsOwner",
        b"ShowOriginsUpgradeMenuState",
        b"ConfirmVV5Task9Action",
        b"ShowVV5Task9Result",
        b"ShowVv5TimeWarp",
    }
    missing = sorted(name.decode() for name in required - exported)
    if missing:
        raise PatcherError(
            "VV5 Task9 companion export surface drifted; not exported: "
            + ", ".join(missing)
        )
    transaction = record.get("pe_append_transaction", {})
    layouts = transaction.get("layouts")
    if transaction.get("section") != ".vv5t9" or not isinstance(layouts, dict) or set(layouts) != set(VV5_TASK9_PAGE_SHA256):
        raise PatcherError("VV5 Task9 append transaction shape drifted.")
    expected_layout = {
        "collection_progression": (0xF2000, 0x7C9000, "0500", "0600", "00903C00", "00103D00", 0x2B8),
        "immediate_fixed": (0xF2000, 0x7C9000, "0500", "0600", "00903C00", "00103D00", 0x2B8),
        "experimental_expanded_256": (0xF4000, 0x904000, "0700", "0800", "00405000", "00C05000", 0x308),
        "experimental_expanded_256_progression": (0xF4000, 0x904000, "0700", "0800", "00405000", "00C05000", 0x308),
    }
    for mode, (append_offset, page_va, count_before, count_after, image_before, image_after, header_offset) in expected_layout.items():
        layout = layouts.get(mode, {})
        page = bytes.fromhex(layout.get("append_bytes", ""))
        headers = layout.get("header_patches", [])
        if (
            int(layout.get("original_file_size", "-1"), 0) != append_offset
            or int(layout.get("append_offset", "-1"), 0) != append_offset
            or layout.get("append_length") != 0x8000
            or int(layout.get("page_virtual_address", "-1"), 0) != page_va
            or len(page) != 0x8000
            or hashlib.sha256(page).hexdigest().upper() != VV5_TASK9_PAGE_SHA256[mode]
            or layout.get("page_sha256") != VV5_TASK9_PAGE_SHA256[mode]
            or len(headers) != 3
            or headers[0].get("before") != count_before
            or headers[0].get("after") != count_after
            or headers[1].get("before") != image_before
            or headers[1].get("after") != image_after
            or int(headers[2].get("offset", "-1"), 0) != header_offset
            or headers[2].get("before") != "00" * 40
        ):
            raise PatcherError(f"VV5 Task9 {mode} append/header guard drifted.")
    nonoverlap = artifact.get("nonoverlap", {})
    if nonoverlap != {
        "task8_dbxxx_range": ["0xDB000", "0xDC000"],
        "task9_stock_append_range": ["0xF2000", "0xFA000"],
        "task9_expanded_append_range": ["0xF4000", "0xFC000"],
        "c342_new_row_count": 0,
        "absolute_entry_stubs_require_c342_relocation": False,
    }:
        raise PatcherError("VV5 Task9 Task8/C342 nonoverlap contract drifted.")
    if artifact.get("resolver_contract") != {
        "record_pointer_resolver": "0x46F950",
        "forbidden_transitive_helpers": ["0x466170", "0x471840"],
        "eligibility_order": [
            "+0x1CD4 != 0",
            "+0x1CE1 == 0",
            "+0x1CEC == 0",
            "+0x1C40 signed > 0",
        ],
    }:
        raise PatcherError("VV5 Task9 direct record-resolver contract drifted.")
    for mode, layout in layouts.items():
        page = bytes.fromhex(layout["append_bytes"])
        page_va = int(layout["page_virtual_address"], 0)
        helper = page[0x40:0x60]
        helper_target = page_va + 0x45 + int.from_bytes(
            helper[1:5], "little", signed=True
        )
        if (
            helper[0] != 0xE8
            or helper_target != 0x44FBB0
            or helper[5:12] != bytes.fromhex("89C15A6A6AFFE2")
        ):
            raise PatcherError(
                f"VV5 Task9 {mode} constructor resource-manager ABI drifted."
            )
        targets: list[int] = []
        for relative in range(len(page) - 4):
            if page[relative] != 0xE8:
                continue
            target = page_va + relative + 5 + int.from_bytes(
                page[relative + 1 : relative + 5], "little", signed=True
            )
            targets.append(target)
        # One direct record-resolver call: resolve_index. The second copy,
        # resolve_manager, only served the legacy .shr get_record bridge,
        # which never ran, and was removed with it.
        if 0x466170 in targets or 0x471840 in targets or targets.count(0x46F950) != 1:
            raise PatcherError(
                f"VV5 Task9 {mode} retained a forbidden transitive resolver route."
            )
    expected_post_relocation = {
        mode: [VV5_TASK9_EXPANDED_HOOK]
        for mode in (
            "experimental_expanded_256",
            "experimental_expanded_256_progression",
        )
    }
    if record.get("task9_expanded_post_relocation_patches") != expected_post_relocation:
        raise PatcherError("VV5 Task9 Expanded post-relocation hook contract drifted.")
    if artifact.get("expanded_cross_section_hook_audit") != {
        "hook_count": 7,
        "hooks": VV5_TASK9_CROSS_SECTION_HOOKS,
        "frozen_c342_operand_offsets": [
            "0x18910", "0x1EB70", "0x237B1", "0x40A25", "0x4AF13", "0x4BC21"
        ],
        "task9_post_relocation_hook_offset": "0x415F0",
        "task9_post_relocation_operand_offset": "0x415F1",
        "c342_changed": False,
    }:
        raise PatcherError("VV5 Task9 cross-section hook audit drifted.")
    return record


def _certified_vv5_full_mastery_records(
    active_base: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    base = json.loads(VV5_FULL_MASTERY_CANDIDATE_PATHS["base"].read_text(encoding="utf-8"))
    feature = json.loads(
        VV5_FULL_MASTERY_CANDIDATE_PATHS["feature"].read_text(encoding="utf-8")
    )
    if not base.get("enabled", True) or not feature.get("enabled", True):
        return None
    artifact = json.loads(
        VV5_FULL_MASTERY_CANDIDATE_PATHS["map"].read_text(encoding="utf-8")
    )
    if artifact.get("acceptance_commit") != VV5_FULL_MASTERY_ACCEPTANCE_COMMIT:
        raise PatcherError(
            "VV5 Full Mastery acceptance_commit is not the independently certified C99 commit."
        )
    expected_ui = {
        "asset": "native cached Images\\btn_trophies.png",
        "asset_sha256": VV5_FULL_MASTERY_CERTIFIED_SHA256["provenance_asset"],
        "resource_id": "0x6A",
        "native_dimensions": [96, 39],
        "tech": {
            "local_x": 137,
            "local_y": 2,
            "event": 13,
            "factory": "0x401BD0",
            "ownership": "0x40C680",
        },
        "detail": {
            "local_x": 137,
            "local_y": 2,
            "event": 13,
            "factory": "0x401BD0",
            "ownership": "0x40C680",
        },
    }
    expected_map_ui = {
        "asset": "Images\\btn_trophies.png",
        "provenance": "assets/candidates/vv5_full_mastery/provenance/btn_trophies.png",
        "asset_sha256": VV5_FULL_MASTERY_CERTIFIED_SHA256["provenance_asset"],
        "resource_id": "0x6A",
        "native_dimensions": [96, 39],
        "tech": expected_ui["tech"],
        "detail": expected_ui["detail"],
    }

    def exact_tree(actual: Any, expected: Any) -> bool:
        if type(actual) is not type(expected):
            return False
        if isinstance(expected, dict):
            return set(actual) == set(expected) and all(
                exact_tree(actual[key], expected[key]) for key in expected
            )
        if isinstance(expected, list):
            return len(actual) == len(expected) and all(
                exact_tree(value, wanted) for value, wanted in zip(actual, expected, strict=True)
            )
        return actual == expected

    if not exact_tree(artifact.get("ui_geometry_contract"), expected_map_ui):
        raise PatcherError(
            "VV5 Full Mastery candidate map UI contract is not the certified native btn_trophies contract."
        )
    for label, record in (("base", base), ("feature", feature)):
        ui = record.get("ui_geometry_contract")
        if not isinstance(ui, dict) or any(ui.get(key) != value for key, value in expected_ui.items()):
            raise PatcherError(
                f"VV5 Full Mastery {label} UI contract is not the certified native btn_trophies contract."
            )
    provenance_asset = VV5_FULL_MASTERY_CANDIDATE_PATHS["provenance_asset"]
    if not provenance_asset.is_file():
        raise PatcherError(
            "VV5 Full Mastery provenance btn_trophies asset is missing; refusing output."
        )
    provenance_digest = hashlib.sha256(provenance_asset.read_bytes()).hexdigest().upper()
    if provenance_digest != VV5_FULL_MASTERY_CERTIFIED_SHA256["provenance_asset"]:
        raise PatcherError(
            "VV5 Full Mastery provenance btn_trophies asset hash mismatch; refusing output."
        )
    layouts = artifact.get("layouts")
    if not isinstance(layouts, dict) or set(layouts) != set(VV5_FULL_MASTERY_RENDERED_SHA256):
        raise PatcherError(
            "VV5 Full Mastery metadata must expose only the two certified stock-mode layouts."
        )
    rendered = artifact.get("rendered_candidates")
    if not isinstance(rendered, dict):
        raise PatcherError("VV5 Full Mastery rendered-mode gate is missing.")
    if (
        artifact.get("candidate_enabled") is not True
        or artifact.get("catalog_enabled") is not True
        or artifact.get("catalog_hidden") is not False
        or artifact.get("allowed_modes") != ["collection_progression", "immediate_fixed"]
        or artifact.get("expanded_fail_closed") is not True
    ):
        raise PatcherError("VV5 Full Mastery catalog enablement metadata is not C99-certified.")
    for mode in ("collection_progression", "immediate_fixed"):
        if layouts[mode].get("installed_page_sha256") != VV5_FULL_MASTERY_CERTIFIED_SHA256["stock_page"]:
            raise PatcherError(
                f"VV5 Full Mastery {mode} stock page hash is not the certified identity."
            )
    for mode in EXPANDED_PATCH_MODES:
        if rendered.get(mode) != {"rejected": True, "reason": "Expanded-256 fail-closed"}:
            raise PatcherError(
                f"VV5 Full Mastery Expanded-256 mode {mode} is not fail-closed."
            )
    for mode, expected in VV5_FULL_MASTERY_RENDERED_SHA256.items():
        if rendered.get(mode, {}).get("base_plus_mastery_sha256") != expected:
            raise PatcherError(
                f"VV5 Full Mastery {mode} rendered hash is not the certified C99 identity."
            )
    stock = layouts["collection_progression"]
    installed = stock.get("slot_map", {}).get("installed", {})
    actual = {
        "stock_entry": installed.get("entry_sha256"),
        "stock_walker": installed.get("walker_sha256"),
        "stock_confirmation": installed.get("confirmation_sha256"),
        "stock_page": stock.get("installed_page_sha256"),
        "dll": hashlib.sha256(
            VV5_FULL_MASTERY_CANDIDATE_PATHS["dll"].read_bytes()
        ).hexdigest().upper(),
        "provenance_asset": provenance_digest,
    }
    for label, expected in VV5_FULL_MASTERY_CERTIFIED_SHA256.items():
        if actual[label] != expected:
            raise PatcherError(
                f"Certified VV5 Full Mastery {label} artifact hash mismatch: "
                f"expected {expected}, got {actual[label]}."
            )
    expected_companion = {
        "source": "data/candidates/VVFP VV5 Cure Containment Projection.dll",
        "destination": "VVFP Origins Icons.dll",
        "sha256": VV5_FULL_MASTERY_CURE_COMPANION_SHA256,
        "size": 298496,
        "preimage_sha256": VV5_FULL_MASTERY_CERTIFIED_SHA256["dll"],
        "restore_source": "data/candidates/VVFP VV5 Full Mastery Candidate.dll",
        "restore_sha256": VV5_FULL_MASTERY_CERTIFIED_SHA256["dll"],
        "parent": "data/candidates/VVFP VV5 Full Mastery Candidate.dll",
    }
    if base.get("companion_files") != [expected_companion]:
        raise PatcherError("VV5 candidate-owned Cure companion identity is not certified.")
    if artifact.get("companion", {}).get("sha256") != VV5_FULL_MASTERY_CURE_COMPANION_SHA256:
        raise PatcherError("VV5 map does not bind the candidate-owned Cure companion.")
    cure_path = VV5_FULL_MASTERY_CANDIDATE_PATHS["cure_dll"]
    if not cure_path.is_file() or hashlib.sha256(cure_path.read_bytes()).hexdigest().upper() != VV5_FULL_MASTERY_CURE_COMPANION_SHA256:
        raise PatcherError("VV5 candidate-owned Cure companion is missing or corrupt.")
    if installed.get("village_confirmation_sha256") != VV5_FULL_MASTERY_CONFIRMATION_SHA256["village_routine"]:
        raise PatcherError("VV5 Full Mastery village-wide confirmation routine hash is not certified.")
    if installed.get("confirmation_string_sha256") != {
        "individual_confirm": VV5_FULL_MASTERY_CONFIRMATION_SHA256["individual_string"],
        "village_confirm": VV5_FULL_MASTERY_CONFIRMATION_SHA256["village_string"],
    }:
        raise PatcherError("VV5 Full Mastery confirmation string hashes are not certified.")
    if artifact.get("confirmation_contract") != {
        "individual_routine_sha256": VV5_FULL_MASTERY_CONFIRMATION_SHA256["individual_routine"],
        "village_routine_sha256": VV5_FULL_MASTERY_CONFIRMATION_SHA256["village_routine"],
        "individual_string_sha256": VV5_FULL_MASTERY_CONFIRMATION_SHA256["individual_string"],
        "village_string_sha256": VV5_FULL_MASTERY_CONFIRMATION_SHA256["village_string"],
        "individual_price": 100000,
        "village_price": 1000000,
    }:
        raise PatcherError("VV5 Full Mastery confirmation metadata is not C99-certified.")
    base = dict(base)
    base.update(
        {
            "id": active_base["id"],
            "name": "VV5 Origins Full Mastery Extension Base",
            "enabled": True,
            "catalog_hidden": False,
        }
    )
    feature = dict(feature)
    feature.update(
        {
            "id": "vv5_full_mastery_all_stage_a_candidate",
            "name": "Grant Full Mastery to All Villagers",
            "enabled": True,
            "catalog_hidden": False,
            "dependencies": [active_base["id"]],
        }
    )
    return base, feature


def _certified_expanded_time_warp_records() -> list[dict[str, Any]]:
    """Load the two exact Expanded-only Time Warp records fail closed."""

    records: list[dict[str, Any]] = []
    expected_modes = [
        "experimental_expanded_256",
        "experimental_expanded_256_progression",
    ]
    expected_companion = {
        "source": "data/candidates/VVFP VV5 Task9 Origins Icons.dll",
        "destination": "VVFP Origins Icons.dll",
        "sha256": VV5_TASK9_DLL_SHA256,
        "size": 1920512,
    }
    shared_bindings = {
        "builder": "scripts/build_expanded_time_warp.py",
        "task9_builder": "scripts/build_vv5_task9_native_actions.py",
        "task9_companion_c": "native/vv5_task9_origins/vv5_task9_origins.c",
        "task9_companion_def": "native/vv5_task9_origins/vv5_task9_origins.def",
        "task9_companion_rc": "native/vv5_task9_origins/vv5_task9_origins.rc",
    }
    vv3_bindings = {
        "builder": "scripts/build_vv3_expanded_time_warp.py",
        "static_candidate": "data/candidates/vv3_full256_serializer_candidate.json",
        "atomic_generator": "src/expanded_atomic_writer.py",
        "task9_companion_c": "native/vv5_task9_origins/vv5_task9_origins.c",
        "task9_companion_def": "native/vv5_task9_origins/vv5_task9_origins.def",
        "task9_companion_rc": "native/vv5_task9_origins/vv5_task9_origins.rc",
    }
    for game_id in ("vv3", "vv5"):
        paths = EXPANDED_TIME_WARP_PATHS[game_id]
        try:
            manifest_bytes = paths["manifest"].read_bytes()
            map_bytes = paths["map"].read_bytes()
            record = json.loads(manifest_bytes.decode("utf-8-sig"))
            artifact = json.loads(map_bytes.decode("utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise PatcherError(
                f"Certified {game_id.upper()} Expanded Time Warp artifacts are unavailable."
            ) from exc
        if (
            source_text_sha256(manifest_bytes)
            != EXPANDED_TIME_WARP_ARTIFACT_SHA256[game_id]["manifest"]
            or source_text_sha256(map_bytes)
            != EXPANDED_TIME_WARP_ARTIFACT_SHA256[game_id]["map"]
        ):
            raise PatcherError(
                f"Certified {game_id.upper()} Expanded Time Warp artifact identity mismatch."
            )
        if (
            record.get("id") != EXPANDED_TIME_WARP_IDS[game_id]
            or record.get("game_id") != game_id
            or record.get("enabled") is not True
            or record.get("catalog_enabled") is not False
            or record.get("catalog_hidden") is not True
            or record.get("experimental_explicit_selection") is not True
            or record.get("supported_modes") != expected_modes
            or record.get("rejected_modes") != [
                "collection_progression",
                "immediate_fixed",
            ]
            or record.get("patches") != []
            or artifact.get("id") != record.get("id")
        ):
            raise PatcherError(
                f"Certified {game_id.upper()} Expanded Time Warp catalog contract drifted."
            )
        expected_bindings = vv3_bindings if game_id == "vv3" else shared_bindings
        bindings = record.get("source_bindings")
        if (
            not isinstance(bindings, dict)
            or set(bindings) != set(expected_bindings)
            or artifact.get("source_bindings") != bindings
        ):
            raise PatcherError(
                f"Certified {game_id.upper()} Expanded Time Warp source binding set drifted."
            )
        for name, expected_path in expected_bindings.items():
            binding = bindings.get(name)
            if (
                not isinstance(binding, dict)
                or binding.get("path") != expected_path
                or set(binding) != {"path", "source_text_sha256"}
            ):
                raise PatcherError(
                    f"Certified {game_id.upper()} Expanded Time Warp {name} binding is malformed."
                )
            if (
                game_id == "vv3"
                and name == "builder"
                and binding.get("source_text_sha256")
                != EXPANDED_TIME_WARP_SOURCE_TEXT_SHA256["vv3_builder"]
            ):
                raise PatcherError(
                    "Certified VV3 Expanded Time Warp archival builder binding drifted."
                )
            # The VV3 Expanded-256 composition path was removed from the
            # current patch-mode catalog.  Keep its manifest/map/core and
            # companion identity as authenticated archival evidence instead
            # of pretending that mutable current sources can reproduce the
            # frozen output.  The independent static/atomic inputs remain
            # live-checked because their bytes are still consumed by the
            # current repair path.
            if game_id == "vv3" and name not in {
                "static_candidate",
                "atomic_generator",
            }:
                continue
            try:
                actual = source_text_sha256((ROOT / expected_path).read_bytes())
            except OSError as exc:
                raise PatcherError(
                    f"Certified {game_id.upper()} Expanded Time Warp {name} source is unavailable."
                ) from exc
            if actual != binding.get("source_text_sha256"):
                raise PatcherError(
                    f"Certified {game_id.upper()} Expanded Time Warp {name} source identity mismatch."
                )
            pin_name = "vv3_builder" if game_id == "vv3" and name == "builder" else name
            pinned = EXPANDED_TIME_WARP_SOURCE_TEXT_SHA256.get(pin_name)
            if pinned is not None and actual != pinned:
                raise PatcherError(
                    f"Certified {game_id.upper()} Expanded Time Warp {name} pin drifted."
                )
        overrides = record.get("patch_mode_overrides")
        if not isinstance(overrides, dict) or list(overrides) != expected_modes:
            raise PatcherError(
                f"Certified {game_id.upper()} Expanded Time Warp mode overlays drifted."
            )
        first = overrides[expected_modes[0]]
        if overrides[expected_modes[1]] != first:
            raise PatcherError(
                f"Certified {game_id.upper()} Expanded Time Warp mode bytes diverged."
            )
        if game_id == "vv3":
            archival_companion = {
                "source": "data/candidates/VVFP VV5 Task9 Origins Icons.dll",
                "destination": "VVFP Origins Icons.dll",
                "sha256": "DA624FAB76A1100A9EFDCB655C6341404AF60F87FF613DBDA861161317E97006",
                "size": 1692672,
            }
            try:
                core_bytes = VV3_EXPANDED_TIME_WARP_CORE_PATH.read_bytes()
                core_record = json.loads(core_bytes.decode("utf-8-sig"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                raise PatcherError(
                    "Certified VV3 Expanded Time Warp core artifact is unavailable."
                ) from exc
            if (
                source_text_sha256(core_bytes)
                != EXPANDED_TIME_WARP_ARTIFACT_SHA256["vv3"]["core"]
                or core_record.get("source_bindings") != bindings
                or artifact.get("core") != core_record
                or record.get("companion_files") != [archival_companion]
                or artifact.get("companion") != archival_companion
                or record.get("dependencies") not in (None, [])
                or record.get("conflicts") != [
                    "vv3_enable_origins_exclusive_features_running_candidate",
                    "vv3_all_villagers_like_running_candidate",
                    "vv3_enable_origins_exclusive_features",
                    "vv3_full_mastery_all_stage_a_candidate",
                ]
                or len(first) != 2
                or first[0].get("offset") != "0x6547D"
                or first[0].get("before") != "8B4C243C5F"
                or first[0].get("after") != "E9FE2B3500"
                or first[1].get("offset") != "0x65640"
                or first[1].get("before") != "6AFF64A100000000"
                or first[1].get("after") != "E9FB293500909090"
                or record.get("pe_append_transaction", {}).get("section_name") != ".vv3tw"
                or artifact.get("layout", {}).get("page_sha256")
                != record.get("pe_append_transaction", {}).get("layouts", {}).get(expected_modes[0], {}).get("page_sha256")
            ):
                raise PatcherError("Certified VV3 Expanded Time Warp emitted bytes drifted.")
        elif game_id == "vv4":
            if (
                record.get("companion_files") != [expected_companion]
                or record.get("dependencies") not in (None, [])
                or record.get("conflicts") != [
                    "vv4_enable_origins_exclusive_features",
                    "vv4_enable_origins_exclusive_features_full_mastery_candidate",
                    "vv4_full_mastery_all_stage_a_candidate",
                ]
                or len(first) != 3
                or first[0].get("offset") != "0x89373"
                or first[0].get("before_fill") != "00"
                or first[0].get("length") != 0xC8D
                or first[1].get("offset") != "0x3E165"
                or first[1].get("before") != "8BC68B4C244C"
                or first[1].get("after") != "E949B2040090"
                or first[2].get("offset") != "0x3E9F0"
                or first[2].get("before") != "578BF9E828F00000"
                or first[2].get("after") != "E97EA90400909090"
                or artifact.get("payload_sha256")
                != hashlib.sha256(bytes.fromhex(first[0].get("after", ""))).hexdigest().upper()
            ):
                raise PatcherError("Certified VV4 Expanded Time Warp emitted bytes drifted.")
        else:
            if (
                record.get("dependencies") != ["vv5_enable_origins_exclusive_features"]
                or record.get("companion_files") not in (None, [])
                or record.get("companion_contract") != expected_companion
                or len(first) != 4
                or [item.get("offset") for item in first]
                != ["0xF4846", "0xF48B0", "0xF5040", "0xFB0C9"]
                or first[0].get("before") != "B800070000F70588D351"
                or first[0].get("after") != "B8001E0000E93F000000"
                or first[1].get("before") != "83FB030F8214010000"
                or first[1].get("after") != "83FB050F8287070000"
                or first[2].get("before_fill") != "00"
                or first[2].get("length") != 0x500
                or artifact.get("layout", {}).get("stock_page_sha256")
                != VV5_TASK9_PAGE_SHA256["collection_progression"]
                or artifact.get("layout", {}).get("expanded_baseline_page_sha256")
                != VV5_TASK9_PAGE_SHA256["experimental_expanded_256"]
            ):
                raise PatcherError("Certified VV5 Expanded Time Warp emitted bytes drifted.")
        records.append(record)
    return records


def _load_fun_patch_records(
    *, include_expanded_time_warp: bool = False
) -> list[FunPatch]:
    items = [
        item
        for item in _manifest().get("fun_patches", [])
        if item.get("enabled", True)
    ]
    for feature_path in ORIGINS_FEATURE_PATHS:
        if feature_path.is_file():
            record = json.loads(feature_path.read_text(encoding="utf-8"))
            if record.get("enabled", True):
                if record.get("id") == "vv3_enable_origins_exclusive_features":
                    # The latest feature-complete VV3 Origins menu owns the
                    # public upgrade actions.  Keep only the base Origins
                    # dependency here; standalone Full Mastery/Running
                    # candidates are historical evidence, not selectable
                    # catalog records.
                    items.append(record)
                elif record.get("id") == "vv4_enable_origins_exclusive_features":
                    # The current VV4 base owns the complete Origins-style
                    # menu.  Standalone Full Mastery and Full Heal candidates
                    # remain historical evidence and are never selectable.
                    items.append(record)
                elif record.get("id") == "vv5_enable_origins_exclusive_features":
                    # Task9 is the sole production owner of the VV5 action
                    # IDs. Historical Full Mastery/Running candidates remain
                    # withdrawn evidence and are never a legacy fallback.
                    items.append(_certified_vv5_task9_record(record))
                else:
                    items.append(record)
    # Full Heal/Cure All is implemented by the current VV3 Origins menu
    # payload, so its old standalone candidate must never be loaded as a
    # duplicate route.
    # The current public catalog owns the complete Origins-style upgrades
    # menu.  The former standalone VV1 Full Mastery candidate is retained as
    # historical evidence only and must not reappear as a selectable patch.
    for feature_path in ORIGINS_VILLAGE_WIDE_FEATURE_PATHS:
        if feature_path.is_file():
            record = json.loads(feature_path.read_text(encoding="utf-8"))
            if record.get("enabled", True):
                items.append(record)
    for feature_path in TEXT_CHANGES_FEATURE_PATHS:
        if feature_path.is_file():
            record = json.loads(feature_path.read_text(encoding="utf-8"))
            if record.get("enabled", True):
                items.append(record)
    for feature_path in NUMERIC_KEYS_FEATURE_PATHS:
        if feature_path.is_file():
            record = json.loads(feature_path.read_text(encoding="utf-8"))
            if record.get("enabled", True):
                items.append(record)
    for feature_path in RESTORE_MISSING_ISLAND_EVENTS_FEATURE_PATHS + EVERY_ISLAND_EVENT_FEATURE_PATHS:
        if feature_path.is_file():
            record = json.loads(feature_path.read_text(encoding="utf-8"))
            if record.get("enabled", True):
                items.append(record)
    for feature_path in SHOW_PARENTS_FEATURE_PATHS:
        if feature_path.is_file():
            record = json.loads(feature_path.read_text(encoding="utf-8"))
            if record.get("enabled", True):
                items.append(record)
    for feature_path in SORT_BY_FEATURE_PATHS:
        if feature_path.is_file():
            record = json.loads(feature_path.read_text(encoding="utf-8"))
            if record.get("enabled", True):
                items.append(record)
    for feature_path in (IMPROVED_PATHFINDING_FEATURE_PATHS + WATERING_BUILDS_FEATURE_PATHS
                         + FIX_HUTS_FEATURE_PATHS + LESSON_CAP_FEATURE_PATHS
                         + CHIEF_HOSPITAL_FEATURE_PATHS + VV2_TOTEMS_FEATURE_PATHS
                         + BOTH_FACTIONS_FEATURE_PATHS + FRUIT_TREE_TIMING_FEATURE_PATHS
                         + DIFFICULTY_FEATURE_PATHS + GENETICS_FEATURE_PATHS
                         + GREY_HAIR_FEATURE_PATHS + ORIGINAL_LOOK_FEATURE_PATHS
                         + UNICODE_TEXT_FEATURE_PATHS + UNICODE_FONT_FEATURE_PATHS
                         + TRANSLATIONS_FEATURE_PATHS + COPY_PASTE_FEATURE_PATHS
                         + SKIP_INTRO_FEATURE_PATHS + OVERVIEW_CLOUDS_FEATURE_PATHS
                         + HEATHENS_KEEP_MASKS_FEATURE_PATHS + FOG_LISTENING_FEATURE_PATHS + SKIN_TONES_FEATURE_PATHS
                         + DEVOTION_FAITH_FEATURE_PATHS + STATUE_HONORING_FEATURE_PATHS
                         + RECHARGE_GOD_POWERS_FEATURE_PATHS + STATUE_POLISHING_FEATURE_PATHS
                         + ESTEEMED_ELDERS_FEATURE_PATHS
                         + HEATHEN_AGING_FEATURE_PATHS + GRAVE_MASKS_FEATURE_PATHS + FOUNDER_X_BUTTONS_FEATURE_PATHS
                         + DIVINE_ENERGY_CAP_FEATURE_PATHS + SHARP_PICTURE_FEATURE_PATHS + BIG_WINDOW_FEATURE_PATHS
                         + NO_RACING_FEATURE_PATHS
                         + ALL_CHILDREN_COLLECT_FEATURE_PATHS + TIME_CONTROLS_FEATURE_PATHS
                         + FRATERNAL_TWINS_FEATURE_PATHS
                         + PAIN_TOTEM_FEATURE_PATHS
                         + TECH_COST_MULTIPLIER_FEATURE_PATHS + HUNGRIER_VILLAGERS_FEATURE_PATHS
                         + SICKNESS_FEATURE_PATHS
                         + SCIENCE_COLLECTIBLES_FEATURE_PATHS + ONE_TIME_COLLECTIBLES_FEATURE_PATHS
                         + CLASSIC_DIFFICULTY_FEATURE_PATHS + COLLECTIBLE_SPAWN_FEATURE_PATHS
                         + YELLOW_FRUIT_FEATURE_PATHS + LEGACY_OF_ISOLA_FEATURE_PATHS
                         + LOUDER_FLUTES_FEATURE_PATHS + CHILDREN_PLAY_FEATURE_PATHS
                         + GENDER_PRESENTATION_FEATURE_PATHS
                         + ISLAND_FREQUENCY_FEATURE_PATHS + RUNTIME_SLIDER_FEATURE_PATHS
                         + VILLAGE_SOLIDARITY_FEATURE_PATHS
                         + CUSTOM_STUFF_FEATURE_PATHS
                         + ISLAND_EVENTS_SCALE_FEATURE_PATHS
                         + SCROLLING_POPUPS_FEATURE_PATHS + MORE_ISLAND_EVENTS_FEATURE_PATHS
                         + EVENT_COLLECTION_FEATURE_PATHS + ISLAND_EVENT_CONTENT_FEATURE_PATHS
                         + HEATHENS_IN_ISLAND_EVENTS_FEATURE_PATHS
                         + CLOTH_SACKS_FEATURE_PATHS):
        if feature_path.is_file():
            record = json.loads(feature_path.read_text(encoding="utf-8"))
            if record.get("enabled", True):
                items.append(record)
    for feature_path in (PLAYING_IN_THE_DIRT_FEATURE_PATHS + DEVOTED_SOUL_EPITAPH_FEATURE_PATHS
                         + APPRENTICE_GRAVES_FEATURE_PATHS + FAITH_LOSS_FEATURE_PATHS
                         + NEW_HEATHENS_FAITH_FEATURE_PATHS + HEATHEN_NOTICE_FEATURE_PATHS
                         + PUDDLES_BY_THE_LAKE_FEATURE_PATHS + HOVEL_MEMORIAL_ACTIONS_FEATURE_PATHS
                         + PREFERRED_JOB_GRAVES_FEATURE_PATHS
                         + STORY_CHEAT_UPGRADES_FEATURE_PATHS
                         + STORY_COSTS_TECH_POINTS_FEATURE_PATHS + REVIVE_FROM_GRAVES_FEATURE_PATHS
                         + CAUSE_OF_DEATH_FEATURE_PATHS + LAST_NAMES_FEATURE_PATHS
                         + ISLAND_EVENTS_FEATURE_PATHS + GAME_LOG_FEATURE_PATHS):
        if feature_path.is_file():
            record = json.loads(feature_path.read_text(encoding="utf-8"))
            if record.get("enabled", True):
                items.append(record)
    for population_256_path in POPULATION_256_FEATURE_PATHS:
        if population_256_path.is_file():
            record = json.loads(population_256_path.read_text(encoding="utf-8"))
            if record.get("enabled", True):
                items.append(record)
    if STATISTICS_FEATURES_PATH.is_file():
        statistics = json.loads(
            STATISTICS_FEATURES_PATH.read_text(encoding="utf-8")
        )
        items.extend(statistics.get("features", []))
    for parentage_path in PARENTAGE_FEATURES_PATHS:
        if parentage_path.is_file():
            parentage = json.loads(parentage_path.read_text(encoding="utf-8"))
            items.extend(parentage.get("features", []))
    if include_expanded_time_warp:
        items.extend(_certified_expanded_time_warp_records())
    enriched: list[FunPatch] = []
    for item in items:
        # Keep machine-readable transparency coverage available to the
        # renderer even for older manifests that only supplied a description.
        record = dict(item)
        record.setdefault("behavior_changes", [record.get("description", "")])
        record.setdefault(
            "explicit_non_changes",
            record.get("exclusions", []),
        )
        record.setdefault(
            "evidence_status",
            "static source/manifest verification performed; runtime/player confirmation pending",
        )
        enriched.append(FunPatch(record))
    return enriched


def load_fun_patches(
    *, include_expanded_time_warp: bool = False
) -> list[FunPatch]:
    patches = _load_fun_patch_records(
        include_expanded_time_warp=include_expanded_time_warp
    )
    validate_fun_patch_catalog(patches)
    from transparency import validate_feature_transparency_metadata

    validate_feature_transparency_metadata(patches)
    return patches


def load_public_fun_patches() -> list[FunPatch]:
    """Return every user-selectable current per-game patch.

    The Origins base records remain internal prerequisites.  The public chooser
    exposes the five village-wide menu records alongside the ordinary
    per-game patches, while withdrawn standalone Full Mastery and duplicate
    Origins records remain absent from the catalog.
    """

    catalog = {patch.id: patch for patch in load_fun_patches()}
    missing = [
        patch_id
        for patch_id in PUBLIC_ORIGINS_VILLAGE_WIDE_PATCH_IDS
        if patch_id not in catalog
    ]
    if missing:
        raise PatcherError(
            "Current Origins-style upgrades-menu records are unavailable: "
            + ", ".join(missing)
        )
    return [
        patch
        for patch in load_fun_patches()
        if patch.id not in INTERNAL_ORIGINS_BASE_FEATURE_ID_SET
    ]


def _dependency_ids(patch: FunPatch) -> tuple[str, ...]:
    """Return a normalized, deterministic dependency list for a feature."""
    raw = patch.raw.get("dependencies", ())
    if isinstance(raw, str):
        raw = (raw,)
    if not isinstance(raw, (list, tuple)):
        raise PatcherError(
            f"Invalid dependencies for {patch.id}: expected a list of feature IDs."
        )
    result: list[str] = []
    seen: set[str] = set()
    for dependency in raw:
        if not isinstance(dependency, str) or not dependency.strip():
            raise PatcherError(
                f"Invalid dependency on {patch.id}: feature IDs must be non-empty strings."
            )
        dependency = dependency.strip()
        if dependency not in seen:
            seen.add(dependency)
            result.append(dependency)
    return tuple(result)


def _needs_on(patch: FunPatch) -> tuple[tuple[str, str], ...]:
    """Return a feature's optional prerequisites: (feature id, what for).

    ``needs_on`` is the manifest field for a patch that works without another
    patch but does less: the other patch must be ON for the named part of
    this one to happen.  Unlike ``dependencies`` it never ticks or unticks
    anything; it is the wording the player reads under the description.
    """
    raw = patch.raw.get("needs_on", ())
    if not isinstance(raw, (list, tuple)):
        raise PatcherError(
            f"Invalid needs_on for {patch.id}: expected a list of {{id, for}} entries."
        )
    result: list[tuple[str, str]] = []
    for entry in raw:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("id"), str)
            or not entry["id"].strip()
            or not isinstance(entry.get("for"), str)
            or not entry["for"].strip()
        ):
            raise PatcherError(
                f"Invalid needs_on entry on {patch.id}: each needs an id and a for."
            )
        without = entry.get("without")
        if without is not None and (not isinstance(without, str) or not without.strip()):
            raise PatcherError(
                f"Invalid needs_on entry on {patch.id}: 'without' must be a sentence."
            )
        alternatives = entry.get("or", [])
        if not isinstance(alternatives, list) or not all(
            isinstance(item, str) and item.strip() for item in alternatives
        ):
            raise PatcherError(
                f"Invalid needs_on entry on {patch.id}: 'or' must list feature IDs."
            )
        result.append((entry["id"].strip(), entry["for"].strip()))
    return tuple(result)


def _needs_on_without(patch: FunPatch, dependency_id: str) -> str | None:
    """What stops working when a ``needs_on`` entry is unmet, if anything.

    Most entries only make a patch do less, which the confirmation says once
    for all of them. An entry whose absence breaks something -- 256 Villagers
    cannot load a village the base game's exactly-150-villager save bug has
    already damaged without Fix Vanilla Bugs (Codex, #512 review) -- carries
    that in ``without``, and the confirmation states it instead of promising
    the patch will still work.
    """
    for entry in patch.raw.get("needs_on", ()) or ():
        if isinstance(entry, dict) and str(entry.get("id", "")).strip() == dependency_id:
            without = entry.get("without")
            return without.strip() if isinstance(without, str) else None
    return None


def _needs_on_alternatives(patch: FunPatch, dependency_id: str) -> tuple[str, ...]:
    """The patches that serve a ``needs_on`` entry as well as its own ``id``.

    Codex (#512 review): Cause of Death names the village for the logs at
    every save, as Village Statistics does, so the parentage log's
    Statistics entry lists it under ``or``. With either ticked the entry is
    met: the confirmation must not tell the player the log does less when it
    does not.
    """
    for entry in patch.raw.get("needs_on", ()) or ():
        if isinstance(entry, dict) and str(entry.get("id", "")).strip() == dependency_id:
            return tuple(item.strip() for item in entry.get("or", []) or [])
    return ()


def patch_requirements(
    patch: FunPatch, catalog: list[FunPatch] | tuple[FunPatch, ...]
) -> tuple[str, ...]:
    """The sentences that say which other patches must be on for this one.

    The owner's rule: every patch description, in every game, states in bold
    which patches need to be on for it to work, so the player never learns
    it from a missing feature.  The sentences come from the manifests --
    ``dependencies`` (hard: the GUI ticks and unticks them together),
    ``needs_on`` (functional: this patch does less with the other off) and
    the reverse of both, found by scanning the catalog -- so a new
    dependency cannot ship without its sentence.  A patch that needs
    nothing says so; the internal Origins base is never named as a patch to
    tick, because the patcher includes it by itself.
    """
    by_id = {other.id: other for other in catalog}
    hard = [
        dependency_id
        for dependency_id in _dependency_ids(patch)
        if dependency_id in by_id
        and dependency_id not in INTERNAL_ORIGINS_BASE_FEATURE_ID_SET
    ]
    uses_origins_base = any(
        dependency_id in INTERNAL_ORIGINS_BASE_FEATURE_ID_SET
        for dependency_id in _dependency_ids(patch)
    )
    soft = _needs_on(patch)
    for dependency_id, _ in soft:
        for named in (dependency_id, *_needs_on_alternatives(patch, dependency_id)):
            if named not in by_id:
                raise PatcherError(
                    f"{patch.id} needs_on names an unknown patch: {named}"
                )
            if by_id[named].game_id != patch.game_id:
                raise PatcherError(
                    f"{patch.id} needs_on names a patch of another game: {named}"
                )
    lines: list[str] = []
    for dependency_id in hard:
        lines.append(
            f"Requires {by_id[dependency_id].name}: ticking this ticks it, "
            "and unticking it unticks this."
        )
    for dependency_id, purpose in soft:
        alternatives = _needs_on_alternatives(patch, dependency_id)
        either = "".join(f" or {by_id[other].name}" for other in alternatives)
        lines.append(f"Needs {by_id[dependency_id].name}{either} on for {purpose}.")
    if not lines:
        lines.append(
            "Requires no other patch to be ticked"
            + (
                "; the Origins-exclusive base it runs on is included automatically."
                if uses_origins_base
                else "."
            )
        )
    elif uses_origins_base:
        lines.append(
            "The Origins-exclusive base it runs on is included automatically."
        )
    soft_ids = {dependency_id for dependency_id, _ in soft}
    for other in catalog:
        if other.id == patch.id:
            continue
        if patch.id in _dependency_ids(other):
            lines.append(f"Needed by {other.name}: unticking this unticks it.")
        for dependency_id, purpose in _needs_on(other):
            if dependency_id == patch.id and other.id not in soft_ids:
                lines.append(f"Needed by {other.name} for {purpose}.")
    return tuple(lines)


def unmet_needs_on(
    selected_ids: list[str] | tuple[str, ...],
    catalog: list[FunPatch] | tuple[FunPatch, ...],
) -> tuple[tuple[str, str, str], ...]:
    """The co-required patches that are switched off for this selection.

    ``needs_on`` is the functional relationship: the selected patch still
    applies and still works with the named patch off, it simply does less --
    the parentage log, for instance, is written correctly but unlabelled
    without Village Statistics.  That is worth telling the player before the
    patch runs, and it is NOT a reason to refuse: the owner's rule is confirm,
    do not hard-block.

    ``dependencies`` is the hard relationship and is deliberately not reported
    here; the GUI ticks and unticks those together, so they cannot be unmet.

    Returns one ``(patch name, missing patch name, purpose)`` per unmet pair,
    ordered by the catalog so the dialog reads in the same order as the list
    the player just ticked.
    """
    chosen = set(selected_ids)
    by_id = {patch.id: patch for patch in catalog}
    unmet: list[tuple[str, str, str]] = []
    for patch in catalog:
        if patch.id not in chosen:
            continue
        for dependency_id, purpose in _needs_on(patch):
            if dependency_id in chosen or any(
                other in chosen for other in _needs_on_alternatives(patch, dependency_id)
            ):
                continue
            other = by_id.get(dependency_id)
            if other is None:
                raise PatcherError(
                    f"{patch.id} needs_on names an unknown patch: {dependency_id}"
                )
            unmet.append((patch.name, other.name, purpose))
    return tuple(unmet)


def unmet_needs_on_text(
    selected_ids: list[str] | tuple[str, ...],
    catalog: list[FunPatch] | tuple[FunPatch, ...],
) -> str:
    """``unmet_needs_on`` as the body of a confirmation dialog.

    Empty when nothing is unmet, so a caller can treat the empty string as
    "nothing to confirm".
    """
    unmet = unmet_needs_on(selected_ids, catalog)
    if not unmet:
        return ""
    # What breaks, and what else would serve, per unmet pair, from the
    # entries themselves.
    breaks: dict[tuple[str, str, str], str] = {}
    either: dict[tuple[str, str, str], str] = {}
    chosen = set(selected_ids)
    by_id = {patch.id: patch for patch in catalog}
    for patch in catalog:
        if patch.id not in chosen:
            continue
        for dependency_id, purpose in _needs_on(patch):
            if dependency_id not in by_id:
                continue
            row = (patch.name, by_id[dependency_id].name, purpose)
            without = _needs_on_without(patch, dependency_id)
            if without is not None:
                breaks[row] = without
            either[row] = "".join(
                f" or {by_id[other].name}"
                for other in _needs_on_alternatives(patch, dependency_id)
                if other in by_id
            )
    lines = [
        "These patches are ticked, but a patch they work with is not:",
        "",
    ]
    for row in unmet:
        name, missing, purpose = row
        lines.append(f"- {name}")
        lines.append(f"    needs {missing}{either.get(row, '')} on for {purpose}.")
        if row in breaks:
            lines.append(f"    Without it: {breaks[row]}")
        lines.append("")
    if any(row not in breaks for row in unmet):
        lines.append(
            ("The others" if breaks else "They")
            + " will still be applied and will still work; they just do less "
            "with the other patch off."
        )
    if breaks:
        lines.append(
            "Read each \"Without it\" line: those patches will still be applied, "
            "but what it names will not work."
        )
    lines.append("")
    lines.append("Patch the games anyway?")
    return "\n".join(lines)


def patch_requirement_text(
    patch: FunPatch, catalog: list[FunPatch] | tuple[FunPatch, ...]
) -> str:
    """``patch_requirements`` as one paragraph, for a label or a document."""
    return " ".join(patch_requirements(patch, catalog))


def conflict_ids(patch: FunPatch) -> tuple[str, ...]:
    """The patches this one can never be built with (its "conflicts"), for the window."""
    return _conflict_ids(patch)


def _conflict_ids(patch: FunPatch) -> tuple[str, ...]:
    """Return normalized optional-patch conflict IDs."""
    raw = patch.raw.get("conflicts", ())
    if isinstance(raw, str):
        raw = (raw,)
    if not isinstance(raw, (list, tuple)):
        raise PatcherError(
            f"Invalid conflicts for {patch.id}: expected a list of feature IDs."
        )
    result: list[str] = []
    seen: set[str] = set()
    for conflict in raw:
        if not isinstance(conflict, str) or not conflict.strip():
            raise PatcherError(
                f"Invalid conflict on {patch.id}: feature IDs must be non-empty strings."
            )
        conflict = conflict.strip()
        if conflict == patch.id:
            raise PatcherError(f"Optional patch {patch.id} cannot conflict with itself.")
        if conflict not in seen:
            seen.add(conflict)
            result.append(conflict)
    return tuple(result)


def validate_fun_patch_catalog(
    patches: list[FunPatch] | tuple[FunPatch, ...] | None = None,
) -> None:
    """Validate feature IDs and dependency declarations before any output is written."""
    catalog = _load_fun_patch_records() if patches is None else list(patches)
    by_id: dict[str, FunPatch] = {}
    for patch in catalog:
        if not isinstance(patch.id, str) or not patch.id.strip():
            raise PatcherError("Every optional patch must have a non-empty ID.")
        if patch.id in by_id:
            raise PatcherError(f"Duplicate optional patch ID: {patch.id}")
        by_id[patch.id] = patch
    for patch in catalog:
        transaction = patch.raw.get("pe_append_transaction")
        if transaction is not None:
            if not isinstance(transaction, dict) or not isinstance(
                transaction.get("layouts"), dict
            ):
                raise PatcherError(
                    f"{patch.name} ({patch.id}) has a malformed pe_append_transaction."
                )
            for mode_id, layout in transaction["layouts"].items():
                if not isinstance(mode_id, str) or not isinstance(layout, dict):
                    raise PatcherError(
                        f"{patch.name} ({patch.id}) has a malformed append layout."
                    )
                try:
                    original_size = int(layout["original_file_size"], 0)
                    append_offset = int(layout["append_offset"], 0)
                    append_source = layout.get("append_source")
                    append_bytes = (
                        bytes.fromhex(layout["append_bytes"])
                        if "append_bytes" in layout
                        else b""
                    )
                    header_patches = layout["header_patches"]
                except (KeyError, TypeError, ValueError) as exc:
                    raise PatcherError(
                        f"{patch.name} ({patch.id}) has an invalid {mode_id} append layout."
                    ) from exc
                if (
                    original_size != append_offset
                    or (
                        not append_bytes
                        and append_source
                        not in {
                        "generated:vv4_full_heal_page",
                        "generated:vv3_individual_full_mastery_page",
                        "generated:vv5_individual_running_page",
                        "generated:vv3_expanded_time_warp_page",
                        "generated:vv1_birth_control_page",
                        }
                    )
                    or (append_bytes and len(append_bytes) % 0x1000)
                    or not isinstance(header_patches, list)
                ):
                    raise PatcherError(
                        f"{patch.name} ({patch.id}) has unsafe {mode_id} append geometry."
                    )
                if append_source == "generated:vv3_individual_full_mastery_page" and patch.id != VV3_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID:
                    raise PatcherError("VV3 individual Full Mastery generated append source is owner-bound.")
                if append_source == "generated:vv5_individual_running_page" and patch.id != VV5_INDIVIDUAL_RUNNING_CANDIDATE_ID:
                    raise PatcherError("VV5 individual Running generated append source is owner-bound.")
                if append_source == "generated:vv3_expanded_time_warp_page" and patch.id != EXPANDED_TIME_WARP_IDS["vv3"]:
                    raise PatcherError("VV3 Expanded Time Warp generated append source is owner-bound.")
                if append_source == "generated:vv1_birth_control_page" and patch.id != "vv1_birth_control":
                    raise PatcherError("VV1 Birth Control generated append source is owner-bound.")
                for item in header_patches:
                    if not isinstance(item, dict):
                        raise PatcherError(
                            f"{patch.name} ({patch.id}) has a non-object append header patch."
                        )
                    before = _patch_bytes(item, "before")
                    after = _patch_bytes(item, "after")
                    if len(before) != len(after) or not item.get("purpose"):
                        raise PatcherError(
                            f"{patch.name} ({patch.id}) has an invalid append header guard."
                        )
            compositions = transaction.get("composition_overlays", {})
            if not isinstance(compositions, dict):
                raise PatcherError(
                    f"{patch.name} ({patch.id}) has malformed composition overlays."
                )
            for base_id, overlay in compositions.items():
                # When the base is present it must belong to the same game, so a
                # declaration cannot name a feature of another one. It is only
                # checked when present, because this validator also runs over
                # filtered catalogs -- resolve_fun_patch_ids passes a subset in
                # which an internal Origins base is absent, and requiring it
                # there rejected the shipped VV1 pairing outright. The
                # byte-level guarantees do not depend on this: they are enforced
                # per overlay when it is applied, against the bytes actually
                # present.
                base = by_id.get(base_id)
                if base is not None and base.game_id != patch.game_id:
                    raise PatcherError(
                        f"{patch.name} ({patch.id}) declares a composition overlay "
                        f"on {base_id}, which belongs to a different game."
                    )
                if not isinstance(overlay, dict) or overlay.get("base_feature") != base_id:
                    raise PatcherError(
                        f"{patch.name} ({patch.id}) composition overlay "
                        "base-feature contract is malformed."
                    )
                try:
                    overlay_offset = int(overlay["overlay_offset"], 0)
                    overlay_length = int(overlay["overlay_length"])
                    page_va = int(overlay["page_virtual_address"], 0)
                    preimage = overlay["overlay_preimage"]
                except (KeyError, TypeError, ValueError) as exc:
                    raise PatcherError("VV1 composition overlay geometry is malformed.") from exc
                # VV1 Birth Control's overlay is certified byte for byte: its
                # exact offset, page VA, generated source, page digest and the
                # three hook offsets it rewrites. That certification is about
                # THAT artifact and is kept exactly as it was -- a second
                # feature using the same mechanism must not loosen it.
                #
                # It is scoped to that feature rather than applied to every
                # overlay, because these constants describe one page in one
                # game. Any other overlay is held to the structural guarantees
                # instead, which are what actually make an overlay safe: a
                # 0x400-aligned range inside the file, a declared zero-fill
                # preimage matching the bytes really present, and a page whose
                # remainder is zero. Those are enforced per overlay in
                # _apply_composition_overlay when it is applied.
                if patch.id == VV1_BIRTH_CONTROL_ID and (
                    overlay_offset != 0x8EC00
                    or overlay_length != 0x400
                    or overlay_offset + overlay_length != 0x8F000
                    or page_va != 0x490C00
                    or overlay.get("append_source") != "generated:vv1_birth_control_page"
                    or overlay.get("page_sha256") != "35654DF46207999FB1110F8DC73C25A2B52F3A6910ABCF344295EF04C10A493A"
                    or overlay.get("hook_offsets") != ["0x3DD03", "0x477FA", "0x39C83"]
                ):
                    raise PatcherError("VV1 composition overlay geometry/source contract drifted.")
                if overlay_length <= 0 or overlay_offset < 0 or overlay_offset % 0x400:
                    raise PatcherError(
                        f"{patch.name} ({patch.id}) composition overlay must use a "
                        "positive 0x400-aligned range."
                    )
                # The declared digest must be the digest of that many zero
                # bytes. It was written down as a literal, which is the digest
                # of 0x400 zeros and therefore correct only for an overlay of
                # exactly that length -- a property of the length, not of VV1.
                # Computing it keeps the check for every overlay, at any
                # length, instead of passing only the one whose constant
                # happened to be pinned.
                if (
                    not isinstance(preimage, dict)
                    or preimage.get("kind") != "zero_fill"
                    or preimage.get("length") != overlay_length
                    or preimage.get("sha256")
                    != hashlib.sha256(bytes(overlay_length)).hexdigest().upper()
                ):
                    raise PatcherError(
                        f"{patch.name} ({patch.id}) composition overlay zero "
                        "preimage contract drifted."
                    )
        overrides = patch.raw.get("patch_mode_overrides", {})
        if not isinstance(overrides, dict):
            raise PatcherError(
                f"{patch.name} ({patch.id}) patch_mode_overrides must be an object."
            )
        for mode_id, mode_patches in overrides.items():
            if not isinstance(mode_id, str) or not isinstance(mode_patches, list):
                raise PatcherError(
                    f"{patch.name} ({patch.id}) has malformed patch_mode_overrides."
                )
            for mode_patch in mode_patches:
                if not isinstance(mode_patch, dict):
                    raise PatcherError(
                        f"{patch.name} ({patch.id}) has a non-object mode override."
                    )
                try:
                    before = _patch_bytes(mode_patch, "before")
                    after = _patch_bytes(mode_patch, "after")
                except (KeyError, ValueError, TypeError) as exc:
                    raise PatcherError(
                        f"{patch.name} ({patch.id}) has a malformed {mode_id} override."
                    ) from exc
                if len(before) != len(after) or not mode_patch.get("purpose"):
                    raise PatcherError(
                        f"{patch.name} ({patch.id}) has an invalid {mode_id} override length/purpose."
                    )
        for dependency_id in _dependency_ids(patch):
            dependency = by_id.get(dependency_id)
            if dependency is None:
                raise PatcherError(
                    f"{patch.name} ({patch.id}) requires missing prerequisite {dependency_id}."
                )
            if dependency.game_id != patch.game_id:
                raise PatcherError(
                    f"{patch.name} ({patch.id}) cannot depend on {dependency_id}: "
                    "prerequisites must target the same game."
                )
        for conflict_id in _conflict_ids(patch):
            conflict = by_id.get(conflict_id)
            if conflict is None:
                raise PatcherError(
                    f"{patch.name} ({patch.id}) declares missing conflict {conflict_id}."
                )
            if conflict.game_id != patch.game_id:
                raise PatcherError(
                    f"{patch.name} ({patch.id}) cannot conflict with {conflict_id}: "
                    "conflicts must target the same game."
                )
    # A complete DFS catches cycles while retaining a useful feature path.
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(feature_id: str, path: tuple[str, ...] = ()) -> None:
        if feature_id in visiting:
            cycle = " -> ".join((*path, feature_id))
            raise PatcherError(f"Optional patch dependency cycle: {cycle}")
        if feature_id in visited:
            return
        visiting.add(feature_id)
        patch = by_id[feature_id]
        for dependency_id in _dependency_ids(patch):
            visit(dependency_id, (*path, feature_id))
        visiting.remove(feature_id)
        visited.add(feature_id)

    for patch in sorted(catalog, key=lambda item: (item.name.casefold(), item.id)):
        visit(patch.id)


def resolve_fun_patch_ids(
    patch_ids: tuple[str, ...] | list[str],
    *,
    game_id: str | None = None,
    patches: list[FunPatch] | tuple[FunPatch, ...] | None = None,
) -> list[str]:
    """Return explicit selections in dependency-first order.

    The API is intentionally strict: callers must include every prerequisite in
    ``patch_ids``.  The GUI supplies the prerequisites automatically; rejecting
    an incomplete API/CLI selection prevents a partial output from being made.
    """
    catalog = list(load_fun_patches()) if patches is None else list(patches)
    validate_fun_patch_catalog(catalog)
    by_id = {patch.id: patch for patch in catalog}
    requested: list[str] = []
    seen: set[str] = set()
    for patch_id in patch_ids:
        if patch_id in seen:
            continue
        patch = by_id.get(patch_id)
        if patch is None:
            raise PatcherError(f"Unknown optional patch: {patch_id}")
        if game_id is not None and patch.game_id != game_id:
            raise PatcherError(
                f"{patch.name} is only available for {patch.game_id.upper()}."
            )
        seen.add(patch_id)
        requested.append(patch_id)
    requested_set = set(requested)
    # A public feature that depends on an Origins base owns that base as an
    # internal prerequisite.  It is intentionally not a second user-facing
    # checkbox or CLI choice, so it is resolved in rather than refused.
    #
    # This used to be gated on the five village-wide menu ids by name. Any
    # other public feature declaring the same dependency was refused instead of
    # resolved -- so a parentage tracker whose payload lives in the page Origins
    # appends could not be selected on its own, even though the base it needs is
    # exactly the kind of internal prerequisite this block exists to supply. The
    # gate is now the dependency itself, which is what the block was always
    # reasoning about.
    for patch_id in tuple(requested):
        if not (set(_dependency_ids(by_id[patch_id]))
                & INTERNAL_ORIGINS_BASE_FEATURE_ID_SET):
            continue
        for dependency_id in _dependency_ids(by_id[patch_id]):
            if (
                dependency_id in INTERNAL_ORIGINS_BASE_FEATURE_ID_SET
                and dependency_id in by_id
                and dependency_id not in requested_set
            ):
                requested.append(dependency_id)
                requested_set.add(dependency_id)
    for patch_id in requested:
        missing = [
            dependency_id
            for dependency_id in _dependency_ids(by_id[patch_id])
            if dependency_id not in requested_set
        ]
        if missing:
            if (
                patch_id == VV3_INDIVIDUAL_RUNNING_CANDIDATE_ID
                and missing == ["vv3_full_mastery_all_stage_a_candidate"]
            ):
                raise PatcherError(
                    "Grant Running to Selected Villager requires the VV3 Full Mastery "
                    "prerequisite (vv3_full_mastery_all_stage_a_candidate). Select "
                    "the prerequisite before creating output."
                )
            raise PatcherError(
                f"{by_id[patch_id].name} requires prerequisite(s): "
                + ", ".join(missing)
                + ". Select the prerequisite before creating output."
            )
    for patch_id in sorted(requested_set):
        conflicts = sorted(set(_conflict_ids(by_id[patch_id])) & requested_set)
        if conflicts:
            conflict_names = ", ".join(
                f"{by_id[item].name} ({item})" for item in conflicts
            )
            # Every way a selection arrives (the window's ticks, Select All, a
            # saved selection, the command line) reaches this before anything
            # is built, so a conflicting pair never patches anything.
            raise PatcherError(
                f"{by_id[patch_id].name} ({patch_id}) conflicts with {conflict_names}: "
                "they cannot be used together, so tick only one of them. Nothing was patched."
            )
    ordered: list[str] = []
    emitted: set[str] = set()

    def emit(feature_id: str) -> None:
        if feature_id in emitted:
            return
        patch = by_id[feature_id]
        for dependency_id in _dependency_ids(patch):
            emit(dependency_id)
        emitted.add(feature_id)
        ordered.append(feature_id)

    for feature_id in sorted(
        requested,
        key=lambda item: (by_id[item].name.casefold(), item),
    ):
        emit(feature_id)
    return ordered


def _validate_patch_bounds(
    data: bytes | bytearray,
    offset: int,
    length: int,
    *,
    label: str,
) -> None:
    """Reject malformed file offsets before Python slicing can wrap them."""
    if offset < 0 or length < 0 or offset > len(data) or length > len(data) - offset:
        raise PatcherError(
            f"{label} is outside the input buffer: offset {offset}, "
            f"length {length}, buffer {len(data)}."
        )


def _patch_bytes(patch: dict[str, Any], field: str) -> bytes:
    if field in patch:
        return bytes.fromhex(patch[field])
    if field == "before" and "before_fill" in patch:
        fill = bytes.fromhex(patch["before_fill"])
        length = int(patch["length"])
        if len(fill) != 1:
            raise PatcherError("Internal manifest error: before_fill must be one byte")
        return fill * length
    encoded_field = f"{field}_base64"
    if encoded_field in patch:
        return base64.b64decode(patch[encoded_field], validate=True)
    raise PatcherError(f"Internal manifest error: patch is missing {field}")


def _validate_vv3_individual_running_candidate(
    feature: FunPatch,
    selected_ids: set[str],
    patch_mode: str,
) -> None:
    """Fail closed on every immutable D166 individual-Running contract.

    This validator intentionally runs before any candidate-owned byte is
    applied.  Catalog exposure is separately pinned to the certified stock
    modes, and a direct API/CLI override must not bypass the exact two-range
    and Full-Mastery-chain guards.
    """
    raw = feature.raw
    if patch_mode in EXPANDED_PATCH_MODES:
        raise PatcherError(
            "VV3 individual Grant Running is stock-mode only; Expanded-256 is fail-closed."
        )
    if "vv3_full_mastery_all_stage_a_candidate" not in selected_ids:
        raise PatcherError(
            "VV3 individual Grant Running requires the certified VV3 Full Mastery chain."
        )
    if raw.get("dependencies") != ["vv3_full_mastery_all_stage_a_candidate"]:
        raise PatcherError("VV3 individual Grant Running dependency metadata is not certified.")
    chain = raw.get("base_chain")
    expected_chain = {
        "collection_pre_running_sha256": VV3_INDIVIDUAL_RUNNING_PINS["collection_pre_running"],
        "immediate_pre_running_sha256": VV3_INDIVIDUAL_RUNNING_PINS["immediate_pre_running"],
        "full_mastery_page_sha256": VV3_INDIVIDUAL_RUNNING_PINS["full_mastery_page"],
        "origins_payload_sha256": VV3_INDIVIDUAL_RUNNING_PINS["origins_payload"],
    }
    if not isinstance(chain, dict) or any(chain.get(key) != value for key, value in expected_chain.items()):
        raise PatcherError("VV3 individual Grant Running Full Mastery chain identity is not certified.")
    if "pe_append_transaction" in raw or raw.get("header_patches"):
        raise PatcherError(
            "VV3 individual Grant Running may not append a section or mutate PE headers."
        )
    patches = raw.get("patches")
    if not isinstance(patches, list) or len(patches) != 2:
        raise PatcherError("VV3 individual Grant Running must have exactly two mutation ranges.")
    hook, owned = patches
    if (
        hook.get("offset") != "0xA38C3"
        or _patch_bytes(hook, "before") != bytes.fromhex("83FB027525")
        or _patch_bytes(hook, "after") != bytes.fromhex("E938C02300")
        or hashlib.sha256(_patch_bytes(hook, "after")).hexdigest().upper()
        != VV3_INDIVIDUAL_RUNNING_PINS["hook"]
    ):
        raise PatcherError("VV3 individual Grant Running command-2 mutation is not certified.")
    try:
        owned_before = _patch_bytes(owned, "before")
        owned_after = _patch_bytes(owned, "after")
    except (KeyError, TypeError, ValueError) as exc:
        raise PatcherError("VV3 individual Grant Running owned region is malformed.") from exc
    if (
        owned.get("offset") != "0xCB900"
        or len(owned_before) != VV3_INDIVIDUAL_RUNNING_OWNED_LENGTH
        or len(owned_after) != VV3_INDIVIDUAL_RUNNING_OWNED_LENGTH
        or hashlib.sha256(owned_before).hexdigest().upper()
        != VV3_INDIVIDUAL_RUNNING_PINS["owned_before"]
        or hashlib.sha256(owned_after).hexdigest().upper()
        != VV3_INDIVIDUAL_RUNNING_PINS["owned_after"]
    ):
        raise PatcherError("VV3 individual Grant Running owned .vv3fm range is not certified.")
    if (
        owned.get("helper_length") != VV3_INDIVIDUAL_RUNNING_HELPER_LENGTH
        or owned.get("strings_length") != VV3_INDIVIDUAL_RUNNING_STRINGS_LENGTH
        or owned.get("helper_sha256") != VV3_INDIVIDUAL_RUNNING_PINS["helper"]
        or owned.get("strings_sha256") != VV3_INDIVIDUAL_RUNNING_PINS["strings"]
    ):
        raise PatcherError("VV3 individual Grant Running helper/string pins are not certified.")
    owned_region = raw.get("owned_region")
    transaction = raw.get("transaction_contract")
    if not isinstance(owned_region, dict) or not isinstance(transaction, dict):
        raise PatcherError("VV3 individual Grant Running canonical layout metadata is missing.")
    if owned_region.get("stack_frame") != VV3_INDIVIDUAL_RUNNING_STACK_FRAME:
        raise PatcherError("VV3 individual Grant Running stack-frame locals are not canonical.")
    if owned_region.get("canonical_blob_layout") != VV3_INDIVIDUAL_RUNNING_BLOB_LAYOUT:
        raise PatcherError("VV3 individual Grant Running helper/string layout is not canonical.")
    if transaction.get("stack_frame") != VV3_INDIVIDUAL_RUNNING_STACK_FRAME:
        raise PatcherError("VV3 individual Grant Running transaction stack-frame metadata is not canonical.")
    if transaction.get("canonical_blob_layout") != VV3_INDIVIDUAL_RUNNING_BLOB_LAYOUT:
        raise PatcherError("VV3 individual Grant Running transaction blob layout is not canonical.")
    if not _strict_manifest_value_equal(
        transaction,
        VV3_INDIVIDUAL_RUNNING_TRANSACTION_CONTRACT,
    ):
        raise PatcherError(
            "VV3 individual Grant Running Buy transaction contract is not certified."
        )
    expected_accounting = {
        "feature_owned_range_count": len(VV3_INDIVIDUAL_RUNNING_FEATURE_OWNED_RANGES),
        "feature_owned_ranges": [dict(item) for item in VV3_INDIVIDUAL_RUNNING_FEATURE_OWNED_RANGES],
        "physical_diff_range_count": 3,
        "checksum_range": {
            "raw_offset": "0x160",
            "length": 4,
            "purpose": "deterministic PE checksum recomputation",
            "per_mode": {
                mode: dict(pins)
                for mode, pins in VV3_INDIVIDUAL_RUNNING_CHECKSUM_PINS.items()
            },
        },
        "rule": VV3_INDIVIDUAL_RUNNING_MUTATION_ACCOUNTING_RULE,
    }
    if raw.get("mutation_accounting") != expected_accounting:
        raise PatcherError(
            "VV3 individual Grant Running mutation accounting is not immutable."
        )
    if raw.get("result_messages") != VV3_INDIVIDUAL_RUNNING_RESULT_MESSAGES:
        raise PatcherError(
            "VV3 individual Grant Running result-message metadata is not immutable."
        )
    if b"\xFC\x0F" in owned_after or b"\x94\x0E" in owned_after:
        raise PatcherError("VV3 individual Grant Running may not access Dislikes or +0xE94.")


def _vv3_full_heal_resource_tree(data: bytes) -> tuple[dict[str, Any], dict[tuple[int, int, int], tuple[int, int, bytes]]]:
    """Parse the numeric RT_DIALOG tree without following arbitrary pointers."""
    if data[:2] != b"MZ":
        raise PatcherError("VV3 Full Heal companion is not a PE image.")
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_offset : pe_offset + 4] != b"PE\0\0":
        raise PatcherError("VV3 Full Heal companion PE signature is invalid.")
    section_count = struct.unpack_from("<H", data, pe_offset + 6)[0]
    optional_size = struct.unpack_from("<H", data, pe_offset + 20)[0]
    section_table = pe_offset + 24 + optional_size
    sections: dict[str, tuple[int, int, int, int]] = {}
    for index in range(section_count):
        entry = section_table + index * 40
        name = data[entry : entry + 8].rstrip(b"\0").decode("ascii", errors="strict")
        sections[name] = (
            struct.unpack_from("<I", data, entry + 20)[0],
            struct.unpack_from("<I", data, entry + 16)[0],
            struct.unpack_from("<I", data, entry + 12)[0],
            struct.unpack_from("<I", data, entry + 8)[0],
        )
    if ".rsrc" not in sections:
        raise PatcherError("VV3 Full Heal companion has no .rsrc section.")
    raw_offset, raw_size, rva, virtual_size = sections[".rsrc"]
    if raw_offset != 0x14600 or rva != 0x17000 or virtual_size != 0x33660 or raw_size not in (0x33800, 0x33A00):
        raise PatcherError("VV3 Full Heal companion .rsrc layout is not certified.")
    section = data[raw_offset : raw_offset + raw_size]
    leaves: dict[tuple[int, int, int], tuple[int, int, bytes]] = {}

    def walk(directory: int, path: tuple[int, ...]) -> None:
        named, ids = struct.unpack_from("<HH", section, directory + 12)
        for index in range(named + ids):
            entry = directory + 16 + index * 8
            name, child = struct.unpack_from("<II", section, entry)
            if name & 0x80000000:
                raise PatcherError("VV3 Full Heal resource tree contains a named node.")
            if child & 0x80000000:
                walk(child & 0x7FFFFFFF, path + (name,))
                continue
            data_entry = child & 0x7FFFFFFF
            data_rva, size = struct.unpack_from("<II", section, data_entry)
            data_raw = raw_offset + (data_rva - rva)
            if data_raw < raw_offset or data_raw + size > raw_offset + raw_size:
                raise PatcherError("VV3 Full Heal resource data escapes .rsrc.")
            if len(path) != 2:
                raise PatcherError("VV3 Full Heal resource leaf path is not type/id/language.")
            leaves[(path[0], path[1], name)] = (data_raw, size, data[data_raw : data_raw + size])

    walk(0, ())
    return {"raw_offset": raw_offset, "raw_size": raw_size, "rva": rva, "virtual_size": virtual_size, "section_table": section_table}, leaves


def _vv3_full_heal_dialog_walk(blob: bytes, expected_items: int, expected_end: int) -> list[tuple[int, int]]:
    """Return item title spans for strict DIALOGEX counts/ends."""
    if len(blob) < 26 or struct.unpack_from("<H", blob, 0)[0] != 1 or blob[2:4] != b"\xff\xff":
        raise PatcherError("VV3 Full Heal target is not DIALOGEX.")
    if struct.unpack_from("<H", blob, 16)[0] != expected_items:
        raise PatcherError("VV3 Full Heal DIALOGEX item count is not certified.")

    def skip(cursor: int) -> tuple[int, bytes]:
        first = struct.unpack_from("<H", blob, cursor)[0]
        if first == 0:
            return cursor + 2, blob[cursor : cursor + 2]
        if first == 0xFFFF:
            return cursor + 4, blob[cursor : cursor + 4]
        start = cursor
        cursor += 2
        while struct.unpack_from("<H", blob, cursor)[0] != 0:
            cursor += 2
        return cursor + 2, blob[start : cursor + 2]

    cursor = 26
    for _ in range(3):
        cursor, _ = skip(cursor)
    cursor += 6
    cursor = (cursor + 3) & ~3
    spans: list[tuple[int, int]] = []
    for _ in range(expected_items):
        cursor = (cursor + 3) & ~3
        if cursor + 24 > len(blob):
            raise PatcherError("VV3 Full Heal DIALOGEX item header is truncated.")
        cursor += 24
        cursor, _ = skip(cursor)
        title_start = cursor
        cursor, _ = skip(cursor)
        if cursor + 2 > len(blob):
            raise PatcherError("VV3 Full Heal DIALOGEX creation length is truncated.")
        words = struct.unpack_from("<H", blob, cursor)[0]
        cursor += 2 + words * 2
        cursor = (cursor + 3) & ~3
        spans.append((title_start, cursor))
    if cursor != expected_end:
        raise PatcherError("VV3 Full Heal DIALOGEX exact end is not certified.")
    return spans


def _vv3_full_heal_rsrc_ranges(data: bytes) -> tuple[tuple[int, int], ...]:
    meta, leaves = _vv3_full_heal_resource_tree(data)
    ranges: list[tuple[int, int]] = []
    for resource_id, expected_size in ((201, 0x99C), (203, 0x788)):
        raw, size, blob = leaves[(5, resource_id, 1033)]
        if size != expected_size:
            raise PatcherError("VV3 Full Heal target dialog size is not certified.")
        ranges.append((raw, size))
    return tuple(ranges)


def _validate_vv3_full_heal_companion_transform() -> None:
    base = VV3_FULL_HEAL_BASE_DLL_PATH.read_bytes() if VV3_FULL_HEAL_BASE_DLL_PATH.is_file() else b""
    candidate = VV3_FULL_HEAL_DLL_PATH.read_bytes() if VV3_FULL_HEAL_DLL_PATH.is_file() else b""
    if len(base) != VV3_FULL_HEAL_DLL_SIZE or hashlib.sha256(base).hexdigest().upper() != VV3_FULL_HEAL_BASE_DLL_SHA256:
        raise PatcherError("VV3 Full Heal dependency DLL preimage is not certified.")
    if len(candidate) != VV3_FULL_HEAL_DLL_SIZE or hashlib.sha256(candidate).hexdigest().upper() != VV3_FULL_HEAL_DLL_SHA256:
        raise PatcherError("VV3 Full Heal replacement DLL is not certified.")
    base_meta, base_leaves = _vv3_full_heal_resource_tree(base)
    cand_meta, cand_leaves = _vv3_full_heal_resource_tree(candidate)
    if cand_meta["raw_offset"] != base_meta["raw_offset"] or cand_meta["rva"] != base_meta["rva"] or cand_meta["virtual_size"] != base_meta["virtual_size"] or cand_meta["raw_size"] != 0x33800:
        raise PatcherError("VV3 Full Heal replacement DLL .rsrc repack layout is not certified.")
    if len(candidate) != 298496 or len(base) != 298496:
        raise PatcherError("VV3 Full Heal replacement DLL size transition is not certified.")
    # Every non-resource byte and every section-header byte are immutable;
    # this rejects the malformed Playtest 9 in-place DLL.
    for offset, before in enumerate(base):
        if offset >= len(candidate):
            raise PatcherError("VV3 Full Heal replacement DLL was truncated.")
        if before == candidate[offset]:
            continue
        if 0x14600 <= offset < 0x14600 + 0x33800:
            continue
        raise PatcherError("VV3 Full Heal replacement DLL changed non-resource bytes.")
    for path, (raw, size, blob) in base_leaves.items():
        if path not in cand_leaves:
            raise PatcherError("VV3 Full Heal replacement DLL resource leaf set changed.")
        cand_raw, cand_size, cand_blob = cand_leaves[path]
        if path == (5, 202, 1033):
            _vv3_full_heal_dialog_walk(blob, 21, 0x450)
            _vv3_full_heal_dialog_walk(cand_blob, 21, 0x450)
            if cand_raw != 0x4705C or raw != 0x47058:
                raise PatcherError("VV3 Full Heal resource 202 relocation is not certified.")
            if cand_blob != blob:
                raise PatcherError("VV3 Full Heal resource 202 changed.")
        elif path in ((5, 201, 1033), (5, 203, 1033)):
            expected_items = 46 if path[1] == 201 else 36
            expected_end = 0x99C if path[1] == 201 else 0x788
            _vv3_full_heal_dialog_walk(blob, expected_items, len(blob))
            _vv3_full_heal_dialog_walk(cand_blob, expected_items, expected_end)
            expected_raw = 0x466C0 if path[1] == 201 else 0x474D8
            if cand_raw != expected_raw:
                raise PatcherError("VV3 Full Heal target dialog relocation is not certified.")
            old_label = "Cure all Villagers".encode("utf-16le") + b"\0\0"
            new_label = "Full Heal / Cure All".encode("utf-16le") + b"\0\0"
            if blob.count(old_label) != 1 or cand_blob.count(new_label) != 1 or cand_size != size + 4:
                raise PatcherError("VV3 Full Heal target dialog title delta is not certified.")
        elif cand_blob != blob or cand_size != size:
            raise PatcherError("VV3 Full Heal replacement DLL changed an unrelated resource leaf.")


def _validate_vv3_full_heal_candidate(
    feature: FunPatch,
    selected_ids: set[str],
    patch_mode: str,
) -> None:
    """Validate the disabled VV3 Full Heal candidate before any byte mutation."""

    try:
        manifest_bytes = VV3_FULL_HEAL_CANDIDATE_PATHS["manifest"].read_bytes()
        map_bytes = VV3_FULL_HEAL_CANDIDATE_PATHS["map"].read_bytes()
    except OSError as exc:
        raise PatcherError("VV3 Full Heal candidate metadata is missing.") from exc
    if source_text_sha256(manifest_bytes) != VV3_FULL_HEAL_MANIFEST_SHA256:
        raise PatcherError("VV3 Full Heal candidate manifest bytes are not certified.")
    if source_text_sha256(map_bytes) != VV3_FULL_HEAL_MAP_SHA256:
        raise PatcherError("VV3 Full Heal candidate map bytes are not certified.")
    try:
        canonical_manifest = json.loads(manifest_bytes.decode("utf-8"))
        canonical_map = json.loads(map_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PatcherError("VV3 Full Heal candidate metadata is malformed.") from exc
    if not _strict_manifest_value_equal(canonical_manifest, feature.raw):
        raise PatcherError("VV3 Full Heal candidate object differs from its pinned manifest.")
    if canonical_map.get("candidate_id") != VV3_FULL_HEAL_CANDIDATE_ID:
        raise PatcherError("VV3 Full Heal candidate map identity is not certified.")
    if canonical_map.get("candidate_enabled") is not True or canonical_map.get("catalog_hidden") is not False or canonical_map.get("catalog_enabled") is not True:
        raise PatcherError("VV3 Full Heal candidate map enablement is not certified.")
    if canonical_map.get("allowed_modes") != ["collection_progression", "immediate_fixed"] or canonical_map.get("expanded_fail_closed") is not True:
        raise PatcherError("VV3 Full Heal candidate map mode gate is not certified.")
    if canonical_map.get("audit_commit") is not None or canonical_map.get("acceptance_commit") is not None:
        raise PatcherError("VV3 Full Heal audit/acceptance commit fields must remain null until separately recorded.")
    if canonical_map.get("companion_files") != feature.raw.get("companion_files"):
        raise PatcherError("VV3 Full Heal candidate map companion identity is not certified.")
    for key in (
        "eligibility",
        "transaction",
        "result_helper",
        "health_setter",
        "sickness",
        "record_zero_resolver",
        "messagebox_resolution",
        "messages",
        "resource_transform",
        "partial_failure_limit",
        "rollback_disclosure",
        "mutation_accounting",
        "forbidden_routes",
        "provenance",
        "static_acceptance",
        "implementation_status",
    ):
        if canonical_map.get(key) != feature.raw.get(key):
            raise PatcherError(f"VV3 Full Heal candidate map {key} metadata is not certified.")
    if canonical_map.get("hook") != {
        "raw_offset": "0xA35EF",
        "before": VV3_FULL_HEAL_HOOK_BEFORE.hex().upper(),
        "after": VV3_FULL_HEAL_HOOK_AFTER.hex().upper(),
        "sha256": hashlib.sha256(VV3_FULL_HEAL_HOOK_AFTER).hexdigest().upper(),
    }:
        raise PatcherError("VV3 Full Heal candidate map hook identity is not certified.")
    if canonical_map.get("legacy_preserved_range") != {
        "raw_start": "0x7B664",
        "raw_end": "0x7B721",
        "sha256": VV3_FULL_HEAL_LEGACY_PRESERVED_RANGE_SHA256,
    }:
        raise PatcherError("VV3 Full Heal composed-parent legacy range identity is not certified.")
    if canonical_map.get("stock_zero_preimage_legacy_range") != {
        "raw_start": "0x7B664",
        "raw_end": "0x7B721",
        "sha256": VV3_FULL_HEAL_STOCK_ZERO_PREIMAGE_LEGACY_RANGE_SHA256,
    }:
        raise PatcherError("VV3 Full Heal stock-zero legacy preimage identity is not certified.")
    if patch_mode in EXPANDED_PATCH_MODES:
        raise PatcherError(
            "VV3 Full Heal/Cure All is stock-mode only; Expanded-256 is fail-closed."
        )
    raw = feature.raw
    if raw.get("id") != VV3_FULL_HEAL_CANDIDATE_ID:
        raise PatcherError("VV3 Full Heal candidate identity is not certified.")
    if raw.get("provenance") != VV3_FULL_HEAL_PROVENANCE:
        raise PatcherError("VV3 Full Heal provenance is not stable or is self-referential.")
    if raw.get("static_acceptance") != VV3_FULL_HEAL_STATIC_ACCEPTANCE:
        raise PatcherError("VV3 Full Heal static acceptance evidence is not certified.")
    if raw.get("implementation_status") != VV3_FULL_HEAL_IMPLEMENTATION_STATUS:
        raise PatcherError("VV3 Full Heal implementation status is not truthful or certified.")
    if raw.get("enabled") is not True or raw.get("catalog_hidden") is not False or raw.get("catalog_enabled") is not True:
        raise PatcherError("VV3 Full Heal candidate enablement is not certified.")
    if raw.get("audit_commit") is not None or raw.get("acceptance_commit") is not None:
        raise PatcherError("VV3 Full Heal audit/acceptance commit fields must remain null until separately recorded.")
    if raw.get("dependencies") != [VV3_INDIVIDUAL_RUNNING_CANDIDATE_ID] or not {
        "vv3_enable_origins_exclusive_features",
        "vv3_full_mastery_all_stage_a_candidate",
        VV3_INDIVIDUAL_RUNNING_CANDIDATE_ID,
    }.issubset(selected_ids):
        raise PatcherError("VV3 Full Heal requires the certified Origins + Full Mastery + individual Running chain.")
    chain = raw.get("base_chain")
    if not isinstance(chain, dict) or chain.get("stock_sha256") != VV3_FULL_HEAL_STOCK_SHA256:
        raise PatcherError("VV3 Full Heal stock composition identity is not certified.")
    if (
        chain.get("collection_pre_cure_sha256")
        != "3644A56FE17F843DB67662E4309C3C2B41AE7ADD5FDD60EF2B6789DE2BA15FDC"
        or chain.get("immediate_pre_cure_sha256")
        != "059230146E8CC36E06E5473AE187D081E337DB90638B227FBA799B9C82B58C1C"
    ):
        raise PatcherError("VV3 Full Heal pre-Cure composition fingerprints are not certified.")
    if (
        chain.get("full_mastery_page_sha256") != VV3_FULL_MASTERY_CERTIFIED_SHA256["page"]
        or chain.get("running_region_sha256") != VV3_INDIVIDUAL_RUNNING_PINS["owned_after"]
        or chain.get("running_composed_parent_helper_sha256")
        != VV3_FULL_HEAL_COMPOSED_PARENT_HELPER_SHA256
        or chain.get("stock_cure_cave_preimage_sha256")
        != VV3_FULL_HEAL_STOCK_CURE_CAVE_PREIMAGE_SHA256
        or chain.get("stock_zero_preimage_legacy_range_sha256")
        != VV3_FULL_HEAL_STOCK_ZERO_PREIMAGE_LEGACY_RANGE_SHA256
    ):
        raise PatcherError("VV3 Full Heal dependency-region identities are not certified.")
    companion = raw.get("companion_files")
    expected_companion = {
        "source": "data/candidates/VVFP VV3 Full Heal Candidate.dll",
        "destination": "VVFP VV3 Full Mastery Candidate.dll",
        "size": VV3_FULL_HEAL_DLL_SIZE,
        "sha256": VV3_FULL_HEAL_DLL_SHA256,
        "preimage_sha256": VV3_FULL_HEAL_BASE_DLL_SHA256,
        "restore_source": "data/candidates/VVFP VV3 Full Mastery Candidate.dll",
        "restore_sha256": VV3_FULL_HEAL_BASE_DLL_SHA256,
        "resource_only": True,
        "resource_transform": {
            "type": "RT_DIALOG DIALOGEX structural repack",
            "resource_type": 5,
            "targets": {
                "201": {"items": 46, "old_size": "0x998", "new_size": "0x99C", "raw": "0x466C0", "title_only": True},
                "202": {"items": 21, "size": "0x47C", "old_raw": "0x47058", "new_raw": "0x4705C", "unchanged": True, "exact_dialog_end": "0x450"},
                "203": {"items": 36, "old_size": "0x784", "new_size": "0x788", "raw": "0x474D8", "title_only": True},
            },
            "alignment_gap_consumed": "0x4",
            "section_header_unchanged": True,
            "non_resource_bytes_unchanged": True,
        },
    }
    if companion != [expected_companion]:
        raise PatcherError("VV3 Full Heal companion metadata is not certified.")
    if (
        not VV3_FULL_HEAL_DLL_PATH.is_file()
        or VV3_FULL_HEAL_DLL_PATH.stat().st_size != VV3_FULL_HEAL_DLL_SIZE
        or hashlib.sha256(VV3_FULL_HEAL_DLL_PATH.read_bytes()).hexdigest().upper()
        != VV3_FULL_HEAL_DLL_SHA256
    ):
        raise PatcherError("VV3 Full Heal companion DLL is missing or hash-mismatched.")
    if (
        not VV3_FULL_HEAL_BASE_DLL_PATH.is_file()
        or VV3_FULL_HEAL_BASE_DLL_PATH.stat().st_size != VV3_FULL_HEAL_DLL_SIZE
        or hashlib.sha256(VV3_FULL_HEAL_BASE_DLL_PATH.read_bytes()).hexdigest().upper()
        != VV3_FULL_HEAL_BASE_DLL_SHA256
    ):
        raise PatcherError("VV3 Full Heal certified dependency DLL preimage is missing or hash-mismatched.")
    _validate_vv3_full_heal_companion_transform()
    if raw.get("supported_modes") != ["collection_progression", "immediate_fixed"]:
        raise PatcherError("VV3 Full Heal supported modes are not certified.")
    if set(raw.get("unsupported_patch_modes", ())) != set(EXPANDED_PATCH_MODES):
        raise PatcherError("VV3 Full Heal Expanded-256 rejection metadata is not certified.")
    if raw.get("transaction") != VV3_FULL_HEAL_TRANSACTION:
        raise PatcherError("VV3 Full Heal transaction metadata is not immutable.")
    if raw.get("eligibility") != VV3_FULL_HEAL_ELIGIBILITY:
        raise PatcherError("VV3 Full Heal eligibility metadata is not immutable.")
    if raw.get("sickness") != VV3_FULL_HEAL_SICKNESS:
        raise PatcherError("VV3 Full Heal sickness/stat metadata is not immutable.")
    if raw.get("record_zero_resolver") != VV3_FULL_HEAL_RECORD_ZERO_RESOLVER:
        raise PatcherError("VV3 Full Heal record-zero resolver metadata is not immutable.")
    if raw.get("messagebox_resolution") != VV3_FULL_HEAL_MESSAGEBOX_RESOLUTION:
        raise PatcherError("VV3 Full Heal MessageBoxA resolution metadata is not immutable.")
    if raw.get("mutation_accounting") != VV3_FULL_HEAL_MUTATION_ACCOUNTING:
        raise PatcherError("VV3 Full Heal mutation accounting metadata is not immutable.")
    if raw.get("messages") != VV3_FULL_HEAL_MESSAGES:
        raise PatcherError("VV3 Full Heal result-message metadata is not immutable.")
    if raw.get("partial_failure_limit") != VV3_FULL_HEAL_PARTIAL_FAILURE_DISCLOSURE or raw.get("rollback_disclosure") != VV3_FULL_HEAL_PARTIAL_FAILURE_DISCLOSURE:
        raise PatcherError("VV3 Full Heal rollback disclosure metadata is not immutable.")
    if raw.get("health_setter") != VV3_FULL_HEAL_HEALTH_SETTER:
        raise PatcherError("VV3 Full Heal health-setter ABI metadata is not immutable.")
    if raw.get("result_helper") != VV3_FULL_HEAL_RESULT_HELPER:
        raise PatcherError("VV3 Full Heal result-helper ABI metadata is not immutable.")
    if raw.get("forbidden_routes") != VV3_FULL_HEAL_FORBIDDEN_ROUTES:
        raise PatcherError("VV3 Full Heal forbidden-route metadata is not immutable.")
    patches = raw.get("patches")
    if not isinstance(patches, list) or len(patches) != 1:
        raise PatcherError("VV3 Full Heal must have exactly one command hook plus the guarded .vv3hc append.")
    hook = patches[0]
    if (
        hook.get("offset") != "0xA35EF"
        or _patch_bytes(hook, "before") != VV3_FULL_HEAL_HOOK_BEFORE
        or _patch_bytes(hook, "after") != VV3_FULL_HEAL_HOOK_AFTER
        or hook.get("continuation_non5") != "0x4A35F6"
    ):
        raise PatcherError("VV3 Full Heal command-5 dominance hook is not certified.")
    append_tx = raw.get("pe_append_transaction")
    if not isinstance(append_tx, dict) or append_tx.get("section_name") != ".vv3hc":
        raise PatcherError("VV3 Full Heal .vv3hc append transaction is not certified.")
    layout = append_tx.get("layouts", {}).get(patch_mode)
    if not isinstance(layout, dict) or int(layout.get("append_offset", "-1"), 0) != 0xCC000:
        raise PatcherError("VV3 Full Heal .vv3hc append layout is not certified.")
    after = bytes.fromhex(layout.get("append_bytes", ""))
    if len(after) != VV3_FULL_HEAL_CAVE_LENGTH:
        raise PatcherError("VV3 Full Heal .vv3hc page length is not certified.")
    section = canonical_map.get("section")
    if not isinstance(section, dict) or section.get("name") != ".vv3hc" or section.get("raw_offset") != "0xCC000" or section.get("virtual_address") != "0x6E0000" or section.get("rva") != "0x2E0000":
        raise PatcherError("VV3 Full Heal .vv3hc section identity is not certified.")
    if canonical_map.get("legacy_cave", {}).get("raw_offset") != "0x7B721" or canonical_map.get("legacy_cave", {}).get("length") != 0x700 or canonical_map.get("legacy_cave", {}).get("must_remain_zero") is not True:
        raise PatcherError("VV3 Full Heal legacy Cure cave guard is not certified.")
    layout = section.get("layout")
    if not isinstance(layout, dict) or layout.get("strings_offset") != f"0x{VV3_FULL_HEAL_STRINGS_OFFSET:X}":
        raise PatcherError("VV3 Full Heal helper/string layout is not certified.")
    if layout.get("region_sha256") != VV3_FULL_HEAL_CAVE_SHA256:
        raise PatcherError("VV3 Full Heal owned cave does not match the pinned region identity.")
    if layout.get("region_sha256") != hashlib.sha256(after).hexdigest().upper():
        raise PatcherError("VV3 Full Heal owned cave hash does not match its bytes.")
    if layout.get("helper_length") != VV3_FULL_HEAL_HELPER_LENGTH:
        raise PatcherError("VV3 Full Heal helper length is not certified.")
    if layout.get("strings_length") != VV3_FULL_HEAL_STRINGS_LENGTH:
        raise PatcherError("VV3 Full Heal string length is not certified.")
    if layout.get("tail_zero_length") != VV3_FULL_HEAL_TAIL_ZERO_LENGTH:
        raise PatcherError("VV3 Full Heal cave tail length is not certified.")
    if layout.get("used_length") != VV3_FULL_HEAL_STRINGS_OFFSET + VV3_FULL_HEAL_STRINGS_LENGTH:
        raise PatcherError("VV3 Full Heal helper/string used range is not certified.")
    if layout.get("helper_sha256") != VV3_FULL_HEAL_HELPER_SHA256:
        raise PatcherError("VV3 Full Heal helper identity is not certified.")
    if hashlib.sha256(after[:VV3_FULL_HEAL_HELPER_LENGTH]).hexdigest().upper() != VV3_FULL_HEAL_HELPER_SHA256:
        raise PatcherError("VV3 Full Heal emitted helper slice hash is not certified.")
    if layout.get("instruction_count") != VV3_FULL_HEAL_HELPER_INSTRUCTION_COUNT:
        raise PatcherError("VV3 Full Heal helper instruction count is not certified.")
    if layout.get("epilogue_offset") != VV3_FULL_HEAL_HELPER_EPILOGUE_OFFSET:
        raise PatcherError("VV3 Full Heal helper epilogue boundary is not certified.")
    if layout.get("internal_target_offsets") != VV3_FULL_HEAL_INTERNAL_TARGET_OFFSETS:
        raise PatcherError("VV3 Full Heal internal branch boundaries are not certified.")
    if b"\x68\xA0\x7B\x00\x00" in after or b"\xA0\x7B\x00\x00" in after:
        raise PatcherError("VV3 Full Heal cave may not call the legacy Cure entry.")
    if b"\xD8\x40" in after or b"\x94\x0E" in after:
        raise PatcherError("VV3 Full Heal cave contains a forbidden legacy/UI or +0xE94 route.")
    if b"\x6A\xFF\x6A\x64" not in after:
        raise PatcherError("VV3 Full Heal native setter markers are missing.")
    if after.count(b"\x80\xBF\x10\x0F\x00\x00\x00") != 3:
        raise PatcherError("VV3 Full Heal active predicate must use byte-width checks at all three scans.")
    if b"\x83\xBF\x10\x0F\x00\x00\x00" in after:
        raise PatcherError("VV3 Full Heal active predicate contains a dword-width check.")
    if b"\x8B\x04\xBD\x54\x3F\x4A\x00" in after:
        raise PatcherError("VV3 Full Heal non-command-5 shim may not index through EDI.")
    if b"\x8B\x04\x9D\x54\x3F\x4A\x00" not in after:
        raise PatcherError("VV3 Full Heal non-command-5 shim must preserve the EBX-indexed lookup.")
    if VV3_FULL_HEAL_NON5_SHIM not in after:
        raise PatcherError("VV3 Full Heal non-command-5 shim continuation is not exact.")
    if after.count(b"\xFF\x15\x24\xC1\x47\x00") != 1 or after.count(b"\xFF\x15\x28\xC1\x47\x00") != 1:
        raise PatcherError("VV3 Full Heal MessageBoxA API resolution calls are not exact.")
    if b"\xA1\xA0\xC3\x47\x00\x85\xC0\x0F\x84\x6D\x03\x00\x00\x89\x45\xEC\x90\x90\x90\x90\x90\x90\x90\x90\x90" not in after:
        raise PatcherError("VV3 Full Heal wsprintfA direct-IAT resolution is not exact.")
    if b"\x68\x17\x08\x6E\x00\xFF\x75\xF0\xFF\x15\x28\xC1\x47\x00" in after:
        raise PatcherError("VV3 Full Heal historical second GetProcAddress sequence remains reachable.")
    if after.count(b"\x6A\x00\xB9\x10\xE1\x59\x00") != 3:
        raise PatcherError("VV3 Full Heal must resolve record zero at each required fresh-pool boundary.")
    if b"\xC7\x45\xE8\x24\xE1\x59\x00" in after:
        raise PatcherError("VV3 Full Heal may not substitute the fixed pool constant for record-zero resolution.")
    if after.count(b"\xFF\x80\xFC\x04\x00\x00") != 1:
        raise PatcherError("VV3 Full Heal must increment People Cured once per verified sick record.")
    if after.count(b"\xC7\x45\xD0\x96\x00\x00\x00") != 1 or after.count(b"\xFF\x4D\xD0") != 1:
        raise PatcherError("VV3 Full Heal mutation loop must use the disjoint 150-record local counter.")
    if b"\xE9\x00\x00\x00\x00" in after:
        raise PatcherError("VV3 Full Heal cave contains an unresolved branch relocation.")


VV1_ORIGINS_FEATURE_ID = "vv1_enable_origins_exclusive_features"
VV1_BIRTH_CONTROL_ID = "vv1_birth_control"


def _append_layout(
    feature: FunPatch,
    patch_mode: str,
    selected_feature_ids: set[str] | None = None,
) -> dict[str, Any] | None:
    transaction = feature.raw.get("pe_append_transaction")
    if transaction is None:
        return None
    if not isinstance(transaction, dict):
        raise PatcherError(
            f"{feature.name} ({feature.id}) pe_append_transaction must be an object."
        )
    layouts = transaction.get("layouts")
    if not isinstance(layouts, dict):
        raise PatcherError(
            f"{feature.name} ({feature.id}) append transaction is missing layouts."
        )
    layout_mode = patch_mode
    if patch_mode == "stock" and feature.id in INTERNAL_ORIGINS_BASE_FEATURE_ID_SET:
        # The current Origins menu prerequisites do not alter population
        # behavior.  Stock mode therefore uses the same append geometry as
        # Collection Progression while leaving the population variant stock.
        layout_mode = "collection_progression"
    layout = layouts.get(layout_mode)
    if not isinstance(layout, dict):
        raise PatcherError(
            f"{feature.name} ({feature.id}) has no append layout for {patch_mode}."
        )
    # A feature whose own appended page would be a second append can instead
    # live in a reserved zero tail of a page its co-selected base already owns,
    # but only when that co-selection is known here.  The alternate contract
    # carries its own page VA and exact zero preimage; the feature selected
    # alone continues to use the untouched EOF append layout above.
    #
    # The base is read from the declaration rather than matched against a
    # hardcoded feature id.  Gating on the name meant the mechanism worked only
    # for the one feature someone remembered to list, so a second feature with
    # the identical relationship was refused for no reason its own contract
    # could express -- the same defect as prerequisite resolution being gated on
    # a list of five village-wide ids.  Nothing about the guarantee changes:
    # every check that made this safe is structural and is applied per overlay
    # in _apply_composition_overlay, which requires a 0x400-aligned range inside
    # the file, a declared zero-fill preimage that matches the bytes actually
    # present, and a page whose remainder is zero.  Those hold for any feature
    # or refuse it.
    overlays = transaction.get("composition_overlays", {})
    if selected_feature_ids and isinstance(overlays, dict):
        for base_id, overlay in overlays.items():
            if base_id not in selected_feature_ids:
                continue
            if not isinstance(overlay, dict):
                raise PatcherError(
                    f"{feature.name} ({feature.id}) declares a malformed "
                    f"composition overlay for {base_id}."
                )
            # Selection of the base is necessary but NOT sufficient: a
            # feature can be selected and still append nothing in this
            # mode.  vv5's Origins is built from two manifests -- the
            # patch set in vv5_origins_feature.json and the .vv5t9
            # append in vv5_task9_native_actions.json -- so a caller
            # holding only the first has Origins selected with no append
            # behind it, and the overlay destination does not exist.  The
            # decision is finished in _apply_appends, which can see
            # whether the base really appends here.
            return {
                **overlay,
                "_composition_overlay": True,
                "_composition_overlay_requires_append_by": base_id,
                "_composition_overlay_fallback": layout,
            }
    return layout


def _resolve_overlay_preimage(layout: dict[str, Any]) -> bytes:
    """Resolve and authenticate a composition overlay's declared preimage."""
    spec = layout.get("overlay_preimage")
    if not isinstance(spec, dict) or spec.get("kind") != "zero_fill":
        raise PatcherError("Composition overlay must declare a zero-fill preimage.")
    try:
        length = int(spec["length"])
    except (KeyError, TypeError, ValueError) as exc:
        raise PatcherError("VV1 composition overlay preimage length is malformed.") from exc
    try:
        overlay_length = int(layout["overlay_length"])
    except (KeyError, TypeError, ValueError) as exc:
        raise PatcherError("VV1 composition overlay length is malformed.") from exc
    preimage = b"\x00" * length
    digest = hashlib.sha256(preimage).hexdigest().upper()
    if length != overlay_length or digest != str(spec.get("sha256", "")).upper():
        raise PatcherError("VV1 composition overlay zero-fill preimage identity mismatch.")
    return preimage


def _apply_composition_overlay(
    data: bytearray,
    feature: FunPatch,
    layout: dict[str, Any],
) -> dict[str, str]:
    """Apply one generated page over an authenticated reserved zero range."""
    try:
        offset = int(layout["overlay_offset"], 0)
        length = int(layout["overlay_length"])
        page_va = int(layout["page_virtual_address"], 0)
    except (KeyError, TypeError, ValueError) as exc:
        raise PatcherError(
            f"{feature.name} ({feature.id}) has a malformed composition overlay."
        ) from exc
    if offset < 0 or length <= 0 or offset % 0x400:
        raise PatcherError(
            f"{feature.name} ({feature.id}) composition overlay must use a "
            f"positive 0x400-aligned range."
        )
    preimage = _resolve_overlay_preimage(layout)
    if len(preimage) != length or offset + length > len(data):
        raise PatcherError(
            f"{feature.name} composition overlay range is outside the composed parent."
        )
    actual = bytes(data[offset : offset + length])
    if actual != preimage:
        raise PatcherError(
            f"{feature.name} composition overlay preimage guard failed at 0x{offset:X}."
        )
    append_bytes = _resolve_append_bytes(feature, layout)
    if len(append_bytes) != 0x1000 or any(append_bytes[length:]):
        raise PatcherError(
            "VV1 composition overlay generated page must be 0x1000 bytes with a zero tail."
        )
    data[offset : offset + length] = append_bytes[:length]
    return {
        "offset": f"0x{offset:X}",
        "before": preimage.hex().upper(),
        "after": append_bytes[:length].hex().upper(),
        "purpose": layout["purpose"],
        "owner": f"feature:{feature.id}",
        "virtual_address": f"0x{page_va:X}",
    }


def _apply_pe_append_transactions(
    data: bytearray,
    fun_patches: list[FunPatch],
    patch_mode: str,
) -> list[dict[str, str]]:
    """Apply exact guarded PE appends before ordinary feature byte patches."""
    work = bytearray(data)
    applied: list[dict[str, str]] = []
    selected_feature_ids = {feature.id for feature in fun_patches}
    # Resolve append ownership independently of catalog/name order.  The
    # Birth Control record sorts before Origins, but its declared overlay is
    # valid only after Origins has appended the parent pages.
    append_layouts = {
        feature.id: _append_layout(feature, patch_mode, selected_feature_ids)
        for feature in fun_patches
    }
    # Finish the conditional overlays: one applies only if the feature it
    # composes with is itself performing a real append in this mode.  When it
    # is not, the destination was never created, so the standalone append
    # layout is the correct form and there is no contention to avoid.
    for feature_id, candidate in list(append_layouts.items()):
        if not isinstance(candidate, dict):
            continue
        base_id = candidate.get("_composition_overlay_requires_append_by")
        if base_id is None:
            continue
        base_layout = append_layouts.get(base_id)
        base_appends = isinstance(base_layout, dict) and not base_layout.get(
            "_composition_overlay"
        )
        if base_appends:
            append_layouts[feature_id] = {
                key: value
                for key, value in candidate.items()
                if key
                not in {
                    "_composition_overlay_requires_append_by",
                    "_composition_overlay_fallback",
                }
            }
        else:
            append_layouts[feature_id] = candidate.get("_composition_overlay_fallback")
    append_features = sorted(
        fun_patches,
        key=lambda feature: bool(
            append_layouts[feature.id]
            and append_layouts[feature.id].get("_composition_overlay") is True
        ),
    )
    for feature in append_features:
        layout = append_layouts[feature.id]
        if layout is None:
            continue
        if layout.get("_composition_overlay") is True:
            applied.append(_apply_composition_overlay(work, feature, layout))
            continue
        try:
            original_size = int(layout["original_file_size"], 0)
            append_offset = int(layout["append_offset"], 0)
            append_source = layout.get("append_source")
            append_bytes = _resolve_append_bytes(feature, layout)
            header_patches = layout["header_patches"]
        except (KeyError, TypeError, ValueError) as exc:
            raise PatcherError(
                f"{feature.name} ({feature.id}) has a malformed append layout."
            ) from exc
        if original_size != append_offset or len(work) != original_size:
            # Report `work`, which is what the condition tests. The message used
            # to print `data`, the untouched input, so a second appending
            # feature in one build failed with "expected file size 0xB1000,
            # found 0xB1000" -- two identical numbers and no visible cause,
            # because the term that actually differed was the working copy an
            # earlier append had already grown. Two people lost time to that
            # tautology before anyone read the condition.
            raise PatcherError(
                f"{feature.name} append guard failed: expected file size "
                f"0x{original_size:X}, found 0x{len(work):X}"
                + (
                    " (an earlier feature in this build already appended to it)"
                    if len(work) > original_size
                    else ""
                )
                + "."
            )
        if not append_bytes or len(append_bytes) % 0x1000:
            raise PatcherError(
                f"{feature.name} append payload must occupy complete 0x1000-byte pages."
            )
        validated_headers: list[tuple[dict[str, Any], int, bytes, bytes]] = []
        for item in header_patches:
            offset = int(item["offset"], 0)
            before = _patch_bytes(item, "before")
            after = _patch_bytes(item, "after")
            if len(before) != len(after):
                raise PatcherError(
                    f"{feature.name} append header changes length at {item['offset']}."
                )
            _validate_patch_bounds(
                work,
                offset,
                len(before),
                label=f"{feature.name} append header at {item['offset']}",
            )
            actual = bytes(work[offset : offset + len(before)])
            if actual != before:
                raise PatcherError(
                    f"{feature.name} append header guard failed at {item['offset']}: "
                    f"expected {before.hex().upper()}, found {actual.hex().upper()}"
                )
            validated_headers.append((item, offset, before, after))
        for item, offset, before, after in validated_headers:
            work[offset : offset + len(after)] = after
            applied.append(
                {
                    "offset": item["offset"],
                    "before": before.hex().upper(),
                    "after": after.hex().upper(),
                    "purpose": item["purpose"],
                    "owner": f"feature:{feature.id}",
                    "virtual_address": None,
                }
            )
        work.extend(append_bytes)
        applied.append(
            {
                "offset": f"0x{append_offset:X}",
                "before": "",
                "after": append_bytes.hex().upper(),
                "purpose": layout["purpose"],
                "owner": f"feature:{feature.id}",
                "virtual_address": layout.get("virtual_address"),
            }
        )
    data[:] = work
    return applied


def _resolve_append_bytes(feature: FunPatch, layout: dict[str, Any]) -> bytes:
    """Resolve an append payload identically for install and removal.

    Generated pages are built in memory from the authoritative builder and are
    hash/size checked before a caller is allowed to mutate executable bytes.
    """
    if "append_bytes" in layout:
        return bytes.fromhex(layout["append_bytes"])
    if layout.get("append_source") == "generated:vv1_birth_control_page":
        if feature.id != "vv1_birth_control":
            raise PatcherError("VV1 Birth Control append source owner mismatch.")
        import importlib.util
        builder_path = ROOT / "scripts" / "build_vv1_birth_control_page.py"
        spec = importlib.util.spec_from_file_location(
            "vv1_birth_control_builder_runtime", builder_path
        )
        if spec is None or spec.loader is None:
            raise PatcherError("VV1 Birth Control page builder is unavailable.")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        page_va = int(layout.get("page_virtual_address", hex(module.PAGE_VA)), 0)
        append_bytes, details = module.build_page(page_va)
        expected = str(layout.get("page_sha256", "")).upper()
        actual = hashlib.sha256(append_bytes).hexdigest().upper()
        if (
            len(append_bytes) != 0x1000
            or not expected
            or actual != expected
            or details.get("page_sha256") != expected
        ):
            raise PatcherError(
                "Generated VV1 Birth Control page identity mismatch: "
                f"expected {expected}, got {actual}."
            )
        return bytes(append_bytes)
    if layout.get("append_source") == "generated:vv3_expanded_time_warp_page":
        if feature.id != EXPANDED_TIME_WARP_IDS["vv3"]:
            raise PatcherError("VV3 Expanded Time Warp append source owner mismatch.")
        import importlib.util
        builder_path = ROOT / "scripts" / "build_vv3_expanded_time_warp.py"
        spec = importlib.util.spec_from_file_location(
            "vv3_expanded_time_warp_builder_runtime", builder_path
        )
        if spec is None or spec.loader is None:
            raise PatcherError("VV3 Expanded Time Warp page builder is unavailable.")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        append_bytes, details = module.build_page()
        expected = str(layout.get("page_sha256", "")).upper()
        actual = hashlib.sha256(append_bytes).hexdigest().upper()
        if (
            len(append_bytes) != 0x1000
            or not expected
            or actual != expected
            or details.get("page_sha256") != expected
        ):
            raise PatcherError(
                "Generated VV3 Expanded Time Warp page identity mismatch: "
                f"expected {expected}, got {actual}."
            )
        return bytes(append_bytes)
    if layout.get("append_source") == "generated:vv3_individual_full_mastery_page":
        if feature.id != VV3_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID:
            raise PatcherError("VV3 individual Full Mastery append source owner mismatch.")
        import importlib.util
        builder_path = ROOT / "scripts" / "build_vv3_individual_mastery_candidate.py"
        spec = importlib.util.spec_from_file_location("vv3_individual_mastery_builder_runtime", builder_path)
        if spec is None or spec.loader is None:
            raise PatcherError("VV3 individual Full Mastery page builder is unavailable.")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        append_bytes, details = module.build_page()
        expected = str(layout.get("page_sha256", "")).upper()
        actual = hashlib.sha256(append_bytes).hexdigest().upper()
        if len(append_bytes) != 0x1000 or expected != VV3_INDIVIDUAL_FULL_MASTERY_PAGE_SHA256 or actual != expected or details.get("page_sha256") != expected:
            raise PatcherError(f"Generated VV3 individual Full Mastery page identity mismatch: expected {expected}, got {actual}.")
        return bytes(append_bytes)
    if layout.get("append_source") == "generated:vv5_individual_running_page":
        if feature.id != VV5_INDIVIDUAL_RUNNING_CANDIDATE_ID:
            raise PatcherError("VV5 individual Running append source owner mismatch.")
        import importlib.util
        import sys
        builder_path = ROOT / "scripts" / "build_vv5_full_mastery_candidate.py"
        scripts_path = str(ROOT / "scripts")
        if scripts_path not in sys.path:
            sys.path.insert(0, scripts_path)
        spec = importlib.util.spec_from_file_location("vv5_running_builder_runtime", builder_path)
        if spec is None or spec.loader is None:
            raise PatcherError("VV5 individual Running page builder is unavailable.")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        running_slot, running_map = module.build_slot(module.RUNNING_PAGE_VA, True, True)
        running_dispatcher = module.build_running_dispatcher(module.RUNNING_PAGE_VA)
        append_bytes = module.build_page(
            module.RUNNING_PAGE_VA,
            running_slot,
            running_dispatcher,
            running_map,
            dispatcher_offset=module.RUNNING_DISPATCHER_OFFSET,
        )
        expected = str(feature.raw.get("emitted", {}).get("page_sha256", "")).upper()
        actual = hashlib.sha256(append_bytes).hexdigest().upper()
        if len(append_bytes) != 0x2000 or not expected or actual != expected:
            raise PatcherError(
                f"Generated VV5 individual Running page identity mismatch: expected {expected}, got {actual}."
            )
        return bytes(append_bytes)
    if layout.get("append_source") != "generated:vv4_full_heal_page" or feature.id != VV4_FULL_HEAL_CANDIDATE_ID:
        raise PatcherError("Append layout has no supported immutable payload source.")
    import importlib.util
    builder_path = ROOT / "scripts" / "build_vv4_full_heal_candidate.py"
    spec = importlib.util.spec_from_file_location("vv4_full_heal_builder_runtime", builder_path)
    if spec is None or spec.loader is None:
        raise PatcherError("VV4 Full Heal page builder is unavailable.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    append_bytes, _ = module.build_page()
    expected = str(feature.raw.get("hook", {}).get("page_sha256", "")).upper()
    actual = hashlib.sha256(append_bytes).hexdigest().upper()
    if len(append_bytes) != 0x1000 or not expected or actual != expected:
        raise PatcherError(
            f"Generated VV4 Full Heal page identity mismatch: expected {expected}, got {actual}."
        )
    return bytes(append_bytes)




def _select_composition_patches(
    fun_bytes: list[dict[str, Any]],
    fun_patches: list[FunPatch],
) -> list[dict[str, Any]]:
    """Swap in a feature's alternate patches when it is co-selected.

    VV1's .text cave is exhausted: the parentage tracker and the Origins
    exclusive features both want 0x56900, so composing them was refused
    outright and the two could not be selected together.

    A feature may therefore declare `composition_patches`, keyed by the id of
    the feature it collides with. When BOTH are selected, that feature's own
    patches are replaced by the alternate set, which its builder emitted for an
    address the other feature does not own -- for parentage, the zero tail of
    the R-X page Origins itself appends. Selected alone, nothing changes and
    the ordinary patches apply.

    The alternate set is re-emitted rather than relocated at apply time: every
    trampoline ends in a rel32 back into the game's own code, so moving the
    bytes without reassembling them would leave each jump short by the distance
    between the two homes.
    """
    selected = {feature.id for feature in fun_patches}
    for feature in fun_patches:
        compositions = feature.raw.get("composition_patches")
        if not isinstance(compositions, dict):
            continue
        for base_id, alternate in compositions.items():
            if base_id not in selected:
                continue
            if not isinstance(alternate, list) or not alternate:
                raise PatcherError(
                    f"{feature.name} ({feature.id}) declares a malformed "
                    f"composition patch set for {base_id}."
                )
            owner = f"feature:{feature.id}"
            fun_bytes = [
                patch for patch in fun_bytes if patch.get("_owner") != owner
            ]
            fun_bytes.extend(
                dict(patch, _owner=owner) for patch in alternate
            )
    return fun_bytes


def _relocate_composition_overlay_hooks(
    fun_bytes: list[dict[str, Any]],
    fun_patches: list[FunPatch],
    patch_mode: str,
    selected_feature_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Swap in an overlay's own hook bytes when its overlay form is selected.

    A feature that moves its payload into a co-selected parent's spare space
    also has to move the hooks that reach it: every trampoline entry is a
    rel32, so the standalone bytes point at the address the standalone append
    would have used and would land in the middle of the parent's own code.

    VV1 Birth Control keeps `_relocate_vv1_birth_control_hooks`, which
    regenerates its bytes from its page builder.  Everything else declares the
    relocated bytes in the overlay itself as `hook_patches`, matched to the
    patch they replace by offset, so the manifest that pins the payload also
    pins the hooks that reach it and the two cannot drift apart.
    """
    selected_ids = (
        {feature.id for feature in fun_patches}
        if selected_feature_ids is None
        else set(selected_feature_ids)
    )
    replacements: dict[tuple[str, int], dict[str, Any]] = {}
    for feature in fun_patches:
        if feature.id == VV1_BIRTH_CONTROL_ID:
            continue
        layout = _append_layout(feature, patch_mode, selected_ids)
        if not isinstance(layout, dict) or layout.get("_composition_overlay") is not True:
            continue
        base_id = layout.get("_composition_overlay_requires_append_by")
        if base_id is not None:
            # The base is looked up in the catalog when it is not in the list
            # passed here, because REMOVAL passes only the feature being
            # removed while still naming the base in selected_ids. Resolving
            # it from the list alone raised a bare StopIteration -- an
            # exception carrying no message at all -- so uninstalling a
            # composed feature failed while saying nothing about why.
            base = next(
                (item for item in fun_patches if item.id == base_id), None
            )
            if base is None:
                try:
                    base = get_fun_patch(base_id)
                except (PatcherError, KeyError):
                    # A declaration naming a feature that does not exist is a
                    # manifest defect, not a reason to write the standalone
                    # bytes over an overlay install.
                    raise PatcherError(
                        f"{feature.name} ({feature.id}) declares a composition "
                        f"overlay on {base_id}, which is not a known feature."
                    ) from None
            base_layout = _append_layout(base, patch_mode, selected_ids)
            if not isinstance(base_layout, dict) or base_layout.get(
                "_composition_overlay"
            ):
                continue
        for patch in layout.get("hook_patches") or []:
            try:
                offset = int(patch["offset"], 0)
            except (KeyError, TypeError, ValueError) as exc:
                raise PatcherError(
                    f"{feature.name} ({feature.id}) composition overlay hook "
                    f"patch is malformed."
                ) from exc
            replacements[(f"feature:{feature.id}", offset)] = patch
    if not replacements:
        return fun_bytes
    relocated: list[dict[str, Any]] = []
    used: set[tuple[str, int]] = set()
    for patch in fun_bytes:
        try:
            key = (str(patch.get("_owner")), int(patch.get("offset", "0x0"), 0))
        except (TypeError, ValueError):
            relocated.append(patch)
            continue
        replacement = replacements.get(key)
        if replacement is None:
            relocated.append(patch)
            continue
        used.add(key)
        updated = dict(patch)
        updated["after"] = replacement["after"]
        if "before" in replacement:
            updated["before"] = replacement["before"]
        relocated.append(updated)
    missing = set(replacements) - used
    if missing:
        # A declared relocation that matches nothing means the overlay and the
        # feature's own patch list disagree about where the hook lives, which
        # would silently leave the standalone rel32 pointing into the parent.
        offsets = ", ".join(f"0x{offset:X}" for _, offset in sorted(missing))
        raise PatcherError(
            f"Composition overlay hook relocation matched no patch at {offsets}."
        )
    return relocated


def _relocate_vv1_birth_control_hooks(
    fun_bytes: list[dict[str, Any]],
    fun_patches: list[FunPatch],
    patch_mode: str,
    selected_feature_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Use builder-emitted rel32 hook bytes for the VV1 Origins overlay."""
    selected_ids = (
        {feature.id for feature in fun_patches}
        if selected_feature_ids is None
        else set(selected_feature_ids)
    )
    if VV1_ORIGINS_FEATURE_ID not in selected_ids:
        return fun_bytes
    feature = next(
        (item for item in fun_patches if item.id == VV1_BIRTH_CONTROL_ID),
        None,
    )
    if feature is None:
        return fun_bytes
    layout = _append_layout(feature, patch_mode, selected_ids)
    if not layout or layout.get("_composition_overlay") is not True:
        raise PatcherError("VV1 Birth Control Origins composition did not select its overlay.")
    page_va = int(layout["page_virtual_address"], 0)
    import importlib.util

    builder_path = ROOT / "scripts" / "build_vv1_birth_control_page.py"
    spec = importlib.util.spec_from_file_location(
        "vv1_birth_control_builder_hooks_runtime", builder_path
    )
    if spec is None or spec.loader is None:
        raise PatcherError("VV1 Birth Control page builder is unavailable.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _, details = module.build_page(page_va)
    hook_after = details.get("hook_after")
    expected_offsets = layout.get("hook_offsets")
    if not isinstance(hook_after, dict) or expected_offsets != list(hook_after):
        raise PatcherError("VV1 Birth Control generated hook relocation contract is malformed.")
    relocated: list[dict[str, Any]] = []
    for patch in fun_bytes:
        if patch.get("_owner") != f"feature:{VV1_BIRTH_CONTROL_ID}":
            relocated.append(patch)
            continue
        replacement = hook_after.get(str(patch.get("offset", "")))
        if replacement is None:
            relocated.append(patch)
            continue
        updated = dict(patch)
        updated["after"] = replacement
        relocated.append(updated)
    return relocated


def _prepare_vv3_expanded_origins_automatic_removal(
    work: bytearray,
    feature: FunPatch,
    patch_mode: str,
) -> list[dict[str, str]]:
    """Unwind exact static/atomic dependents before removing their VV3 core.

    The serializer/reader and atomic-writer layers are automatic children of
    the complete withdrawn Origins+Running core.  A base-only render ends at
    its own append page and needs no special handling.  A complete core ends
    with the two exact automatic pages; those pages and their guarded writes
    must be removed first so the base append once again owns the file tail.
    """
    if (
        patch_mode not in EXPANDED_PATCH_MODES
        or feature.id not in VV3_EXPANDED_DETAIL_ORIGINS_FEATURE_IDS
    ):
        return []
    layout = _append_layout(feature, patch_mode)
    if layout is None:
        return []
    base_end = int(layout["append_offset"], 0) + len(
        _resolve_append_bytes(feature, layout)
    )
    if len(work) == base_end:
        return []

    try:
        from expanded_atomic_writer import (
            CONFIGS,
            FORMAT_BYTES,
            build_import_page,
            build_writer_page,
        )
        config = CONFIGS["vv3"]
    except (ImportError, KeyError) as exc:
        raise PatcherError("VV3 Expanded automatic removal is unavailable.") from exc
    expected_final_size = config.import_page_raw + config.append_size
    if len(work) != expected_final_size:
        raise PatcherError(
            f"{feature.name} cannot be removed: appended file length is not owned."
        )

    original_imports = bytes(
        work[config.original_import_raw : config.original_import_raw + 220]
    )
    import_page = build_import_page(config, original_imports)
    if bytes(work[config.import_page_raw:]) != import_page:
        raise PatcherError(
            f"Removal guard failed for {feature.id}: VV3 atomic import page differs."
        )
    writer_page, writer = build_writer_page(config)
    if writer_page[: len(writer)] != writer:
        raise PatcherError("VV3 atomic writer regeneration drifted.")
    atomic_writes: list[tuple[int, bytes, bytes, str]] = [
        (
            config.section_count_raw,
            config.sections_before.to_bytes(2, "little"),
            config.sections_after.to_bytes(2, "little"),
            "remove VV3 atomic section count",
        ),
        (
            config.size_of_image_raw,
            config.size_of_image_before.to_bytes(4, "little"),
            config.size_of_image_after.to_bytes(4, "little"),
            "remove VV3 atomic SizeOfImage extension",
        ),
    ]
    atomic_writes.extend(
        (raw, bytes(40), header, "remove VV3 atomic section header")
        for raw, header in config.section_headers
    )
    atomic_writes.append((
        config.import_directory_raw,
        config.import_directory_before,
        config.import_directory_after,
        "restore the VV3 pre-atomic import directory",
    ))
    atomic_writes.extend(
        (raw, before, after, "restore a VV3 pre-atomic save call")
        for raw, before, after in config.callsites
    )
    atomic_writes.extend((
        (
            config.writer_raw,
            bytes(len(writer)),
            writer,
            "remove the VV3 atomic writer",
        ),
        (
            config.writer_raw + 0xA00,
            bytes(len(FORMAT_BYTES)),
            FORMAT_BYTES,
            "remove the VV3 atomic sibling-path format",
        ),
    ))
    for offset, before, after, _purpose in atomic_writes:
        actual = bytes(work[offset : offset + len(after)])
        if actual != after:
            raise PatcherError(
                f"Removal guard failed for {feature.id} at 0x{offset:X}: "
                f"expected {after.hex().upper()}, found {actual.hex().upper()}"
            )

    integration = _expanded_static_repair_integration()["games"]["vv3"]
    candidate = _expanded_static_repair_candidate(integration)
    static_page = _static_repair_page(candidate, "vv3")
    pe = candidate["pe_guards"]
    section = candidate["section_plan"]
    static_writes: list[tuple[int, bytes, bytes, str]] = [
        (
            int(pe["section_count_raw"], 0),
            bytes.fromhex(pe["section_count_before"]),
            bytes.fromhex(pe["section_count_after"]),
            "remove the VV3 serializer section count",
        ),
        (
            int(pe["size_of_image_raw"], 0),
            bytes.fromhex(pe["size_of_image_before"]),
            bytes.fromhex(pe["size_of_image_after"]),
            "remove the VV3 serializer SizeOfImage extension",
        ),
        (
            int(section["header_raw"], 0),
            bytes.fromhex(section["header_guard"]),
            bytes.fromhex(section["header_bytes"]),
            "remove the VV3 serializer section header",
        ),
    ]
    static_writes.extend(
        (
            int(hook["raw"], 0),
            bytes.fromhex(hook["preimage"]),
            bytes.fromhex(hook["after"]),
            f"restore the VV3 {hook['id']} preimage",
        )
        for hook in candidate["hooks"]
    )

    owner = "automatic:vv3-expanded-dependent-removal"
    records: list[dict[str, str]] = []
    del work[config.import_page_raw:]
    records.append({
        "offset": f"0x{config.import_page_raw:X}",
        "before": import_page.hex().upper(),
        "after": "",
        "purpose": "truncate the owned VV3 atomic import page",
        "owner": owner,
    })
    for offset, before, after, purpose in reversed(atomic_writes):
        work[offset : offset + len(before)] = before
        records.append({
            "offset": f"0x{offset:X}",
            "before": after.hex().upper(),
            "after": before.hex().upper(),
            "purpose": purpose,
            "owner": owner,
        })
    static_raw = int(section["raw_start"], 0)
    if len(work) != static_raw + len(static_page) or bytes(work[static_raw:]) != static_page:
        raise PatcherError(
            f"Removal guard failed for {feature.id}: VV3 serializer page differs."
        )
    for offset, _before, after, _purpose in static_writes:
        actual = bytes(work[offset : offset + len(after)])
        if actual != after:
            raise PatcherError(
                f"Removal guard failed for {feature.id} at 0x{offset:X}: "
                f"expected {after.hex().upper()}, found {actual.hex().upper()}"
            )
    del work[static_raw:]
    records.append({
        "offset": f"0x{static_raw:X}",
        "before": static_page.hex().upper(),
        "after": "",
        "purpose": "truncate the owned VV3 serializer page",
        "owner": owner,
    })
    for offset, before, after, purpose in reversed(static_writes):
        work[offset : offset + len(before)] = before
        records.append({
            "offset": f"0x{offset:X}",
            "before": after.hex().upper(),
            "after": before.hex().upper(),
            "purpose": purpose,
            "owner": owner,
        })
    if len(work) != base_end:
        raise PatcherError("VV3 Expanded dependent removal did not restore the base tail.")
    return records


def _prepare_vv3_expanded_detail_origins_removal(
    work: bytearray,
    feature: FunPatch,
    patch_mode: str,
) -> list[dict[str, str]]:
    """Restore feature-owned constructor operands before Origins removal.

    Expanded rendering moves the two copied constructor stores only after all
    feature payloads have been composed.  Removal must therefore reverse that
    final overlay inside its private transaction before it can authenticate the
    original feature payload.  The feature reversal then restores zero stock
    bytes, so the layout overlay must not be reapplied.
    """
    if (
        patch_mode not in EXPANDED_PATCH_MODES
        or feature.id not in VV3_EXPANDED_DETAIL_ORIGINS_FEATURE_IDS
    ):
        return []
    checked: list[tuple[int, bytes, bytes]] = []
    for offset, before_value, after_value in VV3_EXPANDED_DETAIL_ORIGINS_REPLAY_DISPLACEMENTS:
        before = before_value.to_bytes(4, "little")
        after = after_value.to_bytes(4, "little")
        actual = bytes(work[offset : offset + 4])
        if actual != after:
            raise PatcherError(
                f"Removal guard failed for {feature.id} at 0x{offset:X}: "
                f"expected {after.hex().upper()}, found {actual.hex().upper()}"
            )
        checked.append((offset, after, before))
    records: list[dict[str, str]] = []
    for offset, before, after in checked:
        work[offset : offset + 4] = after
        records.append({
            "offset": f"0x{offset:X}",
            "before": before.hex().upper(),
            "after": after.hex().upper(),
            "purpose": (
                "remove the final VV3 Expanded Details constructor-field overlay "
                f"before removing {feature.id}"
            ),
            "owner": "automatic:vv3-expanded-detail-roster-layout",
        })
    return records


def _remove_feature_bytes(
    data: bytearray,
    feature: FunPatch,
    patch_mode: str,
    output_folder: Path | None = None,
) -> list[dict[str, str]]:
    """Guardedly undo one feature, including its owned append transaction."""
    original_data = bytes(data)
    work = bytearray(original_data)
    removed: list[dict[str, str]] = []
    removed.extend(
        _prepare_vv3_expanded_origins_automatic_removal(
            work, feature, patch_mode
        )
    )
    removed.extend(
        _prepare_vv3_expanded_detail_origins_removal(
            work, feature, patch_mode
        )
    )
    composition_overlay: tuple[dict[str, Any], bytes] | None = None
    if feature.id == VV1_ORIGINS_FEATURE_ID and len(work) == 0x90000:
        # Origins cannot be truncated while the Birth Control overlay still
        # occupies its reserved .vv1mc tail.  Refuse before touching any
        # Origins bytes; remove Birth Control first, or rerender from stock.
        birth_control = get_fun_patch(VV1_BIRTH_CONTROL_ID)
        overlay = _append_layout(
            birth_control,
            patch_mode,
            {VV1_ORIGINS_FEATURE_ID, VV1_BIRTH_CONTROL_ID},
        )
        if overlay and overlay.get("_composition_overlay") is True:
            page = _resolve_append_bytes(birth_control, overlay)
            start = int(overlay["overlay_offset"], 0)
            length = int(overlay["overlay_length"])
            if bytes(work[start : start + length]) == page[:length]:
                raise PatcherError(
                    "Cannot remove VV1 Origins while its Birth Control composition overlay remains; "
                    "remove Birth Control first or rerender the requested selection."
                )
    if feature.id == VV1_BIRTH_CONTROL_ID and len(work) == 0x90000:
        overlay = _append_layout(
            feature,
            patch_mode,
            {VV1_ORIGINS_FEATURE_ID, VV1_BIRTH_CONTROL_ID},
        )
        if overlay and overlay.get("_composition_overlay") is True:
            page = _resolve_append_bytes(feature, overlay)
            start = int(overlay["overlay_offset"], 0)
            length = int(overlay["overlay_length"])
            if bytes(work[start : start + length]) == page[:length]:
                composition_overlay = (overlay, page)
    if composition_overlay is None:
        # The same detection for any other feature that declares an overlay.
        #
        # Removal is handed only the feature being removed, so it cannot know
        # from the request which form was installed -- and it must undo the one
        # that actually is. The form is therefore read back out of the image:
        # an overlay is present exactly when its generated bytes are sitting at
        # its declared offset. Guessing instead would reverse the standalone
        # hook over an overlay install, fail the preimage guard, and leave the
        # hook pointing into a page that removal is about to truncate away.
        transaction = feature.raw.get("pe_append_transaction")
        overlays = (
            transaction.get("composition_overlays")
            if isinstance(transaction, dict)
            else None
        )
        if isinstance(overlays, dict):
            for base_id, overlay in overlays.items():
                if not isinstance(overlay, dict):
                    continue
                try:
                    start = int(overlay["overlay_offset"], 0)
                    length = int(overlay["overlay_length"])
                except (KeyError, TypeError, ValueError):
                    continue
                if start < 0 or length <= 0 or start + length > len(work):
                    continue
                candidate = {**overlay, "_composition_overlay": True}
                try:
                    page = _resolve_append_bytes(feature, candidate)
                except PatcherError:
                    continue
                if bytes(work[start : start + length]) == page[:length]:
                    composition_overlay = (candidate, page)
                    break
    patches = list(feature.patches)
    patches.extend(feature.raw.get("patch_mode_overrides", {}).get(patch_mode, []))
    # A feature may also declare composition_patches: a whole alternate patch
    # set, used instead of its ordinary one when a named feature is co-selected.
    # Installation swaps to that set; removal has to reverse the set that was
    # actually written, or it checks the standalone bytes against an image
    # carrying the relocated ones and refuses.  VV1 and VV2 parentage could not
    # be uninstalled at all when composed with their Origins feature, because
    # removal only ever reversed the standalone form.
    #
    # Which set was installed is read back out of the image rather than assumed
    # from the selection, because removal is handed one feature and not the set
    # it shipped with: whichever alternate's bytes are present at their own
    # offsets is the one to reverse.
    compositions = feature.raw.get("composition_patches")
    if isinstance(compositions, dict):
        for alternate in compositions.values():
            if not isinstance(alternate, list) or not alternate:
                continue
            present = True
            for patch in alternate:
                try:
                    offset = int(patch["offset"], 0)
                    after = _patch_bytes(patch, "after")
                except (KeyError, TypeError, ValueError):
                    present = False
                    break
                if bytes(work[offset : offset + len(after)]) != after:
                    present = False
                    break
            if present:
                patches = list(alternate)
                break
    if composition_overlay is not None:
        owned = [dict(patch, _owner=f"feature:{feature.id}") for patch in patches]
        if feature.id == VV1_BIRTH_CONTROL_ID:
            patches = _relocate_vv1_birth_control_hooks(
                owned,
                [feature],
                patch_mode,
                {VV1_ORIGINS_FEATURE_ID, VV1_BIRTH_CONTROL_ID},
            )
        else:
            # Removal has to undo exactly what installation wrote, so the
            # overlay's relocated hook bytes are what must be matched here
            # too -- reversing the standalone bytes would fail the preimage
            # check and leave the hook installed.
            overlay_layout, _ = composition_overlay
            base_id = overlay_layout.get("base_feature")
            patches = _relocate_composition_overlay_hooks(
                owned,
                [feature],
                patch_mode,
                {feature.id, base_id} if base_id else {feature.id},
            )
    for patch in reversed(patches):
        offset = int(patch["offset"], 0)
        before = _patch_bytes(patch, "before")
        after = _patch_bytes(patch, "after")
        actual = bytes(work[offset : offset + len(after)])
        if (
            feature.id == "vv5_full_mastery_all_stage_a_candidate"
            and offset == 0xDB766
            and actual == before
        ):
            continue
        if actual == after and SHARED_SECTION_HEADERS.get(
            (feature.raw.get("game_id"), offset)
        ) == (before.hex().upper(), after.hex().upper()):
            # The safety layer makes this same header write and still needs
            # it (its record guards live in that page): it stays.
            continue
        if actual != after:
            raise PatcherError(
                f"Removal guard failed for {feature.id} at {patch['offset']}: "
                f"expected {after.hex().upper()}, found {actual.hex().upper()}"
            )
        work[offset : offset + len(before)] = before
        removed.append(
            {
                "offset": patch["offset"],
                "before": after.hex().upper(),
                "after": before.hex().upper(),
                "purpose": f"remove {feature.id}: {patch['purpose']}",
                "owner": f"feature:{feature.id}",
            }
        )
    layout = None if composition_overlay is not None else _append_layout(feature, patch_mode)
    if composition_overlay is not None:
        overlay, page = composition_overlay
        start = int(overlay["overlay_offset"], 0)
        length = int(overlay["overlay_length"])
        preimage = _resolve_overlay_preimage(overlay)
        if bytes(work[start : start + length]) != page[:length]:
            raise PatcherError(
                f"{feature.name} composition overlay removal guard failed at 0x{start:X}."
            )
        work[start : start + length] = preimage
        removed.append(
            {
                "offset": f"0x{start:X}",
                "before": page[:length].hex().upper(),
                "after": preimage.hex().upper(),
                "purpose": f"restore reserved zero range after removing {feature.id} composition overlay",
                "owner": f"feature:{feature.id}",
            }
        )
    if layout is not None:
        append_offset = int(layout["append_offset"], 0)
        append_bytes = _resolve_append_bytes(feature, layout)
        if len(work) != append_offset + len(append_bytes):
            raise PatcherError(
                f"{feature.name} cannot be removed: appended file length is not owned."
            )
        actual = bytes(work[append_offset:])
        if actual != append_bytes:
            raise PatcherError(
                f"{feature.name} cannot be removed: appended page guard differs."
            )
        del work[append_offset:]
        for item in reversed(layout["header_patches"]):
            offset = int(item["offset"], 0)
            before = _patch_bytes(item, "before")
            after = _patch_bytes(item, "after")
            actual = bytes(work[offset : offset + len(after)])
            if actual != after:
                raise PatcherError(
                    f"{feature.name} removal header guard failed at {item['offset']}."
                )
            work[offset : offset + len(before)] = before
        removed.append(
            {
                "offset": layout["append_offset"],
                "before": append_bytes.hex().upper(),
                "after": "",
                "purpose": f"truncate owned append for {feature.id}",
                "owner": f"feature:{feature.id}",
            }
        )
    reset_records = _rebalance_start_over_reset(work, feature)
    reset_records += _rebalance_main_menu_start_over(work, feature)
    removed.extend(reset_records)
    checksum_offset, _ = _pe_checksum_layout(work)
    struct.pack_into("<I", work, checksum_offset, 0)
    struct.pack_into("<I", work, checksum_offset, pe_checksum(work))
    if output_folder is not None:
        companion_feature = feature
        game_id = feature.raw.get("game_id")
        ships_reset = any(
            item.get("destination") == START_OVER_RESET_COMPANION_DESTINATION
            for item in feature.raw.get("companion_files", [])
        )
        if game_id in START_OVER_RESET_HOOK_FILE and (ships_reset or reset_records):
            # The Save Reset DLL follows the hook: it stays while any feature
            # still routes Start Over through it, and goes with the last one.
            own = [
                item for item in feature.raw.get("companion_files", [])
                if item.get("destination") != START_OVER_RESET_COMPANION_DESTINATION
            ]
            if not _start_over_reset_hook_live(work, game_id):
                _patches, reset_companion = _start_over_reset_from_origins(game_id)
                own.append(reset_companion)
            companion_feature = Record({**feature.raw, "companion_files": own})
        _remove_companion_files(output_folder, [companion_feature])
    data[:] = work
    return removed


def _remove_feature_with_dependency_guard(
    data: bytearray,
    feature: FunPatch,
    installed_features: list[FunPatch],
    patch_mode: str,
) -> list[dict[str, str]]:
    dependents = [
        item.id
        for item in installed_features
        if item.id != feature.id and feature.id in _dependency_ids(item)
    ]
    if dependents:
        raise PatcherError(
            f"Cannot remove {feature.id} while dependent optional patch(es) remain: "
            + ", ".join(sorted(dependents))
        )
    return _remove_feature_bytes(data, feature, patch_mode)


VV4_FULL_HEAL_CANDIDATE_EXE_HASHES = {
    "collection_progression": "26E82AF29118312978A94225B3D3094511B1765C44185F416F600272A7DB80B9",
    "immediate_fixed": "6220D3B9572809A713C9D6274364844AB486834419FCE4AA9DDDABC3AAED1274",
}
VV5_INDIVIDUAL_RUNNING_CANDIDATE_ID = "vv5_individual_grant_running_candidate"
VV5_INDIVIDUAL_RUNNING_CANDIDATE_PATHS = {
    "manifest": ROOT / "data" / "candidates" / "vv5_individual_running_candidate.json",
    "map": ROOT / "data" / "candidates" / "vv5_individual_running_candidate_map.json",
}
VV5_INDIVIDUAL_RUNNING_PARENT_SHA256 = {
    "collection_progression": "857E22D7C361B802508BF789C3CC486E42E76021F5AA579BB1D16CC6E0D017A0",
}
VV5_INDIVIDUAL_RUNNING_MANIFEST_SHA256 = "3428B76561848DF6B85DB3FE95DFC20DCD36E711A086CC29EA1B18ADB6C22044"
VV5_INDIVIDUAL_RUNNING_MAP_SHA256 = "B8D8312894BDF4E9CE312067C3DB137A2FA0F6FF82760B61C98F5D0613E8B669"
VV5_INDIVIDUAL_RUNNING_HELPER_SHA256 = "9692B2C08FEB1F76AA70709C59539B9A76369FE46C5C2E5888A965DA2D562FCC"
VV5_INDIVIDUAL_RUNNING_PAGE_SHA256 = "9DA0E15FA9AB09FF986CC5F132DDB9C7662F77C445634504DDEA9DFAACF1C3F2"


def publish_vv4_full_heal_removal(
    output_folder: Path,
    executable_name: str,
    feature: FunPatch,
    patch_mode: str,
) -> list[dict[str, str]]:
    """Atomically restore the parent EXE and companion DLL together.

    The candidate files are verified before staging, both replacements are
    backed up on the destination volume, and any replace/postverify failure
    restores both originals.  No mixed candidate/parent state is published.
    """
    if feature.id != VV4_FULL_HEAL_CANDIDATE_ID:
        raise PatcherError("VV4 Full Heal removal requires the certified candidate feature.")
    root = Path(output_folder).resolve()
    exe = (root / executable_name).resolve()
    if exe.parent != root or not exe.is_file():
        raise PatcherError("VV4 Full Heal removal executable path is unsafe or missing.")
    companion_item = next(iter(feature.raw.get("companion_files", [])), None)
    if companion_item is None:
        raise PatcherError("VV4 Full Heal companion metadata is missing.")
    dll = root / _safe_companion_destination(companion_item["destination"])
    if not dll.is_file():
        raise PatcherError("VV4 Full Heal removal companion is missing.")
    candidate_exe_hash = VV4_FULL_HEAL_CANDIDATE_EXE_HASHES.get(patch_mode)
    if candidate_exe_hash is None or sha256(exe) != candidate_exe_hash:
        raise PatcherError("VV4 Full Heal removal executable preimage mismatch.")
    candidate_dll_hash = str(companion_item["sha256"]).upper()
    if sha256(dll) != candidate_dll_hash:
        raise PatcherError("VV4 Full Heal removal companion preimage mismatch.")
    work = bytearray(exe.read_bytes())
    removed = _remove_feature_bytes(work, feature, patch_mode, output_folder=None)
    expected_parent_hash = {
        "collection_progression": VV4_FULL_HEAL_PARENT_COLLECTION_SHA256,
        "immediate_fixed": VV4_FULL_HEAL_PARENT_IMMEDIATE_SHA256,
    }.get(patch_mode)
    if expected_parent_hash is None or hashlib.sha256(work).hexdigest().upper() != expected_parent_hash:
        raise PatcherError("VV4 Full Heal removal did not reconstruct the certified parent EXE.")
    restore_source = (ROOT / str(companion_item["restore_source"])).resolve()
    restore_hash = str(companion_item["restore_sha256"]).upper()
    if not restore_source.is_file() or sha256(restore_source) != restore_hash:
        raise PatcherError("VV4 Full Heal parent companion restore source is missing or corrupt.")
    parent = root.parent
    destination_precondition = _capture_tree_snapshot(root)
    stage = parent / f".{root.name}.remove-stage-{uuid.uuid4().hex}"
    if os.path.lexists(stage):
        raise PatcherError("VV4 Full Heal removal staging collision.")
    stage.mkdir()
    staged_exe = stage / executable_name
    staged_dll = stage / dll.name
    backup_exe = stage / f"{executable_name}.backup"
    backup_dll = stage / f"{dll.name}.backup"
    replaced: list[tuple[Path, Path]] = []
    unresolved: list[dict[str, Any]] = []
    try:
        staged_exe.write_bytes(work)
        shutil.copy2(restore_source, staged_dll)
        if sha256(staged_exe) != expected_parent_hash or sha256(staged_dll) != restore_hash:
            raise PatcherError("VV4 Full Heal removal staged verification failed.")
        # Immediate race recheck before either replace.
        if sha256(exe) != candidate_exe_hash or sha256(dll) != candidate_dll_hash:
            raise PatcherError("VV4 Full Heal removal destination changed before replace.")
        shutil.copy2(exe, backup_exe)
        shutil.copy2(dll, backup_dll)
        os.replace(staged_exe, exe)
        replaced.append((exe, backup_exe))
        os.replace(staged_dll, dll)
        replaced.append((dll, backup_dll))
        if sha256(exe) != expected_parent_hash or sha256(dll) != restore_hash:
            raise PatcherError("VV4 Full Heal removal postverify failed.")
        return removed
    except Exception:
        # Restore every destination that may have been replaced, in reverse
        # order, using the verified backups.  If no replace occurred the
        # original files were never touched.
        if (exe, backup_exe) not in replaced and backup_exe.is_file() and sha256(exe) == expected_parent_hash:
            replaced.append((exe, backup_exe))
        if (dll, backup_dll) not in replaced and backup_dll.is_file() and sha256(dll) == restore_hash:
            replaced.append((dll, backup_dll))
        for destination, backup in reversed(replaced):
            expected = candidate_exe_hash if destination == exe else candidate_dll_hash
            try:
                if not backup.is_file() or sha256(backup) != expected:
                    raise PatcherError(f"Removal backup verification failed: {backup}")
                os.replace(backup, destination)
                if not destination.is_file() or sha256(destination) != expected:
                    raise PatcherError(f"Removal restore verification failed: {destination}")
            except Exception as restore_error:
                unresolved.append(
                    {
                        "original_path": str(destination),
                        "original_sha256": expected,
                        "original_size": destination.stat().st_size if destination.is_file() else None,
                        "backup_path": str(backup),
                        "backup_sha256": sha256(backup) if backup.is_file() else None,
                        "backup_size": backup.stat().st_size if backup.is_file() else None,
                        "relative_path": destination.relative_to(root).as_posix(),
                        "error": str(restore_error),
                    }
                )
        if unresolved:
            recovery_dir = parent / f".{root.name}.remove-recovery-{uuid.uuid4().hex}"
            if os.path.lexists(recovery_dir):
                raise PatcherError("VV4 Full Heal removal recovery destination collision.")
            recovery_dir.mkdir()
            retained = recovery_dir / "backups"
            retained.mkdir()
            for item in unresolved:
                backup = Path(item["backup_path"])
                if backup.is_file():
                    os.replace(backup, retained / backup.name)
                    item["backup_path"] = str(retained / backup.name)
                    # The retained original candidate backup is authoritative
                    # for both the original size and hash in recovery records.
                    item["original_size"] = (retained / backup.name).stat().st_size
                    item["backup_size"] = item["original_size"]
                    item["backup_sha256"] = sha256(retained / backup.name)
            retained_stage = recovery_dir / "stage"
            if stage.exists():
                os.replace(stage, retained_stage)
                for item in unresolved:
                    item["stage_path"] = str(retained_stage)
            stage_snapshot = _capture_tree_snapshot(retained_stage) if retained_stage.exists() else None
            restored_snapshot = _capture_tree_snapshot(root)
            restored_entries = {item["relative_path"]: item for item in restored_snapshot["entries"]}
            for item in unresolved:
                rel = item["relative_path"]
                restored_entries[rel] = {
                    "relative_path": rel,
                    "type": "file",
                    "size": item["original_size"],
                    "sha256": item["original_sha256"],
                }
            restored_snapshot["entries"] = sorted(restored_entries.values(), key=lambda entry: entry["relative_path"])
            report_records = [
                {
                    "relative_path": item["relative_path"],
                    "original_path": item["original_path"],
                    "sha256": item["original_sha256"],
                    "size": item["original_size"],
                    "backup_path": item["backup_path"],
                }
                for item in unresolved
            ]
            _write_recovery_report(
                recovery_dir,
                "remove",
                report_records,
                retained,
                destination_root=root,
                destination_snapshot=_capture_tree_snapshot(root),
                restored_snapshot=restored_snapshot,
                destination_precondition=destination_precondition,
                staged_copy_root=retained_stage if retained_stage.exists() else None,
            )
            raise PatcherError(f"VV4 Full Heal removal recovery is unresolved; evidence retained at {recovery_dir}")
        raise
    finally:
        if stage.exists() and not unresolved:
            _cleanup_owned_tree(stage)


def recover_vv4_transaction(recovery_dir: Path) -> None:
    """Replay a strict schema-v3 production recovery report safely."""
    root = Path(recovery_dir).absolute()
    _validate_recovery_root_no_follow(root)
    report = root / "recovery-report.json"
    try:
        report_bytes, _ = _read_recovery_file(report)
    except PatcherError as exc:
        raise PatcherError("Recovery report is missing or unsafe.") from exc
    payload = json.loads(report_bytes.decode("utf-8"))
    _validate_vv4_recovery_payload(payload, root)
    destination = payload["destination"]
    destination_root = Path(destination["root"])
    retry_state = destination["retry_state"]
    retry_snapshot = {"exists": False, "entries": []} if retry_state["kind"] == "absent" else retry_state["snapshot"]
    if not _tree_snapshot_matches(destination_root, retry_snapshot):
        raise PatcherError("Recovery destination changed or contains unknown members.")
    ownership = payload["ownership"]
    backup_area = ownership["original_backup_root"]
    backup_root = root / backup_area["path"] if backup_area["path"] else None
    stage_area = ownership["retained_removal_stage_root"]
    retained_stage = root / stage_area["path"] if stage_area["path"] else None
    if backup_root is not None and not _tree_snapshot_matches(backup_root, backup_area["snapshot"]):
        raise PatcherError("Recovery backups changed or contain unknown members.")
    if retained_stage is not None and not _tree_snapshot_matches(retained_stage, stage_area["snapshot"]):
        raise PatcherError("Recovery retained stage changed or contains unknown members.")
    restored_state = payload["restored_state"]
    restored_snapshot = {"exists": False, "entries": []} if restored_state is None else restored_state
    actions: list[tuple[Path, Path, str, int]] = []
    for item in payload["members"]:
        destination_path = Path(str(item["original_path"]))
        backup = root / str(item["backup_relative_path"])
        expected = str(item["original_sha256"]).upper()
        rel = Path(str(item["relative_path"]))
        try:
            actual_relative = destination_path.absolute().relative_to(destination_root.absolute())
        except ValueError as exc:
            raise PatcherError("Recovery destination escapes its recorded root.") from exc
        if actual_relative.as_posix().casefold() != rel.as_posix().casefold():
            raise PatcherError("Recovery destination path does not match its relative path.")
        data, info = _read_recovery_file(backup)
        if hashlib.sha256(data).hexdigest().upper() != expected or len(data) != int(item["backup_size"]):
            raise PatcherError("Recovery backup is corrupt or size-mismatched.")
        if int(item["original_size"]) != info.st_size:
            raise PatcherError("Recovery original/backup size accounting is inconsistent.")
        actions.append((destination_path, backup, expected, info.st_size))
    replay_stage = root / f".replay-stage-{uuid.uuid4().hex}"
    replay_files: list[tuple[Path, Path, str, int]] = []
    try:
        replay_stage.mkdir()
        for index, (destination_path, backup, expected, size) in enumerate(actions):
            staged = replay_stage / f"member-{index:04d}.bin"
            data, _ = _read_recovery_file(backup)
            with staged.open("xb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            staged_data, staged_info = _read_recovery_file(staged)
            if hashlib.sha256(staged_data).hexdigest().upper() != expected or staged_info.st_size != size:
                raise PatcherError("Replay staging verification failed.")
            replay_files.append((destination_path, staged, expected, size))
        for destination_path, staged, expected, _size in replay_files:
            destination_path.parent.mkdir(parents=True, exist_ok=True)
            os.replace(staged, destination_path)
            data, _ = _read_recovery_file(destination_path)
            if hashlib.sha256(data).hexdigest().upper() != expected:
                raise PatcherError("Recovered destination failed verification.")
        if not _tree_snapshot_matches(destination_root, restored_snapshot):
            raise PatcherError("Recovered destination is not an exact complete tree.")
    except Exception as exc:
        current = _capture_tree_snapshot(destination_root)
        payload["destination"]["failure_diagnostic"] = current
        payload["destination"]["retry_state"] = {"kind": "tree", "snapshot": current} if current.get("exists") else {"kind": "absent"}
        if backup_root is not None:
            payload["ownership"]["original_backup_root"]["snapshot"] = _capture_tree_snapshot(backup_root)
        if replay_stage.exists():
            try:
                _cleanup_owned_tree(replay_stage)
            except (OSError, PatcherError):
                payload["ownership"]["replay_stage_root"] = {"path": replay_stage.relative_to(root).as_posix(), "snapshot": _capture_tree_snapshot(replay_stage)}
        _atomic_write_recovery_json(report, payload)
        raise PatcherError(f"Recovery remains unresolved at {root}") from exc
    else:
        if backup_root is not None:
            _cleanup_owned_tree(backup_root)
        if replay_stage.exists():
            _cleanup_owned_tree(replay_stage)
    if not _tree_snapshot_matches(destination_root, restored_snapshot):
        raise PatcherError("Recovered destination is not an exact complete tree.")
    final_snapshot = _capture_tree_snapshot(root)
    declared_prefixes = [str(area["path"]).rstrip("/") for area in ownership.values() if isinstance(area, dict) and area.get("path")]
    for entry in final_snapshot.get("entries", []):
        rel = str(entry["relative_path"])
        if rel == "recovery-report.json":
            continue
        if not any(rel == prefix or rel.startswith(prefix + "/") for prefix in declared_prefixes):
            raise PatcherError("Recovery contains unknown material; evidence retained.")
    if retained_stage is not None and retained_stage.exists():
        _cleanup_owned_tree(retained_stage)
    report.unlink(missing_ok=True)
    _cleanup_owned_tree(root)


def _fun_patch_support(
    build: Build, fun_patches: list[FunPatch]
) -> list[dict[str, str]]:
    selected_ids = {patch.id for patch in fun_patches}
    patches: list[dict[str, str]] = []
    for support in _manifest().get("fun_patch_support", []):
        if support["game_id"] != build.id:
            continue
        if selected_ids.intersection(support["when_any"]):
            for patch in support["patches"]:
                tagged = dict(patch)
                tagged["_owner"] = "automatic:compatibility"
                patches.append(tagged)
    return patches


def _relocation_ledger_sha256(patches: list[dict[str, Any]]) -> str:
    canonical = json.dumps(
        patches,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest().upper()


def _pe_export_names(data: bytes) -> set[bytes]:
    """Every name in a PE32 image's export directory.

    Parsed rather than searched: a name appearing in the file's string pool is
    not evidence that the function is exported, so a companion whose export a
    rebuild dropped would otherwise pass every check while silently disabling
    the feature that resolves it at runtime.
    """
    pe = int.from_bytes(data[0x3C:0x40], "little")
    if data[pe : pe + 4] != b"PE\0\0":
        raise PatcherError("companion is not a PE image.")
    opt = pe + 24
    if int.from_bytes(data[opt : opt + 2], "little") != 0x10B:
        raise PatcherError("companion is not a PE32 image.")
    section_count = int.from_bytes(data[pe + 6 : pe + 8], "little")
    opt_size = int.from_bytes(data[pe + 20 : pe + 22], "little")
    sections = []
    for i in range(section_count):
        h = pe + 24 + opt_size + i * 40
        sections.append((
            int.from_bytes(data[h + 12 : h + 16], "little"),   # virtual address
            int.from_bytes(data[h + 16 : h + 20], "little"),   # virtual size
            int.from_bytes(data[h + 20 : h + 24], "little"),   # raw pointer
        ))

    def at(rva: int, length: int) -> bytes:
        for va, size, raw in sections:
            if va <= rva < va + size:
                start = raw + (rva - va)
                return data[start : start + length]
        raise PatcherError("companion export table points outside every section.")

    directory_rva = int.from_bytes(data[opt + 96 : opt + 100], "little")
    if not directory_rva:
        return set()
    table = at(directory_rva, 40)
    name_count = int.from_bytes(table[24:28], "little")
    names_rva = int.from_bytes(table[32:36], "little")
    names = set()
    for i in range(name_count):
        rva = int.from_bytes(at(names_rva + i * 4, 4), "little")
        names.add(at(rva, 128).split(b"\0", 1)[0])
    return names


def _validate_vv5_origins_relocation_contract(
    feature: FunPatch,
    relocation: dict[str, Any],
) -> None:
    if feature.id != "vv5_enable_origins_exclusive_features":
        return
    if (
        relocation.get("stock_virtual_address") != "0x7B2000"
        or relocation.get("expanded_virtual_address") != "0x8EB000"
    ):
        raise PatcherError("VV5 Origins relocation range is not the certified range.")
    evidence = relocation.get("evidence")
    expected_evidence = {
        "exact_stock_sha256": VV5_ORIGINS_STOCK_SHA256,
        "current_feature_sites": 66,
        "payload_internal_absolute_sites": 23,
        "cross_section_rel32_sites": 36,
        "external_absolute_sites": 7,
        "expanded_mode_native_override_sites": 2,
        "complete_current_feature_relocation_sites": 43,
    }
    if not isinstance(evidence, dict) or any(
        evidence.get(key) != value for key, value in expected_evidence.items()
    ):
        raise PatcherError("VV5 Origins relocation evidence or exact stock hash drifted.")
    patches = relocation.get("patches")
    if not isinstance(patches, list) or len(patches) != 66:
        raise PatcherError("VV5 Origins relocation ledger must contain exactly 66 rows.")
    by_offset: dict[str, dict[str, Any]] = {}
    for patch in patches:
        offset = patch.get("offset") if isinstance(patch, dict) else None
        if not isinstance(offset, str) or offset in by_offset:
            raise PatcherError("VV5 Origins relocation ledger contains duplicate or malformed offsets.")
        by_offset[offset] = patch
    partitions = VV5_ORIGINS_RELOCATION_PARTITIONS
    expected_offsets = set().union(*partitions.values())
    if set(by_offset) != expected_offsets:
        raise PatcherError("VV5 Origins relocation ledger has missing or unexpected rows.")
    stock_va = int(relocation["stock_virtual_address"], 0)
    expanded_va = int(relocation["expanded_virtual_address"], 0)
    delta = expanded_va - stock_va
    if delta <= 0:
        raise PatcherError("VV5 Origins relocation range has a non-positive delta.")
    override_offsets = set(VV5_ORIGINS_NATIVE_OVERRIDE_PREIMAGES)
    actual_override_offsets: set[str] = set()
    for offset, patch in by_offset.items():
        kind = patch.get("kind", "absolute")
        before_hex = patch.get("before")
        try:
            before = bytes.fromhex(before_hex)
        except (TypeError, ValueError) as exc:
            raise PatcherError(f"VV5 Origins relocation preimage is malformed at {offset}.") from exc
        if len(before) != 4:
            raise PatcherError(f"VV5 Origins relocation preimage is not a DWORD at {offset}.")
        if offset in partitions["cross_section_rel32"]:
            if kind != "rel32":
                raise PatcherError(f"VV5 rel32 relocation class drifted at {offset}.")
            try:
                source_expanded = int(patch["source_expanded_virtual_address"], 0)
                target_stock = int(patch["target_stock_virtual_address"], 0)
                target_expanded = int(patch["target_expanded_virtual_address"], 0)
            except (KeyError, TypeError, ValueError) as exc:
                raise PatcherError(f"VV5 rel32 relocation metadata is incomplete at {offset}.") from exc
            source_stock = (
                source_expanded - delta
                if expanded_va <= source_expanded < expanded_va + 0x1000
                else source_expanded
            )
            expected_before = (target_stock - (source_stock + 5)).to_bytes(
                4, "little", signed=True
            )
            if before != expected_before:
                raise PatcherError(f"VV5 rel32 stock preimage drifted at {offset}.")
            target_in_shr = stock_va <= target_stock < stock_va + 0x1000
            expected_target = target_stock + delta if target_in_shr else target_stock
            if target_expanded != expected_target:
                raise PatcherError(f"VV5 rel32 moved/unmoved target drifted at {offset}.")
            if offset in override_offsets:
                expected_before, expected_skip = VV5_ORIGINS_NATIVE_OVERRIDE_PREIMAGES[offset]
                if before_hex != expected_before or patch.get("expanded_skip_before") != expected_skip:
                    raise PatcherError(f"VV5 native override guard drifted at {offset}.")
                actual_override_offsets.add(offset)
            elif patch.get("expanded_skip_before") is not None:
                raise PatcherError(f"VV5 unexpected native override guard at {offset}.")
        elif offset in partitions["payload_internal_absolute"] or offset in partitions["external_absolute"]:
            if kind != "absolute":
                raise PatcherError(f"VV5 absolute relocation class drifted at {offset}.")
            value = int.from_bytes(before, "little")
            if not stock_va <= value < stock_va + 0x1000:
                raise PatcherError(f"VV5 absolute relocation points outside stock .shr at {offset}.")
            if offset in partitions["external_absolute"]:
                if (
                    patch.get("target_stock_virtual_address") != f"0x{value:X}"
                    or patch.get("target_expanded_virtual_address") != f"0x{value + delta:X}"
                ):
                    raise PatcherError(f"VV5 external absolute target drifted at {offset}.")
            elif patch.get("expanded_skip_before") is not None:
                raise PatcherError(f"VV5 unexpected native override guard at {offset}.")
        else:
            raise PatcherError(f"VV5 relocation partition is undefined at {offset}.")
    if actual_override_offsets != override_offsets:
        raise PatcherError("VV5 native override partition is incomplete.")
    if relocation.get("ledger_sha256") != VV5_ORIGINS_RELOCATION_LEDGER_SHA256:
        raise PatcherError("VV5 Origins relocation ledger digest drifted.")
    if _relocation_ledger_sha256(patches) != VV5_ORIGINS_RELOCATION_LEDGER_SHA256:
        raise PatcherError("VV5 Origins relocation row identity drifted.")


def _relocate_expanded_shr_fun_patches(
    build: Build,
    patch_mode: str,
    fun_patches: list[FunPatch],
    data: bytearray,
) -> list[dict[str, str]]:
    """Relocate absolute pointers embedded in fun payloads after .shr moves.

    The experimental VV3-VV5 layout moves the stock ``.shr`` section.  Fun
    patches are applied after the expanded manifest, so payloads installed by
    a fun feature need their own exact-build relocation pass.  This is driven
    by explicit manifest guards; no broad byte-pattern search is performed.
    """
    if patch_mode not in EXPANDED_PATCH_MODES:
        return []

    planned: list[dict[str, Any]] = []
    occupied: dict[int, str] = {}
    for feature in fun_patches:
        relocation = feature.raw.get("expanded_shr_relocations")
        if not relocation:
            continue
        if build.id not in {"vv4", "vv5"}:
            raise PatcherError(
                f"{feature.name} declares an expanded .shr relocation but is not a VV4/VV5 feature."
            )
        expected_identity = EXPANDED_MANIFEST_IDENTITIES[build.id]
        if feature.raw.get("game_id") != build.id:
            raise PatcherError(
                f"{feature.name} expanded .shr relocation game identity does not match {build.id}."
            )
        if build.sha256 != expected_identity["source_sha256"]:
            raise PatcherError(
                f"{feature.name} expanded .shr relocation requires the exact {build.id} stock fingerprint."
            )
        _validate_vv5_origins_relocation_contract(feature, relocation)
        try:
            stock_va = int(relocation["stock_virtual_address"], 0)
            expanded_va = int(relocation["expanded_virtual_address"], 0)
        except (KeyError, TypeError, ValueError) as exc:
            raise PatcherError("Internal expanded .shr relocation range is malformed.") from exc
        delta = expanded_va - stock_va
        if delta <= 0:
            raise PatcherError("Internal expanded .shr relocation has a non-positive delta.")
        for patch in relocation.get("patches", []):
            if not isinstance(patch, dict):
                raise PatcherError("Internal expanded .shr relocation row is malformed.")
            try:
                offset = int(patch["offset"], 0)
                before = bytes.fromhex(patch["before"])
            except (KeyError, TypeError, ValueError) as exc:
                raise PatcherError("Internal expanded .shr relocation row is malformed.") from exc
            if offset < 0 or offset + 4 > len(data):
                raise PatcherError(
                    f"Expanded .shr relocation at {patch.get('offset')} is outside the input buffer."
                )
            if len(before) != 4:
                raise PatcherError(
                    f"Internal expanded .shr relocation at {patch['offset']} is not a DWORD."
                )
            actual = bytes(data[offset : offset + 4])
            relocation_status = None
            if actual != before:
                # VV5's expanded-mode overrides deliberately restore the two
                # stock doubler hooks.  Their relocation rows remain in the
                # complete IDA ledger, but a native preimage is a guarded
                # no-op rather than permission to rewrite an unrelated stock
                # instruction.
                skipped = patch.get("expanded_skip_before")
                if skipped:
                    try:
                        skipped_bytes = bytes.fromhex(skipped)
                    except (TypeError, ValueError) as exc:
                        raise PatcherError(
                            f"Expanded .shr relocation override guard is malformed at {patch['offset']}."
                        ) from exc
                    if len(skipped_bytes) != 4:
                        raise PatcherError(
                            f"Expanded .shr relocation override guard is not a DWORD at {patch['offset']}."
                        )
                    if actual == skipped_bytes:
                        after = actual
                        relocation_status = "native_override_preserved"
                    else:
                        raise PatcherError(
                            f"Expanded .shr relocation guard failed at {patch['offset']}: "
                            f"expected {before.hex().upper()}, found {actual.hex().upper()}"
                        )
                else:
                    raise PatcherError(
                        f"Expanded .shr relocation guard failed at {patch['offset']}: "
                        f"expected {before.hex().upper()}, found {actual.hex().upper()}"
                    )
            else:
                kind = patch.get("kind", "absolute")
                if kind == "absolute":
                    value = int.from_bytes(before, "little")
                    if not stock_va <= value < stock_va + 0x1000:
                        raise PatcherError(
                            f"Expanded .shr relocation at {patch['offset']} points outside stock .shr."
                        )
                    declared_stock = patch.get("target_stock_virtual_address")
                    if declared_stock is not None:
                        try:
                            declared_stock_value = int(declared_stock, 0)
                        except (TypeError, ValueError) as exc:
                            raise PatcherError(
                                f"Expanded .shr relocation at {patch['offset']} has a malformed stock target."
                            ) from exc
                        if declared_stock_value != value:
                            raise PatcherError(
                                f"Expanded .shr relocation at {patch['offset']} has an inconsistent stock target."
                            )
                    after = (value + delta).to_bytes(4, "little")
                    declared_expanded = patch.get("target_expanded_virtual_address")
                    if declared_expanded is not None:
                        try:
                            declared_expanded_value = int(declared_expanded, 0)
                        except (TypeError, ValueError) as exc:
                            raise PatcherError(
                                f"Expanded .shr relocation at {patch['offset']} has a malformed expanded target."
                            ) from exc
                        if declared_expanded_value != value + delta:
                            raise PatcherError(
                                f"Expanded .shr relocation at {patch['offset']} has an inconsistent expanded target."
                            )
                elif kind == "rel32":
                    try:
                        source_value = patch.get("source_expanded_virtual_address")
                        if source_value is None:
                            source_value = patch["source_virtual_address"]
                        source_va = int(source_value, 0)
                        target_stock_va = int(patch["target_stock_virtual_address"], 0)
                    except (KeyError, TypeError, ValueError) as exc:
                        raise PatcherError(
                            f"Internal expanded .shr rel32 relocation at {patch['offset']} is missing source/target metadata."
                        ) from exc
                    source_stock_va = (
                        source_va - delta
                        if expanded_va <= source_va < expanded_va + 0x1000
                        else source_va
                    )
                    expected_before = (target_stock_va - (source_stock_va + 5)).to_bytes(
                        4, "little", signed=True
                    )
                    if actual != expected_before:
                        raise PatcherError(
                            f"Expanded .shr rel32 stock preimage guard failed at {patch['offset']}: "
                            f"expected {expected_before.hex().upper()}, found {actual.hex().upper()}"
                        )
                    # A rel32 operand can itself live inside the moved .shr
                    # payload.  VV4's 0xCC02A row predates the explicit
                    # source_expanded_virtual_address field used by VV5, so
                    # infer the moved source from the certified source range
                    # rather than relocating only its target.
                    if (
                        patch.get("source_expanded_virtual_address") is None
                        and stock_va <= source_va < stock_va + 0x1000
                    ):
                        source_va += delta
                    target_in_shr = stock_va <= target_stock_va < stock_va + 0x1000
                    target_expanded_va = (
                        target_stock_va + delta if target_in_shr else target_stock_va
                    )
                    declared_target = patch.get("target_expanded_virtual_address")
                    if declared_target is not None:
                        try:
                            declared_target_value = int(declared_target, 0)
                        except (TypeError, ValueError) as exc:
                            raise PatcherError(
                                f"Expanded .shr rel32 relocation at {patch['offset']} has a malformed expanded target."
                            ) from exc
                        if declared_target_value != target_expanded_va:
                            raise PatcherError(
                                f"Expanded .shr rel32 relocation at {patch['offset']} has an inconsistent expanded target."
                            )
                    rel32 = target_expanded_va - (source_va + 5)
                    try:
                        after = rel32.to_bytes(4, "little", signed=True)
                    except OverflowError as exc:
                        raise PatcherError(
                            f"Expanded .shr rel32 relocation at {patch['offset']} is out of range."
                        ) from exc
                else:
                    raise PatcherError(
                        f"Internal expanded .shr relocation at {patch['offset']} has unknown kind {kind!r}."
                    )
            for write_offset in range(offset, offset + 4):
                prior_offset = occupied.get(write_offset)
                if prior_offset is not None:
                    raise PatcherError(
                        f"Expanded .shr relocation writes overlap at {patch['offset']} and {prior_offset}."
                    )
            for write_offset in range(offset, offset + 4):
                occupied[write_offset] = patch["offset"]
            planned.append(
                {
                    "feature": feature,
                    "patch": patch,
                    "offset": offset,
                    "before": actual,
                    "after": after,
                    "relocation_status": relocation_status,
                }
            )
    for item in planned:
        offset = item["offset"]
        data[offset : offset + 4] = item["after"]
    applied: list[dict[str, str]] = []
    for item in planned:
        feature = item["feature"]
        patch = item["patch"]
        record = {
            "offset": patch["offset"],
            "before": item["before"].hex().upper(),
            "after": item["after"].hex().upper(),
            "purpose": patch.get(
                "purpose",
                "relocate fun-patch .shr pointer for expanded 256 mode",
            ),
            "owner": f"feature:{feature.id}",
            "virtual_address": _virtual_address_for_offset(bytes(data), item["offset"]),
        }
        if item["relocation_status"] is not None:
            record["relocation_status"] = item["relocation_status"]
        applied.append(record)
    return applied


def _apply_vv5_task9_post_relocation_hook(
    data: bytearray,
    build: Build,
    patch_mode: str,
    fun_patches: list[FunPatch],
) -> list[dict[str, str]]:
    """Bind the one Task9 cross-section hook omitted by frozen C342.

    This exact Task9-owned guard intentionally runs only after the immutable
    66-row relocation pass. It does not add, remove, or reinterpret a C342
    row and is a stock-mode no-op.
    """
    if build.id != "vv5" or patch_mode not in EXPANDED_PATCH_MODES:
        return []
    owners = [
        feature
        for feature in fun_patches
        if feature.id == "vv5_enable_origins_exclusive_features"
        and "task9_expanded_post_relocation_patches" in feature.raw
    ]
    if not owners:
        return []
    if len(owners) != 1:
        raise PatcherError("VV5 Task9 post-relocation hook owner is not unique.")
    rows_by_mode = owners[0].raw.get("task9_expanded_post_relocation_patches")
    if not isinstance(rows_by_mode, dict) or set(rows_by_mode) != EXPANDED_PATCH_MODES:
        raise PatcherError("VV5 Task9 post-relocation hook modes drifted.")
    rows = rows_by_mode.get(patch_mode)
    if rows != [VV5_TASK9_EXPANDED_HOOK]:
        raise PatcherError("VV5 Task9 post-relocation hook row drifted.")
    offset = int(VV5_TASK9_EXPANDED_HOOK["offset"], 0)
    before = bytes.fromhex(VV5_TASK9_EXPANDED_HOOK["before"])
    after = bytes.fromhex(VV5_TASK9_EXPANDED_HOOK["after"])
    actual = bytes(data[offset : offset + len(before)])
    if actual != before:
        raise PatcherError(
            "VV5 Task9 Expanded post-relocation hook guard failed at 0x415F0: "
            f"expected {before.hex().upper()}, found {actual.hex().upper()}"
        )
    data[offset : offset + len(after)] = after
    return [
        {
            "offset": VV5_TASK9_EXPANDED_HOOK["offset"],
            "before": before.hex().upper(),
            "after": after.hex().upper(),
            "purpose": VV5_TASK9_EXPANDED_HOOK["purpose"],
            "owner": "feature:vv5_enable_origins_exclusive_features",
            "virtual_address": _virtual_address_for_offset(bytes(data), offset),
            "relocation_status": "task9_post_relocation_hook",
        }
    ]


def _validate_expanded_manifest_identity(
    build: Build,
    game: dict[str, Any],
) -> None:
    expected = EXPANDED_MANIFEST_IDENTITIES.get(build.id)
    if expected is None:
        raise PatcherError(f"Expanded-256 manifest has no exact identity for {build.id}.")
    if build.sha256 != expected["source_sha256"] or game.get("source_sha256") != expected["source_sha256"]:
        raise PatcherError(
            f"Expanded-256 manifest source fingerprint is not the exact {build.id} build."
        )
    if game.get("prototype_sha256") != expected["prototype_sha256"]:
        raise PatcherError(
            f"Expanded-256 {build.id} prototype fingerprint drifted."
        )
    patches = game.get("patches")
    if not isinstance(patches, list) or game.get("patch_count") != expected["patch_count"]:
        raise PatcherError(
            f"Expanded-256 {build.id} manifest patch count drifted."
        )
    if len(patches) != expected["patch_count"]:
        raise PatcherError(
            f"Expanded-256 {build.id} manifest is incomplete."
        )
    offsets: set[int] = set()
    for patch in patches:
        if not isinstance(patch, dict):
            raise PatcherError(f"Expanded-256 {build.id} manifest row is malformed.")
        offset_text = patch.get("offset")
        try:
            offset = int(offset_text, 0)
            before = bytes.fromhex(str(patch["before"]))
            after = bytes.fromhex(str(patch["after"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise PatcherError(
                f"Expanded-256 {build.id} manifest row is malformed."
            ) from exc
        if not isinstance(offset_text, str) or offset in offsets:
            raise PatcherError(
                f"Expanded-256 {build.id} manifest contains duplicate or malformed offsets."
            )
        if offset < 0 or not before or len(before) != len(after) or offset + len(before) > build.size:
            raise PatcherError(
                f"Expanded-256 {build.id} manifest row bounds or lengths are invalid."
            )
        offsets.add(offset)
    actual_digest = _relocation_ledger_sha256(patches)
    if actual_digest != expected["patches_sha256"]:
        raise PatcherError(
            f"Expanded-256 {build.id} manifest row identity drifted."
        )


def _expanded_patches(build: Build, variant: dict[str, Any]) -> list[dict[str, str]]:
    """No expanded-256 rows exist any more.

    This used to load data/expanded_256.json, ~900 KB of VV3/VV4/VV5 rows that
    rewrote live code for the expanded-256 population modes.  Those modes crash
    the games and are unreachable: they are not declared patch modes, no game
    offers them as a variant, and every shipping variant sets
    `expanded_records` False -- which already made the body below dead.  The
    data is removed, so the function returns nothing and cannot fail.

    The `expanded_records` check is kept rather than dropped: it is the flag a
    revival would have to set, and it should keep meaning "no rows" until real
    rows exist again.
    """
    if variant.get("expanded_records", False):
        raise PatcherError(
            f"{build.title} requests expanded-256 records, but the "
            f"expanded-256 data has been removed as unreachable and unsafe."
        )
    return []


def _safety_patches(build: Build, patch_mode: str) -> list[dict[str, str]]:
    if (
        patch_mode
        not in {
            "experimental_expanded_256",
            "experimental_expanded_256_progression",
        }
        or build.id in {"vv1", "vv2"}
    ):
        return build.safety_patches
    patches = []
    for source in build.safety_patches:
        patch = dict(source)
        patch["after"] = patch["after"].replace("96000000", "00010000")
        patch["purpose"] = patch["purpose"].replace("150-slot", "256-slot")
        patches.append(patch)
    return patches


def _apply_vv3_expanded_healer_endpoint_repair(
    data: bytearray,
    build: Build,
    patch_mode: str,
) -> list[dict[str, str]]:
    if build.id != "vv3" or patch_mode not in EXPANDED_PATCH_MODES:
        return []
    patch = VV3_EXPANDED_HEALER_ENDPOINT_REPAIR
    offset = int(patch["offset"], 0)
    before = bytes.fromhex(patch["before"])
    after = bytes.fromhex(patch["after"])
    actual = bytes(data[offset : offset + len(before)])
    if actual != before:
        raise PatcherError(
            "VV3 Expanded healer endpoint repair guard failed at 0x5FA46: "
            f"expected {before.hex().upper()}, found {actual.hex().upper()}"
        )
    data[offset : offset + len(after)] = after
    return [{
        "offset": patch["offset"],
        "before": patch["before"],
        "after": patch["after"],
        "purpose": patch["purpose"],
        "owner": "automatic:vv3-expanded-healer-endpoint",
        "virtual_address": _virtual_address_for_offset(bytes(data), offset),
    }]


def _apply_vv3_expanded_capacity_corrections(
    data: bytearray,
    build: Build,
    patch_mode: str,
) -> list[dict[str, str]]:
    if build.id != "vv3" or patch_mode not in EXPANDED_PATCH_MODES:
        return []
    checked: list[tuple[dict[str, str], int, bytes, bytes]] = []
    for patch in VV3_EXPANDED_CAPACITY_CORRECTIONS:
        offset = int(patch["offset"], 0)
        before = bytes.fromhex(patch["before"])
        after = bytes.fromhex(patch["after"])
        actual = bytes(data[offset : offset + len(before)])
        if actual != before:
            raise PatcherError(
                "VV3 Expanded capacity correction guard failed at "
                f"{patch['offset']}: expected {before.hex().upper()}, "
                f"found {actual.hex().upper()}"
            )
        checked.append((patch, offset, before, after))
    records = []
    for patch, offset, before, after in checked:
        data[offset : offset + len(after)] = after
        records.append({
            "offset": patch["offset"],
            "before": patch["before"],
            "after": patch["after"],
            "purpose": patch["purpose"],
            "owner": "automatic:vv3-expanded-capacity-corrections",
            "virtual_address": _virtual_address_for_offset(bytes(data), offset),
        })
    return records


def _apply_vv3_expanded_chief_candidate_assignment_repair(
    data: bytearray,
    build: Build,
    patch_mode: str,
) -> list[dict[str, str]]:
    """Undo the one invalid manager-relative relocation in the VV3 manifest.

    The immutable prototype manifest widens the surrounding stack frame but
    incorrectly relocates the displacement in ``mov [ecx+esi+disp32], al``.
    That instruction is record-relative: ESI is record minus 0x14 and the
    native 0xE9C displacement therefore writes record+0xE88.  The manifest's
    0x1394 displacement instead writes record+0x1380.  Apply this final,
    guarded overlay only after the Expanded manifest has produced the known
    broken preimage.
    """
    if build.id != "vv3" or patch_mode not in EXPANDED_PATCH_MODES:
        return []
    patch = VV3_EXPANDED_CHIEF_CANDIDATE_ASSIGNMENT_REPAIR
    offset = int(patch["offset"], 0)
    before = bytes.fromhex(patch["before"])
    after = bytes.fromhex(patch["after"])
    actual = bytes(data[offset : offset + len(before)])
    if actual != before:
        raise PatcherError(
            "VV3 Expanded Chief-candidate assignment repair guard failed at "
            f"{patch['offset']}: expected {before.hex().upper()}, "
            f"found {actual.hex().upper()}"
        )
    data[offset : offset + len(after)] = after
    return [{
        "offset": patch["offset"],
        "before": patch["before"],
        "after": patch["after"],
        "purpose": patch["purpose"],
        "owner": "automatic:vv3-expanded-chief-candidate-assignment",
        "virtual_address": _virtual_address_for_offset(bytes(data), offset),
    }]


def _apply_vv3_expanded_detail_roster_layout(
    data: bytearray,
    build: Build,
    patch_mode: str,
    selected_fun_ids: set[str],
) -> list[dict[str, str]]:
    """Move the VV3 Details UI tail behind all 256 roster entries.

    The complete native table is checked before the first byte is changed.  An
    Origins composition can replay two constructor stores after the native
    relocation, so those two copied operands join the same transaction only
    when the selected payload is present.
    """
    if build.id != "vv3" or patch_mode not in EXPANDED_PATCH_MODES:
        return []
    if (
        len(VV3_EXPANDED_DETAIL_ROSTER_DISPLACEMENTS) != 150
        or len({row[0] for row in VV3_EXPANDED_DETAIL_ROSTER_DISPLACEMENTS}) != 150
        or any(
            after - before != VV3_EXPANDED_DETAIL_ROSTER_DISPLACEMENT_DELTA
            for _, before, after in VV3_EXPANDED_DETAIL_ROSTER_DISPLACEMENTS
        )
    ):
        raise PatcherError("VV3 Expanded Details roster displacement table drifted.")

    writes: list[tuple[int, bytes, bytes, str]] = []
    class_size = VV3_EXPANDED_DETAIL_ROSTER_CLASS_SIZE
    writes.append((
        int(class_size["offset"], 0),
        bytes.fromhex(class_size["before"]),
        bytes.fromhex(class_size["after"]),
        "expand the VV3 Details-screen class for 256 roster entries",
    ))
    for offset, before_value, after_value in VV3_EXPANDED_DETAIL_ROSTER_DISPLACEMENTS:
        writes.append((
            offset,
            before_value.to_bytes(4, "little"),
            after_value.to_bytes(4, "little"),
            "move a VV3 Details-screen UI-tail field behind the 256-entry roster",
        ))

    selected_origins = VV3_EXPANDED_DETAIL_ORIGINS_FEATURE_IDS.intersection(
        selected_fun_ids
    )
    replay_state = []
    for offset, before_value, after_value in VV3_EXPANDED_DETAIL_ORIGINS_REPLAY_DISPLACEMENTS:
        before = before_value.to_bytes(4, "little")
        after = after_value.to_bytes(4, "little")
        replay_state.append((offset, before, after, bytes(data[offset : offset + 4])))
    replay_is_present = all(actual == before for _, before, _, actual in replay_state)
    replay_is_absent = all(actual == b"\0\0\0\0" for _, _, _, actual in replay_state)
    if selected_origins:
        if not replay_is_present:
            found = ", ".join(
                f"0x{offset:X}={actual.hex().upper()}"
                for offset, _, _, actual in replay_state
            )
            raise PatcherError(
                "VV3 Expanded Origins Details replay guard failed: " + found
            )
        for offset, before, after, _ in replay_state:
            writes.append((
                offset,
                before,
                after,
                "move an Origins-replayed Details constructor field behind the expanded roster",
            ))
    elif not replay_is_absent:
        found = ", ".join(
            f"0x{offset:X}={actual.hex().upper()}"
            for offset, _, _, actual in replay_state
        )
        raise PatcherError(
            "VV3 Expanded Details found an unowned Origins replay payload: " + found
        )

    # The Details roster loop itself is already widened by the immutable base
    # Expanded manifest.  This final overlay only repairs the surrounding class
    # layout and must never change that loop bound.
    if bytes(data[0x6E2C2:0x6E2C6]) != bytes.fromhex("00010000"):
        raise PatcherError("VV3 Expanded Details roster bound is not 256.")

    for offset, before, _, _ in writes:
        actual = bytes(data[offset : offset + len(before)])
        if actual != before:
            raise PatcherError(
                "VV3 Expanded Details roster layout guard failed at "
                f"0x{offset:X}: expected {before.hex().upper()}, "
                f"found {actual.hex().upper()}"
            )

    owner = "automatic:vv3-expanded-detail-roster-layout"
    records: list[dict[str, str]] = []
    for offset, before, after, purpose in writes:
        data[offset : offset + len(after)] = after
        records.append({
            "offset": f"0x{offset:X}",
            "before": before.hex().upper(),
            "after": after.hex().upper(),
            "purpose": purpose,
            "owner": owner,
            "virtual_address": _virtual_address_for_offset(bytes(data), offset),
        })
    return records


def get_fun_patch(patch_id: str) -> FunPatch:
    for patch in load_fun_patches():
        if patch.id == patch_id:
            return patch
    raise PatcherError(f"Unknown fun patch: {patch_id}")


def _selected_fun_patches(
    build: Build, patch_ids: tuple[str, ...] | list[str]
) -> list[FunPatch]:
    ordered_ids = resolve_fun_patch_ids(patch_ids, game_id=build.id)
    by_id = {
        patch.id: patch
        for patch in load_fun_patches()
    }
    return [by_id[patch_id] for patch_id in ordered_ids]


def _validate_expanded_time_warp_selection(
    build: Build,
    feature: FunPatch,
    selected_ids: set[str],
    patch_mode: str,
) -> None:
    """Keep both reviewed Time Warp records out of every stock composition."""

    expected_id = EXPANDED_TIME_WARP_IDS.get(build.id)
    if expected_id is None or feature.id != expected_id:
        raise PatcherError("Expanded Time Warp feature/game identity mismatch.")
    if patch_mode not in EXPANDED_PATCH_MODES:
        raise PatcherError(
            f"{build.title} Time Warp is available only in experimental Expanded-256; "
            "stock modes are byte-frozen."
        )
    if feature.raw.get("supported_modes") != [
        "experimental_expanded_256",
        "experimental_expanded_256_progression",
    ]:
        raise PatcherError("Expanded Time Warp supported-mode metadata drifted.")
    if build.id == "vv3":
        conflicts = set(feature.raw.get("conflicts", ()))
        selected_conflicts = conflicts & selected_ids
        if selected_conflicts:
            raise PatcherError(
                "VV3 standalone Expanded Time Warp conflicts with the Origins/Running "
                "core: " + ", ".join(sorted(selected_conflicts))
            )
    elif build.id == "vv4":
        conflicts = set(feature.raw.get("conflicts", ()))
        selected_conflicts = conflicts & selected_ids
        if selected_conflicts:
            raise PatcherError(
                "VV4 standalone Expanded Time Warp conflicts with full Origins/Full "
                "Mastery: " + ", ".join(sorted(selected_conflicts))
            )
    elif (
        feature.raw.get("dependencies") != ["vv5_enable_origins_exclusive_features"]
        or "vv5_enable_origins_exclusive_features" not in selected_ids
    ):
        raise PatcherError(
            "VV5 Expanded Time Warp requires the exact Task9 native-actions page."
        )


def _selected_playtest_disabled_fun_patches(
    build: Build,
    feature_ids: tuple[str, ...] | list[str],
    patch_mode: str,
) -> list[FunPatch]:
    """Resolve an explicitly requested Origins feature for a separate stress test.

    This path is deliberately separate from ordinary catalog composition.  It
    is limited to the exact VV2 Origins record or the one game-matched
    Expanded Time Warp record requested for the current stress test. The
    authenticated catalog record remains unchanged; only returned copies
    receive playtest metadata.
    """
    requested = tuple(feature_ids)
    if not requested:
        return []
    time_warp_ids = frozenset(EXPANDED_TIME_WARP_IDS.values())
    if len(requested) == 1 and requested[0] in time_warp_ids:
        expected = EXPANDED_TIME_WARP_IDS.get(build.id)
        if requested[0] != expected:
            raise PatcherError(
                "Expanded Time Warp playtest feature must match the identified source game."
            )
        if patch_mode not in EXPANDED_PATCH_MODES:
            raise PatcherError(
                "Expanded Time Warp playtests require an experimental Expanded-256 mode."
            )
        authenticated = next(
            (
                record
                for record in _certified_expanded_time_warp_records()
                if record.get("id") == expected
            ),
            None,
        )
        if authenticated is None:
            raise PatcherError(
                f"Authenticated {build.id.upper()} Expanded Time Warp record is unavailable."
            )
        enriched = dict(authenticated)
        enriched["playtest_only"] = True
        enriched["playtest_status"] = (
            "runtime/player stress test; not catalog/publication evidence"
        )
        return [FunPatch(enriched)]
    if build.id != "vv2" or requested != (VV2_PLAYTEST_DISABLED_FEATURE_ID,):
        raise PatcherError(
            "Only the VV2 Origins feature or one game-matched Expanded "
            "Time Warp feature may be selected for a playtest."
        )
    try:
        raw = json.loads(VV2_PLAYTEST_DISABLED_FEATURE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PatcherError("VV2 Origins playtest feature manifest is unavailable.") from exc
    if (
        raw.get("id") != VV2_PLAYTEST_DISABLED_FEATURE_ID
        or raw.get("game_id") != "vv2"
        or raw.get("enabled") is not True
        or raw.get("catalog_hidden") is not False
        or raw.get("catalog_enabled") is not True
    ):
        raise PatcherError(
            "VV2 Origins playtest feature must remain enabled and catalog-visible."
        )
    patches = raw.get("patches")
    if not isinstance(patches, list) or not patches:
        raise PatcherError("VV2 Origins playtest feature has no patch rows.")
    for patch in patches:
        if not isinstance(patch, dict) or not patch.get("purpose"):
            raise PatcherError("VV2 Origins playtest feature has malformed patch metadata.")
        before = _patch_bytes(patch, "before")
        after = _patch_bytes(patch, "after")
        if len(before) != len(after):
            raise PatcherError("VV2 Origins playtest feature has mismatched patch lengths.")
    enriched = dict(raw)
    enriched["playtest_only"] = True
    enriched["playtest_status"] = "runtime/player stress test; not catalog/publication evidence"
    return [FunPatch(enriched)]


def _modded_suffix(patch_mode: str, fun_patches: list[FunPatch]) -> str:
    """"Modded", or "Modded 256" for a 256-slot build.

    The games derive their save folder from the executable's name, so a
    256-slot build named "... - Modded 256" keeps its saves apart from every
    150-slot build's: a 256-format save cannot be read by a 150-slot game."""
    expanded = patch_mode in EXPANDED_PATCH_MODES or any(
        patch.id in POPULATION_256_FEATURE_IDS for patch in fun_patches
    )
    suffix = "Modded 256" if expanded else "Modded"
    if any(patch.raw.get("playtest_only") is True for patch in fun_patches):
        suffix += " Playtest"
    return suffix


def _output_name(build: Build, patch_mode: str, fun_patches: list[FunPatch]) -> str:
    get_patch_variant(build, patch_mode)
    return f"{build.title} - {_modded_suffix(patch_mode, fun_patches)}.exe"


def output_folder_for(
    source: Path,
    build: Build,
    patch_mode: str,
    fun_patches: list[FunPatch],
    output_root: Path | None = None,
) -> Path:
    parent = (
        Path(output_root).expanduser().resolve()
        if output_root is not None
        else source.resolve().parent.parent
    )
    return parent / f"{build.title} - {_modded_suffix(patch_mode, fun_patches)}"


def _ldw_save_roots(save_root: Path | None = None) -> list[Path]:
    if save_root is not None:
        # An explicit root is authoritative.  Falling through to a user's
        # real Documents/OneDrive roots would make diagnostics and copy tests
        # inspect an unrelated save set.
        return [Path(save_root).expanduser().resolve()]
    candidates: list[Path] = []
    override = os.environ.get("VVFP_LDW_SAVE_ROOT")
    if override:
        candidates.append(Path(override).expanduser())
    for variable in ("OneDrive", "OneDriveConsumer"):
        value = os.environ.get(variable)
        if value:
            candidates.append(Path(value) / "Documents" / "LDW")
    candidates.extend(
        (
            Path.home() / "OneDrive" / "Documents" / "LDW",
            Path.home() / "Documents" / "LDW",
        )
    )
    unique: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = os.path.normcase(str(candidate.resolve()))
        if key not in seen:
            seen.add(key)
            unique.append(candidate.resolve())
    return unique


def vanilla_save_folder_for(
    build: Build, save_root: Path | None = None
) -> Path | None:
    slot_zero = f"{build.title}0.ldw"
    for root in _ldw_save_roots(save_root):
        folder = root / build.title
        if (folder / slot_zero).is_file():
            return folder
    return None


def _save_folder_has_slot_zero(folder: Path, build: Build) -> bool:
    return (folder / f"{build.title}0.ldw").is_file()


def _existing_modded_save_folder_for(
    build: Build, save_root: Path | None = None
) -> Path | None:
    """Find an already-created expanded save folder when stock saves are absent."""
    for root in _ldw_save_roots(save_root):
        folder = root / f"{build.title} - Modded 256"
        if _save_folder_has_slot_zero(folder, build):
            return folder
    return None


def modded_save_folder_for(
    build: Build, patch_mode: str, save_root: Path | None = None
) -> Path | None:
    if patch_mode not in EXPANDED_PATCH_MODES:
        return None
    source = vanilla_save_folder_for(build, save_root)
    if source is not None:
        return source.parent / f"{build.title} - Modded 256"
    return _existing_modded_save_folder_for(build, save_root)


def expanded_save_status(
    build: Build, patch_mode: str, save_root: Path | None = None
) -> dict[str, Any]:
    """Describe which save source is available for an expanded build.

    A slot-zero file is the minimum loader requirement.  This is deliberately
    read-only: it never creates, moves, or rewrites a save folder.
    """
    if patch_mode not in EXPANDED_PATCH_MODES:
        return {"status": "not_requested"}
    vanilla = vanilla_save_folder_for(build, save_root)
    if vanilla is not None:
        return {
            "status": "vanilla_ready",
            "folder": str(vanilla),
            "slot_zero": f"{build.title}0.ldw",
        }
    modded = _existing_modded_save_folder_for(build, save_root)
    if modded is not None:
        return {
            "status": "modded_ready",
            "folder": str(modded),
            "slot_zero": f"{build.title}0.ldw",
        }
    roots = _ldw_save_roots(save_root)
    expected = (
        str(roots[0] / f"{build.title} - Modded 256")
        if roots
        else None
    )
    return {
        "status": "no_valid_save",
        "expected_modded_folder": expected,
        "slot_zero": f"{build.title}0.ldw",
    }


def suggested_modded_save_folder(
    build: Build, patch_mode: str, save_root: Path | None = None
) -> Path | None:
    """Return the save-folder path the expanded executable will use.

    Unlike ``modded_save_folder_for``, this also returns a useful path when no
    vanilla slot-zero file exists yet, so the GUI can tell the player where to
    copy saves after the first launch.
    """
    if patch_mode not in EXPANDED_PATCH_MODES:
        return None
    existing = modded_save_folder_for(build, patch_mode, save_root)
    if existing is not None:
        return existing
    roots = _ldw_save_roots(save_root)
    if not roots:
        return None
    return roots[0] / f"{build.title} - Modded 256"


def copy_vanilla_saves(
    build: Build,
    patch_mode: str,
    *,
    replace_existing: bool = False,
    save_root: Path | None = None,
) -> dict[str, Any]:
    if patch_mode not in EXPANDED_PATCH_MODES:
        return {"status": "not_requested", "copied_files": 0}
    source = vanilla_save_folder_for(build, save_root)
    if source is None:
        return {"status": "vanilla_save_folder_not_found", "copied_files": 0}
    destination = source.parent / f"{build.title} - Modded 256"
    source_files = sorted(
        path
        for path in source.glob(f"{build.title}*.ldw")
        if path.is_file()
    )
    slot_zero_name = f"{build.title}0.ldw"
    if not any(path.name == slot_zero_name for path in source_files):
        raise PatcherError(
            f"Required vanilla slot-zero file is missing: {source / slot_zero_name}"
        )
    # A copy an earlier run was cut off in is finished or undone first.
    recovery_warnings = _recover_interrupted_save_copies(destination)
    existing = (
        sorted(
            path
            for path in destination.glob(f"{build.title}*.ldw")
            if path.is_file()
        )
        if destination.is_dir()
        else []
    )
    if existing and not replace_existing:
        preserved: dict[str, Any] = {
            "status": "existing_modded_saves_preserved",
            "source_folder": str(source),
            "destination_folder": str(destination),
            "copied_files": 0,
            "slot_zero": slot_zero_name,
        }
        if recovery_warnings:
            preserved["warnings"] = recovery_warnings
        return preserved
    copied, swap_warnings = _copy_save_set_all_or_none(source_files, destination, existing)
    result: dict[str, Any] = {
        "status": "vanilla_saves_copied",
        "source_folder": str(source),
        "destination_folder": str(destination),
        "copied_files": len(copied),
        "slot_zero": slot_zero_name,
        "files": copied,
    }
    warnings = recovery_warnings + swap_warnings
    if warnings:
        result["warnings"] = warnings
    return result


# A save another program has open (the game, an editor, a sync client) can
# refuse to be read or renamed for a moment: retry briefly, then fail cleanly.
SAVE_COPY_LOCK_RETRIES = 5
SAVE_COPY_LOCK_DELAY_SECONDS = 0.2
# The swap's record, kept in its backup folder until the backup is gone, so a
# copy cut off part-way (a crash, a power cut) is put right on the next run.
SAVE_COPY_JOURNAL = "save-copy-journal.json"


def _save_copy_retry(action: Any, description: str) -> Any:
    for attempt in range(SAVE_COPY_LOCK_RETRIES):
        try:
            return action()
        except PermissionError as exc:
            if attempt + 1 >= SAVE_COPY_LOCK_RETRIES:
                raise PatcherError(
                    f"{description} is locked by another program; close the game "
                    f"or any program using it and try again ({exc})"
                ) from exc
            time.sleep(SAVE_COPY_LOCK_DELAY_SECONDS)
    raise AssertionError("unreachable")


def _save_copy_names(destination: Path, token: str) -> tuple[Path, Path]:
    parent = destination.parent
    return (
        parent / f".{destination.name}.copy-stage-{token}",
        parent / f".{destination.name}.copy-backup-{token}",
    )


def _write_save_copy_journal(backup: Path, payload: dict[str, Any]) -> None:
    temporary = backup / f"{SAVE_COPY_JOURNAL}.tmp"
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, backup / SAVE_COPY_JOURNAL)


def _remove_tree_best_effort(root: Path) -> bool:
    """Remove a folder of copies the save copy owns; False if it stays."""
    for attempt in range(SAVE_COPY_LOCK_RETRIES):
        try:
            _cleanup_owned_tree(root)
            return True
        except (OSError, PatcherError):
            if attempt + 1 < SAVE_COPY_LOCK_RETRIES:
                time.sleep(SAVE_COPY_LOCK_DELAY_SECONDS)
    return not os.path.lexists(root)


def _copy_save_set_all_or_none(
    source_files: list[Path], destination: Path, existing: list[Path]
) -> tuple[list[dict[str, Any]], list[str]]:
    """Replace the destination's save set with ``source_files``, all-or-none.

    Every source is first copied into a staging folder beside the destination
    (same volume) and verified by size and SHA-256 against the source.  Then a
    journal naming every original and every new save (by size and SHA-256) is
    written into a sibling backup folder, the current saves are moved into
    that backup and the staged copies moved into place.  The commit point is
    the journal marked committed after every placed save verifies.  Before it,
    any failure is undone by comparing the files actually on disk with the
    journal, so the destination is byte-identical to before; after it, removing
    the staging and backup is best-effort and never fails the copy.  Only the
    ``existing`` save files are ever moved: the patcher's logs, .dat sidecars
    and Backups folder in the save folder are never touched.
    """
    token = uuid.uuid4().hex
    stage, backup = _save_copy_names(destination, token)
    if os.path.lexists(stage) or os.path.lexists(backup):
        raise PatcherError("Save copy staging collision; nothing was changed.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage.mkdir()
    copied: list[dict[str, Any]] = []
    try:
        for source_path in source_files:
            staged = stage / source_path.name
            description = f"Save {source_path}"
            source_hash = _save_copy_retry(lambda: sha256(source_path), description)
            _save_copy_retry(lambda: shutil.copy2(source_path, staged), description)
            size = source_path.stat().st_size
            if staged.stat().st_size != size or sha256(staged) != source_hash:
                raise PatcherError(f"Save copy verification failed: {staged}")
            copied.append({"name": source_path.name, "size": size, "sha256": source_hash})
        originals = {
            path.name: [
                path.stat().st_size,
                _save_copy_retry(lambda: sha256(path), f"Save {path}"),
            ]
            for path in existing
        }
    except BaseException:
        _remove_tree_best_effort(stage)
        raise
    new = {item["name"]: [item["size"], item["sha256"]] for item in copied}
    journal = {
        "version": 1,
        "destination": destination.name,
        "originals": originals,
        "new": new,
        "committed": False,
    }

    created_destination = not destination.exists()
    try:
        backup.mkdir()
        _write_save_copy_journal(backup, journal)
        destination.mkdir(parents=True, exist_ok=True)
        for path in existing:
            _save_copy_retry(
                lambda: os.replace(path, backup / path.name), f"Save {path}"
            )
        for name in new:
            target = destination / name
            _save_copy_retry(lambda: os.replace(stage / name, target), f"Save {target}")
        for name, (size, digest) in new.items():
            target = destination / name
            if target.stat().st_size != size or sha256(target) != digest:
                raise PatcherError(f"Save copy verification failed: {target}")
        _write_save_copy_journal(backup, {**journal, "committed": True})
    except BaseException:
        # Undo from what is really on disk, not from what this run believes
        # it moved: a move can finish just before an interrupt lands.
        _roll_back_save_swap(destination, stage, backup, originals, new)
        if created_destination and destination.is_dir() and not any(destination.iterdir()):
            destination.rmdir()
        raise
    try:
        return copied, _finish_committed_save_copy(stage, backup, originals)
    except Exception as exc:          # never fail a copy that has committed
        return copied, [
            f"The new saves are in place, but cleaning up after the copy failed "
            f"({exc}); the replaced saves may still be in {backup}, and the next "
            "run removes them."
        ]


def _roll_back_save_swap(
    destination: Path,
    stage: Path,
    backup: Path,
    originals: dict[str, list],
    new: dict[str, list],
) -> None:
    """Put every original back; raise, keeping the backup, if one cannot be."""
    problems = _reconcile_save_swap(destination, stage, backup, originals, new)
    if problems:
        raise PatcherError(
            "The save copy failed and could not be fully undone; the original "
            f"saves are kept in {backup}: " + "; ".join(problems)
        )
    _remove_tree_best_effort(stage)
    _remove_tree_best_effort(backup)    # holds only the journal by now


def _reconcile_save_swap(
    destination: Path,
    stage: Path,
    backup: Path,
    originals: dict[str, list],
    new: dict[str, list],
) -> list[str]:
    """Return the destination to its originals from the files on disk.

    A file at a new save's name is taken away only when its name's original
    (if any) is safely in the backup and it is the staged copy: it left the
    staging folder (a rename is atomic, so it is the file now at that name)
    or it is byte-for-byte the staged copy.  An original is moved back only
    into a free name and is then verified.  Nothing that cannot be
    identified is ever removed.
    """
    problems: list[str] = []
    for name, (size, digest) in new.items():
        target = destination / name
        try:
            if not target.is_file():
                continue
            if name in originals and not (backup / name).is_file():
                continue                        # still the original
            moved_from_stage = stage.is_dir() and not os.path.lexists(stage / name)
            if not moved_from_stage and (
                target.stat().st_size != size
                or _save_copy_retry(lambda: sha256(target), f"Save {target}") != digest
            ):
                continue                        # not ours; checked below
            _save_copy_retry(target.unlink, f"Save {target}")
        except Exception as exc:
            problems.append(f"{target}: {exc}")
    for name, (size, digest) in originals.items():
        held = backup / name
        target = destination / name
        try:
            if held.is_file():
                if os.path.lexists(target):
                    problems.append(f"{target} is in the way of its original")
                    continue
                _save_copy_retry(lambda: os.replace(held, target), f"Save {target}")
            if not target.is_file():
                problems.append(f"{target} is missing")
                continue
            if target.stat().st_size != size or _save_copy_retry(
                lambda: sha256(target), f"Save {target}"
            ) != digest:
                problems.append(f"{target} does not match the original")
        except Exception as exc:
            problems.append(f"{target}: {exc}")
    return problems


def _finish_committed_save_copy(
    stage: Path, backup: Path, originals: dict[str, list]
) -> list[str]:
    """Best-effort removal of a committed copy's staging and backup.

    Runs only after every new save is in place and verified.  An original in
    the backup is removed only when it is still byte-for-byte the original the
    journal recorded; anything that cannot be removed stays where it is, the
    journal stays with it (so the next run finishes the job), and a warning
    naming the folder is returned instead of an error.
    """
    warnings: list[str] = []
    if os.path.lexists(stage) and not _remove_tree_best_effort(stage):
        warnings.append(
            f"The new saves are in place, but the staging folder {stage} could "
            "not be removed; it holds only copies and can be deleted."
        )
    if not os.path.lexists(backup):
        return warnings
    kept: list[str] = []
    for name, (size, digest) in originals.items():
        held = backup / name
        try:
            if not held.is_file():
                continue
            if held.stat().st_size != size or sha256(held) != digest:
                kept.append(name)
                continue
            _save_copy_retry(held.unlink, f"Save {held}")
        except Exception:
            kept.append(name)
    others = [
        entry.name
        for entry in backup.iterdir()
        if entry.name not in (SAVE_COPY_JOURNAL, f"{SAVE_COPY_JOURNAL}.tmp")
        and entry.name not in kept
    ]
    if not kept and not others:
        try:
            for leftover in (SAVE_COPY_JOURNAL, f"{SAVE_COPY_JOURNAL}.tmp"):
                if (backup / leftover).exists():
                    _save_copy_retry((backup / leftover).unlink, f"File {backup / leftover}")
            _save_copy_retry(backup.rmdir, f"Folder {backup}")
            return warnings
        except Exception:
            pass
    warnings.append(
        f"The new saves are in place, but the replaced saves were kept in {backup} "
        "because they could not all be removed (another program may have one "
        "open). They are the old saves; the next run removes the folder, or it "
        "can be deleted once nothing is using it."
    )
    return warnings


def _recover_interrupted_save_copies(destination: Path) -> list[str]:
    """Finish or undo a save copy an earlier run was cut off in.

    An uncommitted swap is undone from its journal (the originals go back);
    a committed one just has its leftovers removed.  If an undo cannot be
    completed nothing is changed and the error names the backup folder.
    """
    parent = destination.parent
    if not parent.is_dir():
        return []
    stage_prefix = f".{destination.name}.copy-stage-"
    backup_prefix = f".{destination.name}.copy-backup-"
    warnings: list[str] = []
    for backup in sorted(parent.iterdir()):
        # Never a link (vv_recycle.is_link): is_dir follows a junction, and the swap would be finished or
        # undone through it -- saves moved into or out of a folder the patcher never made.
        if (not backup.name.startswith(backup_prefix) or not backup.is_dir()
                or vv_long_paths.is_link(backup)):
            continue
        token = backup.name[len(backup_prefix):]
        stage, _ = _save_copy_names(destination, token)
        try:
            journal = json.loads((backup / SAVE_COPY_JOURNAL).read_text(encoding="utf-8"))
            originals = dict(journal["originals"])
            new = dict(journal["new"])
            committed = bool(journal["committed"])
        except (OSError, ValueError, KeyError, TypeError):
            if any(entry.name.lower().endswith(".ldw") for entry in backup.iterdir()):
                raise PatcherError(
                    f"An earlier save copy left saves in {backup} without a readable "
                    "record, so nothing was changed. Check those saves before "
                    "copying again."
                )
            # Cut off before any save moved: the folder holds no save.
            _remove_tree_best_effort(stage)
            _remove_tree_best_effort(backup)
            continue
        if committed:
            warnings += _finish_committed_save_copy(stage, backup, originals)
            continue
        problems = _reconcile_save_swap(destination, stage, backup, originals, new)
        if problems:
            raise PatcherError(
                "An earlier save copy was cut off and could not be undone, so "
                f"nothing was changed; its original saves are kept in {backup}: "
                + "; ".join(problems)
            )
        _remove_tree_best_effort(stage)
        _remove_tree_best_effort(backup)
    for stage in sorted(parent.iterdir()):
        # A staging folder without a backup was cut off while copying: it
        # holds only copies of the vanilla saves.
        if stage.name.startswith(stage_prefix) and stage.is_dir() and not vv_long_paths.is_link(stage):
            token = stage.name[len(stage_prefix):]
            if not os.path.lexists(_save_copy_names(destination, token)[1]):
                _remove_tree_best_effort(stage)
    return warnings


def get_patch_mode(patch_mode: str) -> PatchMode:
    for mode in load_patch_modes():
        if mode.id == patch_mode:
            return mode
    raise PatcherError(f"Unknown patch mode: {patch_mode}")


def get_patch_variant(build: Build, patch_mode: str) -> dict[str, Any]:
    get_patch_mode(patch_mode)
    try:
        return build.variants[patch_mode]
    except KeyError as exc:
        raise PatcherError(f"{build.title} does not define patch mode {patch_mode}") from exc


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    # long_path: a file of a deep output folder is hashed at any length.
    with patcher_files.long_path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def identify(path: Path) -> Build:
    path = path.resolve()
    if not path.is_file():
        raise PatcherError(f"Game executable not found: {path}")
    size = path.stat().st_size
    candidates = [build for build in load_builds() if build.size == size]
    if not candidates:
        raise PatcherError(f"Unsupported executable size: {size:,} bytes")
    digest = sha256(path)
    for build in candidates:
        if digest == build.sha256:
            return build
    raise PatcherError(
        "This executable is not one of the five exact supported stock builds. "
        + f"SHA-256: {digest}"
    )


def _resolve_expected_source(selected: Path, expected: Build) -> Path:
    selected = Path(selected).resolve()
    if selected.is_dir():
        source = selected / expected.input_name
        if not source.is_file():
            raise PatcherError(
                f"{expected.title} folder does not contain {expected.input_name}: {selected}"
            )
        return source.resolve()
    return selected


def validate_all_sources(sources: dict[str, Path]) -> list[tuple[Build, Path]]:
    builds = load_builds()
    missing = [
        build.title
        for build in builds
        if build.id not in sources or not str(sources[build.id]).strip()
    ]
    if missing:
        raise PatcherError(
            "Choose all five original game folders. Missing: " + ", ".join(missing)
        )
    resolved: list[tuple[Build, Path]] = []
    used_paths: set[Path] = set()
    for expected in builds:
        source = _resolve_expected_source(Path(sources[expected.id]), expected)
        actual = identify(source)
        if actual.id != expected.id:
            raise PatcherError(
                f"Wrong game selected for {expected.title}: identified {actual.title}"
            )
        if source in used_paths:
            raise PatcherError(f"The same executable was selected more than once: {source}")
        used_paths.add(source)
        resolved.append((expected, source))
    return resolved


def _pe_checksum_layout(data: bytearray) -> tuple[int, int]:
    if data[:2] != b"MZ":
        raise PatcherError("Input is not a Windows PE executable (missing MZ header).")
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_offset : pe_offset + 4] != b"PE\0\0":
        raise PatcherError("Input is not a Windows PE executable (missing PE header).")
    optional_offset = pe_offset + 24
    magic = struct.unpack_from("<H", data, optional_offset)[0]
    if magic not in (0x10B, 0x20B):
        raise PatcherError(f"Unsupported PE optional-header magic: 0x{magic:04X}")
    return optional_offset + 64, len(data)


def pe_checksum(data: bytearray) -> int:
    checksum_offset, length = _pe_checksum_layout(data)
    struct.pack_into("<I", data, checksum_offset, 0)
    total = 0
    padded = data + (b"\0" if len(data) % 2 else b"")
    for offset in range(0, len(padded), 2):
        total += padded[offset] | (padded[offset + 1] << 8)
        total = (total & 0xFFFF) + (total >> 16)
    total = (total & 0xFFFF) + (total >> 16)
    return ((total & 0xFFFF) + length) & 0xFFFFFFFF


# Every patched game may use 4 GB (the owner, 2026-12-30: "make all patchers use the 4gb memory limit please").  With 4x
# HD Graphics and Skin Tones, New Believers ran out of the 2 GB that Windows gives a 32-bit program by default, and
# closed itself while it started.  Not the renders with an internal patch list or a disabled playtest feature: those
# are checked byte for byte against pinned builds.
IMAGE_FILE_LARGE_ADDRESS_AWARE = 0x0020


def _allow_4gb_memory(data: bytearray) -> dict[str, str]:
    """Mark the game as able to use 4 GB of memory (the PE header's large-address-aware flag; 64-bit Windows then gives
    it 4 GB instead of 2 GB).  The caller recomputes the checksum."""
    _pe_checksum_layout(data)                       # a PE executable, or it raises
    offset = struct.unpack_from("<I", data, 0x3C)[0] + 22
    before = bytes(data[offset : offset + 2])
    struct.pack_into("<H", data, offset, struct.unpack("<H", before)[0] | IMAGE_FILE_LARGE_ADDRESS_AWARE)
    return {
        "offset": f"0x{offset:X}",
        "before": before.hex().upper(),
        "after": bytes(data[offset : offset + 2]).hex().upper(),
        "purpose": "let the game use 4 GB of memory instead of 2 GB, so HD Graphics does not run out of it",
        "owner": "automatic:4gb_memory",
    }


def _virtual_address_for_offset(data: bytes, file_offset: int) -> str | None:
    """Map a raw file offset to a PE VA when the offset is in a section."""
    try:
        pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_offset : pe_offset + 4] != b"PE\0\0":
            return None
        coff = pe_offset + 4
        section_count = struct.unpack_from("<H", data, coff + 2)[0]
        optional_size = struct.unpack_from("<H", data, coff + 16)[0]
        optional = coff + 20
        magic = struct.unpack_from("<H", data, optional)[0]
        image_base = (
            struct.unpack_from("<I", data, optional + 28)[0]
            if magic == 0x10B
            else struct.unpack_from("<Q", data, optional + 24)[0]
        )
        section_base = optional + optional_size
        for index in range(section_count):
            section = section_base + index * 40
            virtual_address, raw_size, raw_pointer = struct.unpack_from(
                "<III", data, section + 12
            )
            if raw_pointer <= file_offset < raw_pointer + raw_size:
                return f"0x{image_base + virtual_address + file_offset - raw_pointer:X}"
    except (IndexError, struct.error, ValueError):
        return None
    return None


def _vv4_full_heal_overlay_allowed(
    *,
    feature: FunPatch,
    current_owner: str,
    prior_owner: str,
    prior_start: int,
    prior_end: int,
    patch_mode: str,
    offset: int,
    before: bytes,
    composed_sha256: str,
) -> bool:
    """Allow only the certified Full Mastery -> Full Heal hook overlay.

    Every value involved is passed explicitly from the current overlap pair;
    no loop-carried owner or stale preimage is consulted.  The complete
    pre-Running composition hash is checked against the in-memory bytes at the
    moment the overlay is requested, so unrelated later patches do not affect
    this decision while an earlier mutation cannot be hidden.
    """
    if current_owner != f"feature:{VV4_FULL_HEAL_CANDIDATE_ID}":
        return False
    if prior_owner not in {
        "feature:vv4_enable_origins_exclusive_features",
        "feature:vv4_full_mastery_all_stage_a_candidate",
    }:
        return False
    if patch_mode not in {"collection_progression", "immediate_fixed"}:
        return False
    if offset != 0x8960F or not (prior_start <= offset < prior_end):
        return False
    if before != bytes.fromhex("E941FEFFFF"):
        return False
    dependencies = feature.raw.get("dependencies")
    if dependencies != list(VV4_FULL_HEAL_PARENT_DEPENDENCIES):
        return False
    source = feature.raw.get("source", {})
    if source.get("parent_collection_sha256") != VV4_FULL_HEAL_PARENT_COLLECTION_SHA256:
        return False
    if source.get("parent_immediate_sha256") != VV4_FULL_HEAL_PARENT_IMMEDIATE_SHA256:
        return False
    expected = {
        "collection_progression": VV4_FULL_HEAL_PARENT_COLLECTION_SHA256,
        "immediate_fixed": VV4_FULL_HEAL_PARENT_IMMEDIATE_SHA256,
    }[patch_mode]
    return composed_sha256.upper() == expected


def _population_256_spec(
    build: Build, fun_patches: list[FunPatch]
) -> dict[str, Any] | None:
    """The 256 Villagers (Experimental) body when that patch is selected."""
    for feature in fun_patches:
        if feature.id in POPULATION_256_FEATURE_IDS:
            if feature.raw.get("game_id") != build.id:
                raise PatcherError(f"{feature.name} does not belong to {build.title}.")
            spec = feature.raw.get("population_256")
            if not isinstance(spec, dict):
                raise PatcherError(f"{feature.name} has no population_256 body.")
            return spec
    return None


def _fun_row_yields(
    feature: FunPatch,
    patch: dict[str, Any],
    population_256: dict[str, Any] | None,
    fun_patches: list[FunPatch],
) -> bool:
    """True when this row of `feature` stands aside for 256 Villagers.

    A row may declare `yield_to: {"feature": "<vvN>_population_256"}`: the
    256 build replaces the very routine the row fixes with its own code (for
    Fix Vanilla Bugs, the villager-table save writer and reader, whose
    exactly-150 defect cannot occur once the end flag lives in the 256
    build's own 257-entry table).  The row is then left out and the 256 rows
    go onto the stock bytes it would have replaced.  The yield is honoured
    only when that 256 patch is selected AND one of its own rows lies inside
    the row's range, so a yield can never silently drop a fix that the 256
    build does not replace."""
    yield_to = patch.get("yield_to")
    if yield_to is None:
        return False
    if not isinstance(yield_to, dict) or set(yield_to) != {"feature"}:
        raise PatcherError(f"{feature.name} declares a malformed yield_to row.")
    target = yield_to["feature"]
    if target not in POPULATION_256_FEATURE_IDS:
        raise PatcherError(f"{feature.name} yields to an unknown patch {target}.")
    if population_256 is None or target not in {item.id for item in fun_patches}:
        return False
    start = int(patch["offset"], 0)
    end = start + len(_patch_bytes(patch, "before"))
    if not any(
        start <= int(row["offset"], 0) < end for row in population_256["rows"]
    ):
        raise PatcherError(
            f"{feature.name} row at {patch['offset']} yields to {target}, "
            "which does not replace that code."
        )
    return True


def _population_256_mode_rows(
    spec: dict[str, Any], patch_mode: str
) -> list[dict[str, Any]]:
    rows = spec.get("mode_rows", {}).get(patch_mode)
    if not isinstance(rows, list):
        raise PatcherError(f"256 Villagers defines no rows for patch mode {patch_mode}.")
    return rows


def _pe_u16(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def _pe_u32(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _apply_population_256(
    data: bytearray,
    build: Build,
    patch_mode: str,
    spec: dict[str, Any],
    fun_patches: list[FunPatch],
    applied: list[dict[str, str]],
    applied_ranges: list[tuple[int, int, str]],
) -> list[dict[str, Any]]:
    """Apply 256 Villagers after every other patch.

    1. its own guarded rows over stock code -- never over another owner's
       bytes;
    2. the manager and record-table references inside other selected
       patches' own code (`compositions`), each pattern matched exactly as
       often as declared, and only inside bytes that patch wrote;
    3. the filler section up to the fixed section address and the .vv256
       section itself: one page of code, then zero-fill for the relocated
       manager, the Details list, the compact save table and the save
       scratch buffer.
    """
    owner = f"feature:{build.id}_population_256"
    if owner.removeprefix("feature:") not in POPULATION_256_FEATURE_IDS:
        raise PatcherError(f"256 Villagers is not defined for {build.title}.")
    records: list[dict[str, Any]] = []
    original = bytes(data)

    def write(offset: int, before: bytes, after: bytes, purpose: str, *, va: str | None) -> None:
        _validate_patch_bounds(data, offset, len(before), label=f"256 Villagers at 0x{offset:X}")
        actual = bytes(data[offset : offset + len(before)])
        if actual != before:
            raise PatcherError(
                f"Byte guard failed at 0x{offset:X}: expected {before.hex().upper()}, "
                f"found {actual.hex().upper()}"
            )
        data[offset : offset + len(after)] = after
        applied_ranges.append((offset, offset + len(after), owner))
        records.append(
            {
                "offset": f"0x{offset:X}",
                "before": before.hex().upper(),
                "after": after.hex().upper(),
                "purpose": purpose,
                "owner": owner,
                "virtual_address": va,
            }
        )

    # 1. stock code
    for patch in spec["rows"]:
        offset = int(patch["offset"], 0)
        before = _patch_bytes(patch, "before")
        after = _patch_bytes(patch, "after")
        if len(before) != len(after):
            raise PatcherError(f"256 Villagers row at {patch['offset']} changes length.")
        end = offset + len(before)
        # A row may stand aside for one named patch that replaced exactly
        # these stock bytes with its own detour; the instruction it moved
        # into its own code is then rewritten by a composition below.
        yield_to = patch.get("yield_to")
        yielded = False
        for prior_start, prior_end, prior_owner in applied_ranges:
            if offset < prior_end and prior_start < end:
                if (
                    isinstance(yield_to, dict)
                    and prior_owner == f"feature:{yield_to['feature']}"
                    and (prior_start, prior_end) == (offset, end)
                    and bytes(data[offset:end]) == bytes.fromhex(yield_to["after"])
                ):
                    yielded = True
                    continue
                raise PatcherError(
                    f"Patch overlap between {prior_owner} and {owner} at 0x{offset:X}."
                )
        if yielded:
            continue
        write(offset, before, after, patch["purpose"],
              va=_virtual_address_for_offset(original, offset))

    # 2. other patches' own code
    selected = {feature.id for feature in fun_patches}
    for feature_id, entries in spec.get("compositions", {}).items():
        if feature_id not in selected:
            continue
        mine = f"feature:{feature_id}"
        headers_end = _pe_u32(data, _pe_u32(data, 0x3C) + 24 + 60)
        spans = [
            (int(item["offset"], 0), int(item["offset"], 0) + len(item["after"]) // 2)
            for item in applied
            if item.get("owner") == mine and item.get("after")
            and int(item["offset"], 0) >= headers_end
        ]
        others = [
            (int(item["offset"], 0), int(item["offset"], 0) + len(item["after"]) // 2)
            for item in applied
            if item.get("owner") != mine and item.get("after")
            and int(item["offset"], 0) >= headers_end
        ]
        if not spans:
            raise PatcherError(f"256 Villagers cannot find the code {feature_id} wrote.")
        for entry in entries:
            find = bytes.fromhex(entry["find"])
            replace = bytes.fromhex(entry["replace"])
            if len(find) != len(replace):
                raise PatcherError(f"256 Villagers composition for {feature_id} changes length.")
            hits: set[int] = set()
            for start, end in spans:
                position = start
                while True:
                    hit = data.find(find, position, end)
                    if hit < 0:
                        break
                    position = hit + 1
                    # Bytes another patch overlaid inside this owner's page
                    # belong to that patch, not to this one.
                    if any(o_start <= hit < o_end for o_start, o_end in others
                           if not (o_start <= start and end <= o_end)):
                        continue
                    hits.add(hit)
            if len(hits) != entry["count"]:
                raise PatcherError(
                    f"256 Villagers expected {entry['count']} x {entry['find']} in the code "
                    f"{feature_id} wrote, found {len(hits)}."
                )
            for hit in sorted(hits):
                write(hit, find, replace, entry["purpose"],
                      va=_virtual_address_for_offset(data, hit))

    # 3. sections
    layout = spec["layout"]
    page_entry = spec["code_pages"].get(patch_mode)
    if not isinstance(page_entry, dict):
        raise PatcherError(f"256 Villagers has no code page for patch mode {patch_mode}.")
    page = bytes.fromhex(page_entry["hex"])
    if len(page) != 0x1000 or hashlib.sha256(page).hexdigest().upper() != page_entry["sha256"]:
        raise PatcherError("256 Villagers code page is not self-consistent.")
    pe = _pe_u32(data, 0x3C)
    count = _pe_u16(data, pe + 6)
    optional = pe + 24
    table = optional + _pe_u16(data, pe + 20)
    image_base = _pe_u32(data, optional + 28)
    section_alignment = _pe_u32(data, optional + 32)
    file_alignment = _pe_u32(data, optional + 36)
    size_of_headers = _pe_u32(data, optional + 60)
    last = table + 40 * (count - 1)
    image_end = _pe_u32(data, last + 12) + _pe_u32(data, last + 8)
    image_end = (image_end + section_alignment - 1) & ~(section_alignment - 1)
    section_rva = int(layout["section_va"], 0) - image_base
    section_end_rva = int(layout["section_end"], 0) - image_base
    if image_end > section_rva:
        raise PatcherError("256 Villagers: the image already reaches its fixed section address.")
    if len(data) % file_alignment:
        raise PatcherError("256 Villagers: the executable does not end on a file-alignment boundary.")
    headers: list[bytes] = []
    if image_end < section_rva:
        headers.append(
            layout["filler_section_name"].encode().ljust(8, b"\0")
            + struct.pack("<IIIIIIHHI", section_rva - image_end, image_end, 0, 0, 0, 0, 0, 0, 0xC0000080)
        )
    headers.append(
        layout["section_name"].encode().ljust(8, b"\0")
        + struct.pack("<IIIIIIHHI", section_end_rva - section_rva, section_rva, len(page), len(data),
                      0, 0, 0, 0, 0xE0000060)
    )
    slot = table + 40 * count
    if slot + 40 * len(headers) > size_of_headers:
        raise PatcherError("256 Villagers: no room for its section headers.")
    write(slot, bytes(40 * len(headers)), b"".join(headers),
          "add the 256 Villagers filler and .vv256 section headers", va=None)
    write(pe + 6, struct.pack("<H", count), struct.pack("<H", count + len(headers)),
          "NumberOfSections: add the 256 Villagers sections", va=None)
    write(optional + 56, data[optional + 56 : optional + 60], struct.pack("<I", section_end_rva),
          "SizeOfImage: map the 256 Villagers section", va=None)
    append_offset = len(data)
    data.extend(page)
    records.append(
        {
            "offset": f"0x{append_offset:X}",
            "before": "",
            "after": page.hex().upper(),
            "purpose": "append the 256 Villagers code page (.vv256); the relocated villager table, "
                       "Details list and save buffers follow it as zero-fill",
            "owner": owner,
            "virtual_address": layout["section_va"],
        }
    )
    applied_ranges.append((append_offset, append_offset + len(page), owner))
    return records


def _expanded_static_repair_integration() -> dict[str, Any]:
    """Load the closed, fail-closed contract for real Expanded render repairs."""
    try:
        source = EXPANDED_STATIC_REPAIR_INTEGRATION_PATH.read_bytes()
        if source_text_sha256(source) != EXPANDED_STATIC_REPAIR_INTEGRATION_SHA256:
            raise PatcherError("Expanded static-repair integration source hash mismatch.")
        payload = json.loads(source.decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PatcherError("Expanded static-repair integration contract is unavailable.") from exc
    if set(payload) != {
        "schema", "status", "native_output", "runtime_go", "player_go",
        "publication_ready", "games",
    }:
        raise PatcherError("Expanded static-repair integration contract is not closed.")
    if (
        payload.get("schema") != "vvfp.expanded_256_static_repair_integration.v1"
        or payload.get("status") != "active_in_expanded_render_runtime_stop"
        or payload.get("native_output") is not True
        or payload.get("runtime_go") is not False
        or payload.get("player_go") is not False
        or payload.get("publication_ready") is not False
    ):
        raise PatcherError("Expanded static-repair integration gates are not exact.")
    games = payload.get("games")
    if not isinstance(games, dict) or set(games) != {"vv3", "vv5"}:
        raise PatcherError("Expanded static-repair integration game set is not exact.")
    expected_paths = {
        "vv3": "data/candidates/vv3_full256_serializer_candidate.json",
        "vv5": "data/candidates/vv5_post_prototype_overlay.json",
    }
    expected_stages = {
        "vv3": "post_feature_relocation",
        "vv5": "post_manifest",
    }
    expected_repair_ids = {
        "vv3": "vv3_full256_serializer_reader_gate",
        "vv5": "vv5_post_prototype_operand_overlay",
    }
    expected_features = {
        "vv3": [
            "vv3_enable_origins_exclusive_features_running_candidate",
            "vv3_all_villagers_like_running_candidate",
        ],
        "vv5": [],
    }
    for game_id, game in games.items():
        exact_fields = {
            "repair_id", "stage", "candidate_path", "candidate_source_text_sha256",
            "stock_sha256", "manifest_rows_sha256", "required_feature_ids", "modes",
        }
        if not isinstance(game, dict) or set(game) != exact_fields:
            raise PatcherError(f"{game_id} static-repair integration record is not closed.")
        if game.get("candidate_path") != expected_paths[game_id]:
            raise PatcherError(f"{game_id} static-repair candidate path is not exact.")
        if game.get("repair_id") != expected_repair_ids[game_id]:
            raise PatcherError(f"{game_id} static-repair ID is not exact.")
        if game.get("stage") != expected_stages[game_id]:
            raise PatcherError(f"{game_id} static-repair stage is not exact.")
        if game.get("required_feature_ids") != expected_features[game_id]:
            raise PatcherError(f"{game_id} static-repair feature binding is not exact.")
        if game.get("stock_sha256") != EXPANDED_MANIFEST_IDENTITIES[game_id]["source_sha256"]:
            raise PatcherError(f"{game_id} static-repair stock binding is stale.")
        if game.get("manifest_rows_sha256") != EXPANDED_MANIFEST_IDENTITIES[game_id]["patches_sha256"]:
            raise PatcherError(f"{game_id} static-repair manifest binding is stale.")
        modes = game.get("modes")
        if not isinstance(modes, dict) or set(modes) != EXPANDED_PATCH_MODES:
            raise PatcherError(f"{game_id} static-repair mode set is not exact.")
        candidate_path = (ROOT / game["candidate_path"]).resolve()
        try:
            candidate_path.relative_to(ROOT.resolve())
        except ValueError as exc:
            raise PatcherError(f"{game_id} static-repair candidate escapes the workspace.") from exc
        try:
            candidate_bytes = candidate_path.read_bytes()
        except OSError as exc:
            raise PatcherError(f"{game_id} static-repair candidate is unavailable.") from exc
        if source_text_sha256(candidate_bytes) != game.get("candidate_source_text_sha256"):
            raise PatcherError(f"{game_id} static-repair candidate source hash mismatch.")
        for mode_id, mode in modes.items():
            allowed = {
                "parent_size", "parent_sha256", "parent_checksum",
                "result_size", "result_sha256", "result_checksum",
            }
            if game_id == "vv5":
                allowed.update({"final_no_fun_sha256", "final_no_fun_checksum"})
            if not isinstance(mode, dict) or set(mode) != allowed:
                raise PatcherError(
                    f"{game_id} {mode_id} static-repair identity record is not closed."
                )
            for key in ("parent_sha256", "result_sha256"):
                value = mode.get(key)
                if not isinstance(value, str) or len(value) != 64:
                    raise PatcherError(f"{game_id} {mode_id} {key} is malformed.")
            for key in ("parent_checksum", "result_checksum"):
                value = mode.get(key)
                if not isinstance(value, str) or len(value) != 8:
                    raise PatcherError(f"{game_id} {mode_id} {key} is malformed.")
    return payload


def _expanded_static_repair_candidate(game: dict[str, Any]) -> dict[str, Any]:
    try:
        return json.loads((ROOT / game["candidate_path"]).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PatcherError("Expanded static-repair candidate cannot be decoded.") from exc


def _canonicalize_pe_checksum(data: bytearray) -> tuple[int, bytes, bytes]:
    checksum_offset, _ = _pe_checksum_layout(data)
    before = bytes(data[checksum_offset : checksum_offset + 4])
    struct.pack_into("<I", data, checksum_offset, 0)
    struct.pack_into("<I", data, checksum_offset, pe_checksum(data))
    return checksum_offset, before, bytes(data[checksum_offset : checksum_offset + 4])


def _static_repair_page(candidate: dict[str, Any], game_id: str) -> bytes:
    if game_id == "vv3":
        section = candidate.get("section_plan", {})
        page_hash = section.get("section_sha256")
    else:
        section = candidate.get("section", {})
        page_hash = section.get("page_sha256")
    raw_start_value = section.get("raw_start", 0)
    raw_size_value = section.get("size", section.get("raw_size", 0))
    raw_start = int(raw_start_value, 0) if isinstance(raw_start_value, str) else int(raw_start_value)
    raw_size = int(raw_size_value, 0) if isinstance(raw_size_value, str) else int(raw_size_value)
    if raw_size != 0x1000:
        raise PatcherError(f"{game_id} static-repair page size is not 0x1000.")
    page = bytearray(raw_size)
    occupied: list[tuple[int, int]] = []
    routines = candidate.get("exact_routines")
    if not isinstance(routines, dict) or set(routines) != {
        "serializer", "deserializer", "serializer_failure_gate"
    }:
        raise PatcherError(f"{game_id} static-repair routine set is not exact.")
    for name, routine in routines.items():
        try:
            raw = int(routine["raw"], 0) if isinstance(routine["raw"], str) else int(routine["raw"])
            blob = bytes.fromhex(routine["bytes"])
            length = int(routine["length"])
        except (KeyError, TypeError, ValueError) as exc:
            raise PatcherError(f"{game_id} {name} routine metadata is malformed.") from exc
        start = raw - raw_start
        end = start + len(blob)
        if len(blob) != length or not (0 <= start < end <= raw_size):
            raise PatcherError(f"{game_id} {name} routine bounds are invalid.")
        if hashlib.sha256(blob).hexdigest().upper() != routine.get("sha256"):
            raise PatcherError(f"{game_id} {name} routine hash mismatch.")
        if any(start < prior_end and prior_start < end for prior_start, prior_end in occupied):
            raise PatcherError(f"{game_id} static-repair routines overlap.")
        occupied.append((start, end))
        page[start:end] = blob
    if hashlib.sha256(page).hexdigest().upper() != page_hash:
        raise PatcherError(f"{game_id} static-repair page hash mismatch.")
    return bytes(page)


def _apply_reviewed_expanded_static_repair(
    data: bytearray,
    build: Build,
    patch_mode: str,
    stage: str,
    selected_fun_ids: set[str],
) -> tuple[list[dict[str, str]], list[tuple[int, int, str]]]:
    """Apply one reviewed repair transaction only at its exact guarded stage."""
    if patch_mode not in EXPANDED_PATCH_MODES or build.id not in {"vv3", "vv5"}:
        return [], []
    integration = _expanded_static_repair_integration()
    game = integration["games"][build.id]
    if game["stage"] != stage:
        return [], []
    required = set(game["required_feature_ids"])
    if required and not required.issubset(selected_fun_ids):
        return [], []
    candidate = _expanded_static_repair_candidate(game)
    if build.id == "vv3":
        decision = candidate.get("decision", {})
        if (
            candidate.get("enabled") is not False
            or candidate.get("catalog_visible") is not False
            or candidate.get("native_output") is not False
            or decision.get("runtime_go") is not False
            or decision.get("player_go") is not False
            or decision.get("publication_ready") is not False
        ):
            raise PatcherError("VV3 static-repair candidate gates are not fail-closed.")
    else:
        if (
            candidate.get("enabled") is not False
            or candidate.get("catalog_visible") is not False
            or candidate.get("native_output") is not False
            or candidate.get("runtime_go") is not False
            or candidate.get("player_go") is not False
            or (
                candidate.get(
                    "publication_ready",
                    candidate.get("publication_eligible"),
                )
                is not False
            )
        ):
            raise PatcherError(f"{build.id} static-repair candidate gates are not fail-closed.")
    if build.id == "vv5":
        ledger = candidate.get("bindings", {}).get("c342_relocation_ledger", {})
        if (
            ledger.get("count") != 66
            or ledger.get("rows_sha256") != VV5_ORIGINS_RELOCATION_LEDGER_SHA256
            or ledger.get("source_text_sha256")
            != "6AFF1A8E69234C61CB2D1878C46FA91B0AAA721FC5F29C5B42A678F61BAB8528"
        ):
            raise PatcherError("VV5 static-repair C342 binding mismatch.")
    mode = game["modes"][patch_mode]
    work = bytearray(data)
    checksum_offset, checksum_before, checksum_parent = _canonicalize_pe_checksum(work)
    parent_sha256 = hashlib.sha256(work).hexdigest().upper()
    if len(work) != mode["parent_size"] or parent_sha256 != mode["parent_sha256"]:
        raise PatcherError(
            f"{build.id} static-repair parent guard failed: expected "
            f"{mode['parent_size']} / {mode['parent_sha256']}, found "
            f"{len(work)} / {parent_sha256}."
        )
    if checksum_parent.hex().upper() != mode["parent_checksum"]:
        raise PatcherError(f"{build.id} static-repair parent checksum mismatch.")
    writes: list[tuple[int, bytes, bytes, str]] = []
    append: bytes | None = None
    if build.id == "vv3":
        pe = candidate["pe_guards"]
        section = candidate["section_plan"]
        writes.extend(
            [
                (int(pe["section_count_raw"], 0), bytes.fromhex(pe["section_count_before"]), bytes.fromhex(pe["section_count_after"]), "add reviewed .vv3sv section count"),
                (int(pe["size_of_image_raw"], 0), bytes.fromhex(pe["size_of_image_before"]), bytes.fromhex(pe["size_of_image_after"]), "extend reviewed VV3 SizeOfImage"),
                (int(section["header_raw"], 0), bytes.fromhex(section["header_guard"]), bytes.fromhex(section["header_bytes"]), "add reviewed .vv3sv section header"),
            ]
        )
        for hook in candidate["hooks"]:
            writes.append((int(hook["raw"], 0), bytes.fromhex(hook["preimage"]), bytes.fromhex(hook["after"]), f"route VV3 {hook['id']} through reviewed static repair"))
        append = _static_repair_page(candidate, build.id)
    else:
        overlay = candidate.get("overlay", {})
        rows = overlay.get("rows")
        if not isinstance(rows, list) or len(rows) != 16 or overlay.get("row_count") != 16:
            raise PatcherError("VV5 static-repair overlay row count mismatch.")
        for row in rows:
            before = bytes.fromhex(row["before"])
            after = bytes.fromhex(row["after"])
            if len(before) != len(after) or len(before) != row.get("width"):
                raise PatcherError(f"VV5 static-repair row {row.get('id')} width mismatch.")
            writes.append((int(row["write_raw"], 0), before, after, f"apply reviewed VV5 {row['id']} operand repair"))
    owner = f"automatic:expanded-static-repair:{game['repair_id']}"
    occupied: list[tuple[int, int, str]] = []
    records: list[dict[str, str]] = []
    if checksum_before != checksum_parent:
        records.append(
            {
                "offset": f"0x{checksum_offset:X}",
                "before": checksum_before.hex().upper(),
                "after": checksum_parent.hex().upper(),
                "purpose": f"canonicalize {build.id} static-repair parent checksum",
                "owner": owner,
                "virtual_address": _virtual_address_for_offset(work, checksum_offset),
                "repair_id": game["repair_id"],
                "repair_stage": stage,
                "stage_parent_sha256": parent_sha256,
            }
        )
        occupied.append((checksum_offset, checksum_offset + 4, owner))
    for offset, before, after, purpose in writes:
        if len(before) != len(after):
            raise PatcherError(f"{build.id} static-repair write changes length at 0x{offset:X}.")
        actual = bytes(work[offset : offset + len(before)])
        if actual != before:
            raise PatcherError(
                f"{build.id} static-repair byte guard failed at 0x{offset:X}: "
                f"expected {before.hex().upper()}, found {actual.hex().upper()}."
            )
        work[offset : offset + len(after)] = after
        occupied.append((offset, offset + len(after), owner))
        records.append(
            {
                "offset": f"0x{offset:X}",
                "before": before.hex().upper(),
                "after": after.hex().upper(),
                "purpose": purpose,
                "owner": owner,
                "virtual_address": _virtual_address_for_offset(work, offset),
                "repair_id": game["repair_id"],
                "repair_stage": stage,
                "stage_parent_sha256": parent_sha256,
            }
        )
    if append is not None:
        if len(work) != mode["parent_size"]:
            raise PatcherError(f"{build.id} static-repair append offset is not exact.")
        append_offset = len(work)
        work.extend(append)
        occupied.append((append_offset, append_offset + len(append), owner))
        records.append(
            {
                "offset": f"0x{append_offset:X}",
                "before": "",
                "after": append.hex().upper(),
                "purpose": f"append reviewed {build.id} static serializer/reader page",
                "owner": owner,
                "virtual_address": None,
                "repair_id": game["repair_id"],
                "repair_stage": stage,
                "stage_parent_sha256": parent_sha256,
            }
        )
    result_checksum_offset, result_checksum_before, result_checksum_after = _canonicalize_pe_checksum(work)
    result_sha256 = hashlib.sha256(work).hexdigest().upper()
    if len(work) != mode["result_size"] or result_sha256 != mode["result_sha256"]:
        raise PatcherError(
            f"{build.id} static-repair result guard failed: expected "
            f"{mode['result_size']} / {mode['result_sha256']}, found "
            f"{len(work)} / {result_sha256}."
        )
    if result_checksum_after.hex().upper() != mode["result_checksum"]:
        raise PatcherError(f"{build.id} static-repair result checksum mismatch.")
    if result_checksum_before != result_checksum_after:
        occupied.append((result_checksum_offset, result_checksum_offset + 4, owner))
        records.append(
            {
                "offset": f"0x{result_checksum_offset:X}",
                "before": result_checksum_before.hex().upper(),
                "after": result_checksum_after.hex().upper(),
                "purpose": f"bind {build.id} static-repair result checksum",
                "owner": owner,
                "virtual_address": _virtual_address_for_offset(work, result_checksum_offset),
                "repair_id": game["repair_id"],
                "repair_stage": stage,
                "stage_parent_sha256": parent_sha256,
            }
        )
    for record in records:
        record["stage_result_sha256"] = result_sha256
    data[:] = work
    return records, occupied


def _expanded_static_repair_summary(
    applied: list[dict[str, str]], final_sha256: str
) -> list[dict[str, str]]:
    summaries: dict[str, dict[str, str]] = {}
    for record in applied:
        repair_id = record.get("repair_id")
        if not repair_id:
            continue
        summaries.setdefault(
            repair_id,
            {
                "repair_id": repair_id,
                "stage": record["repair_stage"],
                "stage_parent_sha256": record["stage_parent_sha256"],
                "stage_result_sha256": record["stage_result_sha256"],
                "final_sha256": final_sha256,
                "runtime_go": False,
                "player_go": False,
                "publication_ready": False,
            },
        )
    return list(summaries.values())


def _expanded_atomic_writer_integration() -> dict[str, Any]:
    """Load the closed exact-build contract for real Expanded save writers."""
    try:
        source = EXPANDED_ATOMIC_WRITER_INTEGRATION_PATH.read_bytes()
        if source_text_sha256(source) != EXPANDED_ATOMIC_WRITER_INTEGRATION_SHA256:
            raise PatcherError("Expanded atomic-writer integration source hash mismatch.")
        payload = json.loads(source.decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PatcherError("Expanded atomic-writer integration contract is unavailable.") from exc
    if set(payload) != {
        "schema", "status", "native_output", "runtime_go", "player_go",
        "publication_ready", "generator", "games",
    }:
        raise PatcherError("Expanded atomic-writer integration contract is not closed.")
    if (
        payload.get("schema") != "vvfp.expanded_atomic_writer_integration.v1"
        or payload.get("status") != "active_in_expanded_render_runtime_stop"
        or payload.get("native_output") is not True
        or payload.get("runtime_go") is not False
        or payload.get("player_go") is not False
        or payload.get("publication_ready") is not False
    ):
        raise PatcherError("Expanded atomic-writer integration gates are not exact.")
    generator = payload.get("generator")
    if not isinstance(generator, dict) or set(generator) != {
        "path", "source_text_sha256", "failure_policy", "commit_protocol",
    }:
        raise PatcherError("Expanded atomic-writer generator binding is not closed.")
    if (
        generator.get("path") != "src/expanded_atomic_writer.py"
        or generator.get("failure_policy") != "fatal_nonreturn_on_uncertain_failure"
    ):
        raise PatcherError("Expanded atomic-writer generator binding is not exact.")
    generator_path = ROOT / generator["path"]
    try:
        generator_source = generator_path.read_bytes()
    except OSError as exc:
        raise PatcherError("Expanded atomic-writer generator is unavailable.") from exc
    if source_text_sha256(generator_source) != generator.get("source_text_sha256"):
        raise PatcherError("Expanded atomic-writer generator hash mismatch.")
    games = payload.get("games")
    if not isinstance(games, dict) or set(games) != {"vv3", "vv4", "vv5"}:
        raise PatcherError("Expanded atomic-writer game set is not exact.")
    from expanded_atomic_writer import CONFIGS
    for game_id, game in games.items():
        if not isinstance(game, dict) or set(game) != {
            "writer_va", "writer_raw", "writer_length", "writer_sha256",
            "header_va", "header_size", "header_size_offset", "backup_policy",
            "import_page_sha256", "modes",
        }:
            raise PatcherError(f"{game_id} atomic-writer record is not closed.")
        config = CONFIGS[game_id]
        if (
            game.get("writer_va") != f"0x{config.writer_va:X}"
            or game.get("writer_raw") != f"0x{config.writer_raw:X}"
            or game.get("header_va") != f"0x{config.header_va:X}"
            or game.get("header_size") != config.header_size
            or game.get("header_size_offset") != config.header_size_offset
            or game.get("backup_policy")
            != "manager_slot_plus_0x14_for_positive_slot_else_null"
            or game.get("import_page_sha256") != config.import_page_sha256
        ):
            raise PatcherError(f"{game_id} atomic-writer placement binding is stale.")
        modes = game.get("modes")
        if not isinstance(modes, dict) or set(modes) != EXPANDED_PATCH_MODES:
            raise PatcherError(f"{game_id} atomic-writer mode set is not exact.")
        for mode_id, identity in modes.items():
            if not isinstance(identity, dict) or set(identity) != {
                "parent_size", "parent_sha256", "parent_checksum",
                "result_size", "result_sha256", "result_checksum",
            }:
                raise PatcherError(
                    f"{game_id} {mode_id} atomic-writer identity is not closed."
                )
            for key in ("parent_sha256", "result_sha256"):
                value = identity.get(key)
                if not isinstance(value, str) or len(value) != 64:
                    raise PatcherError(
                        f"{game_id} {mode_id} atomic-writer {key} is malformed."
                    )
            for key in ("parent_checksum", "result_checksum"):
                value = identity.get(key)
                if not isinstance(value, str) or len(value) != 8:
                    raise PatcherError(
                        f"{game_id} {mode_id} atomic-writer {key} is malformed."
                    )
    return payload


def _apply_reviewed_expanded_atomic_writer(
    data: bytearray,
    build: Build,
    patch_mode: str,
    *,
    identity_override: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[tuple[int, int, str]]]:
    """Install the deterministic writer transactionally on an exact parent."""
    if patch_mode not in EXPANDED_PATCH_MODES or build.id not in {"vv3", "vv4", "vv5"}:
        return [], []
    contract = _expanded_atomic_writer_integration()
    game = contract["games"][build.id]
    mode = identity_override or game["modes"][patch_mode]
    work = bytearray(data)
    checksum_offset, checksum_before, checksum_parent = _canonicalize_pe_checksum(work)
    parent_sha256 = hashlib.sha256(work).hexdigest().upper()
    if len(work) != mode["parent_size"] or parent_sha256 != mode["parent_sha256"]:
        raise PatcherError(
            f"{build.id} atomic-writer parent guard failed: expected "
            f"{mode['parent_size']} / {mode['parent_sha256']}, found "
            f"{len(work)} / {parent_sha256}."
        )
    if checksum_parent.hex().upper() != mode["parent_checksum"]:
        raise PatcherError(f"{build.id} atomic-writer parent checksum mismatch.")
    try:
        from expanded_atomic_writer import apply_atomic_writer_bytes
        work, generated, metadata = apply_atomic_writer_bytes(work, build.id)
    except (ImportError, OSError, TypeError, ValueError) as exc:
        raise PatcherError(f"{build.id} atomic-writer generation failed: {exc}") from exc
    if (
        metadata.get("writer_length") != game["writer_length"]
        or metadata.get("writer_sha256") != game["writer_sha256"]
        or metadata.get("import_page_sha256") != game["import_page_sha256"]
        or metadata.get("runtime_go") is not False
        or metadata.get("player_go") is not False
        or metadata.get("publication_ready") is not False
    ):
        raise PatcherError(f"{build.id} atomic-writer emitted metadata mismatch.")
    result_checksum_offset, result_checksum_before, result_checksum_after = _canonicalize_pe_checksum(work)
    result_sha256 = hashlib.sha256(work).hexdigest().upper()
    if len(work) != mode["result_size"] or result_sha256 != mode["result_sha256"]:
        raise PatcherError(
            f"{build.id} atomic-writer result guard failed: expected "
            f"{mode['result_size']} / {mode['result_sha256']}, found "
            f"{len(work)} / {result_sha256}."
        )
    if result_checksum_after.hex().upper() != mode["result_checksum"]:
        raise PatcherError(f"{build.id} atomic-writer result checksum mismatch.")
    owner = f"automatic:expanded-atomic-writer:{build.id}"
    records: list[dict[str, Any]] = []
    occupied: list[tuple[int, int, str]] = []
    if checksum_before != checksum_parent:
        records.append(
            {
                "offset": f"0x{checksum_offset:X}",
                "before": checksum_before.hex().upper(),
                "after": checksum_parent.hex().upper(),
                "purpose": f"canonicalize {build.id} atomic-writer parent checksum",
                "owner": owner,
            }
        )
        occupied.append((checksum_offset, checksum_offset + 4, owner))
    for generated_record in generated:
        record = dict(generated_record)
        offset = int(record["offset"], 0)
        after = bytes.fromhex(record["after"])
        record.update(
            {
                "owner": owner,
                "virtual_address": _virtual_address_for_offset(work, offset),
            }
        )
        records.append(record)
        occupied.append((offset, offset + len(after), owner))
    if result_checksum_before != result_checksum_after:
        records.append(
            {
                "offset": f"0x{result_checksum_offset:X}",
                "before": result_checksum_before.hex().upper(),
                "after": result_checksum_after.hex().upper(),
                "purpose": f"bind {build.id} atomic-writer result checksum",
                "owner": owner,
                "virtual_address": _virtual_address_for_offset(work, result_checksum_offset),
            }
        )
        occupied.append((result_checksum_offset, result_checksum_offset + 4, owner))
    for record in records:
        record.update(
            {
                "atomic_writer_id": f"{build.id}_expanded_atomic_writer",
                "stage_parent_sha256": parent_sha256,
                "stage_result_sha256": result_sha256,
                "writer_sha256": metadata["writer_sha256"],
                "runtime_go": False,
                "player_go": False,
                "publication_ready": False,
            }
        )
    data[:] = work
    return records, occupied


def _expanded_atomic_writer_summary(
    applied: list[dict[str, Any]], final_sha256: str
) -> list[dict[str, Any]]:
    summaries: dict[str, dict[str, Any]] = {}
    for record in applied:
        writer_id = record.get("atomic_writer_id")
        if not writer_id:
            continue
        summaries.setdefault(
            writer_id,
            {
                "atomic_writer_id": writer_id,
                "stage_parent_sha256": record["stage_parent_sha256"],
                "stage_result_sha256": record["stage_result_sha256"],
                "final_sha256": final_sha256,
                "writer_sha256": record["writer_sha256"],
                "failure_policy": "fatal_nonreturn_on_uncertain_failure",
                "runtime_go": False,
                "player_go": False,
                "publication_ready": False,
            },
        )
    return list(summaries.values())


def _vv3_expanded_time_warp_core() -> dict[str, Any]:
    """Load the closed alternate VV3 static+atomic profile."""
    try:
        source = VV3_EXPANDED_TIME_WARP_CORE_PATH.read_bytes()
        expected_hash = EXPANDED_TIME_WARP_ARTIFACT_SHA256["vv3"]["core"]
        if source_text_sha256(source) != expected_hash:
            raise PatcherError("VV3 Time Warp core source identity mismatch.")
        core = json.loads(source.decode("utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PatcherError("VV3 Time Warp core contract is unavailable.") from exc
    if set(core) != {
        "schema", "feature_id", "status", "runtime_go", "player_go",
        "publication_ready", "source_bindings", "page", "static", "atomic", "modes",
    }:
        raise PatcherError("VV3 Time Warp core contract is not closed.")
    if (
        core.get("schema") != "vvfp.vv3_expanded_time_warp_core.v1"
        or core.get("feature_id") != EXPANDED_TIME_WARP_IDS["vv3"]
        or core.get("status")
        != "static implementation awaiting independent Disassembler review"
        or core.get("runtime_go") is not False
        or core.get("player_go") is not False
        or core.get("publication_ready") is not False
    ):
        raise PatcherError("VV3 Time Warp core gates are not exact.")
    page = core.get("page")
    if (
        not isinstance(page, dict)
        or page.get("page_raw") != "0xCB000"
        or page.get("page_rva") != "0x3B8000"
        or page.get("page_va") != "0x7B8000"
        or page.get("page_size") != 0x1000
    ):
        raise PatcherError("VV3 Time Warp page placement drifted.")
    static = core.get("static")
    if static != {
        "page_raw": "0xCC000",
        "page_rva": "0x3B9000",
        "page_va": "0x7B9000",
        "page_sha256": "9F82D59D1436B17ACA69CD637AB40D44DF35323DA46600AAA5FD07315C249B64",
    }:
        raise PatcherError("VV3 Time Warp static-page binding drifted.")
    atomic = core.get("atomic")
    if atomic != {
        "writer_raw": "0xCC400",
        "writer_va": "0x7B9400",
        "writer_sha256": "CEE9E08759B1504C798E4BBE3AD39799358E2A93C8537DBECBE294D53D251154",
        "import_raw": "0xCD000",
        "import_rva": "0x3BA000",
        "import_va": "0x7BA000",
        "import_sha256": "291FA68AE4F320C92226DFE735BD4559CE79BCDC949BECC2F4AFF7D6FC1E2A50",
    }:
        raise PatcherError("VV3 Time Warp atomic-page binding drifted.")
    modes = core.get("modes")
    if not isinstance(modes, dict) or set(modes) != EXPANDED_PATCH_MODES:
        raise PatcherError("VV3 Time Warp core modes are not exact.")
    for mode_id, mode in modes.items():
        if not isinstance(mode, dict) or set(mode) != {
            "expanded_parent", "time_warp_result", "static_result",
            "atomic_result", "statistics_result",
        }:
            raise PatcherError(f"VV3 Time Warp {mode_id} identity chain is not closed.")
        for stage in mode.values():
            if (
                not isinstance(stage, dict)
                or set(stage) != {"size", "sha256", "checksum"}
                or not isinstance(stage.get("size"), int)
                or len(str(stage.get("sha256", ""))) != 64
                or len(str(stage.get("checksum", ""))) != 8
            ):
                raise PatcherError(f"VV3 Time Warp {mode_id} stage identity is malformed.")
    return core


def _apply_reviewed_vv3_time_warp_static_repair(
    data: bytearray,
    build: Build,
    patch_mode: str,
) -> tuple[list[dict[str, Any]], list[tuple[int, int, str]]]:
    """Append the existing certified serializer page on the alternate profile."""
    if build.id != "vv3" or patch_mode not in EXPANDED_PATCH_MODES:
        return [], []
    core = _vv3_expanded_time_warp_core()
    identity = core["modes"][patch_mode]
    work = bytearray(data)
    checksum_raw, checksum_before, checksum_parent = _canonicalize_pe_checksum(work)
    parent = identity["time_warp_result"]
    if (
        len(work) != parent["size"]
        or hashlib.sha256(work).hexdigest().upper() != parent["sha256"]
        or checksum_parent.hex().upper() != parent["checksum"]
    ):
        raise PatcherError("VV3 Time Warp static-repair parent guard failed.")
    integration = _expanded_static_repair_integration()["games"]["vv3"]
    candidate = _expanded_static_repair_candidate(integration)
    page = _static_repair_page(candidate, "vv3")
    section = candidate["section_plan"]
    pe = candidate["pe_guards"]
    writes: list[tuple[int, bytes, bytes, str]] = [
        (int(pe["section_count_raw"], 0), bytes.fromhex(pe["section_count_before"]), bytes.fromhex(pe["section_count_after"]), "add reviewed .vv3sv section count after .vv3tw"),
        (int(pe["size_of_image_raw"], 0), bytes.fromhex(pe["size_of_image_before"]), bytes.fromhex(pe["size_of_image_after"]), "extend reviewed VV3 SizeOfImage through .vv3sv"),
        (int(section["header_raw"], 0), bytes.fromhex(section["header_guard"]), bytes.fromhex(section["header_bytes"]), "add reviewed .vv3sv section header after .vv3tw"),
    ]
    for hook in candidate["hooks"]:
        writes.append((int(hook["raw"], 0), bytes.fromhex(hook["preimage"]), bytes.fromhex(hook["after"]), f"route VV3 {hook['id']} through reviewed static repair"))
    owner = "automatic:expanded-static-repair:vv3_time_warp_profile"
    records: list[dict[str, Any]] = []
    ranges: list[tuple[int, int, str]] = []
    if checksum_before != checksum_parent:
        records.append({"offset": f"0x{checksum_raw:X}", "before": checksum_before.hex().upper(), "after": checksum_parent.hex().upper(), "purpose": "canonicalize VV3 Time Warp static parent checksum", "owner": owner})
        ranges.append((checksum_raw, checksum_raw + 4, owner))
    for raw, before, after, purpose in writes:
        actual = bytes(work[raw : raw + len(before)])
        if actual != before:
            raise PatcherError(f"VV3 Time Warp static-repair preimage mismatch at 0x{raw:X}.")
        work[raw : raw + len(after)] = after
        records.append({"offset": f"0x{raw:X}", "before": before.hex().upper(), "after": after.hex().upper(), "purpose": purpose, "owner": owner})
        ranges.append((raw, raw + len(after), owner))
    append_raw = int(section["raw_start"], 0)
    if len(work) != append_raw:
        raise PatcherError("VV3 Time Warp .vv3sv append boundary drifted.")
    work.extend(page)
    records.append({"offset": f"0x{append_raw:X}", "before": "", "after": page.hex().upper(), "purpose": "append byte-identical reviewed .vv3sv page", "owner": owner, "virtual_address": section["va"]})
    ranges.append((append_raw, append_raw + len(page), owner))
    result_raw, result_before, result_after = _canonicalize_pe_checksum(work)
    result = identity["static_result"]
    if (
        len(work) != result["size"]
        or hashlib.sha256(work).hexdigest().upper() != result["sha256"]
        or result_after.hex().upper() != result["checksum"]
    ):
        raise PatcherError("VV3 Time Warp static-repair result guard failed.")
    if result_before != result_after:
        records.append({"offset": f"0x{result_raw:X}", "before": result_before.hex().upper(), "after": result_after.hex().upper(), "purpose": "bind VV3 Time Warp static result checksum", "owner": owner})
        ranges.append((result_raw, result_raw + 4, owner))
    data[:] = work
    return records, ranges


def _apply_reviewed_vv3_time_warp_atomic_writer(
    data: bytearray,
    build: Build,
    patch_mode: str,
) -> tuple[list[dict[str, Any]], list[tuple[int, int, str]]]:
    core = _vv3_expanded_time_warp_core()
    chain = core["modes"][patch_mode]
    parent = chain["static_result"]
    result = chain["atomic_result"]
    identity = {
        "parent_size": parent["size"],
        "parent_sha256": parent["sha256"],
        "parent_checksum": parent["checksum"],
        "result_size": result["size"],
        "result_sha256": result["sha256"],
        "result_checksum": result["checksum"],
    }
    return _apply_reviewed_expanded_atomic_writer(
        data, build, patch_mode, identity_override=identity
    )


EXPANDED_STATISTICS_FEATURE_IDS = {
    "vv3": "vv3_write_village_statistics",
    "vv4": "vv4_write_village_statistics",
    "vv5": "vv5_write_village_statistics",
}
EXPANDED_VV3_ATOMIC_CORE_IDS = frozenset(
    {
        "vv3_enable_origins_exclusive_features_running_candidate",
        "vv3_all_villagers_like_running_candidate",
    }
)
EXPANDED_VV3_TIME_WARP_CORE_ID = EXPANDED_TIME_WARP_IDS["vv3"]


def _compose_expanded_statistics_after_atomic(
    data: bytes | bytearray,
    build: Build,
    patch_mode: str,
    fun_bytes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Replay the exact Statistics wrapper over the reviewed atomic writer.

    The Statistics feature is the one supported optional owner of the primary
    save callsite also owned by the atomic core.  Its outer detour remains the
    final callsite owner, while the wrapper's one exact inner stock-writer call
    is rebound to the atomic writer.  Every stock and atomic preimage remains
    independently guarded before either composition edit is accepted.
    """
    if patch_mode not in EXPANDED_PATCH_MODES or build.id not in EXPANDED_STATISTICS_FEATURE_IDS:
        return fun_bytes
    feature_id = EXPANDED_STATISTICS_FEATURE_IDS[build.id]
    owner = f"feature:{feature_id}"
    owned = [patch for patch in fun_bytes if patch.get("_owner") == owner]
    if not owned:
        return fun_bytes
    selected_owners = {
        str(patch.get("_owner", "")).removeprefix("feature:")
        for patch in fun_bytes
    }
    if build.id == "vv3":
        old_core = EXPANDED_VV3_ATOMIC_CORE_IDS.issubset(selected_owners)
        time_warp_core = EXPANDED_VV3_TIME_WARP_CORE_ID in selected_owners
        if not old_core and not time_warp_core:
            return fun_bytes
        if old_core and time_warp_core:
            raise PatcherError("VV3 atomic core profiles are mutually exclusive.")
    try:
        from expanded_atomic_writer import CONFIGS
        config = CONFIGS[build.id]
    except (ImportError, KeyError) as exc:
        raise PatcherError(f"{build.id} Statistics/atomic composition is unavailable.") from exc
    callsite_rows = {
        raw: (before, after) for raw, before, after in config.callsites
    }
    outer = [
        patch
        for patch in owned
        if int(patch["offset"], 0) in callsite_rows
    ]
    wrappers = [
        patch
        for patch in owned
        if len(_patch_bytes(patch, "after")) == 0x200
        and _patch_bytes(patch, "before") == bytes(0x200)
    ]
    if len(outer) != 1 or len(wrappers) != 1:
        raise PatcherError(f"{build.id} Statistics/atomic composition shape drifted.")
    outer_raw = int(outer[0]["offset"], 0)
    atomic_before, atomic_after = callsite_rows[outer_raw]
    if _patch_bytes(outer[0], "before") != atomic_before:
        raise PatcherError(f"{build.id} Statistics stock-writer preimage drifted.")
    wrapper_raw = int(wrappers[0]["offset"], 0)
    wrapper_after = bytearray(_patch_bytes(wrappers[0], "after"))
    stock_calls: list[int] = []
    for relative in range(len(wrapper_after) - 4):
        if wrapper_after[relative] != 0xE8:
            continue
        source_va_text = _virtual_address_for_offset(data, wrapper_raw + relative)
        if source_va_text is None:
            raise PatcherError(f"{build.id} Statistics wrapper VA is unmapped.")
        source_va = int(source_va_text, 0)
        target = source_va + 5 + int.from_bytes(
            wrapper_after[relative + 1 : relative + 5], "little", signed=True
        )
        if target == config.stock_writer_va:
            stock_calls.append(relative)
    if len(stock_calls) != 1:
        raise PatcherError(
            f"{build.id} Statistics wrapper stock-writer call count is not one."
        )
    relative = stock_calls[0]
    source_va_text = _virtual_address_for_offset(data, wrapper_raw + relative)
    if source_va_text is None:
        raise PatcherError(f"{build.id} Statistics wrapper VA is unmapped.")
    source_va = int(source_va_text, 0)
    displacement = config.writer_va - (source_va + 5)
    if not -(1 << 31) <= displacement < (1 << 31):
        raise PatcherError(f"{build.id} Statistics/atomic rel32 is out of range.")
    wrapper_after[relative + 1 : relative + 5] = displacement.to_bytes(
        4, "little", signed=True
    )
    composed: list[dict[str, Any]] = []
    for patch in fun_bytes:
        replacement = dict(patch)
        if patch is outer[0]:
            replacement["before"] = atomic_after.hex().upper()
            replacement["purpose"] = (
                str(patch["purpose"])
                + "; replay the exact Statistics outer wrapper after the atomic core"
            )
            replacement["_atomic_statistics_overlay"] = True
        elif patch is wrappers[0]:
            replacement["after"] = bytes(wrapper_after).hex().upper()
            replacement.pop("after_base64", None)
            replacement["purpose"] = (
                str(patch["purpose"])
                + "; route its one guarded inner save through the atomic writer"
            )
            replacement["_atomic_statistics_wrapper"] = True
        composed.append(replacement)
    return composed


def render_patched_bytes(
    source: Path,
    build: Build,
    patch_mode: str = DEFAULT_PATCH_MODE,
    fun_patch_ids: tuple[str, ...] | list[str] = (),
    *,
    _fun_patches_override: list[FunPatch] | None = None,
    playtest_disabled_feature_ids: tuple[str, ...] | list[str] = (),
    playtest_output_root: Path | None = None,
) -> tuple[bytearray, list[dict[str, str]]]:
    # The public/candidate VV3 upgrade surfaces are bound to the stock Detail
    # and Tech layouts.  Reject their IDs before variant, catalog, companion,
    # manifest, or executable source access in both public and override paths.
    requested_ids = set(fun_patch_ids)
    if _fun_patches_override is not None:
        requested_ids.update(patch.id for patch in _fun_patches_override)
    if (
        build.id == "vv3"
        and patch_mode in EXPANDED_PATCH_MODES
        and VV3_STOCK_ONLY_UPGRADE_IDS.intersection(requested_ids)
    ):
        raise PatcherError(
            "VV3 Origins upgrade surfaces support stock modes only; "
            "Expanded-256 remains fail-closed."
        )
    # The VV2 selected-villager transaction is source-bound to the stock
    # 256-record Detail/manager layout.  Reject Expanded before variant,
    # catalog, manifest, or source access in this renderer.
    vv2_individual_mastery_selected = (
        VV2_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID in set(fun_patch_ids)
    )
    if _fun_patches_override is not None:
        vv2_individual_mastery_selected = vv2_individual_mastery_selected or any(
            patch.id == VV2_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID
            for patch in _fun_patches_override
        )
    if (
        build.id == "vv2"
        and vv2_individual_mastery_selected
        and patch_mode in EXPANDED_PATCH_MODES
    ):
        raise PatcherError(
            "VV2 selected Full Mastery supports stock modes only; "
            "Expanded-256 remains ON HOLD/fail-closed."
        )
    # VV5 Running is Collection-only.  Keep this guard ahead of variant,
    # catalog, manifest, and source access in the generic production path.
    vv5_running_selected = VV5_INDIVIDUAL_RUNNING_CANDIDATE_ID in set(fun_patch_ids)
    if _fun_patches_override is not None:
        vv5_running_selected = vv5_running_selected or any(
            patch.id == VV5_INDIVIDUAL_RUNNING_CANDIDATE_ID
            for patch in _fun_patches_override
        )
    if build.id == "vv5" and vv5_running_selected and patch_mode != "collection_progression":
        raise PatcherError("VV5 Running supports Collection Progression only.")
    if _fun_patches_override is not None and playtest_disabled_feature_ids:
        raise PatcherError(
            "Playtest-disabled features cannot be combined with an internal patch override."
        )
    if (
        fun_patch_ids
        and playtest_disabled_feature_ids
        and playtest_output_root is None
    ):
        raise PatcherError(
            "Playtest-disabled features cannot be combined with catalog fun patches "
            "without a distinct explicit playtest output root."
        )
    variant = get_patch_variant(build, patch_mode)
    fun_patches = (
        _selected_fun_patches(build, fun_patch_ids)
        if _fun_patches_override is None
        else list(_fun_patches_override)
    )
    if _fun_patches_override is None:
        fun_patches.extend(
            _selected_playtest_disabled_fun_patches(
                build, playtest_disabled_feature_ids, patch_mode
            )
        )
    # On the FINAL list, so a feature added above that writes the hook itself
    # is seen and the reset is never carried twice.
    fun_patches = _attach_automatic_companions(build.id, fun_patches)
    selected_fun_ids = {patch.id for patch in fun_patches}
    for feature in fun_patches:
        if feature.id in EXPANDED_TIME_WARP_IDS.values():
            _validate_expanded_time_warp_selection(
                build,
                feature,
                selected_fun_ids,
                patch_mode,
            )
        if feature.id == VV3_INDIVIDUAL_RUNNING_CANDIDATE_ID:
            _validate_vv3_individual_running_candidate(
                feature,
                selected_fun_ids,
                patch_mode,
            )
        if feature.id == VV3_FULL_HEAL_CANDIDATE_ID:
            _validate_vv3_full_heal_candidate(
                feature,
                selected_fun_ids,
                patch_mode,
            )
        if feature.id == VV5_INDIVIDUAL_RUNNING_CANDIDATE_ID:
            _validate_vv5_individual_running_candidate(
                feature,
                selected_fun_ids,
                patch_mode,
            )
    if (
        _fun_patches_override is None
        and build.id == "vv4"
        and patch_mode in EXPANDED_PATCH_MODES
        and any(
            patch.id
            in {
                "vv4_enable_origins_exclusive_features",
                "vv4_full_mastery_all_stage_a_candidate",
            }
            for patch in fun_patches
        )
    ):
        raise PatcherError(
            "VV4 Full Mastery is certified for stock modes only; "
            "Expanded-256 remains ON HOLD/fail-closed."
        )
    if (
        build.id == "vv5"
        and patch_mode in EXPANDED_PATCH_MODES
        and any(
            patch.id
            in {
                "vv5_enable_origins_exclusive_features_full_mastery_candidate",
                "vv5_full_mastery_all_stage_a_candidate",
                VV5_INDIVIDUAL_RUNNING_CANDIDATE_ID,
            }
            for patch in fun_patches
        )
    ):
        raise PatcherError(
            "VV5 Full Mastery candidates are stock-mode only; Expanded-256 is fail-closed."
        )
    _validate_companion_sources(fun_patches)
    data = bytearray(source.read_bytes())
    original_data = bytes(data)
    if any(feature.raw.get("_start_over_reset_carrier") for feature in fun_patches):
        _validate_start_over_reset_placement(original_data, build.id)
    applied: list[dict[str, str]] = []
    applied_ranges: list[tuple[int, int, str]] = []
    expanded = [dict(patch, _owner="automatic:population") for patch in _expanded_patches(build, variant)]
    population_256 = _population_256_spec(build, fun_patches)
    safety = [
        dict(patch, _owner="automatic:safety")
        for patch in (
            _safety_patches(build, patch_mode)
            if population_256 is None
            else population_256["safety_rows"]
        )
    ]
    population = [
        dict(patch, _owner="automatic:population")
        for patch in (
            variant["patches"]
            if population_256 is None
            else _population_256_mode_rows(population_256, patch_mode)
        )
    ]
    support = _fun_patch_support(build, fun_patches)
    fun_bytes: list[dict[str, Any]] = []
    for feature in fun_patches:
        fun_bytes.extend(
            dict(patch, _owner=f"feature:{feature.id}")
            for patch in feature.patches
            if not _fun_row_yields(feature, patch, population_256, fun_patches)
        )
        overrides = feature.raw.get("patch_mode_overrides", {})
        if overrides:
            for patch in overrides.get(patch_mode, []):
                fun_bytes.append(dict(patch, _owner=f"feature:{feature.id}"))
    fun_bytes = _select_composition_patches(fun_bytes, fun_patches)
    fun_bytes = _relocate_vv1_birth_control_hooks(
        fun_bytes, fun_patches, patch_mode
    )
    fun_bytes = _relocate_composition_overlay_hooks(
        fun_bytes, fun_patches, patch_mode
    )
    fun_bytes = _compose_expanded_statistics_after_atomic(
        original_data, build, patch_mode, fun_bytes
    )
    vv3_legacy_atomic_core_ids = set(EXPANDED_VV3_ATOMIC_CORE_IDS)
    vv3_legacy_atomic_core = (
        build.id == "vv3"
        and patch_mode in EXPANDED_PATCH_MODES
        and vv3_legacy_atomic_core_ids.issubset(selected_fun_ids)
    )
    vv3_time_warp_atomic_core = (
        build.id == "vv3"
        and patch_mode in EXPANDED_PATCH_MODES
        and EXPANDED_VV3_TIME_WARP_CORE_ID in selected_fun_ids
    )
    if vv3_legacy_atomic_core and vv3_time_warp_atomic_core:
        raise PatcherError("VV3 Origins/Running and Time Warp core profiles are mutually exclusive.")
    vv3_atomic_core = vv3_legacy_atomic_core or vv3_time_warp_atomic_core
    vv3_atomic_core_ids = (
        {EXPANDED_VV3_TIME_WARP_CORE_ID}
        if vv3_time_warp_atomic_core
        else vv3_legacy_atomic_core_ids
    )
    vv3_core_features = (
        [feature for feature in fun_patches if feature.id in vv3_atomic_core_ids]
        if vv3_atomic_core
        else []
    )
    later_fun_features = (
        [feature for feature in fun_patches if feature.id not in vv3_atomic_core_ids]
        if vv3_atomic_core
        else fun_patches
    )
    vv3_core_fun_bytes = (
        [
            patch
            for patch in fun_bytes
            if patch.get("_owner", "").removeprefix("feature:")
            in vv3_atomic_core_ids
        ]
        if vv3_atomic_core
        else []
    )
    later_fun_bytes = (
        [
            patch
            for patch in fun_bytes
            if patch.get("_owner", "").removeprefix("feature:")
            not in vv3_atomic_core_ids
        ]
        if vv3_atomic_core
        else fun_bytes
    )
    candidate_preimage_checked = False
    candidate_preimage_checksum: bytes | None = None
    vv4_composed_parent_sha256: str | None = None
    if any(feature.id == VV4_FULL_HEAL_CANDIDATE_ID for feature in fun_patches):
        vv4_parent_features = [
            feature for feature in fun_patches
            if feature.id != VV4_FULL_HEAL_CANDIDATE_ID
        ]
        vv4_parent_bytes, _ = render_patched_bytes(
            source,
            build,
            patch_mode,
            _fun_patches_override=vv4_parent_features,
        )
        vv4_composed_parent_sha256 = hashlib.sha256(vv4_parent_bytes).hexdigest().upper()
        expected_vv4_parent = {
            "collection_progression": VV4_FULL_HEAL_PARENT_COLLECTION_SHA256,
            "immediate_fixed": VV4_FULL_HEAL_PARENT_IMMEDIATE_SHA256,
        }.get(patch_mode)
        if expected_vv4_parent is None or vv4_composed_parent_sha256 != expected_vv4_parent:
            raise PatcherError("VV4 Full Heal requires the exact complete certified parent composition.")
    if any(feature.id == VV3_FULL_HEAL_CANDIDATE_ID for feature in fun_patches):
        expected_preimage = VV3_FULL_HEAL_PRE_CURE_RENDERED_SHA256.get(patch_mode)
        parent_features = [feature for feature in fun_patches if feature.id != VV3_FULL_HEAL_CANDIDATE_ID]
        parent_bytes, _ = render_patched_bytes(
            source,
            build,
            patch_mode,
            _fun_patches_override=parent_features,
        )
        if build.id != "vv3" or expected_preimage is None or hashlib.sha256(parent_bytes).hexdigest().upper() != expected_preimage:
            raise PatcherError(
                "VV3 Full Heal requires the exact certified Origins + Full Mastery + individual Running composition."
            )
        if hashlib.sha256(parent_bytes[VV3_FULL_HEAL_LEGACY_START:VV3_FULL_HEAL_LEGACY_END_OFFSET]).hexdigest().upper() != VV3_FULL_HEAL_LEGACY_PRESERVED_RANGE_SHA256:
            raise PatcherError("VV3 Full Heal composed-parent legacy range fingerprint mismatch.")
        if hashlib.sha256(original_data[VV3_FULL_HEAL_LEGACY_START:VV3_FULL_HEAL_LEGACY_END_OFFSET]).hexdigest().upper() != VV3_FULL_HEAL_STOCK_ZERO_PREIMAGE_LEGACY_RANGE_SHA256:
            raise PatcherError("VV3 Full Heal stock-zero preimage legacy range fingerprint mismatch.")
        if any(parent_bytes[0x7B721:0x7B721 + 0x700]):
            raise PatcherError("VV3 Full Heal legacy Cure cave must remain zero.")
        candidate_preimage_checked = True
        candidate_preimage_checksum = bytes(parent_bytes[0x160:0x164])
    phases: list[tuple[str, list[dict[str, Any]]]] = [
        ("expanded", expanded),
        ("automatic", [*safety, *population]),
    ]
    if vv3_atomic_core:
        phases.append(("vv3_atomic_core", vv3_core_fun_bytes))
    phases.extend((("support", support), ("optional_fun", later_fun_bytes)))
    for phase_name, phase in phases:
        if phase_name == "automatic":
            repair_records, repair_ranges = _apply_reviewed_expanded_static_repair(
                data,
                build,
                patch_mode,
                "post_manifest",
                selected_fun_ids,
            )
            applied.extend(repair_records)
            applied_ranges.extend(repair_ranges)
        if phase_name == "vv3_atomic_core":
            applied.extend(
                _apply_pe_append_transactions(data, vv3_core_features, patch_mode)
            )
        if phase_name == "support":
            if vv3_atomic_core:
                applied.extend(
                    _relocate_expanded_shr_fun_patches(
                        build, patch_mode, vv3_core_features, data
                    )
                )
                if vv3_time_warp_atomic_core:
                    repair_records, repair_ranges = _apply_reviewed_vv3_time_warp_static_repair(
                        data, build, patch_mode
                    )
                else:
                    repair_records, repair_ranges = _apply_reviewed_expanded_static_repair(
                        data,
                        build,
                        patch_mode,
                        "post_feature_relocation",
                        selected_fun_ids,
                    )
                applied.extend(repair_records)
                applied_ranges.extend(repair_ranges)
                if vv3_time_warp_atomic_core:
                    atomic_records, atomic_ranges = _apply_reviewed_vv3_time_warp_atomic_writer(
                        data, build, patch_mode
                    )
                else:
                    atomic_records, atomic_ranges = _apply_reviewed_expanded_atomic_writer(
                        data, build, patch_mode
                    )
                applied.extend(atomic_records)
                applied_ranges.extend(atomic_ranges)
            elif (
                build.id in {"vv4", "vv5"}
                and patch_mode in EXPANDED_PATCH_MODES
            ):
                atomic_records, atomic_ranges = _apply_reviewed_expanded_atomic_writer(
                    data, build, patch_mode
                )
                applied.extend(atomic_records)
                applied_ranges.extend(atomic_ranges)
        if phase_name == "optional_fun":
            applied.extend(
                _apply_pe_append_transactions(data, later_fun_features, patch_mode)
            )
        for patch in phase:
            offset = int(patch["offset"], 0)
            before = _patch_bytes(patch, "before")
            after = _patch_bytes(patch, "after")
            if len(before) != len(after):
                raise PatcherError(
                    f"Internal manifest error at {patch['offset']}: length changed"
                )
            _validate_patch_bounds(
                data,
                offset,
                len(before),
                label=f"Patch at {patch['offset']}",
            )
            actual = bytes(data[offset : offset + len(before)])
            owner = patch.get("_owner", "automatic")
            if (
                owner == f"feature:{VV3_FULL_HEAL_CANDIDATE_ID}"
                and not candidate_preimage_checked
            ):
                expected_preimage = VV3_FULL_HEAL_PRE_CURE_RENDERED_SHA256.get(patch_mode)
                if build.id != "vv3" or expected_preimage is None or hashlib.sha256(data).hexdigest().upper() != expected_preimage:
                    raise PatcherError(
                        "VV3 Full Heal requires the exact certified Origins + Full Mastery + individual Running composition."
                    )
                if hashlib.sha256(data[VV3_FULL_HEAL_LEGACY_START:VV3_FULL_HEAL_LEGACY_END_OFFSET]).hexdigest().upper() != VV3_FULL_HEAL_LEGACY_PRESERVED_RANGE_SHA256:
                    raise PatcherError("VV3 Full Heal composed-parent legacy range fingerprint mismatch.")
                if hashlib.sha256(original_data[VV3_FULL_HEAL_LEGACY_START:VV3_FULL_HEAL_LEGACY_END_OFFSET]).hexdigest().upper() != VV3_FULL_HEAL_STOCK_ZERO_PREIMAGE_LEGACY_RANGE_SHA256:
                    raise PatcherError("VV3 Full Heal stock-zero legacy preimage fingerprint mismatch.")
                candidate_preimage_checked = True
                candidate_preimage_checksum = bytes(data[0x160:0x164])
            if (
                owner == "feature:vv5_full_mastery_all_stage_a_candidate"
            and offset == 0xDB766
                and actual[:1] == b"\xE9"
            ):
                continue
            end = offset + len(before)
            for prior_start, prior_end, prior_owner in applied_ranges:
                if offset < prior_end and prior_start < end and prior_owner != owner:
                    allowed_vv5_individual_overlay = (
                        owner == "feature:vv5_full_mastery_all_stage_a_candidate"
                        and prior_owner in {
                            "feature:vv5_enable_origins_exclusive_features",
                            "feature:vv5_enable_origins_exclusive_features_full_mastery_candidate",
                        }
                        and offset == 0xDB766
                        and before == bytes.fromhex("83FB027525")
                    )
                    allowed_vv5_running_overlay = (
                        owner == f"feature:{VV5_INDIVIDUAL_RUNNING_CANDIDATE_ID}"
                        and prior_owner in {
                            "feature:vv5_full_mastery_all_stage_a_candidate",
                            "feature:vv5_enable_origins_exclusive_features_full_mastery_candidate",
                        }
                        and offset == 0xDB766
                        and before == bytes.fromhex("E995750100")
                    )
                    allowed_vv3_individual_running_overlay = (
                        owner == "feature:vv3_individual_grant_running_candidate"
                        and prior_owner
                        in {
                            "feature:vv3_enable_origins_exclusive_features",
                            "feature:vv3_enable_origins_exclusive_features_full_mastery_candidate",
                        }
                        and offset == 0xA38C3
                        and before == bytes.fromhex("83FB027525")
                    )
                    allowed_vv3_individual_full_mastery_overlay = (
                        owner
                        == f"feature:{VV3_INDIVIDUAL_FULL_MASTERY_CANDIDATE_ID}"
                        and prior_owner
                        in {
                            "feature:vv3_enable_origins_exclusive_features",
                            "feature:vv3_enable_origins_exclusive_features_full_mastery_candidate",
                        }
                        and offset == 0xA38C3
                        and before == bytes.fromhex("E926010000")
                        and after == bytes.fromhex("E938C72300")
                    )
                    allowed_vv3_full_heal_overlay = (
                        owner == f"feature:{VV3_FULL_HEAL_CANDIDATE_ID}"
                        and prior_owner
                        in {
                            "feature:vv3_enable_origins_exclusive_features",
                            "feature:vv3_enable_origins_exclusive_features_full_mastery_candidate",
                        }
                        and offset == 0xA35EF
                        and before == VV3_FULL_HEAL_HOOK_BEFORE
                    )
                    allowed_vv3_full_heal_cave_overlay = (
                        owner == f"feature:{VV3_FULL_HEAL_CANDIDATE_ID}"
                        and prior_owner
                        in {
                            "feature:vv3_enable_origins_exclusive_features",
                            "feature:vv3_enable_origins_exclusive_features_full_mastery_candidate",
                        }
                        and offset == 0x7B721
                        and before == bytes(VV3_FULL_HEAL_CAVE_LENGTH)
                    )
                    allowed_vv4_full_heal_overlay = _vv4_full_heal_overlay_allowed(
                        feature=feature,
                        current_owner=owner,
                        prior_owner=prior_owner,
                        prior_start=prior_start,
                        prior_end=prior_end,
                        patch_mode=patch_mode,
                        offset=offset,
                        before=before,
                        composed_sha256=vv4_composed_parent_sha256 or "",
                    )
                    # THE TRIBE-DELETE HOOK IS OWNED BY TWO FEATURES.
                    #
                    # Origins writes the per-slot mask files and the parentage
                    # feature writes the logs, so BOTH need the reset: a build
                    # with Origins and no parentage log would otherwise keep
                    # persisting masks with nothing to clean them, and a new
                    # tribe in a reused slot would inherit them. That is the
                    # bleed the reset exists to stop. Found in review.
                    #
                    # They write the SAME five bytes to the SAME offset -- the
                    # call that routes the menu's delete through the reset stub
                    # -- so whichever applies second is a no-op. This is much
                    # narrower than the overlays above: it requires the range
                    # to match exactly AND the replacement bytes to be
                    # identical, so it cannot mask two features disagreeing
                    # about what belongs there.
                    allowed_reset_hook_overlay = (
                        prior_start == offset
                        and prior_end == end
                        and owner in RESET_HOOK_OWNERS.get(build.id, frozenset())
                        and prior_owner in RESET_HOOK_OWNERS.get(build.id, frozenset())
                        and owner != prior_owner
                        and after == data[offset:end]
                    )
                    allowed_atomic_statistics_overlay = (
                        patch.get("_atomic_statistics_overlay") is True
                        and owner
                        == f"feature:{EXPANDED_STATISTICS_FEATURE_IDS.get(build.id, '')}"
                        and prior_owner
                        == f"automatic:expanded-atomic-writer:{build.id}"
                        and prior_start == offset
                        and prior_end == end
                    )
                    allowed_shared_section_header = (
                        prior_owner == "automatic:safety"
                        and prior_start == offset
                        and prior_end == end
                        and SHARED_SECTION_HEADERS.get((build.id, offset))
                        == (before.hex().upper(), after.hex().upper())
                        and after == data[offset:end]
                    )
                    allowed_birth_control_pick_overlay = (
                        prior_owner == "automatic:safety"
                        and prior_start <= offset
                        and end <= prior_end
                        and BIRTH_CONTROL_PICK_OVERLAYS.get((build.id, offset))
                        == (before.hex().upper(), after.hex().upper(), owner)
                    )
                    if (
                        allowed_birth_control_pick_overlay
                        or allowed_vv5_individual_overlay
                        or allowed_vv5_running_overlay
                        or allowed_shared_section_header
                        or allowed_vv3_individual_running_overlay
                        or allowed_vv3_individual_full_mastery_overlay
                        or allowed_vv3_full_heal_overlay
                        or allowed_vv3_full_heal_cave_overlay
                        or allowed_vv4_full_heal_overlay
                        or allowed_atomic_statistics_overlay
                        or allowed_reset_hook_overlay
                    ):
                        continue
                    raise PatcherError(
                        f"Patch overlap between {prior_owner} and {owner} at 0x{offset:X}."
                    )
            if actual != before:
                # THE SECOND OWNER OF A SHARED PATCH SEES ITS OWN BYTES.
                #
                # Origins and the parentage feature both write the tribe-delete
                # stub and its hook, so whichever applies second finds the
                # other's identical payload where it expected the stock bytes.
                # That is the no-op this pair is designed around, not a
                # collision: it is allowed only when the bytes already present
                # are EXACTLY what this patch would write, and only for the two
                # features named for this game.
                already_written = actual == after and (
                    owner in RESET_HOOK_OWNERS.get(build.id, frozenset())
                    or SHARED_SECTION_HEADERS.get((build.id, offset))
                    == (before.hex().upper(), after.hex().upper())
                )
                if not already_written:
                    raise PatcherError(
                        f"Byte guard failed at {patch['offset']}: "
                        f"expected {before.hex().upper()}, found {actual.hex().upper()}"
                    )
            data[offset : offset + len(after)] = after
            applied_ranges.append((offset, end, owner))
            applied.append(
                {
                    "offset": patch["offset"],
                    "before": before.hex().upper(),
                    "after": after.hex().upper(),
                    "purpose": patch["purpose"],
                    "owner": patch.get("_owner", "automatic"),
                    "virtual_address": _virtual_address_for_offset(original_data, offset),
                }
            )
    applied.extend(
        _relocate_expanded_shr_fun_patches(
            build, patch_mode, later_fun_features, data
        )
    )
    task9_post_relocation = _apply_vv5_task9_post_relocation_hook(
        data, build, patch_mode, later_fun_features
    )
    applied.extend(task9_post_relocation)
    for record in task9_post_relocation:
        start = int(record["offset"], 0)
        applied_ranges.append((
            start,
            start + len(bytes.fromhex(record["after"])),
            record["owner"],
        ))
    if not vv3_atomic_core:
        repair_records, repair_ranges = _apply_reviewed_expanded_static_repair(
            data,
            build,
            patch_mode,
            "post_feature_relocation",
            selected_fun_ids,
        )
        applied.extend(repair_records)
        applied_ranges.extend(repair_ranges)
    applied.extend(
        _apply_vv3_expanded_healer_endpoint_repair(data, build, patch_mode)
    )
    applied.extend(
        _apply_vv3_expanded_capacity_corrections(data, build, patch_mode)
    )
    applied.extend(
        _apply_vv3_expanded_detail_roster_layout(
            data, build, patch_mode, selected_fun_ids
        )
    )
    applied.extend(
        _apply_vv3_expanded_chief_candidate_assignment_repair(
            data, build, patch_mode
        )
    )
    population_256_page_offset: int | None = None
    if population_256 is not None:
        population_256_records = _apply_population_256(
            data, build, patch_mode, population_256, fun_patches,
            applied, applied_ranges,
        )
        applied.extend(population_256_records)
        population_256_page_offset = int(population_256_records[-1]["offset"], 0)
    if _fun_patches_override is None and not playtest_disabled_feature_ids:
        applied.append(_allow_4gb_memory(data))
    if applied:
        checksum_offset, _ = _pe_checksum_layout(data)
        checksum = pe_checksum(data)
        struct.pack_into("<I", data, checksum_offset, checksum)
    if vv3_time_warp_atomic_core:
        exact_profile_ids = {
            EXPANDED_VV3_TIME_WARP_CORE_ID,
            EXPANDED_STATISTICS_FEATURE_IDS["vv3"],
        }
        if selected_fun_ids <= exact_profile_ids:
            stage = (
                "statistics_result"
                if EXPANDED_STATISTICS_FEATURE_IDS["vv3"] in selected_fun_ids
                else "atomic_result"
            )
            expected = VV3_EXPANDED_FINAL_TIME_WARP_RESULTS[patch_mode][stage]
            if (
                len(data) != expected["size"]
                or hashlib.sha256(data).hexdigest().upper() != expected["sha256"]
                or bytes(data[checksum_offset : checksum_offset + 4]).hex().upper()
                != expected["checksum"]
            ):
                raise PatcherError(
                    f"VV3 Time Warp {stage} final identity mismatch."
                )
    if any(feature.id == VV3_FULL_HEAL_CANDIDATE_ID for feature in fun_patches):
        expected_rendered = VV3_FULL_HEAL_RENDERED_SHA256.get(patch_mode)
        expected_transition = VV3_FULL_HEAL_CHECKSUM_TRANSITIONS.get(patch_mode)
        if expected_rendered is None or expected_transition is None:
            raise PatcherError("VV3 Full Heal rendered output identity is not certified.")
        if hashlib.sha256(data).hexdigest().upper() != expected_rendered:
            raise PatcherError("VV3 Full Heal rendered output hash is not certified.")
        if candidate_preimage_checksum is None or candidate_preimage_checksum.hex().upper() != VV3_FULL_HEAL_PRE_CANDIDATE_CHECKSUM[patch_mode]:
            raise PatcherError("VV3 Full Heal checksum preimage is not certified.")
        if bytes(data[0x160:0x164]).hex().upper() != expected_transition["after"]:
            raise PatcherError("VV3 Full Heal checksum transition is not certified.")
    if build.id == "vv3" and any(
        feature.id == "vv3_enable_origins_exclusive_features"
        for feature in fun_patches
    ):
        vv3_feature = next(
            feature for feature in fun_patches
            if feature.id == "vv3_enable_origins_exclusive_features"
        )
        vv3_manifest = vv3_feature.raw
        hook = next(
            patch for patch in vv3_manifest.get("patches", [])
            if patch.get("offset") == "0x60C7F"
        )
        hook_offset = int(hook["offset"], 0)
        expected_hook = bytes.fromhex(hook["after"])
        if bytes(data[hook_offset:hook_offset + len(expected_hook)]) != expected_hook:
            raise PatcherError(
                "VV3 Origins output is missing the authoritative village mask hook."
            )
        # Resolve through the same helper that performed the append: stock mode
        # aliases to the collection_progression layout, so indexing layouts by
        # patch_mode here would raise KeyError('stock') on that route.
        layout = _append_layout(vv3_feature, patch_mode)
        if layout is None:
            raise PatcherError(
                "VV3 Origins output has no certified village mask append layout."
            )
        append_offset = int(layout["append_offset"], 0)
        append_length = int(layout["append_length"])
        # 256 Villagers appends its own code page after every other append.
        origins_end = (
            len(data)
            if population_256_page_offset is None
            else population_256_page_offset
        )
        if origins_end != append_offset + append_length:
            raise PatcherError(
                "VV3 Origins output does not contain its complete village mask append."
            )
        # This digest proves Origins' appended page arrived intact.  Hashing the
        # whole tail also froze the trailing zeros Origins never uses, which is
        # a side effect of how the check was written rather than the property it
        # protects, and it made those reserved bytes unusable by any other
        # feature.  When a co-selected feature declares an overlay into them,
        # fingerprint Origins' own region byte for byte and require the
        # remainder to have been zero in the certified page, so an overlay can
        # only ever land in space Origins left empty and can never mask a change
        # to Origins' real content.  With no overlay declared the split point is
        # the end of the page and this is the original whole-tail check.
        certified = _resolve_append_bytes(vv3_feature, layout)
        if (
            len(certified) != append_length
            or hashlib.sha256(certified).hexdigest().upper() != layout["append_sha256"]
        ):
            raise PatcherError(
                "VV3 Origins certified village mask append is not self-consistent."
            )
        reserved_start = append_length
        for feature in fun_patches:
            transaction = feature.raw.get("pe_append_transaction")
            overlays = (
                transaction.get("composition_overlays")
                if isinstance(transaction, dict)
                else None
            )
            overlay = (
                overlays.get("vv3_enable_origins_exclusive_features")
                if isinstance(overlays, dict)
                else None
            )
            if not isinstance(overlay, dict):
                continue
            try:
                start = int(overlay["overlay_offset"], 0) - append_offset
            except (KeyError, TypeError, ValueError) as exc:
                raise PatcherError(
                    "VV3 Origins co-selected overlay geometry is malformed."
                ) from exc
            if not 0 < start < append_length:
                raise PatcherError(
                    "VV3 Origins co-selected overlay falls outside the appended page."
                )
            reserved_start = min(reserved_start, start)
        if any(certified[reserved_start:]):
            raise PatcherError(
                "VV3 Origins co-selected overlay would occupy certified content."
            )
        if (
            hashlib.sha256(data[append_offset : append_offset + reserved_start])
            .hexdigest()
            .upper()
            != hashlib.sha256(certified[:reserved_start]).hexdigest().upper()
        ):
            raise PatcherError(
                "VV3 Origins output village mask append fingerprint is not certified."
            )
    _validate_main_menu_start_over(
        data,
        build.id,
        required=any(
            feature.raw.get("_main_menu_start_over_carrier") for feature in fun_patches
        ),
    )
    return data, applied


def render_vv5_individual_running_parent(
    source: Path | bytes,
    patch_mode: str,
) -> tuple[bytearray, list[dict[str, str]]]:
    """Render the disabled VV5 Running overlay over an authenticated FM parent.

    This deliberately bypasses the public catalog (the candidate is disabled)
    while using the same guarded append resolver and removal identities as the
    production path.  It never accepts stock or Expanded input as a parent.
    """
    if patch_mode != "collection_progression":
        raise PatcherError("VV5 Running supports Collection Progression only.")
    manifest_path = VV5_INDIVIDUAL_RUNNING_CANDIDATE_PATHS["manifest"]
    feature = FunPatch(json.loads(manifest_path.read_text(encoding="utf-8")))
    _validate_vv5_individual_running_candidate(feature, {feature.id}, patch_mode)
    expected = VV5_INDIVIDUAL_RUNNING_PARENT_SHA256[patch_mode]
    source_bytes = bytes(source) if isinstance(source, (bytes, bytearray)) else source.read_bytes()
    if hashlib.sha256(source_bytes).hexdigest().upper() != expected:
        raise PatcherError("VV5 Running requires the exact composed Full Mastery parent bytes.")
    data = bytearray(source_bytes)
    applied = _apply_pe_append_transactions(data, [feature], patch_mode)
    patch = feature.patches[0]
    offset = int(patch["offset"], 0)
    before = _patch_bytes(patch, "before")
    after = _patch_bytes(patch, "after")
    if bytes(data[offset : offset + len(before)]) != before:
        raise PatcherError("VV5 Running composed hook preimage mismatch.")
    data[offset : offset + len(after)] = after
    applied.append({"offset": patch["offset"], "before": before.hex().upper(), "after": after.hex().upper(), "purpose": patch["purpose"], "owner": f"feature:{feature.id}"})
    checksum_offset, _ = _pe_checksum_layout(data)
    struct.pack_into("<I", data, checksum_offset, 0)
    struct.pack_into("<I", data, checksum_offset, pe_checksum(data))
    return data, applied


def remove_vv5_individual_running_parent(
    installed: bytearray,
    patch_mode: str,
) -> list[dict[str, str]]:
    """Remove the VV5 Running overlay and require the exact parent restoration."""
    if patch_mode != "collection_progression":
        raise PatcherError("VV5 Running supports Collection Progression only.")
    feature = FunPatch(json.loads(VV5_INDIVIDUAL_RUNNING_CANDIDATE_PATHS["manifest"].read_text(encoding="utf-8")))
    _validate_vv5_individual_running_candidate(feature, {feature.id}, patch_mode)
    removed = _remove_feature_bytes(installed, feature, patch_mode)
    expected = VV5_INDIVIDUAL_RUNNING_PARENT_SHA256[patch_mode]
    if hashlib.sha256(installed).hexdigest().upper() != expected:
        raise PatcherError("VV5 Running removal did not restore the exact composed parent.")
    return removed


def population_figures(build: Build, patch_mode: str, fun_patch_ids) -> tuple[int, int]:
    """(villager slots, absolute maximum) of a build.  256 Villagers (Experimental) gives 256
    slots, and Collection Progression and Immediate Fixed then reach 256; No Population Increase
    keeps the stock cap (the feature's own description)."""
    variant = get_patch_variant(build, patch_mode)
    slots = variant.get("villager_slots", build.villager_slots)
    maximum = variant.get("absolute_maximum", build.absolute_maximum)
    if POPULATION_256_FEATURE_IDS & set(fun_patch_ids):
        slots = 256
        if patch_mode != "stock":
            maximum = 256
    return slots, maximum


def _result(
    build: Build,
    source: Path,
    patch_mode: str,
    patched: bytearray,
    applied: list[dict[str, str]],
    fun_patches: list[FunPatch],
    output_root: Path | None = None,
) -> dict[str, Any]:
    mode = get_patch_mode(patch_mode)
    variant = get_patch_variant(build, patch_mode)
    villager_slots, absolute_maximum = population_figures(
        build, patch_mode, [patch.id for patch in fun_patches]
    )
    output_name = _output_name(build, patch_mode, fun_patches)
    output_folder = output_folder_for(
        source, build, patch_mode, fun_patches, output_root
    )
    result_sha256 = hashlib.sha256(patched).hexdigest().upper()
    if patch_mode == "stock":
        multiple_birth_saturation = (
            "stock multiple-birth behavior and progression are preserved; automatic physical-capacity safety reduces multiples only when required to fit the remaining villager slots"
        )
        island_event_capacity = (
            "stock population-adding Island Event behavior and progression are preserved; automatic physical-capacity safety blocks or reduces arrivals only as required to fit the remaining villager slots"
        )
    else:
        multiple_birth_saturation = (
            "multiples are reduced only when required to fit the remaining villager slots"
        )
        island_event_capacity = (
            "population-adding Island Events are blocked or reduced only as required to fit the remaining physical villager slots"
        )
    return {
        "game": build.title,
        "source": str(source.resolve()),
        "patch_mode": mode.id,
        "patch_mode_name": mode.name,
        "output_name": output_name,
        "output_folder": str(output_folder),
        "output_path": str(output_folder / output_name),
        "fun_patches": [patch.id for patch in fun_patches],
        "fun_patch_names": [patch.name for patch in fun_patches],
        "playtest_only": any(
            patch.raw.get("playtest_only") is True for patch in fun_patches
        ),
        "playtest_status": next(
            (
                patch.raw.get("playtest_status")
                for patch in fun_patches
                if patch.raw.get("playtest_only") is True
            ),
            None,
        ),
        "absolute_maximum": absolute_maximum,
        "villager_slots": villager_slots,
        "experimental_expanded_records": variant.get("expanded_records", False),
        "save_compatibility": (
            "expanded experimental layout with guarded stock-layout import in the modified executable's separate save folder"
            if variant.get("expanded_records", False)
            else "stock save layout"
        ),
        "population_increase": variant.get("population_increase", True),
        "multiple_birth_saturation": multiple_birth_saturation,
        "island_event_capacity": island_event_capacity,
        "bonuses_affect_maximum": variant["bonuses_affect_maximum"],
        "patches": applied,
        "expanded_static_repairs": _expanded_static_repair_summary(
            applied, result_sha256
        ),
        "expanded_atomic_writers": _expanded_atomic_writer_summary(
            applied, result_sha256
        ),
        "result_sha256": result_sha256,
        # 0.1-10x Tech Cost's multiplier, its own value (only when the row is in the build).
        **({"tech_cost_multiplier": tech_cost_multiplier_applied(applied)}
           if tech_cost_multiplier_applied(applied) else {}),
        # Hungrier Villagers' multiplier, likewise.
        **({"meal_multiplier": meal_multiplier_applied(applied)}
           if meal_multiplier_applied(applied) else {}),
        # 0.1-10x Sickness's multiplier, likewise.
        **({"sickness_multiplier": sickness_multiplier_applied(applied)}
           if sickness_multiplier_applied(applied) else {}),
        # Louder Wind Flutes' multiplier, written beside its companion (only when the row is in the build).
        **({"louder_flutes_multiplier": _louder_flutes_multiplier}
           if any(patch.id.endswith("_louder_wind_flutes") for patch in fun_patches) else {}),
        # More Frequent Island Events' multiplier, likewise.
        **({"island_frequency_multiplier": _island_frequency_multiplier}
           if any(patch.id.endswith("_more_frequent_island_events") for patch in fun_patches) else {}),
        # The 0.1x-10x sliders' numbers, each only when its row is in the build.
        **_runtime_sliders_in(fun_patches),
        # Heathen Tribe Expansion and Evolution's sliders and options, when that row is in the build.
        **(_heathen_evolution_in(fun_patches) or {}),
        # Adjustable Max Divine Energy's slider, when that row is in the build.
        **_max_divine_energy_in(fun_patches),
        # The AI 4K Filter's fit (bars or stretch), when its row is in the build.
        **_sharp_picture_in(fun_patches),
        # Skin Tones' preferred skin tone, when that row is in the build.
        **(_skin_tone_preferred_in(fun_patches) or {}),
    }


def _reject_vv5_running_unsupported_mode(
    patch_mode: str, fun_patch_ids: tuple[str, ...] | list[str]
) -> None:
    """Reject VV5 Running before any source/catalog/filesystem work."""
    if patch_mode != "collection_progression" and any(
        str(patch_id) == "vv5_individual_grant_running_candidate"
        for patch_id in fun_patch_ids
    ):
        raise PatcherError(
            "VV5 individual Grant Running supports Collection Progression only; "
            "Immediate and Expanded are fail-closed before input access."
        )


def _validate_playtest_output_request(
    *,
    fun_patch_ids: tuple[str, ...] | list[str],
    playtest_disabled_feature_ids: tuple[str, ...] | list[str],
    output_root: Path | None,
    playtest_output_root: Path | None,
    copy_saves: bool = False,
    replace_modded_saves: bool = False,
    save_root: Path | None = None,
) -> None:
    """Keep mixed catalog/withdrawn selections in a separate save-free root."""
    feature_ids = tuple(playtest_disabled_feature_ids)
    time_warp_ids = frozenset(EXPANDED_TIME_WARP_IDS.values())
    selected_time_warp_ids = tuple(
        feature_id for feature_id in feature_ids if feature_id in time_warp_ids
    )
    if selected_time_warp_ids:
        if len(feature_ids) != 1 or len(selected_time_warp_ids) != 1:
            raise PatcherError(
                "Expanded Time Warp playtests require exactly one hidden Time Warp feature ID."
            )
        if playtest_output_root is None:
            raise PatcherError(
                "Expanded Time Warp playtests require --playtest-output-root."
            )
        if output_root is not None:
            raise PatcherError(
                "Expanded Time Warp playtests cannot use --output-root."
            )
        if not Path(playtest_output_root).expanduser().is_absolute():
            raise PatcherError("--playtest-output-root must be an absolute path.")
    if playtest_output_root is not None:
        if not feature_ids:
            raise PatcherError(
                "--playtest-output-root requires --playtest-disabled-feature."
            )
        if output_root is not None:
            raise PatcherError(
                "--playtest-output-root cannot be combined with --output-root."
            )
        if not Path(playtest_output_root).expanduser().is_absolute():
            raise PatcherError("--playtest-output-root must be an absolute path.")
    elif feature_ids and fun_patch_ids:
        raise PatcherError(
            "Playtest-disabled features cannot be combined with catalog fun patches "
            "without a distinct explicit playtest output root."
        )
    elif feature_ids and output_root is None:
        raise PatcherError("Playtest-disabled features require an explicit output root.")
    if feature_ids and (copy_saves or replace_modded_saves or save_root is not None):
        raise PatcherError(
            "Playtest-disabled features cannot copy or replace saves or use a save root."
        )


def _validate_playtest_feature_channels(
    fun_patch_ids: tuple[str, ...] | list[str],
    playtest_disabled_feature_ids: tuple[str, ...] | list[str],
) -> None:
    """Keep hidden Time Warp IDs out of the ordinary API selection channel."""
    time_warp_ids = frozenset(EXPANDED_TIME_WARP_IDS.values())
    ordinary = set(fun_patch_ids) & time_warp_ids
    hidden = set(playtest_disabled_feature_ids) & time_warp_ids
    overlap = ordinary & hidden
    if overlap:
        raise PatcherError(
            "Expanded Time Warp cannot be selected through both normal and hidden "
            "playtest arguments."
        )
    if ordinary:
        raise PatcherError(
            "Expanded Time Warp is unavailable through normal fun-patch selection; "
            "use exactly one hidden playtest feature argument."
        )


def _validate_single_playtest_patch_mode(
    patch_mode: str,
    *,
    playtest_disabled_feature_ids: tuple[str, ...] | list[str],
    output_root: Path | None,
    playtest_output_root: Path | None,
    copy_saves: bool = False,
    replace_modded_saves: bool = False,
    save_root: Path | None = None,
) -> None:
    """Keep the public gate closed except for one exact Time Warp playtest."""
    if not isinstance(patch_mode, str) or patch_mode not in _PUBLIC_PATCH_MODES:
        raise PatcherError(f"Unknown patch mode: {patch_mode}")


def dry_run(
    source: Path,
    patch_mode: str = DEFAULT_PATCH_MODE,
    fun_patch_ids: tuple[str, ...] | list[str] = (),
    output_root: Path | None = None,
    playtest_disabled_feature_ids: tuple[str, ...] | list[str] = (),
    *,
    playtest_output_root: Path | None = None,
    check_logs_automatically: bool = True,
    tech_cost_multiplier: int = TECH_COST_MULTIPLIER_DEFAULT,
    meal_multiplier: int = MEAL_MULTIPLIER_DEFAULT,
    sickness_multiplier: int = SICKNESS_MULTIPLIER_DEFAULT,
) -> dict[str, Any]:
    _reject_vv5_running_unsupported_mode(patch_mode, fun_patch_ids)
    _validate_playtest_feature_channels(
        fun_patch_ids, playtest_disabled_feature_ids
    )
    _validate_playtest_output_request(
        fun_patch_ids=fun_patch_ids,
        playtest_disabled_feature_ids=playtest_disabled_feature_ids,
        output_root=output_root,
        playtest_output_root=playtest_output_root,
    )
    _validate_single_playtest_patch_mode(
        patch_mode,
        playtest_disabled_feature_ids=playtest_disabled_feature_ids,
        output_root=output_root,
        playtest_output_root=playtest_output_root,
    )
    build = identify(source)
    fun_patches = _selected_fun_patches(build, fun_patch_ids)
    fun_patches.extend(
        _selected_playtest_disabled_fun_patches(
            build, playtest_disabled_feature_ids, patch_mode
        )
    )
    patched, applied = render_patched_bytes(
        source,
        build,
        patch_mode,
        fun_patch_ids,
        playtest_disabled_feature_ids=playtest_disabled_feature_ids,
        playtest_output_root=playtest_output_root,
    )
    fun_patches = _attach_automatic_companions(build.id, fun_patches)
    _finalize_published_bytes(patched, build, fun_patches, applied,
                              check_logs_automatically=check_logs_automatically,
                              tech_cost_multiplier=tech_cost_multiplier,
                              meal_multiplier=meal_multiplier,
                              sickness_multiplier=sickness_multiplier)
    return _result(
        build,
        source,
        patch_mode,
        patched,
        applied,
        fun_patches,
        playtest_output_root if playtest_output_root is not None else output_root,
    )


def dry_run_all(
    sources: dict[str, Path],
    patch_mode: str = DEFAULT_PATCH_MODE,
    fun_patch_ids: tuple[str, ...] | list[str] = (),
    output_root: Path | None = None,
    *,
    check_logs_automatically: bool = True,
    tech_cost_multiplier: int = TECH_COST_MULTIPLIER_DEFAULT,
    meal_multiplier: int = MEAL_MULTIPLIER_DEFAULT,
    sickness_multiplier: int = SICKNESS_MULTIPLIER_DEFAULT,
) -> list[dict[str, Any]]:
    _validate_public_patch_mode(patch_mode)
    _reject_vv5_running_unsupported_mode(patch_mode, fun_patch_ids)
    validated = validate_all_sources(sources)
    results = []
    for build, source in validated:
        selected_ids = [
            patch_id
            for patch_id in fun_patch_ids
            if get_fun_patch(patch_id).game_id == build.id
        ]
        fun_patches = _selected_fun_patches(build, selected_ids)
        patched, applied = render_patched_bytes(source, build, patch_mode, selected_ids)
        fun_patches = _attach_automatic_companions(build.id, fun_patches)
        _finalize_published_bytes(patched, build, fun_patches, applied,
                                  check_logs_automatically=check_logs_automatically,
                                  tech_cost_multiplier=tech_cost_multiplier,
                                  meal_multiplier=meal_multiplier,
                                  sickness_multiplier=sickness_multiplier)
        results.append(
            _result(
                build,
                source,
                patch_mode,
                patched,
                applied,
                fun_patches,
                output_root,
            )
        )
    return results


def _log_data(
    build: Build,
    source: Path,
    output: Path,
    patch_mode: str,
    output_hash: str,
    applied: list[dict[str, str]],
    fun_patches: list[FunPatch],
) -> dict[str, Any]:
    mode = get_patch_mode(patch_mode)
    variant = get_patch_variant(build, patch_mode)
    villager_slots, absolute_maximum = population_figures(
        build, patch_mode, [patch.id for patch in fun_patches]
    )
    if patch_mode == "stock":
        multiple_birth_saturation = (
            "stock multiple-birth behavior and progression are preserved; automatic physical-capacity safety reduces multiples only when required to fit the remaining villager slots"
        )
        island_event_capacity = (
            "stock population-adding Island Event behavior and progression are preserved; automatic physical-capacity safety blocks or reduces arrivals only as required to fit the remaining villager slots"
        )
    else:
        multiple_birth_saturation = (
            "multiples are reduced only when required to fit the remaining villager slots"
        )
        island_event_capacity = (
            "population-adding Island Events are blocked or reduced only as required to fit the remaining physical villager slots"
        )
    return {
        "patcher": "Virtual Villagers Fun Patcher",
        "patch": mode.name,
        "patch_mode": mode.id,
        "patch_mode_name": mode.name,
        "fun_patches": [patch.id for patch in fun_patches],
        "fun_patch_names": [patch.name for patch in fun_patches],
        "playtest_only": any(
            patch.raw.get("playtest_only") is True for patch in fun_patches
        ),
        "playtest_status": next(
            (
                patch.raw.get("playtest_status")
                for patch in fun_patches
                if patch.raw.get("playtest_only") is True
            ),
            None,
        ),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "game": build.title,
        "absolute_maximum": absolute_maximum,
        "villager_slots": villager_slots,
        "experimental_expanded_records": variant.get("expanded_records", False),
        "save_compatibility": (
            "expanded experimental layout with guarded stock-layout import in the modified executable's separate save folder"
            if variant.get("expanded_records", False)
            else "stock save layout"
        ),
        "population_increase": variant.get("population_increase", True),
        "multiple_birth_saturation": multiple_birth_saturation,
        "island_event_capacity": island_event_capacity,
        "bonuses_affect_maximum": variant["bonuses_affect_maximum"],
        "source_path": str(source.resolve()),
        "source_sha256": build.sha256,
        "output_path": str(output),
        "output_sha256": output_hash,
        "expanded_static_repairs": _expanded_static_repair_summary(
            applied, output_hash
        ),
        "expanded_atomic_writers": _expanded_atomic_writer_summary(
            applied, output_hash
        ),
        "patches": applied,
        # 0.1-10x Tech Cost's multiplier, its own value (only when the row is in the build).
        **({"tech_cost_multiplier": tech_cost_multiplier_applied(applied)}
           if tech_cost_multiplier_applied(applied) else {}),
        # Hungrier Villagers' multiplier, likewise.
        **({"meal_multiplier": meal_multiplier_applied(applied)}
           if meal_multiplier_applied(applied) else {}),
        # 0.1-10x Sickness's multiplier, likewise.
        **({"sickness_multiplier": sickness_multiplier_applied(applied)}
           if sickness_multiplier_applied(applied) else {}),
        # Louder Wind Flutes' multiplier, written beside its companion (only when the row is in the build).
        **({"louder_flutes_multiplier": _louder_flutes_multiplier}
           if any(patch.id.endswith("_louder_wind_flutes") for patch in fun_patches) else {}),
        # More Frequent Island Events' multiplier, likewise.
        **({"island_frequency_multiplier": _island_frequency_multiplier}
           if any(patch.id.endswith("_more_frequent_island_events") for patch in fun_patches) else {}),
        # The 0.1x-10x sliders' numbers, each only when its row is in the build.
        **_runtime_sliders_in(fun_patches),
        # Heathen Tribe Expansion and Evolution's sliders and options, when that row is in the build.
        **(_heathen_evolution_in(fun_patches) or {}),
        # Adjustable Max Divine Energy's slider, when that row is in the build.
        **_max_divine_energy_in(fun_patches),
        # The AI 4K Filter's fit (bars or stretch), when its row is in the build.
        **_sharp_picture_in(fun_patches),
        # Skin Tones' preferred skin tone, when that row is in the build.
        **(_skin_tone_preferred_in(fun_patches) or {}),
    }


def _real_path(path: Path) -> Path:
    """`path` with every link resolved (realpath on its long form), as an ordinary path."""
    return Path(patcher_files.plain_path(os.path.realpath(patcher_files.long_path(path))))


def _real_folder(path: Path) -> str:
    """`path` with every link resolved, for a case-insensitive comparison."""
    return os.path.normcase(os.fspath(_real_path(path))).rstrip("\\/")


def _inside_or_same(path: str, folder: str) -> bool:
    return path == folder or path.startswith(folder + os.sep)


def _refuse_looping_links(source_folder: Path) -> None:
    """The game folder is copied THROUGH its links (a junction or symbolic link is copied as the folder it points
    to), but never through one that points back at a folder the copy is already inside -- the game folder itself,
    a folder holding it, or (inside a linked folder) the linked folder or one holding it: copying that would never
    end.  The links are found without following any (vv_long_paths.links), and each linked folder is checked the
    same way before it is counted on, so this check cannot loop itself."""

    def check(folder: Path, inside: list[str]) -> None:
        for link in vv_long_paths.links(folder):
            target = _real_path(link)
            real = _real_folder(link)
            if any(_inside_or_same(place, real) for place in inside + [_real_folder(link.parent)]):
                raise PatcherError(
                    f"The game folder could not be copied: {link} is a link (a junction or symbolic link) to "
                    f"{target}, a folder the copy would already be inside, so the copy would never end. Nothing "
                    "was copied. Remove that link and patch again (removing a link does not delete what it "
                    "points to)."
                )
            check(target, inside + [real])

    check(Path(source_folder), [_real_folder(Path(source_folder))])


def _copy_game_folder_direct(
    source_folder: Path,
    destination: Path,
    overwrite: bool,
    output_root: Path | None = None,
) -> None:
    source_resolved = source_folder.resolve()
    destination_resolved = destination.resolve()
    expected_parent = (
        Path(output_root).expanduser().resolve()
        if output_root is not None
        else source_resolved.parent
    )
    if destination_resolved.parent != expected_parent:
        raise PatcherError(
            "Internal safety check failed: output is outside the selected output folder"
        )
    if destination_resolved == source_resolved:
        raise PatcherError(
            "Internal safety check failed: output would replace the original folder"
        )
    try:
        expected_parent.relative_to(source_resolved)
    except ValueError:
        pass
    else:
        raise PatcherError(
            "Internal safety check failed: output folder cannot be inside the original game folder"
        )
    # A link inside the game folder is copied through, but never one back to it.
    _refuse_looping_links(source_folder)
    existed = destination.exists()
    if existed and not overwrite:
        raise PatcherError(f"Modified game folder already exists: {destination}")
    # Copied and checked through long_path: a file deep in the copy (the
    # player's own, or a patcher log) never fails for its length.
    long_source = patcher_files.long_path(source_folder)
    long_destination = patcher_files.long_path(destination)
    try:
        expected_parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            long_source,
            long_destination,
            copy_function=shutil.copy2,
            dirs_exist_ok=overwrite,
        )
        for source_path in long_source.rglob("*"):
            if not source_path.is_file():
                continue
            copied_path = long_destination / source_path.relative_to(long_source)
            if (
                not copied_path.is_file()
                or copied_path.stat().st_size != source_path.stat().st_size
                or sha256(copied_path) != sha256(source_path)
            ):
                raise PatcherError(
                    "Verification failed while copying the complete game folder: "
                    f"{source_folder}"
                )
    except Exception:
        if not existed and destination.exists():
            shutil.rmtree(long_destination, ignore_errors=True)
        raise


def _copy_companion_files(
    output_folder: Path, fun_patches: list[FunPatch]
) -> list[dict[str, str]]:
    copied: list[dict[str, str]] = []
    root = ROOT.resolve()
    for feature in fun_patches:
        for item in feature.raw.get("companion_files", []):
            source, generated_temp = _vv4_generated_companion_path(item)
            try:
                source.relative_to(root)
            except ValueError as exc:
                if generated_temp is None:
                    raise PatcherError(
                        f"Companion file escapes the patcher folder: {source}"
                    ) from exc
            try:
                destination_name = _safe_companion_destination(item["destination"])
                if not source.is_file():
                    raise PatcherError(f"Required companion file is missing: {source}")
                expected_hash = item["sha256"].upper()
                if sha256(source) != expected_hash:
                    raise PatcherError(f"Companion file hash mismatch: {source.name}")
                preimage_hash = str(item.get("preimage_sha256", "")).upper() or None
                # Written through long_path; the record keeps the plain path.
                recorded = output_folder / destination_name
                destination = patcher_files.long_path(recorded)
                # Idempotent re-apply: if the destination is already the exact
                # patched file, there is nothing to do.  This lets the patch be
                # re-applied over an already-patched game without tripping the
                # preimage guard, while a foreign/localized file (neither the
                # base nor the patched file) is still refused rather than
                # silently clobbered.
                already_applied = (
                    destination.is_file() and sha256(destination) == expected_hash
                )
                if not already_applied:
                    if preimage_hash and (
                        not destination.is_file()
                        or sha256(destination) != preimage_hash
                    ):
                        raise PatcherError(
                            f"Companion replacement preimage mismatch: {recorded}"
                        )
                    _atomic_companion_replace(
                        source,
                        destination,
                        source_hash=expected_hash,
                        preimage_hash=preimage_hash,
                        feature_id=feature.id,
                    )
                copied.append(
                    {
                        "feature": feature.id,
                        "path": str(recorded),
                        "sha256": expected_hash,
                        **({"preimage_sha256": preimage_hash, "restore_sha256": str(item["restore_sha256"]).upper()} if preimage_hash else {}),
                    }
                )
            finally:
                if generated_temp is not None:
                    generated_temp.cleanup()
    _write_unicode_font_choice(output_folder, fun_patches)
    _write_save_folder_choice(output_folder, fun_patches)
    _write_louder_flutes_choice(output_folder, fun_patches)
    _write_island_frequency_choice(output_folder, fun_patches)
    _write_runtime_slider_choices(output_folder, fun_patches)
    _write_heathen_evolution_choices(output_folder, fun_patches)
    _write_max_divine_energy_choice(output_folder, fun_patches)
    _write_sharp_picture_choice(output_folder, fun_patches)
    _write_skin_tone_choice(output_folder, fun_patches)
    _write_player_events(output_folder, fun_patches)
    _write_village_solidarity_choice(output_folder, fun_patches)
    _write_skin_tone_sheets(output_folder, fun_patches)
    _write_sharp_picture_hd_art(output_folder, fun_patches)
    return copied


# What the last patch did about each game's skin tone sheets: game -> a line of plain words.
SKIN_TONE_REPORTS: dict[int, str] = {}
# Warnings a patch finished with (Codex on #900: a failure must not be silent): each is put into that patch's log
# ("warnings"), printed by the command line and shown by the window when the patch is done.  clear_patch_warnings()
# before a patch (or a batch), patch_warnings() after it.
PATCH_WARNINGS: list[str] = []


def clear_patch_warnings() -> None:
    PATCH_WARNINGS.clear()


def patch_warnings() -> list[str]:
    """The warnings of the patches since clear_patch_warnings(), in order."""
    return list(PATCH_WARNINGS)


def skin_tone_failure_warning(reason) -> str:
    return (f"Skin Tones: the tone pictures could not be made ({reason}); the game will show its own skin.")


# Skin Tones' "Preferred skin tone" (the row's Settings window; the owner, 2026-11-28): "No preference" (0) or a tone
# 1..10 that 4 in 5 randomly made villagers get (src/vv_skin_tones.py random_tone; babies always inherit).  Written
# beside "VVFP Skin Tones.dll" as "VVFP Skin Tones.txt" ("0".."10"), read by the companion at start (missing or
# unreadable: no preference).  The window's choice and the command line's --skin-tone-preferred set it.
SKIN_TONES_DLL = "VVFP Skin Tones.dll"
SKIN_TONE_PREFERRED_DEFAULT = 0
_skin_tone_preferred = SKIN_TONE_PREFERRED_DEFAULT


def set_skin_tone_preferred(tone) -> int:
    """Choose Skin Tones' preferred skin tone for the next patch: 0 for no preference, else a tone 1 to 10."""
    global _skin_tone_preferred
    import vv_skin_tones
    if tone != 0 and not vv_skin_tones.is_tone(tone):
        raise PatcherError(f"Skin Tones: the preferred skin tone must be 0 (no preference), a tone from 1 to "
                           f"{vv_skin_tones.TONE_COUNT} or {vv_skin_tones.TONE_GAMES_OWN} (Default/Base Game), not "
                           f"{tone!r}. Nothing was written.")
    _skin_tone_preferred = tone
    return tone


# Skin Tones' Random Inheritance (the row's Settings window; the owner, 2026-12-04): the chance, 0..100, that a newborn
# gets any of the eleven tones instead of the head rule; 0 is off.  Written beside "VVFP Skin Tones.dll" as
# "VVFP Skin Tones Random Inheritance.txt".  Players' default: off; Owner's Defaults: on at 50.
SKIN_TONE_RANDOM_DEFAULT = 0
_skin_tone_random_percent = SKIN_TONE_RANDOM_DEFAULT


def set_skin_tone_random_percent(percent) -> int:
    """Choose Random Inheritance's chance for the next patch: 0 (off) to 100."""
    global _skin_tone_random_percent
    if isinstance(percent, bool) or not isinstance(percent, int) or not 0 <= percent <= 100:
        raise PatcherError(f"Skin Tones: the chance of a random skin tone must be 0 to 100, not {percent!r}. "
                           "Nothing was written.")
    _skin_tone_random_percent = percent
    return percent


def skin_tone_random_percent() -> int:
    return _skin_tone_random_percent


# Skin Tones' Twins and triplets sliders (the row's Settings window; the owner, 2026-12-08): the weights of Same tone,
# Each inherits from the parents and Each random, 0..100 in steps of 5; each multiple birth rolls one of them for all
# its extra babies (src/vv_skin_tones.py twins_outcome).  Written beside "VVFP Skin Tones.dll" as
# "VVFP Skin Tones Twins.txt".  Players' default: 100 0 0 (the rule before); Owner's Defaults: 100 100 100.
SKIN_TONE_TWINS_DEFAULT = (100, 0, 0)
_skin_tone_twins = SKIN_TONE_TWINS_DEFAULT


def set_skin_tone_twins(weights) -> tuple[int, int, int]:
    """Choose the Twins and triplets sliders for the next patch: (same, inherit, random), each 0 to 100 in steps
    of 5."""
    global _skin_tone_twins
    import vv_skin_tones
    if not vv_skin_tones.twins_weights_ok(weights):
        raise PatcherError(f"Skin Tones: the Twins and triplets sliders must be three numbers from 0 to 100 in steps "
                           f"of {vv_skin_tones.TWINS_STEP}, not {weights!r}. Nothing was written.")
    _skin_tone_twins = tuple(weights)
    return _skin_tone_twins


def skin_tone_twins() -> tuple[int, int, int]:
    """The Twins and triplets sliders the next patch writes (set_skin_tone_twins)."""
    return _skin_tone_twins


def skin_tone_preferred() -> int:
    """The preferred skin tone the next patch writes (set_skin_tone_preferred): 0 none, else 1 to 10."""
    return _skin_tone_preferred


def _skin_tone_preferred_in(fun_patches: list[FunPatch]) -> dict | None:
    """The preferred skin tone for the patch log, when a Skin Tones row is in the build."""
    if not any(patch.id.endswith("_skin_tones") for patch in fun_patches):
        return None
    return {"skin_tone_preferred": _skin_tone_preferred, "skin_tone_random_percent": _skin_tone_random_percent,
            "skin_tone_twins": list(_skin_tone_twins)}


def _write_skin_tone_choice(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    """The preferred skin tone beside "VVFP Skin Tones.dll", when the build ships a Skin Tones row."""
    import vv_skin_tones
    for feature in fun_patches:
        if not feature.id.endswith("_skin_tones"):
            continue
        for item in feature.raw.get("companion_files", []):
            if item.get("destination") != SKIN_TONES_DLL:
                continue
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            dll.parent.mkdir(parents=True, exist_ok=True)
            (dll.parent / vv_skin_tones.CHOICE_FILE).write_text(vv_skin_tones.choice_text(_skin_tone_preferred),
                                                                 encoding="ascii", newline="\n")
            (dll.parent / vv_skin_tones.RANDOM_FILE).write_text(vv_skin_tones.random_text(_skin_tone_random_percent),
                                                                encoding="ascii", newline="\n")
            (dll.parent / vv_skin_tones.TWINS_FILE).write_text(vv_skin_tones.twins_text(_skin_tone_twins),
                                                               encoding="ascii", newline="\n")


def _write_skin_tone_sheets(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    """Skin Tones (src/vv_skin_tone_art.py): with a game's Skin Tones row installed, each tone's copy of the head and
    body sheets made in the patched game's Images folder, from the pictures there (never shipped art; a second patch
    finds them made and is quick).  Without the row, any such copies the folder was copied with are taken out.  A
    failure leaves the copies out -- the game then draws its own art -- and is reported; it never fails a patch."""
    ids = {feature.id for feature in fun_patches}
    game = next((n for n in range(1, 6) if any(f.id.startswith(f"vv{n}_") for f in fun_patches)), None)
    images = output_folder / "Images"
    try:
        import vv_skin_tone_art
        wanted = next((n for n in range(1, 6) if f"vv{n}_skin_tones" in ids), None)
        if wanted is None:
            if images.is_dir() and vv_skin_tone_art.remove(images) and game is not None:
                SKIN_TONE_REPORTS[game] = "The skin tone pictures were taken out: Skin Tones is not ticked."
            return
        made = vv_skin_tone_art.install(wanted, images)
        SKIN_TONE_REPORTS[wanted] = (f"Made {len(made)} skin tone pictures in the patched game's Images folder."
                                     if made else "The skin tone pictures were already made.")
    except Exception as exc:                          # noqa: BLE001 -- never fail a patch over the tone pictures
        try:
            import vv_skin_tone_art
            vv_skin_tone_art.remove(images)
        except Exception:                             # noqa: BLE001
            pass
        SKIN_TONE_REPORTS[wanted if "wanted" in locals() and wanted else game or 0] = (
            f"The skin tone pictures could not be made ({exc}); villagers are drawn with the game's own art.")
        PATCH_WARNINGS.append(skin_tone_failure_warning(exc))


def _write_player_events(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    """Player Events (src/vv_player_events.py): with the game's Isola Grand Event Collection row installed, the
    player's own event and piece files compiled into its "Events" folder.  A bad file or line is
    left out and reported (vv_player_events.LAST_REPORTS, the GUI's dialog); nothing here can fail the patch."""
    import vv_player_events
    for feature in fun_patches:
        game = next((n for n in range(1, 6) if feature.id == f"vv{n}_isola_grand_event_collection"), None)
        if game is None:
            continue
        try:
            report = vv_player_events.install(game, output_folder)
        except Exception as exc:                      # noqa: BLE001 -- never fail a patch over a player's file
            report = vv_player_events.InstallReport(skipped=[f"Player Events were left out: {exc}"])
        vv_player_events.LAST_REPORTS[game] = report


# Use Unicode Font (overrides in-game fonts): the typeface the game draws its text in, written beside
# "VVFP Unicode Font.dll" (which reads its first line, UTF-8; Segoe UI when the file is missing).  The window's
# Unicode Font box and the command line's --unicode-font set it; Segoe UI unless chosen.
UNICODE_FONT_CHOICE_FILE = "VVFP Unicode Font.txt"
UNICODE_FONT_DEFAULT_FACE = "Segoe UI"
_unicode_font_face = UNICODE_FONT_DEFAULT_FACE


def set_unicode_font_face(face: str | None) -> str:
    """Choose the typeface Use Unicode Font draws with (a font family name; blank = Segoe UI)."""
    global _unicode_font_face
    text = (face or "").strip()
    if any(ch in text for ch in "\r\n\t\0") or len(text) > 63:
        raise PatcherError(f"Not a typeface name: {face!r}")
    _unicode_font_face = text or UNICODE_FONT_DEFAULT_FACE
    return _unicode_font_face


# A font FILE (.ttf / .otf / .ttc) chosen in the Tools tab's Unicode Font window: copied into a "Unicode Font" folder
# beside the companion and named on the second line of "VVFP Unicode Font.txt"; the companion loads it for the game
# only (AddFontResourceExW with FR_PRIVATE), never installing it in Windows.
UNICODE_FONT_FILE_FOLDER = "Unicode Font"
UNICODE_FONT_FILE_SUFFIXES = (".ttf", ".otf", ".ttc")
_unicode_font_file: Path | None = None


def set_unicode_font_file(path: str | Path | None) -> Path | None:
    """Choose a font file for Use Unicode Font (None or blank: an installed face only).  The face name is the
    file's own family (set_unicode_font_face is told it too)."""
    global _unicode_font_file
    if path is None or str(path).strip() == "":
        _unicode_font_file = None
        return None
    candidate = Path(str(path).strip())
    if candidate.suffix.lower() not in UNICODE_FONT_FILE_SUFFIXES:
        raise PatcherError(f"Not a .ttf, .otf or .ttc font file: {candidate.name}")
    try:
        data = candidate.read_bytes()
    except OSError as exc:
        raise PatcherError(f"The font file cannot be read: {exc}") from exc
    from vv_font_glyphs import ttf_family
    family = ttf_family(data)
    if not family:
        raise PatcherError(f"{candidate.name} is not a font file Windows can use.")
    set_unicode_font_face(family)
    _unicode_font_file = candidate
    return candidate


def unicode_font_file() -> Path | None:
    return _unicode_font_file


def unicode_font_face() -> str:
    """The typeface Use Unicode Font draws with now (set_unicode_font_face)."""
    return _unicode_font_face


def _font_file_name_for_companion(path: Path) -> str:
    """The name the font file is copied under: its own when plain ASCII and short, else a neutral one."""
    name = path.name
    if not name.isascii():
        name = "font" + path.suffix.lower()
    if any(ch in name for ch in "\\/:*?\"<>|") or len(name) > 100:
        name = "font" + path.suffix.lower()
    return name


def _write_unicode_font_choice(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    for feature in fun_patches:
        if not feature.id.endswith("_unicode_font"):
            continue
        for item in feature.raw.get("companion_files", []):
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            dll.parent.mkdir(parents=True, exist_ok=True)
            lines = _unicode_font_face + "\n"
            if _unicode_font_file is not None and _unicode_font_file.is_file():
                name = _font_file_name_for_companion(_unicode_font_file)
                folder = dll.parent / UNICODE_FONT_FILE_FOLDER
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / name
                if not target.exists() or target.read_bytes() != _unicode_font_file.read_bytes():
                    temporary = target.with_name(target.name + ".tmp")
                    temporary.write_bytes(_unicode_font_file.read_bytes())
                    os.replace(temporary, target)
                lines += name + "\n"
            (dll.parent / UNICODE_FONT_CHOICE_FILE).write_text(lines, encoding="utf-8")


# Louder Wind Flutes (The Tree of Life): how many times louder the wind flutes are, the patcher window's slider (the
# owner, 2026-11-15: "an option to control how loud the wind flutes are", a 2x-100x slider like the Classic VV
# Difficulty ones, 5 unless moved; 2026-11-17: down to 0.1 too, quieter than normal below 1).  Written beside "VVFP
# VV4 Louder Flutes.dll" as one number of at most one decimal place (ASCII, "5", "0.5"), which the companion reads at
# start (0.1 to 10; a missing or unreadable file is 5).  The window's slider and the command line's
# --louder-flutes-multiplier set it.
LOUDER_FLUTES_CHOICE_FILE = "VVFP VV4 Louder Flutes.txt"
LOUDER_FLUTES_MULTIPLIER_DEFAULT = 5
LOUDER_FLUTES_MULTIPLIER_RANGE = MultiplierRange(10)
_louder_flutes_multiplier = LOUDER_FLUTES_MULTIPLIER_DEFAULT


def validate_louder_flutes_multiplier(multiplier) -> int | float:
    """Louder Wind Flutes' multiplier as a number 0.1 to 10 (one decimal place), or a PatcherError."""
    return validate_multiplier("Louder Wind Flutes", multiplier, LOUDER_FLUTES_MULTIPLIER_RANGE)


def set_louder_flutes_multiplier(multiplier) -> int | float:
    """Choose how many times louder Louder Wind Flutes makes the flutes (0.1 to 10) for the next patch."""
    global _louder_flutes_multiplier
    _louder_flutes_multiplier = validate_louder_flutes_multiplier(multiplier)
    return _louder_flutes_multiplier


def louder_flutes_multiplier() -> int:
    """The multiplier Louder Wind Flutes is written with now (set_louder_flutes_multiplier)."""
    return _louder_flutes_multiplier


def _write_louder_flutes_choice(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    for feature in fun_patches:
        if not feature.id.endswith("_louder_wind_flutes"):
            continue
        for item in feature.raw.get("companion_files", []):
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            dll.parent.mkdir(parents=True, exist_ok=True)
            (dll.parent / LOUDER_FLUTES_CHOICE_FILE).write_text(multiplier_text(_louder_flutes_multiplier) + "\n",
                                                                encoding="ascii", newline="\n")


# More Frequent Island Events (all five games): how many times as often the game's own island events come, the
# patcher window's slider (the owner, 2026-11-15: like the other multiplier sliders, 2x to 100x; 2 unless moved;
# 2026-11-17: down to 0.1 too, rarer than normal below 1; 2026-11-25: "yes make it 4x default").  Written beside
# "VVFP Island Frequency.dll" as one number of at most one decimal place (ASCII, "4", "0.5"), which the companion reads
# at start (0.1 to 10; a missing or unreadable file is 2, the companion's own fallback, kept so no game needs patching
# again -- the patcher always writes the file).  The window's slider and --island-frequency-multiplier set it.
ISLAND_FREQUENCY_CHOICE_FILE = "VVFP Island Frequency.txt"
ISLAND_FREQUENCY_MULTIPLIER_DEFAULT = 4
ISLAND_FREQUENCY_MULTIPLIER_RANGE = MultiplierRange(10)
_island_frequency_multiplier = ISLAND_FREQUENCY_MULTIPLIER_DEFAULT


def validate_island_frequency_multiplier(multiplier) -> int | float:
    """More Frequent Island Events' multiplier as a number 0.1 to 10 (one decimal place), or a PatcherError."""
    return validate_multiplier("More Frequent Island Events", multiplier, ISLAND_FREQUENCY_MULTIPLIER_RANGE)


def set_island_frequency_multiplier(multiplier) -> int | float:
    """Choose how many times as often More Frequent Island Events makes island events come (0.1 to 10)."""
    global _island_frequency_multiplier
    _island_frequency_multiplier = validate_island_frequency_multiplier(multiplier)
    return _island_frequency_multiplier


def island_frequency_multiplier() -> int:
    """The multiplier More Frequent Island Events is written with now (set_island_frequency_multiplier)."""
    return _island_frequency_multiplier


def _write_meal_scale_choice(output_folder: Path, fun_patches: list[FunPatch], multiplier) -> None:
    """Hungrier Villagers' number beside its meal companion ("0.3"), which acts on it only when 2 x N is not whole
    food (meal_in_bytes); the bytes carry every other number."""
    for feature in fun_patches:
        if not feature.id.endswith("_hungrier_villagers"):
            continue
        for item in feature.raw.get("companion_files", []):
            if item.get("destination") != MEAL_SCALE_DLL:
                continue
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            dll.parent.mkdir(parents=True, exist_ok=True)
            (dll.parent / MEAL_SCALE_CHOICE_FILE).write_text(
                multiplier_text(validate_meal_multiplier(multiplier)) + "\n", encoding="ascii", newline="\n")


def _write_island_frequency_choice(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    for feature in fun_patches:
        if not feature.id.endswith("_more_frequent_island_events"):
            continue
        for item in feature.raw.get("companion_files", []):
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            dll.parent.mkdir(parents=True, exist_ok=True)
            (dll.parent / ISLAND_FREQUENCY_CHOICE_FILE).write_text(
                multiplier_text(_island_frequency_multiplier) + "\n", encoding="ascii", newline="\n")


# The 0.1x-10x sliders (the owner, 2026-11-17 and 2026-11-25; 1 unless moved, 1 the normal game): each its own row
# in every game it has (RuntimeSlider.games) and its own third-word companion (STARTUP_LOADER_COMPANIONS_3), which reads the slider's number from
# a file the patcher writes beside it (ASCII, "1", "0.5", "2.5"; native/shared/slider_scale.h); at 1x the companion
# installs nothing.  The rows are generated by scripts/build_new_slider_features.py.  Off by default and in Select
# All, on in Owner's Defaults (the owner, 2026-11-15: new v1.35.97 patches), where the sliders stay at 1.
@dataclass(frozen=True)
class RuntimeSlider:
    key: str              # settings key "<key>_multiplier", --<key>-multiplier, the GUI's help key
    row_suffix: str       # the rows' id after "vvN"
    name: str             # the rows' and the slider's name
    dll: str              # the companion
    choice_file: str      # the slider's number, beside it
    meaning: str          # what N does, for the command line and the transparency log
    games: tuple[int, ...] = (1, 2, 3, 4, 5)    # the games it has a row in


RUNTIME_SLIDER_RANGE = MultiplierRange(10)
RUNTIME_SLIDER_DEFAULT = 1
RUNTIME_SLIDERS = (
    RuntimeSlider("collectible_frequency", "_collectible_frequency", "Collectible and Mushroom Frequency",
                  "VVFP Collectible Frequency.dll", "VVFP Collectible Frequency.txt",
                  "mushrooms and collectibles appear on their own this many times as often"),
    RuntimeSlider("food_gain", "_food_gain", "Food Gained per Food Source", "VVFP Food Gain.dll",
                  "VVFP Food Gain.txt", "each food source gives this many times its normal food"),
    RuntimeSlider("tech_gain", "_tech_gain", "Tech Point Gain Rate", "VVFP Tech Gain.dll", "VVFP Tech Gain.txt",
                  "research brings this many times its normal tech points"),
    RuntimeSlider("skill_success", "_skill_success", "Skill Practice Success Chance", "VVFP Skill Success.dll",
                  "VVFP Skill Success.txt", "each work-task skill roll passes this many times as often"),
    RuntimeSlider("age_speed", "_age_speed", "Age and Nursing Timer Speed", "VVFP Age Speed.dll",
                  "VVFP Age Speed.txt", "villagers' age clock (growing up, pregnancy, nursing, old age) runs this "
                  "many times as fast"),
    # The owner, 2026-11-25 (v1.35.101): only in the games that have weather, and only in New Believers.
    RuntimeSlider("weather_frequency", "_weather_frequency", "0.1-10x Weather Changes",
                  "VVFP Weather Frequency.dll", "VVFP Weather Frequency.txt",
                  "the weather changes this many times as often (each spell lasts its normal length divided by it)",
                  (3, 4, 5)),
    RuntimeSlider("divine_energy_gain", "_divine_energy_gain", "0.1-10x Divine Energy Gain",
                  "VVFP Divine Energy Gain.dll", "VVFP Divine Energy Gain.txt",
                  "the believers earn this many times their normal Divine Energy", (5,)),
)
RUNTIME_SLIDER_FEATURE_PATHS = tuple(
    ROOT / "data" / f"vv{n}{slider.row_suffix}_feature.json" for slider in RUNTIME_SLIDERS for n in slider.games)
_runtime_slider_values = {slider.key: RUNTIME_SLIDER_DEFAULT for slider in RUNTIME_SLIDERS}


def runtime_slider(key: str) -> RuntimeSlider:
    """The 0.1x-10x slider named `key`."""
    return next(slider for slider in RUNTIME_SLIDERS if slider.key == key)


def set_runtime_slider_multiplier(key: str, multiplier) -> int | float:
    """Choose a 0.1x-10x slider's number (0.1 to 10) for the next patch."""
    _runtime_slider_values[key] = validate_multiplier(runtime_slider(key).name, multiplier, RUNTIME_SLIDER_RANGE)
    return _runtime_slider_values[key]


def runtime_slider_multiplier(key: str) -> int | float:
    """A 0.1x-10x slider's number now (set_runtime_slider_multiplier)."""
    return _runtime_slider_values[key]


def _runtime_sliders_in(fun_patches: list[FunPatch]) -> dict[str, int | float]:
    """Each 0.1x-10x slider whose row is in the build, with its number (the patch log names it)."""
    return {f"{slider.key}_multiplier": _runtime_slider_values[slider.key] for slider in RUNTIME_SLIDERS
            if any(patch.id.endswith(slider.row_suffix) for patch in fun_patches)}


def _write_runtime_slider_choices(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    """Each 0.1x-10x slider's number beside its companion, for every row of it the build ships."""
    for slider in RUNTIME_SLIDERS:
        for feature in fun_patches:
            if not feature.id.endswith(slider.row_suffix):
                continue
            for item in feature.raw.get("companion_files", []):
                if item.get("destination") != slider.dll:
                    continue
                dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
                dll.parent.mkdir(parents=True, exist_ok=True)
                (dll.parent / slider.choice_file).write_text(
                    multiplier_text(_runtime_slider_values[slider.key]) + "\n", encoding="ascii", newline="\n")


# "Heathen Tribe Expansion and Evolution" (New Believers, v1.35.101; scripts/build_heathen_tribe_evolution_feature.py):
# the row's Settings window (the owner, 2026-11-19: patch settings behind a button) holds two sliders and two options,
# written beside "VVFP Heathen Aging.dll" at each patch in the files native/shared/heathen_evo.h names, as the 0.1x-10x
# sliders' numbers are (multiplier_text: "1", "0.5", "2.5"):
#   "0.1-10x Heathen Tribe Births"  -> "VVFP Heathen Tribe Births.txt"  0.1 to 10, 1 unless moved (everywhere);
#   "0-10x New Heathen Arrivals"    -> "VVFP Heathen Arrivals.txt"      0 (none) or 0.1 to 10; 0 in Default Patches,
#                                                                       1 in Owner's Defaults (decision 3);
#   the show-action percent and "Keep every new Heathen blue"
#                                   -> "VVFP Heathen Options.txt"       key=value lines: show_percent (1 to 100, 25
#                                                                       unless moved), and mask_orange_percent=0 /
#                                                                       mask_red_percent=0 when every new Heathen is
#                                                                       kept blue (else the owner's 7 / 3 stand), and
#                                                                       busyness=1/2/3 (Quiet / Normal / Lively: how
#                                                                       many Heathens may be out at once and how often
#                                                                       each goes; Normal unless chosen).
#   "Stop new Heathens arriving after The Last Heathen" (the owner, 2026-12-05: "Default Patches: ON. Owner's
#   Defaults: OFF."; a fresh install or a missing saved setting: ON)
#                                   -> "VVFP Heathen Options.txt"       stop_after_last=1 (ticked) or 0, always
#                                                                       written: no new Heathen arrivals once The Last
#                                                                       Heathen puzzle is solved (the Repair Saves &
#                                                                       Logs top-up and the replacement of grown-up
#                                                                       camp children come as arrivals too); births
#                                                                       go on; island events, conversions and Former
#                                                                       Villagers Keep Aging Among the Heathens are
#                                                                       unaffected.
HEATHEN_EVOLUTION_ID = "vv5_heathen_tribe_evolution"
HEATHEN_EVOLUTION_DLL = "VVFP Heathen Aging.dll"
HEATHEN_BIRTHS_FILE = "VVFP Heathen Tribe Births.txt"
HEATHEN_ARRIVALS_FILE = "VVFP Heathen Arrivals.txt"
HEATHEN_OPTIONS_FILE = "VVFP Heathen Options.txt"
HEATHEN_BIRTHS_NAME = "0.1-10x Heathen Tribe Births"
HEATHEN_ARRIVALS_NAME = "0-10x New Heathen Arrivals"
HEATHEN_BIRTHS_RANGE = MultiplierRange(10)
HEATHEN_ARRIVALS_RANGE = MultiplierRange(10, 0)          # 0 is "none"
HEATHEN_BIRTHS_DEFAULT = 1
HEATHEN_ARRIVALS_DEFAULT = 0                             # Default Patches; Owner's Defaults sets 1
HEATHEN_ARRIVALS_OWNERS_DEFAULT = 1
HEATHEN_SHOW_PERCENT_RANGE = range(1, 101)
HEATHEN_SHOW_PERCENT_DEFAULT = 25
# The owner, 2026-11-28 (native/shared/heathen_evo.h tribe_max, room_kept, change_tenths): "Heathen tribe size" Off (0:
# no limit but the room kept; births go on, the owner 2026-12-11: "independent of the population growth rules") or the most living
# Heathens, 10 up to the game's table less the room kept (the companion keeps it there; the 256
# build's table is the largest); "Room kept for believers", 20 unless moved, 10 to 100; "How often the tribe
# changes", 0.1x-10x, used while the tribe size is on.  Default Patches: Off, 20, 1x; Owner's Defaults: 100, 20, 1x.
HEATHEN_TRIBE_MAX_RANGE = range(10, 247)
HEATHEN_TRIBE_MAX_OWNERS_DEFAULT = 100                # the owner, 2026-12-06: "make it a round 100!"
HEATHEN_TRIBE_MAX_DEFAULT = 0                            # Off
HEATHEN_ROOM_RANGE = range(10, 101)
HEATHEN_ROOM_DEFAULT = 20
HEATHEN_CHANGE_NAME = "0.1-10x How Often the Tribe Changes"
HEATHEN_CHANGE_RANGE = MultiplierRange(10)
HEATHEN_CHANGE_DEFAULT = 1
HEATHEN_BUSYNESS_CHOICES = ("quiet", "normal", "lively")   # busyness=1, 2, 3 in the options file
HEATHEN_BUSYNESS_DEFAULT = "normal"
_heathen_evolution = {"births": HEATHEN_BIRTHS_DEFAULT, "arrivals": HEATHEN_ARRIVALS_DEFAULT,
                      "show_percent": HEATHEN_SHOW_PERCENT_DEFAULT, "keep_blue": False, "stop_after_last": True,
                      "tribe_max": HEATHEN_TRIBE_MAX_DEFAULT, "room_kept": HEATHEN_ROOM_DEFAULT,
                      "change": HEATHEN_CHANGE_DEFAULT, "busyness": HEATHEN_BUSYNESS_DEFAULT}
HEATHEN_EVOLUTION_NAME_FOR_ERRORS = "Heathen Tribe Expansion and Evolution"


def _whole_number_in(value, allowed: range, what: str, zero_ok: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not (value in allowed or (zero_ok and value == 0)):
        raise PatcherError(f"{HEATHEN_EVOLUTION_NAME_FOR_ERRORS}: {what} must be a whole number from {allowed[0]} to "
                           f"{allowed[-1]}{' (0 is Off)' if zero_ok else ''}, not {value!r}. Nothing was written.")
    return value


def set_heathen_evolution(births=None, arrivals=None, show_percent=None, keep_blue=None, tribe_max=None,
                          room_kept=None, change=None, busyness=None, stop_after_last=None) -> dict:
    """Choose the Heathen Tribe Expansion and Evolution row's settings for the next patch (each None: unchanged)."""
    if tribe_max is not None:
        _heathen_evolution["tribe_max"] = _whole_number_in(tribe_max, HEATHEN_TRIBE_MAX_RANGE, "the tribe size", True)
    if room_kept is not None:
        _heathen_evolution["room_kept"] = _whole_number_in(room_kept, HEATHEN_ROOM_RANGE, "the room kept for believers")
    if change is not None:
        _heathen_evolution["change"] = validate_multiplier(HEATHEN_CHANGE_NAME, change, HEATHEN_CHANGE_RANGE)
    if births is not None:
        _heathen_evolution["births"] = validate_multiplier(HEATHEN_BIRTHS_NAME, births, HEATHEN_BIRTHS_RANGE)
    if arrivals is not None:
        _heathen_evolution["arrivals"] = validate_multiplier(HEATHEN_ARRIVALS_NAME, arrivals, HEATHEN_ARRIVALS_RANGE)
    if show_percent is not None:
        if isinstance(show_percent, bool) or not isinstance(show_percent, int) \
                or show_percent not in HEATHEN_SHOW_PERCENT_RANGE:
            raise PatcherError(f"{HEATHEN_EVOLUTION_NAME_FOR_ERRORS}: the show-action percent must be a whole number "
                               f"from 1 to 100, not {show_percent!r}. Nothing was written.")
        _heathen_evolution["show_percent"] = show_percent
    if keep_blue is not None:
        _heathen_evolution["keep_blue"] = bool(keep_blue)
    if stop_after_last is not None:
        _heathen_evolution["stop_after_last"] = bool(stop_after_last)
    if busyness is not None:
        if busyness not in HEATHEN_BUSYNESS_CHOICES:
            raise PatcherError(f"{HEATHEN_EVOLUTION_NAME_FOR_ERRORS}: how busy the Heathens are must be one of "
                               f"{', '.join(HEATHEN_BUSYNESS_CHOICES)}, not {busyness!r}. Nothing was written.")
        _heathen_evolution["busyness"] = busyness
    return dict(_heathen_evolution)


def heathen_evolution() -> dict:
    """The Heathen Tribe Expansion and Evolution row's settings now (set_heathen_evolution)."""
    return dict(_heathen_evolution)


def heathen_options_text(settings: dict | None = None) -> str:
    """"VVFP Heathen Options.txt" for these settings (heathen_evo.h he_option: key=value lines, '#' comments)."""
    chosen = _heathen_evolution if settings is None else settings
    lines = ["# Virtual Villagers Fun Patcher: Heathen Tribe Expansion and Evolution's options (New Believers).",
             f"show_percent={chosen['show_percent']}",
             f"busyness={HEATHEN_BUSYNESS_CHOICES.index(chosen.get('busyness', HEATHEN_BUSYNESS_DEFAULT)) + 1}"]
    if chosen["keep_blue"]:
        lines += ["mask_orange_percent=0", "mask_red_percent=0"]
    lines += [f"tribe_max={chosen.get('tribe_max', HEATHEN_TRIBE_MAX_DEFAULT)}",
              f"room_kept={chosen.get('room_kept', HEATHEN_ROOM_DEFAULT)}",
              f"change_tenths={round(float(chosen.get('change', HEATHEN_CHANGE_DEFAULT)) * 10)}",
              f"stop_after_last={1 if chosen.get('stop_after_last', True) else 0}"]
    return "\n".join(lines) + "\n"


def _heathen_evolution_in(fun_patches: list[FunPatch]) -> dict | None:
    """The row's settings for the patch log, when the row is in the build."""
    if not any(patch.id == HEATHEN_EVOLUTION_ID for patch in fun_patches):
        return None
    return {"heathen_tribe_births_multiplier": _heathen_evolution["births"],
            "heathen_arrivals_multiplier": _heathen_evolution["arrivals"],
            "heathen_show_percent": _heathen_evolution["show_percent"],
            "heathen_keep_blue": _heathen_evolution["keep_blue"],
            "heathen_stop_after_last": _heathen_evolution["stop_after_last"],
            "heathen_tribe_max": _heathen_evolution["tribe_max"],
            "heathen_room_kept": _heathen_evolution["room_kept"],
            "heathen_change_multiplier": _heathen_evolution["change"],
            "heathen_busyness": _heathen_evolution["busyness"]}


def _write_heathen_evolution_choices(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    """The row's sliders and options beside "VVFP Heathen Aging.dll", when the build ships the row."""
    for feature in fun_patches:
        if feature.id != HEATHEN_EVOLUTION_ID:
            continue
        for item in feature.raw.get("companion_files", []):
            if item.get("destination") != HEATHEN_EVOLUTION_DLL:
                continue
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            dll.parent.mkdir(parents=True, exist_ok=True)
            (dll.parent / HEATHEN_BIRTHS_FILE).write_text(
                multiplier_text(_heathen_evolution["births"]) + "\n", encoding="ascii", newline="\n")
            (dll.parent / HEATHEN_ARRIVALS_FILE).write_text(
                multiplier_text(_heathen_evolution["arrivals"]) + "\n", encoding="ascii", newline="\n")
            (dll.parent / HEATHEN_OPTIONS_FILE).write_text(heathen_options_text(), encoding="ascii", newline="\n")


# "Adjustable Max Divine Energy" (New Believers; the owner, 2026-12-12: "make a patch for adjustable max divine energy
# with slider. for owner's defaults = 9999"; scripts/build_divine_energy_cap_feature.py): the slider is the cap the
# normal game's final 1,000 becomes, 1,000 (the normal game) to 9,999 (four digits, what the HUD shows); every step of
# the cap counts that / 1,000 times its normal amount.  The row ships "VVFP Divine Energy Cap.dll" (the same companion
# as "Max Divine Energy Continues to Increase") with MAX_DIVINE_ENERGY_FILE beside it: key=value lines
# (native/vvfp_divine_energy_cap ec_read_choice), "max_energy=N" and "keep_growing=1" when the older row is in the
# same build (then the cap keeps growing past the slider's number, up to 9,999).  Off by default and in Select All;
# Owner's Defaults ticks it at 9,999.
MAX_DIVINE_ENERGY_ID = "vv5_adjustable_max_divine_energy"
MAX_DIVINE_ENERGY_NAME = "Adjustable Max Divine Energy"
MAX_DIVINE_ENERGY_DLL = "VVFP Divine Energy Cap.dll"
MAX_DIVINE_ENERGY_FILE = "VVFP Max Divine Energy.txt"
MAX_DIVINE_ENERGY_KEEPS_GROWING_ID = "vv5_max_divine_energy_increases"
MAX_DIVINE_ENERGY_RANGE = range(1000, 10000)
MAX_DIVINE_ENERGY_DEFAULT = 1000                         # the normal game's final cap
MAX_DIVINE_ENERGY_OWNERS_DEFAULT = 9999
_max_divine_energy = MAX_DIVINE_ENERGY_DEFAULT


def validate_max_divine_energy(value) -> int:
    """The Adjustable Max Divine Energy slider: a whole number from 1,000 to 9,999."""
    if isinstance(value, bool) or not isinstance(value, int) or value not in MAX_DIVINE_ENERGY_RANGE:
        raise PatcherError(f"{MAX_DIVINE_ENERGY_NAME}: the maximum must be a whole number from "
                           f"{MAX_DIVINE_ENERGY_RANGE[0]} to {MAX_DIVINE_ENERGY_RANGE[-1]}, not {value!r}. "
                           "Nothing was written.")
    return value


def set_max_divine_energy(value) -> int:
    """Choose the Adjustable Max Divine Energy slider's number for the next patch."""
    global _max_divine_energy
    _max_divine_energy = validate_max_divine_energy(value)
    return _max_divine_energy


def max_divine_energy() -> int:
    """The Adjustable Max Divine Energy slider's number now (set_max_divine_energy)."""
    return _max_divine_energy


def stretched_divine_energy_cap(cap: int, maximum: int | None = None) -> int:
    """The cap the companion stores for the normal game's `cap` (native/vvfp_divine_energy_cap ec_stretch): cap x
    maximum / 1,000, rounded half up, at most 9,999; 0 or less unchanged."""
    maximum = _max_divine_energy if maximum is None else maximum
    if cap <= 0 or maximum <= MAX_DIVINE_ENERGY_DEFAULT:
        return cap
    return min(MAX_DIVINE_ENERGY_RANGE[-1], (cap * maximum + 500) // 1000)


def max_divine_energy_text(maximum: int | None = None, keeps_growing: bool = False) -> str:
    """"VVFP Max Divine Energy.txt" (native/vvfp_divine_energy_cap ec_read_choice: key=value lines)."""
    maximum = validate_max_divine_energy(_max_divine_energy if maximum is None else maximum)
    return (f"max_energy={maximum}\n"
            f"keep_growing={1 if keeps_growing else 0}\n")


def _max_divine_energy_in(fun_patches: list[FunPatch]) -> dict:
    """The slider's number for the patch log, when the row is in the build."""
    if not any(patch.id == MAX_DIVINE_ENERGY_ID for patch in fun_patches):
        return {}
    return {"max_divine_energy": _max_divine_energy}


def _write_max_divine_energy_choice(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    """The slider's number beside "VVFP Divine Energy Cap.dll", when the build ships the row."""
    keeps_growing = any(patch.id == MAX_DIVINE_ENERGY_KEEPS_GROWING_ID for patch in fun_patches)
    for feature in fun_patches:
        if feature.id != MAX_DIVINE_ENERGY_ID:
            continue
        for item in feature.raw.get("companion_files", []):
            if item.get("destination") != MAX_DIVINE_ENERGY_DLL:
                continue
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            dll.parent.mkdir(parents=True, exist_ok=True)
            (dll.parent / MAX_DIVINE_ENERGY_FILE).write_text(max_divine_energy_text(keeps_growing=keeps_growing),
                                                             encoding="ascii", newline="\n")


# The fit (the owner, 2026-11-27: "bars AND stretch, both as a setting"; black bars the default; 2026-12-11: on the
# Upscaling tab, for each game, and with the filter off too): "bars" or "stretch", written as "Stretch=0|1" into
# "Sharp Picture.ini" beside "VVFP Sharp Picture.dll" (SHARP_PICTURE_INI below), which the companion reads at start
# (missing: bars).  With the filter off the Upscaling tab ships the companion with Style=pixel-sharp (the plain game
# picture made big).  The command line's --sharp-picture-fit sets every game's fit.
SHARP_PICTURE_DLL = "VVFP Sharp Picture.dll"
# An older patcher's settings file ("bars" or "stretch"): no longer written, still the patcher's own, so a re-patch
# drops it.
SHARP_PICTURE_FILE = "VVFP Sharp Picture.txt"
# "bars" is the Upscaling tab's Picture size Off with the filter on (the owner, 2026-12-12: Off keeps the picture's
# shape), "stretch" its Stretch to Screen.
SHARP_PICTURE_FITS = ("bars", "stretch")
SHARP_PICTURE_FIT_DEFAULT = "bars"
# Each game's fit (the Upscaling tab, the owner 2026-12-11: "size game to fit to screen (with/without black bars)",
# one choice for each game, like the style and the Strength).
_sharp_picture_fits = {game: SHARP_PICTURE_FIT_DEFAULT for game in ("vv1", "vv2", "vv3", "vv4", "vv5")}


def set_sharp_picture_fit(fit, game_id: str | None = None) -> str:
    """Choose how the picture fits the window or screen for the next patch of `game_id` (every game's when None):
    "bars" (the picture's shape, black bars at the sides) or "stretch" (the whole screen)."""
    if fit not in SHARP_PICTURE_FITS:
        raise PatcherError(f"Sharp Full Screen Picture (AI 4K Filter): the fit must be \"bars\" or \"stretch\", not {fit!r}. "
                           "Nothing was written.")
    if game_id is not None and game_id not in _sharp_picture_fits:
        raise PatcherError(f"Sharp Full Screen Picture (AI 4K Filter): no game {game_id!r}. Nothing was written.")
    for game in (tuple(_sharp_picture_fits) if game_id is None else (game_id,)):
        _sharp_picture_fits[game] = fit
    return fit


def sharp_picture_fit(game_id: str = "vv5") -> str:
    """A game's fit now (set_sharp_picture_fit)."""
    return _sharp_picture_fits.get(game_id, SHARP_PICTURE_FIT_DEFAULT)


def _ships_sharp_picture(fun_patches: list[FunPatch]) -> bool:
    return any(item.get("destination") == SHARP_PICTURE_DLL
               for patch in fun_patches for item in patch.raw.get("companion_files", []))


def _sharp_picture_in(fun_patches: list[FunPatch]) -> dict:
    """The AI 4K Filter's fit, the game's picture style and its Strength, for the reports, when the row is in the
    build (none otherwise)."""
    games = [str(patch.raw.get("game_id")) for patch in fun_patches
             if any(item.get("destination") == SHARP_PICTURE_DLL for item in patch.raw.get("companion_files", []))]
    if not games:
        return {}
    return {"sharp_picture_fit": sharp_picture_fit(games[0]), "sharp_picture_style": sharp_picture_style(games[0]),
            "sharp_picture_strength": sharp_picture_strength(games[0])}


# The Upscaling tab (the owner, 2026-12-08/09: three picture styles with the Fish & Plant Tycoon Fix Patcher's names, in
# a new tab, separate settings for each game): how each game's picture looks when Sharp Full Screen Picture (AI 4K
# Filter) is ticked.  The styles and the ini text are the picture kit's (src/picture_kit/styles.py, copied byte for
# byte).  "Sharp Picture.ini" ([Sharp Picture] Style=..., Stretch=0|1) is written beside "VVFP Sharp Picture.dll"
# for each game's build, with that game's style and the Settings window's fit; the DLL reads it at start (missing:
# the AI 4K Filter with black bars).  The command line's --sharp-picture-style sets every game's style.
SHARP_PICTURE_INI = picture_styles.INI_NAME
# The styles offered: the AI 4K Filter and Pixel-Sharp.  Upscaled Art is not offered (the owner, 2026-12-09: "cancel
# them. the filter is fine"); the kit's Upscaled Art files stay in src/picture_kit as copied, unused.
SHARP_PICTURE_STYLES = (picture_styles.AI_4K, picture_styles.PIXEL_SHARP)
SHARP_PICTURE_STYLE_DEFAULT = picture_styles.DEFAULT
SHARP_PICTURE_GAMES = ("vv1", "vv2", "vv3", "vv4", "vv5")
_sharp_picture_styles = {game: SHARP_PICTURE_STYLE_DEFAULT for game in SHARP_PICTURE_GAMES}
# The AI 4K Filter's Strength (the owner, 2026-12-09: a slider 0-100 in steps of 5, 50 the default; "turn it on at
# 50% strength in owners defaults"): the picture is lerp(Pixel-Sharp, AI 4K Filter, Strength / 100) -- 0 the original
# pixel art made big, 100 the filter alone.  Written as "Strength=" into "Sharp Picture.ini" for each game; the kit's
# shader (picture kit v5) mixes the two.  A missing or bad value reads as 50, here and in the DLL.  The command line's
# --sharp-picture-strength sets every game's Strength.
SHARP_PICTURE_STRENGTH_MIN, SHARP_PICTURE_STRENGTH_MAX = picture_styles.STRENGTH_MIN, picture_styles.STRENGTH_MAX
SHARP_PICTURE_STRENGTH_STEP, SHARP_PICTURE_STRENGTH_DEFAULT = picture_styles.STRENGTH_STEP, picture_styles.STRENGTH_DEFAULT
SHARP_PICTURE_STRENGTHS = tuple(range(SHARP_PICTURE_STRENGTH_MIN, SHARP_PICTURE_STRENGTH_MAX + 1,
                                      SHARP_PICTURE_STRENGTH_STEP))
_sharp_picture_strengths = {game: SHARP_PICTURE_STRENGTH_DEFAULT for game in SHARP_PICTURE_GAMES}


def sharp_picture_strength_or_default(value) -> int:
    """A Strength as the settings or the ini hold it: a whole number 0..100 in steps of 5 (an int or its digits);
    anything else, or none, is 50 (the picture kit's rule)."""
    return picture_styles.strength_or_default(value)


def set_sharp_picture_strength(strength, game_id: str | None = None) -> int:
    """Choose a game's AI 4K Filter Strength for the next patch (every game's when `game_id` is None)."""
    if isinstance(strength, bool) or not isinstance(strength, int) or strength not in SHARP_PICTURE_STRENGTHS:
        raise PatcherError("Sharp Full Screen Picture (AI 4K Filter): the Strength must be a whole number from 0 to 100 "
                           f"in steps of 5, not {strength!r}. Nothing was written.")
    if game_id is not None and game_id not in _sharp_picture_strengths:
        raise PatcherError(f"Sharp Full Screen Picture (AI 4K Filter): no game {game_id!r}. Nothing was written.")
    for game in (SHARP_PICTURE_GAMES if game_id is None else (game_id,)):
        _sharp_picture_strengths[game] = strength
    return strength


def sharp_picture_strength(game_id: str) -> int:
    """A game's AI 4K Filter Strength now (set_sharp_picture_strength)."""
    return _sharp_picture_strengths.get(game_id, SHARP_PICTURE_STRENGTH_DEFAULT)


def set_sharp_picture_style(style, game_id: str | None = None) -> str:
    """Choose a game's picture style for the next patch (every game's when `game_id` is None)."""
    if style not in SHARP_PICTURE_STYLES:
        raise PatcherError("Sharp Full Screen Picture (AI 4K Filter): the picture style must be one of "
                           f"{', '.join(SHARP_PICTURE_STYLES)}, not {style!r}. Nothing was written.")
    if game_id is not None and game_id not in _sharp_picture_styles:
        raise PatcherError(f"Sharp Full Screen Picture (AI 4K Filter): no game {game_id!r}. Nothing was written.")
    for game in (SHARP_PICTURE_GAMES if game_id is None else (game_id,)):
        _sharp_picture_styles[game] = style
    return style


def sharp_picture_style(game_id: str) -> str:
    """A game's picture style now (set_sharp_picture_style)."""
    return _sharp_picture_styles.get(game_id, SHARP_PICTURE_STYLE_DEFAULT)


# HD art (the owner, 2026-12-11: the Minecraft-style HD renderer, "Disabled / 2x / 4x", Owner's Defaults 4x; 12-12:
# all five games, one at a time -- SHARP_PICTURE_HD_GAMES, the games in hd_render.h's HD_MAPS): the HD renderer inside "VVFP Sharp Picture.dll" (native/vvfp_sharp_picture/hd_render.h) draws
# the game with the packaged art made 2x or 4x (the HD art pipeline), on the GPU.  Written as "HDScale=2" or "=4"
# into "Sharp Picture.ini" (nothing when Disabled: the AI 4K Filter as released), and the art for that scale is
# copied into the patcher's files ("HD Art\<k>x", from assets/hd_art/<game>/<k>x when the patcher has it).  With HD
# on, HD draws the frame alone; the AI 4K Filter draws it only when HD is off or fails.
SHARP_PICTURE_HD_SCALES = (0, 2, 4)
SHARP_PICTURE_HD_GAMES = ("vv1", "vv2", "vv3", "vv4", "vv5")
SHARP_PICTURE_HD_DEFAULT, SHARP_PICTURE_HD_OWNERS_DEFAULT = 0, 4
SHARP_PICTURE_HD_ART = ROOT / "assets" / "hd_art"
# The patcher's own pictures in a game's HD art listing ("vvfp/<name>"): the files the art was made from.
SHARP_PICTURE_HD_PATCHER_ART = {"vv1": {
    "vvfp/vvfp_grey_male_heads.png": ROOT / "assets" / "vv1_grey_hair" / "vvfp_grey_male_heads.png",
    "vvfp/vvfp_grey_female_heads.png": ROOT / "assets" / "vv1_grey_hair" / "vvfp_grey_female_heads.png"}}
# The player's No to the launcher's offer of Pillow (the .bat writes it and does not ask while it is there).  A patch that
# needed Pillow removes it, so the launcher offers it again.
NO_PILLOW_PROMPT = ROOT / "patcher_no_pillow_prompt.txt"
_sharp_picture_hd = {game: SHARP_PICTURE_HD_DEFAULT for game in SHARP_PICTURE_GAMES}


def sharp_picture_hd_or_default(value) -> int:
    """An HD scale as the settings hold it: 0, 2 or 4; anything else is 0 (Disabled)."""
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    return value if isinstance(value, int) and not isinstance(value, bool) and value in SHARP_PICTURE_HD_SCALES else 0


def set_sharp_picture_hd(scale, game_id: str | None = None) -> int:
    """Choose a game's HD art scale (0 Disabled, 2, 4) for the next patch (every HD game's when `game_id` is None)."""
    if isinstance(scale, bool) or scale not in SHARP_PICTURE_HD_SCALES:
        raise PatcherError(f"HD art: the scale must be 0 (Disabled), 2 or 4, not {scale!r}. Nothing was written.")
    if game_id is not None and game_id not in _sharp_picture_hd:
        raise PatcherError(f"HD art: no game {game_id!r}. Nothing was written.")
    for game in (SHARP_PICTURE_HD_GAMES if game_id is None else (game_id,)):
        _sharp_picture_hd[game] = scale if game in SHARP_PICTURE_HD_GAMES else 0
    return scale


def sharp_picture_hd(game_id: str) -> int:
    """A game's HD art scale now (0 for a game HD does not cover yet)."""
    return _sharp_picture_hd.get(game_id, 0) if game_id in SHARP_PICTURE_HD_GAMES else 0


# The HD art is in the patcher's own download (the owner, 2026-12-28: "please include the hd art in the patcher itself"),
# packed (package_hd_art's "Packed art") so that all five games' 2x and 4x fit in one release file: GitHub takes none of
# 2 GiB or more.  scripts/build_release.py packs it into assets/hd_art/<game>/<k>x, where the patcher reads it, and a
# patch unpacks the chosen scale.  Art extracted from an older release's art ZIPs (not packed) installs as before.
SHARP_PICTURE_HD_ART_TITLES = {"vv1": "A New Home", "vv2": "The Lost Children", "vv3": "The Secret City",
                               "vv4": "The Tree of Life", "vv5": "New Believers"}


def sharp_picture_hd_art_ready(game_id: str, scale: int) -> bool:
    """Whether the patcher has `game_id`'s HD art for `scale` (all of it is in a whole copy of the patcher)."""
    return (game_id in SHARP_PICTURE_HD_GAMES and scale in (2, 4)
            and (SHARP_PICTURE_HD_ART / game_id / f"{scale}x" / "listing.json").is_file())


def sharp_picture_hd_art_missing_text(game_id: str, scale: int) -> str:
    """What the patch log and the window say when `game_id`'s HD art for `scale` is not there."""
    return (f"HD Graphics {scale}x ({SHARP_PICTURE_HD_ART_TITLES.get(game_id, game_id)}): the HD art is missing from "
            f"this copy of the patcher (\"assets\\hd_art\\{game_id}\\{scale}x\"), so this patch left HD Graphics off for "
            f"this game; the game shows its own picture, with the AI 4K Filter if it is ticked. The art is part of the "
            f"patcher's ZIP: extract the whole ZIP again, and patch again.")


def sharp_picture_hd_in_effect(game_id: str) -> int:
    """The HD scale a patch writes for `game_id`: the chosen one when its art is there, else 0 (HD off: the game's own
    picture, with the AI 4K Filter as set -- what the renderer does when HD cannot start)."""
    hd = sharp_picture_hd(game_id)
    return hd if hd and sharp_picture_hd_art_ready(game_id, hd) else 0


def sharp_picture_ini_text(game_id: str, hd: int | None = None) -> bytes:
    """The "Sharp Picture.ini" written for `game_id`'s build (the picture kit's styles.ini_text): Style=, Stretch= and
    Strength=, and HDScale= when HD art is on and its art is there (`hd`: that scale instead, 0 for off)."""
    text = picture_styles.ini_text(sharp_picture_style(game_id), sharp_picture_fit(game_id) == "stretch",
                                   sharp_picture_strength(game_id))
    hd = sharp_picture_hd_in_effect(game_id) if hd is None else hd
    return text + f"HDScale={hd}\r\n".encode("ascii") if hd else text


# Skin Tones' copies of a sheet ("vvfp_skin_NN_<sheet>" in Images, src/vv_skin_tone_art.py) get HD art made from the
# sheet's HD art with the same toning (package_hd_art's derived pictures; the owner, 2026-12-11: "make every
# resized/toned form once and cache it"), cached in "HD Art/Toned <k>x" so a second patch is quick.
SHARP_PICTURE_HD_TONED = "Toned {k}x"
_SKIN_TONE_COPY = re.compile(r"^vvfp_skin_\d\d_(.+)$", re.IGNORECASE)


def sharp_picture_hd_toned(source: Path, images: Path) -> dict:
    """{"Images/<copy>": (the sheet's listing key, the copy's file)} of every skin tone copy in `images` whose sheet
    has HD art in `source`."""
    if not images.is_dir():
        return {}
    keys = {e["source"].rsplit("/", 1)[-1].lower(): e["source"]
            for e in package_hd_art.read_listing(source)["pictures"]}
    out = {}
    for path in sorted(images.iterdir()):
        match = _SKIN_TONE_COPY.match(path.name)
        if match and path.is_file() and match.group(1).lower() in keys:
            out[f"Images/{path.name}"] = (keys[match.group(1).lower()], path)
    return out


def _copy_sharp_picture_hd_art(files_folder: Path, game_id: str, game_folder: Path) -> None:
    """The HD art for the game's scale into "HD Art/<k>x" (package_hd_art.install: only pictures whose game file is
    the one the art was made from, the skin tone copies' HD art, plus index.txt for the DLL); an older scale's folders
    are removed.  HD chosen without its art (missing from the patcher's folder), or art that cannot be installed (a damaged
    listing), never fails the patch: HD is left off for the game ("Sharp Picture.ini" without HDScale=, so the game
    shows its own picture with the AI 4K Filter as set) and the patch log's warnings say why."""
    chosen = sharp_picture_hd(game_id)
    hd = sharp_picture_hd_in_effect(game_id)
    if chosen and not hd:
        PATCH_WARNINGS.append(sharp_picture_hd_art_missing_text(game_id, chosen))
    for k in (2, 4):
        for old in (files_folder / "HD Art" / f"{k}x", files_folder / "HD Art" / SHARP_PICTURE_HD_TONED.format(k=k)):
            if k != hd and old.is_dir():
                shutil.rmtree(old)
    if not hd:
        return
    source = SHARP_PICTURE_HD_ART / game_id / f"{hd}x"
    try:
        done = package_hd_art.install(source, game_folder, files_folder / "HD Art" / f"{hd}x",
                                      SHARP_PICTURE_HD_PATCHER_ART.get(game_id, {}),
                                      derived=sharp_picture_hd_toned(source, game_folder / "Images"),
                                      cache=files_folder / "HD Art" / SHARP_PICTURE_HD_TONED.format(k=hd))
    except Exception as exc:                          # noqa: BLE001 -- never fail a patch over the HD art
        shutil.rmtree(files_folder / "HD Art" / f"{hd}x", ignore_errors=True)
        (files_folder / SHARP_PICTURE_INI).write_bytes(sharp_picture_ini_text(game_id, hd=0))
        PATCH_WARNINGS.append(
            f"HD Graphics {hd}x ({SHARP_PICTURE_HD_ART_TITLES.get(game_id, game_id)}): the HD art could not be "
            f"installed ({exc}), so this patch left HD Graphics off for this game; the game shows its own picture, "
            f"with the AI 4K Filter if it is ticked. If the disk is not full, extract the patcher's whole ZIP again and "
            f"patch again.")
        return
    title = SHARP_PICTURE_HD_ART_TITLES.get(game_id, game_id)
    if done["damaged"]:
        PATCH_WARNINGS.append(
            f"HD Graphics {hd}x ({title}): {len(done['damaged'])} of the HD pictures are missing or damaged in this copy "
            f"of the patcher, so the game shows its own art for those. Extract the patcher's whole ZIP again and patch "
            f"again. The first: {done['damaged'][0]}")
    if done["derived_need_pillow"]:
        try:
            NO_PILLOW_PROMPT.unlink(missing_ok=True)
        except OSError:
            pass                                      # the launcher does not ask again; How to Use has the command
        PATCH_WARNINGS.append(
            f"HD Graphics {hd}x ({title}): villagers with a Skin Tones color are drawn with the game's own art, and "
            f"everything else in HD. Making their HD art needs Pillow, a free add-on for Python. To get it, close the "
            f"patcher, open it again with \"Launch Virtual Villagers Fun Patcher.bat\", answer Y when it offers to install "
            f"Pillow, and patch again.")


def _write_sharp_picture_choice(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    """The game's picture style and the AI 4K Filter's fit, "Sharp Picture.ini" beside "VVFP Sharp Picture.dll",
    when the build ships it."""
    for feature in fun_patches:
        for item in feature.raw.get("companion_files", []):
            if item.get("destination") != SHARP_PICTURE_DLL:
                continue
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            dll.parent.mkdir(parents=True, exist_ok=True)
            (dll.parent / SHARP_PICTURE_INI).write_bytes(sharp_picture_ini_text(str(feature.raw.get("game_id"))))


def _write_sharp_picture_hd_art(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    """The HD art beside "VVFP Sharp Picture.dll" when the build ships it: after the skin tone copies are made, so
    their HD art is made too."""
    for feature in fun_patches:
        for item in feature.raw.get("companion_files", []):
            if item.get("destination") != SHARP_PICTURE_DLL:
                continue
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            _copy_sharp_picture_hd_art(dll.parent, str(feature.raw.get("game_id")), output_folder)


# Village Solidarity's strength (the row's slider; the owner, 2026-11-17: the new sliders' range, 0.1x to 10x, 1x the
# normal strength): written beside "VVFP Village Solidarity.dll" as "VVFP Village Solidarity.txt" ("1", "0.5",
# "2.5"), which the companion reads at start (missing or unreadable: 1x).  The window's slider and the command line's
# --village-solidarity-strength set it.
_village_solidarity_strength: int | float = vv_village_scores.STRENGTH_DEFAULT


def set_village_solidarity_strength(value) -> int | float:
    """Choose Village Solidarity's strength (0.1 to 10 in steps of 0.1) for the next patch."""
    global _village_solidarity_strength
    if vv_village_scores.strength_tenths(value) is None:
        raise PatcherError(f"{vv_village_scores.SOLIDARITY_NAME}: the strength must be a number from 0.1 to 10 in "
                           f"steps of 0.1, not {value!r}. Nothing was written.")
    _village_solidarity_strength = vv_village_scores.strength_number(value)
    return _village_solidarity_strength


def village_solidarity_strength() -> int | float:
    """Village Solidarity's strength now (set_village_solidarity_strength)."""
    return _village_solidarity_strength


def _write_village_solidarity_choice(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    for feature in fun_patches:
        if not feature.id.endswith(vv_village_scores.SOLIDARITY_ROW_SUFFIX):
            continue
        for item in feature.raw.get("companion_files", []):
            if item.get("destination") != vv_village_scores.SOLIDARITY_DLL:
                continue
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            dll.parent.mkdir(parents=True, exist_ok=True)
            (dll.parent / vv_village_scores.SOLIDARITY_CHOICE_FILE).write_text(
                vv_village_scores.strength_text(_village_solidarity_strength) + "\n", encoding="ascii",
                newline="\n")

def _remove_unselected_companions(
    staging_folder: Path, build: Build, fun_patches: list[FunPatch]
) -> list[dict[str, str]]:
    """Delete, from the staged copy of the game folder, every file the patcher
    ships for THIS game that the selection does not ship.

    The output starts as a copy of the chosen game folder, so a patcher
    companion already in it (a folder that was patched before, or had a
    Modded folder's files copied in) would otherwise stay -- and a companion
    switches its feature on merely by being present: the Origins companion's
    bridges load any Fix Huts, Story, Cause of Death, Pathfinding... DLL they
    find beside the executable, which made an unticked patch keep running
    (Codex, #537). This predates the startup loader; the loader's own
    allowlist (STARTUP_LOADER_COMPANIONS) and the Origins bridges' check of it
    stop the loading, and this removes the files.

    Only the patcher's own files are touched, matched by the exact
    destinations of this game's catalog records and the startup loader:
    a companion DLL (every one is named "VVFP ...") by its name, and any other
    file the patcher adds as a NEW file (no preimage: never a replacement of
    a game file) only when it is byte for byte the file the patcher ships.
    Nothing else in the folder changes. Returns what was removed, for the
    patch log.

    The same match also removes the LOOSE copy an older patcher (v1.35.58 and
    earlier) left beside the executable of every one of those files, selected
    or not: the patcher's files now live in "Virtual Villagers Fun Patcher
    Files" (src/patcher_files.py), nothing loads the loose copies any more,
    and keeping them would leave every DLL in the folder twice. A file the
    game opens in place has no separate loose copy and is never touched here.
    """
    selected = {
        _safe_companion_destination(item["destination"]).as_posix().casefold()
        for feature in fun_patches
        for item in feature.raw.get("companion_files", [])
    }
    candidates: dict[str, dict[str, Any]] = {}
    for feature in _load_fun_patch_records():
        if feature.raw.get("game_id") != build.id:
            continue
        for item in feature.raw.get("companion_files", []):
            try:
                destination = _safe_companion_destination(item.get("destination"))
            except PatcherError:
                continue
            candidates.setdefault(destination.as_posix().casefold(), item)
    startup = _safe_companion_destination(STARTUP_LOADER_DLL)
    candidates.setdefault(startup.as_posix().casefold(), STARTUP_LOADER_COMPANION)
    # No Safeguards' companion is shipped by the patcher with its row (_attach_no_safeguards), never by a record.
    no_safeguards = _safe_companion_destination(NO_SAFEGUARDS_DLL)
    candidates.setdefault(no_safeguards.as_posix().casefold(), _no_safeguards_companion())
    # The third word's chain companion is shipped by the patcher with the rows that need it, never by a record.
    more = _safe_companion_destination(MORE_COMPANIONS_DLL)
    candidates.setdefault(more.as_posix().casefold(), _more_companions_companion())
    # So is the save root companion, with every build that ships a companion.
    if SAVE_FOLDER_RECORD.is_file():
        save_folder = _safe_companion_destination(SAVE_FOLDER_DLL)
        candidates.setdefault(save_folder.as_posix().casefold(), _save_folder_companion())
    removed: list[dict[str, str]] = []
    long_staging = patcher_files.long_path(staging_folder)

    def remove(relative: Path, item: dict[str, Any], reason: str) -> None:
        path = long_staging / relative
        if not path.is_file():
            return
        digest = sha256(path)
        name = relative.name
        is_companion_dll = name.casefold().endswith(".dll") and name.startswith("VVFP ")
        is_own_new_file = (
            not item.get("preimage_sha256")
            and digest == str(item.get("sha256", "")).upper()
        )
        if not (is_companion_dll or is_own_new_file):
            return
        path.unlink()
        removed.append({"path": relative.as_posix(), "sha256": digest, "reason": reason})

    for key, item in sorted(candidates.items()):
        if key not in selected:
            remove(
                _safe_companion_destination(item["destination"]),
                item,
                "a patcher file for a patch this build does not include",
            )
        legacy = _legacy_companion_destination(item["destination"])
        if legacy is not None:
            remove(
                legacy,
                item,
                "an older patcher's loose copy: the patcher's files are now in "
                f"'{patcher_files.PATCHER_FILES_FOLDER}'",
            )
    # Files of rows folded into another (no row ships them, so they are not the patcher's classified files any
    # more): removed from the patcher's folder, and an older patcher's loose copy, when byte for byte what it shipped.
    for destination, digest in RETIRED_PATCHER_FILES.get(build.id, ()):
        retired_item = {"destination": destination, "sha256": digest}
        for relative in (Path(patcher_files.PATCHER_FILES_FOLDER) / destination, Path(destination)):
            remove(relative, retired_item, "a file of a row folded into another (no longer shipped)")
    removed += _remove_legacy_collection_folder(long_staging)
    # The reports of the build the source folder came from (a folder an
    # earlier patcher produced): they describe that build, not this one, which
    # writes its own. The same files _patcher_owned_companion_keys owns on
    # overwrite: the transparency log by name, a patch log (under its name or
    # an older patcher's "<exe>.patch-log.json") only when the patcher signed
    # it, so a player's file of a similar name is kept.
    reports = [Path(patcher_files.TRANSPARENCY_FILENAME), Path(patcher_files.INSTALLED_PATCHES_FILENAME),
               Path(*patcher_files.INSTALLED_PATCHES_RELATIVE_PATH.parts)]
    for folder in (Path(), Path(patcher_files.PATCHER_FILES_FOLDER)):
        for log_path in _signed_patch_logs(long_staging / folder):
            reports.append(folder / log_path.name)
    for relative in reports:
        path = long_staging / relative
        if not path.is_file():
            continue
        digest = sha256(path)
        path.unlink()
        removed.append({
            "path": relative.as_posix(),
            "sha256": digest,
            "reason": "a report of the earlier build the source folder came from",
        })
    return removed


_LEGACY_COLLECTION_FILE = re.compile(
    r"(?i)^(?:[a-z0-9_]+\.cieg|manifest(?:-[a-z0-9_]+)?\.txt|living(?:-[a-z0-9_]+)?\.pak|pieces-[a-z0-9_]+\.pcb"
    r"|credits\.txt|problems\.txt|.+\.tmp)$")


def _legacy_collection_relative(relative: "str | os.PathLike[str]") -> bool:
    """A path (relative to the game folder) directly in the collection's folder under its older, long name."""
    parts = [part.casefold() for part in Path(relative).parts]
    return (len(parts) == 3 and parts[0] == patcher_files.PATCHER_FILES_FOLDER.casefold()
            and parts[1] == patcher_files.LEGACY_COLLECTION_FOLDER.casefold())


def _player_events_relative(relative: "str | os.PathLike[str]") -> bool:
    """A file Player Events compiled into the collection's folder ("Events\\pl_<x>.lst", "p<n>.cieg"...)."""
    import vv_player_events
    parts = Path(relative).parts
    return (len(parts) == 3 and parts[0].casefold() == patcher_files.PATCHER_FILES_FOLDER.casefold()
            and parts[1].casefold() == vv_player_events.COLLECTION_FOLDER.casefold()
            and vv_player_events._owned(parts[2]))


def _carry_over_player_files(output_folder: Path, staging_folder: Path, owned: set[str]) -> None:
    """Copy the player's files from the patched game folder being replaced into the new staging copy: every file
    the patcher does not own (`owned`, _patcher_owned_companion_keys), each at its own place, never over a file
    the staging copy already has.

    Never through a link (vv_long_paths.walk): rglob enters a junction, so a junction in the folder would have
    files from outside it copied in (or the walk loop).  apply_patch refuses such a folder first
    (_capture_tree_records), but the copy does not depend on that order.  A file at any length is copied (a
    player's file, or an older build's log, deeper than MAX_PATH)."""
    long_staging = patcher_files.long_path(staging_folder)
    for prior in vv_long_paths.walk(output_folder):
        relative = prior.relative_to(output_folder)
        if relative.as_posix().casefold() in owned:
            continue
        # The collection's older long-named folder and an earlier patch's Player Events files: the patcher's,
        # never the player's (this patch writes its own, with short names).
        if _legacy_collection_relative(relative) and _LEGACY_COLLECTION_FILE.match(relative.name):
            continue
        if _player_events_relative(relative):
            continue
        target = long_staging / relative
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(patcher_files.long_path(prior), target)


def _remove_legacy_collection_folder(game_folder: Path) -> list[dict[str, str]]:
    """The collection's folder under its older, long name ("Virtual Villagers Fun Patcher Files\\Island Event
    Collection", up to v1.35.97's path fix): every file in it the patcher or its companion wrote -- the events
    ("<id>.cieg", the player's "pl_*.cieg"), the manifests, the living packs, the pieces, Credits.txt and
    Problems.txt -- is removed (nothing reads them now: the collection is in "Events" with short names), and the
    folder too once it is empty.  A file of any other name is left where it is.  Returns what was removed."""
    folder = patcher_files.long_path(game_folder) / patcher_files.PATCHER_FILES_FOLDER \
        / patcher_files.LEGACY_COLLECTION_FOLDER
    removed: list[dict[str, str]] = []
    if not folder.is_dir():
        return removed
    for path in sorted(folder.iterdir(), key=lambda p: p.name):
        if not path.is_file() or not _LEGACY_COLLECTION_FILE.match(path.name):
            continue
        digest = sha256(path)
        path.unlink()
        removed.append({
            "path": (PurePosixPath(patcher_files.PATCHER_FILES_FOLDER) / patcher_files.LEGACY_COLLECTION_FOLDER
                     / path.name).as_posix(),
            "sha256": digest,
            "reason": "the Isola Grand Event Collection's older folder: its files now have short names in "
                      f"'{patcher_files.PATCHER_FILES_FOLDER}\\Events'",
        })
    try:
        folder.rmdir()
    except OSError:
        pass                                          # something else is in it: kept
    return removed


def _signed_patch_logs(folder: Path) -> list[Path]:
    """The patch logs directly in `folder` -- under this patcher's name or an
    older patcher's "<exe>.patch-log.json" -- that the patcher signed
    (_log_data), sorted by name. A player's file of a similar name is not one."""
    found: list[Path] = []
    try:
        entries = sorted(Path(folder).iterdir(), key=lambda path: path.name)
    except OSError:
        return found
    for path in entries:
        if not patcher_files.is_patch_log_name(path.name) or not path.is_file():
            continue
        try:
            log = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(log, dict) and log.get("patcher") == "Virtual Villagers Fun Patcher":
            found.append(path)
    return found


def _patcher_owned_companion_keys(build: Build, output_folder: Path) -> set[str]:
    """Casefolded relative paths of every companion the patcher may install.

    Two sources, so nothing the patcher put there can masquerade as a user
    file on overwrite: every companion destination in this game's catalog
    (public and internal records), and every companion the earlier install's
    own patch log recorded -- which also covers a feature that has since been
    retired from the catalog.

    The Expanded-only Time Warp records are deliberately not loaded: the
    release archive does not ship their artifacts (loading them raises there),
    and the Expanded modes they belong to are no longer public. Anything such
    a build installed is still named in its own patch log.
    """
    # The game-start loader is added by the patcher itself, not by a record.
    # Every item is owned both where it is installed now (the patcher's
    # folder) and where a v1.35.58-or-earlier patcher wrote it, loose beside
    # the executable: an upgrade drops the loose copy instead of carrying it
    # over as if the player had made it.
    owned: set[str] = set()

    def own(destination: Any) -> None:
        try:
            owned.add(_safe_companion_destination(destination).as_posix().casefold())
            legacy = _legacy_companion_destination(destination)
        except PatcherError:
            return
        if legacy is not None:
            owned.add(legacy.as_posix().casefold())

    own(STARTUP_LOADER_DLL)
    # ...and the other companions the patcher adds on its own, never by a record (_attach_no_safeguards,
    # _attach_more_companions), as _remove_unselected_companions counts them.
    own(NO_SAFEGUARDS_DLL)
    own(MORE_COMPANIONS_DLL)
    own(SAVE_FOLDER_DLL)
    # Player Events' own files (vv_player_events.install / install_references): the patcher writes them every time,
    # so the earlier build's are never the player's.  (Copies of the player's own event files there keep their
    # names and are not claimed: the originals are elsewhere and the next install copies them again.)
    import vv_player_events
    for name in (vv_player_events.PROMPT_NAME, "Player Events Report.txt", *vv_player_events.OWNER_FILES,
                 *vv_player_events.LEGACY_INSTALLED_NAMES):
        own(f"{vv_player_events.INSTALLED_FOLDER}/{name}")
    # The setting files the patcher itself writes beside their companions (no record ships them, so neither the
    # catalog nor a patch log names them): owned too, so a re-patch that leaves their row out drops them, loose
    # (an older patcher's layout) or in the patcher's folder, instead of carrying them over as the player's.
    for setting in (LOUDER_FLUTES_CHOICE_FILE, ISLAND_FREQUENCY_CHOICE_FILE, MEAL_SCALE_CHOICE_FILE,
                    UNICODE_FONT_CHOICE_FILE, MORE_COMPANIONS_CHOICE_FILE, vv_village_scores.SOLIDARITY_CHOICE_FILE,
                    SKIN_TONES_CHOICE_FILE, SKIN_TONES_RANDOM_FILE, SKIN_TONES_TWINS_FILE, SHARP_PICTURE_FILE, SHARP_PICTURE_INI,
                    HEATHEN_BIRTHS_FILE, MAX_DIVINE_ENERGY_FILE,
                    HEATHEN_ARRIVALS_FILE, HEATHEN_OPTIONS_FILE, *(slider.choice_file for slider in RUNTIME_SLIDERS)):
        own(setting)
    for feature in _load_fun_patch_records():
        if feature.raw.get("game_id") != build.id:
            continue
        for item in feature.raw.get("companion_files", []):
            own(item.get("destination"))
    # The two reports, wherever this or an older patcher wrote them: they
    # describe the previous build, and the new build writes its own.
    owned.add(patcher_files.TRANSPARENCY_RELATIVE_PATH.as_posix().casefold())
    owned.add(patcher_files.TRANSPARENCY_FILENAME.casefold())
    # ...and the installed patches' list, which describes the previous build too.
    owned.add(patcher_files.INSTALLED_PATCHES_RELATIVE_PATH.as_posix().casefold())
    owned.add(patcher_files.INSTALLED_PATCHES_FILENAME.casefold())
    # Read through long_path; only a file that is the patcher's own log
    # (_log_data signs every one) is owned, under its name or an older
    # patcher's "<exe>.patch-log.json": a re-patch replaces the older name.
    long_output = patcher_files.long_path(output_folder)
    patch_logs = [
        *_signed_patch_logs(long_output),
        *_signed_patch_logs(long_output / patcher_files.PATCHER_FILES_FOLDER),
    ]
    for log_path in patch_logs:
        try:
            log = json.loads(log_path.read_text(encoding="utf-8"))
            records = log.get("companion_files", [])
        except (OSError, ValueError, AttributeError):
            continue
        owned.add(log_path.relative_to(long_output).as_posix().casefold())
        # The log records absolute paths. Resolve them against the folder the
        # log itself says it was published to, so an install moved since then
        # (both folders relocated together) still names its own companions.
        bases = [output_folder]
        recorded = log.get("output_path")
        if isinstance(recorded, str) and recorded:
            bases.insert(0, Path(recorded).parent)
        for record in records if isinstance(records, list) else ():
            for base in bases:
                try:
                    _, key = _companion_relative_destination(
                        Path(record["path"]), base
                    )
                except (PatcherError, KeyError, TypeError):
                    continue
                owned.add(key)
                break
    return owned


def _companion_relative_destination(path: Path, output_folder: Path) -> tuple[Path, str]:
    """Return a normalized full relative destination and its comparison key.

    Companion records may be absolute while a tree is staged.  Verification
    must retain directory identity (``a/X.dll`` and ``b/X.dll`` are distinct)
    and only collapse repeated writes to the same normalized destination.
    """
    root = patcher_files.plain_path(Path(output_folder).resolve())
    candidate = patcher_files.plain_path(path)
    try:
        relative = Path(os.path.relpath(str(candidate), str(root)))
    except (OSError, ValueError) as exc:
        raise PatcherError(f"Companion destination cannot be normalized: {path}") from exc
    if relative.is_absolute() or ".." in relative.parts:
        raise PatcherError(f"Companion destination escapes output folder: {path}")
    normalized = Path(*[part for part in relative.parts if part not in ("", ".")])
    if not normalized.parts:
        raise PatcherError(f"Companion destination is empty: {path}")
    return normalized, normalized.as_posix().casefold()


def _verify_final_companion_records(
    output_folder: Path, records: list[dict[str, str]]
) -> None:
    """Verify only the final writer for each complete relative destination.

    Intermediate records are still validated while staging.  At publication,
    repeated records for one destination are intentionally reduced to the last
    writer; records in different directories remain independent.
    """
    final: dict[str, tuple[Path, dict[str, str]]] = {}
    for item in records:
        relative, key = _companion_relative_destination(Path(item["path"]), output_folder)
        final[key] = (relative, item)
    for relative, item in final.values():
        destination = patcher_files.long_path(output_folder) / relative
        expected = str(item["sha256"]).upper()
        if not destination.is_file() or sha256(destination) != expected:
            raise PatcherError(
                f"Post-publish companion verification failed: {relative.as_posix()}"
            )
        if "size" in item and destination.stat().st_size != int(item["size"]):
            raise PatcherError(
                f"Post-publish companion size verification failed: {relative.as_posix()}"
            )


def _capture_tree_records(root: Path) -> list[dict[str, Any]]:
    snapshot = _capture_tree_snapshot(root)
    return [
        {
            "relative_path": item["relative_path"],
            "original_path": str(Path(root) / item["relative_path"]),
            "sha256": item["sha256"],
            "size": item["size"],
        }
        for item in snapshot.get("entries", [])
        if item.get("type") == "file"
    ]


def _tree_records_match(root: Path, records: list[dict[str, Any]]) -> bool:
    if not records and not os.path.lexists(root):
        return True
    if not records and os.path.lexists(root):
        try:
            snapshot = _capture_tree_snapshot(root)
        except PatcherError:
            return False
        return not snapshot.get("entries")
    try:
        snapshot = _capture_tree_snapshot(root)
    except PatcherError:
        return False
    expected = {str(item["relative_path"]): item for item in records}
    actual = {
        str(item["relative_path"]): item
        for item in snapshot.get("entries", [])
        if item.get("type") == "file"
    }
    if set(actual) != set(expected):
        return False
    return all(
        str(item.get("sha256", "")).upper() == str(expected[rel]["sha256"]).upper()
        and int(item.get("size", -1)) == int(expected[rel]["size"])
        for rel, item in actual.items()
    )


def _read_recovery_file(path: Path) -> tuple[bytes, os.stat_result]:
    """Read one owned recovery file with no-follow identity checks."""
    path = patcher_files.long_path(path)
    try:
        before = os.lstat(path)
    except OSError as exc:
        raise PatcherError(f"Recovery file cannot be inspected: {path}") from exc
    attrs = int(getattr(before, "st_file_attributes", 0))
    junction = False
    if hasattr(path, "is_junction"):
        try:
            junction = bool(path.is_junction())
        except OSError:
            junction = True
    if attrs & 0x400 or stat.S_ISLNK(before.st_mode) or junction or not stat.S_ISREG(before.st_mode):
        raise PatcherError(f"Recovery file is not a regular non-reparse file: {path}")
    flags = os.O_RDONLY | int(getattr(os, "O_BINARY", 0)) | int(getattr(os, "O_NOFOLLOW", 0))
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise PatcherError(f"Recovery file cannot be opened without following links: {path}") from exc
    try:
        opened = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size) != (opened.st_dev, opened.st_ino, opened.st_size):
            raise PatcherError(f"Recovery file changed before hashing: {path}")
        with os.fdopen(fd, "rb", closefd=True) as handle:
            fd = -1
            data = handle.read()
            after_open = os.fstat(handle.fileno())
        if (before.st_dev, before.st_ino, before.st_size) != (
            after_open.st_dev, after_open.st_ino, after_open.st_size
        ) or len(data) != before.st_size:
            raise PatcherError(f"Recovery file changed while hashing: {path}")
    finally:
        if fd != -1:
            os.close(fd)
    try:
        after = os.lstat(path)
    except OSError as exc:
        raise PatcherError(f"Recovery file disappeared after hashing: {path}") from exc
    if (before.st_dev, before.st_ino, before.st_size) != (after.st_dev, after.st_ino, after.st_size):
        raise PatcherError(f"Recovery file changed after hashing: {path}")
    return data, before


def _capture_tree_snapshot(root: Path) -> dict[str, Any]:
    """Capture a complete tree with explicit no-follow enumeration.

    Walked through long_path, so a file deeper than MAX_PATH is read like any
    other; the snapshot records only paths relative to `root`."""
    root = patcher_files.long_path(root)
    if not os.path.lexists(root):
        return {"exists": False, "entries": []}

    def reject_entry(path: Path, info: os.stat_result) -> None:
        attrs = int(getattr(info, "st_file_attributes", 0))
        junction = False
        if hasattr(path, "is_junction"):
            try:
                junction = bool(path.is_junction())
            except OSError:
                junction = True
        if attrs & 0x400 or stat.S_ISLNK(info.st_mode) or junction:
            raise PatcherError(f"Reparse/symlink entry rejected: {path}")

    try:
        root_info = os.lstat(root)
    except OSError as exc:
        raise PatcherError(f"Cannot inspect snapshot root: {root}") from exc
    reject_entry(root, root_info)
    if not stat.S_ISDIR(root_info.st_mode):
        raise PatcherError(f"Destination snapshot root is not a directory: {root}")

    entries: list[dict[str, Any]] = []
    seen: set[str] = set()

    def walk(directory: Path, relative_parent: str = "") -> None:
        try:
            before_directory = os.lstat(directory)
        except OSError as exc:
            raise PatcherError(f"Cannot inspect snapshot directory: {directory}") from exc
        reject_entry(directory, before_directory)
        if not stat.S_ISDIR(before_directory.st_mode):
            raise PatcherError(f"Snapshot directory changed type: {directory}")
        try:
            with os.scandir(directory) as scan:
                children = sorted(list(scan), key=lambda item: (item.name.casefold(), item.name))
                for entry in children:
                    rel = f"{relative_parent}/{entry.name}" if relative_parent else entry.name
                    normalized = Path(rel).as_posix().casefold()
                    if not normalized or normalized in seen or Path(rel).is_absolute() or ".." in Path(rel).parts:
                        raise PatcherError(f"Unsafe or colliding snapshot path: {rel}")
                    seen.add(normalized)
                    try:
                        # DirEntry.stat on Windows may expose zero file
                        # identity fields; lstat is the authoritative no-follow
                        # identity used for the before/after race check.
                        before = os.lstat(entry.path)
                    except OSError as exc:
                        raise PatcherError(f"Cannot inspect snapshot entry: {entry.path}") from exc
                    reject_entry(Path(entry.path), before)
                    if stat.S_ISDIR(before.st_mode):
                        entries.append({"relative_path": rel.replace("\\", "/"), "type": "dir"})
                        walk(Path(entry.path), rel)
                    elif stat.S_ISREG(before.st_mode):
                        flags = os.O_RDONLY | int(getattr(os, "O_BINARY", 0)) | int(getattr(os, "O_NOFOLLOW", 0))
                        try:
                            fd = os.open(entry.path, flags)
                        except OSError as exc:
                            raise PatcherError(f"Cannot open snapshot file without following links: {entry.path}") from exc
                        try:
                            opened = os.fstat(fd)
                            if (before.st_dev, before.st_ino, before.st_size) != (
                                opened.st_dev, opened.st_ino, opened.st_size
                            ) or not stat.S_ISREG(opened.st_mode):
                                raise PatcherError(f"Snapshot file identity changed before hashing: {entry.path}")
                            with os.fdopen(fd, "rb", closefd=True) as handle:
                                fd = -1
                                data = handle.read()
                                after_open = os.fstat(handle.fileno())
                            if (before.st_dev, before.st_ino, before.st_size) != (
                                after_open.st_dev, after_open.st_ino, after_open.st_size
                            ) or not stat.S_ISREG(after_open.st_mode):
                                raise PatcherError(f"Snapshot file identity changed while hashing: {entry.path}")
                        finally:
                            if fd != -1:
                                os.close(fd)
                        try:
                            after = os.lstat(entry.path)
                        except OSError as exc:
                            raise PatcherError(f"Snapshot entry disappeared: {entry.path}") from exc
                        reject_entry(Path(entry.path), after)
                        if (before.st_dev, before.st_ino, before.st_size) != (
                            after.st_dev, after.st_ino, after.st_size
                        ) or len(data) != before.st_size:
                            raise PatcherError(f"Snapshot entry changed during hashing: {entry.path}")
                        entries.append(
                            {
                                "relative_path": rel.replace("\\", "/"),
                                "type": "file",
                                "size": len(data),
                                "sha256": hashlib.sha256(data).hexdigest().upper(),
                            }
                        )
                    else:
                        raise PatcherError(f"Unsupported snapshot entry type: {entry.path}")
            after_directory = os.lstat(directory)
            reject_entry(directory, after_directory)
            if (before_directory.st_dev, before_directory.st_ino, before_directory.st_mode) != (
                after_directory.st_dev, after_directory.st_ino, after_directory.st_mode
            ):
                raise PatcherError(f"Snapshot directory identity changed during enumeration: {directory}")
        except OSError as exc:
            raise PatcherError(f"Cannot enumerate snapshot directory: {directory}") from exc

    walk(root)
    return {"exists": True, "entries": entries}


_PLAYTEST_SAVE_SUFFIXES = {".ldw", ".sav", ".save", ".savegame"}
_PLAYTEST_SAVE_PARTS = {"save", "saves", "savegames", "savedgames"}


def _validate_time_warp_playtest_source_tree(source_folder: Path) -> None:
    """Reject save-like or reparse content before hidden playtest staging."""
    snapshot = _capture_tree_snapshot(source_folder)
    if not snapshot.get("exists"):
        raise PatcherError("Expanded Time Warp playtest source folder is unavailable.")
    for entry in snapshot.get("entries", []):
        relative = str(entry.get("relative_path", ""))
        path = Path(relative)
        parts = {part.casefold() for part in path.parts}
        if (
            parts & _PLAYTEST_SAVE_PARTS
            or (
                entry.get("type") == "file"
                and path.suffix.casefold() in _PLAYTEST_SAVE_SUFFIXES
            )
        ):
            raise PatcherError(
                f"Expanded Time Warp playtest source contains save-like content: {relative}"
            )


def _tree_snapshot_matches(root: Path, snapshot: dict[str, Any]) -> bool:
    try:
        actual = _capture_tree_snapshot(root)
    except PatcherError:
        return False
    expected = {str(item["relative_path"]): item for item in snapshot.get("entries", [])}
    got = {str(item["relative_path"]): item for item in actual.get("entries", [])}
    if bool(actual.get("exists")) != bool(snapshot.get("exists")) or set(expected) != set(got):
        return False
    for rel, item in expected.items():
        current = got[rel]
        if item.get("type") != current.get("type"):
            return False
        if item.get("type") == "file" and (
            int(item.get("size", -1)) != int(current.get("size", -2))
            or str(item.get("sha256", "")).upper() != str(current.get("sha256", "")).upper()
        ):
            return False
    return True


def _clear_readonly(path: Path) -> None:
    """Clear Windows' read-only attribute so an owned entry can be removed.

    A game folder copied from a read-only install (the owner keeps "Read-Only
    Vanilla" copies) carries FILE_ATTRIBUTE_READONLY into the output -- e.g.
    Images\\DRM -- and Windows then refuses rmdir/unlink with "Access is
    denied", so re-creating an output over an earlier one failed.  Only the
    read-only bit is changed, never on a link (callers have already rejected
    reparse points), and only for an entry about to be removed.
    """
    info = os.lstat(path)
    if int(getattr(info, "st_file_attributes", 0)) & 0x1 or not info.st_mode & stat.S_IWRITE:
        os.chmod(path, stat.S_IMODE(info.st_mode) | stat.S_IWRITE)


def _cleanup_owned_tree(root: Path) -> None:
    """Remove an inventory-owned tree bottom-up without following links
    (through long_path, so no file is too deep to remove)."""
    root = patcher_files.long_path(root)
    if not os.path.lexists(root):
        return

    def reject(path: Path, info: os.stat_result) -> None:
        attrs = int(getattr(info, "st_file_attributes", 0))
        junction = bool(path.is_junction()) if hasattr(path, "is_junction") else False
        if attrs & 0x400 or stat.S_ISLNK(info.st_mode) or junction:
            raise PatcherError(f"Owned cleanup encountered reparse/symlink: {path}")

    root_info = os.lstat(root)
    reject(root, root_info)
    if not stat.S_ISDIR(root_info.st_mode):
        raise PatcherError(f"Owned cleanup root is not a directory: {root}")

    def remove_dir(directory: Path) -> None:
        before_dir = os.lstat(directory)
        reject(directory, before_dir)
        if not stat.S_ISDIR(before_dir.st_mode):
            raise PatcherError(f"Owned cleanup directory changed type: {directory}")
        with os.scandir(directory) as scan:
            children = sorted(list(scan), key=lambda item: (item.name.casefold(), item.name))
        for entry in children:
            path = Path(entry.path)
            before = os.lstat(path)
            reject(path, before)
            if stat.S_ISDIR(before.st_mode):
                remove_dir(path)
                after = os.lstat(path)
                reject(path, after)
                if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
                    raise PatcherError(f"Owned cleanup directory identity changed: {path}")
                _clear_readonly(path)
                path.rmdir()
            elif stat.S_ISREG(before.st_mode):
                after = os.lstat(path)
                reject(path, after)
                if (before.st_dev, before.st_ino, before.st_size) != (after.st_dev, after.st_ino, after.st_size):
                    raise PatcherError(f"Owned cleanup file changed: {path}")
                _clear_readonly(path)
                path.unlink()
            else:
                raise PatcherError(f"Owned cleanup encountered unsupported type: {path}")
        after_dir = os.lstat(directory)
        reject(directory, after_dir)
        if (before_dir.st_dev, before_dir.st_ino) != (after_dir.st_dev, after_dir.st_ino):
            raise PatcherError(f"Owned cleanup root identity changed: {directory}")

    remove_dir(root)
    _clear_readonly(root)
    root.rmdir()


def _write_recovery_report(
    recovery_dir: Path,
    operation: str,
    records: list[dict[str, Any]],
    backup_root: Path | None,
    *,
    destination_root: Path | None = None,
    destination_snapshot: dict[str, Any] | None = None,
    restored_snapshot: dict[str, Any] | None = None,
    destination_precondition: dict[str, Any] | None = None,
    staged_copy_root: Path | None = None,
    failed_publication_root: Path | None = None,
) -> Path:
    recovery_dir.mkdir(parents=True, exist_ok=True)
    if destination_root is None or destination_precondition is None or destination_snapshot is None:
        raise PatcherError("Strict recovery report requires destination state snapshots.")
    if operation not in {"install", "remove"}:
        raise PatcherError("Unsupported recovery report operation.")
    # The v3 operation names are deliberately distinct from the old generic
    # install/remove aliases.  The operation is derived from the immutable
    # pre-mutation destination state, never from a failure-time tree.
    if operation == "remove":
        report_operation = "removal"
    elif destination_precondition.get("exists"):
        report_operation = "install_existing"
    else:
        report_operation = "install_new"

    def relative_owned(path: Path | None) -> str | None:
        # long_path: a retained member deeper than MAX_PATH exists too (Codex, PR #752).
        if path is None or not os.path.lexists(patcher_files.long_path(path)):
            return None
        try:
            return Path(path).absolute().relative_to(recovery_dir.absolute()).as_posix()
        except ValueError as exc:
            raise PatcherError("Recovery report attempted to record an old or foreign sibling path.") from exc

    def owned_snapshot(path: Path | None) -> dict[str, Any] | None:
        return (_capture_tree_snapshot(path)
                if path is not None and os.path.lexists(patcher_files.long_path(path)) else None)

    members: list[dict[str, Any]] = []
    for item in records:
        rel = str(item["relative_path"])
        backup_path = (
            Path(str(item["backup_path"]))
            if item.get("backup_path")
            else ((backup_root / rel) if backup_root is not None else None)
        )
        if backup_path is not None and not os.path.lexists(patcher_files.long_path(backup_path)):
            raise PatcherError("Recovery report backup member is missing at final retained location.")
        backup_data = _read_recovery_file(backup_path)[0] if backup_path is not None else None
        members.append(
            {
                "original_path": item.get("original_path"),
                "original_sha256": item.get("sha256"),
                "original_size": item.get("size"),
                "backup_relative_path": (
                    relative_owned(backup_path) if backup_path is not None else None
                ),
                "backup_sha256": (
                    hashlib.sha256(backup_data).hexdigest().upper() if backup_data is not None else None
                ),
                "backup_size": len(backup_data) if backup_data is not None else None,
                "relative_path": rel,
            }
        )
    report = recovery_dir / "recovery-report.json"
    backup_rel = relative_owned(backup_root)
    failed_rel = relative_owned(failed_publication_root)
    stage_rel = relative_owned(staged_copy_root)
    ownership = {
        "recovery_root": ".",
        "report_path": "recovery-report.json",
        "original_backup_root": {"path": backup_rel, "snapshot": owned_snapshot(backup_root)},
        "failed_publication_root": {"path": failed_rel, "snapshot": owned_snapshot(failed_publication_root)},
        "retained_removal_stage_root": {"path": stage_rel, "snapshot": owned_snapshot(staged_copy_root)},
        "replay_stage_root": {"path": None, "snapshot": {"exists": False, "entries": []}},
    }
    owned_files: list[str] = []
    for root_path in (backup_root, failed_publication_root, staged_copy_root):
        if root_path is not None and os.path.lexists(patcher_files.long_path(root_path)):
            snap = _capture_tree_snapshot(root_path)
            owned_files.extend(
                f"{Path(relative_owned(root_path) or '.').as_posix().rstrip('./')}/{item['relative_path']}".strip("/")
                for item in snap.get("entries", [])
            )
    ownership["owned_files"] = sorted(set(owned_files))
    initial_state = (
        {"kind": "tree", "snapshot": destination_precondition}
        if destination_precondition.get("exists")
        else {"kind": "absent"}
    )
    retry_state = (
        {"kind": "tree", "snapshot": destination_snapshot}
        if destination_snapshot.get("exists")
        else {"kind": "absent"}
    )
    payload: dict[str, Any] = {
        "schema_version": 3,
        "operation": report_operation,
        "destination": {
            "root": str(destination_root),
            "initial_state": initial_state,
            "retry_state": retry_state,
            "failure_diagnostic": destination_snapshot,
        },
        "ownership": ownership,
        "members": members,
        "restored_state": restored_snapshot,
    }
    _atomic_write_recovery_json(report, payload)
    # Re-open and validate the exact emitted schema before returning it.
    report_bytes, _ = _read_recovery_file(report)
    _validate_vv4_recovery_payload(json.loads(report_bytes.decode("utf-8")), recovery_dir)
    return report


def _atomic_write_recovery_json(path: Path, payload: dict[str, Any]) -> None:
    """Write recovery evidence atomically without following untrusted paths."""
    path = Path(path)
    staged_report = path.parent / f".{path.name}-{uuid.uuid4().hex}.tmp"
    data = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    with staged_report.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(staged_report, path)


def _validate_vv4_recovery_payload(payload: dict[str, Any], recovery_root: Path) -> None:
    """Strictly validate the v3 production recovery schema before replay."""
    if not isinstance(payload, dict):
        raise PatcherError("Recovery report is not an object.")
    required = {"schema_version", "operation", "destination", "ownership", "members", "restored_state"}
    if set(payload) != required or payload.get("schema_version") != 3:
        raise PatcherError("Recovery report schema is unsupported or ambiguous.")
    operation = payload.get("operation")
    if operation not in {"install_new", "install_existing", "removal"}:
        raise PatcherError("Recovery operation is unsupported.")
    destination = payload["destination"]
    if not isinstance(destination, dict) or set(destination) != {"root", "initial_state", "retry_state", "failure_diagnostic"}:
        raise PatcherError("Recovery destination contract is incomplete.")
    if not isinstance(destination["root"], str) or not destination["root"]:
        raise PatcherError("Recovery destination root is invalid.")

    def validate_state(value: Any, *, allow_absent: bool = True) -> None:
        if not isinstance(value, dict) or "kind" not in value:
            raise PatcherError("Recovery destination state is malformed.")
        kind = value["kind"]
        if kind == "absent":
            if set(value) != {"kind"}:
                raise PatcherError("Absent recovery destination state has extra fields.")
            if not allow_absent:
                raise PatcherError("Recovery destination state cannot be absent.")
        elif kind == "tree":
            if set(value) != {"kind", "snapshot"}:
                raise PatcherError("Tree recovery destination state has extra fields.")
            snap = value.get("snapshot")
            if not isinstance(snap, dict) or set(snap) != {"exists", "entries"} or not snap.get("exists"):
                raise PatcherError("Recovery tree state is malformed.")
        else:
            raise PatcherError("Recovery destination state kind is unsupported.")

    validate_state(destination["initial_state"])
    validate_state(destination["retry_state"])
    failure = destination["failure_diagnostic"]
    if not isinstance(failure, dict) or set(failure) != {"exists", "entries"}:
        raise PatcherError("Recovery failure diagnostic snapshot is malformed.")
    restored = payload["restored_state"]
    if restored is not None and (not isinstance(restored, dict) or set(restored) != {"exists", "entries"}):
        raise PatcherError("Recovery restored-state snapshot is malformed.")
    initial = destination["initial_state"]
    if operation == "install_new" and initial.get("kind") != "absent":
        raise PatcherError("install_new requires an immutable absent destination precondition.")
    if operation != "install_new" and initial.get("kind") != "tree":
        raise PatcherError("This recovery operation requires an immutable owned tree precondition.")

    ownership = payload["ownership"]
    ownership_keys = {
        "recovery_root", "report_path", "original_backup_root", "failed_publication_root",
        "retained_removal_stage_root", "replay_stage_root", "owned_files",
    }
    if not isinstance(ownership, dict) or set(ownership) != ownership_keys:
        raise PatcherError("Recovery ownership inventory is incomplete.")
    if ownership["recovery_root"] != "." or ownership["report_path"] != "recovery-report.json":
        raise PatcherError("Recovery ownership root/report relationship is invalid.")
    if not isinstance(ownership["owned_files"], list) or any(not isinstance(x, str) for x in ownership["owned_files"]):
        raise PatcherError("Recovery owned-file inventory is malformed.")

    def validate_owned_area(area: Any) -> None:
        if not isinstance(area, dict) or set(area) != {"path", "snapshot"}:
            raise PatcherError("Recovery owned-area inventory is malformed.")
        path = area["path"]
        snap = area["snapshot"]
        if path is None:
            if snap is not None and snap != {"exists": False, "entries": []}:
                raise PatcherError("Absent recovery owned area has a snapshot.")
            return
        rel = Path(str(path))
        if rel.is_absolute() or ".." in rel.parts or rel.as_posix().casefold() in {"", "."}:
            raise PatcherError("Recovery owned-area path is unsafe.")
        if not isinstance(snap, dict) or set(snap) != {"exists", "entries"} or not snap.get("exists"):
            raise PatcherError("Recovery owned-area snapshot is missing.")
        if not _tree_snapshot_matches(recovery_root / rel, snap):
            raise PatcherError("Recovery owned-area snapshot does not match disk.")

    for key in ("original_backup_root", "failed_publication_root", "retained_removal_stage_root", "replay_stage_root"):
        validate_owned_area(ownership[key])

    members = payload["members"]
    if not isinstance(members, list) or not members:
        raise PatcherError("Recovery report has no recoverable members.")
    member_keys = {"original_path", "original_sha256", "original_size", "backup_relative_path", "backup_sha256", "backup_size", "relative_path"}
    backup_area = ownership["original_backup_root"]["path"]
    seen: set[str] = set()
    for item in members:
        if not isinstance(item, dict) or set(item) != member_keys:
            raise PatcherError("Recovery member schema is malformed.")
        rel = Path(str(item["relative_path"]))
        key = rel.as_posix().casefold()
        if not key or key in seen or rel.is_absolute() or ".." in rel.parts:
            raise PatcherError("Recovery member path is unsafe or duplicated.")
        seen.add(key)
        backup_rel = item["backup_relative_path"]
        if backup_area is None or not isinstance(backup_rel, str):
            raise PatcherError("Recovery member has no owned backup path.")
        expected_backup = (Path(str(backup_area)) / Path(backup_rel).relative_to(Path(str(backup_area)))).as_posix()
        if expected_backup.casefold() not in {str(x).casefold() for x in ownership["owned_files"]}:
            raise PatcherError("Recovery member backup is absent from the ownership inventory.")
        if not isinstance(item["original_sha256"], str) or len(item["original_sha256"]) != 64:
            raise PatcherError("Recovery member hash is malformed.")

    # The root inventory may contain only declared owned areas plus the report;
    # any other descendant is foreign material and must remain untouched.
    root_snapshot = _capture_tree_snapshot(recovery_root)
    declared_prefixes = [
        str(area["path"]).rstrip("/")
        for area in ownership.values()
        if isinstance(area, dict) and "path" in area and area.get("path")
    ]
    for entry in root_snapshot.get("entries", []):
        rel = str(entry["relative_path"])
        if rel == "recovery-report.json":
            continue
        if not any(rel == prefix or rel.startswith(prefix + "/") for prefix in declared_prefixes):
            raise PatcherError("Recovery root contains unknown material.")


def _validate_recovery_root_no_follow(root: Path) -> None:
    """Validate the caller-supplied recovery root before opening its report."""
    try:
        info = os.lstat(root)
    except OSError as exc:
        raise PatcherError("Recovery root is missing or inaccessible.") from exc
    attrs = int(getattr(info, "st_file_attributes", 0))
    if attrs & 0x400 or stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise PatcherError("Recovery root is a reparse/symlink or wrong type.")
    if os.name == "nt":
        try:
            import ctypes
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            create = kernel32.CreateFileW
            create.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
            create.restype = ctypes.c_void_p
            close = kernel32.CloseHandle
            close.argtypes = [ctypes.c_void_p]
            handle = create(str(root), 0x80000000, 0x00000007, None, 3, 0x02000000 | 0x00200000, None)
            if handle in (None, ctypes.c_void_p(-1).value):
                raise PatcherError("Windows no-follow recovery root handle could not be opened.")
            try:
                get_attrs = kernel32.GetFileAttributesW
                get_attrs.argtypes = [ctypes.c_wchar_p]
                get_attrs.restype = ctypes.c_uint32
                win_attrs = int(get_attrs(str(root)))
                if win_attrs == 0xFFFFFFFF or win_attrs & 0x400:
                    raise PatcherError("Windows recovery root is reparse or inaccessible.")
            finally:
                close(handle)
        except PatcherError:
            raise
        except Exception as exc:
            raise PatcherError("Windows no-follow recovery root validation failed.") from exc


def _companion_hash_matches(path: Path, expected_hash: str) -> bool:
    return path.is_file() and sha256(path) == expected_hash.upper()


def _stage_companion_file(source: Path, destination_parent: Path, expected_hash: str) -> Path:
    """Copy and fsync one verified sibling stage file on the destination volume."""
    destination_parent.mkdir(parents=True, exist_ok=True)
    fd, raw_stage = tempfile.mkstemp(
        prefix=f".{source.name}.", suffix=".vvfp-stage", dir=str(destination_parent)
    )
    stage = Path(raw_stage)
    try:
        os.close(fd)
        shutil.copy2(source, stage)
        with stage.open("r+b") as handle:
            os.fsync(handle.fileno())
        if not _companion_hash_matches(stage, expected_hash):
            raise PatcherError(
                f"Companion staged verification failed: {stage}"
            )
        return stage
    except Exception:
        try:
            stage.unlink()
        except OSError:
            pass
        raise


def _vv4_generated_companion_path(item: dict[str, Any]) -> tuple[Path, tempfile.TemporaryDirectory | None]:
    """Materialize the VV4 candidate companion from the pinned builder only."""
    if item.get("source") != "generated:vv4_full_heal_companion":
        source = (ROOT / str(item["source"])).resolve()
        return source, None
    import importlib.util
    builder_path = ROOT / "scripts" / "build_vv4_full_heal_candidate.py"
    spec = importlib.util.spec_from_file_location("vv4_full_heal_builder_companion", builder_path)
    if spec is None or spec.loader is None:
        raise PatcherError("VV4 Full Heal companion builder is unavailable.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    base_path = ROOT / str(item["restore_source"])
    if not base_path.is_file() or sha256(base_path) != str(item["preimage_sha256"]).upper():
        raise PatcherError("VV4 Full Heal companion parent preimage is missing or corrupt.")
    candidate, digest = module.build_resource_only_companion(base_path.read_bytes())
    if digest != str(item["sha256"]).upper() or len(candidate) != int(item["size"]):
        raise PatcherError("VV4 Full Heal emitted companion identity is not pinned.")
    temp = tempfile.TemporaryDirectory(prefix="vv4-full-heal-companion-")
    path = Path(temp.name) / "VVFP Origins Icons.dll"
    path.write_bytes(candidate)
    return path, temp


def _atomic_companion_replace(
    source: Path,
    destination: Path,
    *,
    source_hash: str,
    preimage_hash: str | None,
    feature_id: str,
) -> None:
    """Atomically install/restore a companion while preserving a verified backup."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_hash = source_hash.upper()
    preimage_hash = preimage_hash.upper() if preimage_hash else None
    destination_exists = destination.exists()
    before_hash: str | None = None
    if preimage_hash:
        if not _companion_hash_matches(destination, preimage_hash):
            raise PatcherError(
                f"Companion replacement preimage mismatch: {destination}"
            )
        before_hash = preimage_hash
    elif destination_exists:
        if not destination.is_file():
            raise PatcherError(f"Companion destination is not a file: {destination}")
        before_hash = sha256(destination)

    stage: Path | None = None
    backup: Path | None = None
    replace_attempted = False
    replace_completed = False
    preserve_recovery = False
    try:
        stage = _stage_companion_file(source, destination.parent, source_hash)
        if destination_exists:
            backup = _stage_companion_file(destination, destination.parent, before_hash or sha256(destination))
        # Recheck immediately before the no-overwrite replace; a race must not
        # overwrite a foreign destination or consume the verified backup.
        if preimage_hash:
            if not _companion_hash_matches(destination, preimage_hash):
                raise PatcherError(
                    f"Companion replacement preimage changed before replace: {destination}"
                )
        elif destination_exists and not _companion_hash_matches(destination, before_hash or ""):
            raise PatcherError(
                f"Companion destination changed before replace: {destination}"
            )
        replace_attempted = True
        os.replace(stage, destination)
        stage = None
        replace_completed = True
        if not _companion_hash_matches(destination, source_hash):
            raise PatcherError(
                f"Companion post-replace verification failed: {destination}"
            )
        if backup is not None:
            backup.unlink()
            backup = None
    except Exception as exc:
        # If replacement happened (including an injected exception after the
        # replace), restore only from the already-verified sibling backup.
        replaced = replace_completed or (
            replace_attempted
            and destination.is_file()
            and sha256(destination) == source_hash
        )
        if replaced and backup is not None:
            try:
                os.replace(backup, destination)
                backup = None
                if before_hash is None or not destination.is_file() or sha256(destination) != before_hash:
                    raise PatcherError(
                        f"Companion rollback verification failed: {destination}"
                    )
            except Exception as rollback_exc:
                preserve_recovery = True
                raise PatcherError(
                    f"Companion replace failed and rollback is preserved for recovery at {backup}: {rollback_exc}"
                ) from exc
        elif (
            not destination_exists
            and (replace_completed or (destination.is_file() and sha256(destination) == source_hash))
        ):
            # No preimage existed; remove only our verified replacement.
            destination.unlink()
        raise
    finally:
        if stage is not None:
            try:
                stage.unlink()
            except OSError:
                pass
        if backup is not None and not preserve_recovery:
            try:
                backup.unlink()
            except OSError:
                pass


def _safe_companion_destination(destination: str) -> Path:
    """Where a companion item is installed, relative to the game folder.

    Rejects absolute and traversal destinations. Every patcher file goes in
    the "Virtual Villagers Fun Patcher Files" folder except the few the game
    engine itself opens in place (src/patcher_files.py holds that rule), so
    install, removal, overwrite ownership and verification all agree on one
    location.
    """
    if not isinstance(destination, str) or not destination.strip():
        raise PatcherError("Companion destination must be a non-empty relative path")
    normalized = destination.replace("\\", "/")
    candidate = Path(normalized)
    if candidate.is_absolute() or any(part in {"", ".", ".."} for part in candidate.parts):
        raise PatcherError(f"Companion destination is unsafe: {destination}")
    try:
        installed = patcher_files.installed_relative_path(destination)
    except ValueError as exc:
        raise PatcherError(str(exc)) from exc
    return Path(*installed.parts)


def _legacy_companion_destination(destination: str) -> Path | None:
    """Where a v1.35.58-or-earlier patcher wrote the same item -- loose in the
    game folder -- or None when that is where it still goes (a file the game
    opens in place)."""
    installed = _safe_companion_destination(destination)
    legacy = Path(*patcher_files.legacy_relative_path(destination).parts)
    return None if legacy.as_posix().casefold() == installed.as_posix().casefold() else legacy


def _validate_companion_sources(fun_patches: list[FunPatch]) -> None:
    """Fail before any executable bytes are changed if a companion is absent/corrupt."""
    root = ROOT.resolve()
    for feature in fun_patches:
        for item in feature.raw.get("companion_files", []):
            expected_hash = str(item["sha256"]).upper()
            source, generated_temp = _vv4_generated_companion_path(item)
            try:
                if generated_temp is None:
                    try:
                        source.relative_to(root)
                    except ValueError as exc:
                        raise PatcherError(
                            f"Companion file escapes the patcher folder: {source}"
                        ) from exc
                if not source.is_file():
                    raise PatcherError(f"Required companion file is missing: {source}")
                actual_hash = sha256(source)
                if actual_hash != expected_hash:
                    raise PatcherError(
                        f"Companion file hash mismatch: {source.name}; "
                        f"expected {expected_hash}, got {actual_hash}"
                    )
                if item.get("source") == "generated:vv4_full_heal_companion":
                    if item.get("preimage_sha256") != item.get("restore_sha256"):
                        raise PatcherError("VV4 Full Heal companion restore identity is not exact.")
                    restore_source = (ROOT / str(item.get("restore_source", ""))).resolve()
                    if not restore_source.is_file() or sha256(restore_source) != str(item.get("restore_sha256", "")).upper():
                        raise PatcherError("VV4 Full Heal companion restore source is missing or corrupt.")
            finally:
                if generated_temp is not None:
                    generated_temp.cleanup()
            _safe_companion_destination(item["destination"])


def _remove_companion_files(
    output_folder: Path, fun_patches: list[FunPatch]
) -> list[dict[str, str]]:
    """Remove or restore exact companion bytes, refusing corruption/path escape."""
    removed: list[dict[str, str]] = []
    root = output_folder.resolve()
    pending: list[tuple[FunPatch, Path, str]] = []
    pending_restore: dict[Path, tuple[FunPatch, Path, str, str]] = {}
    for feature in reversed(fun_patches):
        for item in reversed(feature.raw.get("companion_files", [])):
            destination_name = _safe_companion_destination(item["destination"])
            legacy_name = _legacy_companion_destination(item["destination"])
            if (
                legacy_name is not None
                and not (root / destination_name).is_file()
                and (root / legacy_name).is_file()
            ):
                # Installed by an older patcher, loose beside the executable.
                destination_name = legacy_name
            destination = (root / destination_name).resolve()
            try:
                destination.relative_to(root)
            except ValueError as exc:
                raise PatcherError(f"Companion destination escapes output folder: {destination}") from exc
            if not destination.is_file():
                raise PatcherError(f"Companion removal guard failed; missing: {destination}")
            expected_hash = str(item["sha256"]).upper()
            actual_hash = sha256(destination)
            restore_hash = str(item.get("restore_sha256", "")).upper() or None
            if restore_hash:
                if actual_hash != expected_hash:
                    raise PatcherError(
                        f"Companion removal guard failed for {destination}: "
                        f"expected {expected_hash}, got {actual_hash}"
                    )
                restore_source = (ROOT / item["restore_source"]).resolve()
                try:
                    restore_source.relative_to(ROOT.resolve())
                except ValueError as exc:
                    raise PatcherError("Companion restore source escapes the patcher folder") from exc
                if not restore_source.is_file() or sha256(restore_source) != restore_hash:
                    raise PatcherError("Companion restore preimage is missing or corrupt")
                pending_restore[destination] = (feature, restore_source, restore_hash, expected_hash)
                continue
            if destination in pending_restore:
                # The dependent Full Heal entry owns the replacement and will
                # restore this shared dependency DLL before ordinary removal.
                continue
            if actual_hash != expected_hash:
                raise PatcherError(
                    f"Companion removal guard failed for {destination}: "
                    f"expected {expected_hash}, got {actual_hash}"
                )
            pending.append((feature, destination, expected_hash))
    for destination, (feature, restore_source, restore_hash, expected_hash) in pending_restore.items():
        _atomic_companion_replace(
            restore_source,
            destination,
            source_hash=restore_hash,
            preimage_hash=expected_hash,
            feature_id=feature.id,
        )
        removed.append(
            {
                "feature": feature.id,
                "path": str(destination),
                "sha256": restore_hash,
                "action": "restore",
            }
        )
    for feature, destination, expected_hash in pending:
        destination.unlink()
        parent = destination.parent
        while parent != root and parent.is_dir() and not any(parent.iterdir()):
            parent.rmdir()
            parent = parent.parent
        removed.append(
            {
                "feature": feature.id,
                "path": str(destination),
                "sha256": expected_hash,
            }
        )
    return removed


# ---------------------------------------------------------------------------
# Wrong-exe-name access-violation immunity (applied to EVERY published build).
#
# Root cause (the standalone scripts/fix_exe_name_crash.py that first proved
# this has been removed; the fix lives here now and is applied to every
# published build, enforced by _require_name_crash_immunity):
# the games read GetModuleFileNameA and gate the save folder (Documents\LDW\
# <basename>\) plus a name-gated init path on the exe BASENAME.  The patcher
# publishes each build under a renamed exe ("<Title> - Modded.exe", etc.), so
# the basename no longer matches the stock name -> init diverges, engine
# subsystems stay NULL, and later code AVs (0xC0000005).  This finalizer wraps
# GetModuleFileNameA so it always reports the EXPECTED stock basename while
# keeping the real directory: assets still resolve from the real folder, and
# the save folder + name-gated init behave exactly as under the stock name,
# under ANY actual filename.  Applied post-render (write path) so it never
# perturbs the certified render identities.  Publication callers fail closed
# if the guard cannot be applied, so an unsafe renamed build is never emitted.
#
# Pure stdlib (no keystone/pefile): the ~70-byte stdcall wrapper is emitted as
# a fixed byte template (verified byte-for-byte against keystone) with two
# absolute fields patched in (the GetModuleFileNameA IAT slot and the fixed
# basename VA).  The IAT slot and every `call [IAT]` site are auto-discovered
# from the PE, so the same routine covers all five games with no per-game data.


def _nci_pe_info(data: bytes) -> dict[str, Any]:
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e_lfanew : e_lfanew + 4] != b"PE\0\0":
        raise ValueError("not a PE")
    coff = e_lfanew + 4
    num_sections = struct.unpack_from("<H", data, coff + 2)[0]
    opt = coff + 20
    if struct.unpack_from("<H", data, opt)[0] != 0x10B:
        raise ValueError("not PE32")
    image_base = struct.unpack_from("<I", data, opt + 28)[0]
    num_dirs = struct.unpack_from("<I", data, opt + 92)[0]
    dirs_off = opt + 96
    dirs = [
        struct.unpack_from("<II", data, dirs_off + i * 8) for i in range(num_dirs)
    ]
    sec_off = opt + struct.unpack_from("<H", data, coff + 16)[0]
    sections = []
    for i in range(num_sections):
        so = sec_off + i * 40
        sections.append(
            {
                "name": data[so : so + 8].rstrip(b"\0"),
                "vsize": struct.unpack_from("<I", data, so + 8)[0],
                "vaddr": struct.unpack_from("<I", data, so + 12)[0],
                "rsize": struct.unpack_from("<I", data, so + 16)[0],
                "raw": struct.unpack_from("<I", data, so + 20)[0],
                "chars": struct.unpack_from("<I", data, so + 36)[0],
            }
        )
    return {"image_base": image_base, "dirs": dirs, "sections": sections}


def _nci_rva_to_off(info: dict[str, Any], rva: int) -> int | None:
    for s in info["sections"]:
        if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rsize"]):
            return s["raw"] + (rva - s["vaddr"])
    return None


def _nci_exec_sections(info: dict[str, Any]) -> list[dict[str, Any]]:
    return [s for s in info["sections"] if s["chars"] & 0x20000000]


# The five supported PE32 builds have stable import-call instruction maps.
# These are exact stock-build facts, and the public feature compositions leave
# the GetModuleFileNameA call sites unchanged.  Keeping the map here makes the
# discovery proof independent of code/data interleaving in the .text sections.
_NCI_CALL_SITE_RVAS: dict[int, tuple[int, ...]] = {
    0x5711C: (0x27DD, 0x2944, 0x50967, 0x50ED5, 0x52C57),
    0x49512C - 0x400000: (0x2D3D, 0x2FFA, 0x2C35F, 0x2F2BA, 0x2F5E5, 0x81E0A, 0x89E93),
    0x7411C: (0x2A6D, 0x2BD4, 0x6D9E7, 0x6DF55, 0x6FCD7),
    0x7C130: (0x2AAD, 0x2D04, 0x3C46F, 0x3CE1A, 0x3EC89, 0x7550C, 0x75A7A, 0x7737D),
    0x8A12C: (0x2DAD, 0x306A, 0x266EF, 0x2964A, 0x29975, 0x76D6A, 0x7EDF3),
}

# The ONE call site per game whose enclosing function builds the save folder,
# and which must therefore keep seeing the REAL exe name.
#
# The owner's requirement (#347): "The exes outputted by the patcher should
# create and read save files from a folder with the EXACT SAME NAME AS THE
# OUTPUTTED EXES. THIS IS VANILLA, BASE-GAME, STOCK UNMODDED BEHAVIOR THAT
# SHOULD NEVER BE CHANGED."  The wrapper rewrites every call site to report
# the stock basename, so a "- Modded" exe resolves the vanilla folder.  #343
# fixed VV4 and VV5 by exempting them from the wrapper entirely, which is not
# available here: VV1, VV2 and VV3 were each launched WITH the wrapper and run,
# and it is what makes the rename survivable for them.
#
# IDENTIFIED STRUCTURALLY, NOT BY ADDRESS.  Each executable contains the string
# "\\LDW" exactly ONCE and references it exactly ONCE, and in all three games
# that reference sits in the same function as one of these calls:
#
#     game  "\\LDW" VA    reference   function      the call site
#     VV1   0x4573AC      0x4029D8    sub_402930    0x402944  (RVA 0x2944)
#     VV2   0x4743AC      0x402C68    sub_402BC0    0x402BD4  (RVA 0x2BD4)
#     VV3   0x47C56C      0x402D98    sub_402CF0    0x402D04  (RVA 0x2D04)
#
# That function copies from AFTER the last backslash, strips ".exe", and
# appends "\\LDW" -- precisely "a folder named after the exe".
#
# EVERY OTHER SITE STAYS WRAPPED, which is what keeps the name-gated init path
# seeing the stock name.  Classified per game rather than assumed:
#
#   the directory-only site (VV1 0x27DD, VV2 0x2A6D, VV3 0x2AAD)
#       truncates AT the last backslash (`mov byte ptr [esi+1], 0`), so the
#       basename is discarded and this site cannot affect the save folder
#       either way.
#   the CRT internals (VV1 0x50967/0x50ED5/0x52C57 and the equivalents)
#       are MSVC runtime paths; two of them push "<program name unknown>".
#   VV3's 0x3C46F / 0x3CE1A / 0x3EC89
#       take hModule from a VARIABLE with a 0x104 stack buffer and check for
#       ERROR_INSUFFICIENT_BUFFER -- the module-path idiom used for resource
#       loading, not the save folder.  The save-folder site alone passes
#       hModule = NULL into a fixed 0x1FE global.
#
# VV4 and VV5 are absent because they are exempt from the wrapper entirely, so
# their save-folder sites already see the real name.
_NCI_SAVE_FOLDER_CALL_SITE_RVAS: dict[int, int] = {
    0x5711C: 0x2944,
    0x7411C: 0x2BD4,
    0x7C130: 0x2D04,
}


def _nci_find_gmfn_iat(data: bytes, info: dict[str, Any]) -> int | None:
    if len(info["dirs"]) < 2:
        return None
    imp_rva, _ = info["dirs"][1]
    if not imp_rva:
        return None
    base = info["image_base"]
    i = _nci_rva_to_off(info, imp_rva)
    if i is None:
        return None
    while True:
        oft = struct.unpack_from("<I", data, i)[0]
        name_rva = struct.unpack_from("<I", data, i + 12)[0]
        ft = struct.unpack_from("<I", data, i + 16)[0]
        if oft == 0 and ft == 0 and name_rva == 0:
            break
        int_rva = oft or ft
        if int_rva and ft:
            t = _nci_rva_to_off(info, int_rva)
            if t is not None:
                k = 0
                while True:
                    thunk = struct.unpack_from("<I", data, t + k * 4)[0]
                    if thunk == 0:
                        break
                    if not (thunk & 0x80000000):
                        hn = _nci_rva_to_off(info, thunk)
                        if hn is not None:
                            end = data.find(b"\0", hn + 2)
                            if data[hn + 2 : end] == b"GetModuleFileNameA":
                                return base + ft + k * 4
                    k += 1
        i += 20
    return None


def _nci_find_call_sites(data: bytes, info: dict[str, Any], iat_va: int) -> list[int]:
    """Find real ``call [GetModuleFileNameA@IAT]`` instruction heads.

    A raw byte search is not sufficient for x86: ``FF 15 <iat>`` can occur in
    the immediate bytes of an unrelated instruction (for example
    ``B8 FF 15 <iat>``).  The supported images are exact PE32 x86 builds with
    a reviewed call-site map above.  Require the complete raw match set to be
    exactly that map and require every mapped site to still contain the full
    import-call bytes.  Any extra/missing match, unknown build, or malformed
    section returns no sites, so callers fail closed instead of redirecting a
    possibly partial set.
    """
    pattern = b"\xff\x15" + iat_va.to_bytes(4, "little")
    base = int(info["image_base"])
    expected_rvas = _NCI_CALL_SITE_RVAS.get(iat_va - base)
    if expected_rvas is None:
        return []
    raw_sites: list[int] = []
    for s in _nci_exec_sections(info):
        raw = int(s["raw"])
        end = raw + int(s["rsize"])
        if raw < 0 or end > len(data):
            return []
        seg = data[raw:end]
        start = 0
        while True:
            offset = seg.find(pattern, start)
            if offset < 0:
                break
            raw_sites.append(base + int(s["vaddr"]) + offset)
            start = offset + 1
    expected_sites = [base + rva for rva in expected_rvas]
    if sorted(raw_sites) != sorted(expected_sites):
        return []
    for va in expected_sites:
        rva = va - base
        section = next(
            (
                s
                for s in _nci_exec_sections(info)
                if int(s["vaddr"]) <= rva < int(s["vaddr"]) + int(s["rsize"])
            ),
            None,
        )
        if section is None:
            return []
        offset = int(section["raw"]) + rva - int(section["vaddr"])
        if offset < 0 or offset + len(pattern) > len(data) or data[offset : offset + len(pattern)] != pattern:
            return []
    return expected_sites


def _nci_find_cave(data: bytes, info: dict[str, Any], need: int) -> int | None:
    for s in _nci_exec_sections(info):
        raw = int(s["raw"])
        end = raw + int(s["rsize"])
        if raw < 0 or end > len(data):
            continue
        seg = data[raw:end]
        i = 0
        while i < len(seg):
            if seg[i] == 0:
                j = i
                while j < len(seg) and seg[j] == 0:
                    j += 1
                if j - i >= need + 4:
                    return info["image_base"] + s["vaddr"] + i + 2
                i = j
            else:
                i += 1
    return None


def _nci_wrapper(iat_va: int, name_va: int, name_len: int) -> bytes:
    """Emit a bounded stdcall GetModuleFileNameA basename wrapper.

    The old template scanned until an unterminated buffer and copied the fixed
    basename without consulting ``nSize``.  This emitter keeps the original
    return value for every failure/truncation case, bounds the scan by nSize,
    and requires the complete replacement (including NUL) to fit before any
    write occurs.
    """
    code = bytearray()
    labels: dict[str, int] = {}
    fixups: list[tuple[int, str]] = []

    def emit(raw: bytes) -> None:
        code.extend(raw)

    def mark(label: str) -> None:
        labels[label] = len(code)

    def jump(opcode: int, label: str) -> None:
        code.append(opcode)
        fixups.append((len(code), label))
        code.append(0)

    # Forward the three original arguments, then save the API return value and
    # callee-saved registers.  With this layout: saved eax=[esp+0c], lp=[esp+18],
    # nSize=[esp+1c].  Four pushes move the saved return value to +0x0c (not
    # +0x10, which is the wrapper's original return address).
    emit(b"\xff\x74\x24\x0c" * 3)
    emit(b"\xff\x15" + iat_va.to_bytes(4, "little"))
    emit(b"\x50\x56\x57\x55")
    # GetModuleFileNameA returns zero on failure and nSize on truncation.  Do
    # not inspect or rewrite the caller's buffer in either case; preserve the
    # original API result through the common failure exit below.
    emit(b"\x85\xc0")
    jump(0x74, "fail")  # original API call failed
    emit(b"\x8b\x7c\x24\x18\x8b\x4c\x24\x1c")  # edi=lp, ecx=nSize
    emit(b"\x85\xc9")
    jump(0x74, "fail")  # nSize == 0
    emit(b"\x39\xc8")
    jump(0x73, "fail")  # original return >= nSize -> truncated path
    emit(b"\x89\xfd\x01\xcd\x89\xfa")  # ebp=end, edx=basename start
    mark("scan")
    emit(b"\x39\xef")
    jump(0x73, "fail")  # edi >= end
    emit(b"\x8a\x07\x84\xc0")
    jump(0x74, "found")  # NUL found
    emit(b"\x3c\x5c")
    jump(0x75, "noslash")
    emit(b"\x8d\x57\x01")  # edx = byte after most recent slash
    mark("noslash")
    emit(b"\x47")
    jump(0xEB, "scan")
    mark("found")
    emit(b"\x89\xd0\x05" + name_len.to_bytes(4, "little"))  # end of replacement
    emit(b"\x39\xe8")
    jump(0x77, "fail")  # replacement end > buffer end
    emit(b"\xbe" + name_va.to_bytes(4, "little"))
    emit(b"\xb9" + name_len.to_bytes(4, "little"))
    mark("copy")
    emit(b"\x8a\x06\x88\x02\x46\x42\x49")
    jump(0x75, "copy")
    emit(b"\x89\xd0\x2b\x44\x24\x18\x48")  # new length excluding NUL
    jump(0xEB, "done")
    mark("fail")
    emit(b"\x8b\x44\x24\x0c")  # original API return value
    mark("done")
    emit(b"\x5d\x5f\x5e\x83\xc4\x04\xc2\x0c\x00")
    for pos, label in fixups:
        if label not in labels:
            raise ValueError(f"unresolved wrapper label: {label}")
        delta = labels[label] - (pos + 1)
        if not -128 <= delta <= 127:
            raise ValueError(f"wrapper jump out of range: {label}")
        code[pos] = delta & 0xFF
    return bytes(code)


def _apply_name_crash_immunity(
    data: bytearray, expected_basename: str,
    applied: list[dict[str, str]] | None = None,
) -> dict[str, Any] | None:
    """Make ``data`` boot correctly under any filename by wrapping
    GetModuleFileNameA to report ``expected_basename``.  In place; recomputes the
    PE checksum.  This low-level helper returns a status dict and never raises;
    publication callers use ``_require_name_crash_immunity`` to fail closed.
    """
    try:
        info = _nci_pe_info(bytes(data))
    except ValueError:
        return {"status": "skipped", "reason": "not a PE32 image"}
    base = info["image_base"]
    name_bytes = expected_basename.encode("ascii", "ignore") + b"\0"
    for s in _nci_exec_sections(info):
        if name_bytes in data[s["raw"] : s["raw"] + s["rsize"]]:
            return {"status": "skipped", "reason": "already immune"}
    iat_va = _nci_find_gmfn_iat(bytes(data), info)
    if iat_va is None:
        return {"status": "skipped", "reason": "no GetModuleFileNameA import"}
    sites = _nci_find_call_sites(bytes(data), info, iat_va)
    if not sites:
        return {"status": "skipped", "reason": "no GetModuleFileNameA call sites"}
    # Leave the save-folder call site unwrapped, so the published exe creates
    # and reads saves in a folder named after ITSELF -- which is what the stock
    # game does under any name, and what the owner requires (#347).  Every
    # other site stays wrapped, so the name-gated init path still sees the
    # stock basename and the rename remains survivable for VV1/VV2/VV3.
    #
    # Fails closed rather than silently doing nothing: if the map names a site
    # for this image and that site is not among the discovered ones, the two
    # have drifted apart and the wrapper must not be applied on a stale
    # assumption about which call does what.
    save_folder_rva = _NCI_SAVE_FOLDER_CALL_SITE_RVAS.get(iat_va - base)
    if save_folder_rva is not None:
        save_folder_va = base + save_folder_rva
        if save_folder_va not in sites:
            return {
                "status": "skipped",
                "reason": "save-folder call site not among the discovered sites",
            }
        sites = [site for site in sites if site != save_folder_va]
        if not sites:
            return {
                "status": "skipped",
                "reason": "no call sites left to wrap",
            }
    # Size the cave from the emitted wrapper itself.  Its length changes when
    # failure guards are strengthened; a stale fixed allowance can select a
    # zero run that ends before the complete wrapper.
    wrapper_len = len(_nci_wrapper(iat_va, 0, len(name_bytes)))
    name_va = _nci_find_cave(
        bytes(data), info, len(name_bytes) + 3 + wrapper_len
    )
    if name_va is None:
        return {"status": "skipped", "reason": "no code cave"}
    code_va = (name_va + len(name_bytes) + 3) & ~3
    name_off = _nci_rva_to_off(info, name_va - base)
    code_off = _nci_rva_to_off(info, code_va - base)
    if name_off is None or code_off is None:
        return {"status": "skipped", "reason": "cave not mappable"}
    site_offsets: list[int] = []
    for site in sites:
        site_off = _nci_rva_to_off(info, site - base)
        if (
            site_off is None
            or site_off < 0
            or site_off + 6 > len(data)
            or bytes(data[site_off : site_off + 2]) != b"\xff\x15"
        ):
            return {"status": "skipped", "reason": "call site not writable"}
        site_offsets.append(site_off)
    stub = _nci_wrapper(iat_va, name_va, len(name_bytes))
    total = (code_va - name_va) + len(stub)
    if bytes(data[name_off : name_off + total]) != b"\0" * total:
        return {"status": "skipped", "reason": "cave not free"}
    writes: list[dict[str, str]] = []
    writes.append({"offset": hex(name_off), "before": bytes(data[name_off : name_off + len(name_bytes)]).hex().upper(), "after": name_bytes.hex().upper()})
    writes.append({"offset": hex(code_off), "before": bytes(data[code_off : code_off + len(stub)]).hex().upper(), "after": stub.hex().upper()})
    data[name_off : name_off + len(name_bytes)] = name_bytes
    data[code_off : code_off + len(stub)] = stub
    for site, so in zip(sites, site_offsets):
        rel = code_va - (site + 5)
        replacement = b"\xe8" + struct.pack("<i", rel) + b"\x90"
        writes.append({"offset": hex(so), "before": bytes(data[so : so + 6]).hex().upper(), "after": replacement.hex().upper()})
        data[so : so + 6] = replacement
    checksum_offset, _ = _pe_checksum_layout(data)
    struct.pack_into("<I", data, checksum_offset, 0)
    struct.pack_into("<I", data, checksum_offset, pe_checksum(data))
    if applied is not None:
        applied.extend(
            {
                **write,
                "purpose": "wrong-exe-name crash immunity",
                "owner": "automatic:name_crash_immunity",
            }
            for write in writes
        )
    return {
        "status": "applied",
        "expected_basename": expected_basename,
        "iat_va": iat_va,
        "call_sites": sites,
        "wrapper_va": code_va,
        "name_va": name_va,
        "writes": writes,
    }


# Builds that must NOT receive the executable-name wrapper.
#
# The wrapper makes GetModuleFileNameA report the stock basename so a renamed
# build takes the same name-gated init path as the original. For VV1, VV2 and
# VV3 that works and their shipped builds run. For VV4 and VV5 it is fatal:
# the wrapped build faults 0xC0000005 during startup inside _strncpy, on a
# Source argument holding a small integer rather than an address.
#
# Measured on the exact shipped builds rather than inferred. Holding the
# feature set and the game folder constant and varying only these two things:
#
#     wrapper  name        VV4          VV5
#     -------  ----------  -----------  -----------
#     no       stock       runs         -
#     no       - Modded    runs         runs
#     yes      stock       0xC0000005   -
#     yes      - Modded    0xC0000005   0xC0000005
#
# The wrapped rows reproduce the shipped builds byte for byte. The unwrapped
# "- Modded" rows are the decisive ones: that is exactly the renamed case the
# wrapper exists to protect, and those builds start and keep running without
# it. For these two games the guard is not merely unnecessary, it is the
# defect.
#
# Kept as a per-build exemption rather than removing the wrapper, because
# VV1/VV2/VV3 demonstrably work with it and none of this is evidence about
# them. Publication still fails closed for every build that is still guarded.
NAME_CRASH_IMMUNITY_EXEMPT_BUILD_IDS = frozenset({"vv4", "vv5"})


def _require_name_crash_immunity(
    data: bytearray,
    expected_basename: str,
    applied: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Require the renamed-build crash guard before a result is published.

    The normal patch output is deliberately renamed, so a missing import, call
    site, or executable cave is not a harmless omission: it leaves the exact
    crash class this finalizer is responsible for in the build.  The only
    accepted non-application result is an already-immune image, which keeps
    the helper idempotent without permitting an unguarded renamed output.
    """
    result = _apply_name_crash_immunity(data, expected_basename, applied)
    if result is None:
        raise PatcherError(
            "Cannot publish renamed build: executable-name crash immunity "
            "returned no status."
        )
    if result.get("status") == "applied":
        return result
    if result.get("status") == "skipped" and result.get("reason") == "already immune":
        return result
    reason = result.get("reason", "unknown reason")
    raise PatcherError(
        "Cannot publish renamed build: executable-name crash immunity "
        f"could not be applied ({reason})."
    )



# EVERY COMPANION STARTS WHEN THE GAME OPENS.
#
# The owner: "All patcher add-ons must start as soon as the game is opened,
# as early as possible." The games catch up the time that passed while they
# were closed when a village loads (and after a Time Warp): births, deaths,
# burials, disappearances and island events happen in one batch before the
# village is first drawn. A companion installed later than that -- The
# Secret City installed Cause of Death and Story / Cheat Upgrades only when a
# villager was first drawn -- never saw those events live.
#
# So every build that ships a companion DLL also ships "VVFP Startup.dll" and
# gets one small appended section, ".vvfpst", whose stub replaces the C
# runtime's own `call WinMain`: it builds the full path of VVFP Startup.dll in
# the patcher's folder beside the executable (GetModuleFileNameW, never the
# search order or the current directory; src/patcher_files.py), loads it,
# calls VvfpStartup(game), and enters WinMain with every register
# and the stack as the C runtime left them. That is the game's own thread,
# outside the loader lock (DllMain is never used), before the window, the
# title screen, the slot menu and any load. VvfpStartup loads every shipped
# companion by full path and arms it (native/vvfp_startup/vvfp_startup.c);
# a missing or failing companion is skipped, and the game always starts.
#
# The section is added AFTER rendering, like the executable-name crash
# guard, by reading the final image's own headers, so it composes with every
# feature, population mode and appended page without claiming any cave, and
# it never changes a certified render identity. The call site is checked to
# be the stock `call WinMain` first.
STARTUP_LOADER_DLL = "VVFP Startup.dll"
STARTUP_LOADER_COMPANION = {
    "source": "assets/startup/VVFP Startup.dll",
    "destination": STARTUP_LOADER_DLL,
    "sha256": "19AE5F412CDC9C0B3831A06036E81D710A89D5799DADC582FE43CABC7C1B4213",
}
STARTUP_LOADER_EXPORT = "VvfpStartup"
# The companions VvfpStartup(game, shipped) may load, by bit: bit 0 the
# game's Origins companion, then these in order (native/vvfp_startup/
# vvfp_startup.c: COMPANIONS, then GOLDEN_MUSHROOM). The stub passes the
# bits of the DLLs THIS build ships, so a patcher DLL left in the folder by
# another build (or copied with the game folder) is never loaded.
STARTUP_LOADER_ORIGINS = {
    "vv1": "VVFP VV1 Origins Icons.dll",
    "vv2": "VVFP VV2 Origins Icons.dll",
    "vv3": "VVFP Origins Icons.dll",
    "vv4": "VVFP VV4 Origins Icons.dll",
    "vv5": "VVFP Origins Icons.dll",
}
# APPEND ONLY: the bit order is a contract with VVFP Startup.dll and the
# Origins companions (native/shared/startup_companions.h); never reorder,
# rename or remove an entry.
STARTUP_LOADER_COMPANIONS = (
    "VVFP Parentage Export.dll",
    "VVFP Statistics Export.dll",
    "VVFP Population Export.dll",
    "VVFP Save Reset.dll",
    "VVFP Fix Huts.dll",
    "VVFP Work First.dll",
    "VVFP Lesson Cap.dll",
    "VVFP Healers Study.dll",
    "VVFP Improved Pathfinding.dll",
    "VVFP Story Upgrades.dll",
    "VVFP Cause of Death.dll",
    "VVFP VV1 Parentage.dll",
    "VVFP VV1 Number Keys.dll",
    "VVFP VV1 Sort By.dll",
    "VVFP VV1 Watering Builds.dll",
    "VVFP Golden Mushroom.dll",
    "VVFP Last Names.dll",
    "VVFP Island Events.dll",
    "VVFP Storytelling.dll",
    "VVFP Game Log.dll",
    "VVFP VV3 Chief Hospital.dll",
    "VVFP VV2 Totems.dll",
    "VVFP VV1 Easier Healing.dll",
    "VVFP VV1 Research At Max.dll",
    "VVFP VV3 Both Factions.dll",
    "VVFP VV3 Trees Refill Together.dll",
    "VVFP VV3 Trees Take Turns.dll",
    "VVFP Speed Change Timers.dll",
    "VVFP Difficulty.dll",
)
# The second word (native/shared/startup_companions_2.h; the owner, 2026-10-25: the first is full): a
# build that ships any of these has the stub call VvfpStartupEx(game, shipped, shipped2), bit i of
# shipped2 being STARTUP_LOADER_COMPANIONS_2[i]; a build that ships none keeps the stub's bytes exactly
# as before.  APPEND ONLY, as the first word.
STARTUP_LOADER_COMPANIONS_2 = (
    "VVFP VV1 Genetics.dll",
    "VVFP Appearance Rolls.dll",
    "VVFP VV1 Grey Hair.dll",
    # Change Appearance's head look (all five games), shipped by each game's Origins row.
    "VVFP Head Look.dll",
    # The original looks behind Change Appearance's Reset to original (all five games), shipped by each game's
    # Original Looks row.
    "VVFP Original Look.dll",
    # Render Unicode with In-Game Fonts (all five games): every Windows-1252 letter drawn, measured and typed.
    "VVFP Unicode Text.dll",
    # Translations (all five games): the chosen language's text, shipped by each game's Translations row.
    "VVFP Translations.dll",
    # Use Unicode Font (all five games): every letter drawn in a Windows typeface (mutually exclusive with
    # Render Unicode with In-Game Fonts).
    "VVFP Unicode Font.dll",
    # Copy and Paste in Text Boxes (all five games): copy, cut and paste in the game's text boxes.
    "VVFP Copy and Paste.dll",
    # Skip All on the intro story (A New Home, The Lost Children): the story pages' Skip All button.
    "VVFP Skip Intro.dll",
    # Fix Vanilla Bugs (The Lost Children): a walk that loops on the shoreline band's waypoint tries alternate
    # standing points, then gives up the normal stock way.
    "VVFP Stuck Walks.dll",
    # Fix Vanilla Bugs (A New Home, The Secret City, The Tree of Life, New Believers): a villager whose walk
    # gives up while it holds something looks for another way first and keeps the item.
    "VVFP Keep Carried.dll",
    # Push Clouds Away on the Overview Map (The Secret City): the overview map's clouds move away from the mouse.
    "VVFP Push Clouds.dll",
    # Popup When Believers Become Heathens (New Believers): counts the believers the Faith drift turns Heathen,
    # and why, for VVFP Story Upgrades.dll's popup.
    "VVFP Faith Notice.dll",
    # Faith Loss is Doubled/Gains Halved (New Believers): starving and sick believers are decided once a crisis,
    # a Heathen 1 in 20 (starvation), 25 (sickness), 50 (hunger, too few believers), the rest kept at Faith 1.
    "VVFP Faith Loss.dll",
    # Yellow Fruit Trees are No Longer Unlimited (The Tree of Life): the Cooking Pit's fruit tree has a limited supply.
    "VVFP VV4 Fruit Supply.dll",
    # Heathens Keep Their Masks When Converted (New Believers): a converting Heathen's mask becomes their Change
    # Appearance mask.
    "VVFP Heathens Keep Masks.dll",
    # Louder Wind Flutes (The Tree of Life): the three wind flute sounds are made louder (the slider) as they load.
    "VVFP VV4 Louder Flutes.dll",
    # Island Events Scale With Population / With Stored Food and Tech Points (A New Home, The Tree of Life, New
    # Believers): island-event food and tech amounts scaled.
    "VVFP Island Events Scale.dll",
    # Picked Up Collectibles Stay Collected When Dropped (A New Home, The Lost Children): the award at the pick /
    # right after the carry step, never again at delivery.
    "VVFP Collectibles Stay Collected.dll",
    # Scrolling Popups (all five games): scrollbars on popups whose text does not fit.
    "VVFP Scrolling Popups.dll",
    # Fix Vanilla Bugs (The Lost Children, The Secret City, The Tree of Life, New Believers): a word wider than its
    # box gets a line of its own instead of hanging the game's line layout.
    "VVFP Long Words.dll",
    # The Aspiring Adventurer (all five games): the owner's new island event.
    "VVFP More Island Events.dll",
    # Empty the Stew Pot from the Science Hut Door (The Lost Children): a drop on the science hut's doorway empties a
    # ready stew.
    "VVFP VV2 Empty Stew.dll",
    # Adults Dropped on Mushrooms or Collectibles Are Confused (all five games): the game's Confused action and
    # "Only children can see and pick up ..." for an adult dropped on a mushroom or collectible.
    "VVFP Adult Confused.dll",
    # More Children Behaviors (all five games): tag and sandcastles as normal play choices in each
    # child's pastime pick.
    "VVFP Children Play.dll",
    # Change Sex and Gender Presentation (all five games): a villager drawn with the other sex's heads and bodies,
    # keeping the recorded sex; its row also offers Change Appearance's "Change sex...".
    "VVFP Gender Presentation.dll",
    # More Frequent Island Events (all five games): the game's own island events N times as often.
    "VVFP Island Frequency.dll",
    # No Safeguards for Island Events (and Additional Events too) (all five games): the game's own island events
    # without their conditions; shipped with that row (_attach_no_safeguards).
    "VVFP No Safeguards.dll",
    # Fix Vanilla Bugs (all five games): the games' own text fixes -- the owner's approved typos, and the Food Mastery
    # tech's Level 2 line (The Tree of Life, New Believers).
    "VVFP Text Fixes.dll",
    # Fix Vanilla Bugs (The Tree of Life): after The Frog Rescue the frogs leap all along the river's blue water.
    "VVFP VV4 Frogs.dll",
    # The third word's chain companion (STARTUP_LOADER_COMPANIONS_3): shipped when a build ships any third-word
    # companion (_attach_more_companions).  The word's last entry (bit 31); the word is full (32 of 32).
    "VVFP More Companions.dll",
)
# Companions the loader never starts: another shipped companion loads each by
# its full path in the patcher's folder (vvfp_load_patcher_dll) the first time
# it needs it, and fails open without it.  "VVFP Number Names.dll" is loaded by
# VVFP Parentage Export.dll and VVFP VV1 Parentage.dll at a birth; it installs
# nothing at startup and ships only with the rows that ship those two.  "VVFP
# VV1 Golden Child Safe.dll" (A New Home's Fix Vanilla Bugs) is loaded and
# started by VVFP Speed Change Timers.dll, which that row ships with it: the
# companion list above is full (bits 1-29).  "VVFP Fullscreen Mouse.dll" (Fix
# Vanilla Bugs, all five games) is loaded and started by VVFP Window Restore.dll,
# which the same rows ship with it; so is "VVFP Exact Pickups.dll" (Fix Vanilla
# Bugs, The Secret City, The Tree of Life and New Believers), and so is "VVFP
# Healer Walks.dll" (Fix Vanilla Bugs, every game but The Secret City).
STARTUP_LOADER_ON_DEMAND = (
    "VVFP Number Names.dll",
    "VVFP VV1 Golden Child Safe.dll",
    "VVFP Fullscreen Mouse.dll",
    "VVFP Exact Pickups.dll",
    "VVFP Healer Walks.dll",
)
# Bit 31 of the same word is not a companion: the "Check logs automatically"
# setting (the patcher window, beside Check Saves & Logs / Repair Saves & Logs; ON by
# default), a per-install choice made when the build is created.  The Origins
# companions read it (native/shared/crosscheck_bridge.h): when it is set, each
# village the player plays is checked silently at load, and the player is
# asked Repair / Not now when the game is closed, after its quit save, only
# if something is confirmed wrong; when it is clear, nothing is checked or
# asked during play.  So the companion list never grows past 30 entries.
STARTUP_LOADER_CHECK_LOGS = 1 << 31
# Bit 30: "Story / Cheat Upgrades cost Tech Points" is ticked
# (native/shared/startup_companions.h VVFP_STARTUP_STORY_CHARGES): the Story
# companion keeps the normal prices and charges for the story events.  So the
# companion list stays within bits 1-29.
STARTUP_LOADER_STORY_CHARGES = 1 << 30
STORY_COSTS_TECH_POINTS_SUFFIX = "_story_cheat_upgrades_cost_tech_points"


def _startup_loader_mask(build_id: str, fun_patches: list[FunPatch]) -> int:
    """The bits of the companion DLLs this selection ships (see above)."""
    shipped = {
        str(item.get("destination", "")).casefold()
        for feature in fun_patches
        for item in feature.raw.get("companion_files", [])
    }
    mask = 1 if STARTUP_LOADER_ORIGINS[build_id].casefold() in shipped else 0
    for index, name in enumerate(STARTUP_LOADER_COMPANIONS):
        if name.casefold() in shipped:
            mask |= 1 << (index + 1)
    if any(feature.id.endswith(STORY_COSTS_TECH_POINTS_SUFFIX) for feature in fun_patches):
        mask |= STARTUP_LOADER_STORY_CHARGES
    return mask


def _startup_loader_mask_2(fun_patches: list[FunPatch]) -> int:
    """The second word's bits: the STARTUP_LOADER_COMPANIONS_2 this selection ships (0: none)."""
    shipped = {
        str(item.get("destination", "")).casefold()
        for feature in fun_patches
        for item in feature.raw.get("companion_files", [])
    }
    return sum(1 << index for index, name in enumerate(STARTUP_LOADER_COMPANIONS_2) if name.casefold() in shipped)
STARTUP_LOADER_SECTION = b".vvfpst"
# The C runtime's `call WinMain` (VA) and WinMain itself, per game: the
# WinMainCRTStartup of each executable, right after GetStartupInfoA and the
# command-line scan (`push nShowCmd; push lpCmdLine; push 0; push hInstance;
# call WinMain`).
STARTUP_LOADER_WINMAIN_CALL = {
    "vv1": (0x44C44B, 0x4127F0),
    "vv2": (0x4694CB, 0x4131F0),
    "vv3": (0x47079B, 0x4262F0),
    "vv4": (0x474993, 0x4208D0),
    "vv5": (0x47FA33, 0x426520),
}
STARTUP_LOADER_NAME_OFFSET = 0x00
# The .vvfpst payload's strings, in order, then the stub. The stub builds
# the DLL's path with the WIDE API -- GetModuleFileNameW and LoadLibraryExW,
# looked up in kernel32 by name, since the games import only the ANSI ones
# -- so a game folder whose name the ANSI code page cannot spell (accented,
# Japanese...) still loads its add-ons; the ANSI API would hand back '?' for
# those characters and the load would fail.
STARTUP_LOADER_KERNEL32 = b"KERNEL32.dll\0"
STARTUP_LOADER_MODULE_FILE_NAME = b"GetModuleFileNameW\0"
STARTUP_LOADER_LOAD_LIBRARY = b"LoadLibraryExW\0"
STARTUP_LOADER_EXPORT_NAME = b"VvfpStartup\0"
# The second word's entry, after the tail only in a build that ships a second-word companion.
STARTUP_LOADER_EXPORT_EX_NAME = b"VvfpStartupEx\0"
# "<folder>\VVFP Startup.dll", appended to the executable's folder (UTF-16).
STARTUP_LOADER_TAIL = (
    patcher_files.PATCHER_FILES_FOLDER + "\\" + STARTUP_LOADER_DLL + "\0"
).encode("utf-16-le")
# The path buffer on the stub's stack, in WCHARs and bytes: twice MAX_PATH,
# so a long game folder is decided by Windows (a path it cannot open does not
# load) and never cut short by the stub.
STARTUP_LOADER_PATH_WCHARS = 0x208
STARTUP_LOADER_PATH_BYTES = STARTUP_LOADER_PATH_WCHARS * 2
LOAD_WITH_ALTERED_SEARCH_PATH = 0x8


def _startup_loader_layout(extended: bool = False) -> tuple[dict[str, int], int]:
    """Offsets of the payload's strings, and of the stub after them (`extended`: with VvfpStartupEx's name
    after the tail, for a build that ships a second-word companion; otherwise exactly as before)."""
    offsets: dict[str, int] = {}
    at = STARTUP_LOADER_NAME_OFFSET
    for key, text in (
        ("kernel32", STARTUP_LOADER_KERNEL32),
        ("module_file_name", STARTUP_LOADER_MODULE_FILE_NAME),
        ("load_library", STARTUP_LOADER_LOAD_LIBRARY),
        ("export", STARTUP_LOADER_EXPORT_NAME),
    ):
        offsets[key] = at
        at += len(text)
    at = (at + 1) & ~1                  # the UTF-16 tail on a WCHAR boundary
    offsets["tail"] = at
    at += len(STARTUP_LOADER_TAIL)
    if extended:
        offsets["export_ex"] = at
        at += len(STARTUP_LOADER_EXPORT_EX_NAME)
    return offsets, (at + 15) & ~15


STARTUP_LOADER_CODE_OFFSET = _startup_loader_layout()[1]
STARTUP_LOADER_EXPORT_OFFSET = _startup_loader_layout()[0]["export"]


def _ships_companion_dll(fun_patches: list[FunPatch]) -> bool:
    """Whether the selection ships any companion DLL other than the loader."""
    return any(
        str(item.get("destination", "")).lower().endswith(".dll")
        and item.get("destination") != STARTUP_LOADER_DLL
        for feature in fun_patches
        for item in feature.raw.get("companion_files", [])
    )


def _attach_startup_loader(
    build_id: str, fun_patches: list[FunPatch]
) -> list[FunPatch]:
    """Ship VVFP Startup.dll with the first feature that ships a companion DLL.

    Nothing changes when no companion DLL is selected or when the loader is
    already attached, so a second call is a no-op. The carrier is a copy
    marked `_startup_loader_carrier`; no catalog record changes.
    """
    fun_patches = list(fun_patches)
    if build_id not in STARTUP_LOADER_WINMAIN_CALL or not _ships_companion_dll(fun_patches):
        return fun_patches
    if any(
        item.get("destination") == STARTUP_LOADER_DLL
        for feature in fun_patches
        for item in feature.raw.get("companion_files", [])
    ):
        return fun_patches
    carrier = next(
        feature
        for feature in fun_patches
        if any(
            str(item.get("destination", "")).lower().endswith(".dll")
            for item in feature.raw.get("companion_files", [])
        )
    )
    raw = dict(carrier.raw)
    raw["companion_files"] = [*raw.get("companion_files", []), dict(STARTUP_LOADER_COMPANION)]
    raw["_startup_loader_carrier"] = True
    return [Record(raw) if feature is carrier else feature for feature in fun_patches]


# No Safeguards for Island Events (and Additional Events too) (island_events_any_time, all five games; the owner,
# 2026-11-15): the row itself is the Story / Cheat Upgrades' (its new events); the game's OWN island events are the
# work of "VVFP No Safeguards.dll" (native/vvfp_no_safeguards), which the patcher ships with that row on its own --
# the row's record is not changed -- and which writes its sites only when the installed-patches list names the row.
# Its record (source, destination, SHA-256) is written by scripts/build_no_safeguards_feature.py.
NO_SAFEGUARDS_ROW_SUFFIX = "_island_events_any_time"
NO_SAFEGUARDS_DLL = "VVFP No Safeguards.dll"
NO_SAFEGUARDS_RECORD = ROOT / "data" / "no_safeguards_companion.json"


def _no_safeguards_companion() -> dict[str, str]:
    """The DLL's companion record (data/no_safeguards_companion.json)."""
    return dict(json.loads(NO_SAFEGUARDS_RECORD.read_text(encoding="utf-8")))


def _attach_no_safeguards(build_id: str, fun_patches: list[FunPatch]) -> list[FunPatch]:
    """Ship "VVFP No Safeguards.dll" with the game's No Safeguards row, once; nothing without the row.  The
    carrier is a copy marked `_no_safeguards_carrier`; no catalog record changes."""
    fun_patches = list(fun_patches)
    carrier = next((feature for feature in fun_patches
                    if feature.id == f"{build_id}{NO_SAFEGUARDS_ROW_SUFFIX}"), None)
    if carrier is None or any(
        str(item.get("destination", "")).casefold() == NO_SAFEGUARDS_DLL.casefold()
        for feature in fun_patches
        for item in feature.raw.get("companion_files", [])
    ):
        return fun_patches
    raw = dict(carrier.raw)
    raw["companion_files"] = [*raw.get("companion_files", []), _no_safeguards_companion()]
    raw["_no_safeguards_carrier"] = True
    return [Record(raw) if feature is carrier else feature for feature in fun_patches]


# The third word of companions (the owner, 2026-11-17: the new multiplier sliders each need a companion, and the
# second word is nearly full): "VVFP More Companions.dll" (native/vvfp_more_companions), itself the second word's
# entry STARTUP_LOADER_COMPANIONS_2[-1], starts the companions below that a build ships, whose bits the patcher
# writes into "VVFP More Companions.txt" beside it (one decimal number).  The patcher ships it, with the first row that
# ships a third-word companion, only when there is one; its record (source, destination, SHA-256) is written by
# scripts/build_more_companions_record.py.  APPEND ONLY (native/shared/startup_companions_3.h, the same order).
STARTUP_LOADER_COMPANIONS_3 = (
    # Hungrier Villagers (all five games): a meal multiplier that is not whole food.
    MEAL_SCALE_DLL,
    # The 0.1x-10x sliders (all five games; the owner, 2026-11-17), in RUNTIME_SLIDERS' order.
    "VVFP Collectible Frequency.dll",
    "VVFP Food Gain.dll",
    "VVFP Tech Gain.dll",
    "VVFP Skill Success.dll",
    "VVFP Age Speed.dll",
    # Fix Vanilla Bugs (A New Home, The Lost Children): herb study Healing practice (second word full: moved here at the v1.35.97 merge)
    "VVFP Herb Study.dll",
    # Village Solidarity (all five games): the village's 0-100 score (second word full: moved here at the v1.35.97 merge)
    "VVFP Village Solidarity.dll",
    # Cloth Sacks for Yellow Fruit (The Tree of Life) (second word full: moved here at the v1.35.97 merge)
    "VVFP VV4 Cloth Sacks.dll",
    # Up to 99 Cutting Tools/Soap/Cloth (The Tree of Life) (second word full: moved here at the v1.35.97 merge)
    "VVFP VV4 Supply Cap.dll",
    # Fix Vanilla Bugs (The Tree of Life): no tool used on an empty source (second word full: moved here at the v1.35.97 merge)
    "VVFP VV4 Empty Sources.dll",
    # Fog of Doom Lets Red and Orange Heathens Listen (New Believers): in the Fog of Doom, a believer dropped on a Heathen in
    # the orange or red mask with Faith below -10 starts the stock listening.
    "VVFP Fog Listening.dll",
    # Fix Vanilla Bugs (The Tree of Life): the broken piers' ten hole sprites drawn from the owner's redrawn pictures
    # (separate files in Images) instead of the stock ones (second word full: placed here at the v1.35.97 merge).
    "VVFP VV4 Pier Holes.dll",
    # Practicing Devotion Builds Faith and Divine Energy (New Believers): each Devotion skill check of a believer gives a
    # 1 in 10 chance of Faith +1 and a separate 1 in 10 chance of Divine Energy +1.
    "VVFP Devotion Faith.dll",
    # Esteemed Elders in Every Game (A New Home, The Lost Children, The Tree of Life): three or more mastered skills
    # give the title "Esteemed Elder" (the villager panel and the grave), as The Secret City and New Believers do.
    "VVFP Esteemed Elders.dll",
    # The four Heathen aging rows (New Believers, the owner 2026-11-22): bit 15.
    "VVFP Heathen Aging.dll",
    # X Buttons to Remove Chosen Founders (The Tree of Life, New Believers; the owner 2026-11-24): bit 16.
    "VVFP Founder X Buttons.dll",
    # Max Divine Energy Continues to Increase (New Believers; the owner 2026-11-25): bit 17.
    "VVFP Divine Energy Cap.dll",
    # 0.1-10x Weather Changes (The Secret City, The Tree of Life, New Believers; the owner 2026-11-25).
    "VVFP Weather Frequency.dll",
    # 0.1-10x Divine Energy Gain (New Believers; the owner 2026-11-25).
    "VVFP Divine Energy Gain.dll",
    # Fix Vanilla Bugs (all five games; the owner 2026-11-26): the picture no longer freezes when a maximized or full
    # screen game window comes back from being minimized.
    "VVFP Window Restore.dll",
    # Heathen Tribe Expansion and Evolution (New Believers, v1.35.101): bit 21, the Heathens' camp life.
    "VVFP Heathen Life.dll",
    # Heathen Tribe Expansion and Evolution, and Former Villagers Among the Heathens Leave Skeletons (New Believers,
    # v1.35.101): bit 22, the Shrine to the Ancestors.
    "VVFP Heathen Mausoleum.dll",
    # Villagers Dropped on an Unfinished Statue May Honor (New Believers; the owner 2026-11-27): bit 23 (PR #898).
    "VVFP Statue Honoring.dll",
    # Sharp Full Screen Picture (AI 4K Filter) (all five games; the owner, 2026-11-26/27, 2026-12-03): the game's picture
    # drawn sharp at the screen's own size: bit 24 (bit 23 is #898's Statue Honoring).
    "VVFP Sharp Picture.dll",
    # Skin Tones (all five games; the owner 2026-11-26): bit 25.
    "VVFP Skin Tones.dll",
    # Big Game Window (A New Home .. The Tree of Life; the owner, 2026-12-05: "Always big"): bit 26, after Window
    # Restore (bit 20, which starts the full screen mouse fix it needs) and the AI 4K Filter (bit 24, which sizes the
    # window itself when installed).
    "VVFP Big Window.dll",
    # No Racing or Jumping Contest (The Tree of Life, New Believers; the owner, 2026-12-07): bit 27.
    "VVFP No Racing.dll",
    # Heathen Masks on the Shrine to the Ancestors and Masks on the Mausoleum's Graves (New Believers; the owner,
    # 2026-12-07): bit 28, a grave's portrait wears the mask its villager wore.
    "VVFP Grave Masks.dll",
    # All Children Collect a Dropped-On Item (all five games; the owner, 2026-12-07): bit 29.
    "VVFP All Children Collect.dll",
    # Recharge God Powers (New Believers; the owner, 2026-12-07): bit 30.
    "VVFP Recharge God Powers.dll",
    # Polish the Tribute Statue (New Believers; the owner, 2026-12-07): bit 31.
    "VVFP Statue Polishing.dll",
)
# The FOURTH word (the third is full, 32 of 32): the same chain companion starts it, its bits on the second line of
# the same "VVFP More Companions.txt" (written only when a build ships one of these).  APPEND ONLY
# (native/shared/startup_companions_4.h, the same order).
STARTUP_LOADER_COMPANIONS_4 = (
    # Custom Stuff (all five games; the owner, 2026-11-19 and 2026-12-27): the player's own names; bit 0, after Last
    # Names (the first word) and Unicode Text (the second), whose routines it uses.
    "VVFP Custom Names.dll",
    # Custom Stuff: the player's own likes and dislikes; bit 1.
    "VVFP Custom Likes.dll",
    # Time Controls (all five games; the owner, 2026-12-30): bit 2.
    "VVFP Time Controls.dll",
    # Fraternal Twins and Triplets (all five games; the owner, 2026-12-30): bit 3.
    "VVFP Fraternal Twins.dll",
)
MORE_COMPANIONS_DLL = "VVFP More Companions.dll"
MORE_COMPANIONS_CHOICE_FILE = "VVFP More Companions.txt"
MORE_COMPANIONS_RECORD = ROOT / "data" / "more_companions_companion.json"


def _more_companions_companion() -> dict[str, str]:
    """The chain companion's record (data/more_companions_companion.json)."""
    return dict(json.loads(MORE_COMPANIONS_RECORD.read_text(encoding="utf-8")))


def _startup_loader_mask_3(fun_patches: list[FunPatch]) -> int:
    """The third word's bits: the STARTUP_LOADER_COMPANIONS_3 this selection ships (0: none)."""
    shipped = {
        str(item.get("destination", "")).casefold()
        for feature in fun_patches
        for item in feature.raw.get("companion_files", [])
    }
    return sum(1 << index for index, name in enumerate(STARTUP_LOADER_COMPANIONS_3) if name.casefold() in shipped)


def _startup_loader_mask_4(fun_patches: list[FunPatch]) -> int:
    """The fourth word's bits: the STARTUP_LOADER_COMPANIONS_4 this selection ships (0: none)."""
    shipped = {
        str(item.get("destination", "")).casefold()
        for feature in fun_patches
        for item in feature.raw.get("companion_files", [])
    }
    return sum(1 << index for index, name in enumerate(STARTUP_LOADER_COMPANIONS_4) if name.casefold() in shipped)


def _attach_more_companions(fun_patches: list[FunPatch]) -> list[FunPatch]:
    """Ship "VVFP More Companions.dll" with the first row that ships a third or fourth word companion, once; nothing when no
    row does.  The carrier is a copy marked `_more_companions_carrier`; no catalog record changes."""
    fun_patches = list(fun_patches)
    if not (_startup_loader_mask_3(fun_patches) or _startup_loader_mask_4(fun_patches)) or any(
        str(item.get("destination", "")).casefold() == MORE_COMPANIONS_DLL.casefold()
        for feature in fun_patches
        for item in feature.raw.get("companion_files", [])
    ):
        return fun_patches
    names = {name.casefold() for name in (*STARTUP_LOADER_COMPANIONS_3, *STARTUP_LOADER_COMPANIONS_4)}
    carrier = next(feature for feature in fun_patches
                   if any(str(item.get("destination", "")).casefold() in names
                          for item in feature.raw.get("companion_files", [])))
    raw = dict(carrier.raw)
    raw["companion_files"] = [*raw.get("companion_files", []), _more_companions_companion()]
    raw["_more_companions_carrier"] = True
    return [Record(raw) if feature is carrier else feature for feature in fun_patches]


# The player's save root (docs/wip/custom-save-folder-plan.md, option (a); the owner, 2026-12-11: "Custom Save Folder
# Location for each of the games or all of them"): "VVFP Save Folder.dll" makes the folder the player picked for a
# copy stand in for Documents, so the game saves in <root>\LDW\<exe name>.  It ships with every build that ships a
# companion and does nothing until "VVFP Save Folder.txt" is beside it (VVFP Startup.dll starts it only then), so a
# later change of folder is only that file (src/vv_save_folder.py write_choice): no re-patch.
SAVE_FOLDER_DLL = "VVFP Save Folder.dll"
SAVE_FOLDER_RECORD = ROOT / "data" / "save_folder_companion.json"
SAVE_FOLDER_CHOICE_FILE = "VVFP Save Folder.txt"
# What the next patch writes: None keeps the copy's own choice (the file is the player's and is carried over by a
# re-patch like any file the patcher does not own); "" writes the default (Documents); a folder writes that folder.
_save_folder_choice: str | None = None


def set_save_folder_choice(root: str | os.PathLike[str] | None) -> str | None:
    """Choose the save root the next patch writes (None: keep each copy's own; "": Documents)."""
    global _save_folder_choice
    if root is None:
        _save_folder_choice = None
    elif str(root).strip() == "":
        _save_folder_choice = ""
    else:
        import vv_save_folder
        try:
            _save_folder_choice = str(vv_save_folder.normalize_root(str(root).strip()))
        except vv_save_folder.SaveRootError as exc:
            raise PatcherError(str(exc)) from exc
    return _save_folder_choice


def save_folder_choice() -> str | None:
    return _save_folder_choice


def _save_folder_companion() -> dict[str, str]:
    """The save root companion's record (data/save_folder_companion.json)."""
    return dict(json.loads(SAVE_FOLDER_RECORD.read_text(encoding="utf-8")))


def _attach_save_folder(build_id: str, fun_patches: list[FunPatch]) -> list[FunPatch]:
    """Ship "VVFP Save Folder.dll" with the first row that ships a companion DLL, once; nothing when none does (then
    there is no loader to start it).  The carrier is a copy marked `_save_folder_carrier`; no catalog record
    changes."""
    fun_patches = list(fun_patches)
    # Until the main PC builds the DLL and writes its record (shipped binaries are built there, with the pinned
    # toolchain), there is nothing to ship: the build is exactly as before.
    if not SAVE_FOLDER_RECORD.is_file():
        return fun_patches
    if build_id not in STARTUP_LOADER_WINMAIN_CALL or not _ships_companion_dll(fun_patches) or any(
        str(item.get("destination", "")).casefold() == SAVE_FOLDER_DLL.casefold()
        for feature in fun_patches
        for item in feature.raw.get("companion_files", [])
    ):
        return fun_patches
    carrier = next(feature for feature in fun_patches
                   if any(str(item.get("destination", "")).lower().endswith(".dll")
                          and item.get("destination") != STARTUP_LOADER_DLL
                          for item in feature.raw.get("companion_files", [])))
    raw = dict(carrier.raw)
    raw["companion_files"] = [*raw.get("companion_files", []), _save_folder_companion()]
    raw["_save_folder_carrier"] = True
    return [Record(raw) if feature is carrier else feature for feature in fun_patches]


def _write_save_folder_choice(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    """The chosen save root beside the companion, when this patch was given one (set_save_folder_choice); with
    none, nothing is written and the copy keeps its own file."""
    if _save_folder_choice is None:
        return
    import vv_save_folder
    for feature in fun_patches:
        for item in feature.raw.get("companion_files", []):
            if str(item.get("destination", "")).casefold() != SAVE_FOLDER_DLL.casefold():
                continue
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            # The start notice in the copy's language (a language applied after the build refreshes it:
            # vv_translations.apply_choice).
            vv_save_folder.write_choice(dll.parent, _save_folder_choice or None,
                                        vv_save_folder.notice_for(output_folder))


def _write_more_companions_choice(output_folder: Path, fun_patches: list[FunPatch]) -> None:
    """The third word beside the chain companion, when the build ships it, and the fourth on a second line when the
    build ships any of its companions."""
    fourth = _startup_loader_mask_4(fun_patches)
    for feature in fun_patches:
        for item in feature.raw.get("companion_files", []):
            if str(item.get("destination", "")).casefold() != MORE_COMPANIONS_DLL.casefold():
                continue
            dll = patcher_files.long_path(output_folder / _safe_companion_destination(item["destination"]))
            dll.parent.mkdir(parents=True, exist_ok=True)
            (dll.parent / MORE_COMPANIONS_CHOICE_FILE).write_text(
                f"{_startup_loader_mask_3(fun_patches)}\n" + (f"{fourth}\n" if fourth else ""),
                encoding="ascii", newline="\n")


def _attach_automatic_companions(
    build_id: str, fun_patches: list[FunPatch]
) -> list[FunPatch]:
    """The companions the patcher adds on its own: the Start Over reset
    (with its hooks), No Safeguards' companion (with its row), the third
    word's chain companion, the save root companion and the game-start
    loader."""
    return _attach_startup_loader(
        build_id, _attach_save_folder(build_id, _attach_more_companions(
            _attach_no_safeguards(build_id, _attach_start_over_reset(build_id, fun_patches))))
    )


def _startup_loader_block(
    block_va: int,
    game_number: int,
    shipped_mask: int,
    get_module_handle_iat: int,
    get_proc_address_iat: int,
    winmain_va: int,
    shipped_mask_2: int = 0,
) -> bytes:
    """The .vvfpst payload: its strings, then the stub.

    Entered by `call` in place of `call WinMain`:

        pushad; sub esp, 0x410; mov esi, esp          ; WCHAR path[0x208]
        ebx = GetModuleHandleA("KERNEL32.dll")        ; 0 -> done
        GetProcAddress(ebx, "GetModuleFileNameW")(NULL, esi, 0x208)
                                                      ; 0 or >= 0x208 -> done
        edi = the last backslash + 1                  ; none -> done
        the tail does not fit in the buffer -> done
        copy L"Virtual Villagers Fun Patcher Files\\VVFP Startup.dll" there
        GetProcAddress(ebx, "LoadLibraryExW")(esi, NULL,
                                              LOAD_WITH_ALTERED_SEARCH_PATH)
          -> GetProcAddress(., "VvfpStartup")
          -> call (game, the bits of the companions this build ships)
      done:
        add esp, 0x410; popad; jmp WinMain

    The DLL is loaded by its full path in the patcher's folder beside the
    executable (src/patcher_files.py), never by the search order or the
    current directory. Every failure goes to `done`, so WinMain always runs,
    with the stack and registers exactly as the C runtime's call left them.
    """
    def u32(value: int) -> bytes:
        return struct.pack("<I", value & 0xFFFFFFFF)

    extended = shipped_mask_2 != 0
    offsets, code_offset = _startup_loader_layout(extended)
    code = bytearray()
    fixups: list[tuple[int, str, int]] = []
    labels: dict[str, int] = {}

    def jump(opcode: bytes, label: str) -> None:
        """A jump to `label`: `opcode` is the near form (rel32)."""
        code.extend(opcode)
        fixups.append((len(code), label, 4))
        code.extend(b"\0\0\0\0")

    jz, jae, jb, jne, ja = b"\x0F\x84", b"\x0F\x83", b"\x0F\x82", b"\x0F\x85", b"\x0F\x87"
    tail_bytes = len(STARTUP_LOADER_TAIL)
    code += b"\x60"                                   # pushad
    code += b"\x81\xEC" + u32(STARTUP_LOADER_PATH_BYTES)   # sub esp, 0x410
    code += b"\x8B\xF4"                               # mov esi, esp
    code += b"\x68" + u32(block_va + offsets["kernel32"])  # push "KERNEL32.dll"
    code += b"\xFF\x15" + u32(get_module_handle_iat)  # call [GetModuleHandleA]
    code += b"\x85\xC0"                               # test eax, eax
    jump(jz, "done")
    code += b"\x8B\xD8"                               # mov ebx, eax (kernel32)
    code += b"\x68" + u32(block_va + offsets["module_file_name"])
    code += b"\x53"                                   # push ebx
    code += b"\xFF\x15" + u32(get_proc_address_iat)   # GetProcAddress
    code += b"\x85\xC0"
    jump(jz, "done")
    code += b"\x68" + u32(STARTUP_LOADER_PATH_WCHARS)  # push 0x208
    code += b"\x56"                                   # push esi
    code += b"\x6A\x00"                               # push 0 (this executable)
    code += b"\xFF\xD0"                               # call GetModuleFileNameW
    code += b"\x85\xC0"
    jump(jz, "done")                                  # unreadable
    code += b"\x3D" + u32(STARTUP_LOADER_PATH_WCHARS)  # cmp eax, 0x208
    jump(jae, "done")                                 # cut short
    code += b"\x8D\x3C\x46"                           # lea edi, [esi+eax*2]
    labels["scan"] = len(code)
    code += b"\x83\xEF\x02"                           # sub edi, 2
    code += b"\x3B\xFE"                               # cmp edi, esi
    jump(jb, "done")                                  # no backslash
    code += b"\x66\x83\x3F\x5C"                       # cmp word [edi], '\\'
    jump(jne, "scan")
    code += b"\x83\xC7\x02"                           # add edi, 2
    code += b"\x8D\x87" + u32(tail_bytes)              # lea eax, [edi+tail]
    code += b"\x2B\xC6"                               # sub eax, esi
    code += b"\x3D" + u32(STARTUP_LOADER_PATH_BYTES)   # cmp eax, 0x410
    jump(ja, "done")                                  # the folder is too long
    code += b"\x56"                                   # push esi
    code += b"\xBE" + u32(block_va + offsets["tail"])  # mov esi, tail
    code += b"\xB9" + u32(tail_bytes)                  # mov ecx, tail bytes
    code += b"\xF3\xA4"                               # rep movsb (with its NUL)
    code += b"\x5E"                                   # pop esi
    code += b"\x68" + u32(block_va + offsets["load_library"])
    code += b"\x53"                                   # push ebx
    code += b"\xFF\x15" + u32(get_proc_address_iat)   # GetProcAddress
    code += b"\x85\xC0"
    jump(jz, "done")
    code += b"\x6A" + bytes([LOAD_WITH_ALTERED_SEARCH_PATH])
    code += b"\x6A\x00"                               # push 0
    code += b"\x56"                                   # push esi (the full path)
    code += b"\xFF\xD0"                               # call LoadLibraryExW
    code += b"\x85\xC0"
    jump(jz, "done")                                  # not shipped
    code += b"\x68" + u32(block_va + offsets["export_ex" if extended else "export"])
    code += b"\x50"                                   # push module
    code += b"\xFF\x15" + u32(get_proc_address_iat)
    code += b"\x85\xC0"
    jump(jz, "done")
    if extended:                                      # VvfpStartupEx(game, shipped, shipped2)
        code += b"\x68" + u32(shipped_mask_2)        # push shipped2
    code += b"\x68" + u32(shipped_mask)              # push shipped
    code += b"\x6A" + bytes([game_number])            # push game
    code += b"\xFF\xD0"                               # call eax (stdcall)
    labels["done"] = len(code)
    code += b"\x81\xC4" + u32(STARTUP_LOADER_PATH_BYTES)   # add esp, 0x410
    code += b"\x61"                                   # popad
    code += b"\xE9"
    jump_end = block_va + code_offset + len(code) + 4
    code += u32(winmain_va - jump_end)
    for at, label, size in fixups:
        struct.pack_into("<i", code, at, labels[label] - (at + size))
    head = bytearray(code_offset)
    for key, text in (
        ("kernel32", STARTUP_LOADER_KERNEL32),
        ("module_file_name", STARTUP_LOADER_MODULE_FILE_NAME),
        ("load_library", STARTUP_LOADER_LOAD_LIBRARY),
        ("export", STARTUP_LOADER_EXPORT_NAME),
        ("tail", STARTUP_LOADER_TAIL),
        ("export_ex", STARTUP_LOADER_EXPORT_EX_NAME),
    ):
        if key in offsets:
            head[offsets[key] : offsets[key] + len(text)] = text
    return bytes(head + code)


def _import_slot(data: bytes, info: dict[str, Any], dll: bytes, function: bytes) -> int | None:
    """The IAT slot VA of `dll`!`function` by name, from the image's own
    import directory; None when it is not imported."""
    base = info["image_base"]
    rva = info["dirs"][1][0] if len(info["dirs"]) > 1 else 0
    if not rva:
        return None
    at = _nci_rva_to_off(info, rva)
    while at is not None and at + 20 <= len(data):
        original, _, _, name_rva, first = struct.unpack_from("<IIIII", data, at)
        if not name_rva and not first:
            return None
        name_at = _nci_rva_to_off(info, name_rva)
        if name_at is not None and data[name_at : data.index(b"\0", name_at)].lower() == dll.lower():
            lookup = _nci_rva_to_off(info, original or first)
            index = 0
            while lookup is not None:
                thunk = struct.unpack_from("<I", data, lookup + 4 * index)[0]
                if thunk == 0:
                    break
                if not thunk & 0x80000000:
                    hint = _nci_rva_to_off(info, thunk)
                    if hint is not None and data[hint + 2 : data.index(b"\0", hint + 2)] == function:
                        return base + first + 4 * index
                index += 1
        at += 20
    return None


def _apply_startup_loader(
    data: bytearray,
    build_id: str,
    fun_patches: list[FunPatch],
    applied: list[dict[str, str]] | None = None,
    check_logs_automatically: bool = True,
) -> dict[str, Any] | None:
    """Append .vvfpst and route the C runtime's `call WinMain` through it.

    Only when the selection ships a companion DLL (otherwise None and nothing
    changes). In place; recomputes the PE checksum. Raises when the build
    needs the loader and it cannot be added, so no build ships companions
    that would start late. `check_logs_automatically` sets
    STARTUP_LOADER_CHECK_LOGS in the word the stub passes.
    """
    if build_id not in STARTUP_LOADER_WINMAIN_CALL or not _ships_companion_dll(fun_patches):
        return None
    call_va, winmain_va = STARTUP_LOADER_WINMAIN_CALL[build_id]
    try:
        info = _nci_pe_info(bytes(data))
    except ValueError as exc:
        raise PatcherError(f"Startup loader: {exc}.") from exc
    base = info["image_base"]
    call_off = _nci_rva_to_off(info, call_va - base)
    stock_call = b"\xE8" + struct.pack("<i", winmain_va - (call_va + 5))
    if call_off is None or bytes(data[call_off : call_off + 5]) != stock_call:
        raise PatcherError(
            f"Startup loader: 0x{call_va:X} is not the stock call of WinMain in this "
            f"{build_id.upper()} build."
        )
    slots = {
        name: _import_slot(bytes(data), info, b"kernel32.dll", name)
        for name in (b"GetModuleHandleA", b"GetProcAddress")
    }
    if any(slot is None for slot in slots.values()):
        raise PatcherError("Startup loader: a kernel32 import it needs is missing.")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    count = struct.unpack_from("<H", data, pe + 6)[0]
    optional = pe + 24
    optional_size = struct.unpack_from("<H", data, pe + 20)[0]
    section_alignment, file_alignment = struct.unpack_from("<II", data, optional + 32)
    size_of_headers = struct.unpack_from("<I", data, optional + 60)[0]
    table = optional + optional_size
    entry = table + 40 * count
    sections = info["sections"]
    first_raw = min(s["raw"] for s in sections if s["rsize"])
    if any(s["name"] == STARTUP_LOADER_SECTION for s in sections):
        raise PatcherError("Startup loader: the build already has a .vvfpst section.")
    if entry + 40 > min(size_of_headers, first_raw) or any(data[entry : entry + 40]):
        raise PatcherError("Startup loader: no free section header slot.")
    file_end = max(s["raw"] + s["rsize"] for s in sections)
    if len(data) != file_end:
        raise PatcherError("Startup loader: the image has data after its last section.")
    align = lambda value, unit: (value + unit - 1) // unit * unit  # noqa: E731
    section_rva = align(
        max(s["vaddr"] + max(s["vsize"], 1) for s in sections), section_alignment
    )
    raw_pointer = align(len(data), file_alignment)
    shipped_2 = _startup_loader_mask_2(fun_patches)
    code_offset = _startup_loader_layout(shipped_2 != 0)[1]
    block = _startup_loader_block(
        base + section_rva,
        int(build_id.removeprefix("vv")),
        _startup_loader_mask(build_id, fun_patches)
        | (STARTUP_LOADER_CHECK_LOGS if check_logs_automatically else 0),
        slots[b"GetModuleHandleA"],
        slots[b"GetProcAddress"],
        winmain_va,
        shipped_2,
    )
    raw_size = align(len(block), file_alignment)
    payload = bytes(raw_pointer - len(data)) + block + bytes(raw_size - len(block))
    header = (
        STARTUP_LOADER_SECTION.ljust(8, b"\0")
        + struct.pack(
            "<IIIIIIHHI",
            len(block), section_rva, raw_size, raw_pointer, 0, 0, 0, 0,
            0x60000020,                # code, execute, read: never writable
        )
    )
    size_of_image = align(section_rva + len(block), section_alignment)
    hook = b"\xE8" + struct.pack(
        "<i", base + section_rva + code_offset - (call_va + 5)
    )
    writes = [
        (pe + 6, struct.pack("<H", count + 1), "NumberOfSections: add .vvfpst"),
        (optional + 56, struct.pack("<I", size_of_image), "SizeOfImage through .vvfpst"),
        (entry, header, "the .vvfpst section header (R-X)"),
        (call_off, hook, "route the C runtime's call of WinMain through the startup loader"),
    ]
    records: list[dict[str, str]] = []
    for offset, after, purpose in writes:
        before = bytes(data[offset : offset + len(after)])
        data[offset : offset + len(after)] = after
        records.append({
            "offset": f"0x{offset:X}",
            "before": before.hex().upper(),
            "after": after.hex().upper(),
            "purpose": purpose,
            "owner": "automatic:startup_loader",
        })
    append_at = len(data)
    data.extend(payload)
    records.append({
        "offset": f"0x{append_at:X}",
        "before": "",
        "after": payload.hex().upper(),
        "purpose": (
            "the startup loader: load VVFP Startup.dll by its full path in "
            f"'{patcher_files.PATCHER_FILES_FOLDER}' (wide API) and call "
            "VvfpStartup(game), then the game's own WinMain; Check logs automatically: "
            + ("on" if check_logs_automatically else "off")
        ),
        "owner": "automatic:startup_loader",
        "virtual_address": f"0x{base + section_rva:X}",
    })
    checksum_offset, _ = _pe_checksum_layout(data)
    struct.pack_into("<I", data, checksum_offset, 0)
    struct.pack_into("<I", data, checksum_offset, pe_checksum(data))
    if applied is not None:
        applied.extend(records)
    return {
        "section_va": base + section_rva,
        "stub_va": base + section_rva + code_offset,
        "call_va": call_va,
        "winmain_va": winmain_va,
        "writes": records,
    }


# THE EXECUTABLE'S OWN COMPANION LOOKUPS.
#
# Code the patcher writes into the executables reaches a companion with
#
#     push <"VVFP ... .dll">
#     call dword ptr [LoadLibraryA]       ; FF 15 <import slot>
#
# (some after a GetModuleHandleA of the same name). LoadLibraryA of a bare
# name is the DLL search order: the executable's folder, the system folders,
# the current directory, PATH -- never the patcher's folder, and open to any
# same-named file on that path. Every companion such a stub names is loaded
# by "VVFP Startup.dll" at game start, by its full path in the patcher's
# folder, before the game runs any code of its own; so each of those calls is
# routed to GetModuleHandleA instead -- the same six bytes calling another
# import slot, with the same stdcall contract (one name, a module or 0) --
# which only ever finds a module already in the process and never searches
# for a file. A companion that is not loaded (not shipped, or its load
# failed) is 0 there, which every stub already treats as "not shipped".
COMPANION_LOOKUP_OWNER = "automatic:companion_lookup"


def _route_companion_loads(
    data: bytearray, applied: list[dict[str, str]] | None = None
) -> list[dict[str, Any]]:
    """Route every `push "VVFP ... .dll"; call [LoadLibraryA]` in the image to
    GetModuleHandleA (see above). In place; recomputes the PE checksum when
    anything changed. Returns the sites, each with the name it pushes."""
    try:
        info = _nci_pe_info(bytes(data))
    except (ValueError, struct.error):
        return []                     # not a PE image: there is no call to route
    image = bytes(data)
    load_library = _import_slot(image, info, b"kernel32.dll", b"LoadLibraryA")
    module_handle = _import_slot(image, info, b"kernel32.dll", b"GetModuleHandleA")
    if load_library is None:
        return []
    base = info["image_base"]
    call = b"\xFF\x15" + struct.pack("<I", load_library)
    sites: list[dict[str, Any]] = []
    at = image.find(call)
    while at >= 0:
        if at >= 5 and image[at - 5] == 0x68:
            name_va = struct.unpack_from("<I", image, at - 4)[0]
            name_off = _nci_rva_to_off(info, (name_va - base) & 0xFFFFFFFF)
            name = b""
            if name_off is not None and 0 <= name_off < len(image):
                end = image.find(b"\0", name_off, name_off + 64)
                name = image[name_off:end] if end > 0 else b""
            if name.startswith(b"VVFP ") and name.lower().endswith(b".dll"):
                sites.append({"offset": at, "name": name.decode("ascii")})
        at = image.find(call, at + 1)
    if not sites:
        return []
    if module_handle is None:
        raise PatcherError("Companion lookups: GetModuleHandleA is not imported.")
    after = b"\xFF\x15" + struct.pack("<I", module_handle)
    for site in sites:
        offset = site["offset"]
        data[offset : offset + 6] = after
        if applied is not None:
            applied.append({
                "offset": f"0x{offset:X}",
                "before": call.hex().upper(),
                "after": after.hex().upper(),
                "purpose": (
                    f"find {site['name']} among the modules VVFP Startup.dll loaded "
                    f"from '{patcher_files.PATCHER_FILES_FOLDER}' (GetModuleHandleA) "
                    "instead of searching for it by name (LoadLibraryA)"
                ),
                "owner": COMPANION_LOOKUP_OWNER,
            })
    checksum_offset, _ = _pe_checksum_layout(data)
    struct.pack_into("<I", data, checksum_offset, 0)
    struct.pack_into("<I", data, checksum_offset, pe_checksum(data))
    return sites


# The publish's hidden folders beside the output: a staging tree, the prior
# install's backup, a failed publication and the recovery folder.  Their names
# are short and fixed-length (".vvfp-<kind>-<8 hex>"), never derived from the
# output's own name: ".<name>.staging-<32 hex>" made the staging tree 42
# characters deeper than the output, so a folder whose game, companions and
# logs all fit was refused (the owner, 2026-10-26: a 256-villager Secret City
# build in "...\Modded Games" needed 263 characters only in staging).
PUBLISH_SIBLING_TOKEN = 8
PUBLISH_SIBLING_KINDS = ("stage", "backup", "failed", "recovery")
# Where an unresolved publish keeps the prior install and the failed publication.
RECOVERY_RETAINED_FOLDERS = ("backup", "failed-publication")


def _publish_sibling(parent: Path, kind: str, token: str | None = None) -> Path:
    """A hidden sibling folder for the publish, e.g. ".vvfp-stage-1a2b3c4d"."""
    return parent / f".vvfp-{kind}-{token if token is not None else uuid.uuid4().hex[:PUBLISH_SIBLING_TOKEN]}"


def _game_opened_relatives(
    fun_patches: list[FunPatch],
    output_name: str = "",
    source_folder: Path | None = None,
) -> list[str]:
    """Every file of the build the GAME itself opens, relative to the game
    folder: the modified executable, the game's own files copied from
    `source_folder`, every companion the build ships (the DLLs the game loads
    and the images, fonts and word lists it or its companions read; their
    licence texts are never longer than the fonts beside them), and the files
    written there later for the game to read (the Translations window's
    Translation.txt, the Unicode Font choice and font file, the Heathen mask
    atlas). The patcher's own reports are not among them: only the patcher
    reads and writes those (through long_path), so their length never matters."""
    relatives: list[str] = []
    for feature in fun_patches:
        for item in feature.raw.get("companion_files", []):
            installed = _safe_companion_destination(item["destination"])
            relatives.append(str(installed))
            if feature.id.endswith("_louder_wind_flutes"):
                relatives.append(str(installed.parent / LOUDER_FLUTES_CHOICE_FILE))
            if feature.id.endswith("_more_frequent_island_events"):
                relatives.append(str(installed.parent / ISLAND_FREQUENCY_CHOICE_FILE))
            if str(item.get("destination", "")).casefold() == MEAL_SCALE_DLL.casefold():
                relatives.append(str(installed.parent / MEAL_SCALE_CHOICE_FILE))
            for slider in RUNTIME_SLIDERS:
                if str(item.get("destination", "")).casefold() == slider.dll.casefold():
                    relatives.append(str(installed.parent / slider.choice_file))
            if str(item.get("destination", "")).casefold() == MORE_COMPANIONS_DLL.casefold():
                relatives.append(str(installed.parent / MORE_COMPANIONS_CHOICE_FILE))
            if str(item.get("destination", "")).casefold() == SAVE_FOLDER_DLL.casefold():
                relatives.append(str(installed.parent / SAVE_FOLDER_CHOICE_FILE))
            if feature.id.endswith("_unicode_font"):
                relatives.append(str(installed.parent / UNICODE_FONT_CHOICE_FILE))
                if _unicode_font_file is not None:
                    relatives.append(str(installed.parent / UNICODE_FONT_FILE_FOLDER
                                         / _font_file_name_for_companion(_unicode_font_file)))
            if item.get("destination") == vv_village_scores.SOLIDARITY_DLL:
                relatives.append(str(installed.parent / vv_village_scores.SOLIDARITY_CHOICE_FILE))
            if str(item.get("destination", "")).casefold() == SKIN_TONES_DLL.casefold():
                relatives.append(str(installed.parent / SKIN_TONES_CHOICE_FILE))
                relatives.append(str(installed.parent / SKIN_TONES_RANDOM_FILE))
                relatives.append(str(installed.parent / SKIN_TONES_TWINS_FILE))
            if str(item.get("destination", "")).casefold() == "vvfp translations.dll":
                relatives.append(str(Path(patcher_files.PATCHER_FILES_FOLDER) / "Translation" / "Translation.txt"))
    if relatives:
        # Written by a companion at run time (src/patcher_files.py RUNTIME_GAME_FILES).
        relatives.extend(str(Path(*name.split("/"))) for name in patcher_files.RUNTIME_GAME_FILES)
    if output_name:
        relatives.append(output_name)
    if source_folder is not None:
        long_source = patcher_files.long_path(source_folder)
        if long_source.is_dir():
            # As _copy_game_folder_direct copies it: through its links, never one back to it.
            _refuse_looping_links(source_folder)
            for path in long_source.rglob("*"):
                if not path.is_file():
                    continue
                relative = path.relative_to(long_source)
                # An earlier build's reports (a source folder the patcher made):
                # the staged copy drops them, and the game never opens them.
                if patcher_files.is_patch_log_name(relative.name)                         or relative.name.casefold() == patcher_files.TRANSPARENCY_FILENAME.casefold():
                    continue
                # The collection's older long-named folder: the staged copy drops it too
                # (_remove_legacy_collection_folder), so its long names never refuse a folder.
                if _legacy_collection_relative(relative) and _LEGACY_COLLECTION_FILE.match(relative.name):
                    continue
                relatives.append(str(relative))
    return relatives


def _require_patcher_files_path_fits(
    output_folder: Path,
    fun_patches: list[FunPatch],
    output_name: str = "",
    source_folder: Path | None = None,
) -> None:
    """Refuse, before anything is written, an output folder so deep that the
    GAME could not open one of its own files there.

    The games are 32-bit programs that are not long-path aware, so Windows
    lets them open a path of at most MAX_PATH - 1 (259) characters, even where
    long paths are switched on: a companion past it would never load (the
    build would start, but none of its add-ons), and a game file past it would
    never be read. Every file the game opens (_game_opened_relatives) is
    measured in the output folder, in UTF-16 units as Windows counts them.

    Everything else is the patcher's own and goes through long_path, so it is
    never the reason for a refusal (the owner, 2026-11-09: "fix the path too
    long bug when trying to patch games"): the patch log and the transparency
    log, the hidden staging, backup, failed and recovery folders beside the
    output (".vvfp-<kind>-<8 hex>", see _publish_sibling) and the player's own
    files a re-patch carries over. The folder is taken as the player gave it
    (os.path.abspath, not resolve(): a mapped or subst drive stays the short
    path the game will see).
    """
    relatives = _game_opened_relatives(fun_patches, output_name, source_folder)
    if not relatives:
        return
    output = Path(os.path.abspath(output_folder))
    limit = patcher_files.MAX_PATH - 1
    worst_relative = max(relatives, key=lambda relative: patcher_files.windows_length(output / relative))
    worst = output / worst_relative
    length = patcher_files.windows_length(worst)
    if length <= limit:
        return
    over = length - limit
    parent = output.parent
    allowed = patcher_files.windows_length(parent) - over
    if allowed >= 3:
        fix = (
            f"Choose an output folder whose path is at most {allowed} characters long "
            f"(\"{parent}\" is {patcher_files.windows_length(parent)}), for example a folder near the top "
            "of a drive such as C:\\Games."
        )
    else:
        fix = "No output folder is short enough for this file."
    raise PatcherError(
        "The output folder's path is too long for the game: it could not open "
        f"{worst_relative} at {worst}, a path of {length} characters, {over} more than the {limit} "
        "Windows lets the game use (the games cannot use longer paths, even where Windows allows them). "
        f"Nothing was written. {fix}"
    )


def tech_cost_price(stock: int, multiplier) -> int:
    """A technology price at x `multiplier`: the stock price x N rounded to a whole tech point (halves up), never
    below 1 -- a price of 0 would make the technology free (the owner's cheats rule: free is a cheat, never a slider
    step)."""
    return max(1, (stock * multiplier_tenths(multiplier) + 5) // 10)


def tech_cost_multiplier_applied(applied: list[dict[str, str]]) -> int | float | None:
    """The 0.1-10x Tech Cost multiplier a build's applied records give (read from the purpose's "at x N", else the
    biggest price's after / before to a tenth), or None when the row is not in the build."""
    best = None
    for record in applied:
        if str(record.get("owner", "")).endswith("_tech_cost_multiplier") and record.get("before"):
            tail = str(record.get("purpose", "")).rsplit(" at x ", 1)
            said = parse_multiplier(tail[1].split(" ", 1)[0]) if len(tail) == 2 and tail[1].strip() else None
            if said is not None:
                return said
            stock = struct.unpack("<i", bytes.fromhex(record["before"]))[0]
            value = struct.unpack("<i", bytes.fromhex(record["after"]))[0]
            if stock > 0 and (best is None or stock > best[0]):
                best = (stock, value)
    return None if best is None else multiplier_number(max(1, round(best[1] * 10 / best[0])))


def validate_tech_cost_multiplier(multiplier) -> int | float:
    """The 0.1-10x Tech Cost multiplier as a number 0.1 to 10 (one decimal place), or a PatcherError."""
    return validate_multiplier("0.1-10x Tech Cost", multiplier, TECH_COST_MULTIPLIER_RANGE)


def apply_tech_cost_multiplier(
    data: bytearray,
    build_id: str,
    multiplier,
    applied: list[dict[str, str]],
) -> None:
    """0.1-10x Tech Cost at x `multiplier`: every price site of the rendered row (its manifest's x 3 bytes) is
    written as its stock value x the multiplier (tech_cost_price), and its applied record says so.  Nothing when
    the row is not in the build.  In place; the PE checksum is recomputed when anything changed."""
    multiplier = validate_tech_cost_multiplier(multiplier)
    owner = f"feature:{build_id}_tech_cost_multiplier"
    records = [record for record in applied if record.get("owner") == owner]
    if not records:
        return
    for record in records:
        offset = int(record["offset"], 16)
        before, after = bytes.fromhex(record["before"]), bytes.fromhex(record["after"])
        if len(before) != 4 or bytes(data[offset:offset + 4]) != after:
            raise PatcherError(
                f"0.1-10x Tech Cost: the price at 0x{offset:X} is not the rendered one. Nothing was written."
            )
        stock = struct.unpack("<i", before)[0]
        value = tech_cost_price(stock, multiplier)
        new = struct.pack("<i", value)
        data[offset:offset + 4] = new
        record["after"] = new.hex().upper()
        record["purpose"] = record["purpose"].replace(
            f" -> {TECH_COST_MANIFEST_MULTIPLIER * stock:,} at x {TECH_COST_MANIFEST_MULTIPLIER}",
            f" -> {value:,} at x {multiplier_text(multiplier)}")
    checksum_offset, _ = _pe_checksum_layout(data)
    struct.pack_into("<I", data, checksum_offset, 0)
    struct.pack_into("<I", data, checksum_offset, pe_checksum(data))


def meal_multiplier_applied(applied: list[dict[str, str]]) -> int | float | None:
    """Hungrier Villagers' multiplier a build's applied records give (the purpose's "at x N", else a meal site's
    -after / 2), or None when the row is not in the build."""
    for record in applied:
        if str(record.get("owner", "")).endswith("_hungrier_villagers") and record.get("after"):
            tail = str(record.get("purpose", "")).rsplit(" at x ", 1)
            said = parse_multiplier(tail[1].split(" ", 1)[0]) if len(tail) == 2 and tail[1].strip() else None
            if said is not None:
                return said
            value = struct.unpack("<b", bytes.fromhex(record["after"]))[0]
            if value < 0:
                return multiplier_number(-value * 10 // MEAL_STOCK)
    return None


def validate_meal_multiplier(multiplier) -> int | float:
    """Hungrier Villagers' multiplier as a number 0.1 to 10 (one decimal place), or a PatcherError."""
    return validate_multiplier("Hungrier Villagers", multiplier, MEAL_MULTIPLIER_RANGE)


def apply_meal_multiplier(
    data: bytearray,
    build_id: str,
    multiplier,
    applied: list[dict[str, str]],
) -> None:
    """Hungrier Villagers at x `multiplier`: each meal site of the rendered row (its manifest's x 2 byte, -4) is
    written as -2 x the multiplier when that is whole food (meal_in_bytes), else as the normal -2 (the meal
    companion then takes 2 x N on average), and its applied record says so.  A multiplier above
    MEAL_MULTIPLIER_SAFE_MAXIMUM is written as that (-128, the most a `push imm8` holds).  Nothing when the row is
    not in the build.  In place; the PE checksum is recomputed when anything changed."""
    multiplier = validate_meal_multiplier(multiplier)
    owner = f"feature:{build_id}_hungrier_villagers"
    records = [record for record in applied if record.get("owner") == owner]
    if not records:
        return
    tenths = min(multiplier_tenths(multiplier), MEAL_MULTIPLIER_SAFE_MAXIMUM * 10)
    food = MEAL_STOCK * tenths // 10 if meal_in_bytes(multiplier) else MEAL_STOCK
    said = multiplier_text(multiplier_number(tenths))
    if not meal_in_bytes(multiplier):
        said += f" (the normal {MEAL_STOCK} here; {MEAL_SCALE_DLL} takes {MEAL_STOCK} x {said} on average)"
    for record in records:
        offset = int(record["offset"], 16)
        before, after = bytes.fromhex(record["before"]), bytes.fromhex(record["after"])
        if len(before) != 1 or bytes(data[offset:offset + 1]) != after:
            raise PatcherError(
                f"Hungrier Villagers: the meal at 0x{offset:X} is not the rendered one. Nothing was written."
            )
        new = struct.pack("<b", -food)
        data[offset:offset + 1] = new
        record["after"] = new.hex().upper()
        record["purpose"] = record["purpose"].replace(
            f" -> -{MEAL_STOCK * MEAL_MANIFEST_MULTIPLIER} at x {MEAL_MANIFEST_MULTIPLIER}",
            f" -> -{food} at x {said}")
    checksum_offset, _ = _pe_checksum_layout(data)
    struct.pack_into("<I", data, checksum_offset, 0)
    struct.pack_into("<I", data, checksum_offset, pe_checksum(data))


def sickness_multiplier_applied(applied: list[dict[str, str]]) -> int | float | None:
    """0.1-10x Sickness's multiplier a build's applied records give (its records' "x N"), or None when the row is
    not in the build."""
    for record in applied:
        if str(record.get("owner", "")).endswith("_sickness_multiplier"):
            tail = str(record.get("purpose", "")).rsplit(" at x ", 1)
            if len(tail) == 2 and parse_multiplier(tail[1]) is not None:
                return parse_multiplier(tail[1])
    return None


def validate_partner_carry(percent: int) -> int:
    """The "a man may carry the baby by chance" setting: a whole number 0 to 100."""
    if isinstance(percent, bool) or not isinstance(percent, int) or percent not in PARTNER_CARRY_RANGE:
        raise PatcherError(f"A man may carry the baby by chance: the chance must be a whole number from 0 to 100, "
                           f"not {percent!r}. Nothing was written.")
    return percent


def validate_event_replace(percent: int) -> int:
    """The island event replacement chance: a whole number 0 to 100 in steps of 5."""
    if isinstance(percent, bool) or not isinstance(percent, int) or percent not in EVENT_REPLACE_RANGE:
        raise PatcherError(f"Island event replacement chance: the chance must be a whole number from 0 to 100 in "
                           f"steps of 5, not {percent!r}. Nothing was written.")
    return percent


_event_replace_percent = EVENT_REPLACE_DEFAULT


def set_event_replace_percent(percent: int) -> int:
    """The replacement chance the next patch writes in the installed patches' list (validate_event_replace)."""
    global _event_replace_percent
    _event_replace_percent = validate_event_replace(percent)
    return _event_replace_percent


def event_replace_percent() -> int:
    """The replacement chance the next patch writes (set_event_replace_percent)."""
    return _event_replace_percent


def sickness_modulus(stock: int, multiplier) -> int:
    """A sickness roll's modulus at x `multiplier`: round(stock / N), halves up (x 0.5 of rand(1000) is rand(2000))."""
    tenths = multiplier_tenths(multiplier)
    return (2 * stock * 10 + tenths) // (2 * tenths)


def validate_sickness_multiplier(multiplier) -> int | float:
    """0.1-10x Sickness's multiplier as a number 0.1 to 10 (one decimal place), or a PatcherError."""
    return validate_multiplier("0.1-10x Sickness", multiplier, SICKNESS_MULTIPLIER_RANGE)


def apply_sickness_multiplier(
    data: bytearray,
    build_id: str,
    multiplier,
    applied: list[dict[str, str]],
    selected: set[str] | frozenset[str],
) -> None:
    """0.1-10x Sickness at x `multiplier`: when the build has the row, each of the sickness roll's four moduli (the
    stock routine's, or Sickness works like VV1-3's when the build has that row) becomes round(stock / N), guarded on
    its stock push, with an applied record each.  In place; the PE checksum is recomputed when anything changed."""
    multiplier = validate_sickness_multiplier(multiplier)
    feature_id = f"{build_id}_sickness_multiplier"
    if feature_id not in selected:
        return
    record = json.loads((ROOT / "data" / f"{feature_id}_feature.json").read_text(encoding="utf-8"))
    sites = record["sickness_multiplier"]["sites"]
    variant = f"{build_id}_sickness_like_vv3"
    rows = sites[variant] if variant in sites and any(
        r.get("owner") == f"feature:{variant}" for r in applied) else sites["stock"]
    for row in rows:
        offset, stock = int(row["offset"], 16), int(row["modulus"])
        before = struct.pack("<I", stock)
        if data[offset - 1] != 0x68 or bytes(data[offset:offset + 4]) != before:
            raise PatcherError(
                f"0.1-10x Sickness: the sickness roll at 0x{offset:X} is not the expected one. Nothing was written."
            )
        value = sickness_modulus(stock, multiplier)
        after = struct.pack("<I", value)
        data[offset:offset + 4] = after
        applied.append({
            "offset": f"0x{offset:X}",
            "before": before.hex().upper(),
            "after": after.hex().upper(),
            "purpose": f"a natural sickness roll's modulus (push 0x{offset - 1:X}): rand({stock}) -> rand({value}), "
                       f"at x {multiplier_text(multiplier)}",
            "owner": f"feature:{feature_id}",
        })
    checksum_offset, _ = _pe_checksum_layout(data)
    struct.pack_into("<I", data, checksum_offset, 0)
    struct.pack_into("<I", data, checksum_offset, pe_checksum(data))


def _finalize_published_bytes(
    data: bytearray,
    build: Build,
    fun_patches: list[FunPatch],
    applied: list[dict[str, str]],
    check_logs_automatically: bool = True,
    tech_cost_multiplier: int = TECH_COST_MULTIPLIER_DEFAULT,
    meal_multiplier: int = MEAL_MULTIPLIER_DEFAULT,
    sickness_multiplier: int = SICKNESS_MULTIPLIER_DEFAULT,
) -> None:
    """What every published build gets after rendering: the executable-name
    crash guard (VV1-VV3), the executable's companion lookups routed to the
    modules the game-start loader loads (see COMPANION_LOOKUP_OWNER), then
    the game-start loader itself. The loader goes last, so the guard finds
    its cave before the image grows. The loader carries the "Check logs
    automatically" setting (STARTUP_LOADER_CHECK_LOGS)."""
    apply_tech_cost_multiplier(data, build.id, tech_cost_multiplier, applied)
    apply_meal_multiplier(data, build.id, meal_multiplier, applied)
    apply_sickness_multiplier(data, build.id, sickness_multiplier, applied,
                              {patch.id for patch in fun_patches})
    if build.id not in NAME_CRASH_IMMUNITY_EXEMPT_BUILD_IDS:
        _require_name_crash_immunity(data, build.input_name, applied)
    _route_companion_loads(data, applied)
    _apply_startup_loader(
        data, build.id, fun_patches, applied,
        check_logs_automatically=check_logs_automatically,
    )


def installed_patches_text(
    build: Build, fun_patches: list[FunPatch], disabled_ids: tuple[str, ...] | list[str] = (),
    partner_carry_percent: int = PARTNER_CARRY_DEFAULT,
    replace_percent: int | None = None,
) -> str:
    """The installed patches' list (patcher_files.INSTALLED_PATCHES_FILENAME): the game build's id and every fun patch
    installed -- one id per line, sorted, "#" lines notes -- for Custom Island Events' patch conditions
    (native/vvfp_story_upgrades/story_graph.inc cg_installed_has: an event names a patch by its id without the
    "vv<N>_" prefix).  `replace_percent`: the island event replacement chance (None: set_event_replace_percent's)."""
    ids = sorted({build.id} | {patch.id for patch in fun_patches} - set(disabled_ids))
    replace = validate_event_replace(_event_replace_percent if replace_percent is None else replace_percent)
    engine = any(i.endswith(("_story_cheat_upgrades", "_more_island_events")) for i in ids)
    return ("# The patches the Virtual Villagers Fun Patcher installed in this game, one id per line.\n"
            "# Written at every patch; Custom Island Events' patch conditions read it.\n"
            + "".join(f"{patch_id}\n" for patch_id in ids)
            # the island events' settings (story_graph.inc cg_partner_carry_percent, story_collection.inc
            # sc_replace_percent), wherever Story / Cheat Upgrades (the engine that reads them) is installed: the Isola
            # Grand Event Collection and Player Events need them as much as More Island Events does (Codex on #814)
            + (f"# partner_carry_percent={partner_carry_percent}\n"
               f"# event_replace_percent={replace}\n" if engine else ""))


def _write_installed_patches(
    staging_folder: Path, build: Build, fun_patches: list[FunPatch], disabled_ids: tuple[str, ...] | list[str],
    partner_carry_percent: int = PARTNER_CARRY_DEFAULT,
) -> None:
    path = patcher_files.long_path(staging_folder / Path(*patcher_files.INSTALLED_PATCHES_RELATIVE_PATH.parts))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(installed_patches_text(build, fun_patches, disabled_ids,
                                            validate_partner_carry(partner_carry_percent)).encode("ascii"))


def apply_patch(
    source: Path,
    patch_mode: str = DEFAULT_PATCH_MODE,
    overwrite: bool = False,
    fun_patch_ids: tuple[str, ...] | list[str] = (),
    output_root: Path | None = None,
    copy_saves: bool = False,
    replace_modded_saves: bool = False,
    save_root: Path | None = None,
    playtest_disabled_feature_ids: tuple[str, ...] | list[str] = (),
    *,
    playtest_output_root: Path | None = None,
    check_logs_automatically: bool = True,
    tech_cost_multiplier: int = TECH_COST_MULTIPLIER_DEFAULT,
    meal_multiplier: int = MEAL_MULTIPLIER_DEFAULT,
    sickness_multiplier: int = SICKNESS_MULTIPLIER_DEFAULT,
    partner_carry_percent: int = PARTNER_CARRY_DEFAULT,
) -> tuple[Path, Path]:
    _reject_vv5_running_unsupported_mode(patch_mode, fun_patch_ids)
    _validate_playtest_feature_channels(
        fun_patch_ids, playtest_disabled_feature_ids
    )
    _validate_playtest_output_request(
        fun_patch_ids=fun_patch_ids,
        playtest_disabled_feature_ids=playtest_disabled_feature_ids,
        output_root=output_root,
        playtest_output_root=playtest_output_root,
        copy_saves=copy_saves,
        replace_modded_saves=replace_modded_saves,
        save_root=save_root,
    )
    _validate_single_playtest_patch_mode(
        patch_mode,
        playtest_disabled_feature_ids=playtest_disabled_feature_ids,
        output_root=output_root,
        playtest_output_root=playtest_output_root,
        copy_saves=copy_saves,
        replace_modded_saves=replace_modded_saves,
        save_root=save_root,
    )
    source = source.resolve()
    build = identify(source)
    fun_patches = _selected_fun_patches(build, fun_patch_ids)
    fun_patches.extend(
        _selected_playtest_disabled_fun_patches(
            build, playtest_disabled_feature_ids, patch_mode
        )
    )
    # The same carriers render_patched_bytes picks, so their companions ship.
    fun_patches = _attach_automatic_companions(build.id, fun_patches)
    if any(
        patch.id in EXPANDED_TIME_WARP_IDS.values()
        and patch.raw.get("playtest_only") is True
        for patch in fun_patches
    ):
        _validate_time_warp_playtest_source_tree(source.parent)
    selected_output_root = (
        playtest_output_root if playtest_output_root is not None else output_root
    )
    output_name = _output_name(build, patch_mode, fun_patches)
    output_folder = output_folder_for(
        source, build, patch_mode, fun_patches, selected_output_root
    )
    output = output_folder / output_name
    if output_folder.exists() and not overwrite:
        raise PatcherError(f"Modified game folder already exists: {output_folder}")
    _require_patcher_files_path_fits(output_folder, fun_patches, output_name, source.parent)
    destination_precondition = _capture_tree_snapshot(output_folder)
    patched, applied = render_patched_bytes(
        source,
        build,
        patch_mode,
        fun_patch_ids,
        playtest_disabled_feature_ids=playtest_disabled_feature_ids,
        playtest_output_root=playtest_output_root,
    )
    # Published builds are renamed off the stock exe name. For VV1/VV2/VV3 that
    # rename by itself crashes the game (basename-gated init), so those builds
    # are immunised here: post-render, in place, checksum-safe, with the
    # source-vs-output transparency diff recording the exact bytes it changed.
    #
    # VV4 and VV5 are exempt. Measured on the shipped builds, the wrapper is
    # what crashes THEM, and an unwrapped "- Modded" build starts and keeps
    # running -- see NAME_CRASH_IMMUNITY_EXEMPT_BUILD_IDS. Exempting them also
    # restores base-game save-folder behaviour, because the games gate the
    # save folder on the same basename the wrapper rewrites.
    #
    # Then the game-start loader, for every build that ships a companion DLL
    # (see STARTUP_LOADER_DLL): every companion is loaded and armed at the
    # C runtime's call of WinMain, before any village loads.
    _finalize_published_bytes(patched, build, fun_patches, applied,
                              check_logs_automatically=check_logs_automatically,
                              tech_cost_multiplier=tech_cost_multiplier,
                              meal_multiplier=meal_multiplier,
                              sickness_multiplier=sickness_multiplier)
    output_parent = output_folder.parent
    if os.path.lexists(output_folder) and not overwrite:
        raise PatcherError(f"Modified game folder already exists: {output_folder}")
    staging_folder = _publish_sibling(output_parent, "stage")
    if os.path.lexists(staging_folder):
        raise PatcherError(f"Staging destination already exists: {staging_folder}")
    _copy_game_folder_direct(source.parent, staging_folder, False, selected_output_root)
    staged_output = staging_folder / output_name
    companions: list[dict[str, str]] = []
    # The patch log, like every patcher file, is in the patcher's folder.
    log_relative = Path(*patcher_files.patch_log_relative_path(output_name).parts)
    log_path = staging_folder / log_relative
    backup_folder: Path | None = None
    published = False
    original_records: list[dict[str, Any]] = []
    recovery_dir: Path | None = None
    failed_publish: Path | None = None
    try:
        removed_companions = _remove_unselected_companions(
            staging_folder, build, fun_patches
        )
        warnings_before = len(PATCH_WARNINGS)
        companions = _copy_companion_files(staging_folder, fun_patches)
        _write_meal_scale_choice(staging_folder, fun_patches, meal_multiplier)
        _write_more_companions_choice(staging_folder, fun_patches)
        _write_installed_patches(staging_folder, build, fun_patches, playtest_disabled_feature_ids,
                                 partner_carry_percent)
        _write_window_icon(staging_folder, build, source)
        converted: list[dict[str, str]] = []
        for item in companions:
            relative, _ = _companion_relative_destination(Path(item["path"]), staging_folder)
            converted.append({**item, "path": str(output_folder / relative)})
        companions = converted
        with patcher_files.long_path(staged_output).open("wb") as handle:
            handle.write(patched)
            handle.flush()
            os.fsync(handle.fileno())
        if patcher_files.long_path(staged_output).stat().st_size != len(patched):
            raise PatcherError("Verification failed: patched file size mismatch")
        output_hash = sha256(staged_output)
        expected_hash = hashlib.sha256(patched).hexdigest().upper()
        if output_hash != expected_hash:
            raise PatcherError("Verification failed: output hash mismatch")
        log_data = _log_data(
            build, source, staged_output, patch_mode, output_hash, applied, fun_patches
        )
        log_data["companion_files"] = companions
        log_data["installed_patches_path"] = patcher_files.INSTALLED_PATCHES_RELATIVE_PATH.as_posix()
        log_data["removed_unselected_companions"] = removed_companions
        if PATCH_WARNINGS[warnings_before:]:
            log_data["warnings"] = PATCH_WARNINGS[warnings_before:]
        save_copy: dict[str, Any] | None = None
        if copy_saves:
            save_copy = copy_vanilla_saves(
                build,
                patch_mode,
                replace_existing=replace_modded_saves,
                save_root=save_root,
            )
        write_transparency_artifacts(
            base_log=log_data,
            source=source,
            output=staged_output,
            source_folder=source.parent,
            output_folder=staging_folder,
            fun_patches=fun_patches,
            companions=companions,
            applied=applied,
            save_copy=save_copy,
            root=ROOT,
            json_path=log_path,
        )
        # Publish the complete EXE+DLL tree only after every staged product is
        # verified.  A prior destination is moved to a sibling backup and is
        # restored byte-for-byte on any rename/postverify failure.
        if os.path.lexists(output_folder):
            if not overwrite:
                raise PatcherError(f"Modified game folder appeared before publish: {output_folder}")
            # Preserve user-created files in an overwrite transaction while
            # still replacing the certified EXE/DLL pair as one tree. Files the
            # patcher itself installed are NOT user files: a companion DLL left
            # behind by an earlier, larger selection keeps its feature running
            # (most companions switch on merely by being present), so only the
            # companions the new selection staged may survive.
            original_records = _capture_tree_records(output_folder)
            owned = _patcher_owned_companion_keys(build, output_folder)
            _carry_over_player_files(output_folder, staging_folder, owned)
            backup_folder = _publish_sibling(output_parent, "backup")
            if os.path.lexists(backup_folder):
                raise PatcherError(f"Backup destination already exists: {backup_folder}")
            os.rename(output_folder, backup_folder)
        if os.path.lexists(output_folder):
            raise PatcherError(f"Modified game folder appeared during publish: {output_folder}")
        os.rename(staging_folder, output_folder)
        published = True
        output = output_folder / output_name
        log_path = output_folder / log_relative
        # The log is rendered before publication while the tree still has its
        # staging name.  Normalize the emitted output identity after the
        # atomic rename so consumers never observe a transient staging path.
        long_log = patcher_files.long_path(log_path)
        if long_log.is_file():
            published_log = json.loads(long_log.read_text(encoding="utf-8"))
            published_log["output_path"] = str(output)
            long_log.write_text(
                json.dumps(published_log, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        if not output.is_file() or sha256(output) != expected_hash:
            raise PatcherError("Post-publish executable verification failed")
        _verify_final_companion_records(output_folder, companions)
        if backup_folder is not None:
            if not _tree_records_match(backup_folder, original_records):
                raise PatcherError("Install backup verification failed before cleanup")
            _cleanup_owned_tree(backup_folder)
            backup_folder = None
    except Exception:
        restore_ok = True
        if published and output_folder.exists():
            failed_publish = _publish_sibling(output_parent, "failed")
            try:
                os.rename(output_folder, failed_publish)
                if failed_publish.exists():
                    # Keep the failed publication available until the prior
                    # tree is proven restored; it becomes recovery evidence if
                    # restoration cannot be completed.
                    pass
            except OSError:
                restore_ok = False
        elif staging_folder.exists():
            try:
                _cleanup_owned_tree(staging_folder)
            except OSError:
                restore_ok = False
        if backup_folder is not None and backup_folder.exists() and not output_folder.exists():
            try:
                os.rename(backup_folder, output_folder)
                if not _tree_records_match(output_folder, original_records):
                    restore_ok = False
                else:
                    _cleanup_owned_tree(output_folder.parent / backup_folder.name)
                    backup_folder = None
            except OSError:
                restore_ok = False
        if not restore_ok or (backup_folder is not None and backup_folder.exists()):
            recovery_dir = _publish_sibling(output_parent, "recovery")
            if os.path.lexists(recovery_dir):
                raise PatcherError("Recovery destination collision; original evidence retained")
            recovery_dir.mkdir()
            retained_backup = recovery_dir / RECOVERY_RETAINED_FOLDERS[0]
            if backup_folder is not None and backup_folder.exists():
                os.rename(backup_folder, retained_backup)
                backup_folder = None
            if failed_publish is not None and failed_publish.exists():
                os.rename(failed_publish, recovery_dir / RECOVERY_RETAINED_FOLDERS[1])
                retained_failed_publish = recovery_dir / RECOVERY_RETAINED_FOLDERS[1]
            else:
                retained_failed_publish = None
            _write_recovery_report(
                recovery_dir,
                "install",
                original_records,
                retained_backup if retained_backup.exists() else None,
                destination_root=output_folder,
                destination_snapshot=_capture_tree_snapshot(output_folder),
                restored_snapshot=_capture_tree_snapshot(retained_backup) if retained_backup.exists() else None,
                destination_precondition=destination_precondition,
                staged_copy_root=None,
                failed_publication_root=retained_failed_publish,
            )
            raise PatcherError(f"Install recovery is unresolved; evidence retained at {recovery_dir}")
        if failed_publish is not None and failed_publish.exists():
            _cleanup_owned_tree(failed_publish)
        raise
    finally:
        if staging_folder.exists():
            _cleanup_owned_tree(staging_folder)
    _apply_remembered_translation(build, output_folder, fun_patches)
    _apply_custom_stuff(build, output_folder, fun_patches)
    refresh_shell_icons(output)
    return output, log_path


def _apply_custom_stuff(build: "Build", output_folder: Path, fun_patches: list) -> None:
    """A build that ships "VVFP Custom Names.dll" gets the player's Custom Stuff lists for its game, checked
    (src/vv_custom_stuff.py apply_library), in "Virtual Villagers Fun Patcher Files\\Custom Stuff".  A failure here
    never fails the finished build: the game then names villagers as before, and the Custom Stuff window's Save
    copies the lists again."""
    ships = any(str(item.get("destination", "")).casefold() == "vvfp custom names.dll"
                for feature in fun_patches for item in feature.raw.get("companion_files", []))
    if not ships:
        return
    try:
        import vv_custom_stuff
        vv_custom_stuff.apply_library(int(str(build.id).removeprefix("vv")), output_folder)
    except (OSError, ValueError):
        pass


def _apply_remembered_translation(build: "Build", output_folder: Path, fun_patches: list) -> None:
    """A build that ships "VVFP Translations.dll" gets the language the Translations window remembers for its
    game (src/vv_translations.py apply_remembered; Codex, #672: a language chosen before this copy existed was
    remembered but never used).  A failure here never fails the finished build: the game is then English and
    the Translations window applies the choice again when it is opened."""
    ships = any(str(item.get("destination", "")).casefold() == "vvfp translations.dll"
                for feature in fun_patches for item in feature.raw.get("companion_files", []))
    if not ships:
        return
    try:
        import vv_translations
        vv_translations.apply_remembered(build.id, output_folder)
    except (OSError, ValueError):
        pass


SHCNE_UPDATEITEM = 0x00002000
SHCNE_ASSOCCHANGED = 0x08000000
SHCNF_IDLIST = 0x0000
SHCNF_PATHW = 0x0005
SHCNF_FLUSHNOWAIT = 0x3000


def _write_window_icon(game_folder: Path, build: "Build", source: Path) -> None:
    """A New Home's window icon (src/vv_window_icon.py): the game ships The Lost Children's picture as its icon.bmp,
    so the patched game gets one made from the player's own A New Home EXE.  Every build and mode; the other four
    games ship their own and are left alone.  A failure keeps the stock file and is reported; it never fails a patch."""
    import vv_window_icon
    try:
        vv_window_icon.write_window_icon(patcher_files.long_path(game_folder), build.id, source)
    except (OSError, ValueError, struct.error) as exc:
        PATCH_WARNINGS.append(f"The game window's icon could not be made ({exc}); it keeps the game's own icon.bmp.")


def refresh_shell_icons(exe: Path) -> None:
    """Tell Windows the modified game's EXE changed, so a pinned taskbar or Start icon and Explorer show its icon
    again.  The publish swaps the whole folder in by a rename, so the shell is never told the EXE at that path is
    a new file and keeps a stale (blank) icon for it (the owner, 2026-10-27: the pinned Secret City - Modded showed
    no icon).  SHCNE_ASSOCCHANGED makes the shell drop its cached icons, as `ie4uinit -show` does.  Only a
    notification: nothing is written, and it never fails a patch."""
    if os.name != "nt":
        return
    try:
        import ctypes
    except ImportError:
        return
    try:
        notify = ctypes.WinDLL("shell32").SHChangeNotify
        notify.argtypes = [ctypes.c_long, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        notify.restype = None
        for path in (exe, exe.parent):
            notify(SHCNE_UPDATEITEM, SHCNF_PATHW | SHCNF_FLUSHNOWAIT, ctypes.c_wchar_p(str(path)), None)
        notify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST | SHCNF_FLUSHNOWAIT, None, None)
    except (OSError, AttributeError, ctypes.ArgumentError):
        return


def apply_all(
    sources: dict[str, Path],
    patch_mode: str = DEFAULT_PATCH_MODE,
    overwrite: bool = False,
    fun_patch_ids: tuple[str, ...] | list[str] = (),
    output_root: Path | None = None,
    copy_saves: bool = False,
    replace_modded_saves: bool = False,
    save_root: Path | None = None,
    *,
    check_logs_automatically: bool = True,
    tech_cost_multiplier: int = TECH_COST_MULTIPLIER_DEFAULT,
    meal_multiplier: int = MEAL_MULTIPLIER_DEFAULT,
    sickness_multiplier: int = SICKNESS_MULTIPLIER_DEFAULT,
    partner_carry_percent: int = PARTNER_CARRY_DEFAULT,
) -> list[tuple[Path, Path]]:
    _validate_public_patch_mode(patch_mode)
    _reject_vv5_running_unsupported_mode(patch_mode, fun_patch_ids)
    validated = validate_all_sources(sources)
    plans: list[
        tuple[Build, Path, bytearray, list[dict[str, str]], Path, Path]
    ] = []
    selected_by_game: dict[str, list[FunPatch]] = {}
    requested_by_game: dict[str, list[str]] = {}
    for patch_id in fun_patch_ids:
        patch = get_fun_patch(patch_id)
        requested_by_game.setdefault(patch.game_id, []).append(patch_id)
    for build in load_builds():
        requested = requested_by_game.get(build.id, [])
        if not requested:
            continue
        resolved_ids = resolve_fun_patch_ids(requested, game_id=build.id)
        by_id = {patch.id: patch for patch in load_fun_patches()}
        selected_by_game[build.id] = [by_id[item] for item in resolved_ids]
    for build, source in validated:
        fun_patches = selected_by_game.get(build.id, [])
        selected_ids = [patch.id for patch in fun_patches]
        patched, applied = render_patched_bytes(source, build, patch_mode, selected_ids)
        output_folder = output_folder_for(
            source, build, patch_mode, fun_patches, output_root
        )
        plans.append(
            (
                build,
                source,
                patched,
                applied,
                output_folder,
                output_folder / _output_name(build, patch_mode, fun_patches),
            )
        )
    existing = [folder for _, _, _, _, folder, _ in plans if folder.exists()]
    if existing and not overwrite:
        raise PatcherError(
            "Bulk modified game folder already exists; no files were written:\n"
            + "\n".join(str(path) for path in existing)
        )
    # The path-length limit differs per game (folder and executable names
    # differ), so check every planned output before publishing any: a later
    # game failing it must not leave an earlier one already written.
    for build, source, _patched, _applied, _output_folder, _output in plans:
        checked = _attach_automatic_companions(build.id, selected_by_game.get(build.id, []))
        _require_patcher_files_path_fits(
            output_folder_for(source, build, patch_mode, checked, output_root),
            checked,
            _output_name(build, patch_mode, checked),
            source.parent,
        )
    # All paths are preflighted above before any write.  Delegate each actual
    # publication to the same destination-local atomic transaction used by a
    # single patch; this prevents the bulk path from bypassing companion and
    # recovery verification.
    results: list[tuple[Path, Path]] = []
    for build, source, _patched, _applied, _output_folder, _output in plans:
        selected_ids = [patch.id for patch in selected_by_game.get(build.id, [])]
        results.append(
            apply_patch(
                source,
                patch_mode=patch_mode,
                overwrite=overwrite,
                fun_patch_ids=selected_ids,
                output_root=output_root,
                copy_saves=copy_saves,
                replace_modded_saves=replace_modded_saves,
                save_root=save_root,
                check_logs_automatically=check_logs_automatically,
                tech_cost_multiplier=tech_cost_multiplier,
                meal_multiplier=meal_multiplier,
                sickness_multiplier=sickness_multiplier,
                partner_carry_percent=partner_carry_percent,
            )
        )
    return results


def _add_check_logs_arg(parser: argparse.ArgumentParser) -> None:
    # On by default (the owner, 2026-10-05); --no-check-logs-automatically
    # turns it off, and --check-logs-automatically is still accepted.
    parser.add_argument(
        "--check-logs-automatically",
        action=argparse.BooleanOptionalAction,
        default=True,
        help=(
            "check each village's logs silently while it is played and, only "
            "when something is confirmed wrong, ask Repair / Not now when the "
            "game is closed (on by default; --no-check-logs-automatically "
            "turns it off)"
        ),
    )
    # 0.1-10x Tech Cost's multiplier (the patcher window's slider): only used when that row is selected.
    parser.add_argument(
        "--tech-cost-multiplier",
        type=multiplier_argument(TECH_COST_MULTIPLIER_RANGE),
        default=TECH_COST_MULTIPLIER_DEFAULT,
        help=(
            "0.1-10x Tech Cost: every technology price is this many times its normal price, a number "
            f"{TECH_COST_MULTIPLIER_RANGE[0]} to {TECH_COST_MULTIPLIER_RANGE[-1]} "
            f"(default {TECH_COST_MULTIPLIER_DEFAULT}); only with that row selected"
        ),
    )
    # Hungrier Villagers' multiplier (the patcher window's second slider): only used when that row is selected.
    parser.add_argument(
        "--meal-multiplier",
        type=multiplier_argument(MEAL_MULTIPLIER_RANGE),
        default=MEAL_MULTIPLIER_DEFAULT,
        help=(
            "Hungrier Villagers: every villager meal takes this many times its normal food, a number "
            f"{MEAL_MULTIPLIER_RANGE[0]} to {MEAL_MULTIPLIER_RANGE[-1]} "
            f"(default {MEAL_MULTIPLIER_DEFAULT}); only with that row selected"
        ),
    )
    # More Frequent Island Events' multiplier (the patcher window's slider): only used when that row is selected.
    parser.add_argument(
        "--island-frequency-multiplier",
        type=multiplier_argument(ISLAND_FREQUENCY_MULTIPLIER_RANGE),
        default=None,
        help=(
            "More Frequent Island Events: the game's own island events come this many times as often, a "
            f"number {ISLAND_FREQUENCY_MULTIPLIER_RANGE[0]} to {ISLAND_FREQUENCY_MULTIPLIER_RANGE[-1]} "
            f"(default {ISLAND_FREQUENCY_MULTIPLIER_DEFAULT}); only with that row selected"
        ),
    )
    # Louder Wind Flutes' multiplier (the patcher window's slider): only used when that row is selected.
    parser.add_argument(
        "--louder-flutes-multiplier",
        type=multiplier_argument(LOUDER_FLUTES_MULTIPLIER_RANGE),
        default=None,
        help=(
            "Louder Wind Flutes (The Tree of Life): the wind flutes are this many times louder (below 1: quieter), a number "
            f"{LOUDER_FLUTES_MULTIPLIER_RANGE[0]} to {LOUDER_FLUTES_MULTIPLIER_RANGE[-1]} "
            f"(default {LOUDER_FLUTES_MULTIPLIER_DEFAULT}); only with that row selected"
        ),
    )
    # 0.1-10x Sickness's multiplier (the patcher window's third slider): only used when that row is selected.
    parser.add_argument(
        "--sickness-multiplier",
        type=multiplier_argument(SICKNESS_MULTIPLIER_RANGE),
        default=SICKNESS_MULTIPLIER_DEFAULT,
        help=(
            "0.1-10x Sickness: villagers fall sick this many times as often, a number "
            f"{SICKNESS_MULTIPLIER_RANGE[0]} to {SICKNESS_MULTIPLIER_RANGE[-1]} "
            f"(default {SICKNESS_MULTIPLIER_DEFAULT}); only with that row selected"
        ),
    )
    # "A man may carry the baby by chance" (the patcher window's slider on the Island Events section): 0 to 100.
    parser.add_argument(
        "--partner-carry-percent",
        type=int,
        choices=list(PARTNER_CARRY_RANGE),
        default=PARTNER_CARRY_DEFAULT,
        help=("A man may carry the baby by chance: in a couple's pregnancy of a new island event, how often the "
              f"partner carries instead, 0 to 100 percent (default {PARTNER_CARRY_DEFAULT})"),
    )
    # The island event replacement chance (the More Island Events and Creator row's Settings slider): 0 to 100 by 5.
    parser.add_argument(
        "--event-replace-percent",
        type=int,
        choices=list(EVENT_REPLACE_RANGE),
        default=EVENT_REPLACE_DEFAULT,
        help=("Island event replacement chance: how often each natural island event is one of the patcher's new "
              f"events instead, 0 to 100 percent in steps of 5 (default {EVENT_REPLACE_DEFAULT}; Owner's Defaults "
              f"{EVENT_REPLACE_OWNERS_DEFAULT})"),
    )
    # Adjustable Max Divine Energy (New Believers; the Difficulty Sliders page): only used when that row is selected.
    parser.add_argument(
        "--max-divine-energy",
        type=int,
        choices=list(MAX_DIVINE_ENERGY_RANGE),
        metavar=f"{MAX_DIVINE_ENERGY_RANGE[0]}-{MAX_DIVINE_ENERGY_RANGE[-1]}",
        default=None,
        help=(f"{MAX_DIVINE_ENERGY_NAME} (New Believers): the Divine Energy cap the normal game's final 1,000 becomes, "
              f"{MAX_DIVINE_ENERGY_RANGE[0]} to {MAX_DIVINE_ENERGY_RANGE[-1]}, every step of the cap growing in "
              f"proportion (default {MAX_DIVINE_ENERGY_DEFAULT}, the normal game; Owner's Defaults "
              f"{MAX_DIVINE_ENERGY_OWNERS_DEFAULT}); only with that row selected"),
    )
    # The 0.1x-10x sliders (the patcher window's sliders): each only used when its row is selected.
    for slider in RUNTIME_SLIDERS:
        parser.add_argument(
            f"--{slider.key.replace('_', '-')}-multiplier",
            type=multiplier_argument(RUNTIME_SLIDER_RANGE),
            default=None,
            help=(f"{slider.name}: {slider.meaning}, a number {RUNTIME_SLIDER_RANGE[0]} to "
                  f"{RUNTIME_SLIDER_RANGE[-1]} (default {RUNTIME_SLIDER_DEFAULT}); only with that row selected"),
        )


def _add_patch_mode_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--patch-mode",
        choices=[mode.id for mode in load_patch_modes()],
        default=DEFAULT_PATCH_MODE,
    )


def _add_fun_patch_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--fun-patch",
        action="append",
        # a folded row's old id is still accepted, as the row that folds it (FOLDED_FUN_PATCH_IDS)
        choices=[patch.id for patch in load_public_fun_patches()] + sorted(FOLDED_FUN_PATCH_IDS),
        default=[],
        help="optional game-specific patch; may be supplied more than once",
    )
    # Heathen Tribe Expansion and Evolution's Settings window (New Believers): only with that row selected.
    parser.add_argument(
        "--heathen-tribe-births-multiplier",
        type=multiplier_argument(HEATHEN_BIRTHS_RANGE),
        default=None,
        help=(f"{HEATHEN_BIRTHS_NAME}: the Heathen tribe's babies come this many times as often, a number "
              f"{HEATHEN_BIRTHS_RANGE[0]} to {HEATHEN_BIRTHS_RANGE[-1]} (default {HEATHEN_BIRTHS_DEFAULT})"),
    )
    parser.add_argument(
        "--heathen-arrivals-multiplier",
        type=multiplier_argument(HEATHEN_ARRIVALS_RANGE),
        default=None,
        help=(f"{HEATHEN_ARRIVALS_NAME}: new Heathens arrive at the camp this many times as often as a group of "
              f"3 to 5 every 6 to 8 hours of village time (with a tribe size), a number {HEATHEN_ARRIVALS_RANGE[0]} "
              f"(none) to "
              f"{HEATHEN_ARRIVALS_RANGE[-1]} (default {HEATHEN_ARRIVALS_DEFAULT})"),
    )
    parser.add_argument(
        "--heathen-show-percent",
        type=int,
        choices=list(HEATHEN_SHOW_PERCENT_RANGE),
        default=None,
        metavar="1-100",
        help=("Heathen Tribe Expansion and Evolution: the percent of an idle adult Heathen's choices that are a "
              f"show action (default {HEATHEN_SHOW_PERCENT_DEFAULT})"),
    )
    parser.add_argument(
        "--heathen-busyness",
        choices=list(HEATHEN_BUSYNESS_CHOICES),
        default=None,
        help=("Heathen Tribe Expansion and Evolution: the share of each Heathen's time spent out of the camp: "
              f"quiet 15%%, normal 25%%, lively 35%% (default {HEATHEN_BUSYNESS_DEFAULT})"),
    )
    parser.add_argument(
        "--heathen-keep-blue",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Heathen Tribe Expansion and Evolution: every new Heathen (arrivals, babies) wears the blue mask",
    )
    parser.add_argument(
        "--heathen-stop-after-last",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=("Heathen Tribe Expansion and Evolution: stop new Heathens arriving after The Last Heathen; Heathens "
              "already in the camp can still have babies (default on; --no-heathen-stop-after-last lets them arrive)"),
    )
    parser.add_argument(
        "--sharp-picture-fit",
        choices=SHARP_PICTURE_FITS,
        default=None,
        help=("Sharp Full Screen Picture (AI 4K Filter): the picture's shape kept with black bars at the sides (bars, the "
              "default) or the whole screen filled (stretch); stretch with --sharp-picture-style pixel-sharp stretches "
              "the plain game picture to the screen without the AI 4K Filter"),
    )
    parser.add_argument(
        "--sharp-picture-style",
        choices=SHARP_PICTURE_STYLES,
        default=None,
        help=("Sharp Full Screen Picture (AI 4K Filter): how the picture looks, for every game patched: ai-4k (the AI "
              "4K Filter, the default) or pixel-sharp (each game pixel a crisp square block)"),
    )
    parser.add_argument(
        "--sharp-picture-strength",
        type=int,
        choices=SHARP_PICTURE_STRENGTHS,
        metavar="0-100",
        default=None,
        help=("Sharp Full Screen Picture (AI 4K Filter): the AI 4K Filter's Strength for every game patched, 0 to 100 in "
              "steps of 5 (default 50): lower keeps the original pixel art; higher is smoother (more AI look)"),
    )
    parser.add_argument(
        "--skin-tone-preferred",
        type=int,
        choices=list(range(0, 11)) + [15],
        default=None,
        metavar="0-10|15",
        help=("Skin Tones: the preferred skin tone, 0 for no preference (every randomly made villager any tone), a "
              "tone 1 (Porcelain) to 10 (Ebony), or 15 (Default/Base Game), that 4 in 5 randomly made villagers get "
              f"(default {SKIN_TONE_PREFERRED_DEFAULT})"),
    )
    parser.add_argument(
        "--skin-tone-random",
        type=int,
        choices=range(0, 101),
        default=None,
        metavar="0-100",
        help=("Skin Tones: Random Inheritance's chance of a random skin tone for a newborn, in percent (0, the default: "
              "off, every baby by the head rule)"),
    )
    parser.add_argument(
        "--skin-tone-twins",
        type=int,
        nargs=3,
        default=None,
        metavar=("SAME", "INHERIT", "RANDOM"),
        help=("Skin Tones: the Twins and triplets sliders, each 0 to 100 in steps of 5: how likely a multiple birth's "
              "extra babies get the first baby's tone, each inherit from the parents, or each get a random tone "
              f"(default {' '.join(str(w) for w in SKIN_TONE_TWINS_DEFAULT)})"),
    )
    parser.add_argument(
        "--heathen-tribe-max",
        type=int,
        default=None,
        metavar="0|10-246",
        help=("Heathen Tribe Expansion and Evolution: the Heathen tribe size, the most living Heathens births and "
              "arrivals grow the camp to (0 = Off, the default: no Heathen conceptions at all)"),
    )
    parser.add_argument(
        "--heathen-room-kept",
        type=int,
        default=None,
        metavar="10-100",
        help=("Heathen Tribe Expansion and Evolution: villager records always kept free for believers "
              f"(default {HEATHEN_ROOM_DEFAULT})"),
    )
    parser.add_argument(
        "--heathen-change",
        type=multiplier_argument(HEATHEN_CHANGE_RANGE),
        default=None,
        help=(f"{HEATHEN_CHANGE_NAME}: with a tribe size, how often the camp grows, 0.1 to 10 "
              f"(default {HEATHEN_CHANGE_DEFAULT})"),
    )
    parser.add_argument(
        "--village-solidarity-strength",
        default=None,
        help="Village Solidarity's strength, 0.1 to 10 in steps of 0.1 (default: 1, the normal strength)",
    )
    parser.add_argument(
        "--unicode-font",
        default=None,
        help="the typeface Use Unicode Font (overrides in-game fonts) draws with (default: Segoe UI)",
    )
    parser.add_argument(
        "--unicode-font-file",
        default=None,
        help="a .ttf, .otf or .ttc font file Use Unicode Font draws with (copied beside the companion and loaded "
             "for the game only; its own family name is used, so --unicode-font is not needed with it)",
    )


def _add_playtest_feature_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--playtest-disabled-feature",
        action="append",
        choices=[
            VV2_PLAYTEST_DISABLED_FEATURE_ID,
        ],
        default=[],
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--playtest-output-root",
        type=Path,
        default=None,
        help=argparse.SUPPRESS,
    )


def _add_output_root_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--output-root",
        type=Path,
        default=None,
        help=(
            "parent folder for short '(Game name) - Modded' outputs; "
            "defaults to the original game's parent folder"
        ),
    )


def _add_all_source_args(parser: argparse.ArgumentParser) -> None:
    for build in load_builds():
        parser.add_argument(
            f"--{build.id}",
            required=True,
            type=Path,
            help=f"folder containing {build.input_name}, or the EXE itself",
        )


def _all_sources_from_args(args: argparse.Namespace) -> dict[str, Path]:
    return {build.id: getattr(args, build.id) for build in load_builds()}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="Virtual Villagers Fun Patcher", allow_abbrev=False
    )
    sub = parser.add_subparsers(dest="command", required=True)

    identify_cmd = sub.add_parser(
        "identify", help="identify an exact supported stock EXE", allow_abbrev=False
    )
    identify_cmd.add_argument("exe", type=Path)

    dry_cmd = sub.add_parser(
        "dry-run", help="verify and preview without writing output", allow_abbrev=False
    )
    dry_cmd.add_argument("exe", type=Path)
    _add_patch_mode_arg(dry_cmd)
    _add_check_logs_arg(dry_cmd)
    _add_fun_patch_args(dry_cmd)
    _add_playtest_feature_arg(dry_cmd)
    _add_output_root_arg(dry_cmd)

    apply_cmd = sub.add_parser(
        "apply", help="create one modified copy", allow_abbrev=False
    )
    apply_cmd.add_argument("exe", type=Path)
    apply_cmd.add_argument("--overwrite", action="store_true")
    _add_patch_mode_arg(apply_cmd)
    _add_check_logs_arg(apply_cmd)
    _add_fun_patch_args(apply_cmd)
    _add_playtest_feature_arg(apply_cmd)
    _add_output_root_arg(apply_cmd)

    dry_all_cmd = sub.add_parser(
        "dry-run-all",
        help="verify all five games without writing output",
        allow_abbrev=False,
    )
    _add_all_source_args(dry_all_cmd)
    _add_patch_mode_arg(dry_all_cmd)
    _add_check_logs_arg(dry_all_cmd)
    _add_fun_patch_args(dry_all_cmd)
    _add_output_root_arg(dry_all_cmd)

    apply_all_cmd = sub.add_parser(
        "apply-all", help="create all five modified copies together", allow_abbrev=False
    )
    apply_all_cmd.add_argument("--overwrite", action="store_true")
    _add_all_source_args(apply_all_cmd)
    _add_patch_mode_arg(apply_all_cmd)
    _add_check_logs_arg(apply_all_cmd)
    _add_fun_patch_args(apply_all_cmd)
    _add_output_root_arg(apply_all_cmd)
    return parser


def _preparse_publication_mode(argv: list[str] | None = None) -> None:
    """Reject public mode errors before the catalog-backed argparse parser."""
    tokens = list(sys.argv[1:] if argv is None else argv)
    if not tokens or tokens[0] not in {
        "dry-run", "apply", "dry-run-all", "apply-all"
    }:
        return
    patch_mode = DEFAULT_PATCH_MODE
    for index, token in enumerate(tokens[1:], start=1):
        if token == "--patch-mode" and index + 1 < len(tokens):
            patch_mode = tokens[index + 1]
        elif token.startswith("--patch-mode="):
            patch_mode = token.split("=", 1)[1]
    if patch_mode in EXPANDED_PATCH_MODES and tokens[0] in {"dry-run", "apply"}:
        feature_ids: list[str] = []
        playtest_roots: list[str] = []
        for index, token in enumerate(tokens[1:], start=1):
            if token == "--playtest-disabled-feature" and index + 1 < len(tokens):
                feature_ids.append(tokens[index + 1])
            elif token.startswith("--playtest-disabled-feature="):
                feature_ids.append(token.split("=", 1)[1])
            elif token == "--playtest-output-root" and index + 1 < len(tokens):
                playtest_roots.append(tokens[index + 1])
            elif token.startswith("--playtest-output-root="):
                playtest_roots.append(token.split("=", 1)[1])
        forbidden = {
            "--output-root",
            "--copy-vanilla-saves",
            "--replace-modded-saves",
            "--save-root",
        }
        has_forbidden = any(
            token in forbidden
            or any(token.startswith(option + "=") for option in forbidden)
            for token in tokens[1:]
        )
        if (
            len(feature_ids) == 1
            and feature_ids[0] in frozenset(EXPANDED_TIME_WARP_IDS.values())
            and len(playtest_roots) == 1
            and Path(playtest_roots[0]).expanduser().is_absolute()
            and not has_forbidden
        ):
            return
    _validate_public_patch_mode(patch_mode)


def main() -> int:
    try:
        _preparse_publication_mode()
        args = _parser().parse_args()
        if getattr(args, "unicode_font", None) is not None:
            set_unicode_font_face(args.unicode_font)
        if getattr(args, "unicode_font_file", None) is not None:
            set_unicode_font_file(args.unicode_font_file)
        if getattr(args, "louder_flutes_multiplier", None) is not None:
            set_louder_flutes_multiplier(args.louder_flutes_multiplier)
        if getattr(args, "island_frequency_multiplier", None) is not None:
            set_island_frequency_multiplier(args.island_frequency_multiplier)
        if getattr(args, "event_replace_percent", None) is not None:
            set_event_replace_percent(args.event_replace_percent)
        for slider in RUNTIME_SLIDERS:
            if getattr(args, f"{slider.key}_multiplier", None) is not None:
                set_runtime_slider_multiplier(slider.key, getattr(args, f"{slider.key}_multiplier"))
        if getattr(args, "village_solidarity_strength", None) is not None:
            set_village_solidarity_strength(args.village_solidarity_strength)
        if getattr(args, "max_divine_energy", None) is not None:
            set_max_divine_energy(args.max_divine_energy)
        set_heathen_evolution(births=getattr(args, "heathen_tribe_births_multiplier", None),
                              arrivals=getattr(args, "heathen_arrivals_multiplier", None),
                              show_percent=getattr(args, "heathen_show_percent", None),
                              keep_blue=getattr(args, "heathen_keep_blue", None),
                              stop_after_last=getattr(args, "heathen_stop_after_last", None),
                              tribe_max=getattr(args, "heathen_tribe_max", None),
                              room_kept=getattr(args, "heathen_room_kept", None),
                              change=getattr(args, "heathen_change", None),
                              busyness=getattr(args, "heathen_busyness", None))
        if getattr(args, "sharp_picture_fit", None) is not None:
            set_sharp_picture_fit(args.sharp_picture_fit)
        if getattr(args, "sharp_picture_style", None) is not None:
            set_sharp_picture_style(args.sharp_picture_style)
        if getattr(args, "sharp_picture_strength", None) is not None:
            set_sharp_picture_strength(args.sharp_picture_strength)
        if getattr(args, "skin_tone_preferred", None) is not None:
            set_skin_tone_preferred(args.skin_tone_preferred)
        if getattr(args, "skin_tone_random", None) is not None:
            set_skin_tone_random_percent(args.skin_tone_random)
        if getattr(args, "skin_tone_twins", None) is not None:
            set_skin_tone_twins(tuple(args.skin_tone_twins))
        if hasattr(args, "fun_patch"):
            args.fun_patch = migrated_fun_patch_ids(args.fun_patch)
        if args.command == "identify":
            print(json.dumps(identify(args.exe).raw, indent=2))
        elif args.command == "dry-run":
            print(
                json.dumps(
                    dry_run(
                        args.exe,
                        args.patch_mode,
                        args.fun_patch,
                        output_root=args.output_root,
                        playtest_disabled_feature_ids=args.playtest_disabled_feature,
                        playtest_output_root=args.playtest_output_root,
                        check_logs_automatically=args.check_logs_automatically,
                        tech_cost_multiplier=args.tech_cost_multiplier,
                        meal_multiplier=args.meal_multiplier,
                        sickness_multiplier=args.sickness_multiplier,
                    ),
                    indent=2,
                )
            )
        elif args.command == "apply":
            clear_patch_warnings()
            output, log = apply_patch(
                args.exe,
                args.patch_mode,
                args.overwrite,
                args.fun_patch,
                output_root=args.output_root,
                playtest_disabled_feature_ids=args.playtest_disabled_feature,
                playtest_output_root=args.playtest_output_root,
                check_logs_automatically=args.check_logs_automatically,
                tech_cost_multiplier=args.tech_cost_multiplier,
                meal_multiplier=args.meal_multiplier,
                sickness_multiplier=args.sickness_multiplier,
                partner_carry_percent=args.partner_carry_percent,
            )
            print(f"Created: {output}")
            print(f"Log: {log}")
            for warning in patch_warnings():
                print(f"Warning: {warning}")
        elif args.command == "dry-run-all":
            print(
                json.dumps(
                    dry_run_all(
                        _all_sources_from_args(args),
                        args.patch_mode,
                        args.fun_patch,
                        output_root=args.output_root,
                        check_logs_automatically=args.check_logs_automatically,
                        tech_cost_multiplier=args.tech_cost_multiplier,
                        meal_multiplier=args.meal_multiplier,
                        sickness_multiplier=args.sickness_multiplier,
                    ),
                    indent=2,
                )
            )
        else:
            _validate_public_patch_mode(args.patch_mode)
            clear_patch_warnings()
            results = apply_all(
                _all_sources_from_args(args),
                args.patch_mode,
                args.overwrite,
                args.fun_patch,
                output_root=args.output_root,
                check_logs_automatically=args.check_logs_automatically,
                tech_cost_multiplier=args.tech_cost_multiplier,
                meal_multiplier=args.meal_multiplier,
                sickness_multiplier=args.sickness_multiplier,
                partner_carry_percent=args.partner_carry_percent,
            )
            for output, log in results:
                print(f"Created: {output}")
                print(f"Log: {log}")
            for warning in patch_warnings():
                print(f"Warning: {warning}")
        return 0
    except PatcherError as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
