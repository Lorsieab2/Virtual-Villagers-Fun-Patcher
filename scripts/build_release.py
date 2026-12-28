from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
sys.path.insert(0, str(ROOT / "src"))
from transparency import PATCHER_VERSION as VERSION  # noqa: E402

NAME = f"Virtual-Villagers-Fun-Patcher-{VERSION}.zip"
FILES = [
    "README.md",
    "How to Use.txt",
    "Launch Virtual Villagers Fun Patcher.bat",
    "assets/Island.png",
    "assets/genealogy/backgrounds/sunset-over-the-sea.png",
    "assets/genealogy/backgrounds/palms-at-sunset.png",
    "assets/genealogy/backgrounds/island-in-the-sea.png",
    "assets/genealogy/backgrounds/city-in-the-mist.png",
    "assets/genealogy/backgrounds/blue-island.png",
    "assets/genealogy/backgrounds/mountains-and-sea.png",
    "assets/genealogy/backgrounds/tree-on-the-rocks.png",
    "assets/genealogy/backgrounds/parchment-in-bamboo.png",
    "assets/genealogy/backgrounds/mausoleum.png",
    "assets/genealogy/backgrounds/green-tree.png",
    "assets/genealogy/backgrounds/starry-night.png",
    "assets/genealogy/backgrounds/tree-in-vines.png",
    "assets/genealogy/backgrounds/blue-board-on-wood.png",
    "assets/genealogy/backgrounds/wood-and-magnifier.png",
    "assets/genealogy/backgrounds/sand-in-black-frame.png",
    "assets/genealogy/backgrounds/canvas-in-wood-frame.png",
    "assets/genealogy/backgrounds/virtual-families-logo.png",
    "assets/genealogy/backgrounds/virtual-families-2-logo.png",
    "assets/genealogy/backgrounds/fish-tycoon-logo.png",
    "assets/genealogy/backgrounds/plant-tycoon-logo.png",
    "assets/genealogy/backgrounds/deck-and-hose.png",
    "assets/genealogy/backgrounds/autumn-paving.png",
    "assets/genealogy/backgrounds/grass-and-acorns.png",
    "assets/genealogy/backgrounds/blue-rose.png",
    "assets/genealogy/backgrounds/garden-gate.png",
    "assets/genealogy/backgrounds/stone-patio.png",
    "assets/genealogy/backgrounds/seeds-and-trowel.png",
    "assets/genealogy/backgrounds/island-map.png",
    "assets/genealogy/backgrounds/aquarium-rock-arch.png",
    "assets/genealogy/backgrounds/aquarium-driftwood.png",
    "assets/genealogy/backgrounds/aquarium-coral.png",
    "assets/origins/VVFP VV1 Origins Icons.dll",
    "assets/origins/VVFP VV2 Origins Icons.dll",
    "assets/origins/VVFP VV4 Origins Icons.dll",
    "assets/origins/mask_atlas.png",
    "assets/statistics/VVFP Statistics Export.dll",
    "assets/parentage/VVFP Parentage Export.dll",
    "assets/population/VVFP Population Export.dll",
    # The tribe-delete companion. The reset stub in each game resolves it by
    # name at runtime, so it has to be in the package or the sweep never runs.
    "assets/save_reset/VVFP Save Reset.dll",
    "assets/number_keys/VVFP VV1 Number Keys.dll",
    "assets/parentage/VVFP VV1 Parentage.dll",
    "assets/sort_by/VVFP VV1 Sort By.dll",
    "assets/sort_by/vvfp_sort_band.png",
    "assets/sort_by/vvfp_sort_radio.png",
    # Improved Pathfinding: one companion for A New Home and The Lost Children,
    # loaded by each game's Origins companion; no executable bytes.
    "assets/pathfinding/VVFP Improved Pathfinding.dll",
    "assets/watering/VVFP VV1 Watering Builds.dll",
    # Dropping an Adult on a Child Tells a Story: one companion for A New Home
    # and The Lost Children, started by VVFP Startup.dll; no executable bytes.
    "assets/storytelling/VVFP Storytelling.dll",
    "assets/fix_huts/VVFP Fix Huts.dll",
    "assets/lesson_cap/VVFP Lesson Cap.dll",
    "assets/chief_hospital/VVFP VV3 Chief Hospital.dll",
    "assets/difficulty/VVFP Difficulty.dll",
    "assets/genetics/VVFP VV1 Genetics.dll",
    # Grey Hair at 55 (A New Home): the companion and its two new head sheets (the owner's art).
    "assets/vv1_grey_hair/VVFP VV1 Grey Hair.dll",
    "assets/vv1_grey_hair/vvfp_grey_male_heads.png",
    "assets/vv1_grey_hair/vvfp_grey_female_heads.png",
    # Change Appearance's head look -- Auto, Young or Old (all five games): shipped by each game's Origins
    # row, started by VVFP Startup.dll.
    "assets/head_look/VVFP Head Look.dll",
    # The original looks behind Change Appearance's Reset to original (all five games): shipped by each game's
    # Original Looks row, started by VVFP Startup.dll.
    "assets/original_look/VVFP Original Look.dll",
    # Render Unicode with In-Game Fonts (all five games): every Windows-1252 character drawn, measured and typed;
    # shipped by each game's row, started by VVFP Startup.dll.
    "assets/unicode_text/VVFP Unicode Text.dll",
    # Translations (all five games): the chosen language's text, shipped by each game's Translations row.
    "assets/translations/VVFP Translations.dll",
    # Use Unicode Font (overrides in-game fonts) (all five games): the same code, every letter from a Windows
    # typeface; shipped by each game's row, started by VVFP Startup.dll.
    "assets/unicode_font/VVFP Unicode Font.dll",
    # Copy and Paste in Text Boxes (all five games): copy, cut and paste in the game's text boxes; shipped by
    # each game's row, started by VVFP Startup.dll.
    "assets/copy_paste/VVFP Copy and Paste.dll",
    # Skip All on the Intro Story (A New Home, The Lost Children): the story pages' Skip All button; shipped by
    # each game's Skip All row.
    "assets/skip_intro/VVFP Skip Intro.dll",
    "assets/both_factions/VVFP VV3 Both Factions.dll",
    "assets/fruit_trees/VVFP VV3 Trees Refill Together.dll",
    "assets/fruit_trees/VVFP VV3 Trees Take Turns.dll",
    # Fix Vanilla Bugs (The Secret City, The Tree of Life): unpausing at another speed.  It also
    # starts A New Home's (the Golden Child and island events), which it ships beside.
    "assets/speed_timers/VVFP Speed Change Timers.dll",
    "assets/golden_child_safe/VVFP VV1 Golden Child Safe.dll",
    # Fix Vanilla Bugs (The Lost Children, The Tree of Life, New Believers): head and body rolls reach row 29.
    "assets/appearance_rolls/VVFP Appearance Rolls.dll",
    # Fix Vanilla Bugs (The Lost Children): a walk looping on the shoreline band's waypoint goes another way.
    "assets/stuck_walks/VVFP Stuck Walks.dll",
    # Fix Vanilla Bugs (A New Home ...): a villager whose walk gives up while holding something finds another way.
    "assets/keep_carried/VVFP Keep Carried.dll",
    # Fix Vanilla Bugs (The Lost Children ... New Believers): a word wider than its box no longer hangs the layout.
    "assets/long_words/VVFP Long Words.dll",
    # Fix Vanilla Bugs (all five games): the games' own text fixes (approved typos, the Food Mastery line).
    "assets/text_fixes/VVFP Text Fixes.dll",
    # Fix Vanilla Bugs (The Tree of Life): after The Frog Rescue the frogs leap all along the river's blue water.
    "assets/vv4_frogs/VVFP VV4 Frogs.dll",
    "assets/herb_study/VVFP Herb Study.dll",
    # Fix Vanilla Bugs (The Tree of Life): the owner's redrawn broken-pier holes, drawn in place of sprites 104-113.
    "assets/vv4_pier_holes/VVFP VV4 Pier Holes.dll",
    "assets/vv4_pier_holes/vvfp_northPierHoleEast.png",
    "assets/vv4_pier_holes/vvfp_northPierHoleMidNorth.png",
    "assets/vv4_pier_holes/vvfp_northPierHoleMidSouth.png",
    "assets/vv4_pier_holes/vvfp_northPierHoleSouthEast.png",
    "assets/vv4_pier_holes/vvfp_northPierHoleWest.png",
    "assets/vv4_pier_holes/vvfp_southPierHoleEast.png",
    "assets/vv4_pier_holes/vvfp_southPierHoleNorthEast.png",
    "assets/vv4_pier_holes/vvfp_southPierHoleNorthWest.png",
    "assets/vv4_pier_holes/vvfp_southPierHoleSouthEast.png",
    "assets/vv4_pier_holes/vvfp_southPierHoleSouthWest.png",
    # Push Clouds Away on the Overview Map (The Secret City): the overview map's clouds move away from the mouse.
    "assets/push_clouds/VVFP Push Clouds.dll",
    # Popup When Believers Become Heathens (New Believers): counts the believers the Faith drift turns Heathen.
    "assets/faith_notice/VVFP Faith Notice.dll",
    # Faith Loss is Doubled/Gains Halved (New Believers): the once-a-crisis rule for starving and sick believers.
    "assets/faith_loss/VVFP Faith Loss.dll",
    # Yellow Fruit Trees are No Longer Unlimited (The Tree of Life): the Cooking Pit's fruit tree has a limited supply.
    "assets/fruit_supply/VVFP VV4 Fruit Supply.dll",
    "assets/fruit_supply/vvfp_fruit_tree_0.png",
    "assets/fruit_supply/vvfp_fruit_tree_1.png",
    "assets/fruit_supply/vvfp_fruit_tree_2.png",
    "assets/fruit_supply/vvfp_fruit_tree_3.png",
    "assets/fruit_supply/vvfp_fruit_tree_4.png",
    "assets/fruit_supply/vvfp_fruit_tree_5.png",
    # Yellow Breadfruit Refills Partially Every Time (The Tree of Life): its flag file for the fruit companion.
    "assets/fruit_supply/VVFP VV4 Fruit Partial Refill.txt",
    # Heathens Keep Their Masks When Converted (New Believers): a converting Heathen's mask becomes their Change
    # Appearance mask.
    "assets/heathens_keep_masks/VVFP Heathens Keep Masks.dll",
    # Fog of Doom Lets Red and Orange Heathens Listen (New Believers): the companion, and No Restrictions on Fog of Doom
    # Conversions' flag file.
    "assets/fog_listening/VVFP Fog Listening.dll",
    # Skin Tones (The Secret City, The Tree of Life, New Believers so far): the companion, and the owner's marking
    # of the skin (white marks only, pinned by its manifest; tests/test_skin_tone_owner_edits.py).
    "assets/skin_tones/VVFP Skin Tones.dll",
    "assets/skin_tones/owner_edits/manifest.json",
    "assets/fog_listening/VVFP Fog Listening No Restrictions.txt",
    # Practicing Devotion Builds Faith and Divine Energy (New Believers): the companion.
    "assets/devotion_faith/VVFP Devotion Faith.dll",
    # Villagers Dropped on an Unfinished Statue May Honor (New Believers): the companion.
    "assets/statue_honoring/VVFP Statue Honoring.dll",
    # Recharge God Powers (New Believers): the companion.
    "assets/recharge_god_powers/VVFP Recharge God Powers.dll",
    # Polish the Tribute Statue (New Believers): the companion.
    "assets/statue_polishing/VVFP Statue Polishing.dll",
    # Esteemed Elders in Every Game (A New Home, The Lost Children, The Tree of Life): the companion.
    "assets/esteemed_elders/VVFP Esteemed Elders.dll",
    # The Heathen aging rows and Heathen Tribe Expansion and Evolution (New Believers): the companions and each row's
    # flag file (the folded rows' flags are retired: no row ships them since v1.35.101).
    "assets/heathen_aging/VVFP Heathen Aging.dll",
    "assets/heathen_aging/VVFP Heathen Aging Former.txt",
    "assets/heathen_aging/VVFP Heathen Skeletons Former.txt",
    "assets/heathen_aging/VVFP Heathen Tribe Evolution.txt",
    "assets/heathen_life/VVFP Heathen Life.dll",
    "assets/heathen_mausoleum/VVFP Heathen Mausoleum.dll",
    # Heathen Masks on the Shrine to the Ancestors and Masks on the Mausoleum's Graves (New Believers): the companion
    # and each row's flag file.
    "assets/grave_masks/VVFP Grave Masks.dll",
    "assets/grave_masks/VVFP Shrine Grave Masks.txt",
    "assets/grave_masks/VVFP Mausoleum Grave Masks.txt",
    # X Buttons to Remove Chosen Founders (The Tree of Life, New Believers): the companion.
    "assets/founder_x_buttons/VVFP Founder X Buttons.dll",
    # Max Divine Energy Continues to Increase (New Believers): the companion.
    "assets/divine_energy_cap/VVFP Divine Energy Cap.dll",
    # Sharp Full Screen Picture (AI 4K Filter): the companion.
    "assets/sharp_picture/VVFP Sharp Picture.dll",
    # Big Game Window (A New Home .. The Tree of Life): the companion.
    "assets/big_window/VVFP Big Window.dll",
    # No Racing or Jumping Contest (The Tree of Life, New Believers): the companion.
    "assets/no_racing/VVFP No Racing.dll",
    # All Children Collect a Dropped-On Item (all five games): the companion.
    "assets/all_children_collect/VVFP All Children Collect.dll",
    # Fix Vanilla Bugs (all five games): no frozen picture after a maximized or full screen window comes back.
    "assets/window_restore/VVFP Window Restore.dll",
    # Fix Vanilla Bugs (all five games): the mouse in full screen and bigger windows (started by Window Restore).
    "assets/fullscreen_mouse/VVFP Fullscreen Mouse.dll",
    # Fix Vanilla Bugs (The Secret City, The Tree of Life, New Believers): with the Duplication Cheat each child takes
    # exactly the item it was dropped on (started by Window Restore).
    "assets/exact_pickups/VVFP Exact Pickups.dll",
    # Fix Vanilla Bugs (every game but The Secret City): a healer who cannot reach the spot below the patient walks to
    # the nearest spot beside the patient it can reach (started by Window Restore).
    "assets/healer_walks/VVFP Healer Walks.dll",
    # Louder Wind Flutes (The Tree of Life): the wind flute sounds louder (the slider).
    "assets/vv4_louder_flutes/VVFP VV4 Louder Flutes.dll",
    # More Children Behaviors (all five games): tag and sandcastles as normal play choices.
    "assets/children_play/VVFP Children Play.dll",
    # Change Sex and Gender Presentation (all five games): the other sex's look, keeping the recorded sex.
    "assets/gender_presentation/VVFP Gender Presentation.dll",
    # More Frequent Island Events (all five games): the game's own island events N times as often.
    "assets/island_frequency/VVFP Island Frequency.dll",
    # No Safeguards for Island Events (and Additional Events too) (all five games): the game's own events' companion.
    "assets/no_safeguards/VVFP No Safeguards.dll",
    "assets/gender_presentation/VVFP Golden Child Born Female.txt",
    # The third word of companions (native/shared/startup_companions_3.h) and its record, and Hungrier Villagers'
    # meal companion for a multiplier that is not whole food (the owner, 2026-11-17: every slider goes less as well).
    "assets/more_companions/VVFP More Companions.dll",
    "data/more_companions_companion.json",
    "assets/meal_scale/VVFP Meal Scale.dll",
    # The 0.1x-10x sliders (all five games; the owner, 2026-11-17): one third-word companion each.
    "assets/collectible_frequency/VVFP Collectible Frequency.dll",
    "assets/food_gain/VVFP Food Gain.dll",
    "assets/tech_gain/VVFP Tech Gain.dll",
    "assets/skill_success/VVFP Skill Success.dll",
    "assets/age_speed/VVFP Age Speed.dll",
    # 0.1-10x Weather Changes (VV3-VV5) and 0.1-10x Divine Energy Gain (VV5): 0.1x-10x sliders (v1.35.101).
    "assets/weather_frequency/VVFP Weather Frequency.dll",
    "assets/divine_energy_gain/VVFP Divine Energy Gain.dll",
    # Village Solidarity (all five games): the village's score, its odds factor and the Tech screen counter.
    "assets/village_solidarity/VVFP Village Solidarity.dll",
    # Island Events Scale With Population / With Stored Food and Tech Points (A New Home, The Tree of Life, New
    # Believers): the companion and the stored row's flag file.
    "assets/island_events_scale/VVFP Island Events Scale.dll",
    "assets/island_events_scale/VVFP Island Events Scale Stored.txt",
    # Picked Up Collectibles Stay Collected When Dropped (A New Home, The Lost Children): the companion.
    "assets/collectibles_stay_collected/VVFP Collectibles Stay Collected.dll",
    # Scrolling Popups (all five games): the companion, and the four scrollbar pictures A New Home and The Lost
    # Children borrow from The Secret City (shipped to Images\ as new files).
    "assets/scrolling_popups/VVFP Scrolling Popups.dll",
    "assets/scrolling_popups/vvfp_scroll_up.png",
    "assets/scrolling_popups/vvfp_scroll_down.png",
    "assets/scrolling_popups/vvfp_scroll_track.png",
    "assets/scrolling_popups/vvfp_scroll_knob.png",
    # The Aspiring Adventurer (all five games): the owner's new island event.
    "assets/more_island_events/VVFP More Island Events.dll",
    # Empty the Stew Pot from the Science Hut Door (The Lost Children): the companion.
    "assets/vv2_empty_stew/VVFP VV2 Empty Stew.dll",
    # Adults Dropped on Mushrooms or Collectibles Are Confused (all five games): the companion.
    "assets/adult_confused/VVFP Adult Confused.dll",
    # Cloth Sacks for Yellow Fruit (The Tree of Life): the companion and the three sack pictures (carried-item size).
    "assets/cloth_sacks/VVFP VV4 Cloth Sacks.dll",
    "assets/cloth_sacks/vvfp_sack_empty.png",
    "assets/cloth_sacks/vvfp_sack_yellow_fruit_raw.png",
    "assets/cloth_sacks/vvfp_sack_yellow_fruit.png",
    # Up to 99 Cutting Tools/Soap/Cloth (The Tree of Life): the companion.
    "assets/supply_cap/VVFP VV4 Supply Cap.dll",
    # Fix Vanilla Bugs (The Tree of Life): no tool harvest from an empty bush.
    "assets/empty_sources/VVFP VV4 Empty Sources.dll",
    "assets/vv2_totems/VVFP VV2 Totems.dll",
    "assets/easier_healing/VVFP VV1 Easier Healing.dll",
    "assets/research_at_max/VVFP VV1 Research At Max.dll",
    "assets/healers_study/VVFP Healers Study.dll",
    "assets/work_first/VVFP Work First.dll",
    "assets/golden_mushroom/VVFP Golden Mushroom.dll",
    "assets/golden_mushroom/golden_mushroom.png",
    # Villagers Have Last Names: one companion for all five games, started by
    # VVFP Startup.dll; no executable bytes.
    "assets/last_names/VVFP Last Names.dll",
    # Custom Stuff: the player's own names, likes and dislikes (all five games), started from the fourth word.
    "assets/custom_names/VVFP Custom Names.dll",
    "assets/custom_likes/VVFP Custom Likes.dll",
    # Number villagers who share a name automatically: a newborn namesake numbered at its birth, one
    # companion for all five games, loaded by the parentage companions; shipped with the parentage rows.
    "assets/number_names/VVFP Number Names.dll",
    # Write Island Events Log: one companion for all five games, started by
    # VVFP Startup.dll; no executable bytes.
    "assets/island_events/VVFP Island Events.dll",
    # Keep the Game's Own Log (ldwLog.txt): one companion for all five games,
    # started by VVFP Startup.dll; no executable bytes.
    "assets/game_log/VVFP Game Log.dll",
    # Story / Cheat Upgrades: one companion for all five games, loaded by each
    # game's Origins companion; no executable bytes.
    "assets/story_upgrades/VVFP Story Upgrades.dll",
    "assets/story_upgrades/VVFP Revive From Graves.txt",
    # Cause of Death: one companion for all five games, loaded by each game's
    # Origins companion; no executable bytes.
    "assets/cause_of_death/VVFP Cause of Death.dll",
    # Loads and arms every companion at game start (any build with a companion DLL).
    "assets/startup/VVFP Startup.dll",
    # The player's own save folder (src/vv_save_folder.py): the companion and its record, read at run time.
    "assets/save_folder/VVFP Save Folder.dll",
    "data/save_folder_companion.json",
    "data/builds.json",
    "data/vv1_origins_feature.json",
    "data/vv2_origins_feature.json",
    "data/vv3_origins_feature.json",
    "data/candidates/VVFP VV3 Safe Upgrades.dll",
    "data/vv4_origins_feature.json",
    "data/vv5_origins_feature.json",
    "data/candidates/vv5_post_prototype_overlay.json",
    "data/candidates/vv5_task9_native_actions_map.json",
    "data/candidates/VVFP VV5 Task9 Origins Icons.dll",
    "assets/vv5_bighead_masks/bigheads_masks.png",
    # The Secret City's Fix Vanilla Bugs: the hospital sheet with the tables' legs fixed.
    "assets/vv3_hospital/vvfp_hospitalFixed.png",
    # New Believers' Fix Vanilla Bugs: the owner's redrawn hovel cover.
    "assets/vv5_fix_vanilla_bugs/vvfp_hovel.png",
    # New Believers' Shrine to the Ancestors: the owner's cover with graves and flowers.
    "assets/vv5_respectful_hovel_cover/vvfp_respectful_hovel.png",
    "data/vv1_origins_village_wide_upgrades.json",
    "data/vv2_origins_village_wide_upgrades.json",
    "data/vv3_origins_village_wide_upgrades.json",
    "data/vv4_origins_village_wide_upgrades.json",
    "data/vv5_origins_village_wide_upgrades.json",
    "data/statistics_features.json",
    # The Family Tree Maker's traced portrait shapes (scripts/build_tree_shapes.py).
    "data/tree_shapes.json",
    # The Text tab's font cell tables, numbers only (scripts/build_vv_font_tables.py).
    "data/vv_font_tables.json",
    "data/vv1_parentage_feature.json",
    "data/vv2_parentage_feature.json",
    "data/vv3_parentage_feature.json",
    "data/vv4_parentage_feature.json",
    "data/vv5_parentage_feature.json",
    "data/vv1_number_keys_feature.json",
    "data/vv1_show_parents_feature.json",
    "data/vv1_sort_by_feature.json",
    "data/vv1_improved_pathfinding_feature.json",
    "data/vv2_improved_pathfinding_feature.json",
    "data/vv1_watering_trains_building_feature.json",
    "data/vv1_storytelling_feature.json",
    "data/vv2_storytelling_feature.json",
    "data/vv1_misc_text_fixes_feature.json",
    "data/vv1_restore_missing_island_events_feature.json",
    "data/vv1_builders_fix_huts_feature.json",
    "data/vv2_builders_fix_huts_feature.json",
    "data/vv3_builders_fix_huts_feature.json",
    "data/vv4_builders_fix_huts_feature.json",
    "data/vv5_builders_fix_huts_feature.json",
    "data/vv1_school_lessons_cap_feature.json",
    "data/vv2_teaching_children_cap_feature.json",
    "data/vv3_chief_lessons_cap_feature.json",
    "data/vv1_healers_study_feature.json",
    "data/vv2_healers_study_feature.json",
    "data/vv1_work_first_feature.json",
    "data/vv2_work_first_feature.json",
    "data/vv3_work_first_feature.json",
    "data/vv4_work_first_feature.json",
    "data/vv5_work_first_feature.json",
    "data/vv2_numeric_keys_tip_feature.json",
    "data/vv2_restore_missing_island_events_feature.json",
    "data/vv1_every_island_event_can_happen_feature.json",
    "data/vv2_every_island_event_can_happen_feature.json",
    "data/vv3_every_island_event_can_happen_feature.json",
    "data/vv5_every_island_event_can_happen_feature.json",
    "data/vv5_playing_in_the_dirt_feature.json",
    "data/vv5_devoted_soul_epitaph_feature.json",
    "data/vv1_apprentice_graves_feature.json",
    "data/vv2_apprentice_graves_feature.json",
    "data/vv3_apprentice_graves_feature.json",
    "data/vv5_apprentice_graves_feature.json",
    "data/vv1_preferred_job_graves_feature.json",
    "data/vv2_preferred_job_graves_feature.json",
    "data/vv3_preferred_job_graves_feature.json",
    "data/vv4_preferred_job_graves_feature.json",
    "data/vv5_preferred_job_graves_feature.json",
    "data/vv5_faith_loss_feature.json",
    "data/vv5_new_heathens_faith_feature.json",
    "data/vv5_heathen_conversion_notice_feature.json",
    "data/vv5_puddles_by_the_lake_feature.json",
    "data/vv5_hovel_memorial_actions_feature.json",
    "data/vv1_story_cheat_upgrades_feature.json",
    "data/vv2_story_cheat_upgrades_feature.json",
    "data/vv3_story_cheat_upgrades_feature.json",
    "data/vv3_chief_hospital_feature.json",
    "data/vv4_difficulty_settings_feature.json",
    "data/vv5_difficulty_settings_feature.json",
    "data/vv1_genetics_feature.json",
    "data/vv1_grey_hair_feature.json",
    "data/vv1_original_look_feature.json",
    "data/vv2_original_look_feature.json",
    "data/vv3_original_look_feature.json",
    "data/vv4_original_look_feature.json",
    "data/vv5_original_look_feature.json",
    "data/vv1_unicode_text_feature.json",
    "data/vv2_unicode_text_feature.json",
    "data/vv3_unicode_text_feature.json",
    "data/vv4_unicode_text_feature.json",
    "data/vv5_unicode_text_feature.json",
    "data/vv1_unicode_font_feature.json",
    "data/vv2_unicode_font_feature.json",
    "data/vv3_unicode_font_feature.json",
    "data/vv4_unicode_font_feature.json",
    "data/vv5_unicode_font_feature.json",
    "data/vv1_copy_paste_feature.json",
    "data/vv2_copy_paste_feature.json",
    "data/vv3_copy_paste_feature.json",
    "data/vv4_copy_paste_feature.json",
    "data/vv5_copy_paste_feature.json",
    "data/vv1_skip_all_intro_feature.json",
    "data/vv2_skip_all_intro_feature.json",
    # The overview map's clouds: Disable Clouds (The Secret City, The Tree of Life, New Believers) and Push
    # Clouds Away (The Secret City).
    "data/vv3_disable_overview_clouds_feature.json",
    "data/vv4_disable_overview_clouds_feature.json",
    "data/vv5_disable_overview_clouds_feature.json",
    "data/vv3_push_overview_clouds_feature.json",
    # Heathens Keep Their Masks When Converted (New Believers).
    "data/vv5_heathens_keep_masks_feature.json",
    # Fog of Doom Lets Red and Orange Heathens Listen and No Restrictions on Fog of Doom Conversions (New Believers).
    "data/vv5_fog_of_doom_every_heathen_listens_feature.json",
    # Custom Stuff (scripts/build_custom_stuff_features.py) and its window.
    "data/vv1_custom_stuff_feature.json",
    "data/vv2_custom_stuff_feature.json",
    "data/vv3_custom_stuff_feature.json",
    "data/vv4_custom_stuff_feature.json",
    "data/vv5_custom_stuff_feature.json",
    "src/vv_custom_stuff.py",
    "src/vv_custom_stuff_window.py",
    # Skin Tones (scripts/build_skin_tones_feature.py).
    "data/vv1_skin_tones_feature.json",
    "data/vv2_skin_tones_feature.json",
    "data/vv3_skin_tones_feature.json",
    "data/vv4_skin_tones_feature.json",
    "data/vv5_skin_tones_feature.json",
    "data/vv5_fog_of_doom_no_restrictions_feature.json",
    # Practicing Devotion Builds Faith and Divine Energy (New Believers).
    "data/vv5_devotion_builds_faith_feature.json",
    # Villagers Dropped on an Unfinished Statue May Honor (New Believers).
    "data/vv5_unfinished_statue_drops_honor_feature.json",
    # Heathen Masks on the Shrine to the Ancestors and Masks on the Mausoleum's Graves (New Believers).
    "data/vv5_shrine_grave_masks_feature.json",
    "data/vv5_mausoleum_grave_masks_feature.json",
    # Recharge God Powers and Polish the Tribute Statue (New Believers).
    "data/vv5_recharge_god_powers_feature.json",
    "data/vv5_polish_finished_statue_feature.json",
    # Esteemed Elders in Every Game (A New Home, The Lost Children, The Tree of Life).
    "data/vv1_esteemed_elders_feature.json",
    "data/vv2_esteemed_elders_feature.json",
    "data/vv4_esteemed_elders_feature.json",
    "data/vv5_esteemed_elders_feature.json",
    # The Heathen aging rows and Heathen Tribe Expansion and Evolution (New Believers).
    "data/vv5_former_villagers_keep_aging_feature.json",
    "data/vv5_heathen_tribe_evolution_feature.json",
    "data/vv5_former_villager_heathens_leave_skeletons_feature.json",
    # X Buttons to Remove Chosen Founders (The Tree of Life, New Believers).
    "data/vv4_founder_x_buttons_feature.json",
    "data/vv5_founder_x_buttons_feature.json",
    # Max Divine Energy Continues to Increase (New Believers).
    "data/vv5_max_divine_energy_increases_feature.json",
    "data/vv5_adjustable_max_divine_energy_feature.json",
    # Sharp Full Screen Picture (AI 4K Filter) (all five games).
    "data/vv1_sharp_picture_feature.json",
    "data/vv2_sharp_picture_feature.json",
    "data/vv3_sharp_picture_feature.json",
    "data/vv4_sharp_picture_feature.json",
    "data/vv5_sharp_picture_feature.json",
    # Big Game Window (A New Home, The Lost Children, The Secret City, The Tree of Life).
    "data/vv1_big_window_feature.json",
    "data/vv2_big_window_feature.json",
    "data/vv3_big_window_feature.json",
    "data/vv4_big_window_feature.json",
    # No Racing or Jumping Contest (The Tree of Life, New Believers).
    "data/vv4_no_racing_or_jumping_contest_feature.json",
    "data/vv5_no_racing_or_jumping_contest_feature.json",
    # All Children Collect a Dropped-On Item (all five games).
    "data/vv1_all_children_collect_feature.json",
    "data/vv2_all_children_collect_feature.json",
    "data/vv3_all_children_collect_feature.json",
    "data/vv4_all_children_collect_feature.json",
    "data/vv5_all_children_collect_feature.json",
    # 0.1-10x Tech Cost (all five games; scripts/build_tech_cost_multiplier_features.py).
    "data/vv1_tech_cost_multiplier_feature.json",
    "data/vv2_tech_cost_multiplier_feature.json",
    "data/vv3_tech_cost_multiplier_feature.json",
    "data/vv4_tech_cost_multiplier_feature.json",
    "data/vv5_tech_cost_multiplier_feature.json",
    "data/vv1_hungrier_villagers_feature.json",
    "data/vv2_hungrier_villagers_feature.json",
    "data/vv3_hungrier_villagers_feature.json",
    "data/vv4_hungrier_villagers_feature.json",
    "data/vv5_hungrier_villagers_feature.json",
    "data/vv4_science_collectibles_complete_feature.json",
    "data/vv5_science_collectibles_complete_feature.json",
    "data/vv3_one_time_collectibles_again_feature.json",
    "data/vv4_one_time_collectibles_again_feature.json",
    "data/vv4_classic_vv_difficulty_feature.json",
    "data/vv4_collectible_spawn_like_vv3_feature.json",
    "data/vv4_harder_fishing_unlock_feature.json",
    "data/vv1_sickness_multiplier_feature.json",
    "data/vv2_sickness_multiplier_feature.json",
    "data/vv3_sickness_multiplier_feature.json",
    "data/vv4_sickness_multiplier_feature.json",
    "data/vv5_sickness_multiplier_feature.json",
    "data/vv4_sickness_like_vv3_feature.json",
    "data/vv5_sickness_like_vv3_feature.json",
    "data/vv4_yellow_fruit_trees_limited_feature.json",
    "data/vv4_yellow_fruit_refills_partially_feature.json",
    "data/vv4_louder_wind_flutes_feature.json",
    "data/vv1_children_play_feature.json",
    "data/vv2_children_play_feature.json",
    "data/vv3_children_play_feature.json",
    "data/vv4_children_play_feature.json",
    "data/vv5_children_play_feature.json",
    "data/vv1_gender_presentation_feature.json",
    "data/vv2_gender_presentation_feature.json",
    "data/vv3_gender_presentation_feature.json",
    "data/vv4_gender_presentation_feature.json",
    "data/vv5_gender_presentation_feature.json",
    "data/vv1_more_frequent_island_events_feature.json",
    "data/vv2_more_frequent_island_events_feature.json",
    "data/vv3_more_frequent_island_events_feature.json",
    "data/vv4_more_frequent_island_events_feature.json",
    "data/vv5_more_frequent_island_events_feature.json",
    "data/vv1_collectible_frequency_feature.json",
    "data/vv2_collectible_frequency_feature.json",
    "data/vv3_collectible_frequency_feature.json",
    "data/vv4_collectible_frequency_feature.json",
    "data/vv5_collectible_frequency_feature.json",
    "data/vv1_food_gain_feature.json",
    "data/vv2_food_gain_feature.json",
    "data/vv3_food_gain_feature.json",
    "data/vv4_food_gain_feature.json",
    "data/vv5_food_gain_feature.json",
    "data/vv1_tech_gain_feature.json",
    "data/vv2_tech_gain_feature.json",
    "data/vv3_tech_gain_feature.json",
    "data/vv4_tech_gain_feature.json",
    "data/vv5_tech_gain_feature.json",
    "data/vv1_skill_success_feature.json",
    "data/vv2_skill_success_feature.json",
    "data/vv3_skill_success_feature.json",
    "data/vv4_skill_success_feature.json",
    "data/vv5_skill_success_feature.json",
    "data/vv1_age_speed_feature.json",
    "data/vv2_age_speed_feature.json",
    "data/vv3_age_speed_feature.json",
    "data/vv4_age_speed_feature.json",
    "data/vv5_age_speed_feature.json",
    "data/vv3_weather_frequency_feature.json",
    "data/vv4_weather_frequency_feature.json",
    "data/vv5_weather_frequency_feature.json",
    "data/vv5_divine_energy_gain_feature.json",
    "data/no_safeguards_companion.json",
    "data/vv1_golden_child_born_female_feature.json",
    "data/vv1_village_solidarity_feature.json",
    "data/vv2_village_solidarity_feature.json",
    "data/vv3_village_solidarity_feature.json",
    "data/vv4_village_solidarity_feature.json",
    "data/vv5_village_solidarity_feature.json",
    "data/vv4_cloth_sacks_for_yellow_fruit_feature.json",
    "data/vv4_up_to_99_supplies_feature.json",
    "data/vv1_island_events_scale_with_population_feature.json",
    "data/vv1_island_events_scale_with_stored_amounts_feature.json",
    "data/vv4_island_events_scale_with_population_feature.json",
    "data/vv4_island_events_scale_with_stored_amounts_feature.json",
    "data/vv5_island_events_scale_with_population_feature.json",
    "data/vv5_island_events_scale_with_stored_amounts_feature.json",
    "data/vv1_scrolling_popups_feature.json",
    "data/vv2_scrolling_popups_feature.json",
    "data/vv3_scrolling_popups_feature.json",
    "data/vv4_scrolling_popups_feature.json",
    "data/vv5_scrolling_popups_feature.json",
    "data/vv1_more_island_events_feature.json",
    "data/vv2_more_island_events_feature.json",
    "data/vv3_more_island_events_feature.json",
    "data/vv4_more_island_events_feature.json",
    "data/vv5_more_island_events_feature.json",
    "data/vv1_isola_grand_event_collection_feature.json",
    "data/vv2_isola_grand_event_collection_feature.json",
    "data/vv3_isola_grand_event_collection_feature.json",
    "data/vv4_isola_grand_event_collection_feature.json",
    "data/vv5_isola_grand_event_collection_feature.json",
    # The island events' content controls (v1.35.97): notes, No Safeguards and the 28 content filters, per game.
    "data/vv1_island_event_content_notes_feature.json",
    "data/vv1_island_events_any_time_feature.json",
    "data/vv1_island_event_filter_f01_feature.json",
    "data/vv1_island_event_filter_f02_feature.json",
    "data/vv1_island_event_filter_f03_feature.json",
    "data/vv1_island_event_filter_f04_feature.json",
    "data/vv1_island_event_filter_f05_feature.json",
    "data/vv1_island_event_filter_f06_feature.json",
    "data/vv1_island_event_filter_f07_feature.json",
    "data/vv1_island_event_filter_f08_feature.json",
    "data/vv1_island_event_filter_f09_feature.json",
    "data/vv1_island_event_filter_f10_feature.json",
    "data/vv1_island_event_filter_f11_feature.json",
    "data/vv1_island_event_filter_f12_feature.json",
    "data/vv1_island_event_filter_f13_feature.json",
    "data/vv1_island_event_filter_f14_feature.json",
    "data/vv1_island_event_filter_f15_feature.json",
    "data/vv1_island_event_filter_f16_feature.json",
    "data/vv1_island_event_filter_f17_feature.json",
    "data/vv1_island_event_filter_f18_feature.json",
    "data/vv1_island_event_filter_f19_feature.json",
    "data/vv1_island_event_filter_f20_feature.json",
    "data/vv1_island_event_filter_f21_feature.json",
    "data/vv1_island_event_filter_f22_feature.json",
    "data/vv1_island_event_filter_f23_feature.json",
    "data/vv1_island_event_filter_f24_feature.json",
    "data/vv1_island_event_filter_f25_feature.json",
    "data/vv1_island_event_filter_f26_feature.json",
    "data/vv1_island_event_filter_f27_feature.json",
    "data/vv1_island_event_filter_f28_feature.json",
    "data/vv2_island_event_content_notes_feature.json",
    "data/vv2_island_events_any_time_feature.json",
    "data/vv2_island_event_filter_f01_feature.json",
    "data/vv2_island_event_filter_f02_feature.json",
    "data/vv2_island_event_filter_f03_feature.json",
    "data/vv2_island_event_filter_f04_feature.json",
    "data/vv2_island_event_filter_f05_feature.json",
    "data/vv2_island_event_filter_f06_feature.json",
    "data/vv2_island_event_filter_f07_feature.json",
    "data/vv2_island_event_filter_f08_feature.json",
    "data/vv2_island_event_filter_f09_feature.json",
    "data/vv2_island_event_filter_f10_feature.json",
    "data/vv2_island_event_filter_f11_feature.json",
    "data/vv2_island_event_filter_f12_feature.json",
    "data/vv2_island_event_filter_f13_feature.json",
    "data/vv2_island_event_filter_f14_feature.json",
    "data/vv2_island_event_filter_f15_feature.json",
    "data/vv2_island_event_filter_f16_feature.json",
    "data/vv2_island_event_filter_f17_feature.json",
    "data/vv2_island_event_filter_f18_feature.json",
    "data/vv2_island_event_filter_f19_feature.json",
    "data/vv2_island_event_filter_f20_feature.json",
    "data/vv2_island_event_filter_f21_feature.json",
    "data/vv2_island_event_filter_f22_feature.json",
    "data/vv2_island_event_filter_f23_feature.json",
    "data/vv2_island_event_filter_f24_feature.json",
    "data/vv2_island_event_filter_f25_feature.json",
    "data/vv2_island_event_filter_f26_feature.json",
    "data/vv2_island_event_filter_f27_feature.json",
    "data/vv2_island_event_filter_f28_feature.json",
    "data/vv3_island_event_content_notes_feature.json",
    "data/vv3_island_events_any_time_feature.json",
    "data/vv3_island_event_filter_f01_feature.json",
    "data/vv3_island_event_filter_f02_feature.json",
    "data/vv3_island_event_filter_f03_feature.json",
    "data/vv3_island_event_filter_f04_feature.json",
    "data/vv3_island_event_filter_f05_feature.json",
    "data/vv3_island_event_filter_f06_feature.json",
    "data/vv3_island_event_filter_f07_feature.json",
    "data/vv3_island_event_filter_f08_feature.json",
    "data/vv3_island_event_filter_f09_feature.json",
    "data/vv3_island_event_filter_f10_feature.json",
    "data/vv3_island_event_filter_f11_feature.json",
    "data/vv3_island_event_filter_f12_feature.json",
    "data/vv3_island_event_filter_f13_feature.json",
    "data/vv3_island_event_filter_f14_feature.json",
    "data/vv3_island_event_filter_f15_feature.json",
    "data/vv3_island_event_filter_f16_feature.json",
    "data/vv3_island_event_filter_f17_feature.json",
    "data/vv3_island_event_filter_f18_feature.json",
    "data/vv3_island_event_filter_f19_feature.json",
    "data/vv3_island_event_filter_f20_feature.json",
    "data/vv3_island_event_filter_f21_feature.json",
    "data/vv3_island_event_filter_f22_feature.json",
    "data/vv3_island_event_filter_f23_feature.json",
    "data/vv3_island_event_filter_f24_feature.json",
    "data/vv3_island_event_filter_f25_feature.json",
    "data/vv3_island_event_filter_f26_feature.json",
    "data/vv3_island_event_filter_f27_feature.json",
    "data/vv3_island_event_filter_f28_feature.json",
    "data/vv4_island_event_content_notes_feature.json",
    "data/vv4_island_events_any_time_feature.json",
    "data/vv4_island_event_filter_f01_feature.json",
    "data/vv4_island_event_filter_f02_feature.json",
    "data/vv4_island_event_filter_f03_feature.json",
    "data/vv4_island_event_filter_f04_feature.json",
    "data/vv4_island_event_filter_f05_feature.json",
    "data/vv4_island_event_filter_f06_feature.json",
    "data/vv4_island_event_filter_f07_feature.json",
    "data/vv4_island_event_filter_f08_feature.json",
    "data/vv4_island_event_filter_f09_feature.json",
    "data/vv4_island_event_filter_f10_feature.json",
    "data/vv4_island_event_filter_f11_feature.json",
    "data/vv4_island_event_filter_f12_feature.json",
    "data/vv4_island_event_filter_f13_feature.json",
    "data/vv4_island_event_filter_f14_feature.json",
    "data/vv4_island_event_filter_f15_feature.json",
    "data/vv4_island_event_filter_f16_feature.json",
    "data/vv4_island_event_filter_f17_feature.json",
    "data/vv4_island_event_filter_f18_feature.json",
    "data/vv4_island_event_filter_f19_feature.json",
    "data/vv4_island_event_filter_f20_feature.json",
    "data/vv4_island_event_filter_f21_feature.json",
    "data/vv4_island_event_filter_f22_feature.json",
    "data/vv4_island_event_filter_f23_feature.json",
    "data/vv4_island_event_filter_f24_feature.json",
    "data/vv4_island_event_filter_f25_feature.json",
    "data/vv4_island_event_filter_f26_feature.json",
    "data/vv4_island_event_filter_f27_feature.json",
    "data/vv4_island_event_filter_f28_feature.json",
    "data/vv5_island_event_content_notes_feature.json",
    "data/vv5_island_events_any_time_feature.json",
    "data/vv5_island_event_filter_f01_feature.json",
    "data/vv5_island_event_filter_f02_feature.json",
    "data/vv5_island_event_filter_f03_feature.json",
    "data/vv5_island_event_filter_f04_feature.json",
    "data/vv5_island_event_filter_f05_feature.json",
    "data/vv5_island_event_filter_f06_feature.json",
    "data/vv5_island_event_filter_f07_feature.json",
    "data/vv5_island_event_filter_f08_feature.json",
    "data/vv5_island_event_filter_f09_feature.json",
    "data/vv5_island_event_filter_f10_feature.json",
    "data/vv5_island_event_filter_f11_feature.json",
    "data/vv5_island_event_filter_f12_feature.json",
    "data/vv5_island_event_filter_f13_feature.json",
    "data/vv5_island_event_filter_f14_feature.json",
    "data/vv5_island_event_filter_f15_feature.json",
    "data/vv5_island_event_filter_f16_feature.json",
    "data/vv5_island_event_filter_f17_feature.json",
    "data/vv5_island_event_filter_f18_feature.json",
    "data/vv5_island_event_filter_f19_feature.json",
    "data/vv5_island_event_filter_f20_feature.json",
    "data/vv5_island_event_filter_f21_feature.json",
    "data/vv5_island_event_filter_f22_feature.json",
    "data/vv5_island_event_filter_f23_feature.json",
    "data/vv5_island_event_filter_f24_feature.json",
    "data/vv5_island_event_filter_f25_feature.json",
    "data/vv5_island_event_filter_f26_feature.json",
    "data/vv5_island_event_filter_f27_feature.json",
    "data/vv5_island_event_filter_f28_feature.json",
    "data/vv5_classic_vv_difficulty_feature.json",
    "data/vv5_respecting_the_legacy_of_isola_feature.json",
    # The two bitmap fonts of every game: glyph coordinates and addresses only, never a picture.
    "data/font_glyph_tables.json",
    # Unicode 18.0 (v1.35.90): the compact tables every version-dependent check reads (src/vv_unicode18.py), the
    # names for the Text tab's search, their sources and the Unicode License.
    "data/unicode18/ucd18.json.gz",
    "data/unicode18/names18.txt.gz",
    "data/unicode18/SOURCES.json",
    "data/unicode18/LICENSE-Unicode.txt",
    # The open fonts the Unicode companions load privately as the last steps of their glyph chain, with their
    # licence texts and sources (OFL / GPL-with-font-exception notices travel with the fonts). Nothing else of any
    # game or font ships (never Burweed ICG).
    "assets/unicode_fonts/NotoSansCuneiform-Regular.otf",
    "assets/unicode_fonts/NotoSerifTangut-Regular.otf",
    "assets/unicode_fonts/unifont-18.0.01.otf",
    "assets/unicode_fonts/unifont_upper-18.0.01.otf",
    "assets/unicode_fonts/LastResortHE-Regular.ttf",
    "assets/unicode_fonts/NotoSansCuneiform-OFL-1.1.txt",
    "assets/unicode_fonts/NotoSerifTangut-OFL-1.1.txt",
    "assets/unicode_fonts/Unifont-OFL-1.1.txt",
    "assets/unicode_fonts/Unifont-GPL-2.0-COPYING.txt",
    "assets/unicode_fonts/LastResort-OFL-1.1.txt",
    "assets/unicode_fonts/SOURCES.json",
    # The shared ICU word lists (ICU 77.1, unchanged) and ICU's licence, which must travel with them: the Unicode
    # companions break Thai, Lao, Khmer and Myanmar by them where Windows has no icu.dll.  cjdict.txt is not
    # shipped (Chinese and Japanese line breaking does not use it).
    "assets/word_lists/thaidict.txt",
    "assets/word_lists/laodict.txt",
    "assets/word_lists/khmerdict.txt",
    "assets/word_lists/burmesedict.txt",
    "assets/word_lists/ICU-LICENSE.txt",
    "assets/word_lists/README.md",
    "data/vv1_translations_feature.json",
    "data/vv2_translations_feature.json",
    "data/vv3_translations_feature.json",
    "data/vv4_translations_feature.json",
    "data/vv5_translations_feature.json",
    # The Translations window (Tools tab): the file format, the games' string inventories (keys and addresses,
    # never the games' words) and the patcher's own English, and the format's guide.
    "src/vv_translation_format.py",
    "src/vv_translations.py",
    "src/vv_translations_window.py",
    "src/vv_translations_github.py",
    "data/translations/vv1_strings.json",
    "data/translations/vv2_strings.json",
    "data/translations/vv3_strings.json",
    "data/translations/vv4_strings.json",
    "data/translations/vv5_strings.json",
    "data/translations/patcher_strings.json",
    "data/translations/exe_patch_strings.json",
    "data/translations/patch_text_exclusions.json",
    # Fix Vanilla Bugs' game-text fixes: the template gives their fixed English when VVFP Text Fixes.dll is installed.
    "data/vanilla_text_fixes.json",
    "docs/translation-file-format.md",
    "docs/translating-the-games.md",
    "data/vv3_both_factions_feature.json",
    "data/vv3_fruit_trees_refill_together_feature.json",
    "data/vv3_fruit_trees_take_turns_feature.json",
    "data/vv2_totems_out_of_entries_feature.json",
    "data/vv4_story_cheat_upgrades_feature.json",
    "data/vv5_story_cheat_upgrades_feature.json",
    "data/vv1_story_cheat_upgrades_cost_tech_points_feature.json",
    "data/vv2_story_cheat_upgrades_cost_tech_points_feature.json",
    "data/vv3_story_cheat_upgrades_cost_tech_points_feature.json",
    "data/vv4_story_cheat_upgrades_cost_tech_points_feature.json",
    "data/vv5_story_cheat_upgrades_cost_tech_points_feature.json",
    "data/vv1_revive_from_graves_feature.json",
    "data/vv2_revive_from_graves_feature.json",
    "data/vv3_revive_from_graves_feature.json",
    "data/vv4_revive_from_graves_feature.json",
    "data/vv5_revive_from_graves_feature.json",
    "data/vv1_cause_of_death_feature.json",
    "data/vv2_cause_of_death_feature.json",
    "data/vv3_cause_of_death_feature.json",
    "data/vv4_cause_of_death_feature.json",
    "data/vv5_cause_of_death_feature.json",
    "data/vv1_last_names_feature.json",
    "data/vv2_last_names_feature.json",
    "data/vv3_last_names_feature.json",
    "data/vv4_last_names_feature.json",
    "data/vv5_last_names_feature.json",
    "data/vv1_island_events_feature.json",
    "data/vv2_island_events_feature.json",
    "data/vv3_island_events_feature.json",
    "data/vv4_island_events_feature.json",
    "data/vv5_island_events_feature.json",
    "data/vv1_game_log_feature.json",
    "data/vv2_game_log_feature.json",
    "data/vv3_game_log_feature.json",
    "data/vv4_game_log_feature.json",
    "data/vv5_game_log_feature.json",
    # 256 Villagers (Experimental): The Secret City, The Tree of Life and
    # New Believers.
    "data/vv3_population_256_feature.json",
    "data/vv4_population_256_feature.json",
    "data/vv5_population_256_feature.json",
    "data/expanded_atomic_writer_integration.json",
    "data/vv5_task9_native_actions.json",
    "docs/game-data-conventions.md",
    "docs/max-population-research.md",
    "docs/island-event-population-research.md",
    "docs/vv2-easier-healing-research.md",
    "docs/vv2-teaching-children-research.md",
    "docs/vv2-hospital-recovery-research.md",
    "docs/vv2-gong-coconuts-research.md",
    "docs/all-games-child-skill-ceilings-research.md",
    "docs/vv1-school-lessons-research.md",
    "docs/vv1-magic-fruit-mortality-research.md",
    "docs/vv1-max-tech-research.md",
    "docs/vv1-f6-clothing-research.md",
    "docs/vv1-builder-action-fixes-research.md",
    "docs/vv3-everyone-tries-on-robe.md",
    "docs/vv1-origins-exclusive-features-research.md",
    "docs/villager-breeding-overhaul-research.md",
    "docs/village-statistics-export-research.md",
    "docs/vv3-origins-exclusive-features-research.md",
    "docs/vv4-origins-exclusive-features-research.md",
    "docs/vv5-origins-exclusive-features-research.md",
    "docs/vv3-nature-honey-research.md",
    "docs/vv3-nature-mortality-research.md",
    "docs/vv3-both-factions.md",
    "docs/vv3-fruit-tree-timing.md",
    "docs/vv4-golden-fish-scales-research.md",
    "docs/vv5-heathen-mommy-research.md",
    "docs/vv5-easier-devotee-research.md",
    "docs/vv5-statue-training-research.md",
    "docs/vv5-nursery-divisor-research.md",
    "docs/doubler-composition-audit.md",
    "docs/origins-village-wide-upgrades.md",
    "docs/origins-playtest-readiness.md",
    "docs/appearance-upgrades-requirements.md",
    "docs/origins-player-runtime-checklist.md",
    # Referenced by README's Barrel of Babies section for the occupancy-vs-
    # population reasoning and the delivery-time recheck. Without it the
    # shipped README links to a file the bundle does not contain -- the same
    # broken-link defect recorded on #55/#57.
    "docs/duplicate-purchase-guards.md",
    # Referenced by README's "known crash" section. A player reading that the
    # VV2 crash is still unconfirmed should be able to reach the measurements
    # behind that claim, including which crash sites also occur on the
    # unmodified executable and therefore cannot be ours.
    "docs/crash-dump-findings.md",
    "docs/transparency-log.md",
    "src/vv_fun_patcher.py",
    # The HD art's install step (shared by every LDW patcher; docs/wip/hd-patcher-contract.md).
    "src/package_hd_art.py",
    # A New Home's window icon, made from its own EXE icon at patch time.
    "src/vv_window_icon.py",
    # The patcher's window and taskbar icon: the chosen game's own EXE icon, read at run time.
    "src/vv_patcher_icon.py",
    # Skin Tones: the tone table and file, and the maker of the tones' sheets at patch time (Pillow only).
    "src/vv_skin_tones.py",
    # Skin Tones for Everyone (Tools tab, and the Skin Tones row's Settings): its window and its rules.
    "src/vv_skin_tones_everyone.py",
    "src/vv_skin_tones_window.py",
    "src/vv_skin_tone_art.py",
    "src/vv_skin_tone_preview.py",
    "src/vv_fun_patcher_gui.py",
    # The "Virtual Villagers Fun Patcher Files" folder; vv_fun_patcher imports
    # it at the top, so the patcher cannot start without it.
    "src/patcher_files.py",
    # Back Up Saves; the GUI imports it, so the patcher window cannot open
    # without it.
    "src/vv_save_backup.py",
    # Its game-speed changes replay each game's own speed routine; vv_save_backup imports it.
    "src/vv_save_clock.py",
    "src/vv3_second_faction.py",
    # Rename Tribe; the GUI imports it too.
    "src/vv_tribe_rename.py",
    # Copy Player Slot and its window; the GUI imports the window.
    "src/vv_copy_slot.py",
    "src/vv_copy_slot_window.py",
    # Move Player Slot (the Copy Player Slot window's Move choice).
    "src/vv_move_slot.py",
    # Delete Player Slot (the Copy Player Slot window's Delete choice).
    "src/vv_delete_slot.py",
    # The Recycle Bin call every patcher delete goes through (Delete Player Slot, the translations, the Custom
    # Island Event Library); standard library only.
    "src/vv_recycle.py",
    # Backups (Tools tab, Restore Saves' Details..., Repair Saves & Logs): each backup's vital statistics, read-only.
    "src/vv_backup_details.py",
    "src/vv_backup_details_window.py",
    # Check Saves & Logs and Repair Saves & Logs; the GUI imports it, and Check Saves & Logs runs
    # the read-only checker in the patcher's own process.
    "src/vv_log_tools.py",
    "src/vv_log_additions.py",
    "src/vv_isolan_words.py",            # New Believers' log words in both wordings (Guardians of Isola)
    "src/vv_guardians_role_titles.py",   # the rewrite's puzzle titles (scripts/build_guardians_role_titles.py)
    "src/vv_log_decisions.py",
    "src/vv_answered_questions.py",
    "src/vv_move_old_names.py",
    "src/vv_move_to_save_folders.py",
    "src/vv_save_folder.py",             # the player's own save folder, and its window
    "src/vv_save_folder_window.py",
    "src/vv_log_contradictions.py",
    # The always-on read-only reconciliation of records, logs and files, and the pickers' run of it.
    "src/vv_reconcile.py",
    "src/vv_reconcile_view.py",
    # The original looks Repair Saves & Logs adds from the logs (Change Appearance's Reset to original).
    "src/vv_original_look.py",
    "src/vv_revive_backfill.py",
    # Death and Disappeared records for villagers gone from the Village History with none (the owner, 2026-12-06).
    "src/vv_missing_deaths.py",
    # Changes between saves: the skill changes the Village History shows, for saves before the Daily changes records.
    "src/vv_skill_changes.py",
    # The Origins changes the Village History shows (ages, full mastery, likes), for saves before their own records.
    "src/vv_origins_changes_backfill.py",
    # Records the logs never had that the logs prove (renames and more; the owner, 2026-12-06).
    "src/vv_log_retro_records.py",
    # New Believers: the mask a villager wore when they rejoined the tribe, which Repair Saves & Logs gives back.
    "src/vv5_rejoined_masks.py",
    # The parents by their sex (the owner, 2026-11-27): Repair Saves & Logs puts a child recorded with a man as its
    # Mother and a woman as its Father right.
    "src/vv_parents_follow_sex.py",
    # The games' fonts and the letters the patcher makes for them (shared with the Picture Studio Text tool),
    # and the games' own text bytes read as Windows-1252 with every byte kept.
    "src/vv_font_glyphs.py",
    "src/vv_game_text.py",
    "src/vv_unicode18.py",
    "src/vv_long_names.py",
    "src/vv_legacy_names.py",
    # Repair Saves & Logs: records written into another save's log, moved to their own (2026-10-31).
    "src/vv_misfiled_records.py",
    "src/vv_sex_changes.py",
    # The Conception and Birth records the saved village never held (v1.35.97), skipped by every log reader.
    "src/vv_not_kept.py",
    # Game Mechanics (Tools tab): its window, the page and each game's module (found by name).
    "src/vv_game_mechanics_window.py",
    # The tool windows' fonts (the VF1 patcher's), shared by every Tools tab window.
    "src/vv_tool_fonts.py",
    # The horizontal scroll bars every window's scrolling areas share.
    "src/vv_scrollbars.py",
    # Both scroll bars, always shown, on every window (the owner, 2026-12-12; shared with VF and FP).
    "src/scroll_both.py",
    # A worker thread's results handed to the window's own thread (workers never call Tk).
    "src/vv_tk_inbox.py",
    "src/vv_game_mechanics.py",
    "src/vv_game_mechanics_vv1.py",
    "src/vv_game_mechanics_vv2.py",
    "src/vv_game_mechanics_vv3.py",
    "src/vv_game_mechanics_vv4.py",
    "src/vv_game_mechanics_vv5.py",
    # The Secret City's Tribal Chief (Directing work), imported by vv_game_mechanics_vv3.
    "src/vv_game_mechanics_chief_vv3.py",
    "src/vv_game_mechanics_powers_vv5.py",
    "src/vv_game_mechanics_life.py",
    "src/vv_game_mechanics_nursery.py",
    "src/vv_game_mechanics_tech_time.py",
    "src/vv_game_mechanics_adventurer.py",
    "src/vv_aspiring_adventurer.py",
    "src/vv_cave_explorers.py",
    "src/vv_the_climb.py",
    "src/vv_troubling_signs.py",
    "src/vv_diving_for_treasure.py",
    "src/vv_playful_dolphins.py",
    "src/vv_mysterious_mask.py",
    "src/vv_remembrance_ceremony.py",
    "src/vv_the_rumblings.py",
    "src/vv_game_mechanics_ceremony.py",
    "src/vv_game_mechanics_children_play.py",
    "src/vv_game_mechanics_no_safeguards.py",
    "src/vv_game_mechanics_solidarity.py",
    "src/vv_village_scores.py",
    # Village Solidarity and the games' own island events: the owner's tag of every result (the GM line counts them).
    "src/vv_stock_event_solidarity.py",
    "data/stock_island_event_solidarity.txt",
    # Isola Grand Event Collection on the Game Mechanics pages, and its index of sections and deadly events.
    "src/vv_game_mechanics_collection.py",
    "data/event_collection_index.json",
    # Farmers needed: the shared arithmetic and each game's measured trips (found by name).
    "src/vv_game_mechanics_farmers.py",
    "src/vv_game_mechanics_farmers_vv1.py",
    "src/vv_game_mechanics_farmers_vv2.py",
    "src/vv_game_mechanics_farmers_vv3.py",
    "src/vv_game_mechanics_farmers_vv4.py",
    "src/vv_game_mechanics_farmers_vv5.py",
    "src/vv_game_mechanics_death.py",
    "src/vv_game_mechanics_genetics.py",
    "src/vv_game_mechanics_chances.py",
    "src/vv_game_mechanics_chances_vv1.py",
    "src/vv_game_mechanics_chances_vv2.py",
    "src/vv_game_mechanics_chances_vv3.py",
    "src/vv_game_mechanics_chances_vv4.py",
    "src/vv_game_mechanics_chances_vv5.py",
    "src/vv_game_mechanics_catchup.py",
    "src/vv_game_mechanics_carried.py",
    "src/vv_game_mechanics_training.py",
    "src/vv_game_mechanics_villagers.py",
    "src/vv_game_mechanics_counts.py",
    "src/vv_game_mechanics_events.py",
    "src/vv_game_mechanics_events_vv1.py",
    "src/vv_game_mechanics_events_vv2.py",
    "src/vv_game_mechanics_events_vv3.py",
    "src/vv_game_mechanics_events_vv4.py",
    "src/vv_game_mechanics_events_vv5.py",
    "src/vv_game_mechanics_faith_vv5.py",
    "src/vv_game_mechanics_items_vv1.py",
    "src/vv_game_mechanics_items_vv2.py",
    "src/vv_game_mechanics_items_vv3.py",
    "src/vv_game_mechanics_items_vv4.py",
    "src/vv_game_mechanics_items_vv5.py",
    "src/vv_game_mechanics_parity.py",
    # Stew Recipes (Tools tab): its window and the pages of The Lost Children, The Secret City, The Tree of Life.
    "src/vv_stew_recipes_window.py",
    "src/vv_stew_recipes.py",
    # Heathen Tribe (Tools tab): its window and the page of New Believers' Heathen camp.
    "src/vv5_heathen_tribe_window.py",
    "src/vv5_heathen_tribe.py",
    # Custom Island Event Library (Tools tab): its window, the branching event format with its checks, .cieg
    # compiler and chances, and the shipped examples its "New from The Aspiring Adventurer" / "New from The Cave
    # Explorers" / "New from The Cooking Contest" copy.
    "src/vv_cie_library_window.py",
    "src/vv_cie_graph.py",
    "data/cie_graphs/the_aspiring_adventurer.json",
    "data/cie_graphs/the_cave_explorers.json",
    "data/cie_graphs/the_cooking_contest.json",
    # ... the label widths its checks measure labels with, and each game's villager actions (version 6 effects).
    "data/cie_label_widths.json",
    "data/cie_actions.json",
    "data/cie_villager_names.json",      # each game's first-name lists (named strangers, cie-v6-binary.md 16)
    # Player Events (each game's Island Events section): the reader and compiler, its section, the content tagging
    # it shares with the collection, the shared lists, the format, the AI prompt and the owner's tone reference.
    "src/vv_player_events.py",
    "src/vv_player_events_ui.py",
    "src/vv_owner_layout.py",
    "data/player_events_likes_dislikes.json",
    "src/vv_event_content.py",
    "data/event_collection/shared_pools.json",
    "docs/player-events-format.md",
    "Player Events/AI Prompt.txt",
    "Player Events/Tone Reference.txt",
    "Player Events/Style Guide.txt",
    "Player Events/Event Themes.txt",
    "Player Events/Event Outcomes.txt",
    "Player Events/Example Events (S001-S020).txt",
    "src/vv_game_mechanics_hidden.py",
    "src/vv_game_mechanics_hidden_vv1.py",
    "src/vv_game_mechanics_hidden_vv2.py",
    "src/vv_game_mechanics_hidden_vv3.py",
    "src/vv_game_mechanics_hidden_vv4.py",
    "src/vv_game_mechanics_hidden_vv5.py",
    # Picture Studio (Tools tab): its window, the pure-Python image and PNG code, the save reading, and each
    # game's renderer (found by name).  No game art ships: the pictures come from the player's own game.
    "src/vv_picture_studio.py",
    "src/vv_unicode_font.py",
    "src/vv_picture_image.py",
    "src/vv_pictures_common.py",
    "src/vv_pictures_carried.py",
    "src/vv_pictures_skin.py",          # each tone's copy of a sheet, made as the Skin Tones patch makes it
    "src/vv_pictures_vv1.py",
    "src/vv_pictures_vv2.py",
    "src/vv_pictures_vv3.py",
    "src/vv_pictures_vv4.py",
    "src/vv_pictures_vv5.py",
    # Its Text tab: the games' font model, the tab, and the maker of missing glyphs.
    "src/vv_pictures_text.py",
    "src/vv_pictures_text_tab.py",
    "src/vv_glyph_maker.py",
    "docs/picture-studio.md",
    "docs/picture-studio-text.md",
    "docs/picture-studio-vv1.md",
    "docs/picture-studio-vv2.md",
    "docs/picture-studio-vv3.md",
    "docs/picture-studio-vv4.md",
    "docs/picture-studio-vv5.md",
    # Picture Studio's Everything tab: every picture each game ships, by category (each game's table found by
    # name), and the JPEG reader.  Still no game art: it is read from the player's own game.
    "src/vv_picture_studio_everything.py",
    "src/vv_pictures_assets.py",
    "src/vv_jpeg.py",
    "src/vv_assets_vv1.py",
    "src/vv_assets_vv2.py",
    "src/vv_assets_vv3.py",
    "src/vv_assets_vv4.py",
    "src/vv_assets_vv5.py",
    "docs/picture-studio-assets.md",
    "docs/picture-studio-assets-vv1.md",
    "docs/picture-studio-assets-vv2.md",
    "docs/picture-studio-assets-vv3.md",
    "docs/picture-studio-assets-vv4.md",
    "docs/picture-studio-assets-vv5.md",
    "src/vv_startup_questions.py",
    # The Family Tree Maker and the Village Matchmaker; the GUI imports the window, which
    # imports the rest (vv_tree_editor_tools is the editor's canvas tools).
    "src/vv_genealogy.py",
    "src/vv_family_tree.py",
    "src/vv_gdiplus.py",
    # Auto-colour family lines (the Family Tree Maker's window imports it).
    "src/vv_line_colours.py",
    "src/vv_villager_info.py",
    "src/vv_relationships.py",          # the Villager Info tab's Relationships
    "src/vv_genealogy_window.py",
    "src/vv_tree_editor_tools.py",
    "src/vv_last_names.py",
    "src/vv_number_names.py",
    "src/vv_cut_names.py",
    # Repair Saves & Logs' Fix grave information (the GUI imports it).
    "src/vv_graves.py",
    # Repair Saves & Logs' restore of titles a likes / dislikes change took away (the GUI imports it).
    "src/vv_lost_titles.py",
    # The Custom Titles file's reader and writer (version 3 and 2; v1.35.70).
    "src/vv_titles_file.py",
    # Repair Saves & Logs' Reset corrupted skill values (the GUI imports it).
    "src/vv_corrupt_skills.py",
    "src/vv_golden_child_revive.py",
    # Repair Saves & Logs' New Believers Catch up Heathen ages (the GUI imports it).
    "src/vv5_heathen_ages.py",
    # Repair Saves & Logs' The Lost Children totem rows: Give Esteemed Elders Totems Retroactively and Fix
    # Rare Villager Turning Into Totem (the GUI imports it).
    "src/vv_vv2_totems.py",
    "src/vv_vv2_totem_store.py",
    # Repair Saves & Logs' removal of a restarted tribe's villagers from the history, and the Family Tree
    # Maker's "Hide villagers not in the current save" (v1.35.73; the GUI and the tree import it).
    "src/vv_history_revision.py",
    # Repair Saves & Logs' Restore A New Home Parents (the GUI imports it).
    "src/vv1_parents_restore.py",
    # Repair Saves & Logs' Restore Heathen Masks (New Believers; the GUI imports it).
    "src/vv5_heathen_masks_restore.py",
    # Repair Saves & Logs' Add Heathens to a small tribe (New Believers; the GUI imports it).
    "src/vv5_heathen_top_up.py",
    # Repair Saves & Logs' Fix the Heathen puzzles (New Believers; the GUI imports it).
    "src/vv5_heathen_puzzles.py",
    # The save folder's folder and file names, old and new: the Family Tree Maker finds its edits and
    # writes its reports through it, and Repair Saves & Logs moves older builds' folders with it.
    "src/vv_save_layout.py",
    # Paths of any length in the save folders, and the copies kept before repairs (short names and
    # their index): Back Up Saves and every repair import them (the owner, 2026-11-20).
    "src/vv_long_paths.py",
    "src/vv_repair_copies.py",
    # The "?" guides beside every feature; the GUI imports the module, and
    # the module reads the data file.
    "src/vv_how_to_use.py",
    "data/how_to_use.json",
    # The picture kit (copied byte for byte from the Fish & Plant Tycoon Fix Patcher): the Picture tab's styles, the
    # AI 4K Filter's Strength and the "Sharp Picture.ini" text (the patcher and the GUI import styles).  Its Upscaled
    # Art modules (studio, upscaled_art, waifu2x, and __main__) are not used and do not ship (the owner, 2026-12-09: "cancel them").
    "src/picture_kit/__init__.py",
    "src/picture_kit/styles.py",
    # The Picture tab's live preview (kit v6, numpy optional: plain Python without it) and VV's hook for it, each
    # game's own Villager Details screen drawn from the player's game folder (read only).
    "src/picture_kit/filter_preview.py",
    "src/vv_picture_preview.py",
    "scripts/vvfp_consistency_check.py",
    # README links to it from the Check Saves & Logs / Repair Saves & Logs section.
    "docs/first-load-cross-check.md",
    # README links to it from the Custom Island Event's Villager Changes (v1.35.80).
    "docs/custom-island-event-villager-actions.md",
    "src/transparency.py",
    "src/expanded_atomic_writer.py",
    "src/vv5_full_heal.py",
    "src/vv5_individual_transactions.py",
    "scripts/build_vv1_origins_feature.py",
    "scripts/build_vv1_birth_control_page.py",
    "scripts/build_vv2_origins_feature.py",
    "scripts/build_village_wide_origins_features.py",
    "scripts/generate_transparency_docs.py",
    "scripts/build_vv5_task9_native_actions.py",
    "scripts/build_vv5_appearance_sheets.py",
    "scripts/build_vv5_task9_origins_dll.ps1",
    "native/vv5_task9_origins/vv5_task9_origins.c",
    "native/vv5_task9_origins/vv5_task9_origins.def",
    "native/vv5_task9_origins/vv5_task9_origins.rc",
    "native/vv5_task9_origins/appearance/head_m_young.bmp",
    "native/vv5_task9_origins/appearance/head_m_old.bmp",
    "native/vv5_task9_origins/appearance/head_f_young.bmp",
    "native/vv5_task9_origins/appearance/head_f_old.bmp",
    "native/vv5_task9_origins/appearance/body_m.bmp",
    "native/vv5_task9_origins/appearance/body_f.bmp",
    "native/vv5_task9_origins/appearance/mask_preview.bmp",
    # Fun-patch companion assets (asset-swap patches). Without these the
    # patcher cannot apply the "Optional Text Changes" (VV4) or "Guardians
    # of Isola" (VV5) fun patches, nor restore them on removal.
    # The manifest itself must ship too, or the patch never loads (the loader
    # reads data/vv4_text_changes.json) and it silently never appears.
    "data/vv4_text_changes.json",
    "assets/text-changes/vv4-sm.xml",
    "assets/text-changes/vv4-sm-base.xml",
    # VV4 Heathen-mask assets, pinned by data/vv4_origins_feature.json's
    # companion_files. The render atlas (exact hand-aligned mask art) is
    # SDL-blitted by the DLL onto the render-target surface; the isolated sheet
    # feeds the Change Appearance chooser preview. Both are ADDED files (no
    # stock atlas is swapped), so no restore halves are needed.
    "assets/vv4_masks/vvfp_mask_atlas.png",
    "assets/vv4_masks/vvfp_bighead_mask_atlas.png",
    "assets/vv4_masks/vvfp_mask_preview.png",
    "assets/vv4_masks/vv2_mask_preview.bmp",
    "data/guardians_of_isola/new/Assets/sm.xml",
    "data/guardians_of_isola/base/Assets/sm.xml",
    "data/guardians_of_isola/new/Images/BlinkyEyes.png",
    "data/guardians_of_isola/base/Images/BlinkyEyes.png",
    "data/guardians_of_isola/new/Images/BlinkyEyesSm.png",
    "data/guardians_of_isola/base/Images/BlinkyEyesSm.png",
    "data/guardians_of_isola/new/Images/BuildingTotemStrip.png",
    "data/guardians_of_isola/base/Images/BuildingTotemStrip.png",
    "data/guardians_of_isola/new/Images/ChildrensTotemStrip.png",
    "data/guardians_of_isola/base/Images/ChildrensTotemStrip.png",
    "data/guardians_of_isola/new/Images/FoodTotemStrip.png",
    "data/guardians_of_isola/base/Images/FoodTotemStrip.png",
    "data/guardians_of_isola/new/Images/MedicineTotemStrip.png",
    "data/guardians_of_isola/base/Images/MedicineTotemStrip.png",
    "data/guardians_of_isola/new/Images/RainbowTotemStrip.png",
    "data/guardians_of_isola/base/Images/RainbowTotemStrip.png",
    "data/guardians_of_isola/new/Images/ResearchTotemStrip.png",
    "data/guardians_of_isola/base/Images/ResearchTotemStrip.png",
    "data/guardians_of_isola/new/Images/blinkEyesMaskStrip.png",
    "data/guardians_of_isola/base/Images/blinkEyesMaskStrip.png",
    "data/guardians_of_isola/new/Images/blinkEyesMaskStripSm.png",
    "data/guardians_of_isola/base/Images/blinkEyesMaskStripSm.png",
    "data/guardians_of_isola/new/Images/idol_states.png",
    "data/guardians_of_isola/base/Images/idol_states.png",
    "data/guardians_of_isola/new/Images/mainmenu.jpg",
    "data/guardians_of_isola/base/Images/mainmenu.jpg",
    # VV1 "Visual Mods" fun patch (asset-swap) companion + base-restore images.
    "data/vv1_visual_mods/new/Images/garden_restored.png",
    "data/vv1_visual_mods/base/Images/garden_restored.png",
    "data/vv1_visual_mods/new/Images/lagoon_restored.jpg",
    "data/vv1_visual_mods/base/Images/lagoon_restored.jpg",
    "data/vv1_visual_mods/new/Images/MapX1Y2.jpg",
    "data/vv1_visual_mods/base/Images/MapX1Y2.jpg",
    "data/vv1_visual_mods/new/Images/MapX2Y1.jpg",
    "data/vv1_visual_mods/base/Images/MapX2Y1.jpg",
]
# The community translations accepted on GitHub, in the public folder translations/vv<N>/<name>.tsv (the
# accept workflows add them): every one ships and appears in the Translations window -- EXCEPT test files.  A
# shipped one must be listed clean, with its SHA-256, in translations/manifest.json, or the build stops
# (_assert_translations_in_manifest).
# The owner, 2026-11-02: "Only exclude TEST files": a file whose language name or credit starts with "(TEST)"
# stays in the repository (Download from GitHub... can fetch it) and is kept out of every release and payload.


def _public_translation_files() -> tuple[list[str], list[str]]:
    """(shipped, test files) of the public translations/ folder."""
    import sys as _sys
    _sys.path.insert(0, str(ROOT / "src"))
    import vv_translations as _vt
    shipped, tests = [], []
    for path in sorted((ROOT / "translations").glob("vv[1-5]/*.tsv")):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT).as_posix()
        (tests if _vt.is_test_translation(path) else shipped).append(relative)
    return shipped, tests


TRANSLATION_FILES, TEST_TRANSLATION_FILES = _public_translation_files()
FILES += TRANSLATION_FILES


def _files_under(folder: Path) -> list[str]:
    """Every file under `folder`, as sorted repository paths.  A link (junction or symbolic link) is never entered
    (src/vv_long_paths.py walk; rglob enters a junction), so nothing from outside the repository is shipped."""
    import vv_long_paths as lp
    return sorted(path.relative_to(ROOT).as_posix() for path in lp.walk(folder) if path.is_file())


# The Isola Grand Event Collection's compiled events, each game's manifest.txt and the credits
# (scripts/build_event_collection_features.py writes them; the five rows pin each one).
FILES += _files_under(ROOT / "assets" / "event_collection")

# Skin Tones: the owner's marking of the skin, every picture its manifest pins (white marks only; published with
# `scripts/skin_tone_sheets.py publish`; tests/test_skin_tone_owner_edits.py).  The patcher reads them when it makes
# each player's tone pictures (src/vv_skin_tone_art.py OWNER_EDITS), so a release without them would draw the
# automatic skin instead of the owner's.
FILES += sorted(f"assets/skin_tones/owner_edits/{name}" for name in json.loads(
    (ROOT / "assets" / "skin_tones" / "owner_edits" / "manifest.json").read_text(encoding="utf-8")))

# HD art (the HD renderer's pre-made 2x/4x art; docs/wip/hd-patcher-contract.md) is NOT in the patcher ZIP: the art of
# all five games is over 3 GB and GitHub takes no release file of 2 GiB or more (the owner, 2026-12-13: "e.g. GitHub
# release assets max 2 GB each: split per game").  Each game's committed assets/hd_art/<game>/<k>x (listing.json +
# PNGs, plus the BC3 .dds of each big environment picture, made from its PNG at build time: bc3/, not committed) is
# its own ZIP (hd_art_zips), named by src/vv_fun_patcher.py sharp_picture_hd_art_zip -- the name the patcher tells a
# player to download -- whose paths are the patcher folder's own, so extracting it into the patcher's folder puts the
# art where the patcher reads it.  The patcher installs one scale beside "VVFP Sharp Picture.dll" when HD Graphics is
# chosen and its art is there.
sys.path.insert(0, str(ROOT / "src"))
import package_hd_art  # noqa: E402

HD_ART_ROOT = "assets/hd_art"
# A release file must be under 2 GiB (GitHub's limit); every ZIP this build makes is refused at 2,000,000,000 bytes or
# more, and a game's art is planned to stay at or under HD_ART_ZIP_PLAN bytes (its files' own sizes) so it is never
# near the limit.  A game whose 2x and 4x together are over that goes in SHARP_PICTURE_HD_ART_BY_SCALE (one ZIP a scale).
RELEASE_ASSET_LIMIT = 2_000_000_000
HD_ART_ZIP_PLAN = 1_900_000_000
# The BC3 copies need numpy to make (the build PC has it; CI does not).  With numpy main() makes them, once (a copy
# already made from the same PNG is kept), and the art ZIPs ship them (the renderer's hd_art.h loads a .dds as it is:
# a quarter of the GPU memory of the PNG); without it the art ZIPs ship the PNGs alone and the patcher installs the PNG
# for those pictures too (more GPU memory, the same picture).
try:
    import numpy  # noqa: F401
    HD_ART_BC3 = True
except ImportError:
    HD_ART_BC3 = False


def hd_art_folders() -> list[Path]:
    return sorted(listing.parent for listing in (ROOT / HD_ART_ROOT).glob("*/*x/listing.json"))


def hd_art_zips() -> dict[str, list[str]]:
    """{the art ZIP's name: the files it holds (relative to the patcher's folder)}, one ZIP a game (a scale for a
    game in SHARP_PICTURE_HD_ART_BY_SCALE)."""
    import vv_fun_patcher as patcher
    zips: dict[str, list[str]] = {}
    for art in hd_art_folders():
        game, scale = art.parent.name, int(art.name[:-1])
        files = [path.relative_to(ROOT).as_posix() for path in package_hd_art.shipped_files(art)
                 if HD_ART_BC3 or path.suffix != ".dds"]
        zips.setdefault(patcher.sharp_picture_hd_art_zip(game, scale), []).extend(files)
    return {name: sorted(files) for name, files in sorted(zips.items())}


def _assert_hd_art_zips_planned(zips: dict[str, list[str]]) -> None:
    """Each art ZIP's files add up to at most HD_ART_ZIP_PLAN bytes (PNGs do not shrink in a ZIP), so the ZIP is
    under the limit; refused before anything is written otherwise."""
    for name, files in zips.items():
        size = sum((ROOT / relative).stat().st_size for relative in files)
        if size > HD_ART_ZIP_PLAN:
            raise RuntimeError(
                f"{name}: its files are {size:,} bytes, over the {HD_ART_ZIP_PLAN:,} planned for one release file "
                f"(GitHub refuses one of 2 GiB or more). Put its game in SHARP_PICTURE_HD_ART_BY_SCALE "
                f"(src/vv_fun_patcher.py) so each scale is its own ZIP.")


def _assert_release_asset_size(path: Path) -> int:
    """A release file under RELEASE_ASSET_LIMIT bytes; returns its size."""
    size = path.stat().st_size
    if size >= RELEASE_ASSET_LIMIT:
        raise RuntimeError(f"{path.name} is {size:,} bytes; a release file must be under {RELEASE_ASSET_LIMIT:,} "
                           f"(GitHub refuses one of 2 GiB or more)")
    return size


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest().upper()

def _assert_translations_valid(files: list[str]) -> None:
    """Every shipped translation reads, is for the game its folder names, holds no email address and is not a
    test file."""
    import sys as _sys
    _sys.path.insert(0, str(ROOT / "src"))
    import vv_translation_format as _fmt
    import vv_translations as _vt
    for relative in files:
        path = ROOT / relative
        tf = _fmt.read_file(path)
        game = _vt.TITLES[int(Path(relative).parent.name[2:])]
        problems = _fmt.check_info(tf, game)
        report = _fmt.validate(tf, game_title=game)
        problems += report.file_errors
        if _vt.is_test_translation(path):
            problems.append("a (TEST) file never ships")
        if problems:
            raise RuntimeError(f"{relative}: " + "; ".join(problems))


def _assert_translations_in_manifest(files: list[str]) -> None:
    """Every shipped translation is one translations/manifest.json lists as scanned clean, with the SHA-256 of
    the exact bytes that ship.  translation-record.yml leaves a file VirusTotal flagged, or never scanned, out of
    the manifest, and Download from GitHub... never offers it (src/vv_translations_github.py); the release refuses
    it too, by the same rules (listed_clean, sha256_matches), naming every such file."""
    if not files:
        return
    import sys as _sys
    _sys.path.insert(0, str(ROOT / "src"))
    import vv_translations_github as _gh
    manifest = ROOT / "translations" / "manifest.json"
    try:
        listed = _gh.manifest_files(json.loads(manifest.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        raise RuntimeError(f"translations/manifest.json could not be read ({error}), so no public translation "
                           "can ship: " + ", ".join(files)) from None
    problems = []
    for relative in files:
        key = relative.removeprefix("translations/")
        entry = listed.get(key)
        if entry is None:
            problems.append(f"{relative} (not listed)")
        elif not _gh.listed_clean(entry):
            verdict = entry.get("verdict") if isinstance(entry, dict) else None
            problems.append(f"{relative} (listed as {verdict!r}, not clean)" if verdict != "clean"
                            else f"{relative} (listed clean with no SHA-256)")
        elif not _gh.sha256_matches((ROOT / relative).read_bytes(), entry["sha256"]):
            problems.append(f"{relative} (its SHA-256 is not the one listed)")
    if problems:
        raise RuntimeError(
            "only translations that translations/manifest.json lists as clean, with a matching SHA-256, can ship; "
            "commit the manifest from translation-record.yml's translation-manifest download (a file it leaves "
            "out must be removed) and build again: " + "; ".join(problems))


def _assert_no_test_translations(members: list[str]) -> None:
    """No (TEST) translation is in a release archive."""
    tests = {m.casefold() for m in TEST_TRANSLATION_FILES}
    shipped = [m for m in members if m.replace("\\", "/").casefold() in tests]
    if shipped:
        raise RuntimeError("a (TEST) translation must never ship: " + ", ".join(shipped))


def _assert_no_executable_members(members: list[str]) -> None:
    """Reject executable members before or after assembling the source ZIP."""
    executable_members = [
        member for member in members if member.casefold().endswith(".exe")
    ]
    if executable_members:
        raise RuntimeError(
            "source release archive cannot contain executable members: "
            + ", ".join(executable_members)
        )


SOURCE_NAME = f"Virtual-Villagers-Fun-Patcher-{VERSION}-source.zip"


def _refuse_dirty_tree() -> bool:
    """Raise if a tracked file has uncommitted changes; False if git is absent.

    Both archives depend on this: ``main`` calls it BEFORE writing anything,
    because the patcher ZIP is packed from the working tree. It used to be
    checked only inside ``_build_source_archive``, which ``main`` reaches after
    it has already published the patcher ZIP under its final release name --
    so a dirty tree exited 1 with "refusing to build" while leaving behind a
    release ZIP full of the uncommitted content, which reads as a valid
    artifact.

    Returns True when git reported a clean tree and False when git could not
    be asked (no source archive is possible then, and the patcher ZIP is still
    built, as before).
    """
    try:
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return False
    if dirty:
        raise RuntimeError(
            "refusing to build the release from a dirty tree -- the patcher "
            "archive is built from the working tree and the source archive from HEAD, so they "
            "would not match. Commit or stash first:\n" + dirty
        )
    return True


def _build_source_archive() -> dict | None:
    """Write the full tracked source tree beside the release archive.

    GitHub attaches "Source code (zip/tar.gz)" to a release automatically, but
    only once the tag exists -- a DRAFT release reports ``zipball_url: null``,
    so a draft handed to a playtester carries no source at all. Building it here
    means the source ships with every release regardless of draft state, from
    the exact commit the binaries were built from.

    ``git archive HEAD`` is used rather than walking the working tree, so the
    archive contains what is COMMITTED and nothing else: no build outputs, no
    scratch files, and none of the gitignored ``research/`` stock executables.
    The files force-added under ``research/`` (the mask and skin source art) are
    tracked, so they are included -- they are inputs the patcher's own build
    needs, not third-party binaries.

    A DIRTY tree is refused outright, because the two archives are built from
    different snapshots: ``main`` packs ``FILES`` out of the WORKING TREE while
    this packs HEAD. With an uncommitted tracked change the shipped source would
    not be the shipped binaries' source, and the sharpest case is the one this
    whole feature exists to prevent -- an uncommitted ``PATCHER_VERSION`` bump
    yields a patcher ZIP named for the new version beside a source ZIP whose
    contents are still the old one. Review caught this on #264.

    Only tracked files are consulted (``--untracked-files=no``): untracked
    scratch is invisible to both archives, so it cannot cause a mismatch and
    must not block a release.

    Returns None when git is unavailable rather than failing the release: the
    patcher archive is the deliverable, and a missing source zip should not
    block it.
    """
    if not _refuse_dirty_tree():
        return None
    target = OUTPUTS / SOURCE_NAME
    temp = OUTPUTS / (SOURCE_NAME + ".tmp")
    temp.unlink(missing_ok=True)
    try:
        subprocess.run(
            ["git", "archive", "--format=zip",
             f"--prefix=Virtual-Villagers-Fun-Patcher-{VERSION}-source/",
             "-o", str(temp), "HEAD", "--", ".",
             # the HD art is over 3 GB: it is in the art ZIPs (hd_art_zips), not here
             f":(exclude){HD_ART_ROOT}",
             *(f":(exclude){relative}" for relative in TEST_TRANSLATION_FILES)],
            cwd=ROOT, check=True, capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError):
        temp.unlink(missing_ok=True)
        return None
    # Validate the TEMP file and only then publish it under the release name.
    # Checking after the replace defeated the gate it exists for: an archive
    # containing a prohibited executable would already be sitting in outputs/
    # under its final release filename when the assert raised, where it reads
    # as a valid artifact. Review caught this on #264. The temp file is removed
    # on rejection so a failed build leaves nothing behind at all.
    try:
        with zipfile.ZipFile(temp) as archive:
            members = archive.namelist()
            # The stock game executables must never ship. They live under the
            # gitignored research/ tree, so a committed-only archive cannot
            # contain them -- but assert it rather than trusting the ignore
            # rule to stay correct.
            _assert_no_executable_members(members)
            _assert_no_test_translations(
                [m.split("/", 1)[1] if "/" in m else m for m in members])
            bad = archive.testzip()
            if bad:
                raise RuntimeError(f"source archive CRC failure: {bad}")
        _assert_release_asset_size(temp)
    except Exception:
        temp.unlink(missing_ok=True)
        # A rejected build must not leave an EARLIER build's archive sitting
        # under the release filename either. It would read as this build's
        # source while corresponding to different code -- the same "looks like a
        # valid artifact" failure the ordering fix above addresses, one build
        # removed.
        target.unlink(missing_ok=True)
        raise
    temp.replace(target)
    return {
        "file": target.name,
        "size": target.stat().st_size,
        "sha256": _sha256(target),
        "entries": len(members),
    }


def _assert_picture_defaults() -> None:
    """The packaged patcher's Sharp Full Screen Picture (AI 4K Filter) defaults (the owner, 2026-12-09: "turn it on at
    50% strength in owners defaults"): Owner's Defaults ticks the row in all five games with the AI 4K Filter at
    Strength 50; Default Patches leaves it off (Strength 50 for when it is ticked); Big Game Window on in both."""
    import ast
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    try:
        import vv_fun_patcher as patcher
        import vv_fun_patcher_gui as gui
    finally:
        sys.path.remove(str(ROOT / "src"))
    problems = []
    for game in range(1, 6):
        row = f"vv{game}_sharp_picture"
        if gui.default_fun_patch_selection(row):
            problems.append(f"{row} is ticked by Default Patches")
        if not gui.owners_default_fun_patch_selection(row):
            problems.append(f"{row} is not ticked by Owner's Defaults")
    for game in range(1, 5):
        row = f"vv{game}_big_window"
        if not (gui.default_fun_patch_selection(row) and gui.owners_default_fun_patch_selection(row)):
            problems.append(f"{row} is not ticked by Default Patches and Owner's Defaults")
    if (patcher.SHARP_PICTURE_STYLE_DEFAULT, patcher.SHARP_PICTURE_STRENGTH_DEFAULT) != ("ai-4k", 50):
        problems.append("the AI 4K Filter at Strength 50 is not the default style")
    # both buttons put every game back to the default style and Strength (the AI 4K Filter, 50)
    source = Path(gui.__file__).read_text(encoding="utf-8")     # the module checked above
    methods = {node.name: ast.get_source_segment(source, node) for node in ast.walk(ast.parse(source))
               if isinstance(node, ast.FunctionDef)}
    for method in ("_default_fun_patches", "_owners_default_fun_patches"):
        body = methods.get(method) or ""
        for call in ("App._set_picture_styles(self, {})", "App._set_picture_strengths(self, {})"):
            if call not in body:
                problems.append(f"{method} does not call {call}")
    # the Upscaling tab's Picture size (the owner, 2026-12-12: "i want stretch to screen off in owners defaults"):
    # Stretch to Screen off in Default Patches, Select All and Owner's Defaults
    for method, call in (("_default_fun_patches", "App._set_upscaling_fits(self, {})"),
                         ("_select_all_fun_patches", "App._set_upscaling_fits(self, {})"),
                         ("_owners_default_fun_patches",
                          "App._set_upscaling_fits(self, {})")):
        if call not in (methods.get(method) or ""):
            problems.append(f"{method} does not call {call}")
    expected = (b"; Written by the patcher for Sharp Full Screen Picture (the Upscaling tab).\r\n[Sharp Picture]\r\n"
                b"Style=ai-4k\r\nStretch=0\r\nStrength=50\r\n")
    if patcher.picture_styles.ini_text(patcher.SHARP_PICTURE_STYLE_DEFAULT, False,
                                       patcher.SHARP_PICTURE_STRENGTH_DEFAULT) != expected:
        problems.append("the default Sharp Picture.ini is not Style=ai-4k, Strength=50")
    if problems:
        raise RuntimeError("Sharp Full Screen Picture defaults: " + "; ".join(problems))


def _assert_no_hd_art(members: list[str]) -> None:
    """The patcher ZIP holds no HD art (it is in the art ZIPs)."""
    art = [m for m in members if m.replace("\\", "/").casefold().startswith(HD_ART_ROOT + "/")]
    if art:
        raise RuntimeError(f"the patcher ZIP must not hold HD art ({len(art)} files, e.g. {art[0]}): it ships in the "
                           f"HD art ZIPs")


def _write_zip(target: Path, files: list[str], level: int) -> dict:
    """`files` (relative to ROOT, at the same paths) into the ZIP `target`, through a temp file that is checked --
    every member, nothing else, CRCs, no executable, no (TEST) translation, under the release file limit -- and only
    then put in place.  A PNG or .dds is stored (deflating it gains next to nothing).  Returns its name, size and
    SHA-256."""
    temp = target.with_name(target.name + ".tmp")
    temp.unlink(missing_ok=True)
    try:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=level) as archive:
            for relative in files:
                stored = Path(relative).suffix.lower() in (".png", ".dds")
                archive.write(ROOT / relative, relative,
                              compress_type=zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(temp) as archive:
            members = archive.namelist()
            _assert_no_executable_members(members)
            _assert_no_test_translations(members)
            if sorted(members) != sorted(files):
                raise RuntimeError(f"{target.name}: release archive manifest mismatch")
            bad = archive.testzip()
            if bad:
                raise RuntimeError(f"{target.name}: release archive CRC failure: {bad}")
        size = _assert_release_asset_size(temp)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    temp.replace(target)
    return {"file": target.name, "size": size, "sha256": _sha256(target)}


def main() -> int:
    _assert_no_executable_members(FILES)
    _assert_no_hd_art(FILES)
    _assert_picture_defaults()
    _assert_translations_valid(TRANSLATION_FILES)
    _assert_translations_in_manifest(TRANSLATION_FILES)
    _assert_no_test_translations(FILES)
    # Refuse a dirty tree before anything is written: see _refuse_dirty_tree.
    _refuse_dirty_tree()
    if HD_ART_BC3:
        for art in hd_art_folders():
            package_hd_art.make_bc3(art)
    art_zips = hd_art_zips()
    _assert_hd_art_zips_planned(art_zips)
    OUTPUTS.mkdir(exist_ok=True)
    target = OUTPUTS / NAME
    # The manifest names this build's ZIPs; a failed build must not leave an
    # older one behind describing ZIPs that are no longer there.
    manifest_path = OUTPUTS / f"{target.stem}.manifest.json"
    art_targets = [OUTPUTS / name for name in art_zips]
    # Every ZIP is validated as a TEMP file and published only once it has
    # passed, as the source archive is; a rejected build removes every ZIP of
    # this release (and any earlier build still sitting under these names).
    try:
        manifest = _write_zip(target, FILES, 9)
        manifest["entries"] = FILES
        manifest["hd_art_archives"] = []
        for art_target, files in zip(art_targets, art_zips.values()):
            built = _write_zip(art_target, files, 9)
            manifest["hd_art_archives"].append({**built, "entries": files})
    except BaseException:
        for path in (target, manifest_path, *art_targets):
            path.unlink(missing_ok=True)
        raise
    try:
        source = _build_source_archive()
    except BaseException:
        # The tree was clean a moment ago; if it is not now, or the source
        # archive is rejected, do not leave the patcher ZIP looking released.
        for path in (target, manifest_path, *art_targets):
            path.unlink(missing_ok=True)
        raise
    if source is not None:
        manifest["source_archive"] = source
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="")
    # The release notes' list: every file to upload, its size and SHA-256 (the entries are in the manifest).
    print(json.dumps({key: value for key, value in manifest.items() if key != "entries"} | {
        "hd_art_archives": [{k: v for k, v in art.items() if k != "entries"} for art in manifest["hd_art_archives"]]},
        indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
