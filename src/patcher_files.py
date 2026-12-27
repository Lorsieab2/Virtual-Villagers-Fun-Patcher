"""Where the patcher's own files go in a patched game folder.

THE ONE RULE (owner, 2026-10-04): "can we put all the patcher dlls and files
into a folder 'Virtual Villagers Fun Patcher Files' to clean up the game
folders a bit? all 5 games". Every file the patcher adds -- every companion
DLL, "VVFP Startup.dll", the images and data only the companions read, the
patch log and the transparency log -- lives in

    <game folder>\\Virtual Villagers Fun Patcher Files\\

in all five games, every build (Modded, 256, Playtest) and every population
mode.

The only files that stay where they always were are the ones the GAME
ENGINE itself opens by its own path: a stock file the patcher replaces, and
a new image the game's own sprite loader reads from its Images folder by
name. Each is listed, with its reason, in GAME_READS_IN_PLACE. Every other
non-DLL file must be listed in PATCHER_READS, so a new asset is never placed
by accident: installed_relative_path refuses an unclassified one.

This module is the single Python source of that rule; vv_fun_patcher.py
(install, removal, overwrite ownership, the startup loader's path),
transparency.py (the two logs) and the GUI use it. The native companions use
native/shared/patcher_files.h, which holds the same folder name and loads
every companion by its full path with the wide API.
"""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath, PureWindowsPath

PATCHER_FILES_FOLDER = "Virtual Villagers Fun Patcher Files"

_GAME_IMAGE = "a new image the game's own sprite loader opens by name from its Images folder"
_REPLACED_IMAGE = "replaces a stock image, which the game opens from its Images folder"

# Files the game engine opens itself, so they stay where it reads them.
# Keyed by the manifest destination, forward slashes, compared casefolded.
GAME_READS_IN_PLACE: dict[str, str] = {
    # A New Home's Visual Mods: stock images replaced in place.
    "Images/garden_restored.png": _REPLACED_IMAGE,
    "Images/lagoon_restored.jpg": _REPLACED_IMAGE,
    "Images/MapX1Y2.jpg": _REPLACED_IMAGE,
    "Images/MapX2Y1.jpg": _REPLACED_IMAGE,
    # A New Home's Origins mask atlas: the game's sprite constructor is
    # handed the bare name "mask_atlas.png" (vv1_origins_icons.c).
    "Images/mask_atlas.png": _GAME_IMAGE,
    # A New Home's Sort By art: built through the game's sprite constructor
    # by bare name (vv1_sort_by.c).
    "Images/vvfp_sort_band.png": _GAME_IMAGE,
    "Images/vvfp_sort_radio.png": _GAME_IMAGE,
    # Scrolling Popups (A New Home, The Lost Children): The Secret City's
    # scrollbar pictures, built through the game's frame-strip constructor by
    # bare name (native/shared/scroll_popup.h, SP_BORROWED_ART).
    "Images/vvfp_scroll_up.png": _GAME_IMAGE,
    "Images/vvfp_scroll_down.png": _GAME_IMAGE,
    "Images/vvfp_scroll_track.png": _GAME_IMAGE,
    "Images/vvfp_scroll_knob.png": _GAME_IMAGE,
    # The Super-Secret Golden Mushroom (A New Home, The Secret City, The Tree
    # of Life, New Believers): the game's sprite constructor is handed
    # "golden_mushroom.png" (vvfp_golden_mushroom.c).
    "Images/golden_mushroom.png": _GAME_IMAGE,
    # A New Home's Grey Hair at 55: the game's sprite constructor is handed
    # "vvfp_grey_male_heads.png" / "vvfp_grey_female_heads.png" (vv1_grey_hair.c).
    "Images/vvfp_grey_male_heads.png": _GAME_IMAGE,
    "Images/vvfp_grey_female_heads.png": _GAME_IMAGE,
    # The Tree of Life's Origins mask atlases: the game's sprite constructor
    # formats "vvfp_mask_atlas%d%d.png" / "vvfp_bighead_mask_atlas%d%d.png"
    # and opens them from Images (vv4_origins_icons.c).
    "Images/vvfp_mask_atlas00.png": _GAME_IMAGE,
    "Images/vvfp_bighead_mask_atlas00.png": _GAME_IMAGE,
    # New Believers' big-head mask sheet: the game's own sprite table names it
    # (the Task9 page points the sheet's name at it).
    "Images/bigheads_masks.png": _GAME_IMAGE,
    # The Secret City's Fix Vanilla Bugs: the owner's hospital sheet with the
    # tables' legs fixed; the game's own sprite table names it (the row
    # renames the stock name "map_hospitalStates.png" in place).
    "Images/vvfp_hospitalFixed.png": _GAME_IMAGE,
    # New Believers' Fix Vanilla Bugs: the owner's redrawn Last Heathen hovel
    # cover; the game's own image table names it (the row renames the stock
    # name "hovel_cover.png" in place).
    "Images/vvfp_hovel.png": _GAME_IMAGE,
    # New Believers' Shrine to the Ancestors: the owner's cover with graves and
    # flowers; the game's own image table names it (the row points entry 0x1B's name at it).
    "Images/vvfp_respectful_hovel.png": _GAME_IMAGE,
    # The Tree of Life's Yellow Fruit Trees are No Longer Unlimited: the fruit
    # trees running out; the game's sprite constructor is handed
    # "vvfp_fruit_tree_0.png" .. "_5.png" (vvfp_vv4_fruit_supply.c).
    "Images/vvfp_fruit_tree_0.png": _GAME_IMAGE,
    "Images/vvfp_fruit_tree_1.png": _GAME_IMAGE,
    "Images/vvfp_fruit_tree_2.png": _GAME_IMAGE,
    "Images/vvfp_fruit_tree_3.png": _GAME_IMAGE,
    "Images/vvfp_fruit_tree_4.png": _GAME_IMAGE,
    "Images/vvfp_fruit_tree_5.png": _GAME_IMAGE,
    # The Tree of Life's Cloth Sacks for Yellow Fruit: the sacks a villager carries; the game's sprite
    # constructor is handed "vvfp_sack_empty.png", "vvfp_sack_yellow_fruit_raw.png" and "vvfp_sack_yellow_fruit.png"
    # (vvfp_vv4_cloth_sacks.c).
    "Images/vvfp_sack_empty.png": _GAME_IMAGE,
    "Images/vvfp_sack_yellow_fruit_raw.png": _GAME_IMAGE,
    "Images/vvfp_sack_yellow_fruit.png": _GAME_IMAGE,
    # The Tree of Life's Fix Vanilla Bugs: the owner's redrawn broken-pier holes;
    # the game's sprite table entries 104-113 are pointed at "vvfp_" + the stock
    # name (vvfp_vv4_pier_holes.c).
    "Images/vvfp_northPierHoleEast.png": _GAME_IMAGE,
    "Images/vvfp_northPierHoleMidNorth.png": _GAME_IMAGE,
    "Images/vvfp_northPierHoleMidSouth.png": _GAME_IMAGE,
    "Images/vvfp_northPierHoleSouthEast.png": _GAME_IMAGE,
    "Images/vvfp_northPierHoleWest.png": _GAME_IMAGE,
    "Images/vvfp_southPierHoleEast.png": _GAME_IMAGE,
    "Images/vvfp_southPierHoleNorthEast.png": _GAME_IMAGE,
    "Images/vvfp_southPierHoleNorthWest.png": _GAME_IMAGE,
    "Images/vvfp_southPierHoleSouthEast.png": _GAME_IMAGE,
    "Images/vvfp_southPierHoleSouthWest.png": _GAME_IMAGE,
    # The Tree of Life / New Believers text: the game's own string table.
    "Assets/sm.xml": "replaces the game's own string table, which the game opens from Assets\\",
    # New Believers' Guardians of Isola rewrite: stock art replaced in place.
    "Images/BlinkyEyes.png": _REPLACED_IMAGE,
    "Images/BlinkyEyesSm.png": _REPLACED_IMAGE,
    "Images/BuildingTotemStrip.png": _REPLACED_IMAGE,
    "Images/ChildrensTotemStrip.png": _REPLACED_IMAGE,
    "Images/FoodTotemStrip.png": _REPLACED_IMAGE,
    "Images/MedicineTotemStrip.png": _REPLACED_IMAGE,
    "Images/RainbowTotemStrip.png": _REPLACED_IMAGE,
    "Images/ResearchTotemStrip.png": _REPLACED_IMAGE,
    "Images/blinkEyesMaskStrip.png": _REPLACED_IMAGE,
    "Images/blinkEyesMaskStripSm.png": _REPLACED_IMAGE,
    "Images/idol_states.png": _REPLACED_IMAGE,
    "Images/mainmenu.jpg": _REPLACED_IMAGE,
}

# Files a COMPANION writes into the game folder at run time (never in a patch
# log or the catalog). Each is read by the game engine, so it is written
# where the game reads it; listed here so the documentation and the tests
# name every file the patcher can put outside its folder.
RUNTIME_GAME_FILES: dict[str, str] = {
    "Images/heathen_masks.png": (
        "The Lost Children's and The Secret City's Origins companions write the "
        "Heathen mask atlas there from their own resources; the game's sprite "
        "loader reads it from Images"
    ),
}

# Non-DLL files only the patcher's companions read: they go in the patcher's
# folder with the DLLs, opened by full path from the executable's own path.
PATCHER_READS: frozenset[str] = frozenset({
    # The Tree of Life's Change Appearance mask preview, drawn by the Origins
    # companion through GDI+ (vv4_origins_icons.c).
    "Images/vvfp_mask_preview.png",
    # The Tree of Life's Yellow Breadfruit Refills Partially Every Time: a flag file whose presence beside the
    # companions tells "VVFP VV4 Fruit Supply.dll" to refill at The Secret City's pace (vvfp_vv4_fruit_supply.c).
    "VVFP VV4 Fruit Partial Refill.txt",
    # New Believers' No Restrictions on Fog of Doom Conversions: a flag file whose presence beside the companions
    # tells "VVFP Fog Listening.dll" to leave out the Faith limit (vvfp_fog_listening.c).
    "VVFP Fog Listening No Restrictions.txt",
    # Island Events Scale With Stored Food and Tech Points (A New Home, The Tree of Life, New Believers): a flag file
    # whose presence beside the companions tells "VVFP Island Events Scale.dll" to scale by the stored food and tech
    # points instead of the population (vvfp_island_events_scale.c).
    "VVFP Island Events Scale Stored.txt",
    # The Heathen aging rows (New Believers): which rows are ticked, read by VVFP Heathen Aging.dll at start.
    "VVFP Heathen Aging Former.txt",
    "VVFP Heathen Skeletons Former.txt",
    # (Since v1.35.101 no row ships the Tribe, Skeletons All and Events flags: the companions still honour them, and a
    # re-patch removes an older patcher's copies -- vv_fun_patcher.RETIRED_PATCHER_FILES; this one stands for
    # them.)  Heathen Tribe Expansion and Evolution:
    # read by "VVFP Heathen Aging.dll", "VVFP Heathen Life.dll" and "VVFP Heathen Mausoleum.dll" at start.
    "VVFP Heathen Tribe Evolution.txt",
    # A New Home's The Golden Child May Be Born Female (50:50): a flag file whose presence beside the companions tells
    # "VVFP Gender Presentation.dll" to keep the sex the creator draws for a new Golden Child
    # (vvfp_gender_presentation.c).
    "VVFP Golden Child Born Female.txt",
    "VVFP Revive From Graves.txt",       # Revive Buried/Disappeared Villagers: the Story companion's flag
    # New Believers' Heathen Masks on the Shrine to the Ancestors and Masks on the Mausoleum's Graves: flag files
    # whose presence beside the companions tells "VVFP Grave Masks.dll" which graves wear masks (vvfp_grave_masks.c).
    "VVFP Shrine Grave Masks.txt",
    "VVFP Mausoleum Grave Masks.txt",
}) | frozenset(
    # The Unicode companions' bundled open fonts (assets/unicode_fonts), their licence texts and sources: loaded
    # privately by "VVFP Unicode Text.dll" / "VVFP Unicode Font.dll" from "Unicode Fonts\\" beside them.
    f"Unicode Fonts/{name}" for name in (
        "NotoSansCuneiform-Regular.otf", "NotoSerifTangut-Regular.otf", "unifont-18.0.01.otf",
        "unifont_upper-18.0.01.otf", "LastResortHE-Regular.ttf", "NotoSansCuneiform-OFL-1.1.txt",
        "NotoSerifTangut-OFL-1.1.txt", "Unifont-OFL-1.1.txt", "Unifont-GPL-2.0-COPYING.txt",
        "LastResort-OFL-1.1.txt", "SOURCES.json",
    )
) | frozenset(
    # The shared ICU word lists (assets/word_lists) and ICU's licence: read by the same companions from
    # "Word Lists\\" beside them where Windows has no icu.dll.
    f"Word Lists/{name}" for name in (
        "thaidict.txt", "laodict.txt", "khmerdict.txt", "burmesedict.txt", "ICU-LICENSE.txt",
    )
)

# Folders of files only the companions read, whatever their names: everything in them goes in the patcher's folder.
PATCHER_READ_FOLDERS: tuple[str, ...] = (
    # The Isola Grand Event Collection: its events ("<number>.cieg"), manifests ("<group>.lst"), living packs
    # ("<group>.pak") and credits, read by "VVFP Story Upgrades.dll" from "Events\\" beside it (story_collection.inc;
    # scripts/build_event_collection_features.py).  Short names (the owner, 2026-11-19): no "Path too long" when a
    # patched game is copied or unzipped.
    "Events/",
    # Player Events (src/vv_player_events.py install): the AI prompt, the owner's reference files, the install report
    # and copies of the player's event files, written there for the player to read.
    "Player Events/",
)

# The same folder under its name up to v1.35.97's path fix, with the long file names it held ("<id>.cieg",
# "manifest-<group>.txt", "living-<group>.pak", "pieces-<group>.pcb", Credits.txt and the companion's Problems.txt).
# Nothing reads it any more: a re-patch removes those files from it (vv_fun_patcher._remove_legacy_collection_folder).
LEGACY_COLLECTION_FOLDER = "Island Event Collection"

# The budgets the tests hold every shipped name to (tests/test_path_lengths.py): a file inside a patched game folder,
# relative to it, and an entry of the release zip.  With them a game folder up to 159 characters deep still copies
# and unzips with Windows Explorer, whose limit is MAX_PATH.
INSTALLED_RELATIVE_BUDGET = 100
ZIP_ENTRY_BUDGET = 120

# Setting files the patcher itself writes beside their companions (no catalog record ships them): the sliders'
# numbers for Louder Wind Flutes ("VVFP VV4 Louder Flutes.dll") and More Frequent Island Events ("VVFP Island
# Frequency.dll"), and Use Unicode Font's typeface ("VVFP Unicode Font.dll").  They go in the patcher's folder too.
PATCHER_SETTINGS: frozenset[str] = frozenset({
    "VVFP VV4 Louder Flutes.txt",
    "VVFP Island Frequency.txt",
    "VVFP Unicode Font.txt",
    # Village Solidarity's strength (the row's slider), beside "VVFP Village Solidarity.dll".
    "VVFP Village Solidarity.txt",
    # Hungrier Villagers' meal multiplier ("VVFP Meal Scale.dll"), the third word's companion list ("VVFP More
    # Companions.dll") and the 0.1x-10x sliders' numbers (src/vv_fun_patcher.py RUNTIME_SLIDERS).
    "VVFP Meal Scale.txt",
    "VVFP More Companions.txt",
    "VVFP Collectible Frequency.txt",
    "VVFP Food Gain.txt",
    "VVFP Tech Gain.txt",
    "VVFP Skill Success.txt",
    "VVFP Age Speed.txt",
    # The two 0.1x-10x sliders of v1.35.101 (RUNTIME_SLIDERS), like the five above.
    "VVFP Weather Frequency.txt",
    "VVFP Divine Energy Gain.txt",
    # Adjustable Max Divine Energy's number (src/vv_fun_patcher.py _write_max_divine_energy_choice), beside "VVFP
    # Divine Energy Cap.dll".
    "VVFP Max Divine Energy.txt",
    # Heathen Tribe Expansion and Evolution's Settings window (src/vv_fun_patcher.py _write_heathen_evolution_choices):
    # the two sliders and the options, beside "VVFP Heathen Aging.dll" (native/shared/heathen_evo.h).
    "VVFP Heathen Tribe Births.txt",
    "VVFP Heathen Arrivals.txt",
    "VVFP Heathen Options.txt",
    # Sharp Full Screen Picture (AI 4K Filter): the Upscaling tab's style and fit (src/
    # vv_fun_patcher.py _write_sharp_picture_choice; the picture kit's styles.ini_text), beside "VVFP Sharp
    # Picture.dll".
    "Sharp Picture.ini",
    # ...an older patcher's file for the fit ("bars" or "stretch"): no longer written, still classified so a re-patch
    # over an older build drops it.
    "VVFP Sharp Picture.txt",
    # Skin Tones' preferred skin tone (src/vv_fun_patcher.py _write_skin_tone_choice), beside "VVFP Skin Tones.dll".
    "VVFP Skin Tones.txt",
    # ...and its Random inheritance chance ("0".."100"), beside it too (native/vvfp_skin_tones/skin_tone_rules.h
    # VVFP_SKIN_TONE_RANDOM_FILE).
    "VVFP Skin Tones Random Inheritance.txt",
    # ...and its Twins and triplets sliders ("<same> <inherit> <random>"), beside it too
    # (native/vvfp_skin_tones/skin_tone_rules.h VVFP_SKIN_TONE_TWINS_FILE).
    "VVFP Skin Tones Twins.txt",
    # The copy's save root (src/vv_save_folder.py), beside "VVFP Save Folder.dll": written when a folder is picked,
    # and rewritten in place when only the folder changes.  (The companion's own "VVFP Save Folder Log.txt", beside
    # it, is written only when the folder could not be used; the patcher's "VVFP Save Folder Switch Log.txt" records
    # every switch of folders.)
    "VVFP Save Folder.txt",
})

# Files the patcher MAKES at patch time from the player's own game art, so no manifest names them one by one:
# by the start of their path (forward slashes, compared casefolded).
MADE_IN_PLACE: dict[str, str] = {
    # Skin Tones (src/vv_skin_tone_art.py): each tone's copy of a head / body sheet, "vvfp_skin_NN_<the stock
    # name>"; "VVFP Skin Tones.dll" points the game's own sprite loader at them by name in Images.
    "Images/vvfp_skin_": _GAME_IMAGE,
    # ...and its stamp: what those sheets were made from, kept beside them so a second patch is quick.
    "Images/vvfp-skin-tones.json": "describes the Skin Tones sheets beside it in Images; made and replaced with them",
    # A New Home's window icon (src/vv_window_icon.py): the game ships The Lost Children's picture as icon.bmp, which
    # it opens from its own folder for its title bar; made from the player's own A New Home EXE icon.
    "icon.bmp": "replaces the stock window icon, which the game opens from its own folder",
}

_IN_PLACE = {key.casefold() for key in GAME_READS_IN_PLACE}
_MADE_IN_PLACE = tuple(key.casefold() for key in MADE_IN_PLACE)
_PATCHER_READS = {key.casefold() for key in PATCHER_READS | PATCHER_SETTINGS}
_PATCHER_READ_FOLDERS = tuple(folder.casefold() for folder in PATCHER_READ_FOLDERS)

# The patch log. Its name is short and the same in every build (the owner,
# 2026-11-09: "fix the path too long bug when trying to patch games"): the
# older name, "<executable name>.patch-log.json", repeated the long game
# title ("...\Virtual Villagers - The Tree of Life - Modded 256\Virtual
# Villagers Fun Patcher Files\Virtual Villagers - The Tree of Life - Modded
# 256.patch-log.json") and was the longest path in the build. Every reader
# also finds a log under the older name; a re-patch replaces it.
PATCH_LOG_FILENAME = "VVFP Patch Log.json"
PATCH_LOG_SUFFIX = ".patch-log.json"   # the older name's ending
TRANSPARENCY_FILENAME = "VVFP Transparency Log.txt"
TRANSPARENCY_RELATIVE_PATH = PurePosixPath(PATCHER_FILES_FOLDER) / TRANSPARENCY_FILENAME
# The ids of the patches installed in this game, one per line (v1.35.97): Custom Island Events' patch conditions read
# it (native/vvfp_story_upgrades/story_graph.inc cg_installed_load). Written at every patch.
INSTALLED_PATCHES_FILENAME = "VVFP Installed Patches.txt"
INSTALLED_PATCHES_RELATIVE_PATH = PurePosixPath(PATCHER_FILES_FOLDER) / INSTALLED_PATCHES_FILENAME

# Windows' classic path limit: a path of at most MAX_PATH - 1 characters. The
# games are 32-bit programs that are not long-path aware, so Windows will not
# let them open a longer path even where long paths are switched on: a
# companion past it would never load, and a game file past it would never be
# read. The patcher refuses an output folder only for those files (the game's
# own); the files only the patcher reads and writes -- the two logs, the
# hidden staging, backup and recovery folders -- go through long_path, so
# their length never stops a patch.
MAX_PATH = 260

_LONG_PREFIX = "\\\\?\\"
_LONG_UNC_PREFIX = "\\\\?\\UNC\\"


def long_path(path: "str | os.PathLike[str]") -> Path:
    """`path` as Windows opens it at any length: absolute, with the "\\\\?\\"
    prefix ("\\\\?\\UNC\\server\\share\\..." for a network path). For the
    patcher's own reads and writes only -- never a path handed to a game or
    written into a log. Unchanged when already prefixed, and on other systems."""
    if os.name != "nt":
        return Path(path)
    text = os.fspath(path)
    if text.startswith(_LONG_PREFIX) or text.startswith("\\\\.\\"):
        return Path(text)
    text = os.path.abspath(text)
    if text.startswith("\\\\"):
        return Path(_LONG_UNC_PREFIX + text[2:])
    return Path(_LONG_PREFIX + text)


def plain_path(path: "str | os.PathLike[str]") -> Path:
    """`path` without long_path's prefix: the form shown to the player and
    written into the logs."""
    text = os.fspath(path)
    if text.startswith(_LONG_UNC_PREFIX):
        return Path("\\\\" + text[len(_LONG_UNC_PREFIX):])
    if text.startswith(_LONG_PREFIX):
        return Path(text[len(_LONG_PREFIX):])
    return Path(text)


def windows_length(path: "str | os.PathLike[str]") -> int:
    """The length Windows counts: UTF-16 units, so a character outside the
    BMP (an emoji) takes two where Python's len() counts one."""
    return len(os.fspath(path).encode("utf-16-le", "surrogatepass")) // 2


def normalized_destination(destination: str) -> str:
    """A manifest destination as forward-slash text, refusing escapes."""
    if not isinstance(destination, str) or not destination.strip():
        raise ValueError(f"Companion destination is empty: {destination!r}")
    text = destination.replace("\\", "/")
    windows = PureWindowsPath(destination)
    if windows.is_absolute() or windows.drive or text.startswith("/"):
        raise ValueError(f"Companion destination must be relative: {destination}")
    if any(part in ("", ".", "..") for part in text.split("/")):
        raise ValueError(f"Companion destination is not a plain relative path: {destination}")
    return text


def stays_in_place(destination: str) -> bool:
    """True for a file the game engine itself opens by its own path (or one MADE_IN_PLACE)."""
    key = normalized_destination(destination).casefold()
    return key in _IN_PLACE or key.startswith(_MADE_IN_PLACE)


def installed_relative_path(destination: str) -> PurePosixPath:
    """Where a companion item is written, relative to the game folder.

    Raises ValueError for a non-DLL file nobody has classified: a new asset
    must be placed deliberately, in the patcher's folder (a companion reads
    it) or in place (the game engine reads it).
    """
    text = normalized_destination(destination)
    key = text.casefold()
    if key in _IN_PLACE:
        return PurePosixPath(text)
    if key.endswith(".dll") or key in _PATCHER_READS or key.startswith(_PATCHER_READ_FOLDERS):
        return PurePosixPath(PATCHER_FILES_FOLDER) / text
    raise ValueError(
        f"Companion file {destination} is not classified: add it to "
        "patcher_files.GAME_READS_IN_PLACE (the game opens it) or "
        "patcher_files.PATCHER_READS (a companion opens it)."
    )


def legacy_relative_path(destination: str) -> PurePosixPath:
    """Where a v1.35.58-or-earlier patcher wrote the same item: loose in the
    game folder, at the manifest destination itself."""
    return PurePosixPath(normalized_destination(destination))


def patch_log_name(executable_name: str = "") -> str:
    """The patch log's file name: the same in every build (PATCH_LOG_FILENAME)."""
    return PATCH_LOG_FILENAME


def legacy_patch_log_name(executable_name: str) -> str:
    """The name an older patcher gave the patch log of the executable named
    `executable_name`: "<executable name>.patch-log.json"."""
    name = PurePosixPath(executable_name.replace("\\", "/")).name
    stem = name[:-4] if name.lower().endswith(".exe") else name
    return stem + PATCH_LOG_SUFFIX


def patch_log_relative_path(executable_name: str = "") -> PurePosixPath:
    """The patch log, relative to the game folder."""
    return PurePosixPath(PATCHER_FILES_FOLDER) / PATCH_LOG_FILENAME


def is_patch_log_name(name: str) -> bool:
    """A file named as a patch log, by this patcher or an older one."""
    folded = name.casefold()
    return folded == PATCH_LOG_FILENAME.casefold() or folded.endswith(PATCH_LOG_SUFFIX)


def patch_log_candidates(executable: "str | os.PathLike[str]") -> list[Path]:
    """Where the patch log of `executable` may be, newest name first: the
    patcher's folder beside it, under this name and the older one."""
    exe = Path(executable)
    files = exe.parent / PATCHER_FILES_FOLDER
    return [files / PATCH_LOG_FILENAME, files / legacy_patch_log_name(exe.name)]
