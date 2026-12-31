from __future__ import annotations

import json
import math
import os
import queue
import struct
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from transparency import PATCHER_VERSION
import patcher_files
import vv_answered_questions
import vv_backup_details_window
import vv_copy_slot_window
import vv_how_to_use
import vv_log_tools
import vv_log_additions
import vv_memory_needs
import vv_move_old_names
import vv_move_to_save_folders
import vv_shorten_names
import vv_last_names
import vv_cut_names
import vv_legacy_names
import vv_corrupt_skills
import vv_golden_child_revive
import vv5_heathen_ages
import vv5_heathen_top_up
import vv5_heathen_tribe_window
import vv5_heathen_puzzles
import vv_graves
import vv_history_revision
import vv_lost_titles
import vv1_parents_restore
import vv_number_names
import vv_reconcile
import vv_reconcile_view
import vv_save_backup
import vv_save_folder
import vv_save_folder_window
import vv_startup_questions
import vv_tribe_rename
import vv_tk_inbox
import vv_translations
import vv_translations_window
import vv_custom_stuff_window
import vv_vv2_totem_store
import vv_vv2_totems
import vv_village_scores
import vv_genealogy
import vv_genealogy_window
import vv_tree_editor_tools
import vv_game_mechanics_window
import vv_stew_recipes_window
import vv_skin_tones_window
import vv_cie_library_window
import vv_player_events_ui
import vv_picture_preview
import vv_picture_studio
import vv_patcher_icon
import vv_unicode_font
import vv_tool_fonts
from vv_tree_editor_tools import scrollable_frame
import scroll_both
from picture_kit import filter_preview
from picture_kit import styles as picture_styles
from vv_scrollbars import horizontal_bar, page_width, scroll_sideways, scrolled_listbox, shifted

# The main window's usual width. Its page needs no more than this (rows wrap or flow), so at it and
# wider there is no sideways bar; a window made narrower scrolls sideways (the owner, 2026-11-11).
DEFAULT_WINDOW_WIDTH = 940

# Link colours: the resting blue and the hover red.
LINK_COLOR = "#0645ad"
LINK_HOVER_COLOR = "#c5350b"

from vv_fun_patcher import (
    ALTERNATIVE_FUN_PATCH_IDS,
    TECH_COST_MULTIPLIER_DEFAULT,
    TECH_COST_MULTIPLIER_RANGE,
    MEAL_MULTIPLIER_DEFAULT,
    MEAL_MULTIPLIER_RANGE,
    SICKNESS_MULTIPLIER_DEFAULT,
    SICKNESS_MULTIPLIER_RANGE,
    LOUDER_FLUTES_MULTIPLIER_DEFAULT,
    LOUDER_FLUTES_MULTIPLIER_RANGE,
    ISLAND_FREQUENCY_MULTIPLIER_DEFAULT,
    ISLAND_FREQUENCY_MULTIPLIER_RANGE,
    PARTNER_CARRY_DEFAULT,
    PARTNER_CARRY_RANGE,
    EVENT_REPLACE_DEFAULT,
    EVENT_REPLACE_OWNERS_DEFAULT,
    EVENT_REPLACE_RANGE,
    set_event_replace_percent,
    MAX_DIVINE_ENERGY_DEFAULT,
    MAX_DIVINE_ENERGY_ID,
    MAX_DIVINE_ENERGY_OWNERS_DEFAULT,
    MAX_DIVINE_ENERGY_RANGE,
    set_max_divine_energy,
    RUNTIME_SLIDER_DEFAULT,
    RUNTIME_SLIDER_RANGE,
    RUNTIME_SLIDERS,
    UNICODE_FONT_DEFAULT_FACE,
    HEATHEN_ARRIVALS_DEFAULT,
    HEATHEN_ARRIVALS_OWNERS_DEFAULT,
    HEATHEN_ARRIVALS_RANGE,
    HEATHEN_BIRTHS_DEFAULT,
    HEATHEN_BIRTHS_RANGE,
    HEATHEN_EVOLUTION_ID,
    HEATHEN_SHOW_PERCENT_DEFAULT,
    HEATHEN_SHOW_PERCENT_RANGE,
    HEATHEN_CHANGE_DEFAULT,
    HEATHEN_CHANGE_RANGE,
    HEATHEN_ROOM_DEFAULT,
    HEATHEN_ROOM_RANGE,
    HEATHEN_TRIBE_MAX_DEFAULT,
    HEATHEN_TRIBE_MAX_OWNERS_DEFAULT,
    HEATHEN_TRIBE_MAX_RANGE,
    HEATHEN_BUSYNESS_CHOICES,
    HEATHEN_BUSYNESS_DEFAULT,
    migrated_fun_patch_ids,
    clear_patch_warnings,
    patch_warnings,
    set_heathen_evolution,
    set_sharp_picture_fit,
    set_sharp_picture_style,
    set_sharp_picture_strength,
    set_sharp_picture_hd,
    sharp_picture_hd_or_default,
    sharp_picture_hd_art_ready,
    SHARP_PICTURE_HD_GAMES,
    SHARP_PICTURE_HD_OWNERS_DEFAULT,
    sharp_picture_strength_or_default,
    SHARP_PICTURE_STRENGTH_DEFAULT,
    SHARP_PICTURE_STRENGTH_MAX,
    SHARP_PICTURE_STRENGTH_MIN,
    SHARP_PICTURE_STRENGTH_STEP,
    SHARP_PICTURE_STYLES,
    SHARP_PICTURE_STYLE_DEFAULT,
    SKIN_TONE_PREFERRED_DEFAULT,
    SKIN_TONE_RANDOM_DEFAULT,
    set_skin_tone_preferred,
    set_skin_tone_random_percent,
    SKIN_TONE_TWINS_DEFAULT,
    set_skin_tone_twins,
    conflict_ids,
    multiplier_text,
    parse_multiplier,
    set_louder_flutes_multiplier,
    set_island_frequency_multiplier,
    set_runtime_slider_multiplier,
    set_unicode_font_face,
    set_village_solidarity_strength,
    village_solidarity_strength,
    set_unicode_font_file,
    unicode_font_file,
    patch_requirement_text,
    unmet_needs_on_text,
    DEFAULT_PATCH_MODE,
    _validate_public_patch_mode,
    PatcherError,
    apply_all,
    apply_patch,
    dry_run,
    dry_run_all,
    get_patch_mode,
    get_patch_variant,
    identify,
    load_builds,
    load_public_fun_patches,
    load_patch_modes,
    population_figures,
    resolve_fun_patch_ids,
    validate_all_sources,
)

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / "patcher_local_settings.json"
# The setting beside Check Saves & Logs / Repair Saves & Logs (STARTUP_LOADER_CHECK_LOGS in
# vv_fun_patcher.py): on by default, remembered, written into every game the
# window creates from then on.
CHECK_LOGS_LABEL = (
    "Check logs automatically (games created from now on check each village "
    "silently and, only if something is wrong, ask Repair / Not now when you "
    "close the game)"
)
# The owner's Start Over disclaimer (v1.35.79), shown under each game's per-save folders line: Start
# Over is the one exception to "nothing is ever deleted" (native/shared/save_reset.c wipe_slot).
START_OVER_DISCLAIMER = (
    "Start Over wipes everything the Fun Patcher kept for that save: all its logs (the Village History "
    "too), all its data (ElderTotems.dat too) and its family tree files. It keeps Backups, Copies Made "
    "Before Repairs and exported family tree pictures. Other saves are not touched."
)

# The alternative of a pair of patches that can never be built together (each
# names the other in "conflicts"): the default and Select All tick the other
# one, so these stay off and every bulk selection builds. The Secret City's
# fruit trees: All Fruit Trees Refill at the Same Time is ticked, Fruit Trees
# Take Turns Refilling is not (Owner's Defaults picks the other way round,
# OWNERS_DEFAULT_OFF_FUN_PATCH_IDS).
ALTERNATIVE_OFF_FUN_PATCH_IDS = ALTERNATIVE_FUN_PATCH_IDS

# Patches the default selection leaves OFF.
#
# The owner's rule: the defaults select every patch except Learning Skills
# Never Fails and the other patches the owner named below, in all five games.
# The owner (2026-11-01): "Anything that costs (money tech points food etc)
# and anything that adds new content to the game (besides the stuff I
# explicitly mentioned to turn off) stays ON by default." Everything else is
# on, so this is a
# deny-list rather than an allow-list -- a new patch is included in the
# defaults automatically, which is what the "all patches on by default"
# requirement means, and only a patch named here is held back.
#
# Matched by exact id rather than by substring or display name, so a future
# patch whose name merely mentions learning is not excluded by accident.
# 0.1-10x Tech Cost, one row per game: only ever ticked by the player's own
# click on it (the owner, 2026-11-06: "7 should be default off for
# everything. players who want it must explicitly choose it.").
TECH_COST_MULTIPLIER_FUN_PATCH_IDS = ["vv%d_tech_cost_multiplier" % game for game in range(1, 6)]
# Classic VV Difficulty: drawn with a red title (the owner, 2026-11-07).
CLASSIC_DIFFICULTY_FUN_PATCH_IDS = ["vv4_classic_vv_difficulty", "vv5_classic_vv_difficulty"]
# Respecting the Legacy of Isola (New Believers): the five respectful patches in one row; its own colour, green.
LEGACY_OF_ISOLA_FUN_PATCH_ID = "vv5_respecting_the_legacy_of_isola"
HOVEL_MEMORIAL_ACTIONS_ID = "vv5_hovel_memorial_actions"
CLASSIC_DIFFICULTY_TITLE_COLOUR = "#c00000"
LEGACY_OF_ISOLA_TITLE_COLOUR = "#1e8a3c"
# The bundle rows whose title is drawn in a colour of its own: patch id -> (ttk style, colour).  Both colours read
# on a light and on a dark window.
TITLE_COLOURS = {
    **{patch_id: ("ClassicDifficulty.TCheckbutton", CLASSIC_DIFFICULTY_TITLE_COLOUR)
       for patch_id in CLASSIC_DIFFICULTY_FUN_PATCH_IDS},
    **{"vv%d_island_events_any_time" % game: ("ClassicDifficulty.TCheckbutton", CLASSIC_DIFFICULTY_TITLE_COLOUR)
       for game in range(1, 6)},
    LEGACY_OF_ISOLA_FUN_PATCH_ID: ("LegacyOfIsola.TCheckbutton", LEGACY_OF_ISOLA_TITLE_COLOUR),
}
# The island events' content controls (the owner, 2026-11-15; scripts/build_island_event_content_features.py):
# Content Notes is on in Owner's Defaults and off everywhere else; the 28 content filters are off
# everywhere, Owner's Defaults too.
ISLAND_EVENT_NOTES_IDS = ["vv%d_island_event_content_notes" % game for game in range(1, 6)]
# No Safeguards for Island Events (and Additional Events too) ("for masochists"; the owner, 2026-11-15): off everywhere, Owner's Defaults and Select All too.
ISLAND_EVENT_ANY_TIME_IDS = ["vv%d_island_events_any_time" % game for game in range(1, 6)]
ISLAND_EVENT_FILTER_IDS = ["vv%d_island_event_filter_f%02d" % (game, n) for game in range(1, 6) for n in range(1, 29)]
# Heathen Tribe Expansion and Evolution (New Believers, v1.35.101; the owner, 2026-11-25: "the heathen expansion =
# default on in owners defaults"): off by default and in Select All, on in Owner's Defaults.  It folds Heathen Tribe
# Ages, Dies and Has Children, All Heathens Leave Skeletons and Heathens can be selected in Island Events/Heathen-
# Exclusive Events (vv_fun_patcher.FOLDED_FUN_PATCH_IDS: a saved selection naming any of them ticks it).
HEATHEN_EVOLUTION_IDS = [HEATHEN_EVOLUTION_ID]
# Each game's Island Events section holds these rows (by the id after "vvN_"), in this order, and the filters below
# them; the main list leaves them out.
ISLAND_EVENT_SECTION_ROWS = ("more_island_events", "isola_grand_event_collection", "island_event_content_notes")
# "More Island Events and Creator" (the owner, 2026-11-16): one row per game for every added island event, its
# tick ticking (and unticking) these rows together; each keeps its own id, defaults and rules as a setting inside it,
# so saved settings and installed games need no migration.  The event creator and the partner-carry setting sit
# under it.
MIE_CREATOR_NAME = "More Island Events and Creator"
MIE_CREATOR_ROWS = ("more_island_events", "isola_grand_event_collection")
MIE_CREATOR_NOTE = (
    "Every island event the patcher adds, in one row: ticking it ticks More Island Events and the Isola Grand Event "
    "Collection below (each can still be unticked on its own). Needs Story / Cheat Upgrades and Scrolling Popups; "
    "ticking it ticks them. Owner's Defaults, Select All and Classic VV Difficulty tick the whole row. Its "
    "Settings... button holds the island event replacement chance, the content filters, the partner-carry setting, "
    "the Custom Island Event Library and Player Events.")
# The island event replacement chance's slider in that Settings window (_build_event_replace).
EVENT_REPLACE_LABEL = "Island event replacement chance (% of natural island events):"
# Each patch's own settings (the owner, 2026-11-19: "the patches should be the focus, any auxiliary settings go in
# separate button-hidden menus next to the respective patches"): a row with settings shows one "Settings..." button
# beside its "?", and the button opens a window of its own (held the Windows way, _hold) with that patch's sliders,
# filters and tools.  The settings keep their variables and their keys in the settings file.
PATCH_SETTINGS_BUTTON = "Settings..."
# Main-list rows with a Settings window, by the id after "vvN_": the App method that fills the window and the "?"
# guides in it (the More Island Events and Creator row has its own, _build_mie_creator).
PATCH_SETTINGS_ROWS = {
    "unicode_font": ("_fill_unicode_font_settings", ("unicode_font",)),
    # Heathen Tribe Expansion and Evolution (New Believers): its two sliders and two options.
    "heathen_tribe_evolution": ("_fill_heathen_evolution_settings",
                                ("heathen_tribe_births_multiplier", "heathen_arrivals_multiplier",
                                 "heathen_stop_after_last", "heathen_show_percent", "heathen_keep_blue",
                                 "heathen_fix_puzzles", "heathen_tribe_max",
                                 "heathen_room_kept", "heathen_change_multiplier", "heathen_busyness")),
    # (Sharp Full Screen Picture (AI 4K Filter) has no row here: its switch, fit, style and Strength are on the
    # Upscaling tab, the owner 2026-12-11.)
    # Skin Tones (The Secret City, The Tree of Life, New Believers): the preferred skin tone.
    "skin_tones": ("_fill_skin_tones_settings", ("skin_tone_preferred", "skin_tone_random", "skin_tone_twins",
                                                "skin_tones_everyone")),
}
# The Upscaling tab (the owner, 2026-12-08/09: the Fish & Plant Tycoon Fix Patcher's picture styles, "in a new
# patcher tab", "settings for each game"; 2026-12-11: "widescreen vs black bars fullscreen / hd art / 4k filter" all
# there, "size game to fit to screen (with/without black bars)" even with the filter off, and the settings ONLY there):
# each game's fit, the AI 4K Filter's switch (the row vvN_sharp_picture's tick; the row is not on the Patches tab),
# its style and Strength, a place for HD art, and the live preview.  Written as "Style=", "Stretch=" and "Strength="
# into "Sharp Picture.ini" (src/vv_fun_patcher.py _write_sharp_picture_choice).  The style words are the picture
# kit's (src/picture_kit/styles.py); the styles offered are SHARP_PICTURE_STYLES.
PICTURE_STYLES = tuple(style for style in picture_styles.STYLES if style[0] in SHARP_PICTURE_STYLES)
UPSCALING_TAB_INTRO = ("How each game's picture fills your window or screen, and how it is drawn. Each game has its "
                       "own settings. Patch again after a change.")
# Two choices, one or the other (the owner, 2026-12-12: "i want two settings mutually exclusive: Stretch to
# Screen, and off"; "i want stretch to screen off in owners defaults"): Off everywhere by default.  Off keeps the
# game's own shape -- the game as it is with the filter off (nothing installed), black bars at the sides with the
# filter on (Stretch=0); Stretch to Screen fills the screen with or without the filter (Stretch=1).
UPSCALING_FIT_LABEL = "Picture size:"
UPSCALING_FIT_OFF = "Off (the game keeps its own shape)"
UPSCALING_FIT_STRETCH = "Stretch to Screen"
# The choices (the settings key "upscaling_fits"): "off" or "stretch"; "stretch" ships the companion even with the
# filter off (in the kit's plain Pixel-Sharp style).
UPSCALING_FITS = (("off", UPSCALING_FIT_OFF), ("stretch", UPSCALING_FIT_STRETCH))
UPSCALING_FIT_KEYS = tuple(key for key, _label in UPSCALING_FITS)
UPSCALING_FILTER_LABEL = "AI 4K Filter (Sharp Full Screen Picture)"
UPSCALING_FILTER_NOTE = ("With the filter on, Off keeps the picture's shape with black bars at the sides; Stretch to "
                         "Screen fills the whole screen.")
UPSCALING_TEXTS = (UPSCALING_TAB_INTRO, UPSCALING_FIT_LABEL, UPSCALING_FIT_OFF, UPSCALING_FIT_STRETCH,
                   UPSCALING_FILTER_LABEL, UPSCALING_FILTER_NOTE)
UPSCALING_TEXT_NAMES = ("intro", "fit", "fit_off", "fit_stretch", "filter", "filter_note")
PICTURE_GAMES = (("vv1", "A New Home"), ("vv2", "The Lost Children"), ("vv3", "The Secret City"),
                 ("vv4", "The Tree of Life"), ("vv5", "New Believers"))
# The AI 4K Filter's Strength (the owner, 2026-12-09): a slider 0-100 in steps of 5 for each game, 50 unless moved
# (Default Patches and Owner's Defaults 50 too), on the Upscaling tab; written as
# "Strength=" into "Sharp Picture.ini" (src/vv_fun_patcher.py sharp_picture_ini_text).
SHARP_PICTURE_STRENGTH_LABEL = picture_styles.STRENGTH_LABEL
PICTURE_STRENGTH_WIDGET = "picture_strength"     # the Strength slider's Tk name (not a difficulty slider)


def saved_picture_styles(data: dict) -> dict[str, str]:
    """Each game's saved picture style; anything else (or none) is the default, the AI 4K Filter."""
    saved = data.get("picture_styles") if isinstance(data.get("picture_styles"), dict) else {}
    return {game: saved.get(game) if saved.get(game) in SHARP_PICTURE_STYLES else SHARP_PICTURE_STYLE_DEFAULT
            for game, _title in PICTURE_GAMES}


# HD art (the owner, 2026-12-11: Disabled / 2x / 4x; Owner's Defaults 4x; each game in SHARP_PICTURE_HD_GAMES): on the game's
# page of the tab, saved at once, written as "HDScale=" into "Sharp Picture.ini" with the art for that scale.
# The row is self-contained (build_picture_hd_row into any frame; its own settings key), so the Upscaling tab places
# it where it likes (docs/wip/hd-patcher-contract.md).
PICTURE_HD_SETTING_KEY = "picture_hd"
PICTURE_HD_LABEL = "HD Graphics:"
PICTURE_HD_CHOICES = ((0, "Disabled"), (2, "2x HD Graphics"), (4, "4x HD Graphics"))
PICTURE_HD_HELP = ("Draws the game on your graphics card with its art redrawn at 2x or 4x the detail (the same sizes "
                   "on screen, sharper art). Disabled: the original art, with the AI 4K Filter as set above. With HD "
                   "Graphics on, the AI 4K Filter works on top of the HD picture, with its style and Strength (at "
                   "Strength 0 it is Pixel-Sharp alone, with no filter). Owner's Defaults: 4x HD Graphics with the AI "
                   "4K Filter at Strength 50. If HD fails, the game uses the AI 4K Filter for the rest of that "
                   "session. HD keeps all of its art loaded when the graphics card has room for it; otherwise, "
                   "pictures not drawn lately are let go and loaded again when they are drawn. "
                   "**Use it with Fix Vanilla Bugs** (its full screen mouse fix puts clicks on the right spot of the "
                   "HD picture; without it, clicks in full screen or a bigger window land in the wrong place).")


# The HD art is in the patcher's own download: a scale whose art is not in the patcher's folder (a ZIP not extracted
# whole) is marked on its choice, and the row says what to do.  The choice can still be made (Owner's Defaults makes
# it); a patch then leaves HD off for that game and says so in its log.
PICTURE_HD_ART_MISSING = "(art missing)"
PICTURE_HD_MISSING = ("The HD art for this game is missing from this copy of the patcher, so a patch leaves HD Graphics "
                      "off for it (the game shows its own picture, with the AI 4K Filter if it is ticked). The art is "
                      "part of the patcher's ZIP and belongs in {folder} in the patcher's folder: extract the whole ZIP "
                      "again, and open the patcher from there.")


def picture_hd_missing_scales(game: str) -> list[int]:
    """The HD scales (2, 4) whose art `game` does not have in the patcher's folder."""
    return [scale for scale in (2, 4) if not sharp_picture_hd_art_ready(game, scale)]


def picture_hd_missing_text(game: str) -> str:
    """The row's note when some of `game`'s HD art is missing ("" when it is all there)."""
    if not picture_hd_missing_scales(game):
        return ""
    return gui_text(PICTURE_HD_MISSING).replace("{folder}", f"\"assets\\hd_art\\{game}\"")


def saved_picture_hd(data: dict) -> dict[str, int]:
    """Each HD game's saved HD art scale; anything else (or none) is 0, Disabled."""
    saved = data.get(PICTURE_HD_SETTING_KEY) if isinstance(data.get(PICTURE_HD_SETTING_KEY), dict) else {}
    return {game: sharp_picture_hd_or_default(saved.get(game)) for game in SHARP_PICTURE_HD_GAMES}


def build_picture_hd_row(parent, variable, on_change, game: str | None = None) -> ttk.Frame:
    """The HD Graphics choice (Disabled / 2x / 4x) for one game, packed into `parent`; `variable` is the game's
    tk.IntVar (0, 2 or 4); `on_change` runs after a click (saves the settings).  With `game`, a scale whose art is
    missing is marked, and a note says what to do."""
    row = ttk.Frame(parent)
    row.pack(fill="x", pady=(6, 0))
    line = ttk.Frame(row)
    line.pack(fill="x")
    ttk.Label(line, text=gui_text(PICTURE_HD_LABEL)).pack(side="left", padx=(0, 6))
    missing = picture_hd_missing_scales(game) if game is not None else []
    for value, label in PICTURE_HD_CHOICES:
        text = gui_text(label) + (" " + gui_text(PICTURE_HD_ART_MISSING) if value in missing else "")
        ttk.Radiobutton(line, text=text, value=value, variable=variable,
                        command=on_change).pack(side="left", padx=(0, 6))
    if missing:
        ttk.Label(row, text=picture_hd_missing_text(game), wraplength=560, justify="left").pack(
            anchor="w", fill="x", pady=(2, 0))
    # The dependency in **bold**, as in the patch descriptions (stated, not forced).
    bold_font = tkfont.nametofont("TkDefaultFont").copy()
    bold_font.configure(weight="bold")
    background = ttk.Style().lookup("TFrame", "background") or parent.winfo_toplevel().cget("background")
    help_text = RichDescription(row, gui_text(PICTURE_HD_HELP), 560, bold_font, tkfont.nametofont("TkDefaultFont"),
                                background)
    help_text.bold_font = bold_font   # kept alive with the widget
    help_text.pack(anchor="w", fill="x", pady=(2, 0))
    return row


def saved_picture_strengths(data: dict) -> dict[str, int]:
    """Each game's saved AI 4K Filter Strength; a missing or bad one is the default, 50."""
    saved = data.get("picture_strengths") if isinstance(data.get("picture_strengths"), dict) else {}
    return {game: sharp_picture_strength_or_default(saved.get(game)) for game, _title in PICTURE_GAMES}


def saved_upscaling_fits(data: dict, filter_on: dict[str, bool]) -> dict[str, str]:
    """Each game's saved fit ("off" or "stretch").  A settings file from before the Upscaling tab has only
    "sharp_picture_fit" (one fit, used while the filter row was ticked): a game whose filter is ticked takes it, every
    other game Off -- the same build as before.  An older "bars" (black bars) is Off, which keeps the picture's shape
    with the filter on; a bad value is Off."""
    saved = data.get("upscaling_fits")
    old = "stretch" if data.get("sharp_picture_fit") == "stretch" else "off"
    out = {}
    for game, _title in PICTURE_GAMES:
        if isinstance(saved, dict):
            fit = saved.get(game) if saved.get(game) in UPSCALING_FIT_KEYS else "off"
        else:
            fit = old if filter_on.get(game) else "off"
        out[game] = fit
    return out


def upscaling_companion_needed(filter_on: bool, fit: str, hd_scale: int = 0) -> bool:
    """Whether a game's build ships "VVFP Sharp Picture.dll": the AI 4K Filter on, Stretch to Screen, or HD art
    (the HD renderer's scale, 2 or 4; 0 off)."""
    return bool(filter_on) or fit == "stretch" or hd_scale > 0


def upscaling_style(filter_on: bool, chosen: str) -> str:
    """The style written for a game: the chosen one with the filter on, else the kit's plain Pixel-Sharp (the game's
    own pixels made big, for a fit without the filter)."""
    return chosen if filter_on else picture_styles.PIXEL_SHARP
# Rows whose Settings... button works only while the row is ticked (the owner, 2026-11-28, Skin Tones: "settings only
# while on"), by the id after "vvN_".
PATCH_SETTINGS_ONLY_WHEN_TICKED = frozenset({"skin_tones"})
# Skin Tones' Settings window (_fill_skin_tones_settings).
SKIN_TONE_SETTINGS_INTRO = (
    "Which skin tone randomly made villagers get: founders, arrivals, villagers made by events or cheats, and "
    "villagers already in a village with no tone and no known parents. Babies inherit from their parents unless "
    "Random inheritance is on. Patch again after a change.")
SKIN_TONE_PREFERRED_LABEL = "Preferred skin tone:"
SKIN_TONE_NO_PREFERENCE = "No preference"
SKIN_TONE_RANDOM_LABEL = "Random inheritance"
SKIN_TONE_RANDOM_CHANCE_LABEL = "Chance of random skin tone:"
SKIN_TONE_RANDOM_SLIDER_DEFAULT = 20      # the slider's place when the toggle is first turned on
SKIN_TONE_RANDOM_OWNERS_DEFAULT = 50      # The owner, 2026-12-04: "maybe for owners defaults there should be a 50:50 random:head inheritance chance." (every game, VV and VF)
SKIN_TONE_PREFERRED_OWNERS_DEFAULT = 0    # No preference: every tone about equally often (the owner, 2026-12-04: "roughly be equal across all skin tones including default")
# Twins and triplets (the same window; the owner, 2026-12-08: "twins and triplets can get either the same skin tone,
# inherit from parents or random skin tone!!! (PUT A SETTING IN SKIN TONE SETTINGS!!!!!!!!) FOR OWNERS DEFAULTS  EQUAL
# CHANCE OF ALL 3 OUTCOMES", then "OH AND PUT A SLIDER SO WE CAN ADJUST THE CHANCE OF EACH OUTCOME!!!!! 0-100"): three
# sliders, 0-100 in steps of 5; each multiple birth rolls one outcome for all its extra babies, slider / sum of the three.
SKIN_TONE_TWINS_LABEL = "Twins and triplets"
SKIN_TONE_TWINS_SLIDER_LABELS = ("Same tone", "Each inherits from the parents", "Each random")
SKIN_TONE_TWINS_KEYS = ("skin_tone_twins_same", "skin_tone_twins_inherit", "skin_tone_twins_random")
SKIN_TONE_TWINS_CHANCES = "Chance of each: {0}% / {1}% / {2}%"
SKIN_TONE_TWINS_ALL_ZERO = "All three are at 0, so every extra baby gets the first baby's tone (Same tone)."
SKIN_TONE_TWINS_STEP = 5
SKIN_TONE_TWINS_OWNERS_DEFAULT = (100, 100, 100)   # equal chance of all three (the owner, 2026-12-08)


SKIN_TONE_PREVIEW_MAKING = "Making the picture of the ten tones from your own game's pictures..."
SKIN_TONE_PREVIEW_CAPTION = "A woman and a man in each of the ten tones, made from your own game's pictures:"
SKIN_TONE_PREVIEW_NO_GAME = ("The picture of the ten tones is made from your own game's pictures: choose this game's "
                             "folder on the main page to see it here.")
SKIN_TONE_PREVIEW_FAILED = "The picture of the ten tones could not be made from this game's pictures."
# The words on the preview, sized in pixels (a negative Tk size) so two lines of a tone's name always fit the strip
# under the figures (vv_skin_tone_preview.LINE, LABEL_HEIGHT) whatever the Windows display scale.
SKIN_TONE_PREVIEW_FONT = ("Segoe UI", -11)


def skin_tones_preview_game(key: str) -> int | None:
    """The game whose Skin Tones row a "?" key is ("patch:vv4_skin_tones" -> 4), else None."""
    if key.startswith("patch:vv") and key.endswith("_skin_tones") and key[8:9].isdigit():
        return int(key[8])
    return None


def skin_tone_choice_values() -> list[int]:
    """The tone each Preferred skin tone choice keeps, in the box's order: 0 none, Default/Base Game (15), then the
    ten tones light to dark."""
    import vv_skin_tones
    return [0, vv_skin_tones.TONE_GAMES_OWN] + list(range(1, vv_skin_tones.TONE_COUNT + 1))


def skin_tone_choices() -> list[str]:
    """The Preferred skin tone box's choices, in skin_tone_choice_values()'s order."""
    import vv_skin_tones
    return [SKIN_TONE_NO_PREFERENCE] + [
        f"{vv_skin_tones.GAMES_OWN_NAME} (4 in 5)" if n == vv_skin_tones.TONE_GAMES_OWN
        else f"{n} - {vv_skin_tones.tone_name(n)} (4 in 5)" for n in skin_tone_choice_values()[1:]]


def saved_skin_tone_preferred(settings: dict) -> int:
    """The preferred skin tone a settings file holds: 0 (no preference), a tone 1..10 or 15; anything else is 0."""
    value = settings.get("skin_tone_preferred", SKIN_TONE_PREFERRED_DEFAULT) if isinstance(settings, dict) else 0
    return value if value in skin_tone_choice_values() and not isinstance(value, bool) else SKIN_TONE_PREFERRED_DEFAULT


def saved_skin_tone_random(settings: dict) -> tuple[bool, int]:
    """Random Inheritance as a settings file holds it: (on, chance 1..100)."""
    on = bool(settings.get("skin_tone_random_inheritance", False)) if isinstance(settings, dict) else False
    chance = settings.get("skin_tone_random_percent", SKIN_TONE_RANDOM_SLIDER_DEFAULT) if isinstance(settings, dict) \
        else SKIN_TONE_RANDOM_SLIDER_DEFAULT
    if isinstance(chance, bool) or not isinstance(chance, int) or not 1 <= chance <= 100:
        chance = SKIN_TONE_RANDOM_SLIDER_DEFAULT
    return on, chance


def snap_skin_tone_twins(value) -> int:
    """A Twins and triplets slider's place: the nearest step of 5 within 0..100."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0
    step = SKIN_TONE_TWINS_STEP
    return int(min(max(int(value / step + 0.5) * step, 0), 100))


def saved_skin_tone_twins(settings: dict) -> tuple[int, int, int]:
    """The Twins and triplets sliders as a settings file holds them: (same, inherit, random), each 0..100 in steps of
    5; a value missing or not one of those is that slider's default."""
    out = []
    for key, default in zip(SKIN_TONE_TWINS_KEYS, SKIN_TONE_TWINS_DEFAULT):
        value = settings.get(key, default) if isinstance(settings, dict) else default
        ok = not isinstance(value, bool) and isinstance(value, int) and 0 <= value <= 100 \
            and value % SKIN_TONE_TWINS_STEP == 0
        out.append(value if ok else default)
    return tuple(out)


def skin_tone_twins_chances_text(weights) -> str:
    """The line beside the Twins and triplets sliders: each outcome's chance, slider / sum of the three."""
    import vv_skin_tones
    return SKIN_TONE_TWINS_CHANCES.format(*vv_skin_tones.twins_percentages(*weights))
# Heathen Tribe Expansion and Evolution's Settings window (_fill_heathen_evolution_settings): its words, shown in the
# player's language (the template rows vvfp.gui/heathen_evolution.*, scripts/build_patch_text_inventory.py).
HEATHEN_SETTINGS_INTRO = (
    "One number each, used only while Heathen Tribe Expansion and Evolution is ticked. Patch again after a change. "
    "A growing camp makes The Last Heathen harder to reach, or impossible.")
HEATHEN_BIRTHS_LABEL = "0.1-10x Heathen Tribe Births:"
HEATHEN_ARRIVALS_TICK = "New Heathens arrive"
HEATHEN_ARRIVALS_LABEL = "0-10x New Heathen Arrivals:"
# The owner, 2026-12-05: "Default Patches: ON. Owner's Defaults: OFF." (a fresh install or a missing saved setting:
# ON).  Only new arrivals stop once The Last Heathen is solved; births go on.
HEATHEN_STOP_AFTER_LAST_LABEL = "Stop new Heathens arriving after The Last Heathen"
HEATHEN_SHOW_LABEL = "Show actions (% of an idle Heathen's choices):"
HEATHEN_KEEP_BLUE_LABEL = "Keep every new Heathen blue (no orange or red masks for arrivals and babies)"
# The owner, 2026-12-05: "a repair logs toggle fixes the heathen puzzles" -- ON in Owner's Defaults, OFF elsewhere:
# Repair Saves & Logs' "Fix the Heathen puzzles" row (src/vv5_heathen_puzzles.py) comes ticked while this is on.
HEATHEN_FIX_PUZZLES_LABEL = "Repair Saves & Logs fixes the Heathen puzzles (its row comes ticked)"
# The owner, 2026-11-28: the tribe's size, the room kept for believers and how often the tribe changes.
# The owner, 2026-12-11: Heathen babies are "independent of the population growth rules", so the tick only limits
# the size (unticked, babies still come, within the room kept for believers).
HEATHEN_TRIBE_TICK = "Limit the Heathen tribe's size (births and arrivals stop at it)"
HEATHEN_TRIBE_LABEL = "Heathen tribe size (most living Heathens):"
HEATHEN_ROOM_LABEL = "Room kept for believers (villager records always left free):"
HEATHEN_CHANGE_LABEL = "0.1-10x How Often the Tribe Changes:"
HEATHEN_BUSY_LABEL = "How busy the Heathens are:"
HEATHEN_BUSY_NAMES = ("Quiet", "Normal", "Lively")       # HEATHEN_BUSYNESS_CHOICES, in order
HEATHEN_SETTINGS_TEXTS = (HEATHEN_SETTINGS_INTRO, HEATHEN_BIRTHS_LABEL, HEATHEN_ARRIVALS_TICK, HEATHEN_ARRIVALS_LABEL,
                          HEATHEN_STOP_AFTER_LAST_LABEL, HEATHEN_SHOW_LABEL, HEATHEN_KEEP_BLUE_LABEL,
                          HEATHEN_FIX_PUZZLES_LABEL, HEATHEN_TRIBE_TICK, HEATHEN_TRIBE_LABEL,
                          HEATHEN_ROOM_LABEL, HEATHEN_CHANGE_LABEL, HEATHEN_BUSY_LABEL, *HEATHEN_BUSY_NAMES)
# No Safeguards for Island Events (and Additional Events too) sits under Classic VV Difficulty in the main list (the
# owner, 2026-11-15), with its title colour -- never ticked by it (off everywhere).
NO_SAFEGUARDS_TAIL = "island_events_any_time"


def place_after_classic(rows: list) -> list:
    """The game's main-list rows with No Safeguards moved right after Classic VV Difficulty (when the game has it;
    else it keeps its place by name)."""
    mine = [r for r in rows if r[0].id.endswith("_" + NO_SAFEGUARDS_TAIL)]
    if not mine:
        return rows
    rest = [r for r in rows if r not in mine]
    at = next((k for k, r in enumerate(rest) if r[0].id in CLASSIC_DIFFICULTY_FUN_PATCH_IDS), None)
    if at is None:
        return rows
    return rest[:at + 1] + mine + rest[at + 1:]
ISLAND_EVENT_FILTER_PREFIX = "island_event_filter_"


def island_event_section_kind(patch_id: str) -> str | None:
    """"row" for a row of the Island Events section, "filter" for a content filter, None for the main list."""
    tail = patch_id.split("_", 1)[1] if "_" in patch_id else patch_id
    if tail.startswith(ISLAND_EVENT_FILTER_PREFIX):
        return "filter"
    return "row" if tail in ISLAND_EVENT_SECTION_ROWS else None


# The red content advisories of the island-event rows (the owner, 2026-11-15, word for word), by the id after
# "vvN_", and the information note shown after them (not red).  Custom Island Events live in Story / Cheat Upgrades.
ISLAND_EVENT_ADVISORY_COLLECTION = (
    "CONTENT ADVISORY: These events include occasional illness, injury, grief, death, pregnancy loss and other "
    "difficult situations. Serious outcomes are rare and described without graphic detail. Some events involve "
    "difficult choices, uncertainty or lasting consequences. Ordinary village life, kindness and community remain "
    "central.")
ISLAND_EVENT_ADVISORY_MORE = (
    "Content advisory: Some events involve danger, disasters or difficult choices; outcomes are non-graphic.")
ISLAND_EVENT_ADVISORY_CUSTOM = (
    "Player-created events may contain sensitive subjects. Their content and outcomes depend on the creator; review "
    "custom events before enabling them.")
ISLAND_EVENT_ADVISORY_ANY_TIME = (
    "Events that can kill or make disappear more than 2 villagers in one ending can happen even in a small or new "
    "village.")
ISLAND_EVENT_ADVISORY_PICK = (
    "Warning: Pick Island Event and Custom Island Events ignore the island event safeguards (no more than 2 villagers "
    "killed or made to disappear below 61 villagers, rescue events, the opening events and a village in trouble). "
    "A picked or custom event can kill a villager, make one disappear or lose a pregnancy at any time.")
ISLAND_EVENT_INFO_NOTE = (
    "Original game events and their appearance rates remain unchanged. New events can take the place of natural "
    "island events (never rescue events or the two opening events). "
    "Includes original and expanded Isola stories; credits are retained where applicable. Optional content controls "
    "affect added events only.")
ISLAND_EVENT_ADVISORIES = {
    "isola_grand_event_collection": (ISLAND_EVENT_ADVISORY_COLLECTION, True),
    "more_island_events": (ISLAND_EVENT_ADVISORY_MORE, True),
    # Story / Cheat Upgrades holds Pick Island Event and Custom Island Events: the owner's two warnings (2026-11-15).
    "story_cheat_upgrades": (ISLAND_EVENT_ADVISORY_CUSTOM + "\n\n" + ISLAND_EVENT_ADVISORY_PICK, False),
    "island_events_any_time": (ISLAND_EVENT_ADVISORY_ANY_TIME, False),
}
ADVISORY_COLOUR = "#c00000"
# A big red warning at the very top of a row's description (the owner, 2026-11-15), by the id after "vvN_".
ISLAND_EVENT_BIG_WARNINGS = {
    "island_events_any_time": "Warning: with this patch on, the game may be unpredictable.",
}


def island_event_big_warning(patch_id: str) -> str | None:
    tail = patch_id.split("_", 1)[1] if "_" in patch_id else patch_id
    return ISLAND_EVENT_BIG_WARNINGS.get(tail)
# The filters never hide a kind of person (the owner, 2026-11-15).
ISLAND_EVENT_FILTERS_NOTE = (
    "Applied before the random draw picks an event: a filtered outcome is dropped where the event still makes sense, "
    "otherwise the event is skipped. Added events only; off everywhere, Owner's Defaults too. Filters never hide a "
    "kind of person (diversity, disability, identity, sex or gender changes, same-sex relationships, religion, "
    "romance in general, family forms, singlehood).")


def island_event_advisory(patch_id: str) -> tuple[str, bool] | None:
    """A row's red advisory and whether the information note follows it, or None."""
    tail = patch_id.split("_", 1)[1] if "_" in patch_id else patch_id
    return ISLAND_EVENT_ADVISORIES.get(tail)


# Fog of Doom Lets Red and Orange Heathens Listen and its modifier No Restrictions on Fog of Doom Conversions (New Believers).
FOG_LISTENING_ID = "vv5_fog_of_doom_every_heathen_listens"
FOG_NO_RESTRICTIONS_ID = "vv5_fog_of_doom_no_restrictions"
# Skin Tones (all five games).  The owner, 2026-11-28: OFF in the normal
# defaults (Default Patches), ON in Owner's Defaults; Select All leaves it off, as it leaves every Owner's-Defaults-
# only row.  SKIN_TONES_DEFAULT_ON is the one switch for the normal default.
SKIN_TONES_IDS = ["vv%d_skin_tones" % game for game in (1, 2, 3, 4, 5)]
SKIN_TONES_DEFAULT_ON = False
# Practicing Devotion Builds Faith and Divine Energy (New Believers).
DEVOTION_FAITH_ID = "vv5_devotion_builds_faith"
# Esteemed Elders in Every Game (A New Home, The Lost Children, The Tree of Life; the owner, 2026-11-22).
ESTEEMED_ELDERS_IDS = ["vv1_esteemed_elders", "vv2_esteemed_elders", "vv4_esteemed_elders", "vv5_esteemed_elders"]
# The Heathen aging rows kept separate (New Believers; the owner, 2026-11-22; the other two are folded into Heathen
# Tribe Expansion and Evolution since v1.35.101).
FORMER_VILLAGERS_AGE_ID = "vv5_former_villagers_keep_aging"
FORMER_SKELETONS_ID = "vv5_former_villager_heathens_leave_skeletons"
# Max Divine Energy Continues to Increase (New Believers; the owner, 2026-11-25).
DIVINE_ENERGY_CAP_ID = "vv5_max_divine_energy_increases"
# Adjustable Max Divine Energy (New Believers; the owner, 2026-12-12) is MAX_DIVINE_ENERGY_ID (vv_fun_patcher).
# Heathen Masks on the Shrine to the Ancestors and Masks on the Mausoleum's Graves (New Believers; the owner,
# 2026-12-07).
GRAVE_MASKS_IDS = ["vv5_shrine_grave_masks", "vv5_mausoleum_grave_masks"]
# Sharp Full Screen Picture (AI 4K Filter) (all five games; the owner, 2026-11-27: "off by default"; 2026-12-03: "in all
# games"; 2026-12-08: off in Owner's Defaults too, in every game).
SHARP_PICTURE_IDS = ["vv%d_sharp_picture" % game for game in (1, 2, 3, 4, 5)]
# No Racing or Jumping Contest (The Tree of Life, New Believers; the owner, 2026-12-07: "default off patches to disable
# Racing! and Jumping Contest! when two children are dropped on each other" and "that one is off in owners defaults").
NO_RACING_IDS = ["vv%d_no_racing_or_jumping_contest" % game for game in (4, 5)]
# The Restored Pain Totem Keeps Its Lightning (New Believers; the owner, 2026-12-30: "optional patch, cosmetic-only, off
# by default").
PAIN_TOTEM_ID = "vv5_pain_totem_lightning"
# Fraternal Twins and Triplets (all five games; the owner, 2026-12-30: "default on in owner's defaults only").
FRATERNAL_TWINS_IDS = ["vv%d_fraternal_twins" % game for game in range(1, 6)]
# What Owner's Defaults sets both sliders to (the owner, 2026-11-07: "set the sliders to 2x").
OWNERS_DEFAULT_SLIDER = 2

# The rows of the 0.1x-10x sliders (the owner, 2026-11-17; and 2026-11-25: 0.1-10x Weather Changes in The Secret
# City, The Tree of Life and New Believers, 0.1-10x Divine Energy Gain in New Believers), each in the games it has.
NEW_SLIDER_ROW_IDS = [f"vv{game}{slider.row_suffix}" for slider in RUNTIME_SLIDERS for game in slider.games]
# One-Time Collectibles Appear Again (The Secret City, The Tree of Life).
ONE_TIME_COLLECTIBLES_IDS = ["vv3_one_time_collectibles_again", "vv4_one_time_collectibles_again"]

DEFAULT_OFF_FUN_PATCH_IDS = frozenset(
    ["vv%d_learning_never_fails" % game for game in range(1, 6)]
    # The owner: VV1 Mushroom/Collectible Duplication Cheat (VV2-VV5) is a default-off patch.
    + ["vv%d_everyone_collects_like_vv1" % game for game in range(2, 6)]
    # The owner: Super-Secret Golden Mushroom (all five games) is default-off.
    + ["vv%d_super_secret_golden_mushroom" % game for game in range(1, 6)]
    # The owner: Manual Drop-Breeding overrides Birth Control (all five games)
    # is "Default-OFF. Owner's-Defaults ON."
    + ["vv%d_manual_drop_breeding_overrides_birth_control" % game for game in range(1, 6)]
    # Faith Loss is Doubled/Gains Halved (New Believers) makes the game harder:
    # a difficulty change, not content, so it is off by default (the owner,
    # 2026-11-06: "Default OFF"). Owner's Defaults ticks it, as it ticks every
    # default-off patch it does not name.
    + ["vv5_faith_loss_doubled_gains_halved"]
    # The owner: Food Gains are Flat, like VV1-3 (Harder Games) (The Tree of
    # Life, New Believers) is off by default and on in Owner's Defaults.
    + ["vv4_food_pays_like_earlier_games", "vv5_food_pays_like_earlier_games"]
    # The owner: Checked Skill Preferences are listed as Jobs on Graves (all
    # five games) is off by default and on in Owner's Defaults.
    + ["vv%d_preferred_job_graves" % game for game in range(1, 6)]
    # Story / Cheat Upgrades and Story / Cheat Upgrades cost Tech Points (all
    # five games) are NOT here: they are on by default (owner, 2026-11-01:
    # "Anything that costs (money tech points food etc) and anything that adds
    # new content to the game (besides the stuff I explicitly mentioned to turn
    # off) stays ON by default."). The cost patch is ticked with the upgrades
    # (COTICKED_FUN_PATCH_IDS), so the default selection never makes them free.
    # 256 Villagers (Experimental) is off by default: it moves the villager
    # table and changes the save format. Owner's Defaults ticks it (owner,
    # 2026-10-03); Select All does not (SELECT_ALL_OFF_FUN_PATCH_IDS).
    + ["vv3_population_256", "vv4_population_256", "vv5_population_256"]
    # 0.1-10x Tech Cost (all five games) makes the game super hard: the owner
    # (2026-11-06): "Default OFF", and "players who want it must explicitly
    # choose it" -- so Owner's Defaults and Select All leave it off too
    # (OWNERS_DEFAULT_OFF_FUN_PATCH_IDS, SELECT_ALL_OFF_FUN_PATCH_IDS).
    + TECH_COST_MULTIPLIER_FUN_PATCH_IDS
    + sorted(ALTERNATIVE_OFF_FUN_PATCH_IDS)
    # Science Collectibles Only Count When Complete (The Tree of Life, New
    # Believers): a difficulty change too, so off by default; Owner's Defaults
    # ticks it like every default-off patch it does not name.
    + ["vv4_science_collectibles_complete", "vv5_science_collectibles_complete"]
    # Hungrier Villagers (0.1-10x Meals) (all five games): a difficulty change,
    # off by default; Owner's Defaults ticks it like every default-off patch
    # it does not name.
    + ["vv%d_hungrier_villagers" % game for game in range(1, 6)]
    # Classic VV Difficulty (The Tree of Life, New Believers): ticks the
    # harder-game patches; off by default. The owner (2026-11-07): "have the
    # classic vv difficulty on default for owner's defaults! (set the sliders
    # to 2x." -- Owner's Defaults ticks it, which ticks its pieces (0.1-10x Tech
    # Cost included, there), and sets both sliders to 2.
    + CLASSIC_DIFFICULTY_FUN_PATCH_IDS
    # Collectible Spawn Timing works like VV1-3 (The Tree of Life): a
    # difficulty change in Classic VV Difficulty; Owner's Defaults ticks it.
    + ["vv4_collectible_spawn_like_vv3"]
    # Harder Fishing Unlock in VV4 (The Tree of Life, the owner 2026-11-08:
    # "Default ON in Owner's Defaults"), in Classic VV Difficulty.
    + ["vv4_harder_fishing_unlock"]
    # 0.1-10x Sickness (all five games) and Sickness works like VV1-3 (The Tree
    # of Life, New Believers; in Classic VV Difficulty): the owner
    # (2026-11-08): off by default, Owner's Defaults ticks both.
    + ["vv%d_sickness_multiplier" % game for game in range(1, 6)]
    + ["vv4_sickness_like_vv3", "vv5_sickness_like_vv3"]
    # Yellow Fruit Trees are No Longer Unlimited (The Tree of Life): a
    # difficulty change in Classic VV Difficulty, off by default (the owner,
    # 2026-11-08); Owner's Defaults ticks it.
    + ["vv4_yellow_fruit_trees_limited"]
    # All Fruit Trees Refill to Full (The Secret City; the owner, 2026-11-11): off by default, on in Owner's
    # Defaults, which ticks it like every default-off patch it does not name.
    + ["vv3_fruit_trees_refill_to_full"]
    # Yellow Breadfruit Refills Partially Every Time (The Tree of Life; the owner, 2026-11-11): off by default and
    # off in Owner's Defaults too (OWNERS_DEFAULT_OFF_FUN_PATCH_IDS).
    + ["vv4_yellow_fruit_refills_partially"]
    # Up to 99 Cutting Tools/Soap/Cloth (The Tree of Life; the owner, 2026-11-17): off by default, on in Owner's
    # Defaults.
    + ["vv4_up_to_99_supplies"]
    # Picked Up Collectibles Stay Collected When Dropped (all five games; the owner, 2026-11-12): off by default,
    # on in Owner's Defaults, which ticks it like every default-off patch it does not name.
    + ["vv%d_collectibles_stay_collected" % game for game in range(1, 6)]
    # Island Events Scale With Population (like The Lost Children) (A New Home, The Tree of Life, New Believers; the
    # owner, 2026-11-12): off by default, on in Owner's Defaults (and in Classic VV Difficulty).  Its alternative,
    # Island Events Scale With Stored Food and Tech Points, is off through ALTERNATIVE_OFF_FUN_PATCH_IDS and off in
    # Owner's Defaults too (OWNERS_DEFAULT_OFF_FUN_PATCH_IDS).
    + ["vv%d_island_events_scale_with_population" % game for game in (1, 4, 5)]
    # Scrolling Popups (all five games; the owner, 2026-11-12): off by default, on in
    # Owner's Defaults, which ticks it like every default-off patch it does not name; Classic VV Difficulty ticks it
    # for the Isola Grand Event Collection (the owner, 2026-11-16).
    + ["vv%d_scrolling_popups" % game for game in (1, 2, 3, 4, 5)]
    # The Aspiring Adventurer (all five games; the owner, 2026-11-12): a new island event, off by default, on in
    # Owner's Defaults (and in Classic VV Difficulty where a game has it).
    + ["vv%d_more_island_events" % game for game in range(1, 6)]
    # Isola Grand Event Collection (all five games): off by default; Owner's Defaults, Select All and Classic VV
    # Difficulty tick it with More Island Events -- the whole "More Island Events and Creator" row (the owner,
    # 2026-11-16).
    + ["vv%d_isola_grand_event_collection" % game for game in range(1, 6)]
    # The island events' content controls (the owner, 2026-11-15): Content Notes on in Owner's
    # Defaults only; the content filters off everywhere (OWNERS_DEFAULT_OFF_FUN_PATCH_IDS too).
    + ISLAND_EVENT_NOTES_IDS + ISLAND_EVENT_FILTER_IDS + ISLAND_EVENT_ANY_TIME_IDS
    # Heathen Tribe Expansion and Evolution (New Believers; the owner, 2026-11-25): off here and in Select All, on in
    # Owner's Defaults.
    + HEATHEN_EVOLUTION_IDS
    # Change Sex and Gender Presentation (all five games; the owner, 2026-11-15): every new option "ON in Owner's
    # Defaults and OFF everywhere else" -- off here and in Select All.
    + ["vv%d_gender_presentation" % game for game in range(1, 6)]
    # More Frequent Island Events (all five games; the owner, 2026-11-15: new v1.35.97 patches are on in Owner's
    # Defaults, off everywhere else) -- off here and in Select All.
    + ["vv%d_more_frequent_island_events" % game for game in range(1, 6)]
    # Its option The Golden Child May Be Born Female (50:50) (A New Home; the owner, 2026-11-16): "ON in Owner's
    # Defaults, off elsewhere".
    + ["vv1_golden_child_born_female"]
    # The 0.1x-10x sliders' rows (the owner, 2026-11-17; new v1.35.97 patches are on in Owner's Defaults, off
    # everywhere else) -- off here and in Select All.
    + NEW_SLIDER_ROW_IDS
    # One-Time Collectibles Appear Again (The Secret City, The Tree of Life; the owner, 2026-11-17): likewise.
    + ONE_TIME_COLLECTIBLES_IDS
    # Every Island Event Can Happen (A New Home, The Lost Children, The Secret City, New Believers; the owner,
    # 2026-11-17): off by default, on in Owner's Defaults, which ticks it like every default-off patch it does not
    # name.
    + ["vv%d_every_island_event_can_happen" % game for game in (1, 2, 3, 5)]
    # Village Solidarity (all five games; the owner, 2026-11-17): off by default and in Select All, on in Owner's
    # Defaults.
    + ["vv%d_village_solidarity" % game for game in range(1, 6)]
    # Birth Control (The Tree of Life, New Believers; new 2026-11-19) is NOT here: the owner (2026-11-19) wants it
    # on by default like A New Home to The Secret City's Birth Control rows, and ticked by Owner's Defaults and
    # Select All.
    # Memorial Actions Can Also Occur at the Heathen Hovel (New Believers; the owner, 2026-11-08): off by
    # default, on in Owner's Defaults and Select All.
    + [HOVEL_MEMORIAL_ACTIONS_ID]
    # Shrine to the Ancestors (New Believers; the owner, 2026-11-08): off by default, on in Owner's
    # Defaults and Select All.
    + ["vv5_respectful_hovel_cover"]
    # Heathens Keep Their Masks When Converted (New Believers): the owner
    # (2026-11-08): "default on in OWNERS DEFAULTS ONLY" -- off here; Owner's
    # Defaults ticks it, as it ticks every default-off patch it does not name.
    + ["vv5_heathens_keep_masks_when_converted"]
    # Fog of Doom Lets Red and Orange Heathens Listen (New Believers; the owner, 2026-11-19): a new option, so "ON in Owner's
    # Defaults and OFF everywhere else" -- off here and in Select All.  Its modifier No Restrictions on Fog of Doom
    # Conversions is off by default and in Select All, on in Owner's Defaults (the owner, 2026-11-20).
    + [FOG_LISTENING_ID, FOG_NO_RESTRICTIONS_ID]
    # Skin Tones: off in the normal defaults (the owner, 2026-11-28); SKIN_TONES_DEFAULT_ON flips it.
    + ([] if SKIN_TONES_DEFAULT_ON else SKIN_TONES_IDS)
    # Practicing Devotion Builds Faith and Divine Energy (New Believers; the owner, 2026-11-21): a new option that hands
    # the player Faith and Divine Energy, so off here; on in Owner's Defaults and, as a normal row, in Select All.
    + [DEVOTION_FAITH_ID]
    # Esteemed Elders in Every Game (the owner, 2026-11-22: "ON in Owner's Defaults, off otherwise"): off here and
    # in Select All.
    + ESTEEMED_ELDERS_IDS
    # The Heathen aging rows (New Believers; the owner, 2026-11-23): Former Villagers Keep Aging Among the Heathens
    # and Former Villagers Among the Heathens Leave Skeletons off by default and in Select All, on in Owner's
    # Defaults.  (Heathen Tribe Ages, Dies and Has Children and All Heathens Leave Skeletons are folded into Heathen
    # Tribe Expansion and Evolution since v1.35.101.)
    + [FORMER_VILLAGERS_AGE_ID, FORMER_SKELETONS_ID]
    # Revive Buried/Disappeared Villagers (all five games; the owner, 2026-11-22): off by default, "ON in Owner's Defaults"
    # (100,000 tech points while the story upgrades cost tech points); Owner's Defaults ticks it like every default-off patch it does not name.
    + ["vv%d_revive_from_graves" % game for game in range(1, 6)]
    # Max Divine Energy Continues to Increase (New Believers; the owner, 2026-11-25: "owners defaults on only for the
    # divine energy cap"): off here and in Select All, on in Owner's Defaults.
    + [DIVINE_ENERGY_CAP_ID]
    # Adjustable Max Divine Energy (New Believers; the owner, 2026-12-12: "for owner's defaults = 9999"): off here (the
    # normal game's 1,000) and in Select All, on in Owner's Defaults with its slider at 9,999.
    + [MAX_DIVINE_ENERGY_ID]
    # Heathen Masks on the Shrine to the Ancestors and Masks on the Mausoleum's Graves (New Believers; the owner,
    # 2026-12-07: "in owners defaults toggle heathen masks on for shrine to ancestors", and the Mausoleum's toggle
    # too): off here and in Select All, on in Owner's Defaults.
    + GRAVE_MASKS_IDS
    # Sharp Full Screen Picture (AI 4K Filter): off by default (the owner, 2026-11-27); on in Owner's Defaults at
    # Strength 50 (the owner, 2026-12-09); Select All ticks it too.
    + SHARP_PICTURE_IDS
    # No Racing or Jumping Contest (the owner, 2026-12-07: "default off"): off here and in Owner's Defaults.
    + NO_RACING_IDS
    # The Restored Pain Totem Keeps Its Lightning (the owner, 2026-12-30: "off by default"): the same.
    + [PAIN_TOTEM_ID]
    # Fraternal Twins and Triplets (the owner, 2026-12-30): off here, on in Owner's Defaults.
    + FRATERNAL_TWINS_IDS
    # Respecting the Legacy of Isola (New Believers): off by default, on in
    # Owner's Defaults and Select All (it ticks its five pieces there too).
    + [LEGACY_OF_ISOLA_FUN_PATCH_ID]
    # All Children Collect a Dropped-On Item (all five games; the owner, 2026-12-07: "new default off patch except in
    # owners defaults"): off here; Owner's Defaults ticks it, as every default-off row it does not name.
    + ["vv%d_all_children_collect" % game for game in range(1, 6)]
)

# Ticking the key ticks the value too (the value can still be unticked on its
# own).  The owner (2026-10-06): Story / Cheat Upgrades cost Tech Points
# "should be checked on if Story/Cheat upgrades is also on by default".
# Both are on by default since 2026-11-01 (DEFAULT_OFF_FUN_PATCH_IDS).
COTICKED_FUN_PATCH_IDS = {
    "vv%d_story_cheat_upgrades" % game: "vv%d_story_cheat_upgrades_cost_tech_points" % game
    for game in range(1, 6)
}

# Patches the Owner's Defaults button leaves OFF, by exact id.  Owner's
# Defaults ticks every other default-off patch; the one exception the owner
# named is Learning Skills Never Fails.  (2026-10-03: "please toggle ON in the
# Owner's Defaults: 256 experimental patches, Story events patches.")
OWNERS_DEFAULT_OFF_FUN_PATCH_IDS = frozenset(
    ["vv%d_learning_never_fails" % game for game in range(1, 6)]
    # The owner's own pick of the fruit-tree pair is the other way round: Fruit
    # Trees Take Turns Refilling on, All Fruit Trees Refill at the Same Time off.
    + ["vv3_fruit_trees_refill_together"]
    # The owner (2026-11-01): "For Owner's Defaults, I'd like to have the ingame fonts toggled on." --
    # Render Unicode with In-Game Fonts on, its alternative Use Unicode Font (overrides in-game fonts) off.
    + ["vv%d_unicode_font" % game for game in range(1, 6)]
    # 0.1-10x Tech Cost is NOT here: the owner (2026-11-07), after Classic VV
    # Difficulty ticked it in The Tree of Life and New Believers: "sure,
    # default them on in vv1-3 too!" -- Owner's Defaults ticks it in all five
    # games, with the slider at 2.
    # Story / Cheat Upgrades cost Tech Points: the owner (2026-11-07): "set
    # "story upgrades cost tech points" default off in owner's defaults too"
    # -- Story / Cheat Upgrades stays ticked there; its co-tick is skipped.
    + ["vv%d_story_cheat_upgrades_cost_tech_points" % game for game in range(1, 6)]
    # The owner (2026-11-08): Move the "Playing in the dirt" Spot is off by default, in Owner's Defaults and in
    # Select All; Puddle Play Moves to the Lake Shore (on everywhere) moves "Playing in the dirt" to the lake shore.
    + ["vv5_playing_in_the_dirt_spot"]
    # The owner (2026-11-11): Yellow Breadfruit Refills Partially Every Time is off in Owner's Defaults ("for parity
    # with the other games"; Owner's Defaults ticks All Fruit Trees Refill to Full in The Secret City instead).
    + ["vv4_yellow_fruit_refills_partially"]
    # The owner (2026-11-12): Island Events Scale With Stored Food and Tech Points is the alternative, off in
    # Owner's Defaults; Island Events Scale With Population (like The Lost Children) is ticked there instead.
    + ["vv%d_island_events_scale_with_stored_amounts" % game for game in (1, 4, 5)]
    # The owner (2026-11-15): the island events' content filters are off everywhere, Owner's Defaults too, and so is
    # No Safeguards for Island Events (and Additional Events too).
    + ISLAND_EVENT_FILTER_IDS + ISLAND_EVENT_ANY_TIME_IDS
    # (Heathen Tribe Expansion and Evolution is NOT here: the owner, 2026-11-25, "default on in owners defaults".  The
    # rows it folds, Heathen Tribe Ages, Dies and Has Children and All Heathens Leave Skeletons, were here.)
    # (No Restrictions on Fog of Doom Conversions is NOT here: the owner, 2026-11-20, turned it on in Owner's
    # Defaults; it stays off by default and in Select All.)
    # (Skin Tones is NOT here: the owner, 2026-11-28, turned it on in Owner's Defaults.)
    # No Racing or Jumping Contest (the owner, 2026-12-07: "that one is off in owners defaults").
    + NO_RACING_IDS
    # The Restored Pain Totem Keeps Its Lightning (the owner, 2026-12-30: "off by default").
    + [PAIN_TOTEM_ID]
    # (Sharp Full Screen Picture (AI 4K Filter) is NOT here: the owner, 2026-12-09, "turn it on at 50% strength in
    # owners defaults" -- ticked there with the AI 4K Filter at Strength 50; Big Game Window stays on too.)
)

# Patches even Select All Patches leaves OFF, by exact id.  The owner: Select
# All must not tick 256 Villagers (Experimental) -- it turns the build into a
# separate "- Modded 256" game with its own save folder and save format.
SELECT_ALL_OFF_FUN_PATCH_IDS = frozenset(
    ["vv3_population_256", "vv4_population_256", "vv5_population_256"]
    # The owner (2026-11-06): 0.1-10x Tech Cost is ticked only by its own row.
    + TECH_COST_MULTIPLIER_FUN_PATCH_IDS
    # Classic VV Difficulty would tick 0.1-10x Tech Cost through its dependencies.
    + CLASSIC_DIFFICULTY_FUN_PATCH_IDS
    # (The Isola Grand Event Collection is NOT here: the owner (2026-11-16), Select All ticks the whole "More Island
    # Events and Creator" row, the collection too.)
    # The island events' content controls (the owner, 2026-11-15): notes on in Owner's Defaults
    # only, the filters off everywhere.
    + ISLAND_EVENT_NOTES_IDS + ISLAND_EVENT_FILTER_IDS + ISLAND_EVENT_ANY_TIME_IDS
    # Heathen Tribe Expansion and Evolution: on in Owner's Defaults only (the owner, 2026-11-25).
    + HEATHEN_EVOLUTION_IDS
    # Change Sex and Gender Presentation: on in Owner's Defaults only (the owner, 2026-11-15).
    + ["vv%d_gender_presentation" % game for game in range(1, 6)]
    # More Frequent Island Events: on in Owner's Defaults only (the owner, 2026-11-15).
    + ["vv%d_more_frequent_island_events" % game for game in range(1, 6)]
    + ["vv1_golden_child_born_female"]
    # The 0.1x-10x sliders' rows: likewise (the owner, 2026-11-17).
    + NEW_SLIDER_ROW_IDS
    # One-Time Collectibles Appear Again: likewise (the owner, 2026-11-17).
    + ONE_TIME_COLLECTIBLES_IDS
    # Village Solidarity: on in Owner's Defaults only (the owner, 2026-11-17).
    + ["vv%d_village_solidarity" % game for game in range(1, 6)]
    # Fog of Doom Lets Red and Orange Heathens Listen and No Restrictions on Fog of Doom Conversions: on in Owner's
    # Defaults only (the owner, 2026-11-19 and 2026-11-20).
    + [FOG_LISTENING_ID, FOG_NO_RESTRICTIONS_ID]
    # Esteemed Elders in Every Game: on in Owner's Defaults only (the owner, 2026-11-22).
    + ESTEEMED_ELDERS_IDS
    # Skin Tones: on in Owner's Defaults only (the owner, 2026-11-28).
    + SKIN_TONES_IDS
    # The Heathen aging rows (New Believers): on in Owner's Defaults only (the owner, 2026-11-22).
    + [FORMER_VILLAGERS_AGE_ID, FORMER_SKELETONS_ID]
    # Max Divine Energy Continues to Increase: on in Owner's Defaults only (the owner, 2026-11-25).
    + [DIVINE_ENERGY_CAP_ID]
    # Adjustable Max Divine Energy: on in Owner's Defaults only, at 9,999 (the owner, 2026-12-12).
    + [MAX_DIVINE_ENERGY_ID]
    # Heathen Masks on the Shrine to the Ancestors and Masks on the Mausoleum's Graves: on in Owner's Defaults only
    # (the owner, 2026-12-07).
    + GRAVE_MASKS_IDS
    # Fraternal Twins and Triplets: on in Owner's Defaults only (the owner, 2026-12-31).
    + FRATERNAL_TWINS_IDS
    # (Memorial Actions Can Also Occur at the Heathen Hovel is NOT here: the owner (2026-11-08), "must be ticked
    # by Select All too" -- off in the normal defaults, on in Owner's Defaults and Select All.)
) | ALTERNATIVE_OFF_FUN_PATCH_IDS


# Pairs where ticking one unticks the other instead of greying it out (the owner, 2026-11-01: "Render
# Unicode with In-Game Fonts" and "Use Unicode Font (overrides in-game fonts)" are mutually exclusive, and
# selecting one unticks the other).
UNTICKING_CONFLICT_IDS = {}
for _game in range(1, 6):
    UNTICKING_CONFLICT_IDS["vv%d_unicode_text" % _game] = "vv%d_unicode_font" % _game
    UNTICKING_CONFLICT_IDS["vv%d_unicode_font" % _game] = "vv%d_unicode_text" % _game
del _game
# New Believers (the owner, 2026-11-08): Puddle Play Moves to the Lake Shore and Move the "Playing in the dirt" Spot
# both move "Playing in the dirt"; ticking one unticks the other.
UNTICKING_CONFLICT_IDS["vv5_puddles_by_the_lake"] = "vv5_playing_in_the_dirt_spot"
UNTICKING_CONFLICT_IDS["vv5_playing_in_the_dirt_spot"] = "vv5_puddles_by_the_lake"
# (New Believers' All Heathens Leave Skeletons and Former Villagers Among the Heathens Leave Skeletons unticked each
# other until v1.35.101 folded the first into Heathen Tribe Expansion and Evolution: that conflict is dropped.)

# A saved selection restored with both of such a pair ticked keeps the value and unticks the key.  Before
# 2026-11-08 Move the "Playing in the dirt" Spot and Puddle Play Moves to the Lake Shore were both on by default,
# so a selection saved then holds both; unticking-on-tick only acts on a new tick, and the patcher refuses to build
# the pair, so a restored selection prefers Puddle Play (the new default) and drops the dirt spot.
RESTORED_SELECTION_PREFERS = {"vv5_playing_in_the_dirt_spot": "vv5_puddles_by_the_lake"}


def restored_fun_selection(saved: list) -> list:
    """A saved patch list as the window restores it: a folded row's old id is the row that folds it
    (vv_fun_patcher.FOLDED_FUN_PATCH_IDS: Heathen Tribe Ages, Dies and Has Children, All Heathens Leave Skeletons and
    Heathens can be selected in Island Events/Heathen-Exclusive Events are Heathen Tribe Expansion and Evolution);
    then, of a pair in RESTORED_SELECTION_PREFERS that are both in it, only the preferred one stays."""
    saved = migrated_fun_patch_ids(item for item in saved if isinstance(item, str))
    ids = set(saved)
    return [patch_id for patch_id in saved
            if not (patch_id in RESTORED_SELECTION_PREFERS and RESTORED_SELECTION_PREFERS[patch_id] in ids)]


def conflict_blockers(patch_id: str, fun_patches, ticked) -> list[str]:
    """The names of the ticked patches that patch `patch_id` can never be built with (either one
    naming the other in "conflicts"); empty when it is ticked itself or nothing blocks it.  A pair in
    UNTICKING_CONFLICT_IDS never blocks: ticking one unticks the other."""
    if patch_id in ticked or patch_id in UNTICKING_CONFLICT_IDS:
        return []
    by_id = {patch.id: patch for patch in fun_patches}
    mine = set(conflict_ids(by_id[patch_id])) if patch_id in by_id else set()
    return [
        patch.name for patch in fun_patches
        if patch.id in ticked and (patch.id in mine or patch_id in conflict_ids(patch))
    ]


def refresh_conflict_rows(win) -> None:
    """Grey out every drawn patch row a ticked patch excludes, with the reason under it; a row
    no longer excluded is available again.  When both of a pair are ticked anyway (a saved
    selection, Patch Selection Settings) neither is greyed, so either can be unticked; the
    patcher refuses to build such a selection."""
    rows = getattr(win, "_conflict_rows", {})
    ticked = {patch.id for patch in win.fun_patches if win.fun_patch_vars[patch.id].get()}
    for patch_id, (button, reason) in list(rows.items()):
        try:
            if not button.winfo_exists():
                del rows[patch_id]
                continue
            blockers = conflict_blockers(patch_id, win.fun_patches, ticked)
            button.state(["disabled"] if blockers else ["!disabled"])
            if blockers:
                reason.configure(text=(
                    "Unavailable while " + " and ".join(f'"{name}"' for name in blockers)
                    + " is ticked: the two cannot be used together. Untick it to tick this one."))
                reason.grid()
            else:
                reason.configure(text="")
                reason.grid_remove()
        except tk.TclError:
            del rows[patch_id]


def saved_multiplier(settings: dict, key: str, multipliers, default):
    """A multiplier slider's number a settings file holds, kept within its range (0.1 to its maximum, to a tenth:
    the owner, 2026-11-17, every slider goes less as well as more): a saved number outside it is the nearest end (an
    old 0 or below is 0.1, an old 500 is 100), a missing one or anything not a number (text, true) the default."""
    value = settings.get(key, default) if isinstance(settings, dict) else None
    clamped = multipliers.clamp(value)
    return default if clamped is None else clamped


def saved_solidarity_strength(settings: dict) -> int | float:
    """Village Solidarity's strength the settings file keeps (0.1 to 10), else 1 (the normal strength)."""
    value = settings.get("village_solidarity_strength") if isinstance(settings, dict) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or vv_village_scores.strength_tenths(
            round(float(value), 1)) is None:
        return vv_village_scores.STRENGTH_DEFAULT
    return vv_village_scores.strength_number(round(float(value), 1))


def saved_tech_cost_multiplier(settings: dict):
    """The 0.1-10x Tech Cost multiplier a settings file holds (saved_multiplier; default 1)."""
    return saved_multiplier(settings, "tech_cost_multiplier", TECH_COST_MULTIPLIER_RANGE, TECH_COST_MULTIPLIER_DEFAULT)


def saved_partner_carry(settings: dict) -> int:
    """"A man may carry the baby by chance": the percent a settings file holds, 0 to 100, else the default 10."""
    value = settings.get("partner_carry_percent", PARTNER_CARRY_DEFAULT) if isinstance(settings, dict) else None
    if isinstance(value, bool) or not isinstance(value, int) or value not in PARTNER_CARRY_RANGE:
        return PARTNER_CARRY_DEFAULT
    return value


def event_replace_step(value) -> int:
    """The island event replacement chance a slider, box or file gives, as the slider holds it: a whole number 0 to
    100 in steps of 5 (the nearest step; anything else is the default 30)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return EVENT_REPLACE_DEFAULT
    if isinstance(value, bool) or not math.isfinite(number):
        return EVENT_REPLACE_DEFAULT
    step = EVENT_REPLACE_RANGE.step
    return min(max(int(math.floor(number / step + 0.5)) * step, EVENT_REPLACE_RANGE[0]), EVENT_REPLACE_RANGE[-1])


def saved_event_replace(settings: dict) -> int:
    """The island event replacement chance a settings file holds: 0 to 100 in steps of 5, else the default 30."""
    value = settings.get("event_replace_percent", EVENT_REPLACE_DEFAULT) if isinstance(settings, dict) else None
    if isinstance(value, bool) or not isinstance(value, int) or value not in EVENT_REPLACE_RANGE:
        return EVENT_REPLACE_DEFAULT
    return value


def saved_max_divine_energy(settings: dict) -> int:
    """Adjustable Max Divine Energy's number a settings file holds: a whole number 1,000 to 9,999 (one out of range goes
    to its nearest end), else the normal game's 1,000."""
    value = settings.get("max_divine_energy", MAX_DIVINE_ENERGY_DEFAULT) if isinstance(settings, dict) else None
    if isinstance(value, bool) or not isinstance(value, int):
        return MAX_DIVINE_ENERGY_DEFAULT
    return min(max(value, MAX_DIVINE_ENERGY_RANGE[0]), MAX_DIVINE_ENERGY_RANGE[-1])


def saved_meal_multiplier(settings: dict):
    """Hungrier Villagers' multiplier a settings file holds (saved_multiplier; default 2)."""
    return saved_multiplier(settings, "meal_multiplier", MEAL_MULTIPLIER_RANGE, MEAL_MULTIPLIER_DEFAULT)


def saved_sickness_multiplier(settings: dict):
    """0.1-10x Sickness's multiplier a settings file holds (saved_multiplier; default 2)."""
    return saved_multiplier(settings, "sickness_multiplier", SICKNESS_MULTIPLIER_RANGE, SICKNESS_MULTIPLIER_DEFAULT)


def saved_louder_flutes_multiplier(settings: dict):
    """Louder Wind Flutes' multiplier a settings file holds (saved_multiplier; default 5)."""
    return saved_multiplier(settings, "louder_flutes_multiplier", LOUDER_FLUTES_MULTIPLIER_RANGE,
                            LOUDER_FLUTES_MULTIPLIER_DEFAULT)


def saved_island_frequency_multiplier(settings: dict):
    """More Frequent Island Events' multiplier a settings file holds (saved_multiplier; default 4)."""
    return saved_multiplier(settings, "island_frequency_multiplier", ISLAND_FREQUENCY_MULTIPLIER_RANGE,
                            ISLAND_FREQUENCY_MULTIPLIER_DEFAULT)


def saved_heathen_evolution(settings: dict) -> tuple:
    """Heathen Tribe Expansion and Evolution's settings a settings file holds: (births 0.1-10, arrivals 0-10, show
    percent 1-100, keep blue), each its default when missing or not readable (1, 0, 25, False)."""
    settings = settings if isinstance(settings, dict) else {}
    births = saved_multiplier(settings, "heathen_tribe_births_multiplier", HEATHEN_BIRTHS_RANGE, HEATHEN_BIRTHS_DEFAULT)
    arrivals = saved_multiplier(settings, "heathen_arrivals_multiplier", HEATHEN_ARRIVALS_RANGE,
                                HEATHEN_ARRIVALS_DEFAULT)
    show = settings.get("heathen_show_percent", HEATHEN_SHOW_PERCENT_DEFAULT)
    if isinstance(show, bool) or not isinstance(show, int) or show not in HEATHEN_SHOW_PERCENT_RANGE:
        show = HEATHEN_SHOW_PERCENT_DEFAULT
    return births, arrivals, show, settings.get("heathen_keep_blue") is True


def saved_heathen_stop_after_last(settings: dict) -> bool:
    """"Stop new Heathens arriving after The Last Heathen" as a settings file holds it: ticked unless saved unticked
    (the owner, 2026-12-05: a fresh install or a missing saved setting is ON)."""
    return not (isinstance(settings, dict) and settings.get("heathen_stop_after_last") is False)


def saved_heathen_fix_puzzles(settings: dict) -> bool:
    """"Repair Saves & Logs fixes the Heathen puzzles" as a settings file holds it: unticked unless saved ticked (the
    owner, 2026-12-05: ON in Owner's Defaults, OFF elsewhere)."""
    return isinstance(settings, dict) and settings.get("heathen_fix_puzzles") is True


def saved_heathen_tribe(settings: dict) -> tuple:
    """The tribe settings of Heathen Tribe Expansion and Evolution a settings file holds: (tribe size 0 = Off or
    10-246, room kept 10-100, change 0.1-10), each its default when missing or not readable (Off, 20, 1)."""
    settings = settings if isinstance(settings, dict) else {}
    tribe = settings.get("heathen_tribe_max", HEATHEN_TRIBE_MAX_DEFAULT)
    if isinstance(tribe, bool) or not isinstance(tribe, int) or (tribe != 0 and tribe not in HEATHEN_TRIBE_MAX_RANGE):
        tribe = HEATHEN_TRIBE_MAX_DEFAULT
    room = settings.get("heathen_room_kept", HEATHEN_ROOM_DEFAULT)
    if isinstance(room, bool) or not isinstance(room, int) or room not in HEATHEN_ROOM_RANGE:
        room = HEATHEN_ROOM_DEFAULT
    change = saved_multiplier(settings, "heathen_change_multiplier", HEATHEN_CHANGE_RANGE, HEATHEN_CHANGE_DEFAULT)
    return tribe, room, change


def saved_heathen_busyness(settings: dict) -> str:
    """How busy the Heathens are, as a settings file holds it ("quiet", "normal", "lively"; "normal" when missing or
    not readable)."""
    chosen = settings.get("heathen_busyness") if isinstance(settings, dict) else None
    return chosen if chosen in HEATHEN_BUSYNESS_CHOICES else HEATHEN_BUSYNESS_DEFAULT


def saved_runtime_slider_multiplier(settings: dict, key: str):
    """A 0.1x-10x slider's number a settings file holds (saved_multiplier, "<key>_multiplier"; default 1)."""
    return saved_multiplier(settings, f"{key}_multiplier", RUNTIME_SLIDER_RANGE, RUNTIME_SLIDER_DEFAULT)


# The sliders' labels (the owner, 2026-11-17: "-10 to 10" is JUST THE LABEL -- 10 is x 10, -10 the opposite, a
# tenth, the middle the normal game; nothing is truly negative).  A multiplier of 1 or more is shown as itself ("2",
# "10"); below 1 as minus what it divides by ("-2" is half, "-10" a tenth).  The number kept, saved, written beside
# a companion and given on the command line is the multiplier itself (0.1 to the maximum in tenths), so saved
# settings keep their effect; every tenth below 1 reads back as itself (0.3 is "-3.3", which is 0.3 again).
def multiplier_label(value) -> str:
    """A slider's label for a multiplier: "2" for x 2, "-2" for half, "1" the normal game."""
    if value >= 1:
        return multiplier_text(value)
    divisor = round(1 / value, 1)
    return "-" + (str(int(divisor)) if divisor == int(divisor) else f"{divisor:g}")


# The Difficulty Sliders page (the owner, 2026-11-18: every slider on its own page, grouped by game, the patch's
# name beside each; the patch rows stay on the main page).  Each entry: the App's variable (None: a 0.1x-10x slider,
# found by its help key), its range, its "?" guide (also its settings key) and the row it belongs to in each game.
DIFFICULTY_SLIDERS_TITLE = "Difficulty Sliders"
DIFFICULTY_SLIDERS_BUTTON = "Difficulty Sliders..."
DIFFICULTY_SLIDERS_INTRO = (
    "Each slider reads -10 to 10: 10 is 10 times, -10 a tenth, -2 half, and 1, in the middle, the normal game. One "
    "number is shared by every game that has its patch, and it is used only while that patch is ticked on the main "
    "page. Patch again after changing a slider. Adjustable Max Divine Energy is a number instead: the most Divine "
    "Energy, 1,000 (the normal game) to 9,999.")
DIFFICULTY_SLIDER_OFF_NOTE = "(its patch is not ticked)"
# Every line above, and the page's "?" guide, is shown in the player's language (the template rows
# vvfp.gui/difficulty_sliders.*, scripts/build_patch_text_inventory.py).


def gui_text(english: str, game=None) -> str:
    """A line of the patcher window in the language the player chose (for `game`, else the first game that has
    one; vv_translations.display_text), or the English itself."""
    import vv_translations
    for number in ((game,) if game is not None else range(1, 6)):
        shown = vv_translations.display_text(number, english)
        if shown != english:
            return shown
    return english


# The shared scroll-bar module's own words (its question boxes' OK / Cancel and number checks) in the
# player's language too.
scroll_both.set_text(lambda _key, english: gui_text(english))
DIFFICULTY_SLIDERS = (
    ("tech_cost_var", TECH_COST_MULTIPLIER_RANGE, "tech_cost_multiplier", "_tech_cost_multiplier"),
    ("meal_var", MEAL_MULTIPLIER_RANGE, "meal_multiplier", "_hungrier_villagers"),
    ("sickness_var", SICKNESS_MULTIPLIER_RANGE, "sickness_multiplier", "_sickness_multiplier"),
    ("louder_flutes_var", LOUDER_FLUTES_MULTIPLIER_RANGE, "louder_flutes_multiplier", "_louder_wind_flutes"),
    ("island_frequency_var", ISLAND_FREQUENCY_MULTIPLIER_RANGE, "island_frequency_multiplier",
     "_more_frequent_island_events"),
    # Village Solidarity's strength (the owner's v1.35.97 decision: on this page, 0.1x to 10x); its settings key
    # stays "village_solidarity_strength".
    ("solidarity_var", RUNTIME_SLIDER_RANGE, "village_solidarity_strength", "_village_solidarity"),
) + tuple((None, RUNTIME_SLIDER_RANGE, f"{slider.key}_multiplier", slider.row_suffix) for slider in RUNTIME_SLIDERS
          ) + (
    # Adjustable Max Divine Energy (New Believers; the owner, 2026-12-12: "adjustable max divine energy with slider"): a
    # whole number, 1,000 to 9,999 (a range, not a multiplier: App._whole_number_box), 1,000 unless moved.
    ("max_divine_energy_var", MAX_DIVINE_ENERGY_RANGE, "max_divine_energy", "_adjustable_max_divine_energy"),
)


def typed_multiplier(text: str, multipliers):
    """A slider's type-in box: the label typed ("2", "-2", "2x", "1,5"; see multiplier_label) as the multiplier it
    stands for, rounded to a tenth and kept within the slider's range (0.1 to its maximum), or None when nothing like
    a number was typed (the box then shows the slider's label again).  -1 to 0 is the middle, the normal game; a
    fraction typed (0.5) is taken as that multiplier, as before the labels."""
    value = parse_multiplier(text)
    if value is None:
        return None
    if value <= -1:
        value = 1 / -value
    elif value <= 0:
        value = 1
    return multipliers.clamp(value)


# The sliders run on a logarithmic track (the owner, 2026-11-17: 0.1x to 10x, -10 to 10 on the label, 1x the normal
# game): 1,000 steps from 0.1 to 10, so the small numbers are as easy to pick as the large ones and 1 sits in the
# middle.  The track's step is only where the knob is; the number is always the one in the box beside it.
SLIDER_STEPS = 1000


def slider_position(value, multipliers) -> int:
    """The track step (0 to SLIDER_STEPS) nearest a multiplier."""
    low, high = multipliers[0], multipliers[-1]
    value = min(max(float(value), low), high)
    return round(math.log(value / low) / math.log(high / low) * SLIDER_STEPS)


def slider_value(position, multipliers):
    """The multiplier at a track step, rounded to a tenth (whole numbers above 10, where a step is wider than 0.1)."""
    low, high = multipliers[0], multipliers[-1]
    position = min(max(float(position), 0.0), SLIDER_STEPS)
    raw = low * (high / low) ** (position / SLIDER_STEPS)
    return multipliers.clamp(round(raw) if raw >= 10 else raw)


def select_all_fun_patch_selection(patch_id: str) -> bool:
    """Whether the Select All Patches button ticks this."""
    return patch_id not in SELECT_ALL_OFF_FUN_PATCH_IDS


def default_fun_patch_selection(patch_id: str) -> bool:
    """Whether a fresh install, or the Default Patches button, ticks this."""
    return patch_id not in DEFAULT_OFF_FUN_PATCH_IDS


MANUALLY_ON = "**Needs to be manually turned on.**"


def row_description(patch) -> str:
    """A patch row's description; a patch the Default Patches leave unticked ends with MANUALLY_ON (the owner,
    2026-11-07: "put a "Needs to be manually turned on." for any patch that is unchecked in normal defaults")."""
    text = patch.description
    if default_fun_patch_selection(patch.id) or MANUALLY_ON in text:
        return text
    return f"{text.rstrip()} {MANUALLY_ON}"


def shown_description(patch, has_settings: bool) -> str:
    """The description a patch row shows: row_description, led by the red IMPORTANT line when the row has a
    Settings... button (the owner, 2026-12-04)."""
    text = row_description(patch)
    if has_settings and not text.startswith(f"**{IMPORTANT_PREFIX}"):
        line = important_line(patch.id)
        if line:
            text = f"{line} {text}"
    return text


def auto_number_tick(auto: bool, misnumbered: bool, ticked: bool, forced: bool) -> tuple[bool, bool]:
    """Repair Saves & Logs' "Number duplicate names" row under "Number villagers who share a name
    automatically": (ticked, forced) after the setting or the names change.  With the setting on and
    names to number, the row is ticked, and remembered as ticked by the setting unless the player
    had ticked it already; with the setting off, a tick the setting made is taken back and a tick
    the player made stays (Codex, #599)."""
    if auto and misnumbered:
        return True, forced or not ticked
    if forced:
        return False, False
    return ticked, False


# A bold segment that starts "IMPORTANT:" is shown bold and red (the owner, 2026-12-04, of Skin Tones: "Please put in
# red at the beginning of the patch description").  Plain **bold** in the data, so the Markdown documents stay plain.
IMPORTANT_PREFIX = "IMPORTANT:"
IMPORTANT_COLOR = "#c00000"
# The red line at the start of every row that has a Settings... button (the owner, 2026-12-04: "yeah put the
# important text for all patches that have a settings button beside it (altered appropriately)"), by the id after
# "vvN_" ("mie" for the More Island Events and Creator row): what its Settings window sets.
PATCH_SETTINGS_IMPORTANT = {
    "unicode_font": "choose the font the game's text is shown in",
    "heathen_tribe_evolution": "configure how the Heathen tribe grows and lives in-game",
    "skin_tones": "configure how skin tones work in-game",
    "mie": "choose the content filters, the partner-carry setting and your own island events",
}


def important_line(patch_id: str) -> str:
    """The row's bold "IMPORTANT: ..." line (shown red), or "" for a row without a Settings... button."""
    what = PATCH_SETTINGS_IMPORTANT.get(patch_id.split("_", 1)[-1])
    if what is None:
        return ""
    return f"**{IMPORTANT_PREFIX} Before patching, please check Settings beside this patch's name to {what}.**"


def split_bold(text: str) -> list[tuple[str, bool]]:
    """Split a description at its **bold** markers: [(segment, is_bold), ...].

    The owner: descriptions state dependencies in **bold**, and the patcher
    must show them bold, not as literal asterisks.  An unmatched trailing
    marker is kept as text rather than swallowing the rest of the line.
    """
    parts = text.split("**")
    if len(parts) % 2 == 0:            # odd number of markers: the last is literal
        parts[-2:] = [parts[-2] + "**" + parts[-1]]
    return [(part, index % 2 == 1) for index, part in enumerate(parts) if part]


class RichDescription(tk.Text):
    """A read-only, auto-height text block that shows **bold** segments bold."""

    def __init__(self, parent, text: str, width_px: int, bold_font, normal_font, background):
        super().__init__(parent, wrap="word", borderwidth=0, highlightthickness=0,
                         padx=0, pady=0, cursor="arrow", font=normal_font, background=background,
                         height=1, width=max(20, width_px // max(1, normal_font.measure("0"))))
        self.tag_configure("bold", font=bold_font)
        self.tag_configure("important", font=bold_font, foreground=IMPORTANT_COLOR)
        for segment, bold in split_bold(text):
            tags = ("bold", "important") if bold and segment.startswith(IMPORTANT_PREFIX) else ("bold",) if bold else ()
            self.insert("end", segment, tags)
        self.configure(state="disabled")
        self.bind("<Configure>", lambda _event: self._fit())

    def _fit(self) -> None:
        lines = self.count("1.0", "end", "displaylines")
        count = lines[0] if isinstance(lines, tuple) else lines
        if count and int(self.cget("height")) != count:
            self.configure(height=count)


# The patch list of each game is virtual: only the rows near the visible part
# of the list exist as widgets.  VIRTUAL_VIEW_PX is how tall each game's list is
# on screen; VIRTUAL_MARGIN_PX is how far beyond each edge rows are kept drawn;
# VIRTUAL_ROW_GUESS_PX is the height assumed for a row that has not been drawn.
VIRTUAL_VIEW_PX = 320
VIRTUAL_MARGIN_PX = 80
VIRTUAL_ROW_GUESS_PX = 100
VIRTUAL_UNIT_PX = 40          # one mouse-wheel notch or scrollbar arrow
# The width rows are laid out at until the list has a real width (the widest
# row, a 620 px description, fits in it).
VIRTUAL_DEFAULT_WIDTH_PX = 700


class VirtualList(ttk.Frame):
    """A scrollable list whose rows exist as widgets only while near the view.

    ``build_row(frame, row)`` fills an empty frame with the widgets of one row.
    A row keeps no state of its own: what it shows lives in the caller's
    variables, so a row destroyed as it leaves the view and built again when it
    returns shows the same value.  A drawn row's height is measured and kept;
    rows never drawn count as the average of the measured ones, so the scroll
    length is exact once every row has been seen and approximate before that.

    The list is a frame of fixed height.  Rows are placed at their offset from
    the top of the list and Tk clips the ones outside it; scrolling moves the
    offset.  It is not a canvas: a canvas whose scroll region is reset while its
    window items are drawn kept re-entering its own scroll handler and froze.
    """

    def __init__(self, parent, rows: list, build_row) -> None:
        super().__init__(parent, height=VIRTUAL_VIEW_PX)
        self.pack_propagate(False)
        self._rows = rows
        self._build_row = build_row
        self._heights: list[int | None] = [None] * len(rows)
        self._drawn: dict[int, ttk.Frame] = {}
        self._placed: dict[int, tuple[int, int]] = {}   # index -> (y, width) last placed
        self._offset = 0                                # px scrolled from the top
        self._width = 0
        self._busy = False
        # Always shown, grayed while every row fits (the owner, 2026-12-12). Rows are laid out at the
        # list's own width, so the page around the list carries the sideways bar.
        self.scrollbar = scroll_both.AlwaysScrollbar(self, orient="vertical", command=self.yview)
        self.scrollbar.pack(side="right", fill="y")
        self.bind("<Configure>", self._resized)
        # The first rows are drawn once the window is up, not while it is still being built.
        self.after_idle(self._refresh)

    def set_rows(self, rows: list) -> None:
        """Show these rows instead (a search): every drawn row is dropped and the list starts
        again at the top.  Rows keep no state, so nothing a row shows is changed by this."""
        for frame in self._drawn.values():
            frame.destroy()
        self._drawn.clear()
        self._placed.clear()
        self._rows = rows
        self._heights = [None] * len(rows)
        self._offset = 0
        if rows:
            self._refresh()
        else:
            self.scrollbar.set(0.0, 1.0)

    def yview(self, *args) -> None:
        """The scrollbar's command: ``moveto <fraction>`` or ``scroll <n> units|pages``."""
        total = self._layout()[1]
        if args[0] == "moveto":
            self._offset = int(float(args[1]) * total)
        elif args[0] == "scroll":
            step = int(VIRTUAL_VIEW_PX * 0.9) if args[2] == "pages" else VIRTUAL_UNIT_PX
            self._offset += int(args[1]) * step
        self._refresh()

    def yview_scroll(self, number: int, what: str) -> None:
        """The mouse wheel: the same as the scrollbar's own arrows."""
        self.yview("scroll", number, what)

    def can_scroll(self, direction: int) -> bool:
        """Whether the list can still move one way: -1 is up, 1 is down."""
        total = self._layout()[1]
        if direction < 0:
            return self._offset > 0
        return self._offset < total - VIRTUAL_VIEW_PX

    def _resized(self, event: tk.Event) -> None:
        if event.width == self._width:          # only a real width change lays out again
            return
        self._width = event.width
        self._refresh()

    def _layout(self) -> tuple[list[int], int]:
        """Top edge of every row, and the height of the whole list."""
        measured = [height for height in self._heights if height is not None]
        guess = sum(measured) // len(measured) if measured else VIRTUAL_ROW_GUESS_PX
        tops: list[int] = []
        total = 0
        for height in self._heights:
            tops.append(total)
            total += guess if height is None else height
        return tops, total

    def _refresh(self) -> None:
        """Draw the rows near the view, drop the rest, and place every drawn row."""
        if self._busy or not self._rows:
            return
        self._busy = True
        try:
            # Before the list is mapped its width is 1 px, and rows drawn that
            # narrow squeeze their descriptions into a feedback loop of heights.
            width = self._width if self._width >= 2 else VIRTUAL_DEFAULT_WIDTH_PX
            # Rows stop where the scrollbar's strip starts, so the scrollbar is
            # never covered and always receives the pointer.
            width = max(2, width - self.scrollbar.winfo_reqwidth())
            tops, total = self._layout()
            self._clamp(total)
            low = self._offset - VIRTUAL_MARGIN_PX
            high = self._offset + VIRTUAL_VIEW_PX + VIRTUAL_MARGIN_PX
            bottoms = tops[1:] + [total]
            wanted = {
                index for index in range(len(self._rows))
                if tops[index] < high and bottoms[index] > low
            }
            for index in [index for index in self._drawn if index not in wanted]:
                self._drawn.pop(index).destroy()
                self._placed.pop(index, None)
            fresh = [index for index in sorted(wanted) if index not in self._drawn]
            for index in fresh:
                frame = ttk.Frame(self)
                self._build_row(frame, self._rows[index])
                self._drawn[index] = frame
                # Placed first, so Tk gives the row its real width: a description
                # sized at 1 px counts hundreds of lines and gets a huge height.
                frame.place(x=0, y=0, width=width)
            if fresh:
                # Tk lays the new rows out, then each description is fitted to its
                # real width, and only then is each row measured.
                self.update_idletasks()
                for index in fresh:
                    for child in self._drawn[index].winfo_children():
                        if isinstance(child, RichDescription):
                            child._fit()
                self.update_idletasks()
                for index in fresh:
                    self._heights[index] = self._drawn[index].winfo_reqheight()
                tops, total = self._layout()
                self._clamp(total)
            for index, frame in self._drawn.items():
                place = (tops[index] - self._offset, width)
                if self._placed.get(index) != place:
                    frame.place(x=0, y=place[0], width=width)
                    self._placed[index] = place
            self.scrollbar.lift()
            first = self._offset / total
            last = min(1.0, (self._offset + VIRTUAL_VIEW_PX) / total)
            self.scrollbar.set(first, last)
        finally:
            self._busy = False

    def _clamp(self, total: int) -> None:
        self._offset = min(max(0, self._offset), max(0, total - VIRTUAL_VIEW_PX))


def owners_default_fun_patch_selection(patch_id: str) -> bool:
    """Whether the Owner's Defaults button ticks this.

    The owner: "Every patch EXCEPT FOR LEARNING NEVER FAILS is on." -- so the
    other default-off patches are ticked here too, 256 Villagers (Experimental)
    included.  Matched by exact id.
    """
    return patch_id not in OWNERS_DEFAULT_OFF_FUN_PATCH_IDS


# The owner: the update link opens the project's base GitHub
# repository, not the releases page. It opens the page rather than querying an
# API and reporting a comparison.
RELEASES_PAGE = "https://github.com/Lorsieab2/Virtual-Villagers-Fun-Patcher/"
# How long to keep retrying the wait window's modal grab before giving up, and
# how long to wait between attempts. Two seconds is far longer than a window
# manager needs to make a window viewable, so exhausting it means something is
# genuinely wrong rather than merely slow.
GRAB_TIMEOUT_SECONDS = 2.0
GRAB_POLL_SECONDS = 0.03


def group_fun_patches(builds, patches):
    """Return deterministic game headers and patch catalogs for the chooser.

    Build order is the manifest order, not alphabetical.  Unknown or shared
    entries are kept under one final header so the presentation cannot drift
    when a new optional feature is added.
    """
    game_order = {build.id: index for index, build in enumerate(builds)}
    ordered = sorted(
        patches,
        key=lambda patch: (
            game_order.get(patch.game_id, len(game_order)),
            patch.name.casefold(),
            patch.id,
        ),
    )
    grouped = {build.id: [] for build in builds}
    shared = []
    for patch in ordered:
        if patch.game_id in grouped:
            grouped[patch.game_id].append(patch)
        else:
            shared.append(patch)
    headers = [
        (build.title, sorted(grouped[build.id], key=lambda item: (item.name.casefold(), item.id)))
        for build in builds
        if grouped[build.id]
    ]
    if shared:
        headers.append(
            (
                "Shared / All Games",
                sorted(shared, key=lambda item: (item.name.casefold(), item.id)),
            )
        )
    return headers


def patch_name_matches(patch, term: str) -> bool:
    """A game tab's search: the patch's NAME holds the typed text, any case (the owner: "name
    only" -- never the description).  An empty box matches every patch."""
    term = term.strip().casefold()
    return not term or term in patch.name.casefold()


def patches_by_name(builds, patches) -> list[tuple[str, list]]:
    """The Patch Selection Settings list: one entry per patch name, holding every game's patch of
    that name in the games' order.  Sorted by name."""
    game_order = {build.id: index for index, build in enumerate(builds)}
    named: dict[str, list] = {}
    for patch in patches:
        named.setdefault(patch.name, []).append(patch)
    return [
        (name, sorted(named[name], key=lambda patch: (game_order.get(patch.game_id, len(game_order)), patch.id)))
        for name in sorted(named, key=lambda name: (name.casefold(), name))
    ]


WAIT_POLL_SECONDS = 0.03


def centered_origin(parent_rect, size, screen):
    """Top-left corner for a window of ``size`` centred on ``parent_rect``.

    ``parent_rect`` is ``(x, y, w, h)`` in virtual-desktop coordinates, or None
    when the parent is not viewable.

    The parent-relative result must NOT be clamped to zero. On a multi-monitor
    desktop, a window on a screen positioned left of or above the primary
    display has legitimately NEGATIVE root coordinates, and clamping throws the
    child onto the primary monitor. For the wait window that is the worst
    possible failure: it holds a modal grab, so the application appears locked
    while the thing explaining why sits on a screen the user may not be looking
    at -- exactly the "looks like a crash" impression the window exists to
    prevent.

    Only the screen-centred fallback is clamped, because there a negative value
    really would be off-screen.
    """
    width, height = size
    if parent_rect is not None:
        px, py, pwidth, pheight = parent_rect
        return px + (pwidth - width) // 2, py + (pheight - height) // 2
    swidth, sheight = screen
    return max(0, (swidth - width) // 2), max(0, (sheight - height) // 2)



def _documents_folder() -> Path:
    """The Documents folder Windows actually resolves, not a home-relative guess.

    The exporters call SHGetFolderPathA(CSIDL_PERSONAL) (see
    native/shared/save_folder.c), which follows the Known Folder redirection a
    player may have to OneDrive or a corporate share. Path.home()/"Documents"
    ignores that redirection, so on a redirected account the completion dialog
    named a folder the logs are never written to -- the same class of mistake
    as pointing at the install directory, one layer down. Found in review.

    Falls back to the literal only when the shell call is unavailable, which
    is the best guess left rather than no path at all.
    """
    try:
        import ctypes
        import ctypes.wintypes
        CSIDL_PERSONAL = 5
        SHGFP_TYPE_CURRENT = 0
        buf = ctypes.create_unicode_buffer(ctypes.wintypes.MAX_PATH)
        if ctypes.windll.shell32.SHGetFolderPathW(
            None, CSIDL_PERSONAL, None, SHGFP_TYPE_CURRENT, buf
        ) == 0 and buf.value:
            return Path(buf.value)
    except (OSError, AttributeError, ImportError):
        pass
    return Path.home() / "Documents"


def last_name_age(v) -> str:
    """A villager's age in the last-names windows (the owner, v1.35.85: "please add Villager Ages to all
    places that list villagers in the last names windows"): "34 years old", in whole villager years from
    the save's own age (20 game units a year, as the family tree and the logs word it).  "" for one no
    longer in the village (the logs' age is when they died or were last seen, not their age now) and for
    an age the save does not give."""
    age = getattr(v, "age", None)
    if not getattr(v, "alive", True) or not isinstance(age, int) or age < 0:
        return ""
    return f"{age // vv_genealogy.UNITS_PER_YEAR} years old"


def last_name_who(v) -> str:
    """A villager named in a last-names list or message: "Goro Wanjiko (34 years old)", or the name alone
    when there is no age to show (last_name_age)."""
    age = last_name_age(v)
    return f"{v.name} ({age})" if age else v.name


def last_name_row(v, parents: dict) -> str:
    """A villager's row in the last-names windows: "Goro Wanjiko (Male, 34 years old) -- father Kito
    Wanjiko, mother Chika Helaku", "Iruwa Bandele (Female, 20 years old) -- arrived".  Never their head
    or body (the owner)."""
    father, mother = parents.get(v.identity, (None, None))
    age = last_name_age(v)
    who = (f"{v.name} ({v.sex or 'sex unknown'}{f', {age}' if age else ''}"
           f"{'' if v.alive else ', no longer in the village'})")
    if father or mother:
        who += f" -- father {father[0] if father else 'unknown'}, mother {mother[0] if mother else 'unknown'}"
    if v.arrived:
        # The owner, 2026-10-07: "All newly-spawned villagers from events will default to
        # no last name" -- (no last name) unless the player picks or types one; an event's
        # copy of a villager (parents on record) too.
        who += " -- arrived"
    return who


def missing_last_names_lines(missing: list, limit: int = 20) -> list[str]:
    """The "Villagers with no last name" prompt's list: "• Aipi (12 years old) has no last name --
    suggested: Bahati", the first `limit`, then "... and N more"."""
    lines = [f"• {m.describe(last_name_who(m.villager))}" + (f" -- suggested: {m.suggested}" if m.suggested else "")
             for m in missing[:limit]]
    if len(missing) > limit:
        lines.append(f"... and {len(missing) - limit} more")
    return lines


def last_name_rows(people: list, parents: dict) -> list[str]:
    """Each villager's row (last_name_row), in their order.  Rows that would read alike are told apart
    by age -- " -- aged N", in years as the logs word them, for a row that does not show its age already
    (the dead and gone) -- and those still alike (same-named twins) by " -- 1 of 2", " -- 2 of 2" in the
    game's own order (the owner: "no body/head value")."""
    rows = [last_name_row(v, parents) for v in people]
    for _round in range(2):
        seen: dict[str, list[int]] = {}
        for k, text in enumerate(rows):
            seen.setdefault(text, []).append(k)
        for same in seen.values():
            if len(same) < 2:
                continue
            for n, k in enumerate(same, 1):
                age = getattr(people[k], "age", None)
                if _round == 0:
                    if age is not None and not last_name_age(people[k]):
                        rows[k] += f" -- aged {age // vv_genealogy.UNITS_PER_YEAR}"
                else:
                    rows[k] += f" -- {n} of {len(same)}"
    return rows

# A villager whose last name the window's current choice will assign or change reads in red bold (the
# owner, 2026-10-10), as does one whose own rule for their children's last names will change (v1.35.70,
# in the last-names window and in the own-rules window); the rest keep the normal font and colour.  A red that reads on a light and on a dark
# window.  The pale yellow behind a row the prompt asked about stays (only its text turns red).
LAST_NAME_CHANGED_COLOUR = "#d62828"
LAST_NAME_ASKED_BACKGROUND = "#fff2a8"


def last_names_changing(now: dict, shown: dict) -> set:
    """The villagers whose last name the window's boxes (`shown`: identity -> the last name in the box,
    "" none) would change from the one they have now (`now`)."""
    return {key for key, last in shown.items() if last != now.get(key, "")}


def own_rules_changing(current: dict, pending: dict) -> set:
    """The villagers (vv_last_names.own_key) whose own rule for their children's last names the pending
    choices would change from the one they have now (the owner, v1.35.70: "bolds villagers who have
    changed ... naming rules for their children").  "" or absent: the village rule.  A villager whose
    own rule is unchanged is not in it, whatever that rule is."""
    return {key for key in set(current) | set(pending) if (pending.get(key) or "") != (current.get(key) or "")}


# "Sort by:" in the last-names window and the own-rules window (the owner, v1.35.80).  "As in the save" is the
# order both windows always used (the living as the save keeps them, then the dead and gone as the logs
# know them), and the default; the choice is remembered for the rest of the session.
SORT_AS_SAVED = "As in the save"
SORT_ALPHABETICAL = "Alphabetical (first name, then last name)"
SORT_ARRIVED = "Arrived at top"
SORT_AGE = "Age (oldest to youngest)"
LAST_NAMES_SORTS = (SORT_AS_SAVED, SORT_ALPHABETICAL, SORT_ARRIVED, SORT_AGE)


def _alphabetical_key(name: str) -> tuple:
    """First name, then the rest, case-insensitive; a Roman number by its value (Kalama I, II, ... X)."""
    words = name.split()
    number = 0
    if len(words) > 1 and vv_genealogy.roman_value(words[-1]):
        number = vv_genealogy.roman_value(words[-1])
        words = words[:-1]
    first = words[0].casefold() if words else ""
    return first, " ".join(words[1:]).casefold(), number


def last_names_order(people: list, sort: str, current: list[int] | None = None) -> list[int]:
    """The rows' order (indexes into `people`) for a "Sort by" choice.  Alphabetical: first name, then last
    name, numbered namesakes in numeral order.  Arrived at top: the villagers who arrived through an event
    first, each group in `current` (the order shown now).  Age: the save's own age, oldest first -- the dead
    and gone by their age at death or when last seen; one with no known age last; ties by name.  Anything
    else: as in the save."""
    every = list(range(len(people)))
    if sort == SORT_ALPHABETICAL:
        return sorted(every, key=lambda k: (_alphabetical_key(people[k].name), k))
    if sort == SORT_ARRIVED:
        base = list(current) if current is not None and sorted(current) == every else every
        return sorted(base, key=lambda k: not getattr(people[k], "arrived", False))
    if sort == SORT_AGE:
        def age_key(k: int) -> tuple:
            age = getattr(people[k], "age", None)
            return (age is None, -(age or 0), _alphabetical_key(people[k].name), k)
        return sorted(every, key=age_key)
    return every


def last_name_row_style(changed: bool, asked: bool) -> dict:
    """How a villager's row reads: red bold when its last name will change, else the normal font and
    colour; `asked` rows (the prompt's) keep their pale background, black text unless changed."""
    return {"bold": changed,
            "foreground": LAST_NAME_CHANGED_COLOUR if changed else ("#000000" if asked else None),
            "background": LAST_NAME_ASKED_BACKGROUND if asked else None}


@dataclass
class _SlotLike:
    """The tribe a last-names window is for, when no slot list was read (the missing-last-names prompt)."""
    slot: int
    name: str


class _LastNamesKind:
    """The questions window's label for the last names' questions."""
    label = "Last names"


class _AskedQuestion:
    """A vv_last_names.Question as the questions window shows it (its answers' words)."""

    def __init__(self, question, answers: dict):
        self.key = question.key
        self.text = question.text
        self.options = list(question.options)
        self.default = answers.get(question.key, question.default)


def _regrab(window) -> None:
    """Take a modal grab back after a WaitWindow released it: Tk does not
    restore the previous grab by itself."""
    if window.winfo_exists():
        window.grab_set()


class WaitCancelled(BaseException):
    """The player cancelled a read-only "Please wait".  A BaseException, so no handler's `except
    Exception` takes it for a failure; App.report_callback_exception ends it quietly."""


class WaitWindow:
    """A small "Please wait..." window shown over blocking work.

    The patcher copies whole game folders and renders patched bytes on the Tk
    main thread, so the main window stops repainting and Windows relabels it
    "(Not Responding)".  Nothing is wrong when that happens, but it reads as a
    crash.  This gives the wait a face that says so.
    """

    def __init__(self, parent, title: str, message: str, modal: bool = True, on_cancel=None) -> None:
        self._parent = parent
        self._modal = modal
        window = tk.Toplevel(parent)
        self._window = window
        window.title(title)
        # With no on_cancel (the startup splash) the close button does nothing.  With one, the close
        # button and a Cancel button both call it: _run_with_wait decides whether the work may stop.
        window.protocol("WM_DELETE_WINDOW", on_cancel or (lambda: None))
        # Both scroll bars always shown, and resizable (the owner, 2026-12-12).
        frame = scrollable_frame(window, padding=28)
        self._label = ttk.Label(frame, text=message, justify="center")
        self._label.pack()
        self._bar = ttk.Progressbar(frame, mode="indeterminate", length=300)
        self._bar.pack(pady=(18, 0))
        self._bar.start(12)
        self._cancel = None
        if on_cancel is not None:
            self._cancel = ttk.Button(frame, text="Cancel", command=on_cancel)
            self._cancel.pack(pady=(16, 0))
        if modal:
            window.transient(parent)
        self._center()
        if modal:
            # A grab timeout raises out of __init__, so _run_with_wait never
            # receives the object and its `finally` cannot call close(). The
            # Toplevel would be left registered under the root with its
            # progress bar running and its close protocol a no-op -- an
            # unclosable stale window, and a fresh one accumulating on every
            # retry, because production calls originate in Tk callbacks where
            # an exception is reported without stopping the main loop. Tear
            # the partial window down before re-raising. Codex found this on
            # #221.
            try:
                self._take_grab()
            except Exception:
                try:
                    self._bar.stop()
                    window.destroy()
                except tk.TclError:
                    pass
                raise
        window.update()

    def _center(self) -> None:
        window = self._window
        window.update_idletasks()
        size = (window.winfo_width(), window.winfo_height())
        parent = self._parent
        rect = None
        if parent is not None and parent.winfo_viewable():
            rect = (
                parent.winfo_rootx(),
                parent.winfo_rooty(),
                parent.winfo_width(),
                parent.winfo_height(),
            )
        screen = (window.winfo_screenwidth(), window.winfo_screenheight())
        x, y = centered_origin(rect, size, screen)
        window.geometry(f"+{x}+{y}")

    def _take_grab(self) -> None:
        """Take the modal grab, retrying until the window is viewable.

        The grab is what blocks a second click on Apply while the first one is
        running. Tk refuses it with TclError until the window manager has made
        the window viewable, which is why the obvious `try/except: pass` looks
        harmless -- but swallowing the failure leaves every control underneath
        live. A double-click on Apply then gets through twice and starts two
        patch workers against the same output folder, which is precisely the
        thing the grab exists to prevent, and the window still looks modal.

        Waiting with `wait_visibility()` is not the fix: it blocks forever when
        the window never becomes viewable, which is exactly what a withdrawn or
        iconified parent produces. So this pumps the event loop and retries
        against a deadline, and raises if the grab never lands -- a visible
        failure at startup beats a modal window that is not modal.
        """
        deadline = time.monotonic() + GRAB_TIMEOUT_SECONDS
        while True:
            try:
                self._window.grab_set()
                return
            except tk.TclError:
                if time.monotonic() >= deadline:
                    raise
                # update_idletasks(), NOT update(). update() runs a nested
                # event loop that dispatches ARBITRARY pending events -- and
                # at this point no grab exists yet, so a click that arrived
                # during the retry window goes to the parent's Apply control
                # and re-enters _apply/_run_with_wait. That defeats the exact
                # modal guarantee this routine is here to provide. Idle tasks
                # cover the mapping and geometry work that makes the window
                # viewable, which is all the retry actually needs. Codex found
                # this on #221.
                try:
                    self._window.update_idletasks()
                except tk.TclError:
                    pass
                time.sleep(GRAB_POLL_SECONDS)

    def cannot_stop(self, message: str) -> None:
        """Cancel pressed on work that writes files: say why it carries on, and stop offering Cancel."""
        try:
            self._label.configure(text=message)
            if self._cancel is not None:
                self._cancel.configure(state="disabled")
        except tk.TclError:
            pass

    def close(self) -> None:
        try:
            self._bar.stop()
            if self._modal:
                self._window.grab_release()
            self._window.destroy()
        except tk.TclError:
            pass


class _CanvasPage:
    """A list drawn in a canvas of its own inside a window (the last names' rows, the villagers' own
    rules, the repair questions, the graves): marked for scroll_both.route_wheel, so the wheel over it
    scrolls it -- up and down, Shift + wheel sideways -- and not the page around it."""

    def __init__(self, canvas: tk.Canvas, page: tk.Widget) -> None:
        self.canvas = canvas
        canvas.scroll_both = self
        page.scroll_both = self

    def scroll(self, event) -> None:
        units = scroll_both.wheel_units(event)
        if units and shifted(event):
            self.canvas.xview_scroll(units, "units")
        elif units:
            self.canvas.yview_scroll(units, "units")


def _canvas_bars(canvas: tk.Canvas, page: tk.Widget) -> scroll_both.AlwaysScrollbar:
    """The vertical bar of a canvas list, always shown (the owner, 2026-12-12), and the wheel over the
    list scrolling it (_CanvasPage). The caller places the bar; horizontal_bar gives the sideways one."""
    bar = scroll_both.AlwaysScrollbar(canvas.master, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=bar.set)
    _CanvasPage(canvas, page)
    scroll_both.route_wheel(canvas.winfo_toplevel())
    return bar


def _window_buttons(event) -> None:
    """Every window the patcher opens gets Minimize and Maximize (the owner, 2026-10-07: "a
    (maximize and minimize button) for all windows the patcher creates").  Windows draws a window
    kept above its parent (transient) without them, so they are put back on its frame."""
    window = event.widget
    if not isinstance(window, tk.Toplevel) or sys.platform != "win32" or getattr(window, "_vvfp_buttons", False):
        return
    window._vvfp_buttons = True                 # once per window: changing the frame maps it again

    def add() -> None:
        try:
            if window.overrideredirect():
                return
            import ctypes
            user32 = ctypes.windll.user32
            # The window's own frame (GA_ROOT) -- not GetParent, which for a window kept above
            # another is that other window.
            hwnd = user32.GetAncestor(window.winfo_id(), 2)
            if not hwnd:
                return
            style = user32.GetWindowLongW(hwnd, -16)                  # GWL_STYLE
            wanted = style | 0x00020000 | 0x00010000                  # WS_MINIMIZEBOX | WS_MAXIMIZEBOX
            if wanted != style:
                user32.SetWindowLongW(hwnd, -16, wanted)
                user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
            owner = getattr(window, "_vvfp_owner", None)
            if getattr(window, "_vvfp_disabled", None) is not None and owner is not None and owner.winfo_exists():
                # Tk drops a window's Windows owner when its transient is cleared: a holding dialog
                # gets its owner back, so it stays above the window it holds (Codex, #566).
                _owned_by(window, owner)
        except (tk.TclError, OSError, AttributeError):
            pass                                # a window without its buttons is still a window
    # Tk ignores Minimize on a window kept above another (transient), so to Tk the patcher's windows
    # are ordinary ones; _hold makes a dialog's window its owner's in Windows' own terms, which keeps
    # it above that window (review, 2026-10-07).
    try:
        master = window.transient()
        if master:
            window._vvfp_owner = window.nametowidget(str(master)).winfo_toplevel()
            window.wm_transient("")
            window.update_idletasks()           # Tk rebuilds the frame now, not after the owner is set
            if getattr(window, "_vvfp_disabled", None) is not None:
                _owned_by(window, window._vvfp_owner)
            else:
                _follow_owner(window, window._vvfp_owner)
    except (tk.TclError, KeyError, OSError, AttributeError):
        pass
    # Tk may rebuild the frame once more as the window settles (its icon, its transient owner), so
    # the buttons are put back then too.
    window.after_idle(add)
    window.after(150, add)
    window.after(600, add)


_TK_GRAB_SET, _TK_GRAB_RELEASE = tk.Misc.grab_set, tk.Misc.grab_release


def _app_windows(widget) -> list:
    """The patcher's own windows: the main one and every Toplevel under it."""
    root = widget._root()
    out = [root]
    todo = list(root.winfo_children())
    while todo:
        w = todo.pop()
        if isinstance(w, tk.Toplevel):
            out.append(w)
        todo.extend(w.winfo_children())
    return out


def _follow_owner(window, owner) -> None:
    """A window kept above another but not holding it (How to Use) hides when that window is minimized
    and comes back with it (Codex, #566) -- without being owned in Windows' terms, which would take
    its own Minimize away (the owner, 2026-10-07: Minimize on every window)."""
    def hidden(event) -> None:
        if event.widget is not owner:
            return
        try:
            if owner.state() == "iconic" and window.winfo_exists() and window.state() == "normal":
                window.withdraw()
                window._vvfp_followed = True
        except tk.TclError:
            pass

    def shown(event) -> None:
        if event.widget is not owner:
            return
        try:
            if getattr(window, "_vvfp_followed", False) and window.winfo_exists():
                window._vvfp_followed = False
                window.deiconify()
        except tk.TclError:
            pass

    bound = [(owner, "<Unmap>", owner.bind("<Unmap>", hidden, add="+")),
             (owner, "<Map>", owner.bind("<Map>", shown, add="+"))]

    def gone(event) -> None:
        if event.widget is window:
            for widget, sequence, funcid in bound:
                _unbind_one(widget, sequence, funcid)

    window.bind("<Destroy>", gone, add="+")


def _owned_by(top, owner) -> None:
    """Make `owner` the dialog's owner in Windows' own terms: Windows then keeps the dialog above it
    (the patcher's taskbar button or Alt-Tab never bring the held window over it) and hides and
    shows it with its owner -- while Tk, which ignores Minimize on its transients, still lets it
    minimize."""
    import ctypes
    user32 = ctypes.windll.user32
    user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    user32.SetWindowLongPtrW.restype = ctypes.c_void_p
    top.update_idletasks()
    hwnd = user32.GetAncestor(top.winfo_id(), 2)
    owner_hwnd = user32.GetAncestor(owner.winfo_id(), 2)
    if hwnd and owner_hwnd:
        user32.SetWindowLongPtrW(hwnd, -8, owner_hwnd)              # GWLP_HWNDPARENT: the owner


def _hold(self) -> None:
    """grab_set for a dialog the way Windows holds windows (the owner, 2026-10-07, wants Minimize on
    every window, and Tk refuses to minimize anything while a Tk grab is in effect): every other
    window of the patcher is disabled, as Tk's grab blocked them all -- the main window, an open
    family tree, the dialog that started the work under a "Please wait" -- each counting the dialogs
    holding it and enabled again when the last one goes (review, 2026-10-07)."""
    top = self.winfo_toplevel()
    if top is top._root() or top.master is None:
        return _TK_GRAB_SET(self)
    if getattr(top, "_vvfp_disabled", None) is not None:
        return None                             # already holding (a _regrab)
    owner = top.master.winfo_toplevel()
    disabled = []
    for w in _app_windows(top):
        if w is top:
            continue
        try:
            if not w.winfo_exists():
                continue
            w._vvfp_held = getattr(w, "_vvfp_held", 0) + 1
            w.wm_attributes("-disabled", True)
            disabled.append(w)
        except tk.TclError:
            pass
    top._vvfp_disabled = disabled
    top._vvfp_bindings = []
    if getattr(top, "_vvfp_owner", None) is None:
        top._vvfp_owner = owner                 # _window_buttons keeps it owned as it settles
    try:
        _owned_by(top, owner)
    except (OSError, AttributeError, tk.TclError):
        pass
    top._vvfp_bindings.append((top, "<Destroy>", top.bind(
        "<Destroy>", lambda e: _let_go(top) if e.widget is top else None, add="+")))
    _minimize_together(top, owner)
    return None                                 # focus is left as it is, as Tk's grab left it


def _unbind_one(widget, sequence: str, funcid: str) -> None:
    """Remove one binding: `unbind(sequence, funcid)` removes them all on older Pythons."""
    try:
        script = widget.tk.call("bind", widget._w, sequence)
        kept = "\n".join(line for line in str(script).split("\n") if funcid not in line)
        widget.tk.call("bind", widget._w, sequence, kept)
        widget.deletecommand(funcid)
    except tk.TclError:
        pass


def _let_go(top) -> None:
    disabled = getattr(top, "_vvfp_disabled", None)
    if disabled is None:
        return
    top._vvfp_disabled = None
    for widget, sequence, funcid in getattr(top, "_vvfp_bindings", []):
        if widget is not top:                   # the dialog's own go with it
            _unbind_one(widget, sequence, funcid)
    top._vvfp_bindings = []
    for w in disabled:
        try:
            w._vvfp_held = max(0, getattr(w, "_vvfp_held", 1) - 1)
            if not w._vvfp_held and w.winfo_exists():
                w.wm_attributes("-disabled", False)
        except tk.TclError:
            pass
    try:
        owner = top.master.winfo_toplevel()
        if owner.winfo_exists():
            if owner.state() == "iconic":
                owner.deiconify()
            owner.lift()
    except tk.TclError:
        pass


def _release(self) -> None:
    top = self.winfo_toplevel()
    if getattr(top, "_vvfp_disabled", None) is not None:
        _let_go(top)
    else:
        _TK_GRAB_RELEASE(self)


def _minimize_together(top, owner) -> None:
    """A held dialog minimized minimizes its owner (so no disabled window is left on screen), and the
    owner restored brings the dialog back."""
    def unmapped(event) -> None:
        if event.widget is not top:
            return
        try:
            if top.state() == "iconic" and owner.state() != "iconic":
                owner.iconify()
        except tk.TclError:
            pass

    def mapped(event) -> None:
        if event.widget is not owner:
            return
        try:
            if getattr(top, "_vvfp_disabled", None) is not None and top.winfo_exists() and top.state() == "iconic":
                top.deiconify()
                top.lift()
        except tk.TclError:
            pass

    top._vvfp_bindings.append((top, "<Unmap>", top.bind("<Unmap>", unmapped, add="+")))
    top._vvfp_bindings.append((owner, "<Map>", owner.bind("<Map>", mapped, add="+")))


class App(tk.Tk):
    def __init__(self) -> None:
        vv_patcher_icon.set_taskbar_id()        # before any window: the taskbar button shows the window's icon
        super().__init__()
        self.bind_class("Toplevel", "<Map>", _window_buttons, add="+")
        if sys.platform == "win32":             # dialogs hold the patcher the Windows way (_hold)
            tk.Misc.grab_set, tk.Misc.grab_release = _hold, _release
        self.title("Virtual Villagers Fun Patcher")
        self.geometry(f"{DEFAULT_WINDOW_WIDTH}x760")
        self.minsize(820, 520)
        self.island_source = vv_tree_editor_tools.load_photo(None, ROOT / "assets" / "Island.png")
        self.island_inline = self.island_source.subsample(
            max(1, round(self.island_source.width() / 22))
        )
        self.island_titlebar = self.island_source.subsample(
            max(1, round(self.island_source.width() / 32))
        )
        self.iconphoto(True, self.island_titlebar)
        # The window and taskbar icon is the One Game tab's game's own icon, read from its EXE (vv_patcher_icon);
        # the island when no game is chosen or its icon cannot be read.
        self._window_icons: list = [self.island_titlebar]
        # Beside the title: the same game's icon at 64 px (the owner, 2026-12-10), else the island.
        self._title_icon = self.island_inline
        self._title_icon_labels: list = []
        self._game_icon_cache: dict = {}
        self._game_icon_pending = None
        # Hide the empty shell and put a splash up first: loading the patches
        # and building the chooser both happen before anything is drawn.
        self.withdraw()
        splash = WaitWindow(
            self,
            "Virtual Villagers Fun Patcher",
            "Please wait\u2026\n\nLoading the patches.",
            modal=False,
        )
        try:
            self.builds = load_builds()
            self.patch_modes = load_patch_modes()
            self.fun_patches = load_public_fun_patches()
            # Every fun patch starts selected. The owner's standing rule is
            # that a build never silently lacks a feature, so the default is
            # everything on and unticking is the deliberate act.
            #
            # Not driven by data/builds.json's `default_selected`: nothing in
            # src/ or scripts/ reads that field, so it decides nothing and
            # setting it would leave every box unticked exactly as before.
            #
            # Safe as a blanket default: dependencies -- each game's
            # village-wide upgrades, and VV2's parentage log, require that
            # game's Origins base -- are satisfied by selecting everything, and
            # the one declared conflict (The Secret City's two fruit-tree
            # schedules) keeps one of its pair off by default
            # (ALTERNATIVE_OFF_FUN_PATCH_IDS).
            self.fun_patch_vars = {
                patch.id: tk.BooleanVar(
                    value=default_fun_patch_selection(patch.id)
                )
                for patch in self.fun_patches
            }
            self._last_fun_selection: set[str] = set()
            # The drawn rows of patches that exclude another: (checkbox, reason label).
            self._conflict_rows: dict[str, tuple] = {}
            self.exe_var = tk.StringVar()
            self.exe_var.trace_add("write", lambda *_args: self._game_icon_changed())
            self.patch_mode_var = tk.StringVar(value=DEFAULT_PATCH_MODE)
            self.output_root_var = tk.StringVar()
            # "Check logs automatically": ON by default (owner, 2026-10-05:
            # "Can you make the check logs automatically default on?"); a
            # per-install choice, written into each game built from now on.
            self.check_logs_var = tk.BooleanVar(value=True)
            # 0.1-10x Tech Cost's multiplier, the slider beside the patch settings (the owner, 2026-11-07: "how
            # about a slider? 2-10x Tech Cost"): a whole number 2 to 100, 3 unless moved; written into each game
            # built with that row ticked.
            # Every multiplier slider goes from 0.1 to its maximum in tenths (the owner, 2026-11-17: "less as well
            # as more", 1 the normal game), so each holds a number, not a whole one.
            self.tech_cost_var = tk.DoubleVar(value=TECH_COST_MULTIPLIER_DEFAULT)
            # Hungrier Villagers' multiplier, the second slider (the owner, 2026-11-07): 2 unless moved.
            self.meal_var = tk.DoubleVar(value=MEAL_MULTIPLIER_DEFAULT)
            # 0.1-10x Sickness's multiplier, the third slider (the owner, 2026-11-08): 2 unless moved.
            self.sickness_var = tk.DoubleVar(value=SICKNESS_MULTIPLIER_DEFAULT)
            # Louder Wind Flutes' multiplier (The Tree of Life; the owner, 2026-11-15: "control how loud the wind
            # flutes are too! (same slider)"): 5 unless moved; written beside its companion.
            self.louder_flutes_var = tk.DoubleVar(value=LOUDER_FLUTES_MULTIPLIER_DEFAULT)
            # More Frequent Island Events' multiplier (all five games; the owner, 2026-11-15): 4 unless moved
            # (the owner, 2026-11-25); written beside its companion.
            self.island_frequency_var = tk.DoubleVar(value=ISLAND_FREQUENCY_MULTIPLIER_DEFAULT)
            # "A man may carry the baby by chance" (the owner, 2026-11-16): 0 to 100 percent, 10 unless moved; the
            # slider and its box in every game's Island Events section share it.
            self.partner_carry_var = tk.IntVar(value=PARTNER_CARRY_DEFAULT)
            # The island event replacement chance (the owner, 2026-12-05): 0 to 100 percent in steps of 5, 30 unless
            # moved, 50 in Owner's Defaults; the slider in every game's More Island Events and Creator Settings
            # shares it ("same rules all games").
            self.event_replace_var = tk.IntVar(value=EVENT_REPLACE_DEFAULT)
            # Use Unicode Font's typeface (the owner, 2026-11-01: "a font picker defaulting to Segoe UI"), made
            # before the settings are read so the saved face is the one shown (it was made after, and reset).
            self.unicode_font_var = tk.StringVar(value=UNICODE_FONT_DEFAULT_FACE)
            # Village Solidarity's strength (the owner, 2026-11-17: the new sliders' range, 0.1x to 10x, 1x normal;
            # only used with that row ticked): on the Difficulty Sliders page, written beside its companion at the
            # next patch.  Made before the settings are read so the saved strength is the one shown.
            self.solidarity_var = tk.DoubleVar(value=float(vv_village_scores.STRENGTH_DEFAULT))
            # The 0.1x-10x sliders (all five games; the owner, 2026-11-17): 1 unless moved; each written beside its
            # companion.
            self.runtime_slider_vars = {slider.key: tk.DoubleVar(value=RUNTIME_SLIDER_DEFAULT)
                                        for slider in RUNTIME_SLIDERS}
            # Adjustable Max Divine Energy (New Believers; the owner, 2026-12-12): 1,000 (the normal game) to 9,999,
            # 1,000 unless moved; on the Difficulty Sliders page, written beside its companion at the next patch.
            self.max_divine_energy_var = tk.IntVar(value=MAX_DIVINE_ENERGY_DEFAULT)
            # Heathen Tribe Expansion and Evolution's Settings window (New Believers, v1.35.101): the births slider
            # (1 unless moved), the arrivals slider -- a tick "New Heathens arrive" and its number (0 = none: off in
            # Default Patches, on at 1 in Owner's Defaults) -- the show-action percent (25) and "Keep every new
            # Heathen blue" (off).  Made before the settings are read so the saved ones are shown.
            self.heathen_births_var = tk.DoubleVar(value=HEATHEN_BIRTHS_DEFAULT)
            self.heathen_arrivals_on_var = tk.BooleanVar(value=HEATHEN_ARRIVALS_DEFAULT > 0)
            self.heathen_arrivals_var = tk.DoubleVar(value=HEATHEN_ARRIVALS_DEFAULT or HEATHEN_ARRIVALS_OWNERS_DEFAULT)
            self.heathen_show_var = tk.IntVar(value=HEATHEN_SHOW_PERCENT_DEFAULT)
            self.heathen_keep_blue_var = tk.BooleanVar(value=False)
            # "Stop new Heathens arriving after The Last Heathen" (the owner, 2026-12-05): ticked unless chosen.
            self.heathen_stop_after_last_var = tk.BooleanVar(value=True)
            # "Repair Saves & Logs fixes the Heathen puzzles" (the owner, 2026-12-05): Owner's Defaults only.
            self.heathen_fix_puzzles_var = tk.BooleanVar(value=False)
            # The Upscaling tab: each game's fit to the screen (Off by default: nothing shipped).
            self.upscaling_fit_vars = {game: tk.StringVar(value="off") for game, _title in PICTURE_GAMES}
            # ... each game's picture style (the AI 4K Filter by default).
            self.picture_style_vars = {game: tk.StringVar(value=SHARP_PICTURE_STYLE_DEFAULT)
                                       for game, _title in PICTURE_GAMES}
            # ... and each game's AI 4K Filter Strength (50 by default).
            self.picture_strength_vars = {game: tk.IntVar(value=SHARP_PICTURE_STRENGTH_DEFAULT)
                                          for game, _title in PICTURE_GAMES}
            # ... and HD art (Disabled by default) where HD covers the game.
            self.picture_hd_vars = {game: tk.IntVar(value=0) for game in SHARP_PICTURE_HD_GAMES}
            # The tribe's size: a tick to limit it (off unless chosen: no limit but the room kept for believers) and the
            # tribe size (100 when first ticked), the room kept for believers (20) and how often the tribe changes (1).
            self.heathen_tribe_on_var = tk.BooleanVar(value=HEATHEN_TRIBE_MAX_DEFAULT > 0)
            self.heathen_tribe_var = tk.IntVar(value=HEATHEN_TRIBE_MAX_DEFAULT or HEATHEN_TRIBE_MAX_OWNERS_DEFAULT)
            self.heathen_room_var = tk.IntVar(value=HEATHEN_ROOM_DEFAULT)
            self.heathen_change_var = tk.DoubleVar(value=HEATHEN_CHANGE_DEFAULT)
            self.heathen_busy_var = tk.StringVar(value=HEATHEN_BUSYNESS_DEFAULT)
            # Skin Tones' preferred skin tone (its Settings window): 0 no preference, 1..10 a tone.
            self.skin_tone_preferred_var = tk.IntVar(value=SKIN_TONE_PREFERRED_DEFAULT)
            # Random Inheritance (the same window): on or off, and its chance in percent.
            self.skin_tone_random_var = tk.BooleanVar(value=False)
            self.skin_tone_random_percent_var = tk.IntVar(value=SKIN_TONE_RANDOM_SLIDER_DEFAULT)
            # Twins and triplets (the same window): Same tone, Each inherits from the parents, Each random.
            self.skin_tone_twins_vars = tuple(tk.IntVar(value=value) for value in SKIN_TONE_TWINS_DEFAULT)
            self.pair_rules: dict = {}  # Village Matchmaker's ticks, remembered
            self.tree_window: dict = {}  # the Family Tree Maker window's size and panes
            self.tree_style: dict = {}   # the Family Tree Maker's look, for the next new tree
            # Game Mechanics' Browse...: the game exe the player chose for each save folder.
            self.game_mechanics_exes: dict = {}
            self.game_mechanics_minimum = False   # Game Mechanics' Minimum Detail, off by default
            self.all_folder_vars = {build.id: tk.StringVar() for build in self.builds}
            self.status_var = tk.StringVar(
                value="Choose a population mode and one game or all five."
            )
            self.game_var = tk.StringVar(value="No game identified yet")
            self.last_output_dir: Path | None = None
            self.last_modified_paths: dict[str, Path] = {}
            # The "?" guides: every key a "?" was made for (the tests read
            # it), and the guide windows open now, so a second click on the
            # same "?" brings its window forward instead of opening another.
            self.help_keys: set[str] = set()
            self._help_windows: dict[str, tk.Toplevel] = {}
            self._load_settings()
            # Record the starting selection as the baseline the dependency
            # closure diffs against. _load_settings does this only when a
            # saved selection exists; on a fresh install the baseline stayed
            # empty, so the first untick of a prerequisite read every ticked
            # patch as newly added and ticked the prerequisite straight back.
            self._apply_gui_dependency_selection()
            self._build_ui()
            self._mode_changed(save=False)
        finally:
            splash.close()
            self.deiconify()
        self.protocol("WM_DELETE_WINDOW", self._close)
        # What the games' quit checks queued for the player (src/vv_startup_questions.py): asked once
        # the window is up (the owner, v1.35.66).
        self.after(1500, self._ask_startup_questions)

    def _run_with_wait(self, message: str, work, cancellable: bool | None = None):
        """Run ``work`` off the main thread while a wait window stays alive.

        ``work`` must not touch Tk, and must hold nothing of a window: every
        caller reads its Tk variables (and anything made from them, such as
        _game_folders_for) on the main thread and closes over plain values.
        A Tk call from another thread can abort the whole patcher (a Tcl
        panic), and a cancelled read carries on after the window has gone
        (src/vv_tk_inbox.py).  Its value or its error comes back through a
        queue, which only this main thread reads.

        Pumping the event loop here is what keeps the window painting and the
        progress bar moving, which is the whole point: the same call made
        directly would leave the patcher looking hung for its whole duration.
        """
        # Cancel and the close button (the owner, v1.35.97: a "Checking the logs" wait on a large village
        # on a busy computer could not be closed).  Work that only reads -- its message says "Nothing is
        # changed." or the caller passes cancellable=True -- stops at once: its result is thrown away (the
        # worker finishes on its own, reading only) and WaitCancelled goes up to report_callback_exception,
        # which says nothing was changed.  Work that writes files carries on, so no game folder or save is
        # ever left half-written, and the window says so.
        if cancellable is None:
            cancellable = "Nothing is changed" in message
        state = {"cancelled": False}

        def cancel() -> None:
            if cancellable:
                state["cancelled"] = True
            else:
                wait.cannot_stop(message + "\n\nThis changes files, so it cannot stop partway\nwithout leaving "
                                 "them half done. This window\ncloses by itself when it finishes.")

        try:
            held = self.grab_current()
        except (KeyError, tk.TclError):
            held = None
        wait = WaitWindow(self, "Please wait", message, on_cancel=cancel)
        # The wait window's own close is disabled, but that does nothing for the
        # ROOT window: while this pumps the event loop, closing the app from its
        # title bar or the taskbar would run App._close, destroy every widget,
        # and leave the worker running against a dead UI. Suppress the root's
        # close handler for the duration and restore it afterwards.
        previous_close = self.protocol("WM_DELETE_WINDOW")
        self.protocol("WM_DELETE_WINDOW", lambda: None)
        outcome: queue.SimpleQueue = queue.SimpleQueue()

        def run() -> None:                  # the worker: never touches Tk
            try:
                outcome.put(("value", work()))
            except BaseException as exc:  # re-raised on the main thread below
                outcome.put(("error", exc))

        threading.Thread(target=run, daemon=True).start()
        ended = None
        try:
            while ended is None and not state["cancelled"]:
                try:
                    ended = outcome.get_nowait()
                except queue.Empty:
                    self.update()
                    time.sleep(WAIT_POLL_SECONDS)
        finally:
            wait.close()
            self.protocol("WM_DELETE_WINDOW", self._close)
        if state["cancelled"]:
            if held is not None and held is not self:
                _regrab(held)               # the dialog that started the work is modal again
            raise WaitCancelled()
        kind, value = ended
        if kind == "error":
            raise value
        return value

    def report_callback_exception(self, exc, val, tb) -> None:
        """An error no handler caught, from a button or a "Please wait" worker: shown, never silent (the
        patcher has no console).  A cancelled read-only wait is not an error."""
        if isinstance(val, WaitCancelled):
            try:
                self.status_var.set("Cancelled. Nothing was changed.")
            except (AttributeError, tk.TclError):
                pass
            return
        super().report_callback_exception(exc, val, tb)
        try:
            messagebox.showerror("Virtual Villagers Fun Patcher",
                                 f"Something went wrong, and that step stopped.\n\n{val.__class__.__name__}: {val}",
                                 parent=self)
        except tk.TclError:
            pass

    def _build_ui(self) -> None:
        viewport = ttk.Frame(self)
        viewport.pack(fill="both", expand=True)
        style = ttk.Style(self)
        # The long "Check logs automatically" label wraps, so the "?" beside
        # it stays inside the window.
        style.configure("Wrapped.TCheckbutton", wraplength=760)
        style.configure("Picture.TRadiobutton", wraplength=760)     # the Upscaling tab's styles (inside the 940-pixel page)
        self.content_canvas = tk.Canvas(
            viewport,
            background=style.lookup("TFrame", "background"),
            borderwidth=0,
            highlightthickness=0,
        )
        # Both bars always shown, grayed while the page fits that way (the owner, 2026-12-12).
        scrollbar = scroll_both.AlwaysScrollbar(
            viewport,
            orient="vertical",
            command=self.content_canvas.yview,
        )
        self.content_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.content_scrollbar = scrollbar
        self.content_canvas.pack(side="left", fill="both", expand=True)
        # Content wider than the window keeps its width; this bar reaches the rest.
        self.content_xbar = horizontal_bar(self.content_canvas)

        outer = ttk.Frame(self.content_canvas, padding=18)
        self.content_frame = outer
        self.content_window = self.content_canvas.create_window(
            (0, 0),
            window=outer,
            anchor="nw",
        )
        outer.bind("<Configure>", self._content_resized)
        self.content_canvas.bind("<Configure>", self._viewport_resized)
        self.bind_all("<MouseWheel>", self._scroll_content)

        title_row = ttk.Frame(outer)
        title_row.pack(anchor="w")
        # Beside the title: the chosen game's icon at 64 px (_show_game_icon), else the island.
        self._title_icon_labels = []
        left = ttk.Label(title_row, image=self._title_icon)
        left.pack(side="left", padx=(0, 6))
        self._title_icon_labels.append(left)
        ttk.Label(
            title_row,
            text="Virtual Villagers Fun Patcher",
            font=("Segoe UI", 18, "bold"),
        ).pack(side="left")
        right = ttk.Label(title_row, image=self._title_icon)
        right.pack(side="left", padx=(6, 0))
        self._title_icon_labels.append(right)
        credit_row = ttk.Frame(outer)
        credit_row.pack(anchor="w", pady=(2, 4))
        ttk.Label(credit_row, image=self.island_inline).pack(side="left", padx=(0, 4))
        ttk.Label(
            credit_row,
            text="Created with Codex AI. Made with love by Lorsieab2 :)",
        ).pack(side="left")
        ttk.Label(credit_row, image=self.island_inline).pack(side="left", padx=(4, 0))
        proofread_row = ttk.Frame(outer)
        proofread_row.pack(anchor="w", pady=(0, 4))
        ttk.Label(
            proofread_row,
            text="Proofread by Claude AI",
        ).pack(side="left")
        blurb_row = ttk.Frame(outer)
        blurb_row.pack(fill="x", pady=(0, 10))
        # The link is packed FIRST so it keeps its full width and the
        # description takes whatever is left; packing it second would let a
        # long description squeeze it off the edge on a narrow window.
        update_box = ttk.Frame(blurb_row)
        update_box.pack(side="right", anchor="ne", padx=(12, 0))
        ttk.Label(update_box, text=PATCHER_VERSION).pack(anchor="e")
        updates_row = ttk.Frame(update_box)
        updates_row.pack(anchor="e", pady=(2, 0))
        self._folder_link(
            updates_row, "Check for updates", self._open_releases_page
        ).pack(side="left")
        self._help_button(updates_row, "check_for_updates").pack(side="left", padx=(4, 0))
        ttk.Label(
            blurb_row,
            text="Creates a verified complete copy of each game folder and adds the modified EXE there. Originals are never replaced.",
            wraplength=700,
            justify="left",
        ).pack(side="left", anchor="nw")
        ttk.Label(
            outer,
            text=(
                "VV5 population safety: unconverted Heathens already occupy villager slots. "
                "Births reserve room for them; converting a Heathen reuses that same record "
                "and can still occur when every physical slot is occupied."
            ),
            wraplength=880,
            foreground="#8a4b08",
        ).pack(anchor="w", pady=(0, 10))

        sections = ttk.Notebook(outer)
        sections.pack(fill="both", expand=True)
        patches_tab = ttk.Frame(sections, padding=(0, 10, 0, 0))
        tools_tab = ttk.Frame(sections, padding=14)
        picture_tab = ttk.Frame(sections, padding=14)
        sections.add(patches_tab, text="Patches")
        sections.add(tools_tab, text="Tools")
        sections.add(picture_tab, text="Upscaling")
        self._build_tools_tab(tools_tab)
        self._build_picture_tab(picture_tab)

        mode_box = ttk.LabelFrame(patches_tab, text="Population mode", padding=10)
        mode_box.pack(fill="x", pady=(0, 10))
        for row, mode in enumerate(self.patch_modes):
            mode_choice = ttk.Frame(mode_box)
            mode_choice.grid(row=row, column=0, sticky="nw", padx=(0, 10), pady=3)
            ttk.Radiobutton(
                mode_choice,
                text=mode.name,
                value=mode.id,
                variable=self.patch_mode_var,
                command=self._mode_changed,
            ).pack(side="left")
            self._help_button(
                mode_choice, vv_how_to_use.mode_key(mode.id), mode.name
            ).pack(side="left", padx=(4, 0))
            ttk.Label(mode_box, text=mode.description, wraplength=620).grid(
                row=row, column=1, sticky="w", pady=3
            )
        self.mode_detail_var = tk.StringVar()
        ttk.Label(
            mode_box,
            textvariable=self.mode_detail_var,
            wraplength=850,
            foreground="#245a9a",
        ).grid(row=len(self.patch_modes), column=0, columnspan=2, sticky="w", pady=(7, 0))
        fun_row = len(self.patch_modes) + 1
        ttk.Separator(mode_box).grid(row=fun_row, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(mode_box, text="Additional fun patches").grid(row=fun_row + 1, column=0, sticky="nw", pady=3)
        fun_actions = ttk.Frame(mode_box)
        fun_actions.grid(row=fun_row + 1, column=1, sticky="w", pady=(0, 5))
        ttk.Button(
            fun_actions,
            text="Select All Patches",
            command=self._select_all_fun_patches,
        ).pack(side="left")
        self._help_button(fun_actions, "select_all").pack(side="left", padx=(2, 0))
        ttk.Button(
            fun_actions,
            text="Default Patches",
            command=self._default_fun_patches,
        ).pack(side="left", padx=(8, 0))
        self._help_button(fun_actions, "default_patches").pack(side="left", padx=(2, 0))
        ttk.Button(
            fun_actions,
            text="Owner's Defaults",
            command=self._owners_default_fun_patches,
        ).pack(side="left", padx=(8, 0))
        self._help_button(fun_actions, "owners_defaults").pack(side="left", padx=(2, 0))
        ttk.Button(
            fun_actions,
            text="Deselect All Patches",
            command=self._deselect_all_fun_patches,
        ).pack(side="left", padx=(8, 0))
        self._help_button(fun_actions, "deselect_all").pack(side="left", padx=(2, 0))
        # The owner: "put a button to easily tick and untick certain patches in all 5 games.
        # like in a separate settings menu."  On a row of its own: beside the four buttons above,
        # the row is wider than the window.  Its five settings (each with its "?") flow onto as many
        # lines as the window needs, like words in a paragraph: on one line they were about 1,270
        # pixels wide, so at the usual 940-pixel window the sliders were cut off (the owner, 2026-11-11).
        fun_settings = ttk.Frame(mode_box)
        fun_settings.grid(row=fun_row + 2, column=1, sticky="ew", pady=(0, 5))
        selection_group = ttk.Frame(fun_settings)
        selection_group.pack(side="left", padx=(0, 16))
        ttk.Button(
            selection_group,
            text="Patch Selection Settings...",
            command=self._open_patch_selection_settings,
        ).pack(side="left")
        self._help_button(selection_group, "patch_selection_settings").pack(side="left", padx=(2, 0))
        # Use Unicode Font (overrides in-game fonts): the typeface it draws with (the owner, 2026-11-01:
        # "a font picker defaulting to Segoe UI").  Written beside the companion at the next patch.  Its box is in
        # the Settings window beside each game's Use Unicode Font row (_fill_unicode_font_settings).
        # The multiplier sliders live on their own page, Difficulty Sliders (the owner, 2026-11-18): the patch rows
        # stay here, and this button opens the page (_open_difficulty_sliders).
        sliders_group = ttk.Frame(fun_settings)
        sliders_group.pack(side="left", padx=(0, 16))
        ttk.Button(sliders_group, text=gui_text(DIFFICULTY_SLIDERS_BUTTON),
                   command=self._open_difficulty_sliders).pack(side="left")
        self._help_button(sliders_group, "difficulty_sliders").pack(side="left", padx=(2, 0))
        # What patches use follows the slider, whichever way it is moved (slider, box, settings, Owner's Defaults).
        self.louder_flutes_var.trace_add("write", lambda *_args: self._louder_flutes_changed())
        self._louder_flutes_changed()       # the saved number, loaded before the window was built
        self.island_frequency_var.trace_add("write", lambda *_args: self._island_frequency_changed())
        self._island_frequency_changed()    # the saved number, loaded before the window was built
        self.event_replace_var.trace_add("write", lambda *_args: self._event_replace_changed())
        self._event_replace_changed()       # the saved number, loaded before the window was built
        for slider in RUNTIME_SLIDERS:
            variable = self.runtime_slider_vars[slider.key]
            variable.trace_add("write", lambda *_args, key=slider.key: self._runtime_slider_changed(key))
            self._runtime_slider_changed(slider.key)    # the saved number, loaded before the window was built
        self.max_divine_energy_var.trace_add("write", lambda *_args: self._max_divine_energy_changed())
        self._max_divine_energy_changed()   # the saved number, loaded before the window was built
        # Village Solidarity's strength is on the Difficulty Sliders page (the owner's v1.35.97 decision); what the
        # patch writes follows it however it is moved.
        # (the saved number was set for the patch when the settings were read)
        self.solidarity_var.trace_add("write", lambda *_args: self._solidarity_changed())
        # Heathen Tribe Expansion and Evolution's settings (its Settings window): what the patch writes follows them.
        for variable in (self.heathen_births_var, self.heathen_arrivals_on_var, self.heathen_arrivals_var,
                         self.heathen_show_var, self.heathen_keep_blue_var, self.heathen_stop_after_last_var,
                         self.heathen_tribe_on_var,
                         self.heathen_tribe_var, self.heathen_room_var, self.heathen_change_var,
                         self.heathen_busy_var):
            variable.trace_add("write", lambda *_args: self._heathen_evolution_changed())
        self._heathen_evolution_changed()   # the saved settings, loaded before the window was built
        # The Upscaling tab's fit, filter switch and style: what the patch writes follows them.
        for game, _title in PICTURE_GAMES:
            filter_var = App._upscaling_filter_var(self, game)
            if filter_var is not None:
                filter_var.trace_add("write", lambda *_args, game=game: self._upscaling_filter_ticked(game))
            self._upscaling_filter_ticked(game)
        for variable in list(self.picture_style_vars.values()) + list(self.upscaling_fit_vars.values()):
            variable.trace_add("write", lambda *_args: self._picture_styles_changed())
        self._picture_styles_changed()
        for variable in self.picture_strength_vars.values():
            variable.trace_add("write", lambda *_args: self._picture_strengths_changed())
        self._picture_strengths_changed()
        for variable in self.picture_hd_vars.values():
            variable.trace_add("write", lambda *_args: self._picture_hd_changed())
        self._picture_hd_changed()
        self.skin_tone_preferred_var.trace_add("write", lambda *_args: self._skin_tone_preferred_changed())
        self._skin_tone_preferred_changed()
        for variable in (self.skin_tone_random_var, self.skin_tone_random_percent_var):
            variable.trace_add("write", lambda *_args: self._skin_tone_random_changed())
        self._skin_tone_random_changed()
        for variable in self.skin_tone_twins_vars:
            variable.trace_add("write", lambda *_args: self._skin_tone_twins_changed())
        self._skin_tone_twins_changed()
        # Each setting stays whole (its label, box or slider and "?" together) and goes to the next line
        # when it no longer fits; the row asks only for its widest setting, so it never widens the page.
        vv_genealogy_window.flow_row(fun_settings, natural=False)
        self.fun_settings_row = fun_settings
        # The owner's rule: under every description, in bold, which other
        # patches must be on for this one (and which need this one).
        requirement_font = tkfont.nametofont("TkDefaultFont").copy()
        requirement_font.configure(weight="bold")
        description_font = tkfont.nametofont("TkDefaultFont")
        description_background = ttk.Style().lookup("TLabelframe", "background") or self.cget("background")
        # One tab per game (and one for the shared patches). A single page holding every patch
        # description grew past 32,767 px, the largest coordinate a Windows child window can
        # have, and everything below that line (the folder choosers, the buttons) stopped being
        # painted. Only the tallest tab counts toward the page height now.
        self.patch_pages = ttk.Notebook(mode_box)
        self.patch_pages.grid(row=fun_row + 3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        styles = (requirement_font, description_font, description_background)
        # Each game's search box, by tab name: (its text, its list, every row of the tab).
        self.patch_searches: dict[str, tuple[tk.StringVar, VirtualList, list]] = {}
        self.player_event_sections: dict[int, vv_player_events_ui.PlayerEventsSection] = {}
        for header, patches in group_fun_patches(self.builds, self.fun_patches):
            page = ttk.Frame(self.patch_pages, padding=(10, 6, 10, 6))
            game_name = header.removeprefix("Virtual Villagers - ")
            self.patch_pages.add(page, text=game_name)
            shared = header == "Shared / All Games"
            ttk.Label(
                page,
                text=header,
                font=("Segoe UI", 10, "bold"),
            ).pack(anchor="w", pady=(0, 2))
            rows = []
            island_rows, island_filters = [], []
            for patch in patches:
                if patch.id in SHARP_PICTURE_IDS:
                    continue            # the AI 4K Filter's switch is on the Upscaling tab (the owner, 2026-12-11)
                label = patch.name if shared else f"{patch.name} ({game_name})"
                # Each row's "?" key is registered and its guide checked now,
                # so a missing guide still fails while the window is built.
                # The row's widgets are made only when it scrolls into view.
                key = vv_how_to_use.patch_key(patch.id)
                vv_how_to_use.guide(key, label)
                self.help_keys.add(key)
                kind = None if shared else island_event_section_kind(patch.id)
                settings = PATCH_SETTINGS_ROWS.get(patch.id.split("_", 1)[-1])
                if settings is not None:
                    fill = getattr(self, settings[0])
                    self._register_patch_settings(patch.id, label, fill, settings[1])
                if kind == "filter":
                    island_filters.append(patch)
                elif kind == "row":
                    island_rows.append((patch, label, key))
                else:
                    rows.append((patch, label, key))
            rows = place_after_classic(rows)
            # The owner: "add a search bar per-game for each patch (name only)".
            search_row = ttk.Frame(page)
            search_row.pack(fill="x", pady=(0, 4))
            ttk.Label(search_row, text="Search patch names:").pack(side="left")
            search_var = tk.StringVar()
            ttk.Entry(search_row, textvariable=search_var, width=40).pack(side="left", padx=(6, 0))
            self._help_button(search_row, "patch_search").pack(side="left", padx=(4, 0))
            listing = VirtualList(
                page, rows,
                lambda frame, row, styles=styles: self._build_patch_row(frame, row, styles),
            )
            listing.pack(fill="x")
            self.patch_searches[game_name] = (search_var, listing, rows)
            if island_rows or island_filters:
                self._build_island_events_section(page, game_name, island_rows, island_filters, styles)
            search_var.trace_add(
                "write",
                lambda *_args, name=game_name: self._filter_patch_page(name),
            )
        mode_box.columnconfigure(1, weight=1)

        output_box = ttk.LabelFrame(patches_tab, text="Modded output location", padding=10)
        output_box.pack(fill="x", pady=(0, 10))
        ttk.Entry(output_box, textvariable=self.output_root_var).grid(
            row=0, column=0, sticky="ew", padx=(0, 8)
        )
        ttk.Button(
            output_box,
            text="Choose Folder...",
            command=self._browse_output_root,
        ).grid(row=0, column=1)
        self._help_button(output_box, "output_location").grid(row=0, column=2, padx=(4, 0))
        ttk.Label(
            output_box,
            text=(
                "Choose the parent folder for the generated copies. Each result is written "
                "inside it as '(Game name) - Modded'. Leave blank to place each copy beside "
                "its supplied original folder."
            ),
            wraplength=850,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(7, 0))
        output_box.columnconfigure(0, weight=1)

        notebook = ttk.Notebook(patches_tab)
        notebook.pack(fill="both", expand=True)
        single_tab = ttk.Frame(notebook, padding=14)
        all_tab = ttk.Frame(notebook, padding=14)
        notebook.add(single_tab, text="One Game")
        notebook.add(all_tab, text="All 5 Games")
        self._build_single_tab(single_tab)
        self._build_all_tab(all_tab)

        status_box = ttk.LabelFrame(outer, text="Status", padding=10)
        status_box.pack(fill="x", pady=(10, 0))
        ttk.Label(
            status_box,
            textvariable=self.status_var,
            wraplength=850,
            justify="left",
        ).pack(anchor="w")
        self.open_button = ttk.Button(
            status_box,
            text="Open Game Folder",
            command=self._open_output,
            state="disabled",
        )
        self.open_button.pack(side="right", anchor="e", pady=(8, 0))
        self._help_button(status_box, "open_game_folder").pack(
            side="right", anchor="e", padx=(0, 4), pady=(8, 0)
        )

    def _build_island_events_section(self, page, game_name: str, island_rows: list, filters: list,
                                     styles) -> None:
        """The game's Island Events section (the owner, 2026-11-15): the More Island Events and Creator row, then the
        island-event rows (More Island Events, the Isola Grand Event Collection, Content Notes) in a list of their
        own.  Its rows are the same rows as everywhere: the same variables, guides and rules.  The row's settings --
        the content filters, the partner-carry setting, the Custom Island Event Library and Player Events -- are in
        its Settings window (the owner, 2026-11-19: "the patches should be the focus")."""
        requirement_font, description_font, background = styles
        box = ttk.LabelFrame(page, text=f"Island Events ({game_name})", padding=(8, 4, 8, 6))
        box.pack(fill="x", pady=(8, 0))
        order = {tail: k for k, tail in enumerate(ISLAND_EVENT_SECTION_ROWS)}
        island_rows = sorted(island_rows, key=lambda r: order.get(r[0].id.split("_", 1)[1], len(order)))
        joined = [r[0].id for r in island_rows if r[0].id.split("_", 1)[1] in MIE_CREATOR_ROWS]
        ids = [r[0].id for r in island_rows] + [p.id for p in filters]
        game = next((int(i[2]) for i in ids if len(i) > 3 and i[:2] == "vv" and i[2] in "12345"), None)
        settings_key = f"vv{game}_mie"
        if game is not None:
            self._register_patch_settings(
                settings_key, f"{MIE_CREATOR_NAME} ({game_name})",
                lambda frame, g=game, n=game_name, j=tuple(joined), f=tuple(filters):
                    self._fill_mie_settings(frame, g, n, j, f, requirement_font),
                ("event_replace_percent", "partner_carry_percent", "custom_island_event_library",
                 "island_event_content_filters"))
        if joined:
            self._build_mie_creator(box, game_name, joined, requirement_font, settings_key)
        elif game is not None and filters:
            head = ttk.Frame(box)
            head.pack(fill="x", pady=(2, 2))
            self._settings_button(head, settings_key).pack(side="left")
        if island_rows:
            listing = VirtualList(
                box, island_rows,
                lambda frame, row, styles=styles: self._build_patch_row(frame, row, styles),
            )
            listing.pack(fill="x", padx=(20 if joined else 0, 0))

    def _register_patch_settings(self, key: str, title: str, fill, help_keys=()) -> None:
        """A patch's Settings window: its title and what fills it (`fill(frame)`), opened by _open_patch_settings.
        Its "?" guides are checked now, while the window is built, as every "?" on the page is."""
        for help_key in help_keys:
            vv_how_to_use.guide(help_key)
            self.help_keys.add(help_key)
        if not hasattr(self, "_patch_settings"):
            self._patch_settings = {}
        self._patch_settings[key] = (title, fill)

    def _settings_button(self, parent, key: str):
        """The "Settings..." button beside a patch's "?": opens that patch's own settings window."""
        return ttk.Button(parent, text=PATCH_SETTINGS_BUTTON, command=lambda: self._open_patch_settings(key))

    def _open_patch_settings(self, key: str) -> tk.Toplevel:
        """A patch's Settings window (one per patch; a second click brings it forward).  It holds the patcher the
        Windows way while open (_hold, as every dialog), and everything in it saves as it did on the main page."""
        windows = getattr(self, "_patch_settings_windows", None)
        if windows is None:
            windows = self._patch_settings_windows = {}
        existing = windows.get(key)
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            existing.focus_set()
            return existing
        title, fill = self._patch_settings[key]
        dialog, frame = self._scrolling_dialog(f"{title} - {PATCH_SETTINGS_BUTTON.rstrip('.')}")
        windows[key] = dialog
        ttk.Label(frame, text=title, font=("Segoe UI", 10, "bold"), wraplength=640).pack(anchor="w")
        closers = []                    # what must happen before the window goes (Player Events saves its boxes)
        dialog._vvfp_closers = closers
        fill(frame)

        def close() -> None:
            for closer in closers:
                try:
                    closer()
                except (tk.TclError, OSError):
                    pass
            dialog.destroy()

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(14, 0))
        ttk.Button(buttons, text="Close", command=close).pack(side="right")
        dialog.protocol("WM_DELETE_WINDOW", close)
        dialog.bind("<Escape>", lambda _event: close())
        dialog.close = close
        dialog.grab_set()                       # the patcher's _hold: the Windows way
        return dialog

    def _fill_unicode_font_settings(self, frame) -> None:
        """Use Unicode Font's typeface (one face shared by every game that has the patch)."""
        font_group = ttk.Frame(frame)
        font_group.pack(fill="x", pady=(8, 0))
        ttk.Label(font_group, text="Unicode Font:").pack(side="left", padx=(0, 4))
        try:
            families = sorted({f for f in tkfont.families(self) if f and not f.startswith("@")}, key=str.casefold)
        except tk.TclError:
            families = [UNICODE_FONT_DEFAULT_FACE]
        unicode_font_box = ttk.Combobox(font_group, textvariable=self.unicode_font_var, values=families, width=28)
        unicode_font_box.pack(side="left")
        unicode_font_box.bind("<<ComboboxSelected>>", lambda _e: self._unicode_font_changed())
        unicode_font_box.bind("<FocusOut>", lambda _e: self._unicode_font_changed())
        self._help_button(font_group, "unicode_font").pack(side="left", padx=(2, 0))
        # a face typed and the window closed at once is taken too, as leaving the box takes it
        getattr(frame.winfo_toplevel(), "_vvfp_closers", []).append(self._unicode_font_changed)

    def _fill_mie_settings(self, frame, game: int, game_name: str, joined: tuple, filters: tuple,
                           requirement_font) -> None:
        """The More Island Events and Creator row's settings: "A man may carry the baby by chance", the game's Custom
        Island Event Library, the content filters and Player Events, each saved as it was on the main page."""
        if joined:
            # More Island Events' and the Isola Grand Event Collection's events both come only in a replaced natural
            # event's place: one chance for both (story_collection.inc sc_replace_percent).
            self._build_event_replace(frame)
        if any(i.endswith("_more_island_events") for i in joined):
            self._build_partner_carry(frame)
        if joined:
            # The event creator (the owner, 2026-11-16: with "More Island Events and Creator").
            creator = ttk.Frame(frame)
            creator.pack(fill="x", pady=(8, 0))
            # this game's library (Codex, #775): its own events and save folder, not the first game's
            build = self._build_of_game(game)
            library = ttk.Button(creator, text="Custom Island Event Library...",
                                 command=lambda b=build: vv_cie_library_window.open_cie_library(self, b))
            library.pack(side="left")
            frame.winfo_toplevel().library = (build, library)
            self._help_button(creator, "custom_island_event_library").pack(side="left", padx=(2, 0))
        if filters:
            head = ttk.Frame(frame)
            head.pack(fill="x", pady=(10, 2))
            ttk.Label(head, text="Content filters (added events only)", font=requirement_font).pack(side="left")
            self._help_button(head, "island_event_content_filters").pack(side="left", padx=(4, 0))
            ttk.Label(frame, text=ISLAND_EVENT_FILTERS_NOTE, wraplength=640, justify="left").pack(anchor="w",
                                                                                                  pady=(0, 4))
            grid = ttk.Frame(frame)
            grid.pack(fill="x")
            filters = sorted(filters, key=lambda p: p.id)
            half = (len(filters) + 1) // 2
            for k, patch in enumerate(filters):
                # A tick and its words beside it, wrapped to the column (a long name never runs off the window); a
                # click on the words ticks it too.
                cell = ttk.Frame(grid)
                cell.grid(row=k % half, column=k // half, sticky="nw", padx=(0, 12), pady=1)
                variable = self.fun_patch_vars[patch.id]
                ttk.Checkbutton(cell, variable=variable, command=self._fun_patch_changed).pack(side="left",
                                                                                             anchor="n")
                words = ttk.Label(cell, text=patch.name.removeprefix("Content Filter: "), wraplength=270,
                                  justify="left")
                words.pack(side="left", anchor="n")
                words.bind("<Button-1>", lambda _e, v=variable: (v.set(not v.get()), self._fun_patch_changed()))
        self._build_player_events(frame, game, requirement_font)

    def _build_player_events(self, box, game: int, requirement_font) -> None:
        """Player Events (src/vv_player_events_ui.py): the player's own event files, the AI prompt and the tone
        reference, at the end of the More Island Events and Creator row's Settings window."""
        # Built only when asked for: its forty-odd controls are long.  Its settings live in its own file, so a
        # patch made without opening it installs what was chosen last time.
        holder = ttk.Frame(box)
        holder.pack(fill="x", pady=(10, 0))
        head = ttk.Frame(holder)
        head.pack(fill="x")
        ttk.Label(head, text="Player Events", font=requirement_font).pack(side="left")
        window = box.winfo_toplevel()

        def forget() -> None:
            # The window is going: its boxes are written now, and the patch reads the files (_save_player_events).
            section = self.player_event_sections.pop(game, None)
            if section is not None:
                section.save_rules()
                section.save()

        def show() -> None:
            head.destroy()
            try:
                self.player_event_sections[game] = vv_player_events_ui.PlayerEventsSection(holder, game,
                                                                                           requirement_font)
            except OSError as exc:
                ttk.Label(holder, text=f"Player Events could not open their folder: {exc}",
                          wraplength=640).pack(anchor="w")
                return
            getattr(window, "_vvfp_closers", []).append(forget)

        ttk.Button(head, text="Show Player Events...", command=show).pack(side="left", padx=(8, 0))

    def _build_of_game(self, number: int):
        """A build of game `number` (1-5), for the tools that open on one game; None when there is none."""
        for build in self.builds:
            try:
                if vv_tribe_rename.game_for_title(build.title).number == number:
                    return build
            except vv_tribe_rename.RenameError:
                continue
        return None

    def _build_mie_creator(self, box, game_name: str, joined: list[str], requirement_font,
                           settings_key: str) -> None:
        """The game's "More Island Events and Creator" row: one tick for every added island event -- ticked while
        any of its rows is, and ticking or unticking it ticks or unticks them all (their prerequisites follow as
        for any tick).  Its rows below keep their own ticks, defaults and rules."""
        master = tk.BooleanVar(value=any(self.fun_patch_vars[i].get() for i in joined))

        def follow(*_args) -> None:
            value = any(self.fun_patch_vars[i].get() for i in joined)
            if master.get() != value:
                master.set(value)

        def ticked() -> None:
            value = master.get()               # read once: each row set below moves the tick (follow)
            for i in joined:
                self.fun_patch_vars[i].set(value)
            self._fun_patch_changed()

        for i in joined:
            self.fun_patch_vars[i].trace_add("write", follow)
        head = ttk.Frame(box)
        head.pack(fill="x", pady=(2, 2))
        ttk.Checkbutton(head, text=f"{MIE_CREATOR_NAME} ({game_name})", variable=master,
                        command=ticked).pack(side="left")
        self._help_button(head, "more_island_events_and_creator").pack(side="left", padx=(4, 0))
        settings = self._settings_button(head, settings_key)
        settings.pack(side="left", padx=(4, 0))
        self._patch_settings_buttons = getattr(self, "_patch_settings_buttons", []) + [(settings, settings_key)]
        ttk.Label(box, text=important_line(settings_key).strip("*"), wraplength=620, justify="left",
                  font=(requirement_font.actual("family"), requirement_font.actual("size"), "bold")
                  if hasattr(requirement_font, "actual") else ("Segoe UI", 9, "bold"),
                  foreground=IMPORTANT_COLOR).pack(anchor="w")
        ttk.Label(box, text=MIE_CREATOR_NOTE, wraplength=620, justify="left",
                  font=requirement_font).pack(anchor="w", pady=(0, 4))
        # each game's row: its tick, what a click on it does, and the rows it ticks
        self._mie_creator_rows = getattr(self, "_mie_creator_rows", []) + [(master, ticked, tuple(joined))]

    def _build_event_replace(self, box) -> None:
        """The island event replacement chance (the owner, 2026-12-05: "Slider, 50% in OD"): how often each natural
        island event is one of the patcher's new events instead -- More Island Events', the Isola Grand Event
        Collection's or the Living Event Engine's -- a slider and a box to type in, 0 to 100
        percent in steps of 5, 30 unless moved (Owner's Defaults 50).  One number for every game."""
        group = ttk.Frame(box)
        group.pack(fill="x", pady=(8, 0))
        # a number typed and the window closed at once is kept to a step of 5 and saved, as leaving the box does
        getattr(box.winfo_toplevel(), "_vvfp_closers", []).append(
            lambda: (self.event_replace_var.set(self._event_replace()), self._save_settings()))
        ttk.Label(group, text=EVENT_REPLACE_LABEL).pack(side="left", padx=(0, 4))
        tk.Scale(group, variable=self.event_replace_var, orient="horizontal", from_=EVENT_REPLACE_RANGE[0],
                 to=EVENT_REPLACE_RANGE[-1], resolution=EVENT_REPLACE_RANGE.step, length=160, showvalue=False,
                 command=lambda _value: self._save_settings()).pack(side="left")
        entry = ttk.Spinbox(group, from_=EVENT_REPLACE_RANGE[0], to=EVENT_REPLACE_RANGE[-1],
                            increment=EVENT_REPLACE_RANGE.step, width=5, textvariable=self.event_replace_var,
                            command=self._save_settings)
        entry.pack(side="left", padx=(6, 0))
        entry.bind("<FocusOut>", lambda _e: (self.event_replace_var.set(self._event_replace()), self._save_settings()))
        entry.bind("<Return>", lambda _e: (self.event_replace_var.set(self._event_replace()), self._save_settings()))
        self._help_button(group, "event_replace_percent").pack(side="left", padx=(4, 0))

    def _build_partner_carry(self, box) -> None:
        """"A man may carry the baby by chance" (the owner, 2026-11-16: "Or the player sets it!"): with More Island
        Events, how often the partner carries instead in a couple's pregnancy of a new event that allows it -- a
        slider and a box to type in, 0 to 100 percent, 10 unless moved (Owner's Defaults 10 too).  0: never by
        chance (an event's own reason, or a choice, still can)."""
        group = ttk.Frame(box)
        group.pack(fill="x", pady=(8, 0))
        # a number typed and the window closed at once is kept within 0 to 100 and saved, as leaving the box does
        getattr(box.winfo_toplevel(), "_vvfp_closers", []).append(
            lambda: (self.partner_carry_var.set(self._partner_carry()), self._save_settings()))
        ttk.Label(group, text="A man may carry the baby by chance (%):").pack(side="left", padx=(0, 4))
        tk.Scale(group, variable=self.partner_carry_var, orient="horizontal", from_=PARTNER_CARRY_RANGE[0],
                 to=PARTNER_CARRY_RANGE[-1], resolution=1, length=160, showvalue=False,
                 command=lambda _value: self._save_settings()).pack(side="left")
        entry = ttk.Spinbox(group, from_=PARTNER_CARRY_RANGE[0], to=PARTNER_CARRY_RANGE[-1], increment=1, width=5,
                            textvariable=self.partner_carry_var, command=self._save_settings)
        entry.pack(side="left", padx=(6, 0))
        entry.bind("<FocusOut>", lambda _e: (self.partner_carry_var.set(self._partner_carry()), self._save_settings()))
        entry.bind("<Return>", lambda _e: (self.partner_carry_var.set(self._partner_carry()), self._save_settings()))
        self._help_button(group, "partner_carry_percent").pack(side="left", padx=(4, 0))

    def _build_patch_row(self, frame, row, styles) -> None:
        """Draw one patch: its checkbox and "?", its description with **bold** dependencies, and
        the requirement line.  The checkbox reads the patch's variable, so a row drawn later shows
        whatever the selection is by then."""
        patch, label, key = row
        requirement_font, description_font, background = styles
        frame.columnconfigure(0, weight=1)
        patch_row = ttk.Frame(frame)
        patch_row.grid(row=0, column=0, sticky="w", pady=3)
        button = ttk.Checkbutton(
            patch_row,
            text=label,
            variable=self.fun_patch_vars[patch.id],
            command=self._fun_patch_changed,
        )
        if patch.id in TITLE_COLOURS:
            title_style, colour = TITLE_COLOURS[patch.id]
            ttk.Style(patch_row).configure(title_style, foreground=colour)
            button.configure(style=title_style)
        button.pack(side="left")
        self._help_button(patch_row, key, label).pack(side="left", padx=(4, 0))
        if patch.id in getattr(self, "_patch_settings", {}):
            # its settings in a window of their own, enabled whether or not the row is ticked (as they were), except
            # the rows whose settings mean something only while they are on
            settings_button = self._settings_button(patch_row, patch.id)
            settings_button.pack(side="left", padx=(4, 0))
            if patch.id.split("_", 1)[-1] in PATCH_SETTINGS_ONLY_WHEN_TICKED:
                self._settings_follow_tick(settings_button, patch.id)
        line = 1
        big = island_event_big_warning(patch.id)
        if big is not None:
            ttk.Label(frame, text=big, wraplength=620, justify="left", foreground=ADVISORY_COLOUR,
                      font=("Segoe UI", 12, "bold")).grid(row=line, column=0, sticky="w", pady=(0, 2))
            line += 1
        # The island-event rows' content advisory, in red (the owner, 2026-11-15), and the note outside the red.
        advisory = island_event_advisory(patch.id)
        if advisory is not None:
            ttk.Label(frame, text=advisory[0], wraplength=620, justify="left",
                      foreground=ADVISORY_COLOUR).grid(row=line, column=0, sticky="w", pady=(0, 2))
            line += 1
            if advisory[1]:
                ttk.Label(frame, text=ISLAND_EVENT_INFO_NOTE, wraplength=620,
                          justify="left").grid(row=line, column=0, sticky="w", pady=(0, 2))
                line += 1
        description = shown_description(patch, patch.id in getattr(self, "_patch_settings", {}))
        RichDescription(frame, description, 620, requirement_font,
                        description_font, background).grid(row=line, column=0, sticky="w", pady=(0, 3))
        ttk.Label(
            frame,
            text=patch_requirement_text(patch, self.fun_patches),
            wraplength=620,
            font=requirement_font,
        ).grid(row=line + 1, column=0, sticky="w", pady=(0, 6))
        # A patch that can never be built with another: greyed, with the reason, while the
        # other is ticked (refresh_conflict_rows).
        if any(conflict_ids(other) and (other.id == patch.id or patch.id in conflict_ids(other))
               for other in self.fun_patches):
            reason = ttk.Label(frame, text="", wraplength=620, font=styles[0], foreground="#9a3412")
            reason.grid(row=line + 2, column=0, sticky="w", pady=(0, 6))
            self._conflict_rows[patch.id] = (button, reason)
            refresh_conflict_rows(self)

    def _open_releases_page(self) -> None:
        """Open the project's GitHub page. No version check, by design.

        This used to ask GitHub for the newest tag and compare it against the
        build, which meant version parsing, prerelease ordering, a request
        timeout and a failure path for every way a network call can fail. The
        repository page already shows the latest release, and the build version is
        printed directly under this link, so the comparison is the player's to
        make and nothing here can hang or fail.
        """
        self.status_var.set(f"Opening {RELEASES_PAGE}")
        try:
            webbrowser.open(RELEASES_PAGE)
        except Exception as exc:                      # noqa: BLE001
            self.status_var.set(f"Could not open update link: {exc}")

    def _content_resized(self, _event: tk.Event) -> None:
        self._fit_content_width(self.content_canvas.winfo_width())
        self.content_canvas.configure(scrollregion=self.content_canvas.bbox("all"))

    def _viewport_resized(self, event: tk.Event) -> None:
        self._fit_content_width(event.width)
        self.content_canvas.configure(scrollregion=self.content_canvas.bbox("all"))

    def _fit_content_width(self, width: int) -> None:
        """The page fills a window at least as wide as it needs -- the usual 940-pixel window and
        wider, as before. In a narrower window it keeps the width it needs (its requested width:
        every row that does not wrap, at full width) and the horizontal bar reaches the rest --
        before, it was squeezed to the window and controls past the edge could not be reached (the
        owner, 2026-11-11). Its rows that could be wider than the usual window flow onto more lines
        (the settings row) or wrap within it, so the page needs no more than the usual window."""
        wanted = page_width(width, self.content_frame.winfo_reqwidth())
        if str(self.content_canvas.itemcget(self.content_window, "width")) != str(wanted):
            self.content_canvas.itemconfigure(self.content_window, width=wanted)

    def _scroll_content(self, event: tk.Event) -> str | None:
        """The wheel scrolls only the window under the pointer -- the topmost there -- never one
        underneath it (the owner, 2026-10-07): over a dialog, that dialog's own scrolling list; over
        the main window, its page, unless a dialog is holding it."""
        try:
            under = self.winfo_containing(event.x_root, event.y_root)
        except (tk.TclError, KeyError):
            under = None
        if under is None:
            return "break"
        top = under.winfo_toplevel()
        direction = -1 if event.delta > 0 else 1
        sideways = shifted(event)                       # Shift + wheel scrolls sideways
        # A patch list scrolls first, in the main window too: its widgets belong
        # to this window, so the dialog branch below never sees them.  At the end
        # of the list the wheel falls through and the page scrolls.  It only
        # scrolls up and down, so Shift + wheel goes straight to the page.
        listing = None if sideways else under
        while listing is not None and not isinstance(listing, VirtualList):
            listing = listing.master
        if listing is not None:
            try:
                held = top is self and self.wm_attributes("-disabled")
            except tk.TclError:
                held = False
            if held:
                return "break"
            if listing.can_scroll(direction):
                listing.yview_scroll(direction, "units")
                return "break"
            if top is not self:
                return "break"
        if top is not self:
            widget = under
            while widget is not None and widget is not top:
                if isinstance(widget, (tk.Listbox, tk.Text, ttk.Treeview)):
                    return "break"              # scrolls itself (its own class binding)
                if sideways and isinstance(widget, tk.Canvas) and str(widget.cget("xscrollcommand")):
                    scroll_sideways(widget, event)
                    return "break"
                if not sideways and isinstance(widget, tk.Canvas) and str(widget.cget("yscrollcommand")):
                    widget.yview_scroll(-1 if event.delta > 0 else 1, "units")
                    return "break"
                widget = widget.master
            return "break"
        try:
            if self.wm_attributes("-disabled"):
                return "break"                  # a dialog holds the main window
        except tk.TclError:
            pass
        bounds = self.content_canvas.bbox("all")
        if sideways:
            if not bounds or bounds[2] - bounds[0] <= self.content_canvas.winfo_width():
                return None
            scroll_sideways(self.content_canvas, event)
            return "break"
        if not bounds or bounds[3] <= self.content_canvas.winfo_height():
            return None
        self.content_canvas.yview_scroll(direction, "units")
        return "break"

    def _build_single_tab(self, tab: ttk.Frame) -> None:
        box = ttk.LabelFrame(tab, text="Original game executable", padding=10)
        box.pack(fill="x")
        ttk.Entry(box, textvariable=self.exe_var).grid(
            row=0, column=0, sticky="ew", padx=(0, 8)
        )
        ttk.Button(box, text="Browse...", command=self._browse_exe).grid(row=0, column=1)
        self._help_button(box, "choose_exe").grid(row=0, column=2, padx=(4, 0))
        box.columnconfigure(0, weight=1)
        ttk.Label(box, textvariable=self.game_var, foreground="#245a9a").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(8, 0)
        )
        # Two rows of links, each with its "?": in one row, seven links and
        # seven "?" are wider than the window.
        folders = ttk.Frame(box)
        folders.grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self._folder_link(
            folders, "Open Vanilla EXE Folder", self._open_single_vanilla_folder
        ).pack(side="left")
        self._help_button(folders, "open_vanilla_folder").pack(side="left", padx=(3, 0))
        self._folder_link(
            folders, "Open Modified EXE Folder", self._open_single_modified_folder
        ).pack(side="left", padx=(18, 0))
        self._help_button(folders, "open_modified_folder").pack(side="left", padx=(3, 0))
        check_logs_row = ttk.Frame(box)
        check_logs_row.grid(row=4, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Checkbutton(
            check_logs_row,
            text=CHECK_LOGS_LABEL,
            variable=self.check_logs_var,
            command=self._check_logs_changed,
            style="Wrapped.TCheckbutton",
        ).pack(side="left")
        self._help_button(check_logs_row, "check_logs_automatically").pack(
            side="left", anchor="n", padx=(4, 0)
        )
        ttk.Label(
            tab,
            text="Near the slot ceiling, multiple births and population-adding Island Events are safely reduced or blocked to fit the remaining physical slots.",
            wraplength=840,
        ).pack(anchor="w", pady=12)
        actions = ttk.Frame(tab)
        actions.pack(fill="x")
        ttk.Button(actions, text="Validate", command=self._validate).pack(side="left")
        self._help_button(actions, "validate").pack(side="left", padx=(2, 0))
        ttk.Button(actions, text="Dry Run", command=self._dry_run).pack(side="left", padx=(8, 0))
        self._help_button(actions, "dry_run").pack(side="left", padx=(2, 0))
        ttk.Button(actions, text="Create Modified EXE", command=self._apply).pack(side="left", padx=(8, 0))
        self._help_button(actions, "create_modified_exe").pack(side="left", padx=(2, 0))

    def _build_all_tab(self, tab: ttk.Frame) -> None:
        ttk.Label(
            tab,
            text="Choose one game folder per row. Each result is a complete copy containing all original files plus the modified EXE. Use the output location above to choose where the copies go.",
            wraplength=840,
        ).pack(anchor="w", pady=(0, 8))
        grid = ttk.Frame(tab)
        grid.pack(fill="both", expand=True)
        # One "?" per column, above the five rows: the same feature on every
        # row has the same guide, so five copies of each "?" would only add
        # clutter.
        for column, key in (
            (2, "game_folders"),
            (3, "open_vanilla_folder"),
            (4, "open_modified_folder"),
        ):
            self._help_button(grid, key).grid(
                row=0, column=column, padx=(12, 0) if column > 2 else 0, pady=(0, 2)
            )
        for index, build in enumerate(self.builds):
            row = index + 1
            short = build.title.removeprefix("Virtual Villagers - ")
            ttk.Label(
                grid,
                text=f"{index + 1}. {short} ({build.villager_slots} stock slots)",
            ).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=4)
            ttk.Entry(grid, textvariable=self.all_folder_vars[build.id]).grid(
                row=row, column=1, sticky="ew", padx=(0, 8), pady=4
            )
            ttk.Button(
                grid,
                text="Choose Folder...",
                command=lambda game_id=build.id: self._browse_bulk_folder(game_id),
            ).grid(row=row, column=2, pady=4)
            self._folder_link(
                grid,
                "Vanilla folder",
                lambda game_id=build.id: self._open_bulk_folder(game_id, False),
            ).grid(row=row, column=3, padx=(12, 0), pady=4)
            self._folder_link(
                grid,
                "Modified folder",
                lambda game_id=build.id: self._open_bulk_folder(game_id, True),
            ).grid(row=row, column=4, padx=(12, 0), pady=4)
        grid.columnconfigure(1, weight=1)
        actions = ttk.Frame(tab)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(
            actions,
            text="Find All 5 in Parent Folder...",
            command=self._find_all,
        ).pack(side="left")
        self._help_button(actions, "find_all_5").pack(side="left", padx=(2, 0))
        ttk.Button(
            actions, text="Validate All 5", command=self._validate_all
        ).pack(side="left", padx=(16, 0))
        self._help_button(actions, "validate_all_5").pack(side="left", padx=(2, 0))
        ttk.Button(
            actions, text="Dry Run All 5", command=self._dry_run_all
        ).pack(side="left", padx=(8, 0))
        self._help_button(actions, "dry_run_all_5").pack(side="left", padx=(2, 0))
        ttk.Button(
            actions, text="Patch All 5", command=self._apply_all
        ).pack(side="left", padx=(8, 0))
        self._help_button(actions, "patch_all_5").pack(side="left", padx=(2, 0))
        check_logs_row = ttk.Frame(tab)
        check_logs_row.pack(anchor="w", pady=(8, 0))
        ttk.Checkbutton(
            check_logs_row,
            text=CHECK_LOGS_LABEL,
            variable=self.check_logs_var,
            command=self._check_logs_changed,
            style="Wrapped.TCheckbutton",
        ).pack(side="left")
        self._help_button(check_logs_row, "check_logs_automatically").pack(
            side="left", anchor="n", padx=(4, 0)
        )

    def _build_picture_tab(self, tab: ttk.Frame) -> None:
        """The Upscaling tab (the owner, 2026-12-11: every picture setting here and only here): for each game, Fit to
        screen (Picture size: Off or Stretch to Screen), the AI 4K Filter's switch with its style and Strength, the place for HD
        art, and the live preview; saved at once and written beside the companion at the next patch."""
        ttk.Label(tab, text=gui_text(UPSCALING_TAB_INTRO), wraplength=860, justify="left").pack(anchor="w",
                                                                                               pady=(0, 8))
        # One page per game, and under its settings the picture kit's live preview of the game's own Villager Details
        # screen (vv_picture_preview), drawn from the game folder chosen on the All Games tab.
        games = ttk.Notebook(tab)
        games.pack(fill="both", expand=True)
        self.picture_previews = {}
        self.picture_preview_pages = {}
        self.upscaling_filter_widgets = {}
        # HD art (the HD renderer, its own branch): each game's empty frame between the filter and the preview, for
        # its "HD art" choice (docs/wip/upscaling-tab-plan.md).
        self.upscaling_hd_frames = {}
        for game, title in PICTURE_GAMES:
            page = ttk.Frame(games, padding=8)
            games.add(page, text=title)
            box = ttk.LabelFrame(page, text=f"Virtual Villagers - {title}", padding=8)
            box.pack(fill="x", anchor="n", pady=(0, 8))      # the preview below it: whole at the usual 940-pixel window
            # Picture size: one line, Off or Stretch to Screen.
            fit = ttk.Frame(box)
            fit.pack(fill="x", anchor="w")
            ttk.Label(fit, text=gui_text(UPSCALING_FIT_LABEL)).pack(side="left", padx=(0, 6))
            for value, label in UPSCALING_FITS:
                button = ttk.Radiobutton(fit, text=gui_text(label), value=value,
                                         variable=self.upscaling_fit_vars[game], command=self._save_settings)
                button.pack(side="left", padx=(0, 10))
            self._help_button(fit, "sharp_picture_fit").pack(side="left")
            vv_genealogy_window.flow_row(fit, natural=False)     # onto a second line when a language is longer
            # The AI 4K Filter: its switch (the row's own tick), then its style and Strength.
            switch = ttk.Frame(box)
            switch.pack(fill="x", anchor="w", pady=(8, 0))
            filter_var = App._upscaling_filter_var(self, game)
            ttk.Checkbutton(switch, text=gui_text(UPSCALING_FILTER_LABEL), variable=filter_var,
                            command=self._fun_patch_changed).pack(side="left")
            self._help_button(switch, vv_how_to_use.patch_key(f"{game}_sharp_picture"),
                              f"Sharp Full Screen Picture (AI 4K Filter) ({title})").pack(side="left", padx=(4, 0))
            ttk.Label(box, text=gui_text(UPSCALING_FILTER_NOTE), wraplength=740, justify="left").pack(
                anchor="w", padx=(20, 0))
            widgets = []
            for value, label, about in PICTURE_STYLES:
                radio = ttk.Radiobutton(box, text=gui_text(f"{label}: {about}"), value=value,
                                        style="Picture.TRadiobutton", variable=self.picture_style_vars[game],
                                        command=self._save_settings)
                radio.pack(anchor="w", padx=(20, 0))
                widgets.append(radio)
            widgets.append(self._build_picture_strength(box, game))
            self.upscaling_filter_widgets[game] = widgets
            hd = ttk.Frame(page)
            hd.pack(fill="x", anchor="w")
            self.upscaling_hd_frames[game] = hd
            if game in SHARP_PICTURE_HD_GAMES:     # HD Graphics (Disabled / 2x / 4x) in the HD art's place
                self._build_picture_hd(hd, game)
            # The scene runs in the kit's worker thread, so it holds no Tk object (only the game id). The kit (v7)
            # stops the pane on the main thread when it is destroyed, so closing mid-draw needs nothing here.
            pane = filter_preview.PreviewPane(
                page, lambda folder, game=game: vv_picture_preview.preview_scene(game, folder),
                lambda game=game: App._upscaling_preview_settings(self, game),
                lambda game=game: App._picture_preview_folder(self, game),
                text=lambda _key, english: gui_text(english))     # the kit's TEXTS, in the player's language
            pane.pack(anchor="w")
            self.picture_previews[game] = pane
            self.picture_preview_pages[game] = page
        self.picture_games_notebook = games
        self._help_button(tab, "picture_styles").pack(anchor="w", pady=(4, 0))
        games.bind("<<NotebookTabChanged>>", lambda _event: self._picture_preview_changed())
        tab.master.bind("<<NotebookTabChanged>>", lambda _event: self._picture_preview_changed(), add="+")
        self.picture_tab = tab
        for game, _title in PICTURE_GAMES:
            for variable in (self.picture_style_vars[game], self.picture_strength_vars[game],
                             self.upscaling_fit_vars[game], App._upscaling_filter_var(self, game),
                             self.all_folder_vars.get(game)):
                if variable is not None:
                    variable.trace_add("write", lambda *_args: self._picture_preview_changed())

    def _upscaling_filter_var(self, game: str):
        """The AI 4K Filter's switch for `game`: its row's tick (vvN_sharp_picture), or None without the row."""
        return getattr(self, "fun_patch_vars", {}).get(f"{game}_sharp_picture")

    def _upscaling_filter_on(self, game: str) -> bool:
        variable = App._upscaling_filter_var(self, game)
        try:
            return bool(variable.get()) if variable is not None else False
        except tk.TclError:
            return False

    def _upscaling_fit(self, game: str) -> str:
        """A game's Picture size: "off" or "stretch" (Off when unset or bad)."""
        try:
            value = self.upscaling_fit_vars[game].get()
        except (tk.TclError, AttributeError, KeyError):
            value = "off"
        return value if value in UPSCALING_FIT_KEYS else "off"

    def _upscaling_fits(self) -> dict[str, str]:
        return {game: App._upscaling_fit(self, game) for game, _title in PICTURE_GAMES}

    def _set_upscaling_fits(self, fits: dict[str, str]) -> None:
        """Sets each game's fit (a game left out: Off)."""
        for game, variable in getattr(self, "upscaling_fit_vars", {}).items():
            variable.set(fits.get(game, "off"))

    def _upscaling_filter_ticked(self, game: str) -> None:
        """The filter's switch moved: its style and Strength are greyed out while it is off (Picture size is not
        changed: the owner, 2026-12-12)."""
        on = App._upscaling_filter_on(self, game)
        for widget in getattr(self, "upscaling_filter_widgets", {}).get(game, ()):
            if isinstance(widget, tk.Scale):
                widget.configure(state="normal" if on else "disabled")
            else:
                widget.state(["!disabled"] if on else ["disabled"])
        App._picture_styles_changed(self)

    def _upscaling_preview_settings(self, game: str) -> tuple[str, int, bool]:
        """What the preview draws for `game`: (style, Strength, stretch) as the patch will write them (the plain
        Pixel-Sharp picture with the filter off; for Off, the picture's own shape)."""
        on = App._upscaling_filter_on(self, game)
        return (upscaling_style(on, App._picture_styles(self)[game]), App._picture_strengths(self)[game],
                App._upscaling_fit(self, game) == "stretch")

    def _upscaling_fit_only_ids(self, selected, game_id: str | None = None) -> list[str]:
        """The filter rows a fit or HD art without the filter adds to a patch (never to the saved selection): each game
        whose Picture size is Stretch to Screen, or whose HD Graphics is 2x or 4x, and whose filter is not ticked."""
        known = getattr(self, "fun_patch_vars", {})
        hd = App._picture_hd(self)
        return [f"{game}_sharp_picture" for game, _title in PICTURE_GAMES
                if (game_id is None or game_id == game) and f"{game}_sharp_picture" in known
                and f"{game}_sharp_picture" not in selected
                and upscaling_companion_needed(False, App._upscaling_fit(self, game), hd.get(game, 0))]

    def _picture_preview_folder(self, game: str) -> str:
        """The game folder the preview reads (read only): the All Games tab's folder for the game, else the One
        Game tab's when it is this game."""
        variable = (getattr(self, "all_folder_vars", None) or {}).get(game)
        text = variable.get().strip() if variable is not None else ""
        if text:
            return text
        title = dict(PICTURE_GAMES).get(game, "")
        try:
            exe = self.exe_var.get().strip()
            identified = self.game_var.get().strip()
        except (AttributeError, tk.TclError):
            return ""
        if exe and title and identified.endswith(title):
            path = Path(exe)
            return str(path.parent if path.suffix.lower() == ".exe" else path)
        return ""


    def _picture_preview_changed(self) -> None:
        """Redraws the preview of the game page shown, only while the Upscaling tab is in front (each draw is about a
        second; the kit waits 150 ms after the last change)."""
        games = getattr(self, "picture_games_notebook", None)
        if games is None:
            return
        try:
            if str(self.picture_tab.master.select()) != str(self.picture_tab):
                return
            shown = str(games.select())
        except tk.TclError:
            return
        for game, page in self.picture_preview_pages.items():
            if str(page) == shown:
                self.picture_previews[game].changed()

    def _build_picture_strength(self, parent, game: str):
        """A game's AI 4K Filter Strength on the Upscaling tab: a slider 0-100 in steps of 5, saved as it moves.
        Returns the slider."""
        line = ttk.Frame(parent)
        line.pack(fill="x", pady=(4, 0), padx=(20, 0))
        ttk.Label(line, text=gui_text(SHARP_PICTURE_STRENGTH_LABEL), wraplength=420, justify="left").pack(
            side="left", padx=(0, 6))
        scale = tk.Scale(line, name=PICTURE_STRENGTH_WIDGET, variable=self.picture_strength_vars[game],
                         orient="horizontal", from_=SHARP_PICTURE_STRENGTH_MIN, to=SHARP_PICTURE_STRENGTH_MAX,
                         resolution=SHARP_PICTURE_STRENGTH_STEP, length=200, showvalue=True,
                         command=lambda _value: self._save_settings())
        scale.pack(side="left")
        return scale

    def _build_picture_hd(self, parent, game: str) -> None:
        """A game's HD Graphics: Disabled, 2x or 4x, saved as chosen."""
        build_picture_hd_row(parent, self.picture_hd_vars[game], self._save_settings, game)

    def _picture_hd(self) -> dict[str, int]:
        """Each HD game's HD art scale (0, Disabled, when unset)."""
        out = {}
        for game in SHARP_PICTURE_HD_GAMES:
            try:
                value = self.picture_hd_vars[game].get()
            except (tk.TclError, AttributeError, KeyError):
                value = 0
            out[game] = sharp_picture_hd_or_default(value)
        return out

    def _picture_hd_changed(self) -> None:
        """HD art changed: the next patch writes it beside the companion."""
        for game, scale in App._picture_hd(self).items():
            set_sharp_picture_hd(scale, game)

    def _set_picture_hd(self, scales: dict[str, int]) -> None:
        """Sets each HD game's HD art (a game left out: Disabled)."""
        for game, variable in getattr(self, "picture_hd_vars", {}).items():
            variable.set(scales.get(game, 0))

    def _picture_strengths(self) -> dict[str, int]:
        """Each game's AI 4K Filter Strength (50 when unset or not a step of 5 from 0 to 100)."""
        out = {}
        for game, _title in PICTURE_GAMES:
            try:
                value = self.picture_strength_vars[game].get()
            except (tk.TclError, AttributeError, KeyError):
                value = None
            out[game] = sharp_picture_strength_or_default(value)
        return out

    def _picture_strengths_changed(self) -> None:
        """A Strength moved: the next patch writes it beside the companion."""
        for game, strength in App._picture_strengths(self).items():
            set_sharp_picture_strength(strength, game)

    def _set_picture_strengths(self, strengths: dict[str, int]) -> None:
        """Sets each game's Strength (a game left out: 50)."""
        for game, variable in getattr(self, "picture_strength_vars", {}).items():
            variable.set(strengths.get(game, SHARP_PICTURE_STRENGTH_DEFAULT))

    def _picture_styles(self) -> dict[str, str]:
        """Each game's chosen picture style on the Upscaling tab (the AI 4K Filter when unset)."""
        out = {}
        for game, _title in PICTURE_GAMES:
            try:
                value = self.picture_style_vars[game].get()
            except (tk.TclError, AttributeError, KeyError):
                value = ""
            out[game] = value if value in SHARP_PICTURE_STYLES else SHARP_PICTURE_STYLE_DEFAULT
        return out

    def _picture_styles_changed(self) -> None:
        """A style, a fit or the filter's switch changed: the next patch writes each game's style (Pixel-Sharp with
        the filter off) and fit beside the companion."""
        for game, style in App._picture_styles(self).items():
            set_sharp_picture_style(upscaling_style(App._upscaling_filter_on(self, game), style), game)
            fit = App._upscaling_fit(self, game)
            # Off keeps the shape (Stretch=0, black bars; it ships only with the filter on); stretch fills (Stretch=1)
            set_sharp_picture_fit("stretch" if fit == "stretch" else "bars", game)

    def _set_picture_styles(self, styles: dict[str, str]) -> None:
        """Sets the Upscaling tab's styles (a game left out: the AI 4K Filter)."""
        for game, variable in getattr(self, "picture_style_vars", {}).items():
            variable.set(styles.get(game, SHARP_PICTURE_STYLE_DEFAULT))

    def _build_tools_tab(self, tab: ttk.Frame) -> None:
        """Everything that is not a patch (the owner: "a tab for Patches and a tab for Tools"): the
        save, log and family tools, for the game on the One Game tab and for each of the five."""
        box = ttk.LabelFrame(tab, text="The game chosen on the One Game tab", padding=10)
        box.pack(fill="x")
        ttk.Label(box, textvariable=self.game_var, foreground="#245a9a").grid(row=0, column=0, sticky="w")
        links = ttk.Frame(box)
        links.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self._folder_link(
            links, "Back Up Saves", self._back_up_single_saves
        ).pack(side="left")
        self._help_button(links, "back_up_saves").pack(side="left", padx=(3, 0))
        self._folder_link(
            links, "Restore Saves...", self._restore_single_saves
        ).pack(side="left", padx=(18, 0))
        self._help_button(links, "restore_saves").pack(side="left", padx=(3, 0))
        self._folder_link(
            links, "Rename Tribe...", self._rename_single_tribe
        ).pack(side="left", padx=(18, 0))
        self._help_button(links, "rename_tribe").pack(side="left", padx=(3, 0))
        self._folder_link(
            links, "Check Saves & Logs...", self._check_single_logs
        ).pack(side="left", padx=(18, 0))
        self._help_button(links, "check_logs").pack(side="left", padx=(3, 0))
        self._folder_link(
            links, "Repair Saves & Logs...", self._repair_single_logs
        ).pack(side="left", padx=(18, 0))
        self._help_button(links, "repair_logs").pack(side="left", padx=(3, 0))
        genealogy = ttk.Frame(box)
        genealogy.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self._folder_link(
            genealogy, "Family Tree Maker...", self._family_tree_single
        ).pack(side="left")
        self._help_button(genealogy, "family_tree_maker").pack(side="left", padx=(3, 0))
        self._folder_link(
            genealogy, "Village Matchmaker...", self._matchmaker_single
        ).pack(side="left", padx=(18, 0))
        self._help_button(genealogy, "village_matchmaker").pack(side="left", padx=(3, 0))
        # Game Mechanics (the owner, 2026-10-22): a save's hidden rules, read-only, in its own window.
        self._folder_link(
            genealogy, "Game Mechanics...", self._game_mechanics_single
        ).pack(side="left", padx=(18, 0))
        self._help_button(genealogy, "game_mechanics").pack(side="left", padx=(3, 0))
        # Copy Player Slot (the owner, 2026-10-31): a village copied into an empty slot (src/vv_copy_slot.py).
        slot_links = ttk.Frame(box)
        slot_links.grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self._folder_link(
            slot_links, "Copy Player Slot...", self._copy_single_slot
        ).pack(side="left")
        self._help_button(slot_links, "copy_player_slot").pack(side="left", padx=(3, 0))
        # Translations (the owner, 2026-11-01): the language each game uses, and making and sharing one.
        self._folder_link(
            slot_links, "Translations...", self._translations_single
        ).pack(side="left", padx=(18, 0))
        self._help_button(slot_links, "translations").pack(side="left", padx=(3, 0))
        # Unicode Font (UNICODE_SPEC section 1) and Game Text (section 10): the font Use Unicode Font draws with, and
        # the text tool (Picture Studio's Text tab).
        self._folder_link(
            slot_links, "Unicode Font...", self._unicode_font_single
        ).pack(side="left", padx=(18, 0))
        self._help_button(slot_links, "unicode_font_tool").pack(side="left", padx=(3, 0))
        self._folder_link(
            slot_links, "Game Text...", self._game_text_single
        ).pack(side="left", padx=(18, 0))
        self._help_button(slot_links, "game_text").pack(side="left", padx=(3, 0))
        # Save Folder (the owner, 2026-12-11): where this patched copy saves (src/vv_save_folder_window.py).
        self._folder_link(
            slot_links, "Save Folder...", self._save_folder_single
        ).pack(side="left", padx=(18, 0))
        self._help_button(slot_links, "save_folder").pack(side="left", padx=(3, 0))
        # Custom Stuff (the owner, 2026-11-19): the player's own names, last names, and likes and dislikes.
        self._folder_link(
            slot_links, "Custom Stuff...", self._custom_stuff_single
        ).pack(side="left", padx=(18, 0))
        self._help_button(slot_links, "custom_stuff").pack(side="left", padx=(3, 0))
        box = ttk.LabelFrame(tab, text="Each of the five games (their folders on the All 5 Games tab)", padding=10)
        box.pack(fill="x", pady=(10, 0))
        # The save and log links get a grid of their own below: in one row
        # with the folder fields, ten columns are wider than the window, and
        # the tab scrolls only vertically, so the last links were unreachable.
        tools = ttk.Frame(box)
        # The family tools in a grid of their own: eight columns were wider than the window at its
        # narrowest, and it scrolls only up and down (Codex, #555).
        family = ttk.Frame(box)
        for grid_, column, key in (
            (tools, 1, "back_up_saves"),
            (tools, 2, "restore_saves"),
            (tools, 3, "backups"),
            (tools, 4, "rename_tribe"),
            (tools, 5, "check_logs"),
            (tools, 6, "repair_logs"),
            (family, 1, "family_tree_maker"),
            (family, 2, "village_matchmaker"),
            (family, 3, "game_mechanics"),
        ):
            self._help_button(grid_, key).grid(
                row=0, column=column, padx=(12, 0), pady=(0, 2)
            )
        for index, build in enumerate(self.builds):
            row = index + 1
            short = build.title.removeprefix("Virtual Villagers - ")
            for grid_ in (tools, family):
                ttk.Label(grid_, text=f"{index + 1}. {short}").grid(
                    row=row, column=0, sticky="w", padx=(0, 8), pady=2
                )
            self._folder_link(
                tools,
                "Back up saves",
                lambda game=build: self._back_up_saves([game]),
            ).grid(row=row, column=1, padx=(12, 0), pady=2)
            self._folder_link(
                tools,
                "Restore saves...",
                lambda game=build: self._restore_saves(game),
            ).grid(row=row, column=2, padx=(12, 0), pady=2)
            # Backups (the owner, 2026-11-09): each backup's vital statistics, read-only.
            self._folder_link(
                tools,
                "Backups...",
                lambda game=build: vv_backup_details_window.show_backup_details(self, game),
            ).grid(row=row, column=3, padx=(12, 0), pady=2)
            self._folder_link(
                tools,
                "Rename tribe...",
                lambda game=build: self._rename_tribe(game),
            ).grid(row=row, column=4, padx=(12, 0), pady=2)
            self._folder_link(
                tools,
                "Check saves & logs...",
                lambda game=build: self._log_tool(game, repair=False),
            ).grid(row=row, column=5, padx=(12, 0), pady=2)
            self._folder_link(
                tools,
                "Repair saves & logs...",
                lambda game=build: self._log_tool(game, repair=True),
            ).grid(row=row, column=6, padx=(12, 0), pady=2)
            self._folder_link(
                family,
                "Family tree maker...",
                lambda game=build: vv_genealogy_window.open_family_tree(self, game),
            ).grid(row=row, column=1, padx=(12, 0), pady=2)
            self._folder_link(
                family,
                "Village matchmaker...",
                lambda game=build: vv_genealogy_window.open_pair_suggestions(self, game),
            ).grid(row=row, column=2, padx=(12, 0), pady=2)
            self._folder_link(
                family,
                "Game mechanics...",
                lambda game=build: vv_game_mechanics_window.open_game_mechanics(self, game),
            ).grid(row=row, column=3, padx=(12, 0), pady=2)
        tools.pack(anchor="w")
        family.pack(anchor="w", pady=(8, 0))
        # The save and log tools get a row of their own: with a "?" beside
        # every button, one row is wider than the window.
        save_tools = ttk.Frame(box)
        save_tools.pack(fill="x", pady=(8, 0))
        ttk.Button(
            save_tools,
            text="Back Up Saves (All 5)...",
            command=lambda: self._back_up_saves(list(self.builds)),
        ).pack(side="left")
        self._help_button(save_tools, "back_up_saves").pack(side="left", padx=(2, 0))
        ttk.Button(
            save_tools,
            text="Backups...",
            command=lambda: vv_backup_details_window.show_backup_details(self, None),
        ).pack(side="left", padx=(8, 0))
        self._help_button(save_tools, "backups").pack(side="left", padx=(2, 0))
        ttk.Button(
            save_tools,
            text="Rename Tribe...",
            command=lambda: self._rename_tribe(None),
        ).pack(side="left", padx=(8, 0))
        self._help_button(save_tools, "rename_tribe").pack(side="left", padx=(2, 0))
        ttk.Button(
            save_tools,
            text="Check Saves & Logs...",
            command=lambda: self._log_tool(None, repair=False),
        ).pack(side="left", padx=(8, 0))
        self._help_button(save_tools, "check_logs").pack(side="left", padx=(2, 0))
        ttk.Button(
            save_tools,
            text="Repair Saves & Logs...",
            command=lambda: self._log_tool(None, repair=True),
        ).pack(side="left", padx=(8, 0))
        self._help_button(save_tools, "repair_logs").pack(side="left", padx=(2, 0))
        genealogy_tools = ttk.Frame(box)
        genealogy_tools.pack(fill="x", pady=(8, 0))
        ttk.Button(
            genealogy_tools,
            text="Family Tree Maker...",
            command=lambda: vv_genealogy_window.open_family_tree(self, None),
        ).pack(side="left")
        self._help_button(genealogy_tools, "family_tree_maker").pack(side="left", padx=(2, 0))
        ttk.Button(
            genealogy_tools,
            text="Village Matchmaker...",
            command=lambda: vv_genealogy_window.open_pair_suggestions(self, None),
        ).pack(side="left", padx=(8, 0))
        self._help_button(genealogy_tools, "village_matchmaker").pack(side="left", padx=(2, 0))
        ttk.Button(
            genealogy_tools,
            text="Game Mechanics...",
            command=lambda: vv_game_mechanics_window.open_game_mechanics(self, None),
        ).pack(side="left", padx=(8, 0))
        self._help_button(genealogy_tools, "game_mechanics").pack(side="left", padx=(2, 0))
        # Picture Studio (the owner, 2026-10-31): the villagers drawn as each game draws them, saved as PNGs.
        ttk.Button(
            genealogy_tools,
            text="Picture Studio...",
            command=lambda: vv_picture_studio.open_picture_studio(self, None),
        ).pack(side="left", padx=(8, 0))
        self._help_button(genealogy_tools, "picture_studio").pack(side="left", padx=(2, 0))
        # Stew Recipes (the owner, 2026-11-10: "Separate window"): every cauldron recipe of VV2-VV4, in its own
        # window -- on a row of its own, so the full row above still fits the 820-pixel minimum width (Codex, #758).
        stew_tools = ttk.Frame(box)
        stew_tools.pack(fill="x", pady=(8, 0))
        ttk.Button(
            stew_tools,
            text="Stew Recipes...",
            command=lambda: vv_stew_recipes_window.open_stew_recipes(self, None),
        ).pack(side="left")
        self._help_button(stew_tools, "stew_recipes").pack(side="left", padx=(2, 0))
        # Skin Tones for Everyone (the owner, 2026-12-08): a skin tone for everyone who ever lived in a village.
        ttk.Button(
            stew_tools,
            text="Skin Tones for Everyone...",
            command=lambda: vv_skin_tones_window.open_skin_tones(self, None),
        ).pack(side="left", padx=(8, 0))
        self._help_button(stew_tools, "skin_tones_everyone").pack(side="left", padx=(2, 0))
        # Heathen Tribe (the owner, 2026-12-27): New Believers' Heathen camp on a page of its own, reading only.
        ttk.Button(
            stew_tools,
            text="Heathen Tribe...",
            command=lambda: vv5_heathen_tribe_window.open_heathen_tribe(self, None),
        ).pack(side="left", padx=(8, 0))
        self._help_button(stew_tools, "heathen_tribe").pack(side="left", padx=(2, 0))
        # The Custom Island Event Library sits under each game's "More Island Events and Creator" row (the owner,
        # 2026-11-16).
        slot_tools = ttk.Frame(box)
        slot_tools.pack(fill="x", pady=(8, 0))
        ttk.Button(
            slot_tools,
            text="Copy Player Slot...",
            command=lambda: vv_copy_slot_window.open_copy_slot(self, None),
        ).pack(side="left")
        self._help_button(slot_tools, "copy_player_slot").pack(side="left", padx=(2, 0))
        ttk.Button(
            slot_tools,
            text="Translations...",
            command=lambda: vv_translations_window.open_translations(self, None),
        ).pack(side="left", padx=(8, 0))
        self._help_button(slot_tools, "translations").pack(side="left", padx=(2, 0))
        ttk.Button(
            slot_tools,
            text="Unicode Font...",
            command=lambda: self._unicode_font_tool(None),
        ).pack(side="left", padx=(8, 0))
        self._help_button(slot_tools, "unicode_font_tool").pack(side="left", padx=(2, 0))
        ttk.Button(
            slot_tools,
            text="Game Text...",
            command=lambda: self._game_text_tool(None),
        ).pack(side="left", padx=(8, 0))
        self._help_button(slot_tools, "game_text").pack(side="left", padx=(2, 0))

    def _save_folder_single(self) -> None:
        """Save Folder for the copy the One Game tab's game was patched into (the player may pick another)."""
        exe = None
        build = self._single_build()
        if build is not None:
            try:
                exe = self._single_output_exe(build)
            except Exception:  # noqa: BLE001 -- no patched copy found: the player browses to one
                exe = None
        vv_save_folder_window.open_save_folder(self, exe, remember=self._remember_save_root)

    def _single_output_exe(self, build) -> Path | None:
        """The patched copy of `build` in the output folder the window names, when it is there."""
        root = self.output_root_var.get().strip()
        if not root:
            return None
        folder = Path(root) / f"{build.title} - Modded"
        name = get_patch_variant(build, self._mode())["output_name"]
        for candidate in (folder / name, *sorted(Path(root).glob(f"{build.title} - Modded*/{name}"))):
            if candidate.is_file():
                return candidate
        return None

    def _remember_save_root(self, root: Path) -> None:
        """Remember a picked save root, so the save tools also search its LDW folder."""
        roots = [*vv_save_folder.remembered_roots(), root]
        self.save_roots = [str(path) for path in vv_save_folder.remember_roots(roots)]
        self._save_settings()

    def _unicode_font_single(self) -> None:
        """Unicode Font for the game chosen on the One Game tab."""
        self._unicode_font_tool(self._single_build())

    def _custom_stuff_single(self) -> None:
        """Custom Stuff for the game chosen on the One Game tab (the window has a game picker for the other four)."""
        vv_custom_stuff_window.open_custom_stuff(self, self._single_build())

    def _game_text_single(self) -> None:
        """Game Text for the game chosen on the One Game tab."""
        build = self._single_build()
        if build is not None:
            self._game_text_tool(build)

    def _game_text_tool(self, build) -> None:
        """Game Text...: Picture Studio, opened on its Text tab (the tool that draws any text in a game's own fonts,
        as the stock game shows it and as Use Unicode Font draws it)."""
        studio = vv_picture_studio.open_picture_studio(self, build)
        tab = getattr(studio, "text_tab", None)
        notebook = getattr(studio, "notebook", None)
        if tab is not None and notebook is not None:
            try:
                notebook.select(tab.frame)
            except tk.TclError:
                pass

    def _unicode_font_picture_folders(self) -> dict[str, Path]:
        """{"vv1": folder holding the game's two font pictures, ...} for the Unicode Font preview, from the game
        folders the patcher knows and Picture Studio's own copies."""
        import vv_pictures_text
        found: dict[str, Path] = {}
        for build in self.builds:
            number = next((n for n, t in vv_picture_studio.GAMES.items() if build.title.endswith(t)), None)
            if number is None:
                continue
            folders = []
            variable = (getattr(self, "all_folder_vars", None) or {}).get(build.id)
            if variable is not None:
                text = variable.get().strip()
                if text:
                    folders.append(Path(text))
            exe = getattr(self, "exe_var", None)
            if exe is not None and exe.get().strip():
                path = Path(exe.get().strip())
                folders.append(path.parent if path.suffix.lower() == ".exe" else path)
            try:
                source = vv_pictures_text.font_source(number, folders)
                folder = vv_pictures_text.sheet_folder(source)
            except Exception:                  # noqa: BLE001 -- no pictures for this game: no preview of it
                continue
            if folder is not None:
                found[f"vv{number}"] = folder
        return found

    def _unicode_font_tool(self, build) -> None:
        """Unicode Font...: choose the typeface Use Unicode Font draws with (an installed family or a font file)."""

        def get_choice():
            file = unicode_font_file()
            return self.unicode_font_var.get() or UNICODE_FONT_DEFAULT_FACE, (str(file) if file else None)

        def set_choice(face, file):
            if file is not None:
                set_unicode_font_file(file)                 # its own family becomes the face
            else:
                set_unicode_font_file(None)
                set_unicode_font_face(face)
            self.unicode_font_var.set(face)
            self._save_settings()

        vv_unicode_font.open_window(
            self, images_dirs=self._unicode_font_picture_folders(), get_choice=get_choice, set_choice=set_choice,
            show_help=lambda: self._show_how_to_use("unicode_font_tool"))

    def _copy_single_slot(self) -> None:
        """Copy Player Slot for the game chosen on the One Game tab."""
        build = self._single_build()
        if build is not None:
            vv_copy_slot_window.open_copy_slot(self, build)

    def _translations_single(self) -> None:
        """Translations for the game chosen on the One Game tab."""
        build = self._single_build()
        if build is not None:
            vv_translations_window.open_translations(self, build)

    def _mode(self) -> str:
        return self.patch_mode_var.get()

    def _check_logs_changed(self) -> None:
        """The "Check logs automatically" box: remembered, and used for every
        game created from now on (a game already created keeps its own)."""
        if self.check_logs_var.get():
            self.status_var.set(
                "Check logs automatically: on. Games you create from now on check "
                "each village's logs silently while it is played and, only if "
                "something is wrong, ask Repair / Not now when you close the game."
            )
        else:
            self.status_var.set(
                "Check logs automatically: off. Games you create from now on never "
                "check or ask during play; use Check Saves & Logs and Repair Saves & Logs."
            )
        self._save_settings()

    def _mode_changed(self, save: bool = True) -> None:
        try:
            mode = get_patch_mode(self._mode())
        except PatcherError:
            self.patch_mode_var.set(DEFAULT_PATCH_MODE)
            mode = get_patch_mode(DEFAULT_PATCH_MODE)
        detail = mode.description
        self.mode_detail_var.set(detail)
        self.status_var.set(f"Selected: {mode.name}. {detail}")
        if save:
            self._save_settings()

    def _selected_fun_patch_ids(self, game_id: str | None = None, ticked_only: bool = False) -> list[str]:
        """The patches a patch of `game_id` (every game's when None) applies: the ticked rows, and the AI 4K Filter's
        row for each game whose Upscaling tab fits the picture without the filter (not with `ticked_only`, the saved
        selection)."""
        selected = [
            patch.id
            for patch in self.fun_patches
            if self.fun_patch_vars[patch.id].get()
            and (game_id is None or patch.game_id == game_id)
        ]
        self._selection_error = None
        try:
            resolved = resolve_fun_patch_ids(selected, game_id=game_id)
        except PatcherError as exc:
            # Keep settings and mode changes usable while an incompatible
            # checkbox combination is selected; patch/dry-run still rejects it
            # through the strict resolver with the actionable conflict text.
            self._selection_error = str(exc)
            resolved = selected
        return resolved if ticked_only else resolved + App._upscaling_fit_only_ids(self, resolved, game_id)

    def _patch_dependency_map(self) -> dict[str, tuple[str, ...]]:
        dependencies: dict[str, tuple[str, ...]] = {}
        for patch in self.fun_patches:
            raw = patch.raw.get("dependencies", ())
            if isinstance(raw, str):
                raw = (raw,)
            dependencies[patch.id] = tuple(raw or ())
        return dependencies

    def _apply_gui_dependency_selection(self, cotick: bool = True) -> None:
        """Keep checkbox state closed over prerequisites and dependent removals.

        cotick: tick each newly ticked row's COTICKED_FUN_PATCH_IDS partner --
        for the player's own ticks, never when saved settings are restored (a
        partner the player unticked stays unticked across restarts)."""
        current = {
            patch.id
            for patch in self.fun_patches
            if self.fun_patch_vars[patch.id].get()
        }
        previous = set(self._last_fun_selection)
        dependencies = self._patch_dependency_map()
        by_id = {patch.id: patch for patch in self.fun_patches}

        # Ticking one of an unticking pair unticks the other (UNTICKING_CONFLICT_IDS).
        for patch_id in sorted(current - previous):
            other = UNTICKING_CONFLICT_IDS.get(patch_id)
            if other in current and other in previous:
                current.discard(other)

        # Checking a dependent automatically checks every prerequisite.
        added = current - previous
        pending = list(added)
        while pending:
            patch_id = pending.pop()
            for dependency_id in dependencies.get(patch_id, ()):
                if dependency_id not in by_id:
                    continue
                if dependency_id not in current:
                    current.add(dependency_id)
                    pending.append(dependency_id)

        # A patch ticked just now ticks its companion row (COTICKED_FUN_PATCH_IDS).
        for patch_id in sorted(current - previous) if cotick else ():
            partner = COTICKED_FUN_PATCH_IDS.get(patch_id)
            if partner in by_id:
                current.add(partner)

        # Unchecking a prerequisite clears every selected dependent below it.
        removed = previous - current
        pending = list(removed)
        while pending:
            prerequisite_id = pending.pop()
            for patch_id, required in dependencies.items():
                if prerequisite_id in required and patch_id in current:
                    current.remove(patch_id)
                    pending.append(patch_id)

        for patch in self.fun_patches:
            self.fun_patch_vars[patch.id].set(patch.id in current)
        self._last_fun_selection = current

    def _fun_patch_changed(self) -> None:
        self._apply_gui_dependency_selection()
        refresh_conflict_rows(self)
        App._refresh_difficulty_sliders(self)
        self._selected_fun_patch_ids()
        selected = [
            patch.name
            for patch in self.fun_patches
            if self.fun_patch_vars[patch.id].get()
        ]
        if self._selection_error:
            self.status_var.set("Selection error: " + self._selection_error)
        else:
            self.status_var.set(
                "Additional patches: " + (", ".join(selected) if selected else "none")
            )
        self._save_settings()

    def _select_all_fun_patches(self) -> None:
        for patch_id, variable in self.fun_patch_vars.items():
            variable.set(select_all_fun_patch_selection(patch_id))
        App._set_upscaling_fits(self, {})       # Stretch to Screen off (the owner, 2026-12-12), as in both defaults
        self._last_fun_selection = set()
        self._fun_patch_changed()

    def _default_fun_patches(self) -> None:
        """Restore the default selection: everything except the deny-list.

        Distinct from Select All, which ticks everything except 256 Villagers
        (Experimental). This is
        the selection a fresh install starts with, so a player who has been
        experimenting can get back to it without knowing which patches the
        default holds back.
        """
        for patch_id, variable in self.fun_patch_vars.items():
            variable.set(default_fun_patch_selection(patch_id))
        # Every difficulty slider back to 1x, the stock game (the owner, 2026-11-27: "non-owner's default settings:
        # all difficulty sliders are set to 1x or whatever vanilla stock is"); Owner's Defaults keeps its own.
        for name, default in (("tech_cost_var", TECH_COST_MULTIPLIER_DEFAULT), ("meal_var", MEAL_MULTIPLIER_DEFAULT),
                              ("sickness_var", SICKNESS_MULTIPLIER_DEFAULT)):
            if hasattr(self, name):
                getattr(self, name).set(default)
        for variable in getattr(self, "runtime_slider_vars", {}).values():
            variable.set(RUNTIME_SLIDER_DEFAULT)
        if hasattr(self, "event_replace_var"):
            self.event_replace_var.set(EVENT_REPLACE_DEFAULT)     # 30% (the owner, 2026-12-05: 50 "in owners defaults only")
        if hasattr(self, "max_divine_energy_var"):
            self.max_divine_energy_var.set(MAX_DIVINE_ENERGY_DEFAULT)     # 1,000, the normal game (its row is off)
        # Heathen Tribe Expansion and Evolution's settings as the defaults leave them: no new arrivals (decision 3).
        App._set_heathen_evolution_defaults(self, owners=False)
        App._set_upscaling_fits(self, {})          # Stretch to Screen off in every game: nothing shipped (the filter off)
        App._set_picture_styles(self, {})          # the AI 4K Filter in every game (its row is off here)
        App._set_picture_strengths(self, {})       # Strength 50 in every game, for when the row is ticked
        App._set_picture_hd(self, {})              # HD art Disabled (the owner, 2026-12-11)
        if hasattr(self, "skin_tone_preferred_var"):
            self.skin_tone_preferred_var.set(SKIN_TONE_PREFERRED_DEFAULT)       # no preference
        if hasattr(self, "skin_tone_random_var"):
            self.skin_tone_random_var.set(False)                                # babies by the head rule
            self.skin_tone_random_percent_var.set(SKIN_TONE_RANDOM_SLIDER_DEFAULT)
        App._set_skin_tone_twins(self, SKIN_TONE_TWINS_DEFAULT)                 # twins and triplets alike
        self._last_fun_selection = set()
        self._fun_patch_changed()

    def _owners_default_fun_patches(self) -> None:
        """The owner's own selection: every patch except Learning Skills
        Never Fails, including the other default-off patches."""
        for patch_id, variable in self.fun_patch_vars.items():
            variable.set(owners_default_fun_patch_selection(patch_id))
        # Classic VV Difficulty's sliders at 2 (the owner, 2026-11-07); saved by _fun_patch_changed.
        for name in ("tech_cost_var", "meal_var", "sickness_var"):
            if hasattr(self, name):
                getattr(self, name).set(OWNERS_DEFAULT_SLIDER)
        # Louder Wind Flutes' slider as its row is (on, at its default 5; the owner, 2026-11-15).
        if hasattr(self, "louder_flutes_var"):
            self.louder_flutes_var.set(LOUDER_FLUTES_MULTIPLIER_DEFAULT)
        # More Frequent Island Events' slider at its default 4 (its row is ticked there; the owner, 2026-11-15;
        # 4 since 2026-11-25).
        if hasattr(self, "island_frequency_var"):
            self.island_frequency_var.set(ISLAND_FREQUENCY_MULTIPLIER_DEFAULT)
        if hasattr(self, "partner_carry_var"):
            self.partner_carry_var.set(PARTNER_CARRY_DEFAULT)     # 10% in Owner's Defaults too
        if hasattr(self, "event_replace_var"):
            # The owner, 2026-12-05: "Raise the island event replacement chance to 50%" -- "In owners defaulta only".
            self.event_replace_var.set(EVENT_REPLACE_OWNERS_DEFAULT)
        # The 0.1x-10x sliders at 1, the normal game (their rows are ticked there; the owner, 2026-11-17).
        for variable in getattr(self, "runtime_slider_vars", {}).values():
            variable.set(RUNTIME_SLIDER_DEFAULT)
        # Adjustable Max Divine Energy (ticked there) at 9,999 (the owner, 2026-12-12: "for owner's defaults = 9999").
        if hasattr(self, "max_divine_energy_var"):
            self.max_divine_energy_var.set(MAX_DIVINE_ENERGY_OWNERS_DEFAULT)
        # Heathen Tribe Expansion and Evolution (ticked there): births 1x, new arrivals 1x (decision 3).
        App._set_heathen_evolution_defaults(self, owners=True)
        # Sharp Full Screen Picture (AI 4K Filter) is ticked here (the owner, 2026-12-09: "turn it on at 50% strength
        # in owners defaults"): the AI 4K Filter at Strength 50 in every game, Stretch to Screen off (the owner,
        # 2026-12-12: "i want stretch to screen off in owners defaults").
        App._set_upscaling_fits(self, {})
        App._set_picture_styles(self, {})
        App._set_picture_strengths(self, {})
        # HD art at 4x (the owner, 2026-12-11: Owner's Defaults "HD 4x + AI 4K Filter at 50").
        App._set_picture_hd(self, {game: SHARP_PICTURE_HD_OWNERS_DEFAULT for game in SHARP_PICTURE_HD_GAMES})
        if hasattr(self, "skin_tone_preferred_var"):
            # No preference: every tone about equally often, Default/Base Game included, with random inheritance
            # on at 50% (below). The owner confirmed it on 2026-12-06: "no preference, 50% random" (every game).
            self.skin_tone_preferred_var.set(SKIN_TONE_PREFERRED_OWNERS_DEFAULT)
        if hasattr(self, "skin_tone_random_var"):
            # Random inheritance on at 50: half the babies a random tone, half by the head rule (the owner, 2026-12-04: "maybe for owners defaults there should be a 50:50 random:head inheritance chance.").
            self.skin_tone_random_var.set(True)
            self.skin_tone_random_percent_var.set(SKIN_TONE_RANDOM_OWNERS_DEFAULT)
        # Twins and triplets: an equal chance of all three outcomes (the owner, 2026-12-08: "FOR OWNERS DEFAULTS  EQUAL
        # CHANCE OF ALL 3 OUTCOMES").
        App._set_skin_tone_twins(self, SKIN_TONE_TWINS_OWNERS_DEFAULT)
        # Prerequisites yes, co-ticks no: Story / Cheat Upgrades must not tick its cost row back on (the owner,
        # 2026-11-07: cost row off in Owner's Defaults).
        self._last_fun_selection = set()
        self._apply_gui_dependency_selection(cotick=False)
        self._fun_patch_changed()

    def _deselect_all_fun_patches(self) -> None:
        for variable in self.fun_patch_vars.values():
            variable.set(False)
        App._set_upscaling_fits(self, {})       # nothing of the Upscaling tab's ships either, as when it was a row
        self._last_fun_selection = set()
        self._fun_patch_changed()

    def _set_named_fun_patches(self, names, tick: bool) -> list[str]:
        """Tick (or untick) every game's patch with one of these names, the way the player's own
        clicks do: the previous selection is kept, so _fun_patch_changed adds the prerequisites
        and companion rows of a tick and clears the dependents of an untick exactly as for a
        click on the patch's own checkbox.  Returns the ids whose box this changed directly."""
        wanted = set(names)
        changed = []
        for patch in self.fun_patches:
            variable = self.fun_patch_vars[patch.id]
            if patch.name in wanted and variable.get() != tick:
                variable.set(tick)
                changed.append(patch.id)
        self._fun_patch_changed()
        return changed

    def _filter_patch_page(self, page_name: str) -> None:
        """A game tab's search box changed: show only the rows whose patch NAME matches.  The
        ticks are the patches' own variables, so nothing is ticked or unticked by this."""
        search_var, listing, rows = self.patch_searches[page_name]
        term = search_var.get()
        listing.set_rows([row for row in rows if patch_name_matches(row[0], term)])

    def _difficulty_variable(self, name: str, help_key: str):
        """A Difficulty Sliders entry's number: the App's own variable (the five older sliders) or the 0.1x-10x
        slider's (by its help key, "<key>_multiplier")."""
        if name:
            return getattr(self, name)
        return self.runtime_slider_vars[help_key.removesuffix("_multiplier")]

    def _open_difficulty_sliders(self) -> None:
        """The Difficulty Sliders page (the owner, 2026-11-18): every slider, grouped by game, the patch's name beside
        each.  One number per slider is shared by every game that has its patch (the same variable, saved as
        before); a slider whose patch is not ticked in that game is greyed out, with a note."""
        existing = getattr(self, "_difficulty_sliders_dialog", None)
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            existing.focus_set()
            return
        title = gui_text(DIFFICULTY_SLIDERS_TITLE)
        dialog, frame = self._scrolling_dialog(title)
        self._difficulty_sliders_dialog = dialog
        ttk.Label(frame, text=title, font=("Segoe UI", 10, "bold"), wraplength=560).pack(anchor="w")
        ttk.Label(frame, text=gui_text(DIFFICULTY_SLIDERS_INTRO), wraplength=560, justify="left").pack(anchor="w",
                                                                                                     pady=(4, 6))
        by_id = {patch.id: patch for patch in self.fun_patches}
        self._difficulty_slider_rows = []
        for build in self.builds:
            entries = [(spec, by_id[build.id + spec[3]]) for spec in DIFFICULTY_SLIDERS if build.id + spec[3] in by_id]
            if not entries:
                continue
            group = ttk.LabelFrame(frame, text=build.title.removeprefix("Virtual Villagers - "))
            group.pack(fill="x", pady=(6, 0))
            for (name, multipliers, help_key, _suffix), patch in entries:
                line = ttk.Frame(group)
                line.pack(fill="x", anchor="w", padx=6, pady=2)
                scale, box = self._multiplier_slider(line, patch.name + ":", self._difficulty_variable(name, help_key),
                                                     multipliers, help_key)
                note = ttk.Label(line, text="", foreground="#666666", wraplength=300)
                note.game = build.id
                note.pack(side="left", padx=(8, 0))
                self._difficulty_slider_rows.append((patch.id, scale, box, note))
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(14, 0))
        ttk.Button(buttons, text="Close", command=dialog.destroy).pack(side="right")
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        App._refresh_difficulty_sliders(self)

    def _refresh_difficulty_sliders(self) -> None:
        """Grey out each Difficulty Sliders entry whose patch is not ticked in its game, with a note."""
        rows = getattr(self, "_difficulty_slider_rows", [])
        for patch_id, scale, box, note in list(rows):
            try:
                if not scale.winfo_exists():
                    rows.remove((patch_id, scale, box, note))
                    continue
                on = bool(self.fun_patch_vars[patch_id].get())
                scale.configure(state="normal" if on else "disabled")
                box.state(["!disabled"] if on else ["disabled"])
                note.configure(text="" if on else gui_text(DIFFICULTY_SLIDER_OFF_NOTE, getattr(note, "game", None)))
            except tk.TclError:
                rows.remove((patch_id, scale, box, note))

    def _open_patch_selection_settings(self) -> None:
        """The owner: "a button to easily tick and untick certain patches in all 5 games. like in
        a separate settings menu."  One row per patch name; Tick These / Untick These apply the
        chosen names to every game that has a patch of that name."""
        existing = getattr(self, "_patch_selection_dialog", None)
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            existing.focus_set()
            return
        dialog, frame = self._scrolling_dialog("Patch Selection Settings")
        self._patch_selection_dialog = dialog
        ttk.Label(
            frame, text="Tick or untick patches in every game at once",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            frame,
            text=(
                "Choose patches below, then press Tick These or Untick These. Each patch is "
                "changed in every game that has it (the games are listed beside its name). "
                "A patch that needs another one turns it on too, just as when you tick it yourself."
            ),
            wraplength=560,
            justify="left",
        ).pack(anchor="w", pady=(4, 10))
        short = {
            build.id: build.title.removeprefix("Virtual Villagers - ") for build in self.builds
        }
        choices: list[tuple[str, tk.BooleanVar]] = []
        for name, patches in patches_by_name(self.builds, self.fun_patches):
            games = [short.get(patch.game_id, "All Games") for patch in patches]
            where = "all 5 games" if len(set(games)) == len(self.builds) == 5 else ", ".join(games)
            var = tk.BooleanVar(value=False)
            ttk.Checkbutton(frame, text=f"{name}   ({where})", variable=var).pack(
                anchor="w", padx=(6, 0)
            )
            choices.append((name, var))
        self._patch_selection_choices = choices
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(14, 0))

        def apply(tick: bool) -> None:
            names = [name for name, var in choices if var.get()]
            if not names:
                messagebox.showinfo(
                    "Patch Selection Settings",
                    "Tick at least one patch in the list first.",
                    parent=dialog,
                )
                return
            self._set_named_fun_patches(names, tick)
            count = sum(
                1 for patch in self.fun_patches
                if patch.name in set(names) and self.fun_patch_vars[patch.id].get() == tick
            )
            self.status_var.set(
                f"{'Ticked' if tick else 'Unticked'} {count} patch"
                f"{'' if count == 1 else 'es'} across the games: {', '.join(names)}."
            )

        ttk.Button(buttons, text="Tick These", command=lambda: apply(True)).pack(side="left")
        ttk.Button(buttons, text="Untick These", command=lambda: apply(False)).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(buttons, text="Close", command=dialog.destroy).pack(side="right")
        dialog.bind("<Escape>", lambda _event: dialog.destroy())

    def _load_settings(self) -> None:
        try:
            data = json.loads(SETTINGS.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            data = {}
        saved_font = data.get("unicode_font", UNICODE_FONT_DEFAULT_FACE)
        if hasattr(self, "unicode_font_var"):
            try:
                self.unicode_font_var.set(set_unicode_font_face(saved_font if isinstance(saved_font, str) else None))
            except Exception:  # noqa: BLE001 -- an unreadable saved name: Segoe UI
                self.unicode_font_var.set(set_unicode_font_face(None))
        saved_file = data.get("unicode_font_file", "")
        if isinstance(saved_file, str) and saved_file and Path(saved_file).is_file():
            try:
                set_unicode_font_file(saved_file)
            except Exception:  # noqa: BLE001 -- a font file that went away or is not one: the face alone
                set_unicode_font_file(None)
        saved_mode = data.get("patch_mode", DEFAULT_PATCH_MODE)
        if saved_mode in {mode.id for mode in self.patch_modes}:
            self.patch_mode_var.set(saved_mode)
        # Only an actually-present saved selection may override the
        # all-selected default. Reading a missing key as an empty list would
        # turn every patch off on a fresh install -- where the settings file
        # does not exist and data is {} -- and on any older settings file
        # written before this key existed, which is precisely when the
        # default is supposed to apply.
        selected_fun = data.get("fun_patches")
        if isinstance(selected_fun, list):
            selected_fun = restored_fun_selection(selected_fun)
            for patch in self.fun_patches:
                self.fun_patch_vars[patch.id].set(patch.id in selected_fun)
            self._last_fun_selection = set()
            self._apply_gui_dependency_selection(cotick=False)
            refresh_conflict_rows(self)
        self.exe_var.set(data.get("original_exe", ""))
        saved_output_root = data.get("output_root", "")
        if isinstance(saved_output_root, str):
            self.output_root_var.set(saved_output_root)
        # Only a saved False turns it off. A missing key -- a fresh install
        # (no settings file) or a settings file from v1.35.57 or earlier,
        # which never had this key -- keeps the ON default.
        saved_rules = data.get("pair_rules", {})
        self.pair_rules = saved_rules if isinstance(saved_rules, dict) else {}
        saved_window = data.get("tree_window", {})
        self.tree_window = saved_window if isinstance(saved_window, dict) else {}
        saved_style = data.get("tree_style", {})
        self.tree_style = saved_style if isinstance(saved_style, dict) else {}
        saved_exes = data.get("game_mechanics_exes", {})
        self.game_mechanics_exes = ({str(k): v for k, v in saved_exes.items() if isinstance(v, str)}
                                    if isinstance(saved_exes, dict) else {})
        self.game_mechanics_minimum = data.get("game_mechanics_minimum") is True   # Game Mechanics' Minimum Detail
        # The save roots picked in the Save Folder window: the save tools search their LDW folders too.
        saved_roots = data.get("save_roots", [])
        self.save_roots = [str(path) for path in vv_save_folder.remember_roots(
            [root for root in saved_roots if isinstance(root, str)] if isinstance(saved_roots, list) else [])]
        # Translations: the language each game uses (vv_translations_window; a file name, "" for English).
        saved_translations = data.get(vv_translations_window.SETTINGS_KEY, {})
        self.translation_choices = saved_translations if isinstance(saved_translations, dict) else {}
        vv_translations_window.restore_display_choices(self)
        saved_check_logs = data.get("check_logs_automatically", True)
        self.check_logs_var.set(saved_check_logs is not False)
        if hasattr(self, "tech_cost_var"):
            self.tech_cost_var.set(saved_tech_cost_multiplier(data))
        if hasattr(self, "meal_var"):
            self.meal_var.set(saved_meal_multiplier(data))
        if hasattr(self, "sickness_var"):
            self.sickness_var.set(saved_sickness_multiplier(data))
        if hasattr(self, "louder_flutes_var"):
            self.louder_flutes_var.set(saved_louder_flutes_multiplier(data))
        if hasattr(self, "island_frequency_var"):
            self.island_frequency_var.set(saved_island_frequency_multiplier(data))
        if hasattr(self, "partner_carry_var"):
            self.partner_carry_var.set(saved_partner_carry(data))
        if hasattr(self, "event_replace_var"):
            self.event_replace_var.set(saved_event_replace(data))
        for key, variable in getattr(self, "runtime_slider_vars", {}).items():
            variable.set(saved_runtime_slider_multiplier(data, key))
        if hasattr(self, "max_divine_energy_var"):
            self.max_divine_energy_var.set(saved_max_divine_energy(data))
        if hasattr(self, "heathen_births_var"):
            births, arrivals, show, blue = saved_heathen_evolution(data)
            self.heathen_births_var.set(births)
            self.heathen_arrivals_on_var.set(arrivals > 0)
            self.heathen_arrivals_var.set(arrivals if arrivals > 0 else HEATHEN_ARRIVALS_OWNERS_DEFAULT)
            self.heathen_show_var.set(show)
            self.heathen_keep_blue_var.set(blue)
            if hasattr(self, "heathen_stop_after_last_var"):
                self.heathen_stop_after_last_var.set(saved_heathen_stop_after_last(data))
            if hasattr(self, "heathen_fix_puzzles_var"):
                self.heathen_fix_puzzles_var.set(saved_heathen_fix_puzzles(data))
            tribe, room, change = saved_heathen_tribe(data)
            self.heathen_tribe_on_var.set(tribe > 0)
            self.heathen_tribe_var.set(tribe if tribe > 0 else HEATHEN_TRIBE_MAX_OWNERS_DEFAULT)
            self.heathen_room_var.set(room)
            self.heathen_change_var.set(change)
            self.heathen_busy_var.set(saved_heathen_busyness(data))
        App._set_upscaling_fits(self, saved_upscaling_fits(
            data, {game: App._upscaling_filter_on(self, game) for game, _title in PICTURE_GAMES}))
        App._set_picture_styles(self, saved_picture_styles(data))
        App._set_picture_strengths(self, saved_picture_strengths(data))
        App._set_picture_hd(self, saved_picture_hd(data))
        if hasattr(self, "skin_tone_preferred_var"):
            self.skin_tone_preferred_var.set(saved_skin_tone_preferred(data))
        if hasattr(self, "skin_tone_random_var"):
            on, chance = saved_skin_tone_random(data)
            self.skin_tone_random_var.set(on)
            self.skin_tone_random_percent_var.set(chance)
        App._set_skin_tone_twins(self, saved_skin_tone_twins(data))
        if hasattr(self, "solidarity_var"):
            self.solidarity_var.set(float(set_village_solidarity_strength(saved_solidarity_strength(data))))
        saved_all = data.get("all_game_folders", data.get("all_game_exes", {}))
        if isinstance(saved_all, dict):
            for build in self.builds:
                value = saved_all.get(build.id, "")
                if isinstance(value, str):
                    path = Path(value)
                    if path.name.casefold() == build.input_name.casefold():
                        value = str(path.parent)
                    self.all_folder_vars[build.id].set(value)

    def _unicode_font_changed(self) -> None:
        """The Unicode Font box: the typeface Use Unicode Font draws with (blank = Segoe UI)."""
        try:
            face = set_unicode_font_face(self.unicode_font_var.get())
        except Exception:  # noqa: BLE001 -- a name the patcher cannot write: back to Segoe UI
            face = set_unicode_font_face(None)
        if self.unicode_font_var.get() != face:
            self.unicode_font_var.set(face)
        chosen_file = unicode_font_file()
        if chosen_file is not None:
            # A family picked here that is not the chosen file's own drops the file: the box and what patches use
            # must stay the same font (the file would otherwise win again on the next launch).
            from vv_font_glyphs import ttf_family
            try:
                family = ttf_family(chosen_file.read_bytes())
            except OSError:
                family = None
            if family != face:
                set_unicode_font_file(None)
                set_unicode_font_face(face)
        self._save_settings()

    def _save_settings(self) -> None:
        data = {
            "unicode_font": (self.unicode_font_var.get() if hasattr(self, "unicode_font_var")
                             else UNICODE_FONT_DEFAULT_FACE),
            "unicode_font_file": str(unicode_font_file() or ""),
            "patch_mode": self._mode(),
            "original_exe": self.exe_var.get().strip(),
            "output_root": self.output_root_var.get().strip(),
            "check_logs_automatically": bool(self.check_logs_var.get()),
            "tech_cost_multiplier": (App._tech_cost_multiplier(self) if hasattr(self, "tech_cost_var")
                                     else TECH_COST_MULTIPLIER_DEFAULT),
            "meal_multiplier": (App._meal_multiplier(self) if hasattr(self, "meal_var")
                                else MEAL_MULTIPLIER_DEFAULT),
            "sickness_multiplier": (App._sickness_multiplier(self) if hasattr(self, "sickness_var")
                                    else SICKNESS_MULTIPLIER_DEFAULT),
            "louder_flutes_multiplier": (App._louder_flutes_multiplier(self) if hasattr(self, "louder_flutes_var")
                                         else LOUDER_FLUTES_MULTIPLIER_DEFAULT),
            "island_frequency_multiplier": (App._island_frequency_multiplier(self)
                                            if hasattr(self, "island_frequency_var")
                                            else ISLAND_FREQUENCY_MULTIPLIER_DEFAULT),
            "partner_carry_percent": (App._partner_carry(self) if hasattr(self, "partner_carry_var")
                                      else PARTNER_CARRY_DEFAULT),
            "event_replace_percent": (App._event_replace(self) if hasattr(self, "event_replace_var")
                                      else EVENT_REPLACE_DEFAULT),
            **{f"{slider.key}_multiplier": App._runtime_slider_number(self, slider.key) for slider in RUNTIME_SLIDERS},
            "max_divine_energy": App._max_divine_energy(self),
            # Heathen Tribe Expansion and Evolution's Settings window (arrivals 0: none).
            "heathen_tribe_births_multiplier": App._heathen_births(self),
            "heathen_arrivals_multiplier": App._heathen_arrivals(self),
            "heathen_show_percent": App._heathen_show_percent(self),
            "heathen_keep_blue": App._heathen_keep_blue(self),
            "heathen_stop_after_last": App._heathen_stop_after_last(self),
            "heathen_fix_puzzles": App._heathen_fix_puzzles(self),
            # The Upscaling tab: each game's Picture size ("off" or "stretch").
            "upscaling_fits": App._upscaling_fits(self),
            # ... each game's picture style.
            "picture_styles": App._picture_styles(self),
            # ... and each game's AI 4K Filter Strength.
            "picture_strengths": App._picture_strengths(self),
            # ... and HD art where HD covers the game.
            PICTURE_HD_SETTING_KEY: App._picture_hd(self),
            "heathen_tribe_max": App._heathen_tribe_max(self),
            "heathen_room_kept": App._heathen_room_kept(self),
            "heathen_change_multiplier": App._heathen_change(self),
            "heathen_busyness": App._heathen_busyness(self),
            "skin_tone_preferred": App._skin_tone_preferred(self),
            "skin_tone_random_inheritance": App._skin_tone_random_on(self),
            "skin_tone_random_percent": App._skin_tone_random_chance(self),
            **dict(zip(SKIN_TONE_TWINS_KEYS, App._skin_tone_twins(self))),
            "village_solidarity_strength": village_solidarity_strength(),
            "fun_patches": self._selected_fun_patch_ids(ticked_only=True),
            "pair_rules": self.pair_rules,
            "tree_window": self.tree_window,
            "tree_style": self.tree_style,
            "game_mechanics_exes": self.game_mechanics_exes,
            "game_mechanics_minimum": getattr(self, "game_mechanics_minimum", False) is True,
            "save_roots": list(getattr(self, "save_roots", [])),
            vv_translations_window.SETTINGS_KEY: getattr(self, "translation_choices", {}),
            "all_game_folders": {
                build.id: self.all_folder_vars[build.id].get().strip()
                for build in self.builds
            },
        }
        SETTINGS.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def _solidarity_changed(self) -> None:
        """The Village Solidarity slider: its number (0.1 to 10) for the next patch."""
        try:
            value = set_village_solidarity_strength(round(float(self.solidarity_var.get()), 1))
        except Exception:  # noqa: BLE001 -- out of range: back to the normal strength
            value = set_village_solidarity_strength(vv_village_scores.STRENGTH_DEFAULT)
        self._save_settings()
        return value

    def _event_replace(self) -> int:
        """The island event replacement chance: the slider's percent, kept to a step of 5 within 0 to 100."""
        try:
            value = self.event_replace_var.get()
        except (tk.TclError, ValueError):
            value = EVENT_REPLACE_DEFAULT
        return event_replace_step(value)

    def _event_replace_changed(self) -> int:
        """The replacement slider (or its box, the settings, Defaults, Owner's Defaults): its percent for the next
        patch's installed patches' list (vv_fun_patcher.set_event_replace_percent)."""
        return set_event_replace_percent(App._event_replace(self))

    def _partner_carry(self) -> int:
        """"A man may carry the baby by chance": the slider's percent, kept within 0 to 100."""
        try:
            value = int(self.partner_carry_var.get())
        except (tk.TclError, ValueError, AttributeError):
            value = PARTNER_CARRY_DEFAULT
        return value if value in PARTNER_CARRY_RANGE else PARTNER_CARRY_DEFAULT

    @staticmethod
    def _slider_number(variable, multipliers, default):
        """A multiplier slider's number, kept within its range to a tenth (2.0 is 2); the default when the
        variable holds nothing readable."""
        try:
            value = multipliers.clamp(float(variable.get()))
        except (tk.TclError, ValueError, TypeError, AttributeError):
            value = None
        return default if value is None else value

    def _tech_cost_multiplier(self):
        """The 0.1-10x Tech Cost slider's number, kept within 0.1 to 10."""
        return App._slider_number(getattr(self, "tech_cost_var", None), TECH_COST_MULTIPLIER_RANGE,
                                  TECH_COST_MULTIPLIER_DEFAULT)

    def _meal_multiplier(self):
        """The Hungrier Villagers slider's number, kept within 0.1 to 10."""
        return App._slider_number(getattr(self, "meal_var", None), MEAL_MULTIPLIER_RANGE, MEAL_MULTIPLIER_DEFAULT)

    def _sickness_multiplier(self):
        """The 0.1-10x Sickness slider's number, kept within 0.1 to 10."""
        return App._slider_number(getattr(self, "sickness_var", None), SICKNESS_MULTIPLIER_RANGE,
                                  SICKNESS_MULTIPLIER_DEFAULT)

    def _louder_flutes_multiplier(self):
        """The Louder Wind Flutes slider's number, kept within 0.1 to 10."""
        return App._slider_number(getattr(self, "louder_flutes_var", None), LOUDER_FLUTES_MULTIPLIER_RANGE,
                                  LOUDER_FLUTES_MULTIPLIER_DEFAULT)

    def _island_frequency_multiplier(self):
        """The More Frequent Island Events slider's number, kept within 0.1 to 10."""
        return App._slider_number(getattr(self, "island_frequency_var", None), ISLAND_FREQUENCY_MULTIPLIER_RANGE,
                                  ISLAND_FREQUENCY_MULTIPLIER_DEFAULT)

    def _runtime_slider_number(self, key: str):
        """A 0.1x-10x slider's number, kept within 0.1 to 10."""
        return App._slider_number(getattr(self, "runtime_slider_vars", {}).get(key), RUNTIME_SLIDER_RANGE,
                                  RUNTIME_SLIDER_DEFAULT)

    def _max_divine_energy(self) -> int:
        """Adjustable Max Divine Energy's number: the slider's, kept a whole number within 1,000 to 9,999."""
        try:
            value = int(self.max_divine_energy_var.get())
        except (AttributeError, tk.TclError, ValueError):
            return MAX_DIVINE_ENERGY_DEFAULT
        return min(max(value, MAX_DIVINE_ENERGY_RANGE[0]), MAX_DIVINE_ENERGY_RANGE[-1])

    def _max_divine_energy_changed(self) -> int:
        """The Adjustable Max Divine Energy slider (or its box, the settings, Defaults, Owner's Defaults): its number for
        the next patch (vv_fun_patcher.set_max_divine_energy)."""
        return set_max_divine_energy(App._max_divine_energy(self))

    def _runtime_slider_changed(self, key: str) -> None:
        """A 0.1x-10x slider moved: the next patch writes its number beside its companion."""
        set_runtime_slider_multiplier(key, App._runtime_slider_number(self, key))

    def _heathen_births(self):
        """"0.1-10x Heathen Tribe Births": the slider's number, kept within 0.1 to 10."""
        return App._slider_number(getattr(self, "heathen_births_var", None), HEATHEN_BIRTHS_RANGE,
                                  HEATHEN_BIRTHS_DEFAULT)

    def _heathen_arrivals(self):
        """"0-10x New Heathen Arrivals": 0 (none) while "New Heathens arrive" is unticked, else the slider's number
        (0.1 to 10)."""
        try:
            on = bool(self.heathen_arrivals_on_var.get())
        except (tk.TclError, AttributeError):
            on = HEATHEN_ARRIVALS_DEFAULT > 0
        if not on:
            return 0
        return App._slider_number(getattr(self, "heathen_arrivals_var", None), HEATHEN_BIRTHS_RANGE,
                                  HEATHEN_ARRIVALS_OWNERS_DEFAULT)

    def _heathen_show_percent(self) -> int:
        """The show-action percent, 1 to 100 (25 unless moved)."""
        try:
            value = int(self.heathen_show_var.get())
        except (tk.TclError, ValueError, AttributeError):
            value = HEATHEN_SHOW_PERCENT_DEFAULT
        return value if value in HEATHEN_SHOW_PERCENT_RANGE else HEATHEN_SHOW_PERCENT_DEFAULT

    def _heathen_keep_blue(self) -> bool:
        try:
            return bool(self.heathen_keep_blue_var.get())
        except (tk.TclError, AttributeError):
            return False

    def _heathen_stop_after_last(self) -> bool:
        """"Stop new Heathens arriving after The Last Heathen": ticked unless chosen (the owner, 2026-12-05)."""
        try:
            return bool(self.heathen_stop_after_last_var.get())
        except (tk.TclError, AttributeError):
            return True

    def _heathen_fix_puzzles(self) -> bool:
        """"Repair Saves & Logs fixes the Heathen puzzles": unticked unless chosen (Owner's Defaults ticks it)."""
        try:
            return bool(self.heathen_fix_puzzles_var.get())
        except (tk.TclError, AttributeError):
            return False

    def _heathen_tribe_max(self) -> int:
        """"Heathen tribe size": 0 (Off: no limit but the room kept) while its tick is unticked, else 10 to 246 (100
        unless moved)."""
        try:
            if not bool(self.heathen_tribe_on_var.get()):
                return 0
            value = int(self.heathen_tribe_var.get())
        except (tk.TclError, ValueError, AttributeError):
            return HEATHEN_TRIBE_MAX_DEFAULT
        return value if value in HEATHEN_TRIBE_MAX_RANGE else HEATHEN_TRIBE_MAX_OWNERS_DEFAULT

    def _heathen_room_kept(self) -> int:
        """"Room kept for believers": 10 to 100 (20 unless moved)."""
        try:
            value = int(self.heathen_room_var.get())
        except (tk.TclError, ValueError, AttributeError):
            value = HEATHEN_ROOM_DEFAULT
        return value if value in HEATHEN_ROOM_RANGE else HEATHEN_ROOM_DEFAULT

    def _heathen_change(self):
        """"0.1-10x How Often the Tribe Changes": the slider's number, kept within 0.1 to 10."""
        return App._slider_number(getattr(self, "heathen_change_var", None), HEATHEN_CHANGE_RANGE,
                                  HEATHEN_CHANGE_DEFAULT)

    def _heathen_busyness(self) -> str:
        """Quiet, Normal or Lively ("normal" unless chosen)."""
        try:
            chosen = self.heathen_busy_var.get()
        except (tk.TclError, AttributeError):
            chosen = HEATHEN_BUSYNESS_DEFAULT
        return chosen if chosen in HEATHEN_BUSYNESS_CHOICES else HEATHEN_BUSYNESS_DEFAULT

    def _heathen_evolution_changed(self) -> None:
        """A Heathen Tribe Expansion and Evolution setting changed: the next patch writes it beside the companion."""
        set_heathen_evolution(births=App._heathen_births(self), arrivals=App._heathen_arrivals(self),
                              show_percent=App._heathen_show_percent(self), keep_blue=App._heathen_keep_blue(self),
                              tribe_max=App._heathen_tribe_max(self), room_kept=App._heathen_room_kept(self),
                              change=App._heathen_change(self), busyness=App._heathen_busyness(self),
                              stop_after_last=App._heathen_stop_after_last(self))

    def _set_heathen_evolution_defaults(self, owners: bool) -> None:
        """The row's settings as Default Patches (arrivals none) or Owner's Defaults (arrivals at 1) leave them:
        births 1, show actions 25%, masks the owner's mix (decision 3)."""
        if not hasattr(self, "heathen_births_var"):
            return
        self.heathen_births_var.set(HEATHEN_BIRTHS_DEFAULT)
        self.heathen_arrivals_var.set(HEATHEN_ARRIVALS_OWNERS_DEFAULT)
        self.heathen_arrivals_on_var.set(owners)
        self.heathen_show_var.set(HEATHEN_SHOW_PERCENT_DEFAULT)
        self.heathen_keep_blue_var.set(False)
        # The owner, 2026-12-05: "Default Patches: ON. Owner's Defaults: OFF."
        if hasattr(self, "heathen_stop_after_last_var"):
            self.heathen_stop_after_last_var.set(not owners)
        # The owner, 2026-12-05: "a repair logs toggle fixes the heathen puzzles" -- ON in Owner's Defaults only.
        if hasattr(self, "heathen_fix_puzzles_var"):
            self.heathen_fix_puzzles_var.set(owners)
        # The tribe size (the owner, 2026-11-28): Off for players, on at 100 in Owner's Defaults (2026-12-06); room 20; 1x.
        self.heathen_tribe_var.set(HEATHEN_TRIBE_MAX_OWNERS_DEFAULT)
        self.heathen_tribe_on_var.set(owners)
        self.heathen_room_var.set(HEATHEN_ROOM_DEFAULT)
        self.heathen_change_var.set(HEATHEN_CHANGE_DEFAULT)
        if hasattr(self, "heathen_busy_var"):
            self.heathen_busy_var.set(HEATHEN_BUSYNESS_DEFAULT)

    def _whole_number_box(self, parent, label: str, variable, allowed: range, getter):
        """A label, a slider and a box for a whole number within `allowed`, saved at once (the show-percent row's
        shape; the caller adds the "?").  The slider and the box (to grey them)."""
        ttk.Label(parent, text=label).pack(side="left", padx=(0, 4))
        scale = tk.Scale(parent, variable=variable, orient="horizontal", from_=allowed[0], to=allowed[-1],
                         resolution=1, length=160, showvalue=False, command=lambda _value: self._save_settings())
        scale.pack(side="left")
        box = ttk.Spinbox(parent, from_=allowed[0], to=allowed[-1], increment=1, width=5, textvariable=variable,
                          command=self._save_settings)
        box.pack(side="left", padx=(6, 0))
        for sequence in ("<FocusOut>", "<Return>"):
            box.bind(sequence, lambda _e: (variable.set(getter(self)), self._save_settings()))
        return scale, box

    def _fill_heathen_evolution_settings(self, frame) -> None:
        """Heathen Tribe Expansion and Evolution's settings (New Believers): the births and arrivals sliders, the
        show-action percent and "Keep every new Heathen blue", each saved at once and written beside the companions
        at the next patch."""
        ttk.Label(frame, text=gui_text(HEATHEN_SETTINGS_INTRO, 5), wraplength=640, justify="left").pack(
            anchor="w", pady=(4, 6))
        births = ttk.Frame(frame)
        births.pack(fill="x", anchor="w", pady=2)
        self._multiplier_slider(births, gui_text(HEATHEN_BIRTHS_LABEL, 5), self.heathen_births_var,
                                HEATHEN_BIRTHS_RANGE, "heathen_tribe_births_multiplier")
        arrivals = ttk.Frame(frame)
        arrivals.pack(fill="x", anchor="w", pady=2)
        ttk.Checkbutton(arrivals, text=gui_text(HEATHEN_ARRIVALS_TICK, 5), variable=self.heathen_arrivals_on_var,
                        command=self._save_settings).pack(side="left", padx=(0, 8))
        scale, box = self._multiplier_slider(arrivals, gui_text(HEATHEN_ARRIVALS_LABEL, 5), self.heathen_arrivals_var,
                                             HEATHEN_BIRTHS_RANGE, "heathen_arrivals_multiplier")

        def grey(*_args) -> None:
            try:
                on = bool(self.heathen_arrivals_on_var.get())
                scale.configure(state="normal" if on else "disabled")
                box.state(["!disabled"] if on else ["disabled"])
            except tk.TclError:
                pass

        trace = self.heathen_arrivals_on_var.trace_add("write", grey)
        arrivals.bind("<Destroy>", lambda event: (event.widget is arrivals) and self._forget_trace(
            self.heathen_arrivals_on_var, trace), add="+")
        grey()
        # The owner, 2026-12-05: stops new arrivals after The Last Heathen only; births go on.
        stop = ttk.Frame(frame)
        stop.pack(fill="x", anchor="w", pady=2)
        ttk.Checkbutton(stop, text=gui_text(HEATHEN_STOP_AFTER_LAST_LABEL, 5),
                        variable=self.heathen_stop_after_last_var, command=self._save_settings).pack(side="left")
        self._help_button(stop, "heathen_stop_after_last").pack(side="left", padx=(4, 0))
        fix = ttk.Frame(frame)
        fix.pack(fill="x", anchor="w", pady=2)
        ttk.Checkbutton(fix, text=gui_text(HEATHEN_FIX_PUZZLES_LABEL, 5),
                        variable=self.heathen_fix_puzzles_var, command=self._save_settings).pack(side="left")
        self._help_button(fix, "heathen_fix_puzzles").pack(side="left", padx=(4, 0))
        show = ttk.Frame(frame)
        show.pack(fill="x", anchor="w", pady=(6, 2))
        getattr(show.winfo_toplevel(), "_vvfp_closers", []).append(
            lambda: (self.heathen_show_var.set(self._heathen_show_percent()), self._save_settings()))
        ttk.Label(show, text=gui_text(HEATHEN_SHOW_LABEL, 5)).pack(side="left", padx=(0, 4))
        tk.Scale(show, variable=self.heathen_show_var, orient="horizontal", from_=HEATHEN_SHOW_PERCENT_RANGE[0],
                 to=HEATHEN_SHOW_PERCENT_RANGE[-1], resolution=1, length=160, showvalue=False,
                 command=lambda _value: self._save_settings()).pack(side="left")
        entry = ttk.Spinbox(show, from_=HEATHEN_SHOW_PERCENT_RANGE[0], to=HEATHEN_SHOW_PERCENT_RANGE[-1],
                            increment=1, width=5, textvariable=self.heathen_show_var, command=self._save_settings)
        entry.pack(side="left", padx=(6, 0))
        for sequence in ("<FocusOut>", "<Return>"):
            entry.bind(sequence, lambda _e: (self.heathen_show_var.set(self._heathen_show_percent()),
                                             self._save_settings()))
        self._help_button(show, "heathen_show_percent").pack(side="left", padx=(4, 0))
        blue = ttk.Frame(frame)
        blue.pack(fill="x", anchor="w", pady=(6, 2))
        ttk.Checkbutton(blue, text=gui_text(HEATHEN_KEEP_BLUE_LABEL, 5), variable=self.heathen_keep_blue_var,
                        command=self._save_settings).pack(side="left")
        self._help_button(blue, "heathen_keep_blue").pack(side="left", padx=(4, 0))
        # The tribe size (the owner, 2026-11-28): the tick, the most living Heathens, the room kept, the pace.
        tribe = ttk.Frame(frame)
        tribe.pack(fill="x", anchor="w", pady=(6, 2))
        ttk.Checkbutton(tribe, text=gui_text(HEATHEN_TRIBE_TICK, 5), variable=self.heathen_tribe_on_var,
                        command=self._save_settings).pack(side="left", padx=(0, 8))

        def tribe_number(app) -> int:
            try:
                value = int(app.heathen_tribe_var.get())
            except (tk.TclError, ValueError):
                value = HEATHEN_TRIBE_MAX_OWNERS_DEFAULT
            return min(max(value, HEATHEN_TRIBE_MAX_RANGE[0]), HEATHEN_TRIBE_MAX_RANGE[-1])
        getattr(tribe.winfo_toplevel(), "_vvfp_closers", []).append(
            lambda: (self.heathen_tribe_var.set(tribe_number(self)),
                     self.heathen_room_var.set(self._heathen_room_kept()), self._save_settings()))
        tribe_scale, tribe_box = self._whole_number_box(tribe, gui_text(HEATHEN_TRIBE_LABEL, 5), self.heathen_tribe_var,
                                                        HEATHEN_TRIBE_MAX_RANGE, tribe_number)
        self._help_button(tribe, "heathen_tribe_max").pack(side="left", padx=(4, 0))
        change = ttk.Frame(frame)
        change.pack(fill="x", anchor="w", pady=2)
        change_scale, change_box = self._multiplier_slider(change, gui_text(HEATHEN_CHANGE_LABEL, 5),
                                                           self.heathen_change_var, HEATHEN_CHANGE_RANGE,
                                                           "heathen_change_multiplier")

        def grey_tribe(*_args) -> None:
            try:
                on = bool(self.heathen_tribe_on_var.get())
                for scale in (tribe_scale, change_scale):
                    scale.configure(state="normal" if on else "disabled")
                for box in (tribe_box, change_box):
                    box.state(["!disabled"] if on else ["disabled"])
            except tk.TclError:
                pass

        tribe_trace = self.heathen_tribe_on_var.trace_add("write", grey_tribe)
        tribe.bind("<Destroy>", lambda event: (event.widget is tribe) and self._forget_trace(
            self.heathen_tribe_on_var, tribe_trace), add="+")
        grey_tribe()
        room = ttk.Frame(frame)
        room.pack(fill="x", anchor="w", pady=(6, 2))
        self._whole_number_box(room, gui_text(HEATHEN_ROOM_LABEL, 5), self.heathen_room_var, HEATHEN_ROOM_RANGE,
                               App._heathen_room_kept)
        self._help_button(room, "heathen_room_kept").pack(side="left", padx=(4, 0))
        busy = ttk.Frame(frame)
        busy.pack(fill="x", anchor="w", pady=(6, 2))
        ttk.Label(busy, text=gui_text(HEATHEN_BUSY_LABEL, 5)).pack(side="left", padx=(0, 4))
        for value, name in zip(HEATHEN_BUSYNESS_CHOICES, HEATHEN_BUSY_NAMES):
            ttk.Radiobutton(busy, text=gui_text(name, 5), value=value, variable=self.heathen_busy_var,
                            command=self._save_settings).pack(side="left", padx=(0, 6))
        self._help_button(busy, "heathen_busyness").pack(side="left", padx=(4, 0))

    def _skin_tone_preferred(self) -> int:
        """Skin Tones' preferred skin tone: 0 (no preference), a tone 1..10 or 15 (Default/Base Game)."""
        try:
            value = int(self.skin_tone_preferred_var.get())
        except (tk.TclError, ValueError, AttributeError):
            return SKIN_TONE_PREFERRED_DEFAULT
        return value if value in skin_tone_choice_values() else SKIN_TONE_PREFERRED_DEFAULT

    def _skin_tone_preferred_changed(self) -> None:
        """The preferred skin tone changed: the next patch writes it beside the companion."""
        set_skin_tone_preferred(App._skin_tone_preferred(self))

    def _skin_tone_random_on(self) -> bool:
        try:
            return bool(self.skin_tone_random_var.get())
        except (tk.TclError, ValueError, AttributeError):
            return False

    def _skin_tone_random_chance(self) -> int:
        try:
            value = int(self.skin_tone_random_percent_var.get())
        except (tk.TclError, ValueError, AttributeError):
            return SKIN_TONE_RANDOM_SLIDER_DEFAULT
        return value if 1 <= value <= 100 else SKIN_TONE_RANDOM_SLIDER_DEFAULT

    def _skin_tone_random_changed(self) -> None:
        """Random Inheritance changed: the next patch writes its chance (0 when off) beside the companion."""
        set_skin_tone_random_percent(App._skin_tone_random_chance(self) if App._skin_tone_random_on(self)
                                     else SKIN_TONE_RANDOM_DEFAULT)

    def _skin_tone_twins(self) -> tuple[int, int, int]:
        """The Twins and triplets sliders: (same, inherit, random), each 0..100 in steps of 5."""
        variables = getattr(self, "skin_tone_twins_vars", None)
        if not variables:
            return tuple(SKIN_TONE_TWINS_DEFAULT)
        out = []
        for variable, default in zip(variables, SKIN_TONE_TWINS_DEFAULT):
            try:
                value = int(variable.get())
            except (tk.TclError, ValueError, AttributeError):
                value = default
            out.append(value if 0 <= value <= 100 and value % SKIN_TONE_TWINS_STEP == 0 else default)
        return tuple(out)

    def _set_skin_tone_twins(self, weights) -> None:
        """Put the Twins and triplets sliders at `weights` (when the window has them)."""
        variables = getattr(self, "skin_tone_twins_vars", None)
        if variables:
            for variable, value in zip(variables, weights):
                variable.set(value)

    def _skin_tone_twins_changed(self) -> None:
        """The Twins and triplets sliders changed: the next patch writes them beside the companion."""
        set_skin_tone_twins(App._skin_tone_twins(self))

    def _fill_skin_tones_settings(self, frame) -> None:
        """Skin Tones' settings: the Preferred skin tone (no preference, or a tone 4 in 5 randomly made villagers
        get), saved at once and written beside the companion at the next patch."""
        ttk.Label(frame, text=SKIN_TONE_SETTINGS_INTRO, wraplength=640, justify="left").pack(anchor="w", pady=(4, 6))
        line = ttk.Frame(frame)
        line.pack(fill="x", anchor="w", pady=2)
        ttk.Label(line, text=SKIN_TONE_PREFERRED_LABEL).pack(side="left", padx=(0, 4))
        choices = skin_tone_choices()
        values = skin_tone_choice_values()
        shown = tk.StringVar(value=choices[values.index(App._skin_tone_preferred(self))])
        box = ttk.Combobox(line, name="skin_tone_preferred", textvariable=shown, values=choices, state="readonly",
                           width=max(len(c) for c in choices) + 2)
        box.pack(side="left")

        def chosen(_event=None) -> None:
            if shown.get() in choices:
                self.skin_tone_preferred_var.set(values[choices.index(shown.get())])
                self._save_settings()

        box.bind("<<ComboboxSelected>>", chosen)
        self._help_button(line, "skin_tone_preferred").pack(side="left", padx=(4, 0))
        # Random inheritance: a tick and its chance (the owner, 2026-12-04).
        toggle = ttk.Frame(frame)
        toggle.pack(fill="x", anchor="w", pady=(6, 2))
        ttk.Checkbutton(toggle, text=SKIN_TONE_RANDOM_LABEL, variable=self.skin_tone_random_var,
                        command=self._save_settings).pack(side="left")
        self._help_button(toggle, "skin_tone_random").pack(side="left", padx=(4, 0))
        chance = ttk.Frame(frame)
        chance.pack(fill="x", anchor="w", pady=2)
        ttk.Label(chance, text=SKIN_TONE_RANDOM_CHANCE_LABEL).pack(side="left", padx=(18, 4))
        percent = ttk.Label(chance, width=5)

        def show_percent(*_args) -> None:
            percent.configure(text=f"{App._skin_tone_random_chance(self)}%")

        scale = ttk.Scale(chance, from_=1, to=100, orient="horizontal", length=220,
                          command=lambda value: self.skin_tone_random_percent_var.set(int(round(float(value)))))
        scale.set(App._skin_tone_random_chance(self))
        scale.pack(side="left")
        percent.pack(side="left", padx=(6, 0))
        scale.bind("<ButtonRelease-1>", lambda _e: self._save_settings(), add="+")

        def follow(*_args) -> None:
            try:
                scale.state(["!disabled"] if App._skin_tone_random_on(self) else ["disabled"])
            except tk.TclError:
                pass

        follow()
        show_percent()
        for variable, act in ((self.skin_tone_random_var, follow), (self.skin_tone_random_percent_var, show_percent)):
            trace = variable.trace_add("write", act)
            frame.bind("<Destroy>", lambda event, v=variable, t=trace: (event.widget is frame)
                       and self._forget_trace(v, t), add="+")
        App._fill_skin_tone_twins(self, frame)
        # Skin Tones for Everyone (the owner, 2026-12-08): the same window as the Tools tab's.
        everyone_line = ttk.Frame(frame)
        everyone_line.pack(fill="x", anchor="w", pady=(10, 2))
        ttk.Button(everyone_line, text="Skin Tones for Everyone...",
                   command=lambda: vv_skin_tones_window.open_skin_tones(self, None)).pack(side="left")
        self._help_button(everyone_line, "skin_tones_everyone").pack(side="left", padx=(4, 0))

    def _fill_skin_tone_twins(self, frame) -> None:
        """Twins and triplets (the owner, 2026-12-08): three sliders, 0-100 in steps of 5, each outcome's chance shown
        live beside them (slider / sum of the three), and a note when all three are 0 (then Same tone)."""
        heading = ttk.Frame(frame)
        heading.pack(fill="x", anchor="w", pady=(10, 2))
        ttk.Label(heading, text=SKIN_TONE_TWINS_LABEL).pack(side="left")
        self._help_button(heading, "skin_tone_twins").pack(side="left", padx=(4, 0))
        width = max(len(label) for label in SKIN_TONE_TWINS_SLIDER_LABELS) + 1
        shown = []
        for label, variable in zip(SKIN_TONE_TWINS_SLIDER_LABELS, self.skin_tone_twins_vars):
            line = ttk.Frame(frame)
            line.pack(fill="x", anchor="w", pady=1)
            ttk.Label(line, text=label, width=width).pack(side="left", padx=(18, 4))
            value = ttk.Label(line, width=4)

            def moved(raw, v=variable) -> None:
                snapped = snap_skin_tone_twins(raw)
                if v.get() != snapped:
                    v.set(snapped)

            scale = ttk.Scale(line, from_=0, to=100, orient="horizontal", length=220, command=moved)
            scale.set(variable.get())
            scale.pack(side="left")
            value.pack(side="left", padx=(6, 0))
            scale.bind("<ButtonRelease-1>", lambda _e, s=scale, v=variable: (s.set(v.get()), self._save_settings()),
                       add="+")
            shown.append((variable, value))
        chances = ttk.Label(frame)
        chances.pack(anchor="w", padx=(18, 0), pady=(2, 0))
        note = ttk.Label(frame, text=SKIN_TONE_TWINS_ALL_ZERO, wraplength=520, justify="left")

        def show(*_args) -> None:
            weights = App._skin_tone_twins(self)
            for (_variable, value), weight in zip(shown, weights):
                value.configure(text=str(weight))
            chances.configure(text=skin_tone_twins_chances_text(weights))
            if sum(weights) == 0:
                note.pack(anchor="w", padx=(18, 0), pady=(2, 0))
            else:
                note.pack_forget()

        show()
        for variable in self.skin_tone_twins_vars:
            trace = variable.trace_add("write", show)
            frame.bind("<Destroy>", lambda event, v=variable, t=trace: (event.widget is frame)
                       and self._forget_trace(v, t), add="+")

    def _settings_follow_tick(self, button, patch_id: str) -> None:
        """A Settings... button usable only while its row is ticked (PATCH_SETTINGS_ONLY_WHEN_TICKED)."""
        variable = self.fun_patch_vars[patch_id]

        def follow(*_args) -> None:
            try:
                button.state(["!disabled"] if variable.get() else ["disabled"])
            except tk.TclError:
                pass

        trace = variable.trace_add("write", follow)
        button.bind("<Destroy>", lambda event: (event.widget is button) and self._forget_trace(variable, trace),
                    add="+")
        follow()

    @staticmethod
    def _forget_trace(variable, trace) -> None:
        try:
            variable.trace_remove("write", trace)
        except (tk.TclError, ValueError):
            pass

    def _island_frequency_changed(self) -> None:
        """The More Frequent Island Events slider moved: the next patch writes its number beside the companion."""
        set_island_frequency_multiplier(App._island_frequency_multiplier(self))

    def _louder_flutes_changed(self) -> None:
        """The Louder Wind Flutes slider moved: the next patch writes its number beside the companion."""
        set_louder_flutes_multiplier(App._louder_flutes_multiplier(self))

    def _multiplier_slider(self, parent, label: str, variable, multipliers, help_key: str):
        """One multiplier setting kept whole on its line: its label, its slider (a logarithmic track of
        SLIDER_STEPS steps; moving it sets the number and saves), its type-in box and its "?".  Returns the slider
        and the box.  A whole-number setting (`multipliers` a range: Adjustable Max Divine Energy) gets a plain slider
        and box instead (_whole_number_setting)."""
        if isinstance(multipliers, range):
            return self._whole_number_setting(parent, label, variable, multipliers, help_key)
        group = ttk.Frame(parent)
        group.pack(side="left", padx=(0, 16))
        ttk.Label(group, text=label).pack(side="left", padx=(0, 4))
        position = tk.IntVar(value=slider_position(App._slider_number(variable, multipliers, multipliers[0]),
                                                   multipliers))

        def moved(_value) -> None:
            value = slider_value(position.get(), multipliers)
            if value != App._slider_number(variable, multipliers, None):
                variable.set(value)
            self._save_settings()

        def follow(*_args) -> None:
            # The number came from elsewhere (the box, the settings, Owner's Defaults): the knob goes to it.
            value = App._slider_number(variable, multipliers, None)
            if value is not None and slider_value(position.get(), multipliers) != value:
                position.set(slider_position(value, multipliers))

        # The track's two ends, as labels (the owner, 2026-11-17: "-10 to 10"): the smallest and the largest.
        ttk.Label(group, text=multiplier_label(multipliers[0])).pack(side="left")
        scale = tk.Scale(group, variable=position, orient="horizontal", from_=0, to=SLIDER_STEPS, resolution=1,
                         length=120, showvalue=False, command=moved)
        scale.pack(side="left")
        ttk.Label(group, text=multiplier_label(multipliers[-1])).pack(side="left")
        follow_id = variable.trace_add("write", follow)
        scale.position = position
        box = self._multiplier_box(group, variable, multipliers)
        self._help_button(group, help_key).pack(side="left", padx=(2, 0))

        def forget(event) -> None:
            # A page closed: its copies stop following the number (the number itself stays, shared).
            if event.widget is group:
                for trace in (follow_id, box.trace_id):
                    try:
                        variable.trace_remove("write", trace)
                    except (tk.TclError, ValueError):
                        pass

        group.bind("<Destroy>", forget, add="+")
        return scale, box

    def _whole_number_setting(self, parent, label: str, variable, allowed: range, help_key: str):
        """A whole-number setting on the Difficulty Sliders page: its label, its slider from the range's first to its
        last number, its box and its "?" (the "?" key names the App's getter, "_<key>", which keeps a number typed in
        the box whole and within the range).  Returns the slider and the box."""
        group = ttk.Frame(parent)
        group.pack(side="left", padx=(0, 16))
        getter = getattr(App, "_" + help_key)
        scale, box = self._whole_number_box(group, label, variable, allowed, getter)
        self._help_button(group, help_key).pack(side="left", padx=(2, 0))
        # Closing the page keeps the number the box shows, made whole and within the range.
        getattr(group.winfo_toplevel(), "_vvfp_closers", []).append(
            lambda: (variable.set(getter(self)), self._save_settings()))
        return scale, box

    def _multiplier_box(self, group, variable, multipliers) -> ttk.Entry:
        """A multiplier slider's type-in box (the owner, 2026-11-15): it always shows the slider's number ("2",
        "0.5"); a number typed (or pasted: Tk's own Ctrl+V and Shift+Insert; Ctrl+C and Ctrl+X copy and cut) moves
        the slider when Enter is pressed or the box is left, rounded to a tenth and kept within 0.1 to the
        slider's maximum; anything else puts the slider's number back.  Nothing out of range is ever saved."""
        text = tk.StringVar()
        box = ttk.Entry(group, textvariable=text, width=5, justify="right")
        box.pack(side="left", padx=(4, 0))

        def show(*_args) -> None:
            value = App._slider_number(variable, multipliers, None)
            if value is not None:
                text.set(multiplier_label(value))

        show()

        def commit(_event=None) -> None:
            value = typed_multiplier(text.get(), multipliers)
            if value is None:
                show()
                return
            changed = value != App._slider_number(variable, multipliers, None)
            variable.set(value)
            show()
            if changed:
                self._save_settings()

        box.trace_id = variable.trace_add("write", show)
        box.bind("<Return>", commit)
        box.bind("<KP_Enter>", commit)
        box.bind("<FocusOut>", commit)
        box.text_variable = text
        box.commit = commit
        return box

    def _browse_exe(self) -> None:
        current = Path(self.exe_var.get()).parent if self.exe_var.get() else Path.home()
        chosen = filedialog.askopenfilename(
            title="Choose the original Virtual Villagers EXE",
            initialdir=current,
            filetypes=[("Windows executables", "*.exe"), ("All files", "*.*")],
        )
        if chosen:
            self.exe_var.set(chosen)
            self._save_settings()
            self._validate(show_popup=False)

    def _browse_output_root(self) -> None:
        current = Path(self.output_root_var.get()) if self.output_root_var.get() else Path.home()
        if not current.is_dir():
            current = Path.home()
        chosen = filedialog.askdirectory(
            title="Choose the parent folder for modded game folders",
            initialdir=current,
        )
        if chosen:
            self.output_root_var.set(chosen)
            self._save_settings()
            self.status_var.set(
                f"Modded copies will be placed under: {Path(chosen).resolve()}"
            )

    def _browse_bulk_folder(self, game_id: str) -> None:
        variable = self.all_folder_vars[game_id]
        current = Path(variable.get()) if variable.get() else Path.home()
        build = next(item for item in self.builds if item.id == game_id)
        chosen = filedialog.askdirectory(
            title=f"Choose the folder containing {build.input_name}",
            initialdir=current,
        )
        if chosen:
            variable.set(chosen)
            self._save_settings()

    def _find_all(self) -> None:
        chosen = filedialog.askdirectory(
            title="Choose the parent folder containing the five game folders",
            initialdir=Path.home(),
        )
        if not chosen:
            return
        root = Path(chosen)
        try:
            children = [path for path in root.iterdir() if path.is_dir()]
        except OSError as exc:
            messagebox.showerror("Cannot search folder", str(exc))
            return
        problems = []
        found = 0
        for build in self.builds:
            candidates = [root / build.input_name]
            candidates.extend(child / build.input_name for child in children)
            matches = [path for path in candidates if path.is_file()]
            if len(matches) == 1:
                self.all_folder_vars[build.id].set(str(matches[0].parent))
                found += 1
            elif not matches:
                problems.append(f"Not found: {build.input_name}")
            else:
                problems.append(f"More than one match: {build.input_name}")
        self._save_settings()
        self.status_var.set(
            f"Found {found} of 5 original EXEs."
            + ("\n" + "\n".join(problems) if problems else "")
        )
        if problems:
            messagebox.showwarning("Folder search finished", self.status_var.get())
        else:
            self._validate_all()

    def _game_icon_changed(self) -> None:
        """The One Game tab's EXE changed: its game's icon on the windows once the typing settles."""
        if self._game_icon_pending is None:
            self._game_icon_pending = self.after(250, self._show_game_icon)

    def _show_game_icon(self) -> None:
        """The patcher's windows and taskbar button show the icon of the game chosen on the One Game tab (the owner,
        2026-12-09), read from that game's own EXE; the island when none is chosen or its icon cannot be read."""
        self._game_icon_pending = None
        found = self._game_icon_photos(self.exe_var.get().strip())
        icons, title = found or ([self.island_titlebar], self.island_inline)
        if icons == self._window_icons:
            return
        self._window_icons, self._title_icon = icons, title
        try:
            vv_patcher_icon.show(tk, self, icons)
            for label in self._title_icon_labels:
                label.configure(image=title)
        except tk.TclError:
            pass

    def _game_icon_photos(self, value: str) -> tuple | None:
        """For the stock game EXE at `value` (one of the five supported builds): (its window icons, its 64 px
        picture for beside the title), or None.  Read only."""
        if not value:
            return None
        path = Path(value)
        try:
            stat = path.stat()
            key = (str(path.resolve()), stat.st_size, stat.st_mtime_ns)
            if key not in self._game_icon_cache:
                identify(path)                  # only the five games: any other program keeps the island
                images = vv_patcher_icon.exe_icon_images(path)
                self._game_icon_cache[key] = (
                    vv_patcher_icon.photos(tk, self, images),
                    vv_patcher_icon.photo(tk, self, vv_patcher_icon.title_image(images)))
            return self._game_icon_cache[key]
        except (PatcherError, OSError, ValueError, tk.TclError):
            return None

    def _source(self) -> Path:
        value = self.exe_var.get().strip()
        if not value:
            raise PatcherError("Choose an original game executable first.")
        return Path(value)

    def _output_root(self) -> Path | None:
        value = self.output_root_var.get().strip()
        return Path(value).expanduser() if value else None

    def _all_sources(self) -> dict[str, Path]:
        values = {
            build.id: self.all_folder_vars[build.id].get().strip()
            for build in self.builds
        }
        missing = [build.title for build in self.builds if not values[build.id]]
        if missing:
            raise PatcherError(
                "Choose all five original game folders. Missing: " + ", ".join(missing)
            )
        return {game_id: Path(value) for game_id, value in values.items()}

    def _selection_text(self, build=None) -> str:
        mode = get_patch_mode(self._mode())
        prefix = f"{build.title}: " if build else ""
        if mode.id == "stock":
            text = (
                "the stock population cap and progression behavior are preserved; "
                "automatic physical-capacity safety still clamps allocation paths."
            )
        elif mode.id == "collection_progression":
            text = "collection bonuses remain active and are needed for the absolute maximum."
        elif mode.id == "immediate_fixed":
            text = "the absolute maximum is immediate; collection bonuses do not affect it."
        else:
            text = "collection bonuses remain active and are needed for the absolute maximum."
        selected = self._selected_fun_patch_ids(build.id if build else None)
        if selected:
            names = [patch.name for patch in self.fun_patches if patch.id in selected]
            text += " Additional: " + ", ".join(names) + "."
        return prefix + text

    def _validate(self, show_popup: bool = True) -> None:
        try:
            build = identify(self._source())
            _slots, maximum = population_figures(
                build, self._mode(), self._selected_fun_patch_ids(build.id)
            )
            self.game_var.set(
                f"Supported build: {build.title} - selected mode maximum {maximum}"
            )
            self.status_var.set(f"Validated. {self._selection_text(build)}")
            self._save_settings()
            if show_popup:
                messagebox.showinfo("Validated", self.status_var.get())
        except (PatcherError, OSError) as exc:
            self.game_var.set("Unsupported or unrecognized executable")
            self.status_var.set(str(exc))
            if show_popup:
                messagebox.showerror("Cannot validate", str(exc))

    def _validate_all(self) -> None:
        try:
            sources = self._all_sources()   # Tk read stays on the main thread
            validated = self._run_with_wait(
                "Please wait\u2026\n\nChecking all five original games.",
                lambda: validate_all_sources(sources),
                cancellable=True,               # reads only
            )
            self.status_var.set(
                "All five exact stock builds validated. "
                + self._selection_text()
                + "\n"
                + "\n".join(f"- {build.title}" for build, _ in validated)
            )
            self._save_settings()
            messagebox.showinfo("All five validated", self.status_var.get())
        except (PatcherError, OSError) as exc:
            self.status_var.set(str(exc))
            messagebox.showerror("Cannot validate all five", str(exc))

    def _dry_run(self) -> None:
        try:
            source = self._source()
            build = identify(source)
            # Tk reads on the main thread; the worker gets plain values.
            mode = self._mode()
            fun_patch_ids = self._selected_fun_patch_ids(build.id)
            output_root = self._output_root()
            check_logs = bool(self.check_logs_var.get())
            tech_cost = self._tech_cost_multiplier()
            meals = self._meal_multiplier()
            sickness = self._sickness_multiplier()
            result = self._run_with_wait(
                f"Please wait\u2026\n\nChecking {build.title}\nand preparing its patches.",
                lambda: dry_run(
                    source, mode, fun_patch_ids, output_root=output_root,
                    check_logs_automatically=check_logs,
                    tech_cost_multiplier=tech_cost,
                    meal_multiplier=meals,
                    sickness_multiplier=sickness,
                ),
                cancellable=True,               # a dry run writes no files
            )
            self.status_var.set(
                "Dry run passed. No files were written. Planned copied game folder:\n"
                + result["output_folder"]
                + "\nModified EXE:\n"
                + result["output_path"]
                + "\n"
                + self._selection_text()
                + "\nMultiple births and Island Event arrivals safely fit the remaining physical slots.\nExpected SHA-256: "
                + result["result_sha256"]
            )
            self._save_settings()
            messagebox.showinfo("Dry run passed", self.status_var.get())
        except (PatcherError, OSError) as exc:
            self.status_var.set(str(exc))
            messagebox.showerror("Dry run failed", str(exc))

    def _dry_run_all(self) -> None:
        try:
            sources = self._all_sources()
            mode = self._mode()
            fun_patch_ids = self._selected_fun_patch_ids()
            output_root = self._output_root()
            check_logs = bool(self.check_logs_var.get())
            tech_cost = self._tech_cost_multiplier()
            meals = self._meal_multiplier()
            sickness = self._sickness_multiplier()
            results = self._run_with_wait(
                "Please wait\u2026\n\nPreparing the patches for all five games.",
                lambda: dry_run_all(
                    sources, mode, fun_patch_ids, output_root=output_root,
                    check_logs_automatically=check_logs,
                    tech_cost_multiplier=tech_cost,
                    meal_multiplier=meals,
                    sickness_multiplier=sickness,
                ),
                cancellable=True,               # a dry run writes no files
            )
            self.status_var.set(
                "All-five dry run passed. No files were written. "
                + self._selection_text()
                + "\n"
                + "\n".join(f"- {result['output_folder']}" for result in results)
            )
            self._save_settings()
            messagebox.showinfo("All-five dry run passed", self.status_var.get())
        except (PatcherError, OSError) as exc:
            self.status_var.set(str(exc))
            messagebox.showerror("All-five dry run failed", str(exc))

    def _confirm_unmet_needs_on(self, fun_patch_ids: list[str]) -> bool:
        """Tell the player about co-required patches that are off, then ask.

        The owner's rule is confirm, not hard-block: the patch runs if they
        say yes.  Returns True when patching should go ahead.
        """
        try:
            body = unmet_needs_on_text(fun_patch_ids, self.fun_patches)
        except PatcherError:
            # A malformed needs_on is the strict resolver's to report, with
            # its actionable text; it must not silently block patching here.
            return True
        if not body:
            return True
        return messagebox.askyesno("A patch this one works with is off", body)

    def _confirm_memory(self, games: list[str]) -> bool:
        """Tell the player how much memory the games about to be patched need, then ask (the owner, 2026-12-30)."""
        scales = App._picture_hd(self)
        text = vv_memory_needs.prompt_text({game: scales.get(game, 0) for game in games}, vv_memory_needs.pc_memory(),
                                           vv_memory_needs.windows_is_64_bit())
        return messagebox.askyesno(vv_memory_needs.TITLE, text)

    def _confirm_totems_kept(self, outputs: list[tuple[Path, Path]], fun_patch_ids: list[str]) -> bool:
        """Before a build replaces a copy of The Lost Children that has "Esteemed Elders' Totems Use No Villager
        Records" with one without it: the totems live in each save's ElderTotems.dat, which the game without
        the patch never reads.  Returns True to go ahead."""
        for folder, exe in outputs:
            shipped = folder / patcher_files.PATCHER_FILES_FOLDER
            try:
                installed = [p.name for p in shipped.iterdir()] if shipped.is_dir() else []
            except OSError:
                installed = []
            text = vv_vv2_totem_store.removal_warning(installed, fun_patch_ids, vv_vv2_totem_store.save_folder_of(exe))
            if text and not messagebox.askyesno("Esteemed Elders' totems", text, icon="warning"):
                return False
        return True

    def _apply(self) -> None:
        try:
            _validate_public_patch_mode(self._mode())
            self._save_player_events()
            source = self._source()
            build = identify(source)
            # Read every Tk variable here; the worker thread must not.
            mode = self._mode()
            fun_patch_ids = self._selected_fun_patch_ids(build.id)
            if not self._confirm_unmet_needs_on(fun_patch_ids):
                return
            if not self._confirm_memory([build.id]):
                return
            output_root = self._output_root()
            check_logs = bool(self.check_logs_var.get())
            tech_cost = self._tech_cost_multiplier()
            meals = self._meal_multiplier()
            sickness = self._sickness_multiplier()
            carry = self._partner_carry()
            preview = self._run_with_wait(
                f"Please wait\u2026\n\nChecking {build.title}\nand preparing its patches.",
                lambda: dry_run(
                    source, mode, fun_patch_ids, output_root=output_root,
                    check_logs_automatically=check_logs,
                    tech_cost_multiplier=tech_cost,
                    meal_multiplier=meals,
                    sickness_multiplier=sickness,
                ),
                cancellable=True,               # a dry run writes no files
            )
            output_folder = Path(preview["output_folder"])
            overwrite = False
            if not self._confirm_totems_kept([(output_folder, Path(preview["output_path"]))], fun_patch_ids):
                return
            if output_folder.exists():
                overwrite = messagebox.askyesno(
                    "Replace existing copied game folder?",
                    f"This complete copied game folder already exists:\n\n{output_folder}\n\nReplace the whole copied folder with a newly verified copy of the selected original?",
                )
                if not overwrite:
                    return
            clear_patch_warnings()
            output, log = self._run_with_wait(
                f"Please wait\u2026\n\nCopying and patching {build.title}.\n\n"
                "Copying the whole game folder can take a while.",
                lambda: apply_patch(
                    source,
                    mode,
                    overwrite=overwrite,
                    fun_patch_ids=fun_patch_ids,
                    output_root=output_root,
                    check_logs_automatically=check_logs,
                    tech_cost_multiplier=tech_cost,
                    meal_multiplier=meals,
                    sickness_multiplier=sickness,
                    partner_carry_percent=carry,
                ),
            )
            self.last_output_dir = output.parent
            self.last_modified_paths[build.id] = output
            # The language chosen in the Translations window, also when it was chosen before this copy existed.
            vv_translations_window.apply_after_build(self, build.id, output.parent)
            self.open_button.configure(text="Open Game Folder", state="normal")
            self.status_var.set(
                f"Success. Created {output.name} in {output.parent.name}."
            )
            self._save_settings()
            self._show_folder_confirmation(
                "Modified game created",
                [(build.title, source.parent, output.parent)],
            )
            self._show_patch_warnings()
            vv_player_events_ui.show_patch_reports(self)
        except (PatcherError, OSError) as exc:
            self.status_var.set(str(exc))
            messagebox.showerror("Patch failed", str(exc))

    def _show_patch_warnings(self) -> None:
        """The patch's warnings (vv_fun_patcher.patch_warnings), after the patch is done: on the status line and in a
        warning box.  Nothing when there are none."""
        warnings = patch_warnings()
        if not warnings:
            return
        self.status_var.set(self.status_var.get() + " " + " ".join(warnings))
        messagebox.showwarning("Patched, with a warning", "\n\n".join(warnings), parent=self)

    def _save_player_events(self) -> None:
        """The Player Events boxes written to their files before a patch reads them (the worker never touches Tk)."""
        for section in getattr(self, "player_event_sections", {}).values():
            section.save_rules()
            section.save()

    def _apply_all(self) -> None:
        try:
            _validate_public_patch_mode(self._mode())
            self._save_player_events()
            sources = self._all_sources()
            # Read every Tk variable here; the worker thread must not.
            mode = self._mode()
            fun_patch_ids = self._selected_fun_patch_ids()
            if not self._confirm_unmet_needs_on(fun_patch_ids):
                return
            if not self._confirm_memory([game for game, _title in PICTURE_GAMES]):
                return
            output_root = self._output_root()
            check_logs = bool(self.check_logs_var.get())
            tech_cost = self._tech_cost_multiplier()
            meals = self._meal_multiplier()
            sickness = self._sickness_multiplier()
            carry = self._partner_carry()
            validated = self._run_with_wait(
                "Please wait\u2026\n\nChecking all five original games.",
                lambda: validate_all_sources(sources),
                cancellable=True,               # reads only
            )
            previews = self._run_with_wait(
                "Please wait\u2026\n\nPreparing the patches for all five games.",
                lambda: dry_run_all(
                    sources, mode, fun_patch_ids, output_root=output_root,
                    check_logs_automatically=check_logs,
                    tech_cost_multiplier=tech_cost,
                    meal_multiplier=meals,
                    sickness_multiplier=sickness,
                ),
                cancellable=True,               # a dry run writes no files
            )
            existing = []
            for (build, source), preview in zip(validated, previews, strict=True):
                output_folder = Path(preview["output_folder"])
                if output_folder.exists():
                    existing.append(output_folder)
            if not self._confirm_totems_kept(
                    [(Path(p["output_folder"]), Path(p["output_path"])) for p in previews], fun_patch_ids):
                return
            overwrite = False
            if existing:
                overwrite = messagebox.askyesno(
                    "Replace existing copied game folders?",
                    "One or more complete copied game folders already exist:\n\n"
                    + "\n".join(str(path) for path in existing)
                    + "\n\nReplace those copied folders with newly verified complete copies?",
                )
                if not overwrite:
                    return
            clear_patch_warnings()
            results = self._run_with_wait(
                "Please wait\u2026\n\nCopying and patching all five games.\n\n"
                "Copying five whole game folders can take several minutes.",
                lambda: apply_all(
                    sources,
                    mode,
                    overwrite=overwrite,
                    fun_patch_ids=fun_patch_ids,
                    output_root=output_root,
                    check_logs_automatically=check_logs,
                    tech_cost_multiplier=tech_cost,
                    meal_multiplier=meals,
                    sickness_multiplier=sickness,
                    partner_carry_percent=carry,
                ),
            )
            self.last_output_dir = results[0][0].parent
            self.last_modified_paths = {
                build.id: output
                for (build, _), (output, _) in zip(validated, results, strict=True)
            }
            for (build, _), (output, _) in zip(validated, results, strict=True):
                vv_translations_window.apply_after_build(self, build.id, output.parent)
            self.open_button.configure(text="Open First Game Folder", state="normal")
            self.status_var.set("Success. Created all five modified game folders.")
            self._save_settings()
            self._show_folder_confirmation(
                "All five modified games created",
                [
                    (build.title, source.parent, output.parent)
                    for (build, source), (output, _) in zip(validated, results, strict=True)
                ],
            )
            self._show_patch_warnings()
            vv_player_events_ui.show_patch_reports(self)
        except (PatcherError, OSError, ValueError) as exc:
            self.status_var.set(str(exc))
            messagebox.showerror("Batch patch failed", str(exc))

    def _show_folder_confirmation(
        self,
        title: str,
        rows: list[tuple[str, Path, Path]],
    ) -> None:
        dialog = tk.Toplevel(self)
        dialog.title(title)
        dialog.transient(self)
        dialog_width = min(1040, max(760, dialog.winfo_screenwidth() - 80))
        dialog_height = min(720, max(480, dialog.winfo_screenheight() - 120))
        dialog.geometry(f"{dialog_width}x{dialog_height}")
        # Both scroll bars always shown, the rows scrolling both ways; resizable (the owner, 2026-12-12).
        frame = scrollable_frame(dialog, padding=16)
        ttk.Label(
            frame,
            text="Finished! Open either folder:",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        row_number = 1
        for game_name, vanilla_folder, modded_folder in rows:
            ttk.Label(frame, text=game_name).grid(
                row=row_number, column=0, columnspan=2, sticky="w", pady=(6, 1)
            )
            self._folder_link(
                frame,
                f"Open Vanilla Folder: {vanilla_folder.name}",
                lambda path=vanilla_folder: self._open_folder(path),
            ).grid(row=row_number + 1, column=0, sticky="w", padx=(14, 22))
            self._folder_link(
                frame,
                f"Open Modded Folder: {modded_folder.name}",
                lambda path=modded_folder: self._open_folder(path),
            ).grid(row=row_number + 1, column=1, sticky="w")
            build = next((item for item in self.builds if item.title == game_name), None)
            if build is not None:
                output_name = get_patch_variant(build, self._mode())["output_name"]
                output_exe = modded_folder / output_name
                # Every file the patcher adds is in its own folder beside the
                # executable (src/patcher_files.py), the two reports included.
                artifact_lines = [
                    f"Patcher files: {modded_folder / patcher_files.PATCHER_FILES_FOLDER} — every add-on DLL and both reports.",
                    f"Patch audit: {modded_folder / patcher_files.patch_log_relative_path(output_name)} — exact build hash, selected patches, and applied edits.",
                ]
                artifact_lines.append(
                    f"Transparency Log: {modded_folder / patcher_files.TRANSPARENCY_RELATIVE_PATH}"
                )
                selected = set(self._selected_fun_patch_ids(build.id))
                # THE LOGS GO WITH THE SAVE, NOT WITH THE INSTALL. The
                # exporters resolve Documents\LDW\<exe basename>\ -- the
                # folder the game itself saves into -- so pointing at
                # modded_folder sent a player to a directory where these files
                # are never created. Found in review.
                # One folder per save slot for everything the patcher keeps about it:
                # "Virtual Villagers Fun Patcher\Save N\Logs\<the log's folder>" and "...\Save N\Data\"
                # (src/vv_save_layout.py). An older save's files stay in "Virtual Villagers Fun Patcher
                # Logs\Save N" and "Virtual Villagers Fun Patcher Data" (still read) until the player moves
                # them with Repair Saves & Logs' "Move Files to Save Folders..."
                # (src/vv_move_to_save_folders.py); the shared folders older builds wrote stay as they are.
                # The copy's own save folder: its chosen save root's LDW (src/vv_save_folder.py), else
                # Documents\LDW; the engine's name ends at the executable's first dot.
                save_root = (
                    vv_save_folder.save_folder_for(output_exe, _documents_folder())
                    / "Virtual Villagers Fun Patcher" / "Save N"
                )
                save_folder = save_root / "Logs"
                artifact_lines.append(
                    f"Save N's logs and data: {save_root} — everything the patcher keeps about save slot N, "
                    "in one folder (Logs and Data). An older save's files stay where an earlier patcher put "
                    "them (\"Virtual Villagers Fun Patcher Logs\\Save N\" and \"Virtual Villagers Fun Patcher "
                    "Data\") and are still read, until you move them with Repair Saves & Logs > Move Files to "
                    "Save Folders..."
                )
                # The owner, v1.35.79: Start Over is the one exception to "nothing is ever deleted"
                # (native/shared/save_reset.c wipe_slot).
                artifact_lines.append(START_OVER_DISCLAIMER)
                if f"{build.id}_write_village_statistics" in selected:
                    artifact_lines.append(
                        f"Village Statistics v2 - Save N.txt: {save_folder / 'Village Statistics'} — refreshed after each successful save; contains that save's lifetime statistics (the earlier 'Village Statistics - Save N.txt' is kept as it was)."
                    )
                if f"{build.id}_write_parentage_log" in selected:
                    # The game number comes from the build. The condition above
                    # is generic over every game, so a hardcoded "Virtual
                    # Villagers 1" sent a VV2 player looking for a file the
                    # companion never writes: each log is named after its own
                    # game.
                    artifact_lines.append(
                        f"Virtual Villagers {build.id.removeprefix('vv')} Births and Conceptions Log N.txt: "
                        f"{save_folder / 'Births and Conceptions'} — one plain-text record per pregnancy, written at "
                        "conception; rolls to a new numbered file every 256 records."
                    )
                ttk.Label(
                    frame,
                    text="\n".join(artifact_lines),
                    wraplength=830,
                    justify="left",
                    foreground="#5a4a36",
                ).grid(
                    row=row_number + 2,
                    column=0,
                    columnspan=2,
                    sticky="w",
                    padx=(14, 0),
                    pady=(2, 8),
                )
                row_number += 3
            else:
                row_number += 2

        ttk.Button(frame, text="Close", command=dialog.destroy).grid(
            row=row_number, column=0, columnspan=2, pady=(16, 0)
        )
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.update_idletasks()
        dialog.grab_set()
        dialog.focus_set()

    def _open_output(self) -> None:
        if self.last_output_dir is None:
            return
        self._open_folder(self.last_output_dir)

    def _help_button(self, parent, key: str, title: str | None = None):
        """A small "?" button that opens the brief guide for one feature.

        The owner: "there should be a little How to Use button for every
        feature in the entire patcher."  ``key`` names the guide in
        data/how_to_use.json (vv_how_to_use); a key with no guide fails
        here, while the window is built, never later on a click.
        """
        vv_how_to_use.guide(key, title)
        self.help_keys.add(key)
        return ttk.Button(
            parent,
            text="?",
            width=2,
            command=lambda: self._show_how_to_use(key, title),
        )

    def _show_how_to_use(self, key: str, title: str | None = None) -> tk.Toplevel:
        """The small "How to use" window for one feature."""
        window = self._help_windows.get(key)
        if window is not None and window.winfo_exists():
            window.deiconify()
            window.lift()
            window.focus_set()
            return window
        guide = vv_how_to_use.guide(key, title)
        window = tk.Toplevel(self)
        window.title(f"How to use: {guide.title}")
        window.transient(self)
        frame = scrollable_frame(window, padding=16)
        ttk.Label(
            frame, text=gui_text(guide.title), font=("Segoe UI", 11, "bold"),
            wraplength=480, justify="left",
        ).pack(anchor="w", pady=(0, 8))
        for line in guide.lines:
            if vv_how_to_use.is_warning(line):
                # The owner's red-and-bold warning lines (vv_how_to_use.WARNING_PREFIX).
                tk.Label(frame, text=gui_text(vv_how_to_use.plain(line)), wraplength=480, justify="left",
                         fg="#C00000", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 6))
                continue
            ttk.Label(frame, text=gui_text(line), wraplength=480, justify="left").pack(
                anchor="w", pady=(0, 6)
            )
        skin_game = skin_tones_preview_game(key)
        if skin_game is not None:
            self._skin_tones_preview(frame, skin_game)
        close = ttk.Button(frame, text="Close", command=window.destroy)
        close.pack(anchor="e", pady=(8, 0))
        window.bind("<Escape>", lambda _event: window.destroy())
        window.update_idletasks()
        rect = None
        if self.winfo_viewable():
            rect = (self.winfo_rootx(), self.winfo_rooty(),
                    self.winfo_width(), self.winfo_height())
        x, y = centered_origin(
            rect,
            (window.winfo_reqwidth(), window.winfo_reqheight()),
            (window.winfo_screenwidth(), window.winfo_screenheight()),
        )
        window.geometry(f"+{x}+{y}")
        close.focus_set()
        self._help_windows[key] = window
        return window

    def _game_folders(self, number: int) -> list[Path]:
        """The folders the patcher knows for game `number` (1-5): the All 5 Games box and the One Game box."""
        folders = []
        for build in self.builds:
            if not build.title.endswith(vv_picture_studio.GAMES.get(number, "\0")):
                continue
            variable = (getattr(self, "all_folder_vars", None) or {}).get(build.id)
            if variable is not None and variable.get().strip():
                folders.append(Path(variable.get().strip()))
        exe = getattr(self, "exe_var", None)
        if exe is not None and exe.get().strip():
            path = Path(exe.get().strip())
            folders.append(path.parent if path.suffix.lower() == ".exe" else path)
        return folders

    def _skin_tones_preview(self, frame, game: int) -> None:
        """Under the Skin Tones "?" guide: a woman and a man in each of the ten tones, made now from the player's own
        game pictures (vv_skin_tone_preview; the game's art is never shipped).  Made on a worker thread (a few
        seconds), kept for the rest of the session."""
        import base64
        import threading
        import vv_skin_tone_preview
        holder = ttk.Frame(frame)
        holder.pack(anchor="w", pady=(4, 6))
        note = ttk.Label(holder, text=SKIN_TONE_PREVIEW_MAKING, wraplength=480, justify="left")
        note.pack(anchor="w")
        cache = self.__dict__.setdefault("_skin_tone_previews", {})
        images = vv_skin_tone_preview.images_folder(game, self._game_folders(game))
        if images is None:
            note.configure(text=SKIN_TONE_PREVIEW_NO_GAME)
            return

        def show(data) -> None:
            try:
                if not holder.winfo_exists():
                    return
                if data is None:
                    note.configure(text=SKIN_TONE_PREVIEW_FAILED)
                    return
                png, rows, names, ground = data
                picture = tk.PhotoImage(data=png)
                note.configure(text=SKIN_TONE_PREVIEW_CAPTION)
                # The words are Tk's, drawn over the picture (the picture itself is made with no extra package).
                canvas = tk.Canvas(holder, width=picture.width(), height=picture.height(), highlightthickness=0,
                                   borderwidth=0, background="#%02x%02x%02x" % tuple(ground[:3]))
                canvas.create_image(0, 0, image=picture, anchor="nw")
                for text, x, y in rows:
                    canvas.create_text(x, y, text=text, anchor="w", fill="white", font=SKIN_TONE_PREVIEW_FONT)
                for text, x, y in names:
                    canvas.create_text(x, y, text=text, anchor="n", fill="white", font=SKIN_TONE_PREVIEW_FONT)
                canvas.image = picture
                canvas.pack(anchor="w", pady=(4, 0))
            except tk.TclError:
                pass

        if images in cache:
            show(cache[images])
            return

        made_queue: queue.SimpleQueue = queue.SimpleQueue()

        def make() -> None:                     # the worker: plain values in, the queue out, no Tk call here
            try:
                made = vv_skin_tone_preview.preview(game, images, zoom=1)
                data = (base64.b64encode(made.image.to_png()).decode("ascii"), made.rows, made.names,
                        made.background)
            except Exception:                   # noqa: BLE001 -- no preview, never a failed window
                data = None
            made_queue.put(("done", data))

        def made(_kind: str, data) -> bool:     # the window's own thread, once it is made
            cache[images] = data
            show(data)
            return True

        threading.Thread(target=make, daemon=True).start()
        # Stopped, its pending look cancelled, if the guide closes first.
        vv_tk_inbox.Inbox(holder, made_queue, made, 150).start()

    def _folder_link(self, parent, text: str, command):
        """A clickable, underlined link label.

        The font is a COPY of TkDefaultFont with underline turned on, never a
        hardcoded family and size. Naming a point size here shrinks every link
        on any setup where TkDefaultFont has been enlarged for readability,
        while the labels around it stay large -- the opposite of making a link
        easy to see. The underline is what makes it read as a link at all:
        without it this is just differently coloured text sitting next to its
        neighbours, and gets reported as missing even while it is on screen and
        working.
        """
        link_font = tkfont.nametofont("TkDefaultFont").copy()
        link_font.configure(underline=True)
        link = tk.Label(
            parent,
            text=text,
            foreground=LINK_COLOR,
            cursor="hand2",
            font=link_font,
        )
        link.bind("<Button-1>", lambda _event: command())
        link.bind("<Enter>", lambda _event: link.configure(foreground=LINK_HOVER_COLOR))
        link.bind("<Leave>", lambda _event: link.configure(foreground=LINK_COLOR))
        return link

    def _open_folder(self, path: Path) -> None:
        target = path.expanduser()
        if target.is_file():
            target = target.parent
        if not target.is_dir():
            self.status_var.set(f"Folder not found: {target}")
            messagebox.showerror("Cannot open folder", self.status_var.get())
            return
        if sys.platform == "win32":
            os.startfile(target)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(target)])

    def _open_single_vanilla_folder(self) -> None:
        value = self.exe_var.get().strip()
        if not value:
            messagebox.showinfo("Choose a game", "Choose an original game EXE first.")
            return
        self._open_folder(Path(value))

    def _open_single_modified_folder(self) -> None:
        value = self.exe_var.get().strip()
        if not value:
            messagebox.showinfo("Choose a game", "Choose an original game EXE first.")
            return
        try:
            build = identify(Path(value))
            target = self.last_modified_paths.get(build.id)
            if target is None:
                preview = dry_run(
                    Path(value),
                    self._mode(),
                    self._selected_fun_patch_ids(build.id),
                    output_root=self._output_root(),
                )
                target = Path(preview["output_folder"])
        except (PatcherError, OSError) as exc:
            self.status_var.set(str(exc))
            messagebox.showerror("Cannot locate modified folder", str(exc))
            return
        self._open_folder(target)

    def _open_bulk_folder(self, game_id: str, modified: bool) -> None:
        value = self.all_folder_vars[game_id].get().strip()
        if not value:
            messagebox.showinfo("Choose a folder", "Choose this game's folder first.")
            return
        target = Path(value)
        if modified:
            target = self.last_modified_paths.get(game_id)
            if target is None:
                try:
                    build = next(build for build in self.builds if build.id == game_id)
                    source = Path(value)
                    if source.is_dir():
                        source = source / build.input_name
                    preview = dry_run(
                        source,
                        self._mode(),
                        self._selected_fun_patch_ids(game_id),
                        output_root=self._output_root(),
                    )
                    target = Path(preview["output_folder"])
                except (PatcherError, OSError) as exc:
                    self.status_var.set(str(exc))
                    messagebox.showerror("Cannot locate modified folder", str(exc))
                    return
        self._open_folder(target)

    # -- Back Up Saves ------------------------------------------------------

    def _back_up_single_saves(self) -> None:
        """Back Up Saves for the game chosen on the One Game tab."""
        build = self._single_build()
        if build is not None:
            self._back_up_saves([build])

    def _single_build(self):
        """The game chosen on the One Game tab, or None (after telling the player).

        The game is named by the chosen EXE's file name ("<title>.exe" or a
        built "<title> - Modded....exe"), which needs no hashing; only an exe
        renamed past recognition is identified by its contents.
        """
        value = self.exe_var.get().strip()
        if not value:
            messagebox.showinfo("Choose a game", "Choose an original game EXE first.")
            return None
        stem = Path(value).stem.casefold()
        build = next(
            (item for item in self.builds if stem.startswith(item.title.casefold())),
            None,
        )
        if build is None:
            try:
                build = identify(Path(value))
            except (PatcherError, OSError) as exc:
                messagebox.showerror("Cannot tell which game this is", str(exc))
                return None
        return build

    def _back_up_saves(self, builds) -> None:
        """Let the player pick save folders, then pause each game and copy.

        Lists every Documents\\LDW\\<title> - Modded... folder of the given
        games. The folders of games the patcher built are ticked; others (a
        copy the player made, say) are listed unticked.
        """
        documents = vv_save_backup.documents_folder()
        if documents is None:
            messagebox.showerror(
                "Back Up Saves",
                "Windows did not report where your Documents folder is, so the "
                "save folders cannot be found.",
            )
            return
        found = [
            (build, folder)
            for build in builds
            for folder in vv_save_backup.find_save_folders(build.title, documents)
        ]
        if not found:
            names = ", ".join(
                build.title.removeprefix("Virtual Villagers - ") for build in builds
            )
            messagebox.showinfo(
                "Back Up Saves",
                f"No modded save folders were found for {names} in "
                f"{documents / 'LDW'}.\n\nA modded game makes its save folder the "
                "first time it is played.",
            )
            return
        self._show_backup_chooser(found)

    def _scrolling_dialog(self, title: str):
        """A dialog whose content scrolls once it is taller than the screen.

        With All 5 games and several variants each, the chooser and the
        results can list twenty folders; unbounded, the last ones and the
        buttons would fall off the bottom of the screen.
        """
        dialog = tk.Toplevel(self)
        dialog.title(title)
        dialog.transient(self)
        return dialog, scrollable_frame(dialog, padding=16)

    def _show_backup_chooser(self, found) -> None:
        dialog, frame = self._scrolling_dialog("Back Up Saves")
        ttk.Label(
            frame,
            text="Choose the save folders to back up:",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            frame,
            text=(
                "Each folder is copied into a new dated folder inside it: "
                "<save folder>\\Backups\\<date and time> (listed below with its label). "
                "If the game is running it is paused for the copy and then "
                "resumes by itself. These games save when you quit normally "
                "and autosave every 10 real-life minutes while running (even "
                "paused), so a backup made while a game is running holds the "
                "village as of its last save or autosave; quit the game "
                "normally first to be sure the latest state is backed up."
            ),
            wraplength=640,
            justify="left",
        ).pack(anchor="w", pady=(4, 10))
        choices: list[tuple[Path, tk.BooleanVar]] = []
        current = None
        for build, folder in found:
            if build is not current:
                current = build
                ttk.Label(frame, text=build.title).pack(anchor="w", pady=(6, 0))
            label = folder.name
            if vv_save_backup.running_game_count(folder):
                label += "   (running: will be paused for the copy)"
            var = tk.BooleanVar(
                value=vv_save_backup.is_patcher_save_folder(build.title, folder.name)
            )
            ttk.Checkbutton(frame, text=label, variable=var).pack(
                anchor="w", padx=(14, 0)
            )
            choices.append((folder, var))
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(14, 0))

        def start() -> None:
            chosen = [folder for folder, var in choices if var.get()]
            if not chosen:
                messagebox.showinfo(
                    "Back Up Saves", "Tick at least one save folder.", parent=dialog
                )
                return
            dialog.destroy()
            self._run_backups(chosen)

        ttk.Button(buttons, text="Back Up Selected", command=start).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(
            side="left", padx=(8, 0)
        )
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.update_idletasks()
        dialog.grab_set()
        dialog.focus_set()

    def _run_backups(self, folders: list[Path]) -> None:
        def work():
            outcomes = []
            for folder in folders:
                try:
                    outcomes.append(
                        (folder, vv_save_backup.back_up_save_folder(folder), None)
                    )
                except (vv_save_backup.BackupError, OSError) as exc:
                    outcomes.append((folder, None, str(exc)))
            return outcomes

        outcomes = self._run_with_wait(
            "Backing up saves…\n\nA running game is paused for the copy.",
            work,
        )
        made = sum(1 for _folder, result, _error in outcomes if result is not None)
        self.status_var.set(
            f"Back Up Saves: {made} of {len(outcomes)} save folder(s) backed up."
        )
        self._show_backup_results(outcomes)

    def _show_backup_results(self, outcomes) -> None:
        dialog, frame = self._scrolling_dialog("Back Up Saves")
        for folder, result, error in outcomes:
            ttk.Label(frame, text=folder.name, font=("Segoe UI", 10, "bold")).pack(
                anchor="w", pady=(8, 0)
            )
            if result is None:
                ttk.Label(
                    frame,
                    text=f"NOT backed up: {error}",
                    wraplength=640,
                    justify="left",
                    foreground="#a01010",
                ).pack(anchor="w", padx=(14, 0))
                continue
            lines = [
                f"Backed up {result.file_count} file(s), "
                f"{vv_save_backup.describe_size(result.total_bytes)}; every copy "
                "was checked against the original (size and SHA-256).",
                f"Backup folder: {result.backup_folder}",
            ]
            if result.paused_slots:
                lines.append(
                    "Game speed set to Paused in the backup's "
                    + ", ".join(result.paused_slots)
                    + " (your own saves are unchanged), so a restored backup opens "
                    "paused and never catches up on the time since it was made."
                )
            for name, why in result.not_paused:
                lines.append(f"Not set to Paused in the backup: {name} -- {why}. That copy is "
                             "exactly as your save is.")
            if result.paused:
                lines.append(
                    "The game was running: it was paused for the copy and has "
                    "resumed. The backup holds the village as of its last save "
                    "(the game saves when you quit it normally)."
                )
            else:
                lines.append("The game was not running.")
            ttk.Label(
                frame, text="\n".join(lines), wraplength=640, justify="left"
            ).pack(anchor="w", padx=(14, 0))
            if result.resume_problems:
                ttk.Label(
                    frame,
                    text=(
                        "The backup is complete, but the game could not be resumed: "
                        + "; ".join(result.resume_problems)
                        + ". If it stays frozen, close it from Task Manager; the "
                        "backup above is safe."
                    ),
                    wraplength=640,
                    justify="left",
                    foreground="#a01010",
                ).pack(anchor="w", padx=(14, 0))
            self._folder_link(
                frame,
                "Open Backup Folder",
                lambda path=result.backup_folder: self._open_folder(path),
            ).pack(anchor="w", padx=(14, 0), pady=(2, 0))
        ttk.Button(frame, text="Close", command=dialog.destroy).pack(pady=(16, 0))
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.update_idletasks()
        dialog.grab_set()
        dialog.focus_set()

    # -- Restore Saves -----------------------------------------------------

    def _restore_single_saves(self) -> None:
        build = self._single_build()
        if build is not None:
            self._restore_saves(build)

    def _restore_saves(self, build) -> None:
        """List this game's backups so the player can restore or delete one."""
        documents = vv_save_backup.documents_folder()
        if documents is None:
            messagebox.showerror(
                "Restore Saves",
                "Windows did not report where your Documents folder is, so the "
                "save folders cannot be found.",
            )
            return
        folders = vv_save_backup.find_save_folders(build.title, documents)
        if not any(vv_save_backup.list_backups(folder) for folder in folders):
            messagebox.showinfo(
                "Restore Saves",
                f"There are no backups of {build.title} yet.\n\nUse Back Up Saves "
                "to make one.",
            )
            return
        self._show_restore_window(build, folders)

    def _show_restore_window(self, build, folders) -> None:
        dialog = tk.Toplevel(self)
        dialog.title(f"Restore Saves - {build.title.removeprefix('Virtual Villagers - ')}")
        dialog.transient(self)
        frame = scrollable_frame(dialog, padding=16)
        ttk.Label(
            frame, text="Choose a backup to restore:", font=("Segoe UI", 10, "bold")
        ).pack(anchor="w")
        ttk.Label(
            frame,
            text=(
                "Newest first. The game must be closed: quit it from its own menu "
                "before restoring. Your saves as they are now are backed up first, "
                "listed as \"(before restore)\", so a restore can be undone."
            ),
            wraplength=700,
            justify="left",
        ).pack(anchor="w", pady=(4, 8))
        # The backups list scrolls both ways (the owner, 2026-11-11: scroll bars everywhere).
        backups_box, listbox = scrolled_listbox(frame, width=110, height=12, exportselection=False)
        backups_box.pack(fill="both", expand=True)
        details = ttk.Label(frame, text="", wraplength=700, justify="left")
        details.pack(anchor="w", pady=(6, 0))
        scope = tk.StringVar(value="whole")
        slot_choice = tk.StringVar()
        options = ttk.Frame(frame)
        options.pack(anchor="w", pady=(8, 0))
        ttk.Radiobutton(
            options, text="The whole save folder", value="whole", variable=scope
        ).grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(
            options, text="One save slot only:", value="slot", variable=scope
        ).grid(row=1, column=0, sticky="w")
        slots = ttk.Combobox(options, textvariable=slot_choice, state="readonly", width=50)
        slots.grid(row=1, column=1, sticky="w", padx=(8, 0))
        entries: list[tuple[Path, object]] = []

        def describe(folder, info) -> str:
            villages = ", ".join(
                f"Save {slot}: {name or '(no name)'}" for slot, name in info.villages.items()
            ) or "no village saves"
            variant = folder.name.removeprefix(build.title + " - ")
            return (
                f"{info.label}   [{variant}]   {villages}   "
                f"{info.file_count} files, {vv_save_backup.describe_size(info.size)}"
            )

        def refresh() -> None:
            entries.clear()
            listbox.delete(0, "end")
            listed = [
                (folder, info)
                for folder in folders
                for info in vv_save_backup.list_backups(folder)
            ]
            listed.sort(key=lambda item: item[1].when, reverse=True)
            for folder, info in listed:
                entries.append((folder, info))
                listbox.insert("end", describe(folder, info))
            if entries:
                listbox.selection_set(0)
            selected()

        def current():
            chosen = listbox.curselection()
            return entries[chosen[0]] if chosen else None

        def selected(_event=None) -> None:
            item = current()
            if item is None:
                details.configure(text="")
                slots.configure(values=[])
                slot_choice.set("")
                return
            folder, info = item
            details.configure(text=f"Backup folder: {info.path}")
            values = [
                f"Save {slot}: {name or '(no name)'}" for slot, name in info.villages.items()
            ]
            slots.configure(values=values)
            slot_choice.set(values[0] if values else "")

        def chosen_slot():
            if scope.get() != "slot":
                return None
            text = slot_choice.get()
            if not text.startswith("Save "):
                return False
            return int(text.split(":", 1)[0].removeprefix("Save "))

        def restore() -> None:
            item = current()
            if item is None:
                return
            slot = chosen_slot()
            if slot is False:
                messagebox.showinfo(
                    "Restore Saves", "This backup holds no village save to choose.",
                    parent=dialog,
                )
                return
            self._run_restore(dialog, item[0], item[1], slot)
            # The "Please wait" window took the grab and released it on
            # closing; take it back so the main window stays inert behind
            # this one, as it was before the restore.
            if dialog.winfo_exists():
                dialog.grab_set()
            refresh()

        def delete() -> None:
            item = current()
            if item is None:
                return
            folder, info = item
            if not messagebox.askyesno(
                "Delete Backup",
                f"Delete this backup permanently?\n\n{describe(folder, info)}\n\n"
                f"{info.path}\n\nYour current saves are not affected.",
                parent=dialog,
            ):
                return
            try:
                vv_save_backup.delete_backup(folder, info.path)
            except (vv_save_backup.BackupError, OSError) as exc:
                messagebox.showerror("Delete Backup", str(exc), parent=dialog)
            refresh()

        listbox.bind("<<ListboxSelect>>", selected)
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(14, 0))
        def show_details() -> None:
            item = current()
            if item is not None:
                vv_backup_details_window.show_backup_details(dialog, build, item[0], item[1].path)

        ttk.Button(buttons, text="Restore...", command=restore).pack(side="left")
        # The chosen backup's vital statistics (the owner, 2026-11-09), read-only.
        ttk.Button(buttons, text="Details...", command=show_details).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(buttons, text="Delete Backup...", command=delete).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(buttons, text="Close", command=dialog.destroy).pack(
            side="left", padx=(8, 0)
        )
        refresh()
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.update_idletasks()
        dialog.grab_set()
        dialog.focus_set()

    def _run_restore(self, parent, folder: Path, info, slot) -> None:
        """Confirm exactly what will change, then restore with the game closed."""
        if vv_save_backup.running_game_count(folder):
            messagebox.showerror(
                "Restore Saves",
                f"{vv_save_backup.game_exe_name(folder)} is running.\n\nQuit the game "
                "from its own menu first, then restore: a running game writes its "
                "village over the restored save when it quits. Nothing was changed.",
                parent=parent,
            )
            return
        try:
            # Hashes both copies of every file, which can take a while on a
            # network Documents: off the main thread, behind the wait window.
            # The Secret City: older backups get their second faction's link back first (Codex, #650), so a
            # backup the saves already match still restores the repaired faction file -- after every refusal,
            # so a refused restore changes nothing (prepare_restore).
            def check() -> "vv_save_backup.RestorePlan":
                return vv_save_backup.prepare_restore(folder, info.path, slot)[0]

            plan = self._run_with_wait("Checking the backup\u2026", check)
        except (vv_save_backup.BackupError, OSError) as exc:
            messagebox.showerror("Restore Saves", str(exc), parent=parent)
            return
        if plan.changes == 0:
            messagebox.showinfo(
                "Restore Saves",
                "Your saves already match this backup; there is nothing to restore.",
                parent=parent,
            )
            return
        what = "the whole save folder" if slot is None else f"Save {slot} only"
        if not messagebox.askyesno(
            "Restore Saves", self._restore_question(what, folder.name, info.label, plan), parent=parent,
        ):
            return
        try:
            result = self._run_with_wait(
                "Restoring saves…",
                lambda: vv_save_backup.restore_backup(folder, info.path, slot),
            )
        except (vv_save_backup.BackupError, OSError) as exc:
            self.status_var.set("Restore Saves: the restore did not complete.")
            messagebox.showerror("Restore Saves", str(exc), parent=parent)
            return
        undo = (
            f"\n\nYour saves from before the restore are in:\n"
            f"{result.before_restore.backup_folder}"
            if result.before_restore
            else ""
        )
        self.status_var.set(f"Restore Saves: {folder.name} restored from {info.label}.")
        messagebox.showinfo(
            "Restore Saves",
            f"Restored {what} from the backup of {info.label}: every file was "
            f"checked against the backup.{undo}{self._second_faction_words(result)}",
            parent=parent,
        )

    RESTORE_LISTED = 20       # file names the restore question lists at most, all its lists together
    RESTORE_KEPT_LISTED = 5   # of them, the kept files always get this many (or all, if fewer)

    @classmethod
    def _restore_question(cls, what: str, folder_name: str, label: str, plan) -> str:
        """The restore's Yes / No question: the files it replaces, adds and removes, then the files it keeps
        (plan.kept: only in a log folder the player moved, not in the backup, never removed through the link; not
        always newer: a backup made before moved logs were backed up has none of them, old ones too).

        A plain Windows MessageBox, which has no scroll bars (scroll_both leaves it as it is), so it stays inside
        the screen by listing at most RESTORE_LISTED file names in all, each list ending in "... and N more".
        With nothing kept the words are exactly what they were before the kept files were listed."""
        lines = (
            [f"Replace: {path}" for path in plan.replace]
            + [f"Add: {path}" for path in plan.add]
            + [f"Remove: {path}" for path in plan.remove]
        )
        kept = [f"Keep: {path}" for path in plan.kept]
        kept_room = min(len(kept), max(cls.RESTORE_KEPT_LISTED, cls.RESTORE_LISTED - len(lines)))
        room = cls.RESTORE_LISTED - kept_room
        shown = "\n".join(lines[:room])
        if len(lines) > room:
            shown += f"\n... and {len(lines) - room} more"
        if kept:
            shown += (f"\n\nKept (not in this backup, never removed): {len(kept)} file(s)\n\n"
                      + "\n".join(kept[:kept_room]))
            if len(kept) > kept_room:
                shown += f"\n... and {len(kept) - kept_room} more"
        return (
            f"Restore {what} of {folder_name} from the backup of {label}?\n\n"
            f"{len(plan.replace)} file(s) will be replaced, {len(plan.add)} added and "
            f"{len(plan.remove)} removed:\n\n{shown}\n\nYour saves as they are now "
            "are backed up first, so this can be undone."
        )

    @staticmethod
    def _second_faction_words(result) -> str:
        """The Secret City: which saves had their second faction linked again (vv3_second_faction)."""
        lines = []
        backups = sum(1 for slots in result.backups_relinked.values() for ok in slots.values() if ok)
        if backups:
            lines.append(f"The second faction was linked again in {backups} save(s) of older backups, made before "
                         "the patcher kept it.")
        for slot, ok in sorted(result.second_factions.items()):
            lines.append(f"Save {slot}: its second faction was linked again." if ok else
                         f"Save {slot}: its second faction could not be found for this backup's save (no copy "
                         "the game wrote of it is left); restore a newer backup to keep it.")
        missing = sum(1 for slots in result.backups_relinked.values() for ok in slots.values() if not ok)
        if missing:
            lines.append(f"{missing} save(s) in older backups could not be linked again: no copy the game wrote "
                         "of them is left.")
        return "\n\n" + "\n".join(lines) if lines else ""

    # -- Rename Tribe -------------------------------------------------------

    def _rename_single_tribe(self) -> None:
        """Rename Tribe for the game chosen on the One Game tab."""
        build = self._single_build()
        if build is not None:
            self._rename_tribe(build)

    def _rename_tribe(self, build) -> None:
        """Pick a game, its save folder and a slot, then type the new name.

        The slot list is read from the saves and is only for choosing; the
        counter and every refusal come from vv_tribe_rename, which holds each
        game's own limit. The rename itself runs off the main thread.
        """
        documents = vv_save_backup.documents_folder()
        if documents is None:
            messagebox.showerror(
                "Rename Tribe",
                "Windows did not report where your Documents folder is, so the "
                "save folders cannot be found.",
            )
            return
        titles = [item.title for item in self.builds]
        dialog = tk.Toplevel(self)
        dialog.title("Rename Tribe")
        dialog.transient(self)
        frame = scrollable_frame(dialog, padding=16)
        ttk.Label(
            frame,
            text=(
                "Changes the tribe's name inside its save. The game must be "
                "closed: it saves when you quit it, which would put the old "
                "name back. The save folder is backed up first, into "
                "<save folder>\\Backups\\<date and time> (listed as \"before rename\"), "
                "and the patcher's logs get one line noting the new name."
            ),
            wraplength=560,
            justify="left",
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))

        game_var = tk.StringVar(value=build.title if build is not None else titles[0])
        folder_var = tk.StringVar()
        name_var = tk.StringVar()
        counter_var = tk.StringVar()
        problem_var = tk.StringVar()
        note_var = tk.StringVar()
        state: dict = {"folders": [], "slots": []}

        ttk.Label(frame, text="Game:").grid(row=1, column=0, sticky="w")
        game_box = ttk.Combobox(
            frame, textvariable=game_var, values=titles, state="readonly", width=48
        )
        game_box.grid(row=1, column=1, columnspan=2, sticky="we", pady=2)
        ttk.Label(frame, text="Save folder:").grid(row=2, column=0, sticky="w")
        folder_box = ttk.Combobox(frame, textvariable=folder_var, state="readonly", width=48)
        folder_box.grid(row=2, column=1, columnspan=2, sticky="we", pady=2)
        ttk.Label(frame, text="Tribe:").grid(row=3, column=0, sticky="nw", pady=(4, 0))
        slot_box, slot_list = scrolled_listbox(frame, height=5, width=60, exportselection=False)
        slot_box.grid(row=3, column=1, columnspan=2, sticky="we", pady=(4, 2))
        ttk.Label(frame, text="New name:").grid(row=4, column=0, sticky="w", pady=(8, 0))
        name_entry = ttk.Entry(frame, textvariable=name_var, width=36)
        name_entry.grid(row=4, column=1, sticky="w", pady=(8, 0))
        counter = ttk.Label(frame, textvariable=counter_var)
        counter.grid(row=4, column=2, sticky="w", padx=(8, 0), pady=(8, 0))
        ttk.Label(
            frame, textvariable=problem_var, foreground="#a01010",
            wraplength=560, justify="left",
        ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Label(
            frame, textvariable=note_var, wraplength=560, justify="left",
        ).grid(row=6, column=0, columnspan=3, sticky="w", pady=(2, 0))
        buttons = ttk.Frame(frame)
        buttons.grid(row=7, column=0, columnspan=3, sticky="w", pady=(12, 0))
        rename_button = ttk.Button(buttons, text="Rename")
        rename_button.pack(side="left")
        ttk.Button(buttons, text="Close", command=dialog.destroy).pack(side="left", padx=(8, 0))
        # The read-only reconciliation, run as soon as a tribe is chosen (src/vv_reconcile_view.py).
        reconcile_var = tk.StringVar()
        ttk.Label(frame, textvariable=reconcile_var, wraplength=560, justify="left").grid(
            row=8, column=0, columnspan=3, sticky="w", pady=(8, 0))

        def game() -> vv_tribe_rename.GameSaves:
            return vv_tribe_rename.game_for_title(game_var.get())

        def chosen_slot():
            picked = slot_list.curselection()
            if not picked:
                return None
            return state["slots"][picked[0]]

        def refresh_check(*_args) -> None:
            saves = game()
            name = name_var.get()
            stored = vv_tribe_rename.byte_length(name)
            counter_var.set(f"{stored} / {vv_tribe_rename.vv_long_names.SHARED_NAME_BYTES} bytes ({len(name)} characters)")
            counter.configure(
                foreground="#a01010" if stored > vv_tribe_rename.vv_long_names.SHARED_NAME_BYTES else ""
            )
            problem = None
            info = chosen_slot()
            if state["folders"] and info is not None and not info.problem:
                vv_reconcile_view.watch(dialog, reconcile_var, state["folders"][folder_box.current()],
                                        saves.number, info.slot)
            else:
                vv_reconcile_view.forget(dialog)
                reconcile_var.set("")
            if not state["folders"]:
                problem = "No save folder was found for this game."
            elif info is None:
                problem = "Choose a tribe."
            elif info.problem:
                problem = info.problem
            elif name:
                problem = vv_tribe_rename.name_problem(saves, name, long_names=True)
                if problem is None and name == info.name:
                    problem = "That is already this tribe's name."
            problem_var.set(problem or "")
            if problem is None and name and stored > vv_tribe_rename.name_room(saves):
                note_var.set(vv_translations.display_text(saves.number, vv_tribe_rename.LONG_NAME_NOTE))
            else:
                note_var.set(
                    "Allowed. The game's Change Tribe screen will show this name cut "
                    "short, as it does long names the game itself makes; the game "
                    "keeps and shows the whole name everywhere else."
                    if problem is None and name and vv_tribe_rename.shown_shortened(saves, name)
                    else ""
                )
            ok = problem is None and bool(name)
            rename_button.configure(state="normal" if ok else "disabled")

        def load_slots(*_args) -> None:
            slot_list.delete(0, "end")
            state["slots"] = []
            index = folder_box.current()
            if 0 <= index < len(state["folders"]):
                state["slots"] = vv_tribe_rename.read_slots(game(), state["folders"][index])
                for info in state["slots"]:
                    slot_list.insert("end", info.label)
                first = next(
                    (n for n, info in enumerate(state["slots"]) if not info.problem), None
                )
                if first is not None:
                    slot_list.selection_set(first)
            refresh_check()

        def load_folders(*_args) -> None:
            state["folders"] = vv_tribe_rename.rename_folders(game_var.get(), documents)
            folder_box.configure(values=[folder.name for folder in state["folders"]])
            if state["folders"]:
                folder_box.current(0)
            else:
                folder_var.set("")
            load_slots()

        def start() -> None:
            info = chosen_slot()
            if info is None or not state["folders"]:
                return
            folder = state["folders"][folder_box.current()]
            saves = game()
            new_name = name_var.get()
            problem = vv_tribe_rename.name_problem(saves, new_name, long_names=True)
            if problem is not None:
                messagebox.showerror("Rename Tribe", problem, parent=dialog)
                return
            if not messagebox.askyesno(
                "Rename Tribe",
                f"Rename \"{info.name}\" (Save {info.slot}) in {folder.name} to "
                f"\"{new_name}\"?\n\nThe save folder is backed up first.",
                parent=dialog,
            ):
                return
            try:
                result = self._run_with_wait(
                    "Renaming the tribe…\n\nThe save folder is backed up first.",
                    lambda: vv_tribe_rename.rename_tribe(saves, folder, info.slot, new_name),
                )
            except (vv_tribe_rename.RenameError, vv_save_backup.BackupError, OSError) as exc:
                self.status_var.set("Rename Tribe: nothing was renamed.")
                messagebox.showerror("Rename Tribe", str(exc), parent=dialog)
                load_slots()
                return
            self.status_var.set(
                f"Rename Tribe: {result.old_name} is now {result.new_name}."
            )
            moved = (f"; {len(result.data)} patcher data file(s) moved to the new name"
                     if result.data else "")
            messagebox.showinfo(
                "Rename Tribe",
                f"\"{result.old_name}\" is now \"{result.new_name}\" "
                f"(Save {result.slot}, {folder.name}).\n\n"
                f"{len(result.changed)} save file(s) changed and read back; "
                f"{len(result.notes)} log(s) noted the rename{moved}.\n\n"
                f"Backup: {result.backup.backup_folder}",
                parent=dialog,
            )
            name_var.set("")
            load_slots()

        rename_button.configure(command=start)
        game_box.bind("<<ComboboxSelected>>", load_folders)
        folder_box.bind("<<ComboboxSelected>>", load_slots)
        slot_list.bind("<<ListboxSelect>>", refresh_check)
        name_var.trace_add("write", refresh_check)
        frame.columnconfigure(1, weight=1)
        load_folders()
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.update_idletasks()
        dialog.grab_set()
        name_entry.focus_set()

    # -- Family Tree Maker / Village Matchmaker (src/vv_genealogy_window.py) --

    def _family_tree_single(self) -> None:
        """Family Tree Maker for the game chosen on the One Game tab."""
        build = self._single_build()
        if build is not None:
            vv_genealogy_window.open_family_tree(self, build)

    def _matchmaker_single(self) -> None:
        """Village Matchmaker for the game chosen on the One Game tab."""
        build = self._single_build()
        if build is not None:
            vv_genealogy_window.open_pair_suggestions(self, build)

    def _game_mechanics_single(self) -> None:
        """Game Mechanics for the game chosen on the One Game tab (src/vv_game_mechanics_window.py)."""
        build = self._single_build()
        if build is not None:
            vv_game_mechanics_window.open_game_mechanics(self, build)

    # -- Check Saves & Logs / Repair Saves & Logs -------------------------------------------

    def _check_single_logs(self) -> None:
        """Check Saves & Logs for the game chosen on the One Game tab."""
        build = self._single_build()
        if build is not None:
            self._log_tool(build, repair=False)

    def _repair_single_logs(self) -> None:
        """Repair Saves & Logs for the game chosen on the One Game tab."""
        build = self._single_build()
        if build is not None:
            self._log_tool(build, repair=True)

    def _log_tool(self, build, repair: bool) -> None:
        """Pick a game, its save folder and a slot, then Check or Repair its logs.

        Check Saves & Logs runs the read-only checker (vv_log_tools.check_logs) and
        shows its report; it writes nothing, so it may run with the game open.
        Repair Saves & Logs repairs nothing itself: with the game closed it backs the
        folder up, clears the cross-check's markers and approves the repair
        (vv_log_tools.approve_repair), so the next time the village is played
        the game repairs it without asking.
        """
        title = "Repair Saves & Logs" if repair else "Check Saves & Logs"
        documents = vv_save_backup.documents_folder()
        if documents is None:
            messagebox.showerror(
                title,
                "Windows did not report where your Documents folder is, so the "
                "save folders cannot be found.",
            )
            return
        titles = [item.title for item in self.builds]
        dialog = tk.Toplevel(self)
        dialog.title(title)
        dialog.transient(self)
        frame = scrollable_frame(dialog, padding=16)
        if repair:
            intro = (
                "Has the game repair this village's logs the next time you play it, "
                "without asking: everything confirmed wrong is put right, backed up "
                "and listed in the Repairs log. Nothing is repaired now. The game "
                "must be closed. The save folder is backed up first, into <save "
                "folder>\\Backups\\<date and time> (listed as \"before repair re-arm\"). "
                "One thing is done before the checklist opens, and stays done if you "
                "then cancel: when the village gives arriving villagers their own new "
                "last name automatically (the last-names setting, on by default), each "
                "arrived villager with no last name gets one first (backed up first, "
                "and listed in the checklist and the Repairs log)."
            )
        else:
            intro = (
                "Checks every log and data file the patcher keeps for one village "
                "against its save, and shows what agrees and what does not. It only "
                "reads: nothing is changed, so the game may be running."
            )
        ttk.Label(frame, text=intro, wraplength=560, justify="left").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 10)
        )
        game_var = tk.StringVar(value=build.title if build is not None else titles[0])
        folder_var = tk.StringVar()
        problem_var = tk.StringVar()
        state: dict = {"folders": [], "slots": []}

        ttk.Label(frame, text="Game:").grid(row=1, column=0, sticky="w")
        game_box = ttk.Combobox(
            frame, textvariable=game_var, values=titles, state="readonly", width=48
        )
        game_box.grid(row=1, column=1, columnspan=2, sticky="we", pady=2)
        ttk.Label(frame, text="Save folder:").grid(row=2, column=0, sticky="w")
        folder_box = ttk.Combobox(frame, textvariable=folder_var, state="readonly", width=48)
        folder_box.grid(row=2, column=1, columnspan=2, sticky="we", pady=2)
        ttk.Label(frame, text="Tribe:").grid(row=3, column=0, sticky="nw", pady=(4, 0))
        slot_box, slot_list = scrolled_listbox(frame, height=5, width=60, exportselection=False)
        slot_box.grid(row=3, column=1, columnspan=2, sticky="we", pady=(4, 2))
        ttk.Label(
            frame, textvariable=problem_var, foreground="#a01010",
            wraplength=560, justify="left",
        ).grid(row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))
        # The read-only reconciliation, run as soon as a tribe is chosen (src/vv_reconcile_view.py).
        reconcile_var = tk.StringVar()
        ttk.Label(frame, textvariable=reconcile_var, wraplength=560, justify="left").grid(
            row=5, column=0, columnspan=3, sticky="w", pady=(4, 0))
        buttons = ttk.Frame(frame)
        buttons.grid(row=6, column=0, columnspan=3, sticky="w", pady=(12, 0))
        go_button = ttk.Button(buttons, text="Repair Saves & Logs" if repair else "Check")
        go_button.pack(side="left")
        move_button = None
        save_folders_button = None
        restore_button = None
        heathen_masks_button = None
        shorten_button = None
        if repair:
            # The owner, 2026-10-09: "Repair logs should have the move legacy files button!" -- for
            # the chosen save folder, whichever tribe is picked (src/vv_move_old_names.py).
            move_button = ttk.Button(
                buttons, text="Move Old Files to New Names...",
                command=lambda: self._move_old_files(dialog, state["folders"][folder_box.current()])
                if state["folders"] else None,
            )
            move_button.pack(side="left", padx=(8, 0))
            # The owner, 2026-10-17: "ADD A BUTTON TO MOVE EXISTING FILES TO ITS SAVE FOLDER" -- every save
            # slot of the chosen save folder, only when pressed (src/vv_move_to_save_folders.py).
            save_folders_button = ttk.Button(
                buttons, text="Move Files to Save Folders...",
                command=lambda: self._move_to_save_folders(dialog, state["folders"][folder_box.current()])
                if state["folders"] else None,
            )
            save_folders_button.pack(side="left", padx=(8, 0))
            # A New Home's parents lost by v1.35.66/67 (the title screen's founders): given back from the
            # copies the patcher kept of the parentage file, for the chosen tribe (src/vv1_parents_restore.py).
            restore_button = ttk.Button(
                buttons, text="Restore A New Home Parents...",
                command=lambda: self._restore_vv1_parents(dialog, state["folders"][folder_box.current()], chosen())
                if state["folders"] and chosen() is not None and game().number == 1 else None,
            )
            restore_button.pack(side="left", padx=(8, 0))
            self._help_button(buttons, "repair_logs").pack(side="left", padx=(2, 0))
            # The owner, 2026-11-22: "an option in repair logs to restore the proper masks to heathens that
            # reconverted into heathens" -- New Believers, the chosen tribe (src/vv5_heathen_masks_restore.py).
            # On a row of its own, so the row above keeps its width.
            more = ttk.Frame(frame)
            more.grid(row=7, column=0, columnspan=3, sticky="w", pady=(6, 0))
            heathen_masks_button = ttk.Button(
                more, text="Restore Heathen Masks...",
                command=lambda: self._restore_heathen_masks(dialog, state["folders"][folder_box.current()], chosen())
                if state["folders"] and chosen() is not None and game().number == 5 else None,
            )
            heathen_masks_button.pack(side="left")
            # The owner, 2026-12-29: "for the patcher files in the save folder use short filenames" -- the
            # older builds' backups and repair copies, only when pressed (src/vv_shorten_names.py).
            shorten_button = ttk.Button(
                more, text="Shorten Long File Names...",
                command=lambda: self._shorten_long_names(dialog, state["folders"][folder_box.current()])
                if state["folders"] else None,
            )
            shorten_button.pack(side="left", padx=(8, 0))
        ttk.Button(buttons, text="Close", command=dialog.destroy).pack(side="left", padx=(8, 0))

        def game() -> vv_tribe_rename.GameSaves:
            return vv_tribe_rename.game_for_title(game_var.get())

        def chosen():
            picked = slot_list.curselection()
            if not picked or not state["folders"]:
                return None
            info = state["slots"][picked[0]]
            return info if info.name is not None else None

        def refresh(*_args) -> None:
            problem = None
            if not state["folders"]:
                problem = "No save folder was found for this game."
            elif chosen() is None:
                problem = "Choose a tribe."
            problem_var.set(problem or "")
            go_button.configure(state="normal" if problem is None else "disabled")
            if problem is None:
                # Only read here, for Check and Repair alike: Repair writes the report when Repair is pressed.
                vv_reconcile_view.watch(dialog, reconcile_var, state["folders"][folder_box.current()],
                                        game().number, chosen().slot, export=False)
            else:
                vv_reconcile_view.forget(dialog)
                reconcile_var.set("")
            if move_button is not None:
                move_button.configure(state="normal" if state["folders"] else "disabled")
            if save_folders_button is not None:
                save_folders_button.configure(state="normal" if state["folders"] else "disabled")
            if shorten_button is not None:
                shorten_button.configure(state="normal" if state["folders"] else "disabled")
            if restore_button is not None:
                restore_button.configure(
                    state="normal" if problem is None and game().number == 1 else "disabled")
            if heathen_masks_button is not None:
                heathen_masks_button.configure(
                    state="normal" if problem is None and game().number == 5 else "disabled")

        def load_slots(*_args) -> None:
            slot_list.delete(0, "end")
            state["slots"] = []
            index = folder_box.current()
            if 0 <= index < len(state["folders"]):
                state["slots"] = vv_tribe_rename.read_slots(game(), state["folders"][index])
                for info in state["slots"]:
                    slot_list.insert("end", info.label)
                first = next(
                    (n for n, info in enumerate(state["slots"]) if info.name is not None), None
                )
                if first is not None:
                    slot_list.selection_set(first)
            refresh()

        def load_folders(*_args) -> None:
            state["folders"] = vv_save_backup.find_save_folders(game_var.get(), documents)
            folder_box.configure(values=[folder.name for folder in state["folders"]])
            if state["folders"]:
                folder_box.current(0)
            else:
                folder_var.set("")
            load_slots()

        def start() -> None:
            info = chosen()
            if info is None:
                return
            folder = state["folders"][folder_box.current()]
            number = game().number
            if repair:
                self._repair_logs(dialog, folder, number, info)
                # The "Please wait" window took the grab and released it on
                # closing; take it back so the main window stays inert.
                _regrab(dialog)
            else:
                self._check_logs(dialog, folder, number, info)

        go_button.configure(command=start)
        game_box.bind("<<ComboboxSelected>>", load_folders)
        folder_box.bind("<<ComboboxSelected>>", load_slots)
        slot_list.bind("<<ListboxSelect>>", refresh)
        frame.columnconfigure(1, weight=1)
        load_folders()
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.update_idletasks()
        dialog.grab_set()

    def _game_folders_for(self, folder: Path) -> list[Path]:
        """Where the game that saves into `folder` may be: a built game folder has the save folder's
        own name, beside the original game's folder or in the chosen output folder."""
        places = [Path(p) for p in self.last_modified_paths.values()]
        sources = [self.exe_var.get().strip()] + [var.get().strip() for var in self.all_folder_vars.values()]
        for value in filter(None, sources):
            source = Path(value)
            source = source.parent if source.suffix.lower() == ".exe" else source
            for root in filter(None, (self._output_root(), source.parent)):
                places.append(Path(root) / folder.name)
        return places

    def _move_old_files(self, parent, folder: Path) -> None:
        """Repair Saves & Logs' "Move Old Files to New Names..." (src/vv_move_old_names.py): list what
        is still under an older build's name, ask, then move it with the game closed."""
        title = "Move Old Files to New Names"
        try:
            items = vv_move_old_names.plan(folder)
        except OSError as exc:
            messagebox.showerror(title, f"The save folder could not be read ({exc}). Nothing was changed.",
                                 parent=parent)
            return
        if not items:
            messagebox.showinfo(title, f"Nothing in {folder.name} is under an older name. Nothing to move.",
                                parent=parent)
            return
        exe = vv_save_backup.game_exe_name(folder)
        if vv_save_backup.running_game_count(folder):
            messagebox.showerror(
                title, f"{exe} is running.\n\nQuit the game first (from its own menu), then try again. "
                "Moving old files never pauses or closes a game. Nothing was changed.", parent=parent)
            return
        patched = vv_move_old_names.patched_by(folder, self._game_folders_for(folder))
        if patched.refused:
            messagebox.showerror(title, vv_move_old_names.refusal(patched), parent=parent)
            return
        shown = [item.describe() for item in items[:20]]
        if len(items) > 20:
            shown.append(f"... and {len(items) - 20} more")
        if patched.version is not None:
            who = f"The game was patched by v{'.'.join(map(str, patched.version))}, which reads the new names."
        else:
            who = ("The patcher cannot tell which version patched this game. Patch it again with this "
                   "patcher first if you are not sure.")
        if not messagebox.askyesno(
                title,
                f"{folder.name}: these are still under the names an older patcher used:\n\n"
                + "\n".join(shown)
                + "\n\nDo this only once EVERY game that plays this save is patched with v1.35.64 or "
                "newer: older patches look only under the old names, and would find their logs and "
                f"records missing. {who}\n\nThe save folder is backed up first. Nothing is deleted: "
                "whatever is replaced is kept in Copies Made Before Repairs.\n\nMove them now?",
                parent=parent):
            return
        try:
            result = self._run_with_wait(
                "Moving the old files…\n\nThe save folder is backed up first.",
                lambda: vv_move_old_names.move_old_files(folder, patched=patched),
            )
        except (vv_log_tools.LogToolError, vv_save_backup.BackupError, OSError) as exc:
            _regrab(parent)
            self.status_var.set("Move Old Files to New Names did not finish. See the message for what moved.")
            messagebox.showerror(title, str(exc), parent=parent)
            return
        _regrab(parent)
        lines = result.lines() or ["Nothing needed moving."]
        if len(lines) > 30:
            lines = lines[:30] + [f"... and {len(lines) - 30} more (all of it is in the Repairs Made log)"]
        if result.backup is not None:
            lines.append(f"Backup: {result.backup.backup_folder}")
        self.status_var.set(f"Move Old Files to New Names: {folder.name} done.")
        messagebox.showinfo(title, "\n".join(lines), parent=parent)

    def _move_to_save_folders(self, parent, folder: Path) -> None:
        """Repair Saves & Logs' "Move Files to Save Folders..." (src/vv_move_to_save_folders.py): list
        every file of a save still in the older folders and where it goes, and what is not moved and why;
        ask (Cancel is the default); then move them with the game closed."""
        title = vv_move_to_save_folders.TITLE
        try:
            work = vv_move_to_save_folders.plan(folder)
        except OSError as exc:
            messagebox.showerror(title, f"The save folder could not be read ({exc}). Nothing was changed.",
                                 parent=parent)
            return
        if not work.moves:
            messagebox.showinfo(title, f"No save's files in {folder.name} are left in the older folders. "
                                "Nothing to move.", parent=parent)
            return
        exe = vv_save_backup.game_exe_name(folder)
        if vv_save_backup.running_game_count(folder):
            messagebox.showerror(
                title, f"{exe} is running.\n\nQuit the game first (from its own menu), then try again. "
                "Moving files never pauses or closes a game. Nothing was changed.", parent=parent)
            return
        game_folders = self._game_folders_for(folder)
        check = vv_move_to_save_folders.check_install(folder, game_folders)
        if check.refused:
            messagebox.showerror(title, check.message(), parent=parent)
            return
        if not self._move_to_save_folders_dialog(parent, work.describe()):
            return
        try:
            result = self._run_with_wait(
                "Moving the files to the save folders…\n\nEach file is copied first.",
                lambda: vv_move_to_save_folders.move_to_save_folders(folder, game_folders, confirmed=work),
            )
        except (vv_log_tools.LogToolError, OSError) as exc:
            _regrab(parent)
            self.status_var.set("Move Files to Save Folders did not finish; everything was put back.")
            messagebox.showerror(title, str(exc), parent=parent)
            return
        _regrab(parent)
        lines = [f"Moved: {m.old} -> {m.new}" for m in result.moved] or ["Nothing needed moving."]
        lines += result.notes
        if len(lines) > 30:
            lines = lines[:30] + [f"... and {len(lines) - 30} more (all of it is in each save's Repairs Made log)"]
        if result.copies:
            lines.append(f"Copies made first: {vv_move_to_save_folders.copies_folder(result.copies.values())}")
        self.status_var.set(f"Move Files to Save Folders: {folder.name} done.")
        messagebox.showinfo(title, "\n".join(lines), parent=parent)

    def _shorten_long_names(self, parent, folder: Path) -> None:
        """Repair Saves & Logs' "Shorten Long File Names..." (src/vv_shorten_names.py): list every older
        backup and repair copy with a long name and its short one; ask (Cancel is the default); then rename
        them with the game closed."""
        title = vv_shorten_names.TITLE
        exe = vv_save_backup.game_exe_name(folder)
        if vv_save_backup.running_game_count(folder):
            messagebox.showerror(
                title, f"{exe} is running.\n\nQuit the game first (from its own menu), then try again. "
                "Shortening names never pauses or closes a game. Nothing was changed.", parent=parent)
            return
        try:
            work = self._run_with_wait("Looking for long file names\u2026\n\nNothing is changed.",
                                       lambda: vv_shorten_names.plan(folder))
        except (OSError, vv_save_backup.BackupError) as exc:
            _regrab(parent)
            messagebox.showerror(title, f"The save folder could not be read ({exc}). Nothing was changed.",
                                 parent=parent)
            return
        _regrab(parent)
        if work.empty:
            left = [f"{what} -- {why}" for what, why in work.left[:20]]
            messagebox.showinfo(title, f"No backup or repair copy in {folder.name} has a long name to shorten."
                                + ("\n\nToo long and left as they are:\n" + "\n".join(left) if left else ""),
                                parent=parent)
            return
        if not self._move_to_save_folders_dialog(
                parent, work.describe(), title=title, yes="Shorten",
                intro="Backups and repair copies older patchers made have long names, and Windows refuses a path "
                      "of 260 characters or more. These get short names. Files are only renamed: nothing in them "
                      "changes and nothing is deleted."):
            return
        try:
            result = self._run_with_wait("Shortening the file names\u2026",
                                         lambda: vv_shorten_names.shorten(folder, confirmed=work))
        except (vv_shorten_names.ShortenError, vv_save_backup.BackupError, OSError) as exc:
            _regrab(parent)
            messagebox.showerror(title, str(exc), parent=parent)
            return
        _regrab(parent)
        lines = [f"Backups given a short name: {result.backups}",
                 f"Files inside backups given a short name: {result.inside}",
                 f"Repair copies given a short name: {result.copies}"]
        if result.problems:
            shown = result.problems[:20]
            lines += ["", f"Not renamed, left as they were ({len(result.problems)}):", *shown]
            if len(result.problems) > len(shown):
                lines.append(f"... and {len(result.problems) - len(shown)} more")
        self.status_var.set(f"{title}: {folder.name} done.")
        (messagebox.showwarning if result.problems else messagebox.showinfo)(title, "\n".join(lines), parent=parent)

    def _move_to_save_folders_dialog(
            self, parent, description: str, title: str = vv_move_to_save_folders.TITLE, yes: str = "Move",
            intro: str = "These files of the older folders move into each save's own folder. Do this only once "
                         "every game that plays this save is patched with this patcher. Nothing is deleted "
                         "until its new copy is checked.") -> bool:
        """Move Files to Save Folders' confirmation: every file to move, from where to where, per save, and
        what is not moved and why (Shorten Long File Names' too: `title`, `yes`, `intro`).  True only on the
        `yes` button; Cancel is the default (focused; Return and Escape cancel)."""
        window = tk.Toplevel(parent)
        window.title(title)
        window.transient(parent)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, wraplength=760, justify="left", text=intro).pack(anchor="w", pady=(0, 8))
        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        text = vv_tool_fonts.tool_text(body, wrap="word", width=110, height=24)
        # Both bars always shown (the owner, 2026-12-12); the sideways one stays grayed while the words wrap.
        scroll_both.bars(text, body)
        scroll_both.always_resizable(window)
        text.insert("1.0", description)
        text.configure(state="disabled")
        outcome = {"yes": False}

        def move() -> None:
            outcome["yes"] = True
            window.destroy()

        buttons = ttk.Frame(frame)
        buttons.pack(anchor="w", pady=(8, 0))
        ttk.Button(buttons, text=yes, command=move).pack(side="left")
        cancel = ttk.Button(buttons, text="Cancel", command=window.destroy, default="active")
        cancel.pack(side="left", padx=(8, 0))
        cancel.focus_set()
        window.bind("<Return>", lambda _e: window.destroy())
        window.bind("<Escape>", lambda _e: window.destroy())
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)
        return outcome["yes"]

    def _restore_vv1_parents(self, parent, folder: Path, info) -> None:
        """Repair Saves & Logs' "Restore A New Home Parents..." (src/vv1_parents_restore.py): list what
        the copies of the parentage file give back, ask, then add it with the game closed."""
        title = "Restore A New Home Parents"
        try:
            work = vv1_parents_restore.plan(folder, info.slot)
        except (vv1_parents_restore.RestoreError, OSError, ValueError) as exc:
            messagebox.showerror(title, str(exc), parent=parent)
            return
        if not work.restored:
            lines = work.lines() or ["Every villager the parentage file names already has their parents, or no "
                                     "copy of the file has any to give back."]
            messagebox.showinfo(title, "Nothing to restore.\n\n" + "\n".join(lines[:30]), parent=parent)
            return
        shown = work.lines()
        if len(shown) > 25:
            shown = shown[:25] + [f"... and {len(shown) - 25} more"]
        if not messagebox.askyesno(
                title,
                f"{folder.name}, Save {info.slot}: the copies the patcher kept of the parentage file give back "
                "these parents. Only villagers with no parents now get any; nothing else changes.\n\n"
                + "\n".join(shown)
                + "\n\nThe save folder is backed up first, and the file is copied into Copies Made Before "
                "Repairs. Restore them now?", parent=parent):
            return
        try:
            result = self._run_with_wait(
                "Restoring the parents…\n\nThe save folder is backed up first.",
                lambda: vv1_parents_restore.restore(folder, info.slot),
            )
        except (vv1_parents_restore.RestoreError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                OSError) as exc:
            _regrab(parent)
            messagebox.showerror(title, str(exc), parent=parent)
            return
        _regrab(parent)
        self.status_var.set(f"Restore A New Home Parents: {len(result.plan.restored)} villager(s) in {folder.name}.")
        messagebox.showinfo(title, f"{len(result.plan.restored)} villager(s) have their parents back. Each is listed "
                            "in the Repairs Made log.", parent=parent)

    def _restore_heathen_masks(self, parent, folder: Path, info) -> None:
        """Repair Saves & Logs' "Restore Heathen Masks..." (src/vv5_heathen_masks_restore.py): list who gets
        their own mask back and who cannot (and why), ask, then write it with the game closed."""
        import vv5_heathen_masks_restore
        title = "Restore Heathen Masks"
        try:
            work = vv5_heathen_masks_restore.survey(folder, info.slot)
        except (vv5_heathen_masks_restore.HeathenMasksError, OSError, ValueError) as exc:
            messagebox.showerror(title, str(exc), parent=parent)
            return
        lines = work.lines()
        if len(lines) > 25:
            lines = lines[:25] + [f"... and {len(lines) - 25} more"]
        if not work.restore:
            messagebox.showinfo(title, "Nothing to restore.\n\n" + ("\n".join(lines) or
                                "No Heathen in this village is known to have joined the tribe and gone back "
                                "with a mask other than blue."), parent=parent)
            return
        if not messagebox.askyesno(
                title,
                f"{folder.name}, Save {info.slot}: these Heathens joined the tribe once and went back. Each gets "
                "back the mask they wore as a Heathen before and acts as an ordinary blue-masked Heathen. "
                + ("The patcher's Village Masks file changes, and the save too: the orange or red Heathen "
                   "behaviour an older build left is cleared. " if work.writes_save else
                   "Only the patcher's Village Masks file changes, never the save. ")
                + "The mask shows with \"Heathens Keep Their Masks When Converted\".\n\n" + "\n".join(lines)
                + "\n\nThe save folder is backed up first, and each changed file is copied into Copies Made Before "
                "Repairs. Restore them now?", parent=parent):
            return
        try:
            result = self._run_with_wait(
                "Restoring the masks…\n\nThe save folder is backed up first.",
                lambda: vv5_heathen_masks_restore.restore(folder, info.slot),
            )
        except (vv5_heathen_masks_restore.HeathenMasksError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                OSError) as exc:
            _regrab(parent)
            messagebox.showerror(title, str(exc), parent=parent)
            return
        _regrab(parent)
        self.status_var.set(f"Restore Heathen Masks: {len(result.restored)} villager(s) in {folder.name}.")
        messagebox.showinfo(title, f"{len(result.restored)} Heathen(s) have their own mask back. Each is listed in "
                            "the Repairs Made log.", parent=parent)

    def _check_logs(self, parent, folder: Path, number: int, info) -> None:
        """Run the read-only checker off the main thread and show its report."""
        # Read here, on the main thread (the game folders come from Tk variables): the worker holds plain values.
        game_folders, numbering_report = self._game_folders_for(folder), self._numbering_report
        try:
            result = self._run_with_wait(
                "Checking the logs…\n\nNothing is changed.",
                lambda: vv_log_tools.check_logs(folder, info.slot, number, game_folders),
            )
            numbering_lines = self._run_with_wait("Checking the names…\n\nNothing is changed.",
                                                  lambda: numbering_report(folder, number, info.slot))
        except (vv_log_tools.LogToolError, OSError) as exc:
            _regrab(parent)
            self.status_var.set("Check Saves & Logs: the logs could not be checked.")
            messagebox.showerror("Check Saves & Logs", str(exc), parent=parent)
            return
        _regrab(parent)
        self.status_var.set(f"Check Saves & Logs: {info.name}: {result.summary}")
        # Check Saves & Logs only reads (audit, 2026-10-20): it writes neither the reconciliation's report
        # nor The Lost Children's PendingElderTotems.dat -- Repair Saves & Logs writes them, once the player
        # presses Repair.  The report is the window below.
        self._show_log_report(parent, folder, info, result, numbering_lines)

    @staticmethod
    def _numbering_report(folder: Path, number: int, slot: int) -> list[str]:
        """Check Saves & Logs' lines on villagers who share a full name (read only; src/vv_number_names.py):
        what numbering would rename -- at the next Repair Saves & Logs when the village's "Number villagers
        who share a name automatically" is on -- and what it leaves for the player to decide."""
        try:
            wanted = vv_number_names.pending(folder, number, slot)
            auto = vv_number_names.read_auto(folder, number, slot)
        except (vv_last_names.LastNamesError, vv_genealogy.GenealogyError, ValueError, OSError, struct.error):
            return []
        if not wanted.renames and not wanted.ordered and not wanted.notes:
            return []
        lines = ["== Villagers who share a name (Number villagers who share a name automatically: "
                 + ("on" if auto else "off") + ")"]
        for (old, _head, _body), new in sorted(vv_number_names.wanted_names(wanted).items(), key=lambda item: item[1]):
            lines.append(f"NOTE  {old} -> {new}: "
                         + ("numbered at the next Repair Saves & Logs." if auto else "not numbered (the setting is off)."))
        lines += [f"ASK   {note}" for note in wanted.notes]
        return lines

    def _show_log_report(self, parent, folder: Path, info, result, extra: list[str] = ()) -> None:
        """The checker's report, in a scrollable read-only window."""
        window = tk.Toplevel(parent)
        window.title(f"Check Saves & Logs - {info.name} (Save {info.slot})")
        window.transient(parent)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(
            frame,
            text=f"{folder.name}\n{info.name}: {result.summary}",
            font=("Segoe UI", 10, "bold"),
            justify="left",
        ).pack(anchor="w")
        ttk.Label(
            frame,
            text=(
                "OK: agrees with the save.  WRONG: confirmed wrong (\"repairable\" "
                "says whether Repair Saves & Logs can have the game put it right).  ASK: a "
                "contradiction only you can settle -- Repair Saves & Logs asks it; nothing changes "
                "until you answer.  NOTE: a "
                "difference that is not proof of an error.  UNCHECKED: nothing to "
                "check it against, or it could not be read."
            ),
            wraplength=760,
            justify="left",
        ).pack(anchor="w", pady=(4, 8))
        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        text = vv_tool_fonts.tool_text(body, wrap="word", width=110, height=30)
        # Both bars always shown (the owner, 2026-12-12); the sideways one stays grayed while the words wrap.
        scroll_both.bars(text, body)
        scroll_both.always_resizable(window)
        text.tag_configure("WRONG", foreground="#a01010")
        text.tag_configure("ASK", foreground="#8a4b00")
        text.tag_configure("file", font=vv_tool_fonts.BOLD)
        for line in result.text.splitlines() + list(extra):
            verdict = line.split(None, 1)[0] if line.strip() else ""
            tag = "file" if line.startswith("== ") else (verdict if verdict in ("WRONG", "ASK") else ())
            text.insert("end", line + "\n", tag)
        text.insert("end", f"\n{result.summary}\n", "file")
        text.configure(state="disabled")

        def close() -> None:
            # Hand the grab back to the picker, which was modal before.
            window.destroy()
            _regrab(parent)

        ttk.Button(frame, text="Close", command=close).pack(anchor="e", pady=(8, 0))
        window.protocol("WM_DELETE_WINDOW", close)
        window.update_idletasks()
        window.grab_set()

    def _repair_logs(self, parent, folder: Path, number: int, info) -> None:
        """Repair one slot's village's logs, with the game closed: the checklist the
        player ticks, and their answers to what the save and the files cannot decide."""
        exe = vv_save_backup.game_exe_name(folder)
        if vv_save_backup.running_game_count(folder):
            messagebox.showerror(
                "Repair Saves & Logs",
                f"{exe} is running.\n\nQuit the game first (from its own menu), "
                "then choose Repair Saves & Logs again. Repair Saves & Logs never pauses or closes "
                "a game. Nothing was changed.",
                parent=parent,
            )
            return
        # Villagers with no last name, first (the owner, v1.35.66), so the check below reads the names
        # as they will be: arrivals get their own new last name automatically, the rest are asked about.
        named_lines = self._missing_last_names_at_repair(parent, folder, number, info)
        skills: dict = {"found": [], "note": None, "reset": False}
        # The Lost Children's totems (src/vv_vv2_totems.py; the owner, 2026-10-19): the two rows' survey
        # and what the player ticked.
        totems: dict = {"survey": None, "note": None, "give": False, "fix": False, "move": False,
                        "put_back": False, "auto": False, "in_save": 0, "in_file": 0}
        # A tribe started over with the same name (src/vv_history_revision.py; the owner, v1.35.73): its
        # villagers proven gone, and the rest kept and listed.  Never ticked until the player ticks it and
        # confirms the list.
        # Undelete villagers (the owner, v1.35.73): the latest history revision's lines put back from the
        # copies it made; offered only when one has something to put back, never ticked by default.
        history: dict = {"plan": None, "note": None, "confirmed": False, "undo": None, "undo_confirmed": False}
        # Number villagers who share a name automatically (src/vv_number_names.py): the village's setting,
        # what the player ticks, and the namesakes numbering leaves as they are (and why).
        numbers: dict = {"auto": True, "notes": [], "changed": False}
        # Read here, on the main thread (the game folders come from Tk variables): the worker holds plain values.
        game_folders = self._game_folders_for(folder)

        def survey():
            checked = vv_log_tools.check_logs(folder, info.slot, number, game_folders)
            try:
                history["plan"] = vv_history_revision.plan(folder, number, info.slot)
            except (vv_log_tools.LogToolError, ValueError, OSError, struct.error) as exc:
                history["note"] = f"The history revision was not offered: a file could not be read ({exc})."
            try:
                history["undo"] = vv_history_revision.undo_plan(folder, number, info.slot)
            except (vv_log_tools.LogToolError, ValueError, OSError) as exc:
                history["note"] = ((history["note"] + " ") if history["note"] else "") + (
                    f"Undelete villagers was not offered: a file could not be read ({exc}).")
            checker = vv_log_tools.load_checker()
            old = checker.old_words(folder, number) if number in checker.WORD_FIXES else []
            # Names the Villager Details screen cut short (src/vv_cut_names.py); one that cannot be
            # read is left to Check Saves & Logs to report.
            try:
                cuts = vv_cut_names.find_cut(folder, number, info.slot)
            except (vv_last_names.LastNamesError, vv_genealogy.GenealogyError, ValueError, OSError,
                    struct.error) as exc:
                # A file locked by another program never stops the repair (review, 2026-10-07).
                cuts = ([], [f"Names cut short by the Villager Details screen were not checked: a file "
                             f"could not be read ({exc})."])
            # Backed-up saves not yet Paused, found here off the window's thread (Codex, #575).
            try:
                unpaused = vv_save_backup.unpaused_backup_saves(folder)
            except OSError:
                unpaused = []
            try:                                # the save's game speed now (Repair can change it)
                speed = vv_save_backup.save_speed(number, vv_last_names.save_path(folder, number, info.slot).read_bytes())
            except OSError:
                speed = None
            # Names the numbering rule now gives otherwise (the owner, 2026-10-08: a number only for
            # the same first AND last name; "Hawa Awanata II" with no other is "Hawa Awanata").
            try:
                wanted = vv_number_names.pending(folder, number, info.slot)
                misnumbered = vv_number_names.wanted_names(wanted)
                numbers["notes"] = wanted.notes     # left as they are: the player decides, never guessed
            except (vv_last_names.LastNamesError, vv_genealogy.GenealogyError, ValueError, OSError,
                    struct.error):
                misnumbered = {}
            # Number villagers who share a name automatically (the owner, 2026-10-20: on by default).
            numbers["auto"] = vv_number_names.read_auto(folder, number, info.slot)
            # Each grave against its records (src/vv_graves.py); one that cannot be read is said so.
            try:
                graves = vv_graves.survey(folder, number, info.slot)
            except (vv_graves.GraveError, vv_last_names.LastNamesError, ValueError, OSError, struct.error) as exc:
                graves = f"The graves were not checked: a file could not be read ({exc})."
            # Custom titles (and New Believers' former-Heathen marks) a change of likes or dislikes took
            # away before v1.35.68 (src/vv_lost_titles.py), from the Island Events log.
            try:
                lost = vv_lost_titles.survey(folder, number, info.slot)
            except (vv_lost_titles.LostTitlesError, vv_last_names.LastNamesError, ValueError, OSError,
                    struct.error) as exc:
                lost = vv_lost_titles.Survey([], [], [f"Lost titles were not checked: a file could not be read ({exc})."])
            # Skill values no game can hold (src/vv_corrupt_skills.py), for the checklist's own row.
            try:
                skills["found"] = vv_corrupt_skills.survey(folder, number, info.slot)
            except (vv_last_names.LastNamesError, ValueError, OSError, struct.error) as exc:
                skills["note"] = f"Skills were not checked: the save could not be read ({exc})."
            # Names an older exporter wrote with '?' for each letter 0x80-0xFF (src/vv_legacy_names.py; the
            # owner, 2026-11-02: "Yes you can rewrite old ? Names").
            try:
                skills["legacy"] = vv_legacy_names.survey(folder, number, info.slot)
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, ValueError, OSError, struct.error) as exc:
                skills["legacy_note"] = f"Old \"?\" names were not checked: a file could not be read ({exc})."
            # A New Home's Golden Child, dead or gone with his record still there (src/vv_golden_child_revive.py).
            if number == vv_golden_child_revive.GAME:
                try:
                    skills["golden"] = vv_golden_child_revive.survey(folder, info.slot)
                except (vv_golden_child_revive.ReviveError, ValueError, OSError, struct.error):
                    skills["golden"] = None
            # New Believers' Heathens, whose age the game never moves (src/vv5_heathen_ages.py; the owner, 2026-11-22).
            if number == vv5_heathen_ages.GAME:
                try:
                    skills["heathen_ages"] = vv5_heathen_ages.survey(folder, info.slot)
                except (vv5_heathen_ages.HeathenAgesError, vv_last_names.LastNamesError, vv_log_tools.LogToolError,
                        ValueError, OSError, struct.error) as exc:
                    skills["heathen_ages_note"] = (f"{vv5_heathen_ages.LABEL}: not checked, a file could not be read "
                                                   f"({exc}).")
                # Heathen Tribe Expansion and Evolution's top-up offer (src/vv5_heathen_top_up.py; the owner,
                # 2026-12-04): only with the row installed and its tribe size on, never ticked for the player.
                try:
                    skills["heathen_top_up"] = vv5_heathen_top_up.survey(folder, info.slot, game_folders)
                except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, ValueError, OSError,
                        struct.error) as exc:
                    skills["heathen_ages_note"] = (skills.get("heathen_ages_note", "") + " "
                                                   f"{vv5_heathen_top_up.LABEL}: not checked, the save could not "
                                                   f"be read ({exc}).").strip()
                # The unsolved puzzles' Heathens (src/vv5_heathen_puzzles.py; the owner, 2026-12-05).
                try:
                    skills["heathen_puzzles"] = vv5_heathen_puzzles.survey(folder, info.slot, game_folders)
                except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, ValueError, OSError,
                        struct.error) as exc:
                    skills["heathen_ages_note"] = (skills.get("heathen_ages_note", "") + " "
                                                   f"{vv5_heathen_puzzles.LABEL}: not checked, the save could not "
                                                   f"be read ({exc}).").strip()
            # The Lost Children's Esteemed Elders' totems (src/vv_vv2_totems.py), for the checklist's rows.
            if number == vv_vv2_totems.GAME:
                try:
                    totems["survey"] = vv_vv2_totems.survey(folder, info.slot)
                except (vv_vv2_totems.TotemError, vv_last_names.LastNamesError, vv_log_tools.LogToolError,
                        ValueError, OSError, struct.error) as exc:
                    totems["note"] = f"Totems were not checked: the save could not be read ({exc})."
                # ElderTotems.dat (src/vv_vv2_totem_store.py): the statues still in the save, the totems in the
                # file, and the village's give-automatically setting.
                try:
                    totems["in_save"] = len(vv_vv2_totem_store.statues_in_save(
                        vv_last_names.save_path(folder, number, info.slot).read_bytes()))
                    stored = vv_vv2_totem_store.read(folder, info.slot)
                    totems["in_file"] = len(stored.totems) if stored is not None else 0
                    totems["auto"] = vv_vv2_totem_store.auto_give(folder, info.slot)
                    # PendingElderTotems.dat is written only once Repair is pressed (audit, 2026-10-20):
                    # Cancel leaves nothing written.
                except (vv_vv2_totem_store.StoreError, vv_vv2_totems.TotemError, vv_last_names.LastNamesError,
                        vv_log_tools.LogToolError, ValueError, OSError, struct.error) as exc:
                    totems["note"] = ((totems["note"] + " ") if totems["note"] else "") + (
                        f"{vv_vv2_totem_store.FILE_NAME} was not checked: a file could not be read ({exc}).")
            # The check above made the plan already (with its one reconciliation); made again only when it
            # could not be.
            kinds = checked.kinds
            if kinds is None:
                kinds = vv_log_additions.plan(folder, number, info.slot, game_folders)
            return (checked, sum(len(f.fixes) for f in old), kinds,
                    cuts, unpaused, speed, misnumbered, graves, lost)

        try:
            (checked, old_words, kinds, (cuts, cut_notes), unpaused, speed, misnumbered,
             graves, lost) = self._run_with_wait("Checking the logs…\n\nNothing is changed.", survey)
            found = (
                f"The read-only check finds {checked.wrong} confirmed wrong ({checked.summary})"
                if checked.wrong
                else f"The read-only check finds nothing confirmed wrong in {info.name}'s logs."
            )
            if named_lines:
                # Done already, before this checklist (the owner's design, v1.35.66): said here, so Cancel
                # is never thought to undo it.
                found += ("\n\nAlready done, before this checklist (Cancel does not undo it):\n"
                          + "\n".join(named_lines))
        except (vv_log_tools.LogToolError, OSError) as exc:
            messagebox.showerror("Repair Saves & Logs", f"The logs could not be checked ({exc}).", parent=parent)
            return
        # Answers changed or cleared in the checklist's Answered questions (src/vv_answered_questions.py):
        # kept when Repair runs, after the backup, and listed in the Repairs Made log.
        answered_state: dict = {"changed": {}, "cleared": set()}
        picked = self._repair_checklist(parent, folder, number, info, found, old_words, kinds, cuts, cut_notes,
                                        unpaused, speed, misnumbered, graves, skills=skills, history=history,
                                        totems=totems, numbers=numbers, answered_state=answered_state)
        if picked is None:
            return
        rearm, chosen, answers, names, numbering, restore_cuts, to_pause, speed_choice, grave_fixes = picked
        repair_folders = self._game_folders_for(folder)    # as they are now, read on the main thread
        try:
            result = self._run_with_wait(
                "Repairing the logs…\n\nThe save folder is backed up first.",
                lambda: vv_log_tools.approve_repair(folder, number, info.slot, chosen=chosen,
                                                    answers=answers, kinds=kinds, rearm=rearm,
                                                    answered_changes=answered_state,
                                                    game_folders=repair_folders),
            )
        except (vv_log_tools.LogToolError, vv_save_backup.BackupError, OSError) as exc:
            # Markers may already be cleared when a later step fails; the
            # error says which, so the status line does not claim none were.
            self.status_var.set("Repair Saves & Logs did not finish. See the message for what changed.")
            messagebox.showerror("Repair Saves & Logs", str(exc), parent=parent)
            return
        # Written only now that the player pressed Repair (audit, 2026-10-20: Check and Cancel write
        # nothing): the reconciliation's report beside the slot's logs (src/vv_reconcile.py export).
        if checked.reconciliation is not None:
            try:
                vv_reconcile.export(checked.reconciliation)
            except OSError:
                pass                    # only the report; the next Repair writes it again
        # The restarted tribe's villagers the player confirmed (src/vv_history_revision.py): planned again
        # now that the lines above are in, and only a villager still proven gone is removed.
        history_lines: list[str] = []
        if history["confirmed"] and history["plan"] is not None:
            try:
                revised = self._run_with_wait(
                    "Removing the villagers of a tribe started over…\n\nEach log is copied first.",
                    lambda: vv_history_revision.revise(folder, number, info.slot, history["plan"], confirm=True))
                history_lines.append(
                    f"{vv_history_revision.LABEL}: {len(revised.removed)} villager(s) removed from "
                    f"{len(revised.files)} log file(s) (copies in Copies Made Before Repairs; each listed in the "
                    f"Repairs log). Kept and listed: {len(history['plan'].kept)}.")
            except (vv_log_tools.LogToolError, OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The history was not revised. {exc}", parent=parent)
        # Undelete villagers (src/vv_history_revision.py undo): after the lines above are in, so they are kept.
        if history.get("undo_confirmed"):
            try:
                undone = self._run_with_wait(
                    "Putting back the villagers the history revision removed…\n\nEach log is copied first.",
                    lambda: vv_history_revision.undo(folder, number, info.slot, confirm=True))
                history_lines.append(
                    f"Undelete villagers: {len(undone.villagers)} villager(s) put back into {len(undone.files)} "
                    "log file(s) (copies in Copies Made Before Repairs; listed in the Repairs log).")
            except (vv_log_tools.LogToolError, OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"No villager was put back. {exc}", parent=parent)
        # The graves the player put right, first of the save edits: the renames below then find each grave
        # under the name its records give it.
        grave_lines = self._fix_graves(parent, folder, number, info, grave_fixes) if grave_fixes else []
        grave_lines = history_lines + grave_lines
        # Lost custom titles next, before any rename: a rename then carries the restored title along.
        grave_lines += self._restore_lost_titles(parent, folder, number, info, lost)
        # Corrupted skill values (src/vv_corrupt_skills.py), before any rename: the record names each
        # villager as the save names them now.
        if skills["reset"]:
            grave_lines += self._reset_corrupt_skills(parent, folder, number, info)
        if skills.get("revive_golden"):
            grave_lines += self._revive_golden_child(parent, folder, info)
        # New Believers' Heathen ages (src/vv5_heathen_ages.py), before any rename: matched by the save's names now.
        if skills.get("catch_up_heathens"):
            grave_lines += self._catch_up_heathen_ages(parent, folder, info)
        if skills.get("top_up_heathens"):
            grave_lines += self._top_up_heathens(parent, folder, info, skills["heathen_top_up"],
                                                 skills["top_up_heathens"])
        if skills.get("fix_heathen_puzzles"):
            grave_lines += self._fix_heathen_puzzles(parent, folder, info, skills["heathen_puzzles"])
        # Old "?" names back to the real names (src/vv_legacy_names.py): the logs only, in place.
        if skills.get("rewrite_legacy"):
            try:
                self._run_with_wait("Rewriting the old \"?\" names…\n\nThe save folder is backed up first.",
                                    lambda: vv_legacy_names.repair(folder, number, info.slot))
                grave_lines.append(f"Rewrote {len(skills['legacy'].found)} old \"?\" name(s) to the real names.")
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                    OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The old \"?\" names were not rewritten. {exc}",
                                     parent=parent)
        # The Lost Children's totems (src/vv_vv2_totems.py), before any rename: the villagers turned into
        # totems first, so a reverted record is never counted as an elder's totem.
        if totems["fix"] or totems["give"] or totems.get("move") or totems.get("put_back"):
            grave_lines += self._vv2_totems(parent, folder, number, info, totems)
        # The passed-away Esteemed Elders the totems companion gives a totem at the next load
        # (PendingElderTotems.dat, its own file only): written once Repair is pressed, after the totem rows.
        if number == vv_vv2_totem_store.GAME and totems.get("survey") is not None:
            try:
                vv_vv2_totem_store.write_pending(folder, info.slot)
            except (vv_vv2_totem_store.StoreError, vv_vv2_totems.TotemError, vv_last_names.LastNamesError,
                    vv_log_tools.LogToolError, ValueError, OSError):
                pass                    # the next Repair tries again; nothing else depends on it
        # The cut names first of the renames, so last names and numbering never work from a cut name
        # (the checklist leaves those off while the cut names are restored).  After the lines above
        # are added: a renamed line changes no line count, and the like / dislike words are put right
        # against the logs as they were written.
        restored = None
        if restore_cuts:
            try:
                restored = self._run_with_wait(
                    "Restoring the names the Villager Details screen cut short…\n\nThe save folder is backed up first.",
                    lambda: vv_cut_names.restore(folder, number, info.slot),
                )
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                    OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The cut names were not restored. {exc}", parent=parent)
        # The village's rule and each villager's own, first: kept under the names they have now, then
        # carried by the renames below.
        ruled = None
        if names is not None and names.get("rules_changed"):
            try:
                ruled = self._run_with_wait(
                    "Keeping the last-name rules…",
                    lambda: vv_last_names.save_own_rules(folder, number, info.slot, names["rule"], names["own"]))
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The last-name rules were not kept. {exc}", parent=parent)
        renamed = None
        nothing_to_name = None
        if names is not None and names["chosen"]:
            try:
                renamed = self._run_with_wait(
                    "Giving the last names…\n\nThe save folder is backed up first.",
                    lambda: vv_last_names.give_last_names(folder, number, info.slot, names["chosen"],
                                                          answers=names["answers"], rule=names.get("rule"),
                                                          mine=names.get("mine_names"),
                                                          whole=names.get("whole")),
                )
            except vv_last_names.NothingToDo as exc:
                nothing_to_name = f"Give villagers last names: {exc}"     # information, not an error
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                    OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The last names were not given. {exc}", parent=parent)
        numbered = None
        nothing_numbered: list[str] | None = None
        if numbering:
            try:
                numbered = self._run_with_wait(
                    "Numbering the duplicate names…\n\nThe save folder is backed up first.",
                    lambda: vv_number_names.number_names(folder, number, info.slot, numbering,
                                                         automatic=numbers["auto"]),
                )
            except vv_number_names.NothingToNumber as exc:
                # Not an error (the owner, 2026-10-20): what is left is shown in the result, never in red.
                nothing_numbered = exc.notes
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                    OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The duplicate names were not numbered. {exc}", parent=parent)
        else:
            # Every number in use kept for VVFP Number Names.dll, so a birth never gets a number a dead or
            # gone namesake had (the owner, 2026-10-20); number_names keeps them itself when it runs.
            try:
                vv_number_names.record_used(folder, number, info.slot)
            except (vv_last_names.LastNamesError, vv_genealogy.GenealogyError, vv_log_tools.LogToolError,
                    ValueError, OSError, struct.error):
                pass
        lines = list(named_lines) + grave_lines
        if names is not None and names.get("arrivals") is not None \
                and names["arrivals"] != vv_last_names.read_arrivals(folder, number, info.slot):
            try:
                vv_last_names.save_arrivals(folder, number, info.slot, names["arrivals"])
                lines.append("Arriving villagers get their own new last name automatically: "
                             + ("on." if names["arrivals"] else "off."))
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The arrivals setting was not kept. {exc}", parent=parent)
        if to_pause:
            paused = self._run_with_wait("Setting the saves to Paused…", lambda: vv_save_backup.pause_saves(to_pause))
            text = f"Game speed set to Paused in {len(paused.paused)} save(s)"
            if paused.already:
                text += f"; {len(paused.already)} already paused"
            if paused.skipped:
                text += "; left as they were: " + "; ".join(f"{p.name} ({why})" for p, why in paused.skipped)
            try:                                # this village's own save may be one of them
                speed = vv_save_backup.save_speed(number, vv_last_names.save_path(folder, number, info.slot).read_bytes())
            except OSError:
                pass
            lines.append(text + ". Each save was paused exactly as the game's own pause key pauses it (its "
                         "game clock stopped and its timers kept), as if you had paused and quit.")
        if restored is not None:
            lines.append(f"Names the Villager Details screen cut short restored: {len(restored.renamed)} villager(s) "
                         f"({', '.join(f'{old} -> {new}' for (old, _h, _b), new in restored.renamed.items())}), "
                         f"in the save and {len(restored.files) - 1} other file(s). "
                         f"Backup: {restored.backup.backup_folder}")
        if ruled is not None:
            lines.append(f"Last names come from: {vv_last_names.INHERIT[names['rule']]}; "
                         f"{len(ruled)} villager(s) with a rule of their own.")
        if renamed is not None:
            lines.append(f"Last names given: {len(renamed.renamed)} villager(s), in the save and "
                         f"{len(renamed.files) - 1} other file(s). Backup: {renamed.backup.backup_folder}")
        elif nothing_to_name:
            lines.append(nothing_to_name)
        if numbered is not None:
            done, wanted = numbered
            lines.append(" ".join([f"Duplicate names numbered: {vv_number_names.renamed_count(done, wanted)} "
                                   f"villager(s), in the save and {len(done.files) - 1} other file(s)."]
                                  + wanted.notes + [f"Backup: {done.backup.backup_folder}"]))
        elif nothing_numbered is not None:
            lines.append("Duplicate names: nothing needed numbering."
                         + (" Left as they are for you to decide (nothing was guessed): " + " ".join(nothing_numbered)
                            if nothing_numbered else ""))
        elif numbers["auto"] and numbers["notes"]:
            lines.append("Villagers who share a name, left as they are for you to decide (nothing was guessed): "
                         + " ".join(numbers["notes"]))
        if numbers["changed"]:
            try:
                vv_number_names.save_auto(folder, number, info.slot, numbers["auto"])
                lines.append("Number villagers who share a name automatically: "
                             + ("on." if numbers["auto"] else "off."))
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The numbering setting was not kept. {exc}", parent=parent)
        # Last, after every repair that rewrites the save: its game speed.
        # Unpausing a closed game's save is allowed, but the game will then catch up the real time
        # since the save was made (the owner, 2026-10-08: "that's intentional"): say so first.
        if (speed_choice and speed_choice != "paused" and speed is not None
                and speed[1] >= vv_save_backup._PAUSED and not messagebox.askyesno(
                    "Repair Saves & Logs",
                    f"The save is Paused. Set to {vv_save_backup.SPEED_CHOICES[speed_choice]}, the next time "
                    f"you play {info.name} (Save {info.slot}) the game will catch up all the time since "
                    "the save was made, as when you quit without pausing. Villagers may age, have babies "
                    "or die in that time.\n\nChange the game speed?", parent=parent)):
            lines.append("Game speed in the save: left as it is (Paused).")
            speed_choice = None
        if speed_choice:
            try:
                changed = self._run_with_wait("Setting the game speed…", lambda: vv_save_backup.set_speed_choice(
                    number, vv_last_names.save_path(folder, number, info.slot), speed_choice))
                lines.append((f"Game speed in the save: {vv_save_backup.speed_words(changed[1])} (its game "
                              "clock and timers now follow it, as the game's own speed change leaves them)."
                              if changed[0] == changed[1] else
                              f"Game speed in the save: {vv_save_backup.speed_words(changed[1])} (was "
                              f"{vv_save_backup.speed_words(changed[0])}), changed exactly as the game's own "
                              "speed control changes it.") if changed else
                             f"Game speed in the save: already {vv_save_backup.SPEED_CHOICES[speed_choice]}.")
            except (vv_save_backup.BackupError, OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The game speed was not changed. {exc}", parent=parent)
        if rearm:
            lines.append(
                f"The next time you play {info.name} (Save {info.slot}), the game will repair "
                "what is confirmed wrong without asking; close it normally from its own menu "
                f"so the repairs are saved. {len(result.cleared)} \"already checked\" marker(s) cleared."
            )
        if result.words:
            lines.append(f"Like and dislike words corrected: {sum(w.count for w in result.words)} "
                         f"in {len(result.words)} log file(s).")
        for kind in kinds:
            fixes = result.added.get(kind.id)
            if fixes:
                done = (f"{sum(f.count for f in fixes)} record(s) put right"
                        if kind.id in ("contradictions", "parents_sex")
                        else f"{sum(f.count for f in fixes)} record(s) removed" if getattr(kind, "removes", None)
                        else f"{sum(f.count for f in fixes)} line(s) added")
                lines.append(f"{kind.label}: {done} in {len(fixes)} log file(s).")
        if getattr(result, "parents", None):
            lines.append(f"Parents put by their sex: {result.parents[0].count} villager(s), in "
                         + ", ".join(f.name for f in result.parents) + ".")
        if getattr(result, "answered", None):
            lines.append(f"The reconciliation's questions you answered: {len(result.answered)} (remembered, and "
                         "listed in the Repairs log).")
        if getattr(result, "kept_answers", None):
            lines.append(f"Answers kept, changed or cleared: {len(result.kept_answers)} (an answer is not asked again; "
                         "see Answered questions in Repair Saves & Logs; listed in the Repairs log).")
        rejoined = getattr(result, "rejoined", None)
        if rejoined is not None and rejoined.restored:
            lines.append("Masks given back to villagers who rejoined the tribe (once; a later Repair never gives them "
                         "again): " + "; ".join(f.line() for f in rejoined.restored) + ".")
        elif rejoined is not None and rejoined.note:
            lines.append(f"Masks of villagers who rejoined the tribe: {rejoined.note}")
        for (old, head, body), new in getattr(result, "renamed", {}).items():
            lines.append(f"{old} (head {head}, body {body}) has the name {new} back, in the save, the logs and the "
                         "patcher's files.")
        # Only the log repairs keep those copies; numbering, last names and cut names back the save folder up instead
        # (each says where), and pausing and the game speed change the save's clock alone.
        if (result.words or any(result.added.values())
                or any(getattr(result, what, None) for what in ("parents", "answered", "kept_answers", "renamed"))
                or getattr(getattr(result, "rejoined", None), "restored", None)):
            lines.append("A copy of each log and data file repaired was kept first, in Copies Made Before Repairs; "
                         "everything is listed in the Repairs log.")
        self.status_var.set(f"Repair Saves & Logs: {info.name} done.")
        messagebox.showinfo(
            "Repair Saves & Logs",
            "\n\n".join(lines + ([f"Backup: {result.backup.backup_folder}"] if result.backup is not None else [])
                        or ["Nothing needed changing, so nothing was changed and no backup was made."]),
            parent=parent,
        )

    # MISSING LAST NAMES (the owner, v1.35.66: "if repair logs detects a missing last name, please prompt
    # the player to add one if auto check is enabled" -- "and direct them how to add last names").  With
    # "Check logs automatically" on, the patcher asks when it opens about the villages whose game asked
    # to be reminded at its quit (vv_last_names.requests), and Repair Saves & Logs asks about the village
    # it repairs.  Last names are given with the game closed, by vv_last_names (backup first, every
    # file swapped in and read back, the save and every log together).
    _LN_HOW = ("To give villagers last names yourself at any time: close the game, choose Repair Saves & "
               "Logs..., pick the game, its save folder and the tribe, and press Repair Saves & Logs. Tick "
               "\"Give villagers last names, in the game and the logs\" and press Choose…: the villagers with "
               "no last name are highlighted, with a last name suggested. Keep it, pick another from the list "
               "or type your own, press OK, then Repair.")

    def _ask_startup_questions(self) -> None:
        """At the patcher's start, with "Check logs automatically" on: every question a game queued at
        its quit (src/vv_startup_questions.py -- the missing last names, and any other feature that
        registers one), for each village whose game is closed now."""
        try:
            if not self.check_logs_var.get():
                return
            documents = vv_save_backup.documents_folder()
            if documents is None:
                return
            for build in self.builds:
                game = vv_tribe_rename.game_for_title(build.title)
                for folder in vv_save_backup.find_save_folders(build.title, documents):
                    queued = vv_startup_questions.pending(folder, game.number)
                    if not queued or vv_save_backup.running_game_count(folder):
                        continue                # asked again the next time, with the game closed
                    tribes = {i.slot: i.name for i in vv_tribe_rename.read_slots(game, folder) if i.name}
                    for question in queued:
                        asker = getattr(self, question.source.asker, None)
                        if asker is not None:
                            asker(folder, game.number, question.slot, tribes.get(question.slot, f"Save {question.slot}"))
        except (tk.TclError, OSError, vv_log_tools.LogToolError):
            pass

    def _ask_missing_last_names_for(self, folder: Path, number: int, slot: int, tribe: str) -> None:
        """The game asked to be reminded of villagers with no last name (vv_last_names.requests)."""
        try:
            missing = self._run_with_wait(
                "Looking for villagers with no last name…\n\nNothing is changed.",
                lambda: vv_last_names.missing_last_names(folder, number, slot))
        except (vv_last_names.LastNamesError, vv_genealogy.GenealogyError, vv_log_tools.LogToolError, OSError,
                ValueError, struct.error):
            return
        if not missing:
            vv_last_names.clear_missing(folder, number, slot)
            return
        self._missing_last_names_prompt(self, folder, number, slot, tribe, missing)

    def _missing_last_names_prompt(self, parent, folder: Path, number: int, slot: int, tribe: str,
                                   missing: list) -> str | None:
        """"These villagers have no last name: ... Give them one now?" -- "Give the suggested names",
        "Choose each…" (the last-names window, their boxes highlighted and the suggestions filled in) or
        "Not now" (not asked again about these villagers).  Returns "given", "chosen", "not now" or None
        (closed: asked again next time)."""
        window = tk.Toplevel(parent)
        window.title("Villagers with no last name")
        window.transient(parent)
        frame = scrollable_frame(window, padding=16)
        lines = missing_last_names_lines(missing)
        ttk.Label(frame, wraplength=640, justify="left",
                  text=f"{tribe} ({folder.name}, Save {slot}): these villagers have no last name:\n\n"
                       + "\n".join(lines) + "\n\nGive them one now? The game must stay closed; the save folder is "
                       "backed up first, and the save and every log are updated together.").pack(anchor="w")
        ttk.Label(frame, wraplength=640, justify="left", foreground="#555555",
                  text="Give the suggested names: each gets the last name shown. Choose each…: the last-names "
                       "window opens with their boxes highlighted. Not now: you are not asked about these "
                       "villagers again (only when another villager has no last name).\n\n" + self._LN_HOW
                  ).pack(anchor="w", pady=(8, 0))
        outcome: dict = {}
        buttons = ttk.Frame(frame)
        buttons.pack(anchor="w", pady=(12, 0))

        def answer(what: str) -> None:
            outcome["answer"] = what
            window.destroy()

        give = ttk.Button(buttons, text="Give the suggested names", command=lambda: answer("given"))
        give.pack(side="left")
        if not any(m.suggested for m in missing):
            give.state(["disabled"])
        ttk.Button(buttons, text="Choose each…", command=lambda: answer("chosen")).pack(side="left", padx=(8, 0))
        ttk.Button(buttons, text="Not now", command=lambda: answer("not now")).pack(side="left", padx=(8, 0))
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)
        what = outcome.get("answer")
        if what == "not now":
            try:
                vv_last_names.write_missing(folder, number, slot, vv_last_names.NOT_NOW,
                                            [m.villager.identity for m in missing])
            except (vv_last_names.LastNamesError, OSError) as exc:
                messagebox.showerror("Last names", f"Your answer could not be kept ({exc}).", parent=parent)
            return what
        if what is None:
            return None
        if vv_save_backup.running_game_count(folder):
            messagebox.showerror("Last names", f"{vv_save_backup.game_exe_name(folder)} is running. Quit the game "
                                 "first (from its own menu); nothing was changed.", parent=parent)
            return None
        if what == "given":
            try:
                result = self._run_with_wait(
                    "Giving the last names…\n\nThe save folder is backed up first.",
                    lambda: vv_last_names.give_missing(folder, number, slot, missing))
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                    vv_genealogy.GenealogyError, OSError) as exc:
                messagebox.showerror("Last names", f"The last names were not given. {exc}", parent=parent)
                return None
            messagebox.showinfo("Last names", f"Last names given: {len(result.renamed)} villager(s), in the save "
                                f"and {len(result.files) - 1} other file(s). Backup: {result.backup.backup_folder}",
                                parent=parent)
            return what
        info = _SlotLike(slot, tribe)
        ids = {m.villager.identity for m in missing}
        names: dict = {"chosen": {m.villager.identity: m.suggested for m in missing if m.suggested},
                       "answers": {}, "mine": set(ids), "highlight": set(ids)}
        names_var = tk.BooleanVar(value=False)
        self._last_names_dialog(parent, folder, number, info, names, names_var)
        if not names_var.get():
            return None
        done = self._apply_last_names(parent, folder, number, slot, names)
        if done:
            try:
                if not vv_last_names.missing_last_names(folder, number, slot):
                    vv_last_names.clear_missing(folder, number, slot)
            except (vv_last_names.LastNamesError, vv_genealogy.GenealogyError, OSError, ValueError, struct.error):
                pass
            messagebox.showinfo("Last names", "\n\n".join(done), parent=parent)
        return "chosen" if done else None

    def _missing_last_names_at_repair(self, parent, folder: Path, number: int, info) -> list[str]:
        """Repair Saves & Logs, with the game closed: arrived villagers with no last name get their own new
        one automatically when the village's arrivals toggle is on (the owner, v1.35.66: "automatically
        assigning unique last names for arrived villagers"); with "Check logs automatically" on, the
        player is asked about the rest -- unless they said "Not now" to every one of them.  Returns the
        lines for Repair's summary."""
        try:
            missing = self._run_with_wait("Looking for villagers with no last name…\n\nNothing is changed.",
                                          lambda: vv_last_names.missing_last_names(folder, number, info.slot))
        except (vv_last_names.LastNamesError, vv_genealogy.GenealogyError, vv_log_tools.LogToolError, OSError,
                ValueError, struct.error):
            return []                           # Check Saves & Logs reports what could not be read
        lines: list[str] = []
        auto = [m for m in missing if m.auto]
        if auto:
            try:
                result = self._run_with_wait(
                    "Giving arrived villagers their own new last name…\n\nThe save folder is backed up first.",
                    lambda: vv_last_names.give_missing(folder, number, info.slot, auto))
                lines.append("Arrived villagers given their own new last name: " + ", ".join(
                    f"{old} -> {new}" for (old, _h, _b), new in result.renamed.items())
                    + f". Backup: {result.backup.backup_folder}")
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                    vv_genealogy.GenealogyError, OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The arrived villagers were not given last names. {exc}",
                                     parent=parent)
        rest = [m for m in missing if not m.auto]
        if rest and self.check_logs_var.get() and vv_last_names.should_ask(folder, number, info.slot, rest):
            self._missing_last_names_prompt(parent, folder, number, info.slot, info.name, rest)
        return lines

    def _apply_last_names(self, parent, folder: Path, number: int, slot: int, names: dict) -> list[str]:
        """What the last-names window chose (`names`), kept and given: the arrivals toggle, the rules,
        then the names.  Each step's own error is shown; returns the lines that say what was done."""
        lines: list[str] = []
        if names.get("arrivals") is not None and names["arrivals"] != vv_last_names.read_arrivals(folder, number, slot):
            try:
                vv_last_names.save_arrivals(folder, number, slot, names["arrivals"])
                lines.append("Arriving villagers get their own new last name automatically: "
                             + ("on." if names["arrivals"] else "off."))
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, OSError) as exc:
                messagebox.showerror("Last names", f"The arrivals setting was not kept. {exc}", parent=parent)
        if names.get("rules_changed"):
            try:
                ruled = self._run_with_wait(
                    "Keeping the last-name rules…",
                    lambda: vv_last_names.save_own_rules(folder, number, slot, names["rule"], names["own"]))
                lines.append(f"Last names come from: {vv_last_names.INHERIT[names['rule']]}; "
                             f"{len(ruled)} villager(s) with a rule of their own.")
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, OSError) as exc:
                messagebox.showerror("Last names", f"The last-name rules were not kept. {exc}", parent=parent)
        if names.get("chosen"):
            try:
                renamed = self._run_with_wait(
                    "Giving the last names…\n\nThe save folder is backed up first.",
                    lambda: vv_last_names.give_last_names(folder, number, slot, names["chosen"],
                                                          answers=names.get("answers"), rule=names.get("rule"),
                                                          mine=names.get("mine_names"), whole=names.get("whole")))
                lines.append(f"Last names given: {len(renamed.renamed)} villager(s), in the save and "
                             f"{len(renamed.files) - 1} other file(s). Backup: {renamed.backup.backup_folder}")
            except vv_last_names.NothingToDo as exc:
                lines.append(f"Give villagers last names: {exc}")         # information, not an error
            except (vv_last_names.LastNamesError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                    OSError) as exc:
                messagebox.showerror("Last names", f"The last names were not given. {exc}", parent=parent)
        return lines

    def _repair_checklist(self, parent, folder: Path, number: int, info, found: str, old_words: int,
                          kinds: list, cuts: list = (), cut_notes: list = (), unpaused: list = (),
                          speed: tuple | None = None, misnumbered: dict | None = None, graves=None,
                          skills: dict | None = None, history: dict | None = None, totems: dict | None = None,
                          numbers: dict | None = None, answered_state: dict | None = None):
        """The Repair Saves & Logs checklist (the owner, 2026-10-06): what to repair and add, each
        ticked or not, and the questions the save and the files cannot answer.  `cuts`: the names
        the Villager Details screen cut short (vv_cut_names.find_cut) -- restoring them is ticked by
        default (the owner, 2026-10-07: "the repair logs thing should repair cut-off names"), and
        while it is, last names and numbering wait for the next run.  Returns (rearm, chosen kinds,
        answers, last names, number duplicate names, restore the cut names), or None when the
        player cancels."""
        window = tk.Toplevel(parent)
        window.title("Repair Saves & Logs")
        window.transient(parent)
        frame = scrollable_frame(window, padding=16)
        ttk.Label(frame, text=f"{found}\n\nChoose what to do for {info.name}. The game must stay "
                              "closed; the save folder is backed up first.",
                  wraplength=600, justify="left").pack(anchor="w", pady=(0, 10))
        rearm_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            frame, variable=rearm_var,
            text="The game checks the logs the next time you play this village, and repairs "
                 "what is confirmed wrong without asking (needs a game patched with a log patch)",
        ).pack(anchor="w")
        ticks: dict[str, tk.BooleanVar] = {}
        if old_words:
            ticks["words"] = tk.BooleanVar(value=True)
            ttk.Checkbutton(frame, variable=ticks["words"],
                            text=f"Correct {old_words} like / dislike word(s) an older patcher wrote "
                                 "with the wrong list").pack(anchor="w")
        answers: dict[str, str] = {}
        for kind in kinds:
            for key, question in kind.questions.items():
                answers[key] = question.default
            # Answered before (src/vv_answered_questions.py): not asked; the kept answer is applied.
            if kind.id != "reconcile":
                for key, (_question, kept) in getattr(kind, "remembered", {}).items():
                    answers[key] = str(kept.get("applied", kept.get("verdict")))
            # Numbers a looks or title change gave (src/vv_number_names.py): asked villager by villager, each
            # left as it is unless the player answers "Take the number off".
            unnumber = kind.id == vv_number_names.UNNUMBER_KIND and bool(kind.questions)
            preferred = kind.context.get("graves") if kind.id == "apprentice" else None
            preferred = preferred if preferred is not None and preferred.in_save else None
            # New Believers' rejoined villagers' masks (src/vv5_rejoined_masks.py): each one listed, by name.
            rejoined = kind.context.get("lines") if kind.id == "rejoined_masks" else None
            # ...and the masks of Heathens who went back (src/vv5_heathen_masks_restore.py): listed the same way.
            if kind.id == "heathen_masks":
                rejoined = kind.context.get("lines")
            # The Esteemed Elder title, retroactively (src/vv_log_additions.py plan_esteemed): its graves in the save.
            elders = kind.context.get("graves") if kind.id == "esteemed" else None
            # The parents by their sex (src/vv_parents_follow_sex.py): the save's children too, not only log lines.
            parents = kind.context.get("found") if kind.id == "parents_sex" else None
            if not kind.inserts and not getattr(kind, "removes", None) and not getattr(kind, "replaces", None) \
                    and not unnumber and not preferred and not elders and not rejoined and not parents:
                for note in kind.notes:
                    ttk.Label(frame, text=f"{kind.label}: {note}", wraplength=600,
                              justify="left", foreground="#555555").pack(anchor="w", pady=(2, 0))
                continue
            ticks[kind.id] = tk.BooleanVar(value=True)
            text = (f"Give back the mask {len(rejoined)} Heathen(s) wore as a Heathen before they went back"
                    if rejoined and kind.id == "heathen_masks"
                    else f"Give back the mask {len(rejoined)} villager(s) wore when they rejoined the tribe (once)"
                    if rejoined
                    else f"Take off {kind.label[0].lower() + kind.label[1:]}: {len(kind.questions)} found" if unnumber
                    # Records moved, never removed (src/vv_misfiled_records.py): said so, in the player's words.
                    else f"Move {kind.label[0].lower() + kind.label[1:]}: {len(kind.removes)} found"
                    if kind.id == "misfiled"
                    else f"Rewrite {kind.label[0].lower() + kind.label[1:]}: {len(kind.replaces)} line(s)"
                    + (f", {len(preferred.in_save)} grave(s) in the save" if preferred else "") + " found"
                    if kind.id == "apprentice"
                    else f"Put right {kind.label[0].lower() + kind.label[1:]}: "
                    f"{len(kind.removes) + len(kind.replaces)} found" if kind.id == "contradictions"
                    else f"Remove {kind.label[0].lower() + kind.label[1:]}: {len(kind.removes)} found"
                    if getattr(kind, "removes", None) else f"Add {kind.label.lower()}: {kind.decided} decided")
            if kind.id == "esteemed":
                text = (f"{kind.label}: {kind.decided} record line(s)"
                        + (f", {len(elders.in_save)} grave epitaph(s)" if elders else "") + " found")
            if parents:
                text = f"{kind.label}: {parents} record(s) and villager(s) found"
            if kind.asked:
                text += f", {kind.asked} question(s) for you"
            ttk.Checkbutton(frame, variable=ticks[kind.id], text=text).pack(anchor="w")
            if rejoined:
                for line in list(rejoined) + list(kind.notes):
                    ttk.Label(frame, text=f"    {line}", wraplength=600, justify="left",
                              foreground="#555555").pack(anchor="w", pady=(1, 0))
            if kind.id == "esteemed":
                # Who it gives the title to, before anything is written (the owner: a list first), and who is
                # left as they are and why.
                for shown in ["Given to: " + "; ".join(kind.context.get("preview") or [])] + list(kind.notes):
                    ttk.Label(frame, text=shown, wraplength=600, justify="left",
                              foreground="#555555").pack(anchor="w", padx=(20, 0))
        # Names the Villager Details screen cut short: restored first, ticked by default.
        cuts_var = tk.BooleanVar(value=bool(cuts))
        if cuts:
            ttk.Checkbutton(frame, variable=cuts_var,
                            text=f"Restore {len(cuts)} name(s) the Villager Details screen cut short "
                                 f"({vv_cut_names.describe(cuts)})").pack(anchor="w", pady=(4, 0))
        for note in cut_notes:
            ttk.Label(frame, text=f"Cut names: {note}", wraplength=600, justify="left",
                      foreground="#555555").pack(anchor="w", pady=(2, 0))
        names_var = tk.BooleanVar(value=False)
        names: dict = {"chosen": {}, "answers": {}}
        names_row = ttk.Frame(frame)
        names_row.pack(anchor="w", pady=(4, 0))
        names_tick = ttk.Checkbutton(names_row, variable=names_var,
                                     text="Give villagers last names, in the game and the logs")
        names_tick.pack(side="left")
        names_choose = ttk.Button(names_row, text="Choose…",
                                  command=lambda: self._last_names_dialog(window, folder, number, info, names,
                                                                          names_var))
        names_choose.pack(side="left", padx=(8, 0))
        # Number villagers who share a name automatically (src/vv_number_names.py; the owner, 2026-10-20:
        # on by default): the village's setting.  On, every Repair numbers them (the row below ticked and
        # held) and VVFP Number Names.dll numbers a newborn namesake at its birth; off, nothing is
        # numbered unless the row below is ticked (or the Family Tree Maker's button is used).
        numbers = numbers if numbers is not None else {"auto": True, "notes": [], "changed": False}
        number_auto_var = tk.BooleanVar(value=bool(numbers["auto"]))
        number_auto_tick = ttk.Checkbutton(
            frame, variable=number_auto_var,
            text="Number villagers who share a name automatically (Soda I, Soda II...), in the game and the logs")
        number_auto_tick.pack(anchor="w", pady=(4, 0))
        # Ticked when names do not follow the numbering rule (the owner, 2026-10-08: "update the
        # repair logs and save data and everything").
        # With automatic numbering on, the row is ticked by the setting (cut_first below), not by the
        # player, so unticking the setting unticks it again; a tick the player made stays (Codex, #599).
        number_var = tk.BooleanVar(value=bool(misnumbered) and not number_auto_var.get())
        number_forced = {"by_auto": False}
        number_row = ttk.Frame(frame)
        number_row.pack(anchor="w", pady=(4, 0))
        number_tick = ttk.Checkbutton(number_row, variable=number_var,
                                      text="Number duplicate names (Soda I, Soda II...), in the game and the logs:")
        number_tick.pack(side="left")
        number_order_var = tk.StringVar(value=vv_genealogy.NUMBER_ORDERS["appearance"])   # the owner's default
        number_order = ttk.Combobox(number_row, textvariable=number_order_var,
                                    values=list(vv_genealogy.NUMBER_ORDERS.values()), state="readonly", width=34)
        number_order.pack(side="left", padx=(8, 0))
        if misnumbered:
            ttk.Label(frame, wraplength=600, justify="left", foreground="#555555",
                      text=f"{len(misnumbered)} name(s) do not follow the numbering rule (a number only for the "
                           "same first and last name): " + ", ".join(
                               f"{old} -> {new}" for (old, _h, _b), new in sorted(misnumbered.items())) + "."
                      ).pack(anchor="w", padx=(20, 0))
        if numbers["notes"]:
            # What numbering cannot decide (look-alikes, a name with no room, a record without looks):
            # left as it is and shown, never guessed.
            ttk.Label(frame, wraplength=600, justify="left", foreground="#8a4b00",
                      text="Left as they are for you to decide: " + " ".join(numbers["notes"])
                      ).pack(anchor="w", padx=(20, 0))
        # While cut names are to be restored, last names and numbering would work from the cut names:
        # they wait for the next Repair Saves & Logs, after the full names are back.
        wait_note = ttk.Label(frame, foreground="#555555",
                              text="Last names and numbering: after the cut names are restored: Repair, then "
                                   "open Repair Saves & Logs again.")

        def cut_first(*_args) -> None:
            waiting = bool(cuts) and cuts_var.get()
            for widget in (names_tick, names_choose):
                widget.state(["disabled"] if waiting else ["!disabled"])
            # Automatic: numbered at every Repair while there is something to number (held ticked).
            ticked, number_forced["by_auto"] = auto_number_tick(
                number_auto_var.get(), bool(misnumbered), number_var.get(), number_forced["by_auto"])
            if ticked != number_var.get():
                number_var.set(ticked)
            held = waiting or (number_auto_var.get() and bool(misnumbered))
            number_tick.state(["disabled"] if held else ["!disabled"])
            number_order.state(["disabled"] if waiting else ["!disabled", "readonly"])
            if waiting:
                wait_note.pack(anchor="w", after=number_row)
            else:
                wait_note.pack_forget()

        cuts_var.trace_add("write", cut_first)
        number_auto_var.trace_add("write", cut_first)
        cut_first()
        # Fix grave information (src/vv_graves.py): never ticked until the player answers something.
        graves_var = tk.BooleanVar(value=False)
        grave_state: dict = {"answers": {}, "fixes": [], "edits": {}}
        if isinstance(graves, str):
            ttk.Label(frame, text=f"Graves: {graves}", wraplength=600, justify="left",
                      foreground="#555555").pack(anchor="w", pady=(4, 0))
        elif graves is not None:
            graves_row = ttk.Frame(frame)
            graves_row.pack(anchor="w", pady=(4, 0))
            ttk.Checkbutton(graves_row, variable=graves_var,
                            text=f"Fix grave information (name, age, cause, epitaph...): "
                                 f"{len(graves.differences)} difference(s) in {len(graves.graves)} grave(s)"
                            ).pack(side="left")
            ttk.Button(graves_row, text="Choose…",
                       command=lambda: self._graves_dialog(window, number, graves, grave_state, graves_var)
                       ).pack(side="left", padx=(8, 0))
        # Reset corrupted skill values (src/vv_corrupt_skills.py; the owner, v1.35.70): ticked only when
        # the save holds one -- NaN, infinite, below 0 or above 100.
        skills = skills if skills is not None else {"found": [], "note": None, "reset": False}
        skills_var = tk.BooleanVar(value=bool(skills["found"]))
        skills_tick = ttk.Checkbutton(
            frame, variable=skills_var,
            text=f"Reset corrupted skill values: {len(skills['found'])} found (NaN, infinite, below 0 or "
                 "above 100; each to 0, or to 100 when above it)")
        skills_tick.pack(anchor="w", pady=(4, 0))
        if not skills["found"]:
            skills_tick.state(["disabled"])
        for line in ([r.describe() for r in skills["found"][:8]]
                     + ([f"... and {len(skills['found']) - 8} more"] if len(skills["found"]) > 8 else [])
                     + ([skills["note"]] if skills.get("note") else [])):
            ttk.Label(frame, text=line, wraplength=600, justify="left",
                      foreground="#555555").pack(anchor="w", padx=(20, 0))
        # Old "?" names (src/vv_legacy_names.py): each record's name back to the save's real name, ticked when
        # there is any; a name two villagers share once masked is listed and left alone.
        legacy = skills.get("legacy")
        legacy_var = tk.BooleanVar(value=bool(legacy is not None and legacy.found))
        if legacy is not None and legacy.found:
            ttk.Checkbutton(frame, variable=legacy_var,
                            text=f"Rewrite {len(legacy.found)} old \"?\" name(s) to the real names "
                                 "(written by an older Fun Patcher)").pack(anchor="w", pady=(4, 0))
            ttk.Label(frame, text=vv_legacy_names.describe(legacy.found), wraplength=600, justify="left",
                      foreground="#555555").pack(anchor="w", padx=(20, 0))
        if legacy is not None and legacy.shared:
            ttk.Label(frame, text="Left alone (two villagers share the name once masked): " + "; ".join(
                f"\"{masked}\" ({' / '.join(names)})" for masked, names in legacy.shared.items()),
                wraplength=600, justify="left", foreground="#555555").pack(anchor="w", padx=(20, 0))
        if skills.get("legacy_note"):
            ttk.Label(frame, text=skills["legacy_note"], wraplength=600, justify="left",
                      foreground="#555555").pack(anchor="w", padx=(20, 0))
        # A New Home's Golden Child (src/vv_golden_child_revive.py; the owner, 2026-10-24): offered only when he
        # is dead or gone and his record is still in the save; never ticked for the player.
        golden = skills.get("golden")
        golden_var = tk.BooleanVar(value=False)
        if golden is not None and golden.state != "none":
            golden_tick = ttk.Checkbutton(frame, variable=golden_var,
                                          text="Bring the Golden Child back (health 100, still five years old)")
            golden_tick.pack(anchor="w", pady=(4, 0))
            if not golden.revivable:
                golden_tick.state(["disabled"])
            ttk.Label(frame, text=golden.describe(), wraplength=600, justify="left",
                      foreground="#555555").pack(anchor="w", padx=(20, 0))
        # New Believers' Catch up Heathen ages (src/vv5_heathen_ages.py; the owner, 2026-11-22): never ticked for the
        # player; Repair shows the whole list (old age -> new age, who goes past old age) to confirm first.
        heathen_ages = skills.get("heathen_ages")
        heathen_var = tk.BooleanVar(value=False)
        if heathen_ages is not None:
            heathen_row = ttk.Frame(frame)
            heathen_row.pack(anchor="w", pady=(4, 0))
            heathen_tick = ttk.Checkbutton(
                heathen_row, variable=heathen_var,
                text=f"{vv5_heathen_ages.LABEL}: {heathen_ages.summary()} (the time each spent frozen among the "
                     "Heathens is added to their age)")
            heathen_tick.pack(side="left")
            if not heathen_ages.changes:
                heathen_tick.state(["disabled"])
            if heathen_ages.changes or heathen_ages.unknown:
                ttk.Button(heathen_row, text="Show the list…",
                           command=lambda: self._heathen_ages_dialog(window, heathen_ages, ask=False)
                           ).pack(side="left", padx=(8, 0))
            for c in heathen_ages.changes[:6]:
                ttk.Label(frame, text=c.describe(), wraplength=600, justify="left",
                          foreground="#555555").pack(anchor="w", padx=(20, 0))
            if len(heathen_ages.changes) > 6:
                ttk.Label(frame, text=f"... and {len(heathen_ages.changes) - 6} more (Show the list…)",
                          foreground="#555555").pack(anchor="w", padx=(20, 0))
            if heathen_ages.past_old_age:
                ttk.Label(frame, wraplength=600, justify="left", foreground="#8a4b00",
                          text=f"Past old age after the catch-up, may die soon after loading: "
                               f"{len(heathen_ages.past_old_age)} ("
                               + ", ".join(c.name for c in heathen_ages.past_old_age[:8])
                               + (", ..." if len(heathen_ages.past_old_age) > 8 else "") + ")."
                          ).pack(anchor="w", padx=(20, 0))
        # Heathen Tribe Expansion and Evolution: Add Heathens to a small tribe (src/vv5_heathen_top_up.py; the
        # owner, 2026-12-04: offered, never automatic), 5 to 10 at a time, only 20 or more below the tribe size.
        top_up = skills.get("heathen_top_up")
        top_up_var = tk.BooleanVar(value=False)
        top_up_count = tk.StringVar(value=str(vv5_heathen_top_up.LEAST))
        if top_up is not None and top_up.offered:
            top_row = ttk.Frame(frame)
            top_row.pack(anchor="w", pady=(4, 0))
            ttk.Checkbutton(top_row, variable=top_up_var, text=f"{vv5_heathen_top_up.LABEL}:").pack(side="left")
            ttk.Spinbox(top_row, from_=vv5_heathen_top_up.LEAST, to=top_up.most(), width=4,
                        textvariable=top_up_count, state="readonly").pack(side="left", padx=(4, 4))
            ttk.Label(top_row, text="Heathens").pack(side="left")
            ttk.Label(frame, text=f"{top_up.summary()}. Nothing in the save changes.", wraplength=600,
                      justify="left", foreground="#555555").pack(anchor="w", padx=(20, 0))
        # Fix the Heathen puzzles (src/vv5_heathen_puzzles.py; the owner, 2026-12-05: "a repair logs toggle fixes
        # the heathen puzzles"): ticked while Heathen Tribe Expansion's setting is on (Owner's Defaults ticks it).
        heathen_puzzles = skills.get("heathen_puzzles")
        puzzles_var = tk.BooleanVar(value=False)
        if heathen_puzzles is not None and heathen_puzzles.found:
            puzzles_var.set(heathen_puzzles.offered and App._heathen_fix_puzzles(self))
            puzzles_tick = ttk.Checkbutton(
                frame, variable=puzzles_var,
                text=f"{vv5_heathen_puzzles.LABEL}: {heathen_puzzles.summary()} (the save folder is backed up "
                     "first; nothing in the save changes)")
            puzzles_tick.pack(anchor="w", pady=(4, 0))
            for f in heathen_puzzles.found:
                ttk.Label(frame, text=f.describe(), wraplength=600, justify="left",
                          foreground="#555555").pack(anchor="w", padx=(20, 0))
            if not heathen_puzzles.installed:
                puzzles_tick.state(["disabled"])
                ttk.Label(frame, wraplength=600, justify="left", foreground="#8a4b00",
                          text="Needs Heathen Tribe Expansion and Evolution or another Heathen aging patch in this "
                               "game: patch first.").pack(anchor="w", padx=(20, 0))
        if skills.get("heathen_ages_note"):
            ttk.Label(frame, text=skills["heathen_ages_note"], wraplength=600, justify="left",
                      foreground="#555555").pack(anchor="w", padx=(20, 0))
        # The Lost Children's Esteemed Elders' totems (src/vv_vv2_totems.py; the owner, 2026-10-19): each
        # row ticked only when the save has something for it; what is unsure is asked after Repair.
        totems = totems if totems is not None else {"survey": None, "note": None, "give": False, "fix": False}
        totem_survey = totems.get("survey")
        give_var = tk.BooleanVar(value=False)
        fix_var = tk.BooleanVar(value=False)
        if totem_survey is not None:
            wanting = len(totem_survey.missing) + len(totem_survey.elder_questions)
            give_var.set(bool(wanting))
            give_tick = ttk.Checkbutton(
                frame, variable=give_var,
                text=f"{vv_vv2_totems.LABEL_GIVE}: {len(totem_survey.missing)} Esteemed Elder(s) without a totem"
                     + (f", {len(totem_survey.elder_questions)} to ask about" if totem_survey.elder_questions else "")
                     + f" ({totem_survey.free} free villager record(s); each new totem takes one, of a random colour)")
            give_tick.pack(anchor="w", pady=(4, 0))
            if not wanting:
                give_tick.state(["disabled"])
            for e in totem_survey.missing[:8]:
                ttk.Label(frame, text=e.label(), wraplength=600, justify="left",
                          foreground="#555555").pack(anchor="w", padx=(20, 0))
            if wanting and totem_survey.free < wanting:
                ttk.Label(frame, text=f"The village has room for {totem_survey.free} of them: no villager is ever "
                                      "deleted or overwritten; the rest are listed, with the reason.",
                          wraplength=600, justify="left", foreground="#8a4b00").pack(anchor="w", padx=(20, 0))
            fix_var.set(bool(totem_survey.villagers))
            fix_tick = ttk.Checkbutton(
                frame, variable=fix_var,
                text=f"{vv_vv2_totems.LABEL_FIX}: {len(totem_survey.certain_villagers)} found"
                     + (f", {len(totem_survey.asked_villagers)} to ask about" if totem_survey.asked_villagers else "")
                     + " (only the totem mark is taken off)")
            fix_tick.pack(anchor="w", pady=(4, 0))
            if not totem_survey.villagers:
                fix_tick.state(["disabled"])
            for v in totem_survey.certain_villagers[:8]:
                ttk.Label(frame, text=v.describe(), wraplength=600, justify="left",
                          foreground="#555555").pack(anchor="w", padx=(20, 0))
        # Esteemed Elders' Totems Use No Villager Records (src/vv_vv2_totem_store.py; the owner, 2026-10-19).
        move_var = tk.BooleanVar(value=False)
        put_back_var = tk.BooleanVar(value=False)
        auto_var = tk.BooleanVar(value=bool(totems.get("auto")))
        if number == vv_vv2_totems.GAME and totem_survey is not None:
            move_tick = ttk.Checkbutton(
                frame, variable=move_var,
                text=f"{vv_vv2_totem_store.LABEL_MOVE}: {totems.get('in_save', 0)} totem(s) in the save, moved into "
                     f"{vv_vv2_totem_store.FILE_NAME} so they take no villager record (for a game with "
                     "\"Esteemed Elders' Totems Use No Villager Records\"; the game without it does not show them)")
            move_tick.pack(anchor="w", pady=(4, 0))
            if not totems.get("in_save"):
                move_tick.state(["disabled"])
            put_back_tick = ttk.Checkbutton(
                frame, variable=put_back_var,
                text=f"{vv_vv2_totem_store.LABEL_PUT_BACK}: {totems.get('in_file', 0)} totem(s) in "
                     f"{vv_vv2_totem_store.FILE_NAME}, written back into the save as the game keeps a totem, as many "
                     "as the free villager records allow (do this before removing the patch)")
            put_back_tick.pack(anchor="w", pady=(4, 0))
            if not totems.get("in_file"):
                put_back_tick.state(["disabled"])
            ttk.Checkbutton(
                frame, variable=auto_var,
                text=f"{vv_vv2_totem_store.LABEL_AUTO} (this village): every Esteemed Elder without a totem, living "
                     "or passed away, is given one automatically, during play (when the village loads and after "
                     "the game's elder checks); one that may already have a totem is asked about here instead").pack(anchor="w", pady=(4, 0))
            ttk.Button(frame, text=f"{vv_vv2_totem_store.LABEL_COLOUR}\u2026",
                       command=lambda: self._totem_colour(window, folder, info)).pack(anchor="w", padx=(20, 0),
                                                                                     pady=(2, 0))
            if totems.get("auto"):
                give_var.set(bool(totem_survey.missing or totem_survey.elder_questions))
        if totems.get("note"):
            ttk.Label(frame, text=totems["note"], wraplength=600, justify="left",
                      foreground="#555555").pack(anchor="w", padx=(20, 0))
        # Remove a restarted tribe's villagers from the history (src/vv_history_revision.py; the owner,
        # v1.35.73): NEVER ticked by default, and Repair asks to confirm the exact list first.
        history = history if history is not None else {"plan": None, "note": None, "confirmed": False}
        history["confirmed"] = False
        history_var = tk.BooleanVar(value=vv_history_revision.DEFAULT_TICKED)
        history_plan = history.get("plan")
        history_row = ttk.Frame(frame)
        history_row.pack(anchor="w", pady=(4, 0))
        history_tick = ttk.Checkbutton(
            history_row, variable=history_var,
            text=f"{vv_history_revision.LABEL}: "
                 + (f"{len(history_plan.gone)} proven gone, {len(history_plan.unsure)} not sure (you decide), "
                    f"{len(history_plan.kept) - len(history_plan.unsure)} kept and listed"
                    if history_plan is not None else "not checked"))
        history_tick.pack(side="left")
        if history_plan is None or not (history_plan.gone or history_plan.unsure):
            history_tick.state(["disabled"])
        if history_plan is not None and (history_plan.gone or history_plan.kept):
            ttk.Button(history_row, text="Show the list…",
                       command=lambda: self._history_list_dialog(window, history_plan, ask=False)
                       ).pack(side="left", padx=(8, 0))
        # Undelete villagers (the owner, v1.35.73: "add an option to undelete villagers"): never ticked by
        # default, offered only when the latest history revision has something to put back.
        history["undo_confirmed"] = False
        undo_plan = history.get("undo")
        undo_var = tk.BooleanVar(value=vv_history_revision.UNDO_DEFAULT_TICKED)
        undo_tick = ttk.Checkbutton(
            frame, variable=undo_var,
            text=f"{vv_history_revision.UNDO_LABEL}: "
                 + (f"{len(undo_plan.villagers)} villager(s) from the revision of {undo_plan.date}, "
                    f"{len(undo_plan.files)} log file(s)" if undo_plan is not None else "none to put back"))
        undo_tick.pack(anchor="w", pady=(4, 0))
        if undo_plan is None or not undo_plan.files:
            undo_tick.state(["disabled"])
        if history.get("note"):
            ttk.Label(frame, text=history["note"], wraplength=600, justify="left",
                      foreground="#555555").pack(anchor="w", padx=(20, 0))
        # This folder's backups and each one's vital statistics (the owner, 2026-11-09), read-only.
        backups_row = ttk.Frame(frame)
        backups_row.pack(anchor="w", pady=(4, 0))
        ttk.Button(backups_row, text="Backups…",
                   command=lambda: vv_backup_details_window.show_backup_details(window, number, folder)
                   ).pack(side="left")
        ttk.Label(backups_row, text="See every backup of this save folder: population, food, tech points, "
                                    "last saved and last played").pack(side="left", padx=(8, 0))
        # Game speed Paused in backups and in saves the player picks (the owner, 2026-10-08): a
        # restored backup must never catch up on the time since it was made.
        pause_backups_var = tk.BooleanVar(value=bool(unpaused))
        if unpaused:
            ttk.Checkbutton(frame, variable=pause_backups_var,
                            text=f"Set the game speed to Paused in {len(unpaused)} backed-up save(s) of this "
                                 "folder that are not paused (so a restored backup never catches up)"
                            ).pack(anchor="w", pady=(4, 0))
        picked_saves: list[Path] = []
        pick_row = ttk.Frame(frame)
        pick_row.pack(anchor="w", pady=(4, 0))
        pick_label = ttk.Label(pick_row, text="Set other saves to Paused: none chosen")

        def pick_saves() -> None:
            chosen = filedialog.askopenfilenames(
                parent=window, title="Saves to set to Paused game speed",
                initialdir=str(folder), filetypes=[("Virtual Villagers saves", "*.ldw")])
            picked_saves[:] = [Path(p) for p in chosen]
            pick_label.configure(text=f"Set other saves to Paused: {len(picked_saves)} chosen"
                                 if picked_saves else "Set other saves to Paused: none chosen")

        ttk.Button(pick_row, text="Choose saves…", command=pick_saves).pack(side="left")
        pick_label.pack(side="left", padx=(8, 0))
        # The save's game speed (the owner, 2026-10-08: "Paused, slow, normal, fast").
        keep = (f"Keep as it is (now {vv_save_backup.speed_words(speed[1])})" if speed is not None
                else "Keep as it is")
        speed_row = ttk.Frame(frame)
        speed_row.pack(anchor="w", pady=(4, 0))
        ttk.Label(speed_row, text="Game speed in the save:").pack(side="left")
        speed_var = tk.StringVar(value=keep)
        speed_box = ttk.Combobox(speed_row, textvariable=speed_var, state="readonly", width=26,
                                 values=[keep] + list(vv_save_backup.SPEED_CHOICES.values()))
        speed_box.pack(side="left", padx=(8, 0))
        if speed is None:
            speed_box.state(["disabled"])
        # The game speed in a backup (the owner, v1.35.92: "ALLOW THE ABILITY IN REPAIR SAVES TO SET THE
        # GAME SPEED IN BACKUPS TOO"): set at once, in that backup's copies only.
        # A backup whose speed the player sets here keeps it: its saves leave the pending "Paused in backups"
        # list, so the Repair that follows does not pause them again (Codex, PR #750).
        speed_set_backups: set[Path] = set()
        backup_speed_button = ttk.Button(speed_row, text="Set the speed in a backup…",
                                         command=lambda: self._backup_speed_dialog(
                                             window, folder, on_set=speed_set_backups.add))
        backup_speed_button.pack(side="left", padx=(12, 0))
        if not vv_save_backup.list_backups(folder):
            backup_speed_button.state(["disabled"])
        questions = [(kind, q) for kind in kinds for q in kind.questions.values()]
        questions_row = ttk.Frame(frame)
        questions_row.pack(anchor="w", pady=(8, 0))
        questions_button = ttk.Button(questions_row, text=f"Answer the {len(questions)} question(s)…",
                                      command=lambda: self._repair_questions(window, questions, answers))
        if questions:
            questions_button.pack(side="left")
        # Answered questions (the owner, v1.35.80: "once I answer a question it shouldn't be asked again
        # (goes to an answered questions section where I can change the answer)").
        answered_state = answered_state if answered_state is not None else {"changed": {}, "cleared": set()}
        kept_count = vv_answered_questions.count(folder, number, info.slot)
        held = sum(len(getattr(k, "remembered", {})) for k in kinds)

        def answered_changed() -> None:
            questions_button.configure(text=f"Answer the {len(questions)} question(s)…")
            if questions and not questions_button.winfo_ismapped():
                questions_button.pack(side="left", before=answered_button)

        answered_button = ttk.Button(
            questions_row, text=f"Answered questions ({kept_count})…",
            command=lambda: self._answered_questions_dialog(window, folder, number, info, kinds, answers, questions,
                                                            answered_state, answered_changed))
        answered_button.pack(side="left", padx=(8, 0) if questions else (0, 0))
        if not kept_count:
            answered_button.state(["disabled"])
        ttk.Label(frame, text="A question you leave at \"Don't know\" changes nothing and is asked again; any other "
                              f"answer is kept and not asked again ({held} answered before, not asked now). Answered "
                              "questions lists them: change an answer or clear it there.",
                  foreground="#555555", wraplength=600, justify="left").pack(anchor="w")
        outcome: dict = {}
        buttons = ttk.Frame(frame)
        buttons.pack(anchor="w", pady=(12, 0))

        def go() -> None:
            # Undelete villagers: the logs and the copies each comes from -- confirmed, or nothing.
            history["undo_confirmed"] = False
            if undo_var.get() and undo_plan is not None and undo_plan.files:
                if history_var.get():
                    messagebox.showerror(
                        "Repair Saves & Logs", "Undelete villagers and the history revision undo each other: "
                        "tick only one of them.", parent=window)
                    return
                if not self._undo_history_dialog(window, undo_plan):
                    undo_var.set(False)
                    return
                history["undo_confirmed"] = True
            # The history revision: the exact list, per log, and who is kept and why -- confirmed or nothing.
            history["confirmed"] = False
            if history_var.get() and history_plan is not None and (history_plan.gone or history_plan.unsure):
                ticked = self._history_list_dialog(window, history_plan, ask=True)
                if ticked is None:
                    history_var.set(False)
                    return
                # Planned again with the villagers the player ticked: the list confirmed is the list removed.
                try:
                    history["plan"] = vv_history_revision.plan(
                        history_plan.folder, history_plan.game, history_plan.slot, also_remove=frozenset(ticked))
                except (vv_log_tools.LogToolError, ValueError, OSError, struct.error) as exc:
                    messagebox.showerror("Repair Saves & Logs", f"The history revision was not confirmed. {exc}",
                                         parent=window)
                    history_var.set(False)
                    return
                history["confirmed"] = True
            restore = bool(cuts) and cuts_var.get()
            numbers["changed"] = number_auto_var.get() != bool(numbers["auto"])
            numbers["auto"] = number_auto_var.get()
            skills["reset"] = bool(skills["found"]) and skills_var.get()
            skills["revive_golden"] = golden is not None and golden.revivable and golden_var.get()
            skills["catch_up_heathens"] = bool(heathen_ages is not None and heathen_ages.changes) and heathen_var.get()
            skills["top_up_heathens"] = (int(top_up_count.get()) if top_up is not None and top_up.offered
                                         and top_up_var.get() else 0)
            skills["fix_heathen_puzzles"] = bool(heathen_puzzles is not None and heathen_puzzles.offered
                                                 and puzzles_var.get())
            skills["rewrite_legacy"] = bool(legacy is not None and legacy.found) and legacy_var.get()
            totems["give"] = totem_survey is not None and give_var.get()
            totems["fix"] = totem_survey is not None and fix_var.get()
            totems["move"] = totem_survey is not None and move_var.get()
            totems["put_back"] = totem_survey is not None and put_back_var.get()
            if totem_survey is not None and auto_var.get() != bool(totems.get("auto")):
                try:
                    vv_vv2_totem_store.set_auto_give(folder, info.slot, auto_var.get())
                    totems["auto"] = auto_var.get()
                    vv_vv2_totem_store.write_pending(folder, info.slot)
                except (vv_vv2_totem_store.StoreError, vv_vv2_totems.TotemError, vv_last_names.LastNamesError,
                        vv_log_tools.LogToolError, OSError) as exc:
                    messagebox.showerror("Repair Saves & Logs", f"The setting was not saved ({exc}).", parent=window)
            outcome["picked"] = (rearm_var.get(), {k for k, v in ticks.items() if v.get()}, dict(answers),
                                 names if names_var.get() and (names["chosen"] or names.get("rules_changed")
                                                               or names.get("arrivals_changed"))
                                 and not restore else None,
                                 next(k for k, v in vv_genealogy.NUMBER_ORDERS.items() if v == number_order_var.get())
                                 if number_var.get() and not restore else None,
                                 restore,
                                 # Each save's backup (a long one is in that backup's Long Paths folder).
                                 ([p for p in unpaused if vv_save_backup._backup_holding(Path(p)) not in speed_set_backups]
                                  if pause_backups_var.get() else []) + list(picked_saves),
                                 next((k for k, v in vv_save_backup.SPEED_CHOICES.items() if v == speed_var.get()), None),
                                 grave_state if graves_var.get() else None)
            window.destroy()

        ttk.Button(buttons, text="Repair", command=go).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="left", padx=(8, 0))
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)
        return outcome.get("picked")

    def _history_list_dialog(self, parent, plan, ask: bool) -> bool:
        """The history revision's list (src/vv_history_revision.py Plan.describe): per log, the blocks that
        go, with a count, and every villager kept with the reason.  With `ask`, the player's confirmation:
        the set of unsure villagers ticked to remove on "Remove" (Cancel is the default), None on Cancel."""
        window = tk.Toplevel(parent)
        window.title("Repair Saves & Logs: remove villagers from the history")
        window.transient(parent)
        # The buttons stay under the page; the page (the list, and the unsure villagers' ticks, however
        # many) scrolls both ways, both bars always shown (the owner, 2026-12-12).
        buttons = ttk.Frame(window, padding=(12, 0, 12, 12))
        buttons.pack(side="bottom", anchor="w")
        frame = scrollable_frame(window, padding=12, before=buttons)
        buttons.lift()                                  # Tab reaches the buttons after the page
        ttk.Label(frame, wraplength=760, justify="left",
                  text="A tribe started over with the same name: only the villagers PROVEN gone are removed. "
                       "Everyone else not in the save is kept and listed with the reason. Nothing in the save "
                       "changes; each log is copied first, and every villager removed is listed in the Repairs "
                       "log.").pack(anchor="w", pady=(0, 8))
        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        text = vv_tool_fonts.tool_text(body, wrap="word", width=110, height=30)
        scroll_both.bars(text, body)
        text.insert("1.0", plan.describe())
        text.configure(state="disabled")
        outcome: dict = {"yes": False, "ticked": set()}
        # Not sure: a tick removes that villager too; unticked, kept (the player decides, never the program).
        ticks: dict = {}
        if ask and plan.unsure:
            box = ttk.LabelFrame(frame, text="Not sure -- tick a villager to remove them too (kept if unticked)")
            box.pack(anchor="w", fill="x", pady=(8, 0))
            for v in plan.unsure:
                ticks[v.person.key] = tk.BooleanVar(value=False)
                ttk.Checkbutton(box, variable=ticks[v.person.key],
                                text=f"{v.person.described()}: {v.reason}").pack(anchor="w")

        def remove() -> None:
            outcome["yes"] = True
            outcome["ticked"] = {key for key, var in ticks.items() if var.get()}
            window.destroy()

        if ask:
            ttk.Button(buttons, text="Remove the proven gone and the ticked ones", command=remove).pack(side="left")
            cancel = ttk.Button(buttons, text="Cancel", command=window.destroy)
            cancel.pack(side="left", padx=(8, 0))
            cancel.focus_set()
        else:
            ttk.Button(buttons, text="Close", command=window.destroy).pack(side="left")
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)
        # The villagers the player ticked to remove (an empty set when none), or None when cancelled.
        return outcome["ticked"] if outcome["yes"] else None

    def _undo_history_dialog(self, parent, plan) -> bool:
        """Undelete villagers' confirmation (src/vv_history_revision.py UndoPlan.describe): the villagers put
        back, each log restored and the copy it comes from.  True only on "Restore"; Cancel is the default."""
        window = tk.Toplevel(parent)
        window.title("Repair Saves & Logs: undelete villagers")
        window.transient(parent)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, wraplength=760, justify="left",
                  text="Every line the latest history revision took out of these logs is put back from the copy "
                       "it made first. Nothing in the save changes; each log is copied as it is now first, and "
                       "the Repairs log lists the villagers put back.").pack(anchor="w", pady=(0, 8))
        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        text = vv_tool_fonts.tool_text(body, wrap="word", width=110, height=24)
        # Both bars always shown (the owner, 2026-12-12); the sideways one stays grayed while the words wrap.
        scroll_both.bars(text, body)
        scroll_both.always_resizable(window)
        text.insert("1.0", plan.describe())
        text.configure(state="disabled")
        outcome = {"yes": False}

        def restore() -> None:
            outcome["yes"] = True
            window.destroy()

        buttons = ttk.Frame(frame)
        buttons.pack(anchor="w", pady=(8, 0))
        restore_button = ttk.Button(buttons, text="Restore", command=restore)
        restore_button.pack(side="left")
        if plan.refused:
            restore_button.state(["disabled"])
        cancel = ttk.Button(buttons, text="Cancel", command=window.destroy, default="active")
        cancel.pack(side="left", padx=(8, 0))
        cancel.focus_set()
        window.bind("<Return>", lambda _e: window.destroy())
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)
        return outcome["yes"]

    def _last_names_dialog(self, parent, folder: Path, number: int, info, names: dict,
                           names_var) -> None:
        """Every villager's last name -- the living (in the save and every log) and the dead and
        gone (in the logs; the owner: "retroactively give last names to people no longer in the
        village") -- by a rule, typed in a villager's own box, or none; any last name may be
        changed, and the ones the rule does not give are marked (the owner: a check for "Wrong last
        names").  Then the questions the logs raise."""
        try:
            people, parents = vv_last_names.everyone(folder, number, info.slot)
        except (vv_last_names.LastNamesError, vv_genealogy.GenealogyError, OSError, ValueError) as exc:
            messagebox.showerror("Last names", f"The save or the logs could not be read ({exc}).", parent=parent)
            return
        checker = vv_log_tools.load_checker()
        none = "(no last name)"
        recorded_rule, recorded = vv_last_names.read_record(folder, number, info.slot)
        # The record's last names, and the names the player says are one first name -- changed by
        # the tick boxes below (the owner, 2026-10-07: "Ask per villager").
        known = vv_last_names.known_names(folder, number, info.slot, names.get("whole"))

        def split(name: str) -> tuple:
            return vv_last_names.split_name(number, name, known)

        def carried(name: str) -> str:
            return split(name)[1]
        now = {v.identity: carried(v.name) for v in people}
        pool = list(vv_last_names.last_name_list(number))
        # Every last name the village has ever used, for "Random from the existing Village Names".
        village_used = vv_last_names.village_names(folder, number, info.slot, people, parents, known)
        by_father = vv_last_names.inherited(people, parents, "father", pool, carried=carried)
        by_mother = vv_last_names.inherited(people, parents, "mother", pool, carried=carried)
        window = tk.Toplevel(parent)
        window.title("Repair Saves & Logs: last names")
        window.transient(parent)
        frame = scrollable_frame(window)
        ttk.Label(frame, padding=(12, 12, 12, 0), wraplength=700, justify="left",
                  text="Every villager gets the last name you choose: the living in the save and every log, "
                       "the dead and gone in every log. Choose where last names come from, then change any "
                       "one: pick from its list (the father's and the mother's come first), pick (custom last "
                       "name - type here...) and type your own, or choose none. A name longer than the game "
                       "allows is marked and cannot be given. A villager's descendants inherit the name you give them by "
                       "the rule above. A villager who arrives with no last name gets a random one as they arrive "
                       "(Villagers Have Last Names); one who arrived without one has none unless you give "
                       "one (or the box below gives arrivals their own). Highlighted: no last name yet. A last name the rule does not give is marked; Fix wrong last names "
                       "puts them right. Random last names gives villagers random ones from the game's list (see them here "
                       "first). Random from the existing Village Names gives each child a random last name the village has "
                       "ever used (any villager, living or dead). A villager's own rule always beats the village rule. "
                       "A villager whose last name, or whose own rule for their children's last names, "
                       "will change is shown in red bold. The game must stay closed."
                  ).pack(anchor="w")
        rule_row = ttk.Frame(frame, padding=(12, 8, 12, 0))
        rule_row.pack(anchor="w")
        ttk.Label(rule_row, text="Last names come from:").pack(side="left")
        saved_rule = names.get("rule") or recorded_rule or "father"   # the owner's: the father's name
        rule_var = tk.StringVar(value=vv_last_names.INHERIT.get(saved_rule, vv_last_names.INHERIT["father"]))
        # Named, so the rule's box is told from the Sort by box by what it is, never by its place.
        ttk.Combobox(rule_row, name="last_names_rule", textvariable=rule_var, values=list(vv_last_names.INHERIT.values()),
                     state="readonly", width=max(34, max(len(t) for t in vv_last_names.INHERIT.values()) + 2)
                     ).pack(side="left", padx=(6, 0))
        # Each living villager's own rule for their children's last name (the owner, 2026-10-09), beside
        # the village's: the record's, or what the player chose here before.
        living_keys = {vv_last_names.own_key(v) for v in people if v.alive}
        recorded_own = vv_last_names.own_rules_now(folder, number, info.slot, people)
        sex_changed = vv_last_names._sex_changed(folder, info.slot)   # a parent whose sex changed keeps their rule
        saved_own = {k: r for k, r in recorded_own.items() if k in living_keys}
        # The record's lines as written: a line re-keyed above (a change of looks) is written again on Repair.
        written_own = {k: r for k, r in vv_last_names.read_own(folder, number, info.slot).items() if k in living_keys}
        own_state: dict = dict(names["own"]) if "own" in names else dict(saved_own)
        ttk.Button(rule_row, text="Each villager's own rule…",
                   command=lambda: self._own_rules_dialog(window, people, parents, own_state, lambda: by_rule(),
                                                          current=saved_own)
                   ).pack(side="left", padx=(8, 0))
        # Sort by (the owner, v1.35.80): the rows move, every box keeps what is in it; nothing is written.
        sort_row = ttk.Frame(frame, padding=(12, 4, 12, 0))
        sort_row.pack(anchor="w")
        ttk.Label(sort_row, text="Sort by:").pack(side="left")
        sort_var = tk.StringVar(value=getattr(self, "_last_names_sort", SORT_AS_SAVED))
        ttk.Combobox(sort_row, name="last_names_sort", textvariable=sort_var, values=list(LAST_NAMES_SORTS), state="readonly",
                     width=max(len(s) for s in LAST_NAMES_SORTS) + 2).pack(side="left", padx=(6, 0))
        # Arriving villagers' own new last names (the owner, v1.35.66: "an optional toggle (default on) for
        # automatically assigning unique last names for arrived villagers"), kept with the village.
        recorded_arrivals = vv_last_names.read_arrivals(folder, number, info.slot)
        arrivals_var = tk.BooleanVar(value=names.get("arrivals", recorded_arrivals))
        ttk.Checkbutton(frame, variable=arrivals_var, padding=(12, 4, 12, 0),
                        text="Give arriving villagers their own new last name automatically (one no living "
                             "villager has, from the game's list)").pack(anchor="w")
        wrong_var = tk.StringVar()
        ttk.Label(frame, textvariable=wrong_var, padding=(12, 4, 12, 0), foreground="#a33", wraplength=700,
                  justify="left").pack(anchor="w")
        canvas = tk.Canvas(frame, width=720, height=420, highlightthickness=0)
        inner = ttk.Frame(canvas, padding=12)
        bar = _canvas_bars(canvas, inner)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        rows: list[tuple] = []
        custom = vv_last_names.CUSTOM
        room = vv_last_names.ROOM[number]
        # The villagers whose last name the player set (typed or picked, here or recorded before):
        # theirs, and their descendants inherit it by the rule.
        mine: set = set(names.get("mine", ()))
        mine |= {v.identity for v in people if (split(v.name)[0], v.head, v.body) in recorded}
        filling = [False]                       # the window itself is filling the rows in
        # The villagers with no last name the prompt is about (the owner, v1.35.66): highlighted.
        highlight = set(names.get("highlight", ()))
        normal_font = tkfont.nametofont("TkDefaultFont")
        bold_font = normal_font.copy()
        bold_font.configure(weight="bold")
        labels: dict = {}                       # identity -> (the row's label, whether the prompt asked about it)
        row_widgets: list[list] = []            # each villager's row of widgets, moved together by Sort by
        for row, (v, who) in enumerate(zip(people, last_name_rows(people, parents))):
            asked = v.identity in highlight
            label = (tk.Label(inner, text=who, background=LAST_NAME_ASKED_BACKGROUND, foreground="#000000")
                     if asked else ttk.Label(inner, text=who))
            label.grid(row=row, column=0, sticky="w")
            labels[v.identity] = (label, asked)
            start_value = names["chosen"].get(v.identity, now[v.identity])
            value = tk.StringVar(value=start_value or none)
            first = list(dict.fromkeys(n for n in (by_father.get(v.identity), by_mother.get(v.identity)) if n))
            box = ttk.Combobox(inner, textvariable=value, width=30,
                               values=[none, custom] + first + [n for n in pool if n not in first])
            box.grid(row=row, column=1, sticky="w", padx=(8, 0), pady=1)
            box.bind("<<ComboboxSelected>>", lambda _e, box=box, value=value: type_here(box, value))
            mark = tk.StringVar()
            ttk.Label(inner, textvariable=mark, foreground="#a33").grid(row=row, column=2, sticky="w", padx=(8, 0))
            value.trace_add("write", lambda *_a, v=v: None if filling[0] else set_by_player(v))
            rows.append((v, value, mark))
            # A second word that is no known last name ("Chapa Chapstick" typed in v1.35.62, "Big
            # Bob" set with Cheat Engine): the player says whether it is one.
            guessed = vv_last_names.guessed_last_name(number, v.name, known)
            if guessed:
                plain = {n for n in known if not n.startswith(vv_last_names.WHOLE)}
                own, _last, _suffix = vv_last_names.split_name(number, v.name, plain)
                is_last = tk.BooleanVar(value=vv_last_names.WHOLE + f"{own} {guessed}" not in known)
                ttk.Checkbutton(inner, text=f"'{guessed}' is a last name", variable=is_last,
                                command=lambda v=v, base=f"{own} {guessed}", var=is_last: one_name(v, base, var)
                                ).grid(row=row, column=3, sticky="w", padx=(8, 0))
            row_widgets.append(inner.grid_slaves(row=row))
        shown_order = list(range(len(people)))

        def resort(*_args) -> None:
            """Move the rows to the chosen order; their boxes, marks and ticks go with them."""
            self._last_names_sort = sort_var.get()
            shown_order[:] = last_names_order(people, sort_var.get(), shown_order)
            for place, k in enumerate(shown_order):
                for widget in row_widgets[k]:
                    widget.grid_configure(row=place)
        sort_var.trace_add("write", resort)
        resort()
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        horizontal_bar(canvas)
        buttons = ttk.Frame(frame, padding=12)
        buttons.pack(side="bottom", anchor="w")

        def fit_width() -> None:
            """The list as wide as its widest row (the owner's screenshot: marks cut off at the right),
            within the screen."""
            try:
                inner.update_idletasks()
                canvas.configure(width=min(inner.winfo_reqwidth(), window.winfo_screenwidth() - 80))
            except tk.TclError:
                pass

        def one_name(v, base: str, var) -> None:
            """Ticked: the second word is a last name; unticked: the words are one first name."""
            key = vv_last_names.WHOLE + base
            if var.get():
                known.discard(key)
            else:
                known.add(key)
            now[v.identity] = carried(v.name)
            by_rule()

        def type_here(box, value) -> None:
            """(custom last name - type here...): an empty box, ready for the player's own."""
            if value.get() == custom:
                value.set("")
                box.focus_set()
                box.icursor(0)

        def last_in(value) -> str:
            have = value.get().strip()
            return "" if have in (none, custom) else have

        def too_long(v, last: str) -> bool:
            """The whole new name -- own name, last name, any numeral -- past the game's room."""
            return bool(last) and len(vv_last_names.with_last(number, v.name, last, known)) > room

        def rule_key() -> str:
            return next(k for k, words in vv_last_names.INHERIT.items() if words == rule_var.get())

        def fixed() -> dict:
            values = {v.identity: last_in(value) for v, value, _m in rows}
            return {key: values[key] for key in mine if key in values}

        def expected() -> dict:
            # The rest of a family follows the name the player gives one of them: their brothers
            # and sisters, and their descendants by the rule.  The same reading as Check Saves & Logs'
            # wrong last names, with the dead parents' own rules too (the owner's Akika Akikai, v1.35.73).
            return vv_last_names.expected_last_names(
                people, parents, rule_key(), pool, vv_last_names.with_siblings(fixed(), parents), carried,
                vv_last_names.check_rules(recorded_own, own_state, living_keys), village_used,
                lambda v, last: not too_long(v, last), sex_changed)

        def given() -> dict:
            return {key: should for key, (should, _used, _either) in expected().items()}

        def marks() -> None:
            """A last name the rule does not give -- in the box now -- is marked."""
            should = expected()
            wrong = 0
            # Unrelated villagers sharing a last name (the owner: Thabo Bahati, a new arrival, beside
            # the established Bahati family) -- as the boxes stand now.
            # Not under "Random from list": its picks share names by chance, by design (review, 2026-10-07).
            shared = {} if rule_key() in ("list", "village") else vv_last_names.unrelated_namesakes(
                people, parents, {v.identity: last_in(value) for v, value, _m in rows})
            for v, value, mark in rows:
                have = last_in(value)
                right, used, either = should.get(v.identity, ("", None, ()))
                bad = (v.identity not in mine and vv_last_names.wrong_last_name(have, right, either)
                       and rule_key() not in vv_last_names.RANDOM_RULES)
                if too_long(v, have):
                    mark.set(f"too long: {room} characters at most")
                elif bad:
                    mark.set(vv_last_names.wrong_last_name_mark(right, used, rule_key(), either))
                elif v.identity in shared:
                    mark.set(f"not related to the other {shared[v.identity][0]}s")
                else:
                    mark.set("")
                wrong += bad
            alerts = [f"{wrong} last name(s) are not what the rule gives."] if wrong else []
            if shared:
                firsts = [f"{name}{f', {age}' if age else ''} ({last}: the family of {', '.join(family[:3])}"
                          f"{'...' if len(family) > 3 else ''})"
                          for name, age, (last, family) in sorted((v.name, last_name_age(v), shared[v.identity])
                                                                  for v in people if v.identity in shared)][:4]
                alerts.append(f"{len(shared)} villager(s) share a last name with a family they are not related "
                              f"to: {'; '.join(firsts)}{' and more' if len(shared) > 4 else ''}.")
            wrong_var.set("\n".join(alerts))
            restyle()
            window.after_idle(fit_width)        # as wide as the longest mark, so nothing is cut off

        def restyle() -> None:
            """Red bold for each villager whose last name the boxes would change (the owner, 2026-10-10), or
            whose own rule for their children's last names the pending choice would change (v1.35.70)."""
            changing = last_names_changing(now, {v.identity: last_in(value) for v, value, _m in rows})
            rules = own_rules_changing(saved_own, {k: r for k, r in own_state.items() if k in living_keys})
            changing |= {v.identity for v in people if v.alive and vv_last_names.own_key(v) in rules}
            for key, (label, asked) in labels.items():
                style = last_name_row_style(key in changing, asked)
                font = bold_font if style["bold"] else normal_font
                if asked:
                    label.configure(font=font, foreground=style["foreground"], background=style["background"])
                else:
                    label.configure(font=font, foreground=style["foreground"] or "")

        # Rows Random last names left as they are: the rule does not re-derive them (until Fix wrong last names).
        held: set = set()
        random_state = {"who": "missing", "families": False, "seed": vv_last_names.random_seed()}

        def fill(choice) -> None:
            filling[0] = True
            try:
                for v, value, _m in rows:
                    if v.identity not in mine and v.identity not in held:
                        value.set(choice(v) or none)
            finally:
                filling[0] = False
            marks()

        def by_rule(*_args) -> None:
            """Every row the player has not set, from the rule and the names the player has."""
            should = given()
            fill(lambda v: should.get(v.identity, ""))

        def set_by_player(v) -> None:
            mine.add(v.identity)
            by_rule()
            marks()

        def none_for_all() -> None:
            mine.clear()
            held.clear()
            fill(lambda v: "")
            mine.update(v.identity for v, _value, _m in rows)

        def fix_wrong() -> None:
            held.clear()
            by_rule()

        def random_dialog() -> None:
            """Random last names (the owner, 2026-10-10): from the game's own list, for villagers with none
            or for everyone, each villager's own or one a family shares.  The boxes show the names at once
            (red bold: they will change), Reroll draws others, any box can still be edited; nothing is
            written until OK here and the repair runs."""
            try:
                skip = vv_last_names.heathen_identities(folder, number, info.slot)
                earlier = vv_last_names.random_conflicts(folder, number, info.slot, people, known)
            except (vv_last_names.LastNamesError, vv_genealogy.GenealogyError, OSError, ValueError) as exc:
                messagebox.showerror("Last names", f"The logs could not be read ({exc}).", parent=window)
                return
            snapshot = {v.identity: value.get() for v, value, _m in rows}
            snapshot_mine, snapshot_held = set(mine), set(held)
            shown_before = {key: ("" if text.strip() in (none, custom) else text.strip())
                            for key, text in snapshot.items()}
            state = random_state
            sub = tk.Toplevel(window)
            sub.title("Random last names")
            sub.transient(window)
            sub_frame = scrollable_frame(sub)
            who_var = tk.StringVar(value=state["who"])
            families_var = tk.StringVar(value="family" if state["families"] else "each")
            seed_var = tk.StringVar(value=str(state["seed"]))
            summary = tk.StringVar()
            ttk.Label(sub_frame, padding=(12, 12, 12, 0), wraplength=520, justify="left",
                      text="Random last names, drawn from this game's own list. The names show in the list "
                           "behind this window in red bold; change any of them, or press Reroll for others. "
                           "Nothing is written until you press OK in the last-names window.").pack(anchor="w")
            who_box = ttk.LabelFrame(sub_frame, text="Who", padding=8)
            who_box.pack(fill="x", padx=12, pady=(8, 0))
            ttk.Radiobutton(who_box, text="Only villagers who have no last name", variable=who_var,
                            value="missing").pack(anchor="w")
            ttk.Radiobutton(who_box, text="Everyone (replaces the last names they have now)", variable=who_var,
                            value="everyone").pack(anchor="w")
            family_box = ttk.LabelFrame(sub_frame, text="Families", padding=8)
            family_box.pack(fill="x", padx=12, pady=(8, 0))
            ttk.Radiobutton(family_box, text="Fully random per villager", variable=families_var,
                            value="each").pack(anchor="w")
            ttk.Radiobutton(family_box, text="Each family shares one random name (children follow their "
                            "parents by the village's rule)", variable=families_var, value="family").pack(anchor="w")
            seed_row = ttk.Frame(sub_frame, padding=(12, 8, 12, 0))
            seed_row.pack(anchor="w")
            ttk.Label(seed_row, text="Seed:").pack(side="left")
            ttk.Entry(seed_row, textvariable=seed_var, width=10).pack(side="left", padx=(6, 0))
            ttk.Label(sub_frame, textvariable=summary, padding=(12, 8, 12, 0), wraplength=520, justify="left").pack(anchor="w")

            def restore() -> None:
                filling[0] = True
                try:
                    for v, value, _m in rows:
                        value.set(snapshot[v.identity])
                finally:
                    filling[0] = False
                mine.clear()
                mine.update(snapshot_mine)
                held.clear()
                held.update(snapshot_held)

            def assigned_now() -> tuple | None:
                try:
                    seed = int(seed_var.get().strip())
                except ValueError:
                    return None
                effective = rule_key() if rule_key() in ("father", "mother", "random") else "father"
                return vv_last_names.random_last_names(
                    number, people, parents, seed, who_var.get(), families_var.get() == "family", effective,
                    shown_before, known, skip, pool, room)

            def preview(*_args) -> None:
                restore()
                found = assigned_now()
                if found is None:
                    summary.set("The seed is a whole number.")
                    marks()
                    return
                chosen_now, unfit = found
                filling[0] = True
                try:
                    for v, value, _m in rows:
                        if v.identity in chosen_now:
                            value.set(chosen_now[v.identity])
                finally:
                    filling[0] = False
                mine.update(chosen_now)
                held.update(v.identity for v, _value, _m in rows if v.identity not in mine)
                text = f"{len(chosen_now)} villager(s) get a new last name."
                if unfit:
                    text += f" {len(unfit)} could not be given one that fits the game's name field."
                summary.set(text)
                marks()

            def reroll() -> None:
                seed_var.set(str(vv_last_names.random_seed()))

            def apply_it() -> None:
                if assigned_now() is None:
                    return
                changed_now = [v for v, value, _m in rows if last_in(value) != shown_before[v.identity]]
                replaced = [v for v in changed_now if shown_before[v.identity]]
                if who_var.get() == "everyone" and replaced and not messagebox.askokcancel(
                        "Random last names",
                        f"This changes the last name of {len(replaced)} villager(s) who have one now, so the "
                        "whole village's names change: in the save and in every log. A backup of the save folder "
                        "is made first, and nothing is written until you press OK in the last-names window.\n\n"
                        "Replace their last names?", icon="warning", parent=sub):
                    return
                asked = [v for v in changed_now if v.identity in earlier and not shown_before[v.identity]]
                if asked:
                    lines = "\n".join(f"{last_name_who(v)}: an earlier record calls them "
                                      f"{' or '.join(earlier[v.identity])}"
                                      for v in asked[:12])
                    answer = messagebox.askyesnocancel(
                        "Random last names",
                        f"Earlier records give these villagers a last name:\n\n{lines}"
                        f"{chr(10) + 'and more' if len(asked) > 12 else ''}\n\n"
                        "Yes: give them the random names anyway.\nNo: leave them as they are (no change).\n"
                        "Cancel: go back.", icon="warning", parent=sub)
                    if answer is None:
                        return
                    if not answer:
                        filling[0] = True
                        try:
                            for v, value, _m in rows:
                                if v in asked:
                                    value.set(snapshot[v.identity])
                        finally:
                            filling[0] = False
                        mine.difference_update(v.identity for v in asked if v.identity not in snapshot_mine)
                        held.update(v.identity for v in asked)
                        marks()
                state.update(who=who_var.get(), families=families_var.get() == "family")
                try:
                    state["seed"] = int(seed_var.get().strip())
                except ValueError:
                    pass
                sub.destroy()

            def cancel() -> None:
                restore()
                marks()
                sub.destroy()

            for variable in (who_var, families_var, seed_var):
                variable.trace_add("write", preview)
            buttons_row = ttk.Frame(sub_frame, padding=12)
            buttons_row.pack(anchor="w")
            ttk.Button(buttons_row, text="Reroll", command=reroll).pack(side="left")
            ttk.Button(buttons_row, text="Use these", command=apply_it).pack(side="left", padx=(16, 0))
            ttk.Button(buttons_row, text="Cancel", command=cancel).pack(side="left", padx=8)
            sub.protocol("WM_DELETE_WINDOW", cancel)
            preview()
            sub.grab_set()
            window.wait_window(sub)
            _regrab(window)

        rule_var.trace_add("write", by_rule)
        if not names["chosen"] and not any(now.values()):
            by_rule()
        else:
            marks()

        def ok() -> None:
            chosen = {}
            for v, value, _m in rows:
                last = last_in(value)
                if last == now[v.identity]:
                    continue
                if last:
                    problem = vv_last_names.name_problem(number, split(v.name)[0], last)
                    if not problem and too_long(v, last):
                        problem = (f"{vv_last_names.with_last(number, v.name, last, known)} is longer than "
                                   f"the game's {room} characters.")
                    if problem:
                        messagebox.showerror("Last names", f"{last_name_who(v)}: {problem}", parent=window)
                        return
                chosen[v.identity] = last
            try:
                whole = {n[len(vv_last_names.WHOLE):] for n in known if n.startswith(vv_last_names.WHOLE)}
                work = vv_last_names.plan(folder, number, info.slot, chosen, whole=whole)
            except (vv_last_names.LastNamesError, vv_genealogy.GenealogyError, OSError, ValueError) as exc:
                messagebox.showerror("Last names", str(exc), parent=window)
                return
            answers = dict(names["answers"])
            if work.questions:
                asked = [(_LastNamesKind, _AskedQuestion(q, answers)) for q in work.questions]
                self._repair_questions(window, asked, answers)
            names["chosen"] = chosen
            names["answers"] = answers
            names["rule"] = rule_key()
            names["whole"] = whole
            names["mine"] = set(mine)
            names["mine_names"] = {key: last for key, last in fixed().items()}
            names["own"] = {key: r for key, r in own_state.items() if r and key in living_keys}
            # The village's rule and the villagers' own are kept even when no name changes.
            # A village with no record yet keeps the rule shown ("From the father" unless the player
            # picks another): the births follow only a kept rule, so a rule shown but not kept gave a
            # new child her mother's family name under "From the father" (the owner, 2026-10-14:
            # Tatoa Tawonga, daughter of Hokou Helaku).
            names["rules_changed"] = names["own"] != written_own or rule_key() != recorded_rule
            names["arrivals"] = arrivals_var.get()
            names["arrivals_changed"] = arrivals_var.get() != recorded_arrivals
            names_var.set(bool(chosen) or names["rules_changed"] or names["arrivals_changed"])
            window.destroy()

        ttk.Button(buttons, text="Fix wrong last names", command=fix_wrong).pack(side="left")
        ttk.Button(buttons, text="None for all", command=none_for_all).pack(side="left", padx=(8, 0))
        ttk.Button(buttons, text="Random last names…", command=random_dialog).pack(side="left", padx=(8, 0))
        ttk.Button(buttons, text="OK", command=ok).pack(side="left", padx=(16, 0))
        ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="left", padx=8)
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)

    def _own_rules_dialog(self, parent, people: list, parents: dict, own: dict, changed,
                          current: dict | None = None) -> None:
        """Each living villager's own rule for their children's last name (the owner, 2026-10-09: "so
        certain villagers can pass their last name with different rules from the rest of the
        village"): "Use the village rule" or one of their own, kept in `own` on OK.  The rows read as
        the last-names window's (last_name_rows), in its order.  Villagers a birth could not tell apart
        (the same name, looks and sex) cannot have one.  A villager whose rule the boxes would change
        from the one they have now (`current`, the record's; default: `own` as it comes in) reads in
        red bold, live, and normal again when set back (the owner, v1.35.70)."""
        alike = vv_last_names.indistinguishable(people)
        words = vv_last_names.OWN_RULES
        by_words = {text: rule for rule, text in words.items()}
        current = dict(own) if current is None else dict(current)
        shown = [v for v in people if v.alive]
        window = tk.Toplevel(parent)
        window.title("Repair Saves & Logs: each villager's own rule")
        window.transient(parent)
        scroll_both.always_resizable(window)
        ttk.Label(window, padding=(12, 12, 12, 0), wraplength=620, justify="left",
                  text="Where each living villager's children get their last name, if not by the village "
                       "rule. Random last name from the list gives each child, twins and triplets too, a last "
                       "name of its own drawn at random from the game's own list. Random from the existing Village "
                       "Names draws it from the last names the village has ever used (any villager, living or dead). "
                       "A villager's own rule always beats the village rule: when only one parent has a rule of their "
                       "own, it is used; when both do and they agree, theirs; when they disagree, a coin toss for each "
                       "child picks the father's or the mother's; only when neither has one, the village rule. Villagers "
                       "who share a name, looks and sex cannot have one (number the duplicate names first). "
                       "A villager whose rule will change is shown in red bold. "
                       "The game must stay closed.").pack(side="top", anchor="w")
        sort_row = ttk.Frame(window, padding=(12, 8, 12, 0))
        sort_row.pack(side="top", anchor="w")
        ttk.Label(sort_row, text="Sort by:").pack(side="left")
        sort_var = tk.StringVar(value=getattr(self, "_last_names_sort", SORT_AS_SAVED))
        ttk.Combobox(sort_row, name="last_names_sort", textvariable=sort_var, values=list(LAST_NAMES_SORTS), state="readonly",
                     width=max(len(s) for s in LAST_NAMES_SORTS) + 2).pack(side="left", padx=(6, 0))
        buttons = ttk.Frame(window, padding=12)
        buttons.pack(side="bottom", anchor="w")
        body = ttk.Frame(window)
        body.pack(side="top", fill="both", expand=True)
        canvas = tk.Canvas(body, width=760, height=max(200, min(460, window.winfo_screenheight() - 300)),
                           highlightthickness=0)
        inner = ttk.Frame(canvas, padding=12)
        bar = _canvas_bars(canvas, inner)       # both bars always shown (the owner, 2026-12-12)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        horizontal_bar(canvas)
        values: dict = {}
        labels: list = []                       # (the row's label, the villager's own_key)
        row_widgets: list[list] = []            # each villager's row of widgets, moved together by Sort by
        normal_font = tkfont.nametofont("TkDefaultFont")
        bold_font = normal_font.copy()
        bold_font.configure(weight="bold")

        def pending() -> dict:
            return {key: by_words[var.get()] for key, var in values.items() if by_words[var.get()]}

        def restyle(*_args) -> None:
            changing = own_rules_changing(current, pending())
            for label, key in labels:
                style = last_name_row_style(key in changing, False)
                label.configure(font=bold_font if style["bold"] else normal_font,
                                foreground=style["foreground"] or "")

        for row, (v, who) in enumerate(zip(shown, last_name_rows(shown, parents))):
            key = vv_last_names.own_key(v)
            label = ttk.Label(inner, text=who)
            label.grid(row=row, column=0, sticky="w")
            labels.append((label, key))
            if key in alike:
                ttk.Label(inner, foreground="#a33",
                          text="the same name, looks and sex as another villager: the village rule").grid(
                    row=row, column=1, sticky="w", padx=(8, 0))
            else:
                values[key] = tk.StringVar(value=words.get(own.get(key, ""), words[""]))
                ttk.Combobox(inner, textvariable=values[key], values=list(words.values()), state="readonly",
                             width=max(len(text) for text in words.values()) + 2).grid(row=row, column=1, sticky="w", padx=(8, 0), pady=1)
                values[key].trace_add("write", restyle)
            row_widgets.append(inner.grid_slaves(row=row))
        shown_order = list(range(len(shown)))

        def resort(*_args) -> None:
            """Sort by (the owner, v1.35.80): the rows move with the rule chosen in each."""
            self._last_names_sort = sort_var.get()
            shown_order[:] = last_names_order(shown, sort_var.get(), shown_order)
            for place, k in enumerate(shown_order):
                for widget in row_widgets[k]:
                    widget.grid_configure(row=place)
        sort_var.trace_add("write", resort)
        resort()
        restyle()

        def fit_width() -> None:
            try:
                inner.update_idletasks()
                canvas.configure(width=min(inner.winfo_reqwidth(), window.winfo_screenwidth() - 80))
            except tk.TclError:
                pass

        def ok() -> None:
            chosen = pending()
            own.clear()
            own.update(chosen)
            window.destroy()
            changed()

        ttk.Button(buttons, text="OK", command=ok).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="left", padx=8)
        window.after_idle(fit_width)
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)
    def _backup_speed_dialog(self, parent, folder: Path, on_set=None) -> None:
        """One backup of this save folder and a game speed; Set changes that backup's slot saves only
        (vv_save_backup.set_backup_speed), never the saves the game plays."""
        backups = vv_save_backup.list_backups(folder)
        if not backups:
            return
        window = tk.Toplevel(parent)
        window.title("Repair Saves & Logs: game speed in a backup")
        window.transient(parent)
        inner = scrollable_frame(window, padding=12)
        ttk.Label(inner, wraplength=560, justify="left",
                  text="Sets the game speed of every save in the backup you choose, exactly as the game's own "
                       "speed control and pause key set it. Only the backup's copies change; your own saves "
                       "do not. A backup that is not Paused catches up on the time since it was made when "
                       "you restore it and play.").pack(anchor="w")

        def label(info) -> str:
            villages = ", ".join(info.villages.values())
            return f"{info.label}" + (f" ({villages})" if villages else "")

        labels = [f"{i}. {label(info)}" for i, info in enumerate(backups, 1)]   # unique, newest first
        backup_var = tk.StringVar(value=labels[0])
        ttk.Label(inner, text="Backup:").pack(anchor="w", pady=(8, 0))
        ttk.Combobox(inner, textvariable=backup_var, values=labels, state="readonly", width=70).pack(anchor="w")
        speed_var = tk.StringVar(value=vv_save_backup.SPEED_CHOICES["paused"])
        ttk.Label(inner, text="Game speed:").pack(anchor="w", pady=(8, 0))
        ttk.Combobox(inner, textvariable=speed_var, values=list(vv_save_backup.SPEED_CHOICES.values()),
                     state="readonly", width=20).pack(anchor="w")

        def apply() -> None:
            info = backups[labels.index(backup_var.get())]
            choice = next(k for k, v in vv_save_backup.SPEED_CHOICES.items() if v == speed_var.get())
            try:
                done = self._run_with_wait("Setting the game speed in the backup…",
                                           lambda: vv_save_backup.set_backup_speed(folder, info.path, choice))
            except (vv_save_backup.BackupError, OSError) as exc:
                messagebox.showerror("Repair Saves & Logs", f"The game speed was not changed. {exc}",
                                     parent=window)
                return
            lines = [f"Backup {info.label}:"]
            lines += [f"{name}: {vv_save_backup.speed_words(new)} (was {vv_save_backup.speed_words(old)})"
                      for name, old, new in done.changed]
            lines += [f"{name}: already {speed_var.get()}" for name in done.already]
            lines += [f"{name}: left as it is ({why})" for name, why in done.skipped]
            if len(lines) == 1:
                lines.append("It holds no slot saves.")
            lines.append("Your own saves were not changed.")
            if on_set is not None and (done.changed or done.already):
                on_set(Path(info.path))
            messagebox.showinfo("Repair Saves & Logs", "\n".join(lines), parent=window)

        buttons = ttk.Frame(inner)
        buttons.pack(anchor="w", pady=(12, 0))
        ttk.Button(buttons, text="Set the speed", command=apply).pack(side="left")
        ttk.Button(buttons, text="Close", command=window.destroy).pack(side="left", padx=(8, 0))
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)

    def _repair_questions(self, parent, questions: list, answers: dict) -> None:
        """One answer per question, from its own options; kept in `answers`."""
        window = tk.Toplevel(parent)
        window.title("Repair Saves & Logs: your answers")
        window.transient(parent)
        scroll_both.always_resizable(window)
        canvas = tk.Canvas(window, width=680, height=480, highlightthickness=0)
        inner = ttk.Frame(canvas, padding=12)
        bar = _canvas_bars(canvas, inner)       # both bars always shown (the owner, 2026-12-12)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        horizontal_bar(canvas)
        chosen: dict[str, tk.StringVar] = {}
        for row, (kind, question) in enumerate(questions):
            ttk.Label(inner, text=f"{kind.label}: {question.text}", wraplength=640,
                      justify="left").grid(row=2 * row, column=0, sticky="w", pady=(8, 0))
            chosen[question.key] = tk.StringVar(value=answers.get(question.key, question.default))
            ttk.Combobox(inner, textvariable=chosen[question.key], values=question.options,
                         state="readonly", width=60).grid(row=2 * row + 1, column=0, sticky="w")

        def keep() -> None:
            for key, var in chosen.items():
                answers[key] = var.get()
            window.destroy()

        ttk.Button(inner, text="Keep these answers", command=keep).grid(
            row=2 * len(questions), column=0, sticky="w", pady=(12, 0))
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)

    # ANSWERED QUESTIONS (the owner, v1.35.80: "once I answer a question it shouldn't be asked again (goes to
    # an answered questions section where I can change the answer)"; src/vv_answered_questions.py).
    ANSWERED_PAGE = 40          # rows per page: the window stays far below Windows' 32,767 px limit
    ASKED_AGAIN = "Don't know (asked again)"

    def _answered_questions_dialog(self, parent, folder: Path, number: int, info, kinds: list, answers: dict,
                                   questions: list, state: dict, on_change=None) -> None:
        """Every answer kept for this save's village, with its date and whether a question asked now is
        that one.  Change an answer, or clear it (asked again).  Nothing is written here: Repair keeps the
        changes, after the backup, and lists them in the Repairs Made log.  A question answered before and
        still found is asked again in this Repair -- back among "Answer the questions", with the new answer
        chosen (cleared: "Don't know") -- so a changed answer is applied as a first answer is."""
        try:
            rows = self._run_with_wait("Reading your answered questions…\n\nNothing is changed.",
                                       lambda: vv_answered_questions.listing(folder, number, info.slot, kinds))
        except (OSError, ValueError, vv_log_tools.LogToolError) as exc:
            messagebox.showerror("Answered questions", f"Your answers could not be read ({exc}).", parent=parent)
            return
        window = tk.Toplevel(parent)
        window.title("Repair Saves & Logs: answered questions")
        window.transient(parent)
        frame = scrollable_frame(window, padding=12)
        ttk.Label(frame, wraplength=700, justify="left", text=(
            f"{info.name} (Save {info.slot}): every question you answered, with your answer. An answer is never "
            "asked again; only \"Don't know\" is. Change an answer, or tick Clear to be asked again. Nothing "
            "changes until you press Repair: the save folder is backed up first, a question still found is asked "
            "again with your new answer chosen (and applied as a first answer is), and the Repairs Made log lists "
            "every change.")).pack(anchor="w")
        if not rows:
            ttk.Label(frame, text="No answer is kept for this village yet.", foreground="#555555").pack(
                anchor="w", pady=(8, 0))
        nav = ttk.Frame(frame)
        nav.pack(anchor="w", pady=(8, 0))
        body = ttk.Frame(frame)
        body.pack(anchor="w", fill="x")
        asked_again = state.setdefault("asked_again", set())
        choices = {r.ident: tk.StringVar(value=state["changed"].get(r.ident, r.answer)) for r in rows}
        clears = {r.ident: tk.BooleanVar(value=r.ident in state["cleared"]) for r in rows}
        page = {"n": 0}
        pages = max(1, (len(rows) + self.ANSWERED_PAGE - 1) // self.ANSWERED_PAGE)
        page_label = ttk.Label(nav)
        previous = ttk.Button(nav, text="Previous", command=lambda: turn(-1))
        following = ttk.Button(nav, text="Next", command=lambda: turn(1))
        if pages > 1:
            previous.pack(side="left")
            following.pack(side="left", padx=(6, 0))
            page_label.pack(side="left", padx=(8, 0))

        def show() -> None:
            for widget in body.winfo_children():
                widget.destroy()
            start = page["n"] * self.ANSWERED_PAGE
            for row in rows[start:start + self.ANSWERED_PAGE]:
                ttk.Label(body, text=f"{row.group}: {row.text}", wraplength=700, justify="left").pack(
                    anchor="w", pady=(10, 0))
                status = ("Asked again in this Repair (Answer the questions)." if row.ident in asked_again
                          else row.status)
                ttk.Label(body, text=f"Your answer: {row.answer} (answered {row.date or 'before v1.35.80'}). {status}",
                          wraplength=700, justify="left", foreground="#555555").pack(anchor="w")
                line = ttk.Frame(body)
                line.pack(anchor="w")
                if row.options:
                    ttk.Label(line, text="Change it to:").pack(side="left")
                    ttk.Combobox(line, textvariable=choices[row.ident], values=row.options, state="readonly",
                                 width=56).pack(side="left", padx=(6, 0))
                ttk.Checkbutton(line, variable=clears[row.ident], text="Clear (ask again)").pack(
                    side="left", padx=(8, 0))
            page_label.configure(text=f"Page {page['n'] + 1} of {pages} ({len(rows)} answer(s))")
            previous.state(["disabled"] if page["n"] == 0 else ["!disabled"])
            following.state(["disabled"] if page["n"] >= pages - 1 else ["!disabled"])

        def turn(step: int) -> None:
            page["n"] = min(max(0, page["n"] + step), pages - 1)
            show()

        def keep() -> None:
            for row in rows:
                cleared, new = clears[row.ident].get(), choices[row.ident].get()
                state["changed"].pop(row.ident, None)
                state["cleared"].discard(row.ident)
                if row.live is not None and (cleared or new != row.answer):
                    kind, key, question = row.live
                    # Asked again in this Repair, the new answer chosen: kept and applied as a first answer.
                    kind.questions[key] = question
                    kind.remembered.pop(key, None)
                    answers[key] = self.ASKED_AGAIN if cleared else new
                    if not any(q is question for _k, q in questions):
                        questions.append((kind, question))
                    asked_again.add(row.ident)
                    if cleared:
                        state["cleared"].add(row.ident)
                elif cleared:
                    state["cleared"].add(row.ident)
                elif row.options and new != row.answer:
                    state["changed"][row.ident] = new
            if on_change is not None:
                on_change()
            window.destroy()

        show()
        buttons = ttk.Frame(frame)
        buttons.pack(anchor="w", pady=(12, 0))
        ttk.Button(buttons, text="Keep these changes", command=keep).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="left", padx=(8, 0))
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)

    @staticmethod
    def _totem_fact(t) -> str:
        """A totem by what it is (vv_vv2_totems.Totem), never by its record number."""
        return f"totem {t.name}|{t.sex}|{t.head}|{t.body}|{t.lineage}|{t.father}|{t.mother}"

    def _ask_kept(self, parent, folder: Path, number: int, slot: int, source: str, label: str, fact: str,
                  who: tuple, text: str) -> bool:
        """A yes / no question of Repair Saves & Logs asked once (src/vv_answered_questions.py): the kept
        answer when there is one, else the player's, kept (Answered questions lists it, to change or clear)."""
        try:
            kept = vv_answered_questions.asked_before(folder, number, slot, source, fact, who)
        except (OSError, ValueError):
            kept = None
        if kept is not None:
            return kept == vv_answered_questions.YES
        answer = messagebox.askyesno("Repair Saves & Logs", text, parent=parent)
        try:
            vv_answered_questions.keep_yes_no(folder, number, slot, source, label, fact, who, text, answer)
        except OSError:
            pass                            # not kept: asked again next time
        return answer

    # FIX GRAVE INFORMATION (the owner, 2026-10-10: "add an option in Repair logs/saves to fix grave
    # information too: Name, age, etc." and "account for mod-added stuff too"; src/vv_graves.py).
    def _graves_dialog(self, parent, number: int, surveyed, state: dict, tick) -> None:
        """Every difference between a grave and its records, each answered from its own values or
        "Don't know / leave it" (nothing is chosen beforehand), and any grave edited directly.  The
        answers are kept in state["answers"] / state["edits"]; `tick` is ticked when any is given."""
        window = tk.Toplevel(parent)
        window.title("Repair Saves & Logs: grave information")
        window.transient(parent)
        scroll_both.always_resizable(window)
        canvas = tk.Canvas(window, width=760, height=500, highlightthickness=0)
        inner = ttk.Frame(canvas, padding=12)
        bar = _canvas_bars(canvas, inner)       # both bars always shown (the owner, 2026-12-12)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        horizontal_bar(canvas)
        dont = vv_graves.DONT_KNOW
        ttk.Label(inner, wraplength=720, justify="left", text=(
            "Each grave in the save is compared with its Death record, the patcher's grave files, the "
            "last-names record and the villager's last snapshot. For each difference, choose the value "
            "that is right, or \"Don't know / leave it\" to change nothing. After Repair you are asked "
            "whether to edit the old records too.")).grid(row=0, column=0, sticky="w")
        row = 1
        chosen: dict[str, tuple] = {}
        if not surveyed.differences:
            ttk.Label(inner, text="Every grave agrees with its records.", foreground="#555555").grid(
                row=row, column=0, sticky="w", pady=(8, 0))
            row += 1
        for diff in surveyed.differences:
            ttk.Label(inner, text=diff.text, wraplength=720, justify="left").grid(
                row=row, column=0, sticky="w", pady=(8, 0))
            shown = [dont] + [f"{vv_graves._show(v)}" for v in diff.choices]
            var = tk.StringVar(value=state["answers"].get(diff.key, dont))
            ttk.Combobox(inner, textvariable=var, values=shown, state="readonly", width=60).grid(
                row=row + 1, column=0, sticky="w")
            chosen[diff.key] = (diff, var)
            row += 2
        for note in surveyed.notes:
            ttk.Label(inner, text=note, wraplength=720, justify="left", foreground="#555555").grid(
                row=row, column=0, sticky="w", pady=(4, 0))
            row += 1
        # Editing a grave whose information is simply wrong.
        edit_row = ttk.Frame(inner)
        edit_row.grid(row=row, column=0, sticky="w", pady=(12, 0))
        row += 1
        ttk.Label(edit_row, text="Edit a grave yourself:").pack(side="left")
        labels = [g.label() for g in surveyed.graves]
        grave_var = tk.StringVar(value=labels[0] if labels else "")
        grave_box = ttk.Combobox(edit_row, textvariable=grave_var, values=labels, state="readonly", width=48)
        grave_box.pack(side="left", padx=(8, 0))
        edits_note = ttk.Label(inner, foreground="#555555", wraplength=720, justify="left")
        edits_note.grid(row=row, column=0, sticky="w")
        row += 1

        def show_edits() -> None:
            done = [vv_graves.describe(fix) for fix in state["edits"].values()]
            edits_note.configure(text=("Your edits: " + "; ".join(done)) if done else "")

        def edit() -> None:
            if not labels or grave_box.current() < 0:
                return
            self._grave_editor(window, number, surveyed, surveyed.graves[grave_box.current()], state)
            if window.winfo_exists():
                show_edits()

        ttk.Button(edit_row, text="Edit…", command=edit,
                   state="normal" if labels else "disabled").pack(side="left", padx=(8, 0))
        show_edits()

        def keep() -> None:
            answers = {}
            for key, (diff, var) in chosen.items():
                if var.get() != dont:
                    answers[key] = var.get()
            state["answers"] = answers
            state["fixes"] = []
            for key, value in answers.items():
                diff = chosen[key][0]
                picked = next(v for v in diff.choices if vv_graves._show(v) == value)
                state["fixes"].append(vv_graves.Fix(diff.place, diff.field, picked, diff.who))
            if state["fixes"] or state["edits"]:
                tick.set(True)
            window.destroy()

        buttons = ttk.Frame(inner)
        buttons.grid(row=row, column=0, sticky="w", pady=(12, 0))
        ttk.Button(buttons, text="Keep these answers", command=keep).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="left", padx=(8, 0))
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)

    def _grave_editor(self, parent, number: int, surveyed, grave, state: dict) -> None:
        """One grave's fields, as the grave and its Death record have them, to put right directly."""
        window = tk.Toplevel(parent)
        window.title(f"Edit the grave of {grave.name}")
        window.transient(parent)
        frame = scrollable_frame(window, padding=12)
        record = grave.record
        boxes: dict[str, tk.StringVar] = {}
        start: dict[str, str] = {}
        for row, key in enumerate(vv_graves.editable(number, grave)):
            if key in ("custom", "mask"):
                if record is None:
                    continue
                now = record.value(vv_graves.RECORD_LINE[key]) or ""
            else:
                now = grave.values.get(key, grave.sidecar.get(key, ""))
            now = "" if now is None else str(now)
            ttk.Label(frame, text=vv_graves.FIELDS[key] + ":").grid(row=row, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=now)
            if key == "cause":
                ttk.Combobox(frame, textvariable=var, values=vv_graves.cause_words(number),
                             state="readonly", width=40).grid(row=row, column=1, sticky="w")
            elif key == "sex":
                ttk.Combobox(frame, textvariable=var, values=["Male", "Female"], state="readonly",
                             width=40).grid(row=row, column=1, sticky="w")
            elif key == "title":
                now = now or "(no title)"
                var.set(now)
                ttk.Combobox(frame, textvariable=var, state="readonly", width=40,
                             # what the grave can keep (The Tree of Life's byte is the Scholar's)
                             values=["(no title)"] + [t for t in vv_graves.grave_titles(number) if t]
                             ).grid(row=row, column=1, sticky="w")
            else:
                ttk.Entry(frame, textvariable=var, width=42).grid(row=row, column=1, sticky="w")
            boxes[key], start[key] = var, now
        problem = ttk.Label(frame, foreground="#a01010", wraplength=420, justify="left")
        problem.grid(row=len(boxes) + 1, column=0, columnspan=2, sticky="w", pady=(6, 0))

        def keep() -> None:
            found = {}
            for key, var in boxes.items():
                if var.get() == start[key]:
                    continue
                value = "" if key == "title" and var.get() == "(no title)" else var.get()
                try:
                    found[key] = vv_graves.check_value(number, key, value, surveyed)
                except vv_graves.GraveError as exc:
                    problem.configure(text=f"{vv_graves.FIELDS[key]}: {exc}")
                    return
            who = record.identity if record is not None else ()
            for key, value in found.items():
                state["edits"][(grave.place, key)] = vv_graves.Fix(grave.place, key, value, who, start[key])
            window.destroy()

        buttons = ttk.Frame(frame)
        buttons.grid(row=len(boxes) + 2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Button(buttons, text="OK", command=keep).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="left", padx=(8, 0))
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)

    def _fix_graves(self, parent, folder: Path, number: int, info, graves: dict) -> list[str]:
        """The chosen grave fixes, after "Retroactively edit records?"; returns the summary lines."""
        fixes = list(graves.get("fixes", []))
        edited = {(f.place, f.field) for f in graves.get("edits", {}).values()}
        fixes = [f for f in fixes if (f.place, f.field) not in edited] + list(graves.get("edits", {}).values())
        if not fixes:
            return []
        retro = messagebox.askyesno(
            "Repair Saves & Logs",
            "Grave information to set:\n\n" + "\n".join(vv_graves.describe(f) for f in fixes[:20])
            + (f"\n... and {len(fixes) - 20} more" if len(fixes) > 20 else "")
            + "\n\nRetroactively edit records?\n\nYes: the Death records (and Epitaph changed records) are "
            "corrected too, a copy of each kept in Copies Made Before Repairs.\nNo: only the save and the "
            "patcher's grave files change; every record is left as it is, and your answers are remembered "
            "so these are not asked again.", parent=parent)
        try:
            result = self._run_with_wait(
                "Fixing the grave information…\n\nThe save folder is backed up first.",
                lambda: vv_graves.fix_graves(folder, number, info.slot, fixes, retro))
        except (vv_graves.GraveError, vv_log_tools.LogToolError, vv_save_backup.BackupError, OSError) as exc:
            messagebox.showerror("Repair Saves & Logs", f"The grave information was not fixed. {exc}", parent=parent)
            return []
        return [f"Grave information fixed: {len(result.fixes)} field(s), in {len(result.files)} file(s)"
                + (" (the old records were left as they were)" if not retro else "")
                + f". Backup: {result.backup.backup_folder}"]

    def _revive_golden_child(self, parent, folder: Path, info) -> list[str]:
        """Repair Saves & Logs' "Bring the Golden Child back" (src/vv_golden_child_revive.py), ticked in the
        checklist: surveyed again and done with the game closed.  Returns the summary lines."""
        try:
            result = self._run_with_wait(
                "Bringing the Golden Child back…\n\nThe save folder is backed up first.",
                lambda: vv_golden_child_revive.revive(folder, info.slot))
        except (vv_golden_child_revive.ReviveError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                OSError) as exc:
            messagebox.showerror("Repair Saves & Logs", f"The Golden Child was not brought back. {exc}",
                                 parent=parent)
            return []
        return [f"The Golden Child {result.survey.name} is back (health {vv_golden_child_revive.REVIVED_HEALTH}, "
                f"five years old); a \"{vv_golden_child_revive.HEADING}\" record was added. "
                f"Backup: {result.backup.backup_folder}"]

    def _catch_up_heathen_ages(self, parent, folder: Path, info) -> list[str]:
        """Repair Saves & Logs' "Catch up Heathen ages" (src/vv5_heathen_ages.py), ticked in the checklist: surveyed
        again, the whole list shown to confirm (Cancel is the default), then done with the game closed.  Returns the
        summary lines."""
        try:
            found = self._run_with_wait("Reading the Heathens' ages…\n\nNothing is changed.",
                                        lambda: vv5_heathen_ages.survey(folder, info.slot))
        except (vv5_heathen_ages.HeathenAgesError, vv_last_names.LastNamesError, vv_log_tools.LogToolError,
                ValueError, OSError, struct.error) as exc:
            messagebox.showerror("Repair Saves & Logs", f"No age was caught up. {exc}", parent=parent)
            return []
        if not found.changes:
            return [f"{vv5_heathen_ages.LABEL}: nothing to catch up now."]
        if not self._heathen_ages_dialog(parent, found, ask=True):
            return [f"{vv5_heathen_ages.LABEL}: cancelled, nothing changed."]
        try:
            result = self._run_with_wait(
                "Catching up the Heathens' ages…\n\nThe save folder is backed up first.",
                lambda: vv5_heathen_ages.catch_up(folder, info.slot, expected=found))
        except (vv5_heathen_ages.HeathenAgesError, vv_last_names.LastNamesError, vv_log_tools.LogToolError,
                vv_save_backup.BackupError, OSError) as exc:
            messagebox.showerror("Repair Saves & Logs", f"No age was caught up. {exc}", parent=parent)
            return []
        return [f"{vv5_heathen_ages.LABEL}: {len(result.survey.changes)} villager(s) aged on, "
                f"{len(result.survey.past_old_age)} of them past old age; {len(result.survey.unknown)} not known, left "
                f"as they are (each is listed in the Repairs Made log). Backup: {result.backup.backup_folder}"]

    def _top_up_heathens(self, parent, folder: Path, info, found, count: int) -> list[str]:
        """Repair Saves & Logs' "Add Heathens to a small tribe" (src/vv5_heathen_top_up.py), ticked in the
        checklist: the request written with the game closed.  Returns the summary lines."""
        try:
            vv5_heathen_top_up.request(folder, info.slot, count, found)
        except vv5_heathen_top_up.TopUpError as exc:
            messagebox.showerror("Repair Saves & Logs", f"No Heathens were added. {exc}", parent=parent)
            return []
        return [f"{vv5_heathen_top_up.LABEL}: {count} Heathens will arrive at the camp when this village is next "
                "played (as far as the tribe size and the room kept for believers let in)."]

    def _fix_heathen_puzzles(self, parent, folder: Path, info, found) -> list[str]:
        """Repair Saves & Logs' "Fix the Heathen puzzles" (src/vv5_heathen_puzzles.py), ticked in the checklist: the
        save folder backed up, then the request written with the game closed.  Returns the summary lines."""
        try:
            _path, backup = self._run_with_wait(
                "Fixing the Heathen puzzles…\n\nThe save folder is backed up first.",
                lambda: vv5_heathen_puzzles.request(folder, info.slot, found))
        except vv5_heathen_puzzles.PuzzleFixError as exc:
            messagebox.showerror("Repair Saves & Logs", f"The Heathen puzzles were not fixed. {exc}", parent=parent)
            return []
        return [f"{vv5_heathen_puzzles.LABEL}: {found.summary()}, put right when this village is next played "
                f"(a backup is in {backup.backup_folder})."]

    def _heathen_ages_dialog(self, parent, found, ask: bool) -> bool:
        """Catch up Heathen ages' list (src/vv5_heathen_ages.py Survey.describe): each villager's old age -> new age,
        who goes past old age, and who is not known.  With `ask`, True only on "Catch up"; Cancel is the default."""
        window = tk.Toplevel(parent)
        window.title(f"Repair Saves & Logs: {vv5_heathen_ages.LABEL.lower()}")
        window.transient(parent)
        frame = scrollable_frame(window, padding=12)
        ttk.Label(frame, wraplength=760, justify="left",
                  text="New Believers never ages a Heathen. Each villager below gets the time they spent frozen among "
                       "the Heathens added to their age, where the logs make it certain. The save folder is backed up "
                       "first and each change is listed in the Repairs Made log.").pack(anchor="w", pady=(0, 8))
        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        text = vv_tool_fonts.tool_text(body, wrap="word", width=110, height=30)
        # Both bars always shown (the owner, 2026-12-12); the sideways one stays grayed while the words wrap.
        scroll_both.bars(text, body)
        text.insert("1.0", found.describe())
        text.configure(state="disabled")
        outcome = {"yes": False}

        def yes() -> None:
            outcome["yes"] = True
            window.destroy()

        buttons = ttk.Frame(frame)
        buttons.pack(anchor="w", pady=(8, 0))
        if ask:
            ttk.Button(buttons, text=f"Catch up {len(found.changes)} villager(s)", command=yes).pack(side="left")
            cancel = ttk.Button(buttons, text="Cancel", command=window.destroy)
            cancel.pack(side="left", padx=(8, 0))
            cancel.focus_set()
        else:
            ttk.Button(buttons, text="Close", command=window.destroy).pack(side="left")
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.grab_set()
        parent.wait_window(window)
        _regrab(parent)
        return outcome["yes"]

    def _reset_corrupt_skills(self, parent, folder: Path, number: int, info) -> list[str]:
        """Repair Saves & Logs' "Reset corrupted skill values" (src/vv_corrupt_skills.py), ticked in the
        checklist: the save is surveyed again and reset with the game closed.  Returns the summary lines."""
        try:
            result = self._run_with_wait(
                "Resetting corrupted skill values…\n\nThe save folder is backed up first.",
                lambda: vv_corrupt_skills.reset(folder, number, info.slot))
        except (vv_corrupt_skills.SkillResetError, vv_log_tools.LogToolError, vv_save_backup.BackupError,
                OSError) as exc:
            messagebox.showerror("Repair Saves & Logs", f"The skill values were not reset. {exc}", parent=parent)
            return []
        return [f"Corrupted skill values reset: {len(result.reset)} (each is listed in the Repairs Made log). "
                f"Backup: {result.backup.backup_folder}"]

    def _vv2_totems(self, parent, folder: Path, number: int, info, totems: dict) -> list[str]:
        """Repair Saves & Logs' two The Lost Children totem rows (src/vv_vv2_totems.py), ticked in the
        checklist: the villagers turned into totems first, then the elders' totems.  The certain ones are
        listed and done when the player confirms; every unsure one is asked on its own, never guessed.
        Returns the lines for Repair's summary."""
        lines: list[str] = []
        errors = (vv_vv2_totems.TotemError, vv_vv2_totem_store.StoreError, vv_last_names.LastNamesError,
                  vv_log_tools.LogToolError, vv_save_backup.BackupError, OSError)
        if totems.get("move") and totems.get("put_back"):
            messagebox.showerror("Repair Saves & Logs", f"\"{vv_vv2_totem_store.LABEL_MOVE}\" and "
                                 f"\"{vv_vv2_totem_store.LABEL_PUT_BACK}\" undo each other: neither was done.",
                                 parent=parent)
        elif totems.get("move"):
            try:
                moved = self._run_with_wait(
                    "Moving the totems out of the save…\n\nThe save folder is backed up first.",
                    lambda: vv_vv2_totem_store.move_out(folder, info.slot))
                lines.append(f"{vv_vv2_totem_store.LABEL_MOVE}: {len(moved.moved)} totem(s) moved into "
                             f"{vv_vv2_totem_store.FILE_NAME}" + (f", {len(moved.already)} already there" if moved.already
                                                               else "") + f". Backup: {moved.backup.backup_folder}")
            except errors as exc:
                messagebox.showerror("Repair Saves & Logs", f"No totem was moved. {exc}", parent=parent)
        elif totems.get("put_back"):
            try:
                back = self._run_with_wait(
                    "Putting the totems back into the save…\n\nThe save folder is backed up first.",
                    lambda: vv_vv2_totem_store.put_back(folder, info.slot))
                lines.append(f"{vv_vv2_totem_store.LABEL_PUT_BACK}: {back.summary()} Backup: {back.backup.backup_folder}")
                if back.left:
                    messagebox.showwarning("Repair Saves & Logs", f"{vv_vv2_totem_store.LABEL_PUT_BACK}: "
                                           f"{back.summary()}", parent=parent)
            except errors as exc:
                messagebox.showerror("Repair Saves & Logs", f"No totem was put back. {exc}", parent=parent)
        if totems.get("fix"):
            try:
                found = vv_vv2_totems.survey(folder, info.slot)
            except errors as exc:
                messagebox.showerror("Repair Saves & Logs", f"The totem villagers were not checked. {exc}", parent=parent)
                found = None
            if found is not None and found.villagers:
                # Asked once each (src/vv_answered_questions.py): by the record's own name, looks and family,
                # never its record number (which moves).
                confirmed = {v.key for v in found.asked_villagers
                             if self._ask_kept(parent, folder, number, info.slot, "totem_villagers",
                                               vv_vv2_totems.LABEL_FIX, self._totem_fact(v.totem),
                                               ((v.totem.name, v.totem.head, v.totem.body),), v.question())}
                chosen = found.certain_villagers + [v for v in found.asked_villagers if v.key in confirmed]
                if chosen and messagebox.askyesno(
                        "Repair Saves & Logs",
                        f"{vv_vv2_totems.LABEL_FIX}:\n\n" + "\n".join(f"• {v.describe()}" for v in chosen[:20])
                        + (f"\n... and {len(chosen) - 20} more" if len(chosen) > 20 else "")
                        + "\n\nTake the totem mark off them? Only that mark changes; every other detail stays as "
                          "the save holds it. The save folder is backed up first.", parent=parent):
                    try:
                        fixed = self._run_with_wait(
                            "Turning totems back into villagers…\n\nThe save folder is backed up first.",
                            lambda: vv_vv2_totems.fix_totem_villagers(folder, info.slot, confirmed))
                        lines.append(f"{vv_vv2_totems.LABEL_FIX}: {len(fixed.fixed)} villager(s) reverted (each is "
                                     f"listed in the Repairs Made log). Backup: {fixed.backup.backup_folder}")
                    except errors as exc:
                        messagebox.showerror("Repair Saves & Logs", f"No totem villager was reverted. {exc}",
                                             parent=parent)
                else:
                    lines.append(f"{vv_vv2_totems.LABEL_FIX}: left as they were.")
        if totems.get("give"):
            try:
                found = vv_vv2_totems.survey(folder, info.slot)
            except errors as exc:
                messagebox.showerror("Repair Saves & Logs", f"The elders' totems were not checked. {exc}", parent=parent)
                return lines
            # One to one: a statue accepted for one elder is not asked about for any other.
            kept = vv_vv2_totems.ask(found, lambda q: self._ask_kept(
                parent, folder, number, info.slot, "totem_elders", vv_vv2_totems.LABEL_GIVE,
                f"sex {q.elder.sex}|{self._totem_fact(q.totem)}", ((q.elder.name, q.elder.head, q.elder.body),),
                q.question()))
            go, left = vv_vv2_totems.plan_give(found, kept)
            if not go and not left:
                return lines + [f"{vv_vv2_totems.LABEL_GIVE}: every Esteemed Elder has a totem."]
            text = f"{vv_vv2_totems.LABEL_GIVE}:\n\n"
            if go:
                text += "Given a new totem of a random colour, beside the campfire:\n" + "\n".join(
                    f"• {e.label()}" for e in go[:20]) + (f"\n... and {len(go) - 20} more" if len(go) > 20 else "")
            if left:
                text += ("\n\n" if go else "") + "Cannot be given one now:\n" + "\n".join(
                    f"• {e.label()}: {why}" for e, why in left[:20])
            text += ("\n\nGo ahead? The save folder is backed up first; the Repairs Made log lists each one."
                     if go else "\n\nNothing can be changed now. Write this in the Repairs Made log?")
            # With the village's give-automatically setting on, the certain ones go ahead without this question.
            if not (totems.get("auto") and go) and not messagebox.askyesno("Repair Saves & Logs", text, parent=parent):
                return lines + [f"{vv_vv2_totems.LABEL_GIVE}: left as it was."]
            try:
                given = self._run_with_wait(
                    "Giving Esteemed Elders their totems…\n\nThe save folder is backed up first.",
                    lambda: vv_vv2_totems.give_totems(folder, info.slot, kept))
            except errors as exc:
                messagebox.showerror("Repair Saves & Logs", f"No totem was given. {exc}", parent=parent)
                return lines
            lines.append(f"{vv_vv2_totems.LABEL_GIVE}: {len(given.given)} totem(s) given, {len(given.not_given)} "
                         "elder(s) could not be given one (each is listed in the Repairs Made log)."
                         + (f" Backup: {given.backup.backup_folder}" if given.backup is not None else ""))
        return lines

    def _totems_png(self) -> Path | None:
        """The game's own totems.png (eight 40 x 100 faces): from The Lost Children's original folder, the
        executable chosen, or the last copy made."""
        places = []
        var = getattr(self, "all_folder_vars", {}).get("vv2")
        if var is not None and var.get().strip():
            places.append(Path(var.get().strip()))
        exe = self.exe_var.get().strip() if hasattr(self, "exe_var") else ""
        if exe:
            places.append(Path(exe).parent)
        if self.last_modified_paths.get("vv2"):
            places.append(Path(self.last_modified_paths["vv2"]).parent)
        return vv_vv2_totem_store.find_totems_png(places)

    def _totem_colour(self, parent, folder: Path, info) -> None:
        """Change Totem Colour: tick one totem or several (Select All, Select None), then one of the eight
        faces of the game's own totems.png -- every ticked totem takes it, in one go.  Done at once, with
        the game closed: backed up first, one Repairs Made record listing each totem's old and new colour."""
        try:
            found = vv_vv2_totem_store.list_totems(folder, info.slot)
        except (vv_vv2_totem_store.StoreError, vv_vv2_totems.TotemError, vv_last_names.LastNamesError,
                vv_log_tools.LogToolError, OSError) as exc:
            messagebox.showerror(vv_vv2_totem_store.LABEL_COLOUR, f"The totems could not be read ({exc}).", parent=parent)
            return
        if not found:
            messagebox.showinfo(vv_vv2_totem_store.LABEL_COLOUR, "This save has no Esteemed Elder's totem.", parent=parent)
            return
        window = tk.Toplevel(parent)
        window.title(vv_vv2_totem_store.LABEL_COLOUR)
        window.transient(parent)
        frame = scrollable_frame(window, padding=12)
        ttk.Label(frame, text="Tick the totems to recolour (one, several or all):").pack(anchor="w")
        buttons = ttk.Frame(frame)
        buttons.pack(anchor="w", pady=(4, 4))
        ticks = [tk.BooleanVar(value=len(found) == 1) for _t in found]
        ttk.Button(buttons, text="Select All", command=lambda: [v.set(True) for v in ticks]).pack(side="left")
        ttk.Button(buttons, text="Select None",
                   command=lambda: [v.set(False) for v in ticks]).pack(side="left", padx=(6, 0))
        for t, var in zip(found, ticks, strict=True):
            ttk.Checkbutton(frame, variable=var, text=t.label()).pack(anchor="w")
        ttk.Label(frame, text="Their colour (the game's own totems, numbered 1 to 8 from the left):").pack(
            anchor="w", pady=(8, 2))
        faces = ttk.Frame(frame)
        faces.pack(anchor="w")
        png = self._totems_png()
        sheet = None
        if png is not None:
            try:
                sheet = vv_tree_editor_tools.load_photo(None, png)
            except tk.TclError:
                sheet = None
        window._totem_faces = []

        def pick(face: int) -> None:
            keys = [t.key for t, var in zip(found, ticks, strict=True) if var.get()]
            if not keys:
                messagebox.showinfo(vv_vv2_totem_store.LABEL_COLOUR, "No totem is ticked, so nothing was changed.",
                                    parent=window)
                return
            try:
                result = self._run_with_wait(
                    "Changing the totems' colour…\n\nThe save folder is backed up first.",
                    lambda: vv_vv2_totem_store.change_colours(folder, info.slot, keys, face))
            except (vv_vv2_totem_store.StoreError, vv_vv2_totems.TotemError, vv_last_names.LastNamesError,
                    vv_log_tools.LogToolError, vv_save_backup.BackupError, OSError) as exc:
                messagebox.showerror(vv_vv2_totem_store.LABEL_COLOUR, str(exc), parent=window)
                return
            messagebox.showinfo(vv_vv2_totem_store.LABEL_COLOUR,
                                f"{len(result.changed)} totem(s) now {vv_vv2_totems.face(face)} (each is listed in "
                                "the Repairs Made log).", parent=window)
            window.destroy()

        for face in range(8):
            if sheet is not None:
                image = tk.PhotoImage(width=40, height=100)
                image.tk.call(image, "copy", sheet, "-from", face * 40, 0, face * 40 + 40, 100)
                window._totem_faces.append(image)
                # Its number under the picture: colour 1 is the leftmost, 8 the rightmost (the owner, v1.35.80).
                ttk.Button(faces, image=image, text=str(face + 1), compound="top",
                           command=lambda f=face: pick(f)).grid(row=0, column=face, padx=2)
            else:
                ttk.Button(faces, text=vv_vv2_totems.FACES[face].capitalize(), width=10,
                           command=lambda f=face: pick(f)).grid(row=face // 4, column=face % 4, padx=2, pady=2)
        if sheet is None:
            ttk.Label(frame, text="The game's totems.png was not found (choose The Lost Children's original folder "
                                  "in the patcher to see the totems themselves).", wraplength=420,
                      foreground="#555555").pack(anchor="w", pady=(6, 0))

    def _restore_lost_titles(self, parent, folder: Path, number: int, info, lost) -> list[str]:
        """Repair Saves & Logs: the custom titles (and former-Heathen marks) a change of likes or
        dislikes took away (src/vv_lost_titles.py).  The certain ones are listed and restored when the
        player agrees; each one the records leave in doubt is asked about on its own, never guessed.
        Returns the lines for Repair's summary."""
        lines: list[str] = []
        notes = list(lost.notes)
        if not lost.found:
            return ["Lost titles: " + " ".join(notes[:5])] if notes else []
        chosen: set[str] = set()
        if lost.certain and messagebox.askyesno(
                "Repair Saves & Logs",
                "A change of likes or dislikes took these away (the Island Events log says so):\n\n"
                + "\n".join(f"• {r.describe()}" for r in lost.certain[:20])
                + (f"\n... and {len(lost.certain) - 20} more" if len(lost.certain) > 20 else "")
                + "\n\nGive them back? The save folder is backed up first.", parent=parent):
            chosen.update(r.key for r in lost.certain)
        answered: set[str] = set()
        for question in lost.questions:
            if question.loss in answered:
                continue                    # the player already said who it was
            # Asked once (src/vv_answered_questions.py): by the loss and the villager, never their place in
            # the save (the key's offset moves whenever the records are packed).
            v = question.villager
            if self._ask_kept(parent, folder, number, info.slot, "lost_titles", "Lost titles",
                              f"{question.kind}|{question.loss}|{question.title}", ((v.name, v.head, v.body),),
                              question.question):
                chosen.add(question.key)
                answered.add(question.loss)
        if not chosen:
            return ["Lost titles: left as they were."]
        try:
            result = self._run_with_wait(
                "Restoring the lost titles…\n\nThe save folder is backed up first.",
                lambda: vv_lost_titles.restore(folder, number, info.slot, chosen))
        except (vv_lost_titles.LostTitlesError, vv_last_names.LastNamesError, vv_log_tools.LogToolError,
                vv_save_backup.BackupError, OSError) as exc:
            messagebox.showerror("Repair Saves & Logs", f"The lost titles were not restored. {exc}", parent=parent)
            return []
        lines.append(f"Lost titles restored: {'; '.join(r.describe() for r in result.restored)}. "
                     f"Backup: {result.backup.backup_folder}")
        if notes:
            lines.append("Lost titles not restored: " + " ".join(notes[:5]))
        return lines

    def _close(self) -> None:
        self._save_settings()
        self.destroy()


if __name__ == "__main__":
    try:
        App().mainloop()
    finally:
        # A picker's reconciliation still running ends before the patcher does (src/vv_reconcile_view.py).
        vv_reconcile_view.wait_for_workers()
